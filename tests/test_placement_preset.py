"""t4_nash_v3_placement preset identity and flag-off identity against master 0.18.1 (03ab6ad13); the flag-on
pins of placement revision r2 (schema 2) and the t4_nash_v3_placement_v2 preset."""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import torch

from particlegan import get_recipe
from placement_support import (CONTROL_IDEA, FLAG_ON_HOSTS, FLAG_ON_TOTAL_STEPS, FLAG_ON_V2_HOSTS, FORGE_TASKS, HOSTS,
                               IDEA, PLACEMENT_STREAM, PRESET, PRESET_V2, SHIFT_FROM, UPDATES, ForgeRun,
                               accepted_names, flag_on_snapshot, flag_on_v2_snapshot, runtime, snapshot,
                               stream_bindings)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("fixtures") / "placement"
FIXTURE = FIXTURES / "flag_off_0181.json"
FLAG_ON = FIXTURES / "flag_on.json"
FLAG_ON_V2 = FIXTURES / "flag_on_v2.json"
FLAG_OFF_SHA256 = "28023766da41476c81e72f722aa6a1c6744ee917c26d0da579eebbbd4a2bb48f"  # byte identity of FIXTURE
BASE = "03ab6ad137bbc519f9ebe3217d55690718a15888"
REGENERATED = {"reports/forge/EXPERIMENT_MEMORY.md", "reports/forge/compilation.json"}  # forge compile output
DELTA = {"placement_weight": 1000.0, "placement_lr": 1e-2, "placement_lr_floor": .01, "placement_fit_steps": 16}


def test_preset_is_t4_nash_v3_plus_the_declared_delta_only():
    base, preset = get_recipe("t4_nash_v3").to_dict(), get_recipe(PRESET).to_dict()
    changed = {key for key in base.keys() | preset.keys() if base.get(key) != preset.get(key)}
    assert changed == set(DELTA) | {"name"}
    assert {key: preset[key] for key in DELTA} == DELTA
    recipe = get_recipe(PRESET)
    assert recipe.placement_lr > 0 and recipe.lr_anneal_start == .6  # fit mode, annealed from 60%
    assert recipe.ema_decay == 0 and recipe.serve_average == 0
    assert not recipe.particle_birth_death and recipe.continuous_policy is None
    assert recipe.generic_generator_phase


def _forge_bindings(idea, task_id, tmp_path):
    forge = ForgeRun(idea, task_id, tmp_path / idea / task_id)
    return stream_bindings(forge.context.streams.manifest())


def _on_recorded_runtime(expected):
    """Digests are exact floats: compare them only on the recorded torch version, OS and machine."""
    if expected["runtime"] != runtime():
        pytest.skip(f"digests recorded on {expected['runtime']}, running on {runtime()}")


def _measure(function, *args):
    threads = torch.get_num_threads()
    try:
        return function(*args)
    finally:
        torch.set_num_threads(threads)


def test_flag_off_recipes_and_stream_bindings_match_master_0181_on_any_runtime(tmp_path):
    expected = json.loads(FIXTURE.read_text())
    assert expected["source_commit"] == BASE and expected["updates"] == UPDATES and expected["hosts"] == list(HOSTS)
    # Every name get_recipe accepted on 0.18.1 (model families such as "gan" and all presets) is
    # still accepted and resolves to the same fields; the branch adds only the two placement presets.
    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == FLAG_OFF_SHA256
    assert set(accepted_names()) == set(expected["recipes"]) | {PRESET, PRESET_V2}
    assert {name: json.loads(json.dumps(get_recipe(name).to_dict())) for name in expected["recipes"]} \
        == expected["recipes"]
    for task_id in FORGE_TASKS:  # flag off: the control idea's named streams are exactly 0.18.1's
        assert _forge_bindings(CONTROL_IDEA, task_id, tmp_path) == stream_bindings(expected["forge"][task_id]["manifest"])


def test_flag_off_trainer_and_forge_digests_match_master_0181_fixture():
    expected = json.loads(FIXTURE.read_text())
    _on_recorded_runtime(expected)
    actual = _measure(snapshot, tuple(expected["recipes"]))
    assert actual["recipes"] == expected["recipes"]
    assert actual["trainers"] == expected["trainers"]
    assert actual["forge"] == expected["forge"]  # manifest, consumed-stream digests and state digest


def test_flag_on_stream_binding_is_the_control_bindings_plus_the_anchor_stream(tmp_path):
    expected = json.loads(FLAG_ON.read_text())
    off = json.loads(FIXTURE.read_text())["forge"]
    for task_id in FORGE_TASKS:
        bindings = _forge_bindings(IDEA, task_id, tmp_path)
        assert bindings == stream_bindings(expected["forge"][task_id]["manifest"])
        added = {key: b for key, b in bindings.items() if key not in stream_bindings(off[task_id]["manifest"])}
        assert [tuple(b[k] for k in ("family", "component", "purpose")) for b in added.values()] == [PLACEMENT_STREAM]


def test_flag_on_digests_match_the_pinned_fixture():
    """Accidental numerics drift of the flag-on path (preset hosts through the fit anneal and
    the idea's Forge context) fails here, not only in the out-of-suite dev-loop anchors."""
    expected = json.loads(FLAG_ON.read_text())
    assert expected["hosts"] == list(FLAG_ON_HOSTS) and expected["updates"] == UPDATES
    assert all("error" not in row for row in expected["trainers"].values())
    _on_recorded_runtime(expected)
    actual = _measure(flag_on_snapshot)
    assert actual["trainers"] == expected["trainers"]
    assert actual["forge"] == expected["forge"]


def test_flag_on_r2_moves_only_state_digests_and_only_through_the_schema_2_packet():
    """Placement revision r2 (schema-2 update counter): every results digest, stream digest and manifest
    equals its v1 value, and every superseded v1 state digest is reproduced by projecting the r2 state's
    placement packet back to schema 1 (dropping ``updates``) with the fixture's own digest function."""
    expected = json.loads(FLAG_ON.read_text())
    old = expected["superseded"]
    assert old["source_commit"].startswith("9b040938d") and "schema 2" in old["reason"]
    assert set(old["trainers"]) == set(expected["trainers"]) and set(old["forge"]) == set(expected["forge"])
    for host, row in expected["trainers"].items():
        assert row["results_sha256"] == old["trainers"][host]["results_sha256"]
        assert row["state_sha256"] != old["trainers"][host]["state_sha256"]
    for task_id, row in expected["forge"].items():
        assert row["streams_sha256"] == old["forge"][task_id]["streams_sha256"]
        assert row["state_sha256"] != old["forge"][task_id]["state_sha256"]
    _on_recorded_runtime(expected)
    actual = _measure(flag_on_snapshot, True)
    for host, row in actual["trainers"].items():
        assert row["results_sha256"] == old["trainers"][host]["results_sha256"]
        assert row["schema1_state_sha256"] == old["trainers"][host]["state_sha256"]
    for task_id, row in actual["forge"].items():
        assert row["streams_sha256"] == old["forge"][task_id]["streams_sha256"]
        assert row["schema1_state_sha256"] == old["forge"][task_id]["state_sha256"]


def test_flag_on_v2_digests_match_the_pinned_fixture():
    """The v2 preset over the full horizon: the hold engages at update 15 and the centred radial step is
    active on particle2d_shift; accidental numerics drift of either fails here."""
    expected = json.loads(FLAG_ON_V2.read_text())
    assert expected["hosts"] == list(FLAG_ON_V2_HOSTS) and expected["updates"] == FLAG_ON_TOTAL_STEPS
    assert expected["shift"]["from_update"] == SHIFT_FROM and expected["placement_revision"] == "r2"
    assert all("error" not in row for row in expected["trainers"].values())
    assert len({row["state_sha256"] for row in expected["trainers"].values()}) == len(FLAG_ON_V2_HOSTS)
    assert expected["trainers"]["particle2d"]["origin_nonzero_after_updates"] == []  # centred = the v4 arithmetic
    flip = expected["trainers"]["particle2d_shift"]["origin_nonzero_after_updates"]
    assert flip and flip[0] > SHIFT_FROM and flip == list(range(flip[0], FLAG_ON_TOTAL_STEPS))  # centring active
    _on_recorded_runtime(expected)
    actual = _measure(flag_on_v2_snapshot)
    assert actual["shift"] == expected["shift"]
    assert actual["trainers"] == expected["trainers"]


def test_flag_on_v2_m1_repin_moves_only_the_centred_hosts_state(monkeypatch):
    """PR 4 review M1 (declared numerical change): the re-pin moved only particle2d_shift's state digest (its float64
    table); its results digest and every other host are unchanged, and the pre-fix arithmetic (anchors moved back by
    the origin, cdist against T) reproduces the superseded digest on the recorded runtime."""
    from placement_support import run
    from test_placement_v2 import AnchorsMovedBackTable
    expected = json.loads(FLAG_ON_V2.read_text())
    old = expected["superseded"]
    assert old["source_commit"].startswith("db0d8cd53") and "M1" in old["reason"]
    assert set(old["trainers"]) == {"particle2d_shift"}
    assert old["trainers"]["particle2d_shift"]["state_sha256"] != expected["trainers"]["particle2d_shift"]["state_sha256"]
    _on_recorded_runtime(expected)
    monkeypatch.setattr("particlegan.placement.PlacementTable._radial", AnchorsMovedBackTable._radial)

    def pre_fix():
        torch.set_num_threads(1)  # as flag_on_v2_snapshot
        return run(PRESET_V2, "particle2d_shift", FLAG_ON_TOTAL_STEPS, total_steps=FLAG_ON_TOTAL_STEPS, origins=True)

    row = _measure(pre_fix)
    assert row["state_sha256"] == old["trainers"]["particle2d_shift"]["state_sha256"]
    assert {k: v for k, v in row.items() if k != "state_sha256"} == {
        k: v for k, v in expected["trainers"]["particle2d_shift"].items() if k != "state_sha256"}


def test_flag_on_v2_source_commit_carries_the_preset_it_pins():
    """PR 4 review (4965313389): the recorded source commit is the checkout that wrote the digests, so its v2 preset
    holds the fit lr at the current value (3a0742f38, recorded before, resolves .22; the digests were written at .10)."""
    commit = json.loads(FLAG_ON_V2.read_text())["source_commit"]
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("git checkout unavailable")
    shown = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:particlegan/recipes.py"], capture_output=True,
                           text=True)
    if shown.returncode:
        pytest.skip("source commit unavailable")
    hold = re.search(r'presets\["t4_nash_v3_placement_v2"\] = \{[^}]*?"placement_lr_hold": ([0-9.]+)', shown.stdout)
    assert hold is not None and float(hold.group(1)) == get_recipe(PRESET_V2).placement_lr_hold


def test_published_receipts_match_their_manifest_and_recipe():
    manifest = json.loads((ROOT / "reports/forge/placement-target-table-20261216/manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    for name, gif in manifest["receipts"].items():  # receipt -> the actual-training GIF it produced
        receipt = json.loads((ROOT / name).read_text())
        assert receipt["recipe"]["name"] == PRESET
        assert {key: receipt["recipe"][key] for key in DELTA} == DELTA
        served = ("ema_decay", "serve_average", "particle_birth_death", "continuous_policy", "lr_anneal_start")
        assert [receipt["recipe"][key] for key in served] == [0, 0, False, None, .6]
        assert receipt["source"]["commit"] == manifest["anchor_commit"] and receipt["seed"] == 0
        assert receipt["verdict"] == "PASS" and receipt["artifacts"]["goal.gif"]["sha256"] == manifest["sha256"][gif]


def test_no_historical_report_is_modified():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("git checkout unavailable")
    probe = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{BASE}^{{commit}}"], capture_output=True)
    if probe.returncode:
        pytest.skip("base commit unavailable")
    changed = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-status", BASE, "--", "reports/"],
                             capture_output=True, text=True, check=True).stdout.splitlines()
    rewritten = [line for line in changed if not line.startswith("A\t")
                 and line.split("\t")[-1] not in REGENERATED]
    assert rewritten == []

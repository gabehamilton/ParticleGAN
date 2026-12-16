"""t4_nash_v3_placement preset identity and flag-off identity against master 0.18.1 (03ab6ad13)."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import torch

from particlegan import get_recipe
from placement_support import CANDIDATES, HOSTS, PRESET, UPDATES, snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).with_name("fixtures") / "placement" / "flag_off_0181.json"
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


def test_flag_off_identity_matches_master_0181_fixture():
    expected = json.loads(FIXTURE.read_text())
    assert expected["source_commit"] == BASE and expected["updates"] == UPDATES
    assert expected["hosts"] == list(HOSTS) and sorted(expected["recipes"]) == sorted(CANDIDATES)
    if expected["torch"] != torch.__version__:
        pytest.skip(f"fixture recorded with torch {expected['torch']}")
    threads = torch.get_num_threads()
    try:
        actual = snapshot()
    finally:
        torch.set_num_threads(threads)
    assert actual["recipes"] == expected["recipes"]
    assert actual["trainers"] == expected["trainers"]


def test_published_receipts_match_their_manifest_and_recipe():
    report = ROOT / "reports/forge/placement-target-table-20261216"
    manifest = json.loads((report / "manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((report / name).read_bytes()).hexdigest() == digest, name
    for name in manifest["receipts"]:
        receipt = json.loads((report / name).read_text())
        assert receipt["recipe"]["name"] == PRESET
        assert {key: receipt["recipe"][key] for key in DELTA} == DELTA
        served = ("ema_decay", "serve_average", "particle_birth_death", "continuous_policy", "lr_anneal_start")
        assert [receipt["recipe"][key] for key in served] == [0, 0, False, None, .6]
        assert receipt["source"]["commit"] == manifest["anchor_commit"] and receipt["seed"] == 0
        gif = name.replace("receipt.json", "goal.gif")  # the actual-training GIF this receipt produced
        assert receipt["artifacts"]["goal.gif"]["sha256"] == manifest["sha256"][gif]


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

"""Tests for the output-only exact tap and the ring8/gaussian1d runners (policy v3, step A; SPEC-A 4.1, 4.2).

Binding decisions: D7 (tap pins, BLOCKED without sampled fallback, explicit recipe), D4, ruling 3; SPEC-A 0.3
(training only as <=100-update prefixes on master ring8/gaussian1d; prefixes here are <=20 updates and never scored
with any declared threshold). Hold-prerequisite tests use SYNTHETIC cards (not the declared acquire-exact card; its
thresholds do not exist before step C). Prefix outputs go to runs/_stepA_prefix/test_tap/ only.

Runner tests need master's [experiments] media deps (run_case renders goal.gif):
  ... uv run ... --with scipy --with pytest --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" python -m pytest ...
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

V3 = Path(__file__).resolve().parents[1]
for _p in (V3, V3 / "run"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from lib import common  # noqa: E402
from lib import tap as tapmod  # noqa: E402
import run_exact_vector as rev  # noqa: E402

common.ensure_master_on_path()
import torch  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture  # noqa: E402
from benchmarks.toy_audit.api_gaussian1d import Gaussian1DFixture  # noqa: E402

PREFIX = V3 / "runs" / "_stepA_prefix" / "test_tap"
CLASS_OBSERVE, CLASS_STEP, G1D_OBSERVE = VectorFixture.observe, VectorFixture.step, Gaussian1DFixture.observe

try:
    import matplotlib  # noqa: F401
    import PIL  # noqa: F401
    MEDIA = True
except ImportError:
    MEDIA = False
needs_media = pytest.mark.skipif(not MEDIA, reason="master run_case renders goal.gif: add " + rev.MEDIA_HINT)


def fresh(name):
    path = PREFIX / name
    shutil.rmtree(path, ignore_errors=True)
    return path


GATE_ZERO = {"hq": 0.0, "mass_tv": 0.0, "min_cov_eigen": 1.0, "max_cov_eigen": 1.0, "max_radial_ks": .01}


def synthetic_card(thresholds, admitted=True):
    """SYNTHETIC test card in the gap_v3 card layout (SPEC-A 1 + gap_v3.thresholds_block; not the declared card):
    thresholds {metric: tau} (badness scale) become {'gates': {'<metric><op>': {tau, zero}}, 'admitted': ...}; None
    stays None (not frozen). Fixer finding R2H-2: the runner accepts only this layout."""
    lattice = {"kind": "multiples", "step": 1 / 256}
    gate = lambda m, op, cls, bad: {"metric": m, "op": op, "class": cls, "badness": bad, "eps_g": None,  # noqa: E731
                                    "lattice": lattice if cls == "mass" else None, "catches": ["synthetic"]}
    gates = [gate("hq", ">=", "mass", "1-x"), gate("mass_tv", "<=", "mass", "x"),
             gate("min_cov_eigen", ">=", "scale", "x"), gate("max_cov_eigen", "<=", "scale", "x"),
             gate("max_radial_ks", "<=", "scale", "x")]
    frozen = None
    if thresholds is not None:
        frozen = {"gates": {f"{g['metric']}{g['op']}": {"tau": thresholds[g["metric"]], "zero": GATE_ZERO[g["metric"]]}
                            for g in gates if g["metric"] in thresholds}, "admitted": admitted}
    return {"id": common.ID_R8A, "cohort": "atoms", "rows": 256, "dim": 2, "synthetic_test_card": True,
            "gates": gates, "structural": [], "validity": ["rows==256", "sum_w==1", "finite"],
            "defects": {"synthetic": {"constructor": "synthetic", "params": {}}}, "witness": {},
            "thresholds": frozen}


PERMISSIVE = {"hq": 1.0, "mass_tv": 1.0, "min_cov_eigen": -1.0, "max_cov_eigen": 1e300, "max_radial_ks": 1.0}
IMPOSSIBLE = {**PERMISSIVE, "hq": -1.0}   # 1 - hq <= -1 cannot hold


def write_card(name, thresholds):
    path = PREFIX / "cards" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(synthetic_card(thresholds)))
    return path


# ---------------------------------------------------------------- unit
def test_membership_unit():
    rng = np.random.default_rng(5)
    table = rng.normal(size=(256, 2)).astype(np.float32)
    draws = table[rng.integers(0, 256, 4096)].astype(np.float64) + 1e-8
    m = tapmod.membership(draws, table)
    assert m["violations"] == 0 and m["max_dev"] < 1e-7 and m["draws"] == 4096
    draws[17] += 1e-3
    assert tapmod.membership(draws, table)["violations"] == 1
    draws[17] = np.nan
    with pytest.raises(tapmod.TapPinError, match="served draw not a table row"):
        tapmod.membership(draws, table)


def test_card_and_joint_gate_unit():
    card = synthetic_card({"hq": .2, "mass_tv": .1, "min_cov_eigen": .5, "max_cov_eigen": 2.0, "max_radial_ks": .2})
    good = dict(valid=True, rows=256, sum_w=1.0, hq=.9, modes=8, mass_tv=.05, min_cov_eigen=.8, max_cov_eigen=1.2,
                max_radial_ks=.1)
    assert rev.joint_gate(card, good)["passed"]
    assert rev.joint_gate(card, {**good, "hq": .7})["failed_bounds"] == ["1-hq <= 0.2"]      # badness scale
    assert rev.joint_gate(card, {**good, "min_cov_eigen": .4})["failed_bounds"] == ["min_cov_eigen >= 0.5"]
    assert not rev.joint_gate(card, {**good, "max_radial_ks": float("nan")})["passed"]       # NaN never passes
    assert not rev.joint_gate(card, {**good, "valid": False})["passed"]
    assert not rev.joint_gate(card, {**good, "sum_w": 1 + 1e-9})["passed"]
    structural = {**card, "structural": [["modes", "==", 8, ["synthetic"]]]}
    assert rev.joint_gate(structural, good)["passed"]
    assert not rev.joint_gate(structural, {**good, "modes": 7})["passed"]
    as_list = {**card, "thresholds": [["hq", "<=", .2], ["mass_tv", "<=", .1], ["min_cov_eigen", ">=", .5],
                                      ["max_cov_eigen", "<=", 2.0], ["max_radial_ks", "<=", .2]]}
    with pytest.raises(ValueError):                       # R2H-2: one threshold layout (gap_v3.thresholds_block)
        rev.validate_card(as_list)
    with pytest.raises(ValueError, match="null"):
        rev.validate_card({**card, "thresholds": None})
    with pytest.raises(ValueError, match="no frozen tau/zero"):
        rev.validate_card({**card, "thresholds": {"gates": {"hq>=": {"tau": .2, "zero": 0.0}}, "admitted": True}})
    with pytest.raises(ValueError, match="card id"):
        rev.validate_card({**card, "id": common.ID_R8H})


def _derived_card(admitted_override=None):
    """A synthetic card frozen by gap_v3 itself: derive_exact on synthetic witness/defect/oracle dicts, then
    thresholds_block (the exact layout step C writes)."""
    import gap_v3
    card = synthetic_card(None)
    w = dict(valid=True, rows=256, sum_w=1.0, hq=1.0, mass_tv=0.0, min_cov_eigen=.9, max_cov_eigen=1.1,
             max_radial_ks=.02)
    d = {"synthetic": dict(w, hq=.5, mass_tv=.3, min_cov_eigen=.2, max_cov_eigen=4.0, max_radial_ks=.5)}
    o = dict(source=gap_v3.ORACLE_SOURCE, hq=1.0, mass_tv=0.0, min_cov_eigen=1.0, max_cov_eigen=1.0, max_radial_ks=0.0)
    rec = gap_v3.derive_exact(card, w, d, o)
    assert rec["admitted"], rec["admission"]["failures"]
    card["thresholds"] = gap_v3.thresholds_block(rec)
    if admitted_override is not None:
        card["thresholds"]["admitted"] = admitted_override
    return card, w, d["synthetic"]


def test_runner_reads_gap_v3_thresholds_block_and_agrees_with_gap_v3():
    """R2H-2 / R2H-4: the runner validates and gates with gap_v3 itself on the card layout gap_v3 writes."""
    import gap_v3
    card, witness, defect = _derived_card()
    th = rev.validate_card(card)
    assert th == gap_v3.frozen(card) and set(th) == {gap_v3.gate_key(g) for g in card["gates"]}
    for metrics in (witness, defect, {**witness, "hq": .99}, {**witness, "max_radial_ks": float("nan")}):
        ours, theirs = rev.joint_gate(card, metrics), gap_v3.joint_gate(card, metrics)
        assert ours["passed"] == theirs["passed"] and ours["gap_v3"]["failed"] == theirs["failed"]
    assert rev.joint_gate(card, witness)["passed"] and not rev.joint_gate(card, defect)["passed"]
    assert len(rev.joint_gate(card, defect)["failed_bounds"]) == 5


@pytest.mark.parametrize("form", ["list3+structural_catches", "list4", "dict"])
def test_runner_accepts_every_structural_form_gap_v3_accepts(form):
    """R5-4: validate_card defers structural parsing to gap_v3 (3-element list + structural_catches, 4-element list
    with its defects, dict form); each is admitted, validated and gates `modes` structurally in the runner."""
    import gap_v3
    card = synthetic_card(None)
    card["structural"] = {"list3+structural_catches": [["modes", "==", 8]], "list4": [["modes", "==", 8, ["synthetic"]]],
                          "dict": [{"metric": "modes", "op": "==", "value": 8, "catches": ["synthetic"]}]}[form]
    if form == "list3+structural_catches":
        card["structural_catches"] = {"modes==": ["synthetic"]}
    w = dict(valid=True, rows=256, sum_w=1.0, hq=1.0, mass_tv=0.0, min_cov_eigen=.9, max_cov_eigen=1.1,
             max_radial_ks=.02, modes=8)
    d = {"synthetic": dict(w, hq=.5, mass_tv=.3, min_cov_eigen=.2, max_cov_eigen=4.0, max_radial_ks=.5, modes=7)}
    o = dict(source=gap_v3.ORACLE_SOURCE, hq=1.0, mass_tv=0.0, min_cov_eigen=1.0, max_cov_eigen=1.0, max_radial_ks=0.0,
             modes=8)
    rec = gap_v3.derive_exact(card, w, d, o)
    assert rec["admitted"], rec["admission"]["failures"]
    card["thresholds"] = gap_v3.thresholds_block(rec)
    assert rev.validate_card(card) == gap_v3.frozen(card)
    assert rev.joint_gate(card, w)["passed"]
    res = rev.joint_gate(card, dict(w, modes=7))
    assert not res["passed"] and any(b.startswith("structural: modes==8") for b in res["failed_bounds"])


@pytest.mark.parametrize("flag", [False, None])
def test_runner_refuses_a_card_that_is_not_admitted(flag, capsys):
    """R5-1 / D5: NOT ADMITTED (or no admission flag) is refused before anything is created or trained."""
    card, _, _ = _derived_card(admitted_override=False if flag is False else None)
    if flag is None:
        del card["thresholds"]["admitted"]
    with pytest.raises(ValueError, match="NOT_ADMITTED"):
        rev.validate_card(card)
    path = PREFIX / "cards" / f"not-admitted-{flag}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(card))
    out = PREFIX / "never-created-not-admitted"
    with pytest.raises(SystemExit):
        rev.run(["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", str(out), "--card", str(path)])
    assert "NOT_ADMITTED" in capsys.readouterr().err and not out.exists()


def test_recipe_required_and_guards(capsys):
    out = str(PREFIX / "never-created")
    real_dir = V3 / "runs" / common.ID_R8A / "_test_tap_never_created"
    permissive = str(write_card("permissive", PERMISSIVE))
    null_card = PREFIX / "cards" / "null.json"
    null_card.write_text(json.dumps(synthetic_card(None)))
    cases = [
        (["--identity", common.ID_R8A, "--out", out], "--recipe"),
        (["--identity", common.ID_R8A, "--recipe", "auto", "--out", out], "no 'auto'"),
        (["--identity", common.ID_R8A, "--recipe", "no_such_recipe_v0", "--out", out], "not a public recipe"),
        (["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", out], "--card"),
        (["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", out, "--no-tap", "--card", permissive],
         "--no-tap is an acquire control"),
        (["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", out, "--steps", "300", "--card", permissive,
          "--test-force-prereq-step", "5"], "test-only"),
        (["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", out, "--card", permissive],
         "only to the hold identity"),
        (["--identity", common.ID_R8A, "--recipe", "unified_v20", "--steps", "5", "--out", str(real_dir)],
         "real identity directory"),
        (["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", out, "--card", str(null_card)], "null"),
    ]
    for argv, message in cases:
        with pytest.raises(SystemExit):
            rev.run(argv)
        assert message in capsys.readouterr().err, argv
    import run_g1d_v3 as rg
    for argv, message in ((["--out", out], "--recipe"), (["--recipe", "auto", "--out", out], "no 'auto'")):
        with pytest.raises(SystemExit):
            rg.run(argv)
        assert message in capsys.readouterr().err, argv
    assert not Path(out).exists() and not real_dir.exists()


def test_instance_wrapping_only():
    from benchmarks.toy_audit import api_contract as contract
    case = contract.discover()["api-ring8-acquire"]
    a = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=2)
    b = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=2)
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("instance"), identity=common.ID_R8A)
    tap.attach(a)
    assert "observe" in vars(a) and "step" in vars(a) and "observe" not in vars(b)
    assert VectorFixture.observe is CLASS_OBSERVE and VectorFixture.step is CLASS_STEP and type(a) is VectorFixture
    with tap.inside_step(), pytest.raises(RuntimeError, match="no declared prerequisite handler"):
        a.observe(n=4096, seed=92431)
    with pytest.raises(RuntimeError, match="already attached"):
        tap.attach(b)


# ---------------------------------------------------------------- runner prefixes (<= 20 updates)
@needs_media
def test_unified_v20_ring8_acquire_tap_prefix():
    out = fresh("r8a-unified_v20-p20")
    cell = rev.run(["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", "20",
                    "--log", "test_tap__r8a-unified_v20-p20"])
    assert cell["status"] == "INCOMPLETE" and cell["prefix"] and cell["execution_status"] == "COMPLETE"
    assert cell["completed_updates"] == 20 and cell["recipe"]["name"] == "unified_v20" and not cell["scored"]
    disk = json.loads((out / "cell.json").read_text())
    for key in ("identity", "cohort", "master_case", "recipe_requested", "recipe", "recipe_sha256", "status", "reason",
                "execution_status", "host", "tap", "runner", "master_commit", "seed", "steps", "prefix"):
        assert key in disk
    assert disk["host"]["receipt_sha256"] == common.sha256_file(out / "host/receipt.json")
    record = json.loads((out / "exact-tap.json").read_text())
    assert record["status"] == "CLOSED" and record["tap_source_sha256"] == common.sha256_file(V3 / "lib/tap.py")
    assert record["master_commit"] == common.MASTER_COMMIT and record["recipe"]["name"] == "unified_v20"
    assert disk["tap"]["exact_tap_json_sha256"] == common.sha256_file(out / "exact-tap.json")
    assert disk["tap"]["exact_tables_npz_sha256"] == common.sha256_file(out / "exact-tables.npz")
    steps = [c["step"] for c in record["checks"]]
    assert steps == cell["observation_steps"] == list(range(21))        # one table per check
    tables = np.load(out / "exact-tables.npz")
    assert sorted(tables.files) == sorted(f"step{s}" for s in steps)
    for check in record["checks"]:
        table = tables[check["table_key"]]
        assert table.shape == (256, 2) and table.dtype == np.float32 and np.isfinite(table).all()
        assert common.table_sha256(table) == check["table_sha256"]
        pins = check["pins"]
        assert pins["prior_sample_is_ParticlePrior_sample"] and pins["prior_sample_indices_is_ParticlePrior_sample_indices"]
        assert pins["prior_code_law"] == "table" and pins["recipe_prior_kind"] == "particles"
        assert pins["prior_num_particles"] == 256 and pins["policy_controller"] is None
        assert pins["recipe_continuous_policy"] is None and pins["policy_routed_control"] is None
        assert pins["trainer_postprocesses"] is False and pins["serve_call"]["ema"] is False
        assert pins["serve_call"]["output_noise"] is False and check["served_source"] == "fast"
        assert check["membership_draws"] == 4096 and check["membership_max_dev"] < 1e-5   # tiny
        assert len(check["state_digest"]) == 64
    assert len({c["table_sha256"] for c in record["checks"]}) > 1          # the table moves with training
    from lib import served_pins                                            # R4-7: the scorer's re-check holds
    assert served_pins.tap_document_failures(record, 256) == []
    assert "PASS" not in (out / "exact-tap.json").read_text()
    assert VectorFixture.observe is CLASS_OBSERVE and VectorFixture.step is CLASS_STEP


@needs_media
def test_atlas_dv12_blocked_with_pin_reason():
    out = fresh("r8a-atlas-p5")
    cell = rev.run(["--identity", common.ID_R8A, "--recipe", "atlas", "--out", str(out), "--steps", "5",
                    "--log", "test_tap__r8a-atlas-p5"])
    assert cell["status"] == "BLOCKED" and "DV12" in cell["reason"] and "continuous_policy='dv12'" in cell["reason"]
    assert cell["completed_updates"] == 0                                  # blocked at the step-0 check
    record = json.loads((out / "exact-tap.json").read_text())
    assert record["status"] == "BLOCKED" and record["checks"] == [] and record["blocked_pins"]["recipe_continuous_policy"] == "dv12"
    assert not (out / "exact-tables.npz").exists()
    # Amendment B-1: the failure list and its classes are recorded (the status stays BLOCKED; no decision here).
    failures = record["blocked_failures"]
    assert len(failures) == 1 and failures[0].startswith("DV12/latent perturbation active") and record["blocked_reason"] == failures[0]
    assert record["blocked_pin_classes"] == [["config", failures[0]]] == cell["blocked_pin_classes"]
    assert cell["blocked_failures"] == failures and cell["blocked_failures_source"] == "exact tap"
    for name in ("cell.json", "exact-tap.json"):
        assert "PASS" not in (out / name).read_text()                       # no exact record claims PASS


class _StateChangingTap(tapmod.ExactTap):
    """Test-only fault injection: the tap read consumes a training RNG stream."""

    def _serve_table(self, trainer):
        torch.rand(1, generator=trainer.latent_generator)
        return super()._serve_table(trainer)


@needs_media
def test_tap_state_change_is_error_not_blocked():
    out = fresh("r8a-faulty-tap-p3")
    cell = rev.run(["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", "3",
                    "--log", "test_tap__r8a-faulty-tap-p3"], tap_class=_StateChangingTap)
    assert cell["status"] == "ERROR" and "TapInterferenceError" in cell["reason"]
    assert json.loads((out / "exact-tap.json").read_text())["status"] == "ERROR"


def _evaluator():
    evaluator, missing = rev.load_evaluator()
    if evaluator is None:
        pytest.skip(missing)
    return evaluator


def _trainer_digest(path):
    from experiments.forge.state import state_digest
    state = torch.load(path, weights_only=False)
    return state_digest({k: state[k] for k in ("trainer", "data_rng", "generator_data_rng", "batch_sequence_sha256",
                                               "completed_steps")}), state["phase_receipts"]


@needs_media
def test_hold_prerequisite_exact_gate_pass_training_untouched():
    _evaluator()
    out = fresh("r8h-unified_v20-p12-force6")
    card = write_card("permissive", PERMISSIVE)
    cell = rev.run(["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", str(out), "--steps", "12",
                    "--card", str(card), "--test-force-prereq-step", "6", "--log", "test_tap__r8h-p12-force6"])
    assert cell["status"] == "INCOMPLETE" and cell["execution_status"] == "COMPLETE", cell["reason"]
    assert cell["hold_prerequisite"]["passed"] is True and cell["hold_prerequisite"]["step"] == 6
    assert cell["card"]["file_sha256"] == common.sha256_file(card)
    prereq = json.loads((out / "hold-prerequisite.json").read_text())
    assert prereq["forced_test_step"] and prereq["state_unchanged"] and prereq["law"] == "exact acquisition joint gate"
    assert prereq["exact_metrics"]["source"] == "exact_table" and prereq["exact_metrics"]["identity"] == common.ID_R8A
    tables = np.load(out / "hold-prerequisite-table.npz")
    assert common.table_sha256(tables["prereq6"]) == prereq["table_sha256"]
    # The prerequisite read at update 6 sees the same served table as the check at update 6.
    tap = json.loads((out / "exact-tap.json").read_text())
    assert {c["step"]: c["table_sha256"] for c in tap["checks"]}[6] == prereq["table_sha256"]
    digest, receipts = _trainer_digest(out / "host/final-state.pt")
    assert receipts["6"]["passed"] is True and receipts["6"]["failed_bounds"] == []
    # Training untouched: identical to the untapped master api-ring8-hold host on the same prefix.
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit.api_run import run_case
    base = fresh("r8h-unified_v20-p12-master-untapped")
    master = run_case(contract.discover()["api-ring8-hold"], base / "host", device="cpu", recipe_name="unified_v20",
                      steps=12, seed=0)
    ours = json.loads((out / "host/receipt.json").read_text())
    master_digest, master_receipts = _trainer_digest(base / "host/final-state.pt")
    assert digest == master_digest and master_receipts == {}
    assert ours["reproducibility"]["batch_sequence_sha256"] == master["reproducibility"]["batch_sequence_sha256"]
    assert [o["metrics"] for o in ours["observations"]] == [o["metrics"] for o in master["observations"]]


@needs_media
def test_hold_prerequisite_exact_gate_fail_is_prereq_fail():
    _evaluator()
    out = fresh("r8h-unified_v20-p10-force4-fail")
    cell = rev.run(["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", str(out), "--steps", "10",
                    "--card", str(write_card("impossible", IMPOSSIBLE)), "--test-force-prereq-step", "4",
                    "--log", "test_tap__r8h-p10-force4-fail"])
    assert cell["status"] == "PREREQ_FAIL" and "1-hq <= -1.0" in cell["reason"]
    assert cell["completed_updates"] == 4 and cell["execution_status"] == "ERROR"   # the host stops, as master does
    prereq = json.loads((out / "hold-prerequisite.json").read_text())
    assert prereq["passed"] is False and prereq["state_unchanged"]
    assert "PASS" not in (out / "cell.json").read_text()


@needs_media
def test_g1d_runner_captures_4096_raw_draws_per_check():
    import run_g1d_v3 as rg
    out = fresh("g1d-unified_v20-p10")
    cell = rg.run(["--recipe", "unified_v20", "--out", str(out), "--steps", "10", "--log", "test_tap__g1d-p10"])
    assert cell["status"] == "INCOMPLETE" and cell["execution_status"] == "COMPLETE" and cell["cohort"] == "continuous"
    steps = cell["observation_steps"]
    assert steps == list(range(11)) and cell["raw_draws"]["steps"] == steps and cell["raw_draws"]["pad_zero"]
    assert cell["raw_draws"]["n"] == [4096] and cell["raw_draws"]["sha256"] == common.sha256_file(out / "raw-draws.npz")
    law = cell["served_law"]["first"]
    assert law["prior_class"].endswith("MoGParticlePrior") and abs(law["sigma"] - .025) < 1e-7
    assert law["dv12"] is False and law["served_source"] == "fast" and cell["served_law"]["constant"]
    raw, obs = np.load(out / "raw-draws.npz"), np.load(out / "host/observations.npz")
    meta = json.loads((out / "raw-draws.json").read_text())
    edges = np.linspace(-2., 5., 57)
    for check in meta["checks"]:
        x = raw[check["key"]]
        assert x.shape == (4096, 1) and x.dtype == np.float32
        assert common.table_sha256(x) == check["draws_sha256"]
        # The captured draws are the ones the host scored/displayed (A0 check: host histogram from the same draws).
        density = np.histogram(x[:, 0], edges)[0] / len(x) / np.diff(edges)
        assert np.array_equal(density, obs[f"step{check['step']}_view0_samples"])
    assert Gaussian1DFixture.observe is G1D_OBSERVE and VectorFixture.observe is CLASS_OBSERVE


# ---------------------------------------------------------------- amendment B-0 (DIVERGED)
import types  # noqa: E402

from lib import served_pins  # noqa: E402

HOST_REFUSAL = "API execution or metric error: ValueError: the vector gate needs nonempty, finite row-major points"
STEP_ERROR = "ValueError: nonfinite direction_blend protected gradient"
STEP_HEAD = "API execution or metric error: " + STEP_ERROR


def _nan_output_layer(fixture):
    """Deliberate damage (test-only): the generator's output layer weights become NaN."""
    layer = [m for m in fixture.trainer.G.modules() if isinstance(m, torch.nn.Linear)][-1]
    with torch.no_grad():
        layer.weight.fill_(float("nan"))


def _ring8_fixture(recipe="unified_v20"):
    from benchmarks.toy_audit import api_contract as contract
    return contract.build(contract.discover()["api-ring8-acquire"], device="cpu", seed=0, recipe_name=recipe,
                          max_steps=2)


class _UnscoredObserve(VectorFixture):
    """Test-only host whose observe returns the served draws WITHOUT master's scoring (a host that accepts NaN)."""

    @torch.no_grad()
    def observe(self, n=1024, seed=713):
        samples = self.trainer.sample(n, generator=torch.Generator(device=self.device).manual_seed(seed),
                                      output_noise=False).detach().cpu()
        return {"metrics": {}, "passed": False, "failed_bounds": [], "views": [{"samples": samples}]}


class _FaultyObserve(VectorFixture):
    """Test-only host whose observe raises an infrastructure error (the served table stays finite)."""

    def observe(self, n=1024, seed=713):
        raise RuntimeError("deliberate infrastructure fault in observe")


def test_membership_is_never_computed_on_a_nonfinite_table():
    table = np.zeros((4, 2), np.float32)
    table[1, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite served table"):
        tapmod.membership(np.zeros((3, 2)), table)


def test_exact_read_reports_a_nonfinite_table_after_verified_pins():
    fixture = _ring8_fixture()
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b0-read"), identity=common.ID_R8A)
    finite = tap.exact_read(fixture, None)
    assert finite["nonfinite"] is False
    _nan_output_layer(fixture)
    read = tap.exact_read(fixture, None)
    assert read["nonfinite"] is True and read["membership"] is None and not np.isfinite(read["table"]).all()
    assert read["table_sha256"] == common.table_sha256(read["table"])
    assert served_pins.tap_pin_failures(read["pins"], 256) == []
    assert tap.exact_read(fixture, np.full((8, 2), np.nan))["membership"] is None    # never measured


def test_host_refusal_of_a_nonfinite_table_is_recorded_not_blocked():
    """Master's ring8 observe refuses NaN points (score_case ValueError): the tap records the check (stopped_by
    host, membership null, table saved) and re-raises master's error unchanged; status DIVERGED, no TapPinError."""
    out = fresh("b0-host-refusal")
    fixture = _ring8_fixture()
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=out, identity=common.ID_R8A)
    tap.attach(fixture)
    _nan_output_layer(fixture)
    with pytest.raises(ValueError, match="finite row-major points"):
        fixture.observe(n=64, seed=2)
    assert tap.blocked is None and tap.error is None and tap.diverged == 0 and tap.status() == "DIVERGED"
    last = tap.checks[-1]
    assert last["nonfinite"] is True and last["stopped_by"] == "host" and "finite row-major" in last["host_error"]
    assert last["membership_max_ratio"] is None and last["membership_reason"] == served_pins.NONFINITE_MEMBERSHIP_REASON
    doc = json.loads((out / "exact-tap.json").read_text())
    assert doc["diverged_step"] == 0 and len(doc["checks"]) == 1 and doc["status"] == "DIVERGED"
    tables = np.load(out / "exact-tables.npz")
    assert not np.isfinite(tables[last["table_key"]]).all()
    assert common.table_sha256(tables[last["table_key"]]) == last["table_sha256"]
    with pytest.raises(RuntimeError, match="after the recorded divergence"):
        fixture.observe(n=64, seed=3)                                  # nothing is checked after a divergence
    assert tap.status() == "ERROR"


def test_tap_stops_a_host_that_accepts_nonfinite_points():
    out = fresh("b0-tap-stop")
    fixture = _ring8_fixture()
    fixture.__class__ = _UnscoredObserve
    _nan_output_layer(fixture)
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=out, identity=common.ID_R8A)
    tap.attach(fixture)
    with pytest.raises(served_pins.ServedOutputDiverged, match="non-finite served table at update 0"):
        fixture.observe(n=64, seed=1)
    assert tap.checks[-1]["stopped_by"] == "tap" and tap.diverged == 0 and tap.blocked is None
    tap.close()
    doc = json.loads((out / "exact-tap.json").read_text())
    assert doc["status"] == "CLOSED"
    assert served_pins.tap_document_failures(doc, 256, diverged=True) == []
    assert any("diverged_step" in p or "non-finite" in p for p in served_pins.tap_document_failures(doc, 256))


def test_host_refusal_with_a_finite_table_stays_an_error():
    out = fresh("b0-finite-refusal")
    fixture = _ring8_fixture()
    fixture.__class__ = _FaultyObserve
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=out, identity=common.ID_R8A)
    tap.attach(fixture)
    with pytest.raises(RuntimeError, match="deliberate infrastructure fault"):
        fixture.observe(n=64, seed=1)
    assert tap.checks == [] and tap.diverged is None and tap.host_refusal["served_table_finite"] is True


def test_pin_failure_at_a_nonfinite_check_stays_blocked():
    """Pins are checked before finiteness: a DV12 recipe with a NaN output layer is BLOCKED, never DIVERGED."""
    fixture = _ring8_fixture("atlas")
    _nan_output_layer(fixture)
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b0-pin-blocked"), identity=common.ID_R8A)
    tap.attach(fixture)
    with pytest.raises(Exception):
        fixture.observe(n=64, seed=1)
    assert tap.blocked and "DV12" in tap.blocked and tap.diverged is None and tap.checks == []


# ---- runner _status (synthetic receipts and tap state; no training)
def _live_pins():
    pins, failures = tapmod.served_law_pins(_ring8_fixture(), 256)
    assert failures == []
    return pins


def _fake_tap(pins, steps=(0, 2, 3), diverged=True, stopped_by="host", **over):
    checks = [{"step": s, "nonfinite": False, "pins": pins} for s in steps[:-1]]
    last = {"step": steps[-1], "pins": pins, "nonfinite": diverged, "stopped_by": stopped_by,
            "table_key": f"step{steps[-1]}", "table_sha256": "a" * 64, "served_source": "fast",
            "membership_max_dev": None, "membership_max_ratio": None, "membership_draws": None,
            "membership_reason": served_pins.NONFINITE_MEMBERSHIP_REASON,
            "host_error": HOST_REFUSAL[len(served_pins.RECEIPT_ERROR_PREFIX):] if stopped_by == "host" else None}
    if stopped_by == "step":
        last.update(table_key=f"stop{steps[-1]}", protocol_check=False, stopped_in_update=steps[-1] + 1,
                    host_error=STEP_ERROR)
    checks.append(last)
    tap = types.SimpleNamespace(blocked=None, error=None, diverged=steps[-1] if diverged else None, checks=checks,
                                rows=256)
    for k, v in over.items():
        setattr(tap, k, v)
    return tap


def _receipt(completed=3, observed=(0, 2), head=HOST_REFUSAL, status="ERROR"):
    return {"status": status, "completed_updates": completed, "observations": [{"step": s} for s in observed],
            "failed_bounds": [head]}


def _status(receipt, tap, prereq=None, identity=common.ID_R8A, prefix=False):
    return rev._status(receipt, tap, prereq, prefix, types.SimpleNamespace(identity=identity),
                       {"default_steps": 1200})


def test_runner_status_diverged_unit():
    pins = _live_pins()
    status, reason = _status(_receipt(), _fake_tap(pins))
    assert status == "DIVERGED"
    assert reason == ("non-finite served table at update 3 (exact validity FAIL); host refused non-finite points: "
                      + HOST_REFUSAL)
    assert _status(_receipt(), _fake_tap(pins), prefix=True)[0] == "DIVERGED"              # a prefix control too
    tap_stop = _status(_receipt(head="API execution or metric error: ServedOutputDiverged: x"),
                       _fake_tap(pins, stopped_by="tap"))
    assert tap_stop[0] == "DIVERGED" and "the exact tap stopped the run" in tap_stop[1]
    # hold: before and after the prerequisite alike
    before = types.SimpleNamespace(record=None, error=None, step_at=1200)
    after = types.SimpleNamespace(record={"passed": True, "step": 2}, error=None, step_at=2)
    assert _status(_receipt(), _fake_tap(pins), before, common.ID_R8H)[0] == "DIVERGED"
    assert _status(_receipt(), _fake_tap(pins), after, common.ID_R8H)[0] == "DIVERGED"


def test_runner_status_non_diverged_unit():
    pins = _live_pins()
    assert _status(_receipt(), _fake_tap(pins, blocked="prior.code_law='grid'"))[0] == "BLOCKED"
    bad_pins = dict(pins, prior_code_law="grid")
    for label, receipt, tap in (
            ("forged pins", _receipt(), _fake_tap(bad_pins)),
            ("tap error", _receipt(), _fake_tap(pins, error="RuntimeError: x")),
            ("finite last check", _receipt(), _fake_tap(pins, diverged=False)),
            ("completed != S", _receipt(completed=4), _fake_tap(pins)),
            ("missing observation", _receipt(observed=(0,)), _fake_tap(pins)),
            ("receipt INCOMPLETE", _receipt(status="INCOMPLETE"), _fake_tap(pins))):
        status, _ = _status(receipt, tap)
        assert status in ("ERROR", "INCOMPLETE") and status != "DIVERGED", label


# ---- gaussian1d (master refuses non-finite draws; the capture reproduces them)
def _g1d_damage_capture(mode, k):
    import run_g1d_v3 as rg

    class DamageCapture(rg.RawCapture):
        """Test-only: after update k the output layer becomes NaN (mode nan) or step raises (mode raise)."""

        def attach(self, fixture):
            fixture = super().attach(fixture)
            inner = fixture.step

            def step(self_fixture):
                out = inner()
                if self_fixture.completed_steps == k:
                    if mode == "nan":
                        _nan_output_layer(self_fixture)
                    else:
                        raise RuntimeError(f"deliberate infrastructure fault after update {k}")
                return out
            fixture.step = types.MethodType(step, fixture)
            return fixture
    return DamageCapture


@needs_media
def test_g1d_divergence_is_recorded_from_masters_refusal():
    import run_g1d_v3 as rg
    out = fresh("g1d-b0-nan-p6-k3")
    cell = rg.run(["--recipe", "unified_v20", "--out", str(out), "--steps", "6", "--log", "test_tap__g1d-b0-nan"],
                  capture_class=_g1d_damage_capture("nan", 3))
    assert cell["status"] == "DIVERGED" and cell["execution_status"] == "ERROR", cell["reason"]
    assert cell["completed_updates"] == 3 and cell["diverged"]["step"] == 3
    assert cell["reason"].startswith("non-finite served draws at update 3 (exact validity FAIL); host refused")
    assert rg.MASTER_NONFINITE_REFUSAL in cell["reason"]
    meta = json.loads((out / "raw-draws.json").read_text())
    last = meta["checks"][-1]
    assert meta["diverged_step"] == 3 and last["nonfinite"] is True and last["reproduced"] is True
    x = np.load(out / "raw-draws.npz")[last["key"]]
    assert x.shape == (4096, 1) and not np.isfinite(x).all() and common.table_sha256(x) == last["draws_sha256"]
    assert [c["step"] for c in meta["checks"][:-1]] == cell["observation_steps"] == [0, 1, 2]
    raised = rg.run(["--recipe", "unified_v20", "--out", str(fresh("g1d-b0-raise-p6-k3")), "--steps", "6",
                     "--log", "test_tap__g1d-b0-raise"], capture_class=_g1d_damage_capture("raise", 3))
    assert raised["status"] == "ERROR" and "deliberate infrastructure fault" in raised["reason"]


@needs_media
def test_g1d_reproduction_law_matches_the_scored_draws_bitwise():
    """The refusal path reproduces master's scored draws (api_vectors.py:1173-1181). On finite checks the
    reproduction equals the draws master scored, bit for bit, and leaves the fixture state unchanged."""
    import run_g1d_v3 as rg
    from benchmarks.toy_audit.api_run import isolated_evaluation
    from experiments.forge.state import state_digest
    seen = []

    class CheckingCapture(rg.RawCapture):
        def record(self, fixture, out, n, seed):
            super().record(fixture, out, n, seed)
            with isolated_evaluation():
                d0 = state_digest(fixture.state_dict())
                x = self.reproduce(fixture, n, seed)
                d1 = state_digest(fixture.state_dict())
            seen.append((np.array_equal(x, self.draws[self.checks[-1]["key"]]), d0 == d1, x.shape))

    cell = rg.run(["--recipe", "unified_v20", "--out", str(fresh("g1d-b0-reproduce-p3")), "--steps", "3",
                   "--log", "test_tap__g1d-b0-reproduce"], capture_class=CheckingCapture)
    assert cell["status"] == "INCOMPLETE" and len(seen) == 4
    assert all(eq and same and shape == (4096, 1) for eq, same, shape in seen)


# ---- fixer (B-0): in-update stop (the host's step() raises; post-failure read of the served table)
class _FaultyStep(VectorFixture):
    """Test-only host whose step raises an infrastructure error at its entry (the served table stays finite)."""

    def step(self):
        raise RuntimeError("deliberate infrastructure fault in step")


def test_step_failure_with_a_nonfinite_served_table_is_an_in_update_stop():
    """unified_v20's own guard raises inside update 2 after the output layer went NaN at a non-check point: the tap
    reads the served table after the failure (pins verified) and records the in-update stop at completed update 1."""
    out = fresh("b0fix-step-stop")
    fixture = _ring8_fixture()
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=out, identity=common.ID_R8A)
    tap.attach(fixture)
    fixture.observe(n=64, seed=1)                                      # check 0 (finite)
    fixture.step()
    _nan_output_layer(fixture)
    with pytest.raises(ValueError, match="nonfinite direction_blend protected gradient"):
        fixture.step()                                                  # re-raised unchanged
    assert fixture.completed_steps == 1 and tap.diverged == 1 and tap.blocked is None and tap.error is None
    last = tap.checks[-1]
    assert [c["step"] for c in tap.checks] == [0, 1] and last["stopped_by"] == "step"
    assert last["table_key"] == "stop1" and last["protocol_check"] is False and last["stopped_in_update"] == 2
    assert last["host_error"] == STEP_ERROR and last["membership_max_ratio"] is None
    assert served_pins.nonfinite_check_failures(served_pins.TAP_SCHEMA, last, 256) == []
    tap.close()
    doc = json.loads((out / "exact-tap.json").read_text())
    assert doc["diverged_step"] == 1 and doc["step_stop"] is None
    assert served_pins.tap_document_failures(doc, 256, diverged=True) == []
    assert served_pins.tap_document_failures(doc, 256)
    table = np.load(out / "exact-tables.npz")["stop1"]
    assert not np.isfinite(table).all() and common.table_sha256(table) == last["table_sha256"]
    receipt = _receipt(completed=1, observed=(0,), head=STEP_HEAD)
    status, reason = _status(receipt, tap)
    assert status == "DIVERGED" and reason == ("non-finite served table at update 1 (exact validity FAIL); the run "
                                               "stopped inside update 2: " + STEP_HEAD)


def test_step_failure_with_a_finite_served_table_stays_an_error():
    fixture = _ring8_fixture()
    fixture.__class__ = _FaultyStep
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b0fix-step-finite"), identity=common.ID_R8A)
    tap.attach(fixture)
    with pytest.raises(RuntimeError, match="deliberate infrastructure fault in step"):
        fixture.step()
    assert tap.diverged is None and tap.checks == [] and tap.blocked is None and tap.error is None
    assert tap.step_stop["served_table_finite"] is True and tap.step_stop["stopped_in_update"] == 1


def test_step_failure_with_failing_pins_is_noted_never_blocked():
    """The post-failure read is not a protocol check: a pin failure there leaves the run ERROR (not BLOCKED)."""
    class PinFailTap(tapmod.ExactTap):
        def exact_read(self, fixture, draws):
            raise tapmod.TapPinError("synthetic pin failure at the post-failure read")

    fixture = _ring8_fixture()
    fixture.__class__ = _FaultyStep
    _nan_output_layer(fixture)
    tap = PinFailTap(rows=256, dim=2, out_dir=fresh("b0fix-step-pins"), identity=common.ID_R8A)
    tap.attach(fixture)
    with pytest.raises(RuntimeError, match="deliberate infrastructure fault in step"):
        fixture.step()
    assert tap.blocked is None and tap.diverged is None and tap.status() == "RECORDING"
    assert tap.step_stop["pin_failure"] == "synthetic pin failure at the post-failure read"


def test_runner_status_in_update_stop_and_marker_rule_unit():
    pins = _live_pins()
    status, reason = _status(_receipt(head=STEP_HEAD), _fake_tap(pins, stopped_by="step"))
    assert status == "DIVERGED" and reason.endswith("the run stopped inside update 4: " + STEP_HEAD)
    before = types.SimpleNamespace(record=None, error=None, step_at=1200)
    assert _status(_receipt(head=STEP_HEAD), _fake_tap(pins, stopped_by="step"), before, common.ID_R8H)[0] == "DIVERGED"
    # Fixer finding: the receipt head must be the recorded stop (the scorer's rule), else the cell stays ERROR.
    other = "API execution or metric error: RuntimeError: unrelated failure"
    for label, receipt, tap in (
            ("host stop, non-refusal head", _receipt(head=other), _fake_tap(pins)),
            ("host stop, refusal text but not the recorded error",
             _receipt(head="API execution or metric error: KeyError: " + served_pins.MASTER_NONFINITE_REFUSAL),
             _fake_tap(pins)),
            ("tap stop, non-ServedOutputDiverged head", _receipt(head=other), _fake_tap(pins, stopped_by="tap")),
            ("step stop, another exception", _receipt(head=other), _fake_tap(pins, stopped_by="step")),
            ("step stop, refusal head", _receipt(), _fake_tap(pins, stopped_by="step")),
            ("unknown stopper", _receipt(), _fake_tap(pins, stopped_by="guard"))):
        status, _ = _status(receipt, tap)
        assert status == "ERROR", label


@needs_media
def test_g1d_in_update_stop_is_recorded_and_a_finite_one_stays_error():
    """g1d through real master run_case (6-update prefix): NaN damage at the entry of update 4 makes unified_v20's
    guard raise inside it; the capture reproduces the check draws after the failure (non-finite) -> DIVERGED at 3."""
    import run_g1d_v3 as rg

    class FaultVector(VectorFixture):
        """Test-only: master's step raises entering update 4 (below RawTap in the MRO, so inside the host step)."""

        def step(self):
            if self.completed_steps == 3:
                raise RuntimeError("deliberate infrastructure fault entering update 4")
            return super().step()

    class FaultyTapped(Gaussian1DFixture, rg.RawTap, FaultVector):
        pass

    def capture_class(mode):
        class InStepDamage(rg.RawCapture):
            def attach(self, fixture):
                fixture = super().attach(fixture)
                if mode != "nan":
                    fixture.__class__ = FaultyTapped
                    return fixture
                inner = fixture.step

                def step(self_fixture):
                    if self_fixture.completed_steps == 3:
                        _nan_output_layer(self_fixture)       # unified_v20's guard then raises inside update 4
                    return inner()
                fixture.step = types.MethodType(step, fixture)
                return fixture
        return InStepDamage

    out = fresh("g1d-b0fix-instep-nan-p6")
    cell = rg.run(["--recipe", "unified_v20", "--out", str(out), "--steps", "6", "--log", "test_tap__g1d-b0fix-nan"],
                  capture_class=capture_class("nan"))
    assert cell["status"] == "DIVERGED" and cell["completed_updates"] == 3, cell["reason"]
    assert cell["diverged"]["stopped_by"] == "step" and cell["diverged"]["protocol_check"] is False
    assert "the run stopped inside update 4" in cell["reason"]
    meta = json.loads((out / "raw-draws.json").read_text())
    last = meta["checks"][-1]
    assert [c["step"] for c in meta["checks"]] == [0, 1, 2, 3, 3] and last["key"] == "stop3_view0_samples"
    x = np.load(out / "raw-draws.npz")[last["key"]]
    assert x.shape == (4096, 1) and not np.isfinite(x).all() and common.table_sha256(x) == last["draws_sha256"]
    raised = rg.run(["--recipe", "unified_v20", "--out", str(fresh("g1d-b0fix-instep-raise-p6")), "--steps", "6",
                     "--log", "test_tap__g1d-b0fix-raise"], capture_class=capture_class("raise"))
    assert raised["status"] == "ERROR" and "deliberate infrastructure fault" in raised["reason"]
    meta = json.loads((PREFIX / "g1d-b0fix-instep-raise-p6" / "raw-draws.json").read_text())
    assert meta["diverged_step"] is None and meta["step_stop"]["reproduced_draws_finite"] is True


# ---- amendment B-1: BLOCK failure lists and classes (no training)
def test_tap_pin_error_failures_and_runner_blocked_evidence():
    single = tapmod.TapPinError("served draw not a table row: 1/4 draws, max_dev=0.1")
    assert single.failures == [single.reason]
    joined = tapmod.TapPinError("a; b", {"x": 1}, ["a", "b"])
    assert joined.failures == ["a", "b"] and joined.reason == "a; b"
    tap = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b1-set-blocked"), identity=common.ID_R8A)
    dv12 = served_pins.tap_pin_failures(dict(_live_pins(), recipe_continuous_policy="dv12",
                                             policy_controller="x.DataDriftController"), 256)
    tap.set_blocked(tapmod.TapPinError("; ".join(dv12 + [single.reason]), None, dv12 + [single.reason]))
    assert tap.blocked_pin_classes == [["config", dv12[0]], ["runtime", single.reason]] and tap.status() == "BLOCKED"
    evidence = rev.blocked_pin_evidence({"failed_bounds": ["x"]}, tap)
    assert evidence["blocked_failures"] == dv12 + [single.reason] and evidence["blocked_failures_source"] == "exact tap"
    host = rev.blocked_pin_evidence({"failed_bounds": ["API execution or metric error: UnsupportedRecipeOverrides: z"]},
                                    None)
    assert host["blocked_pin_classes"] == [["runtime", "API execution or metric error: UnsupportedRecipeOverrides: z"]]


# ---- fixer (B-1) extension: master build refusal of a declared served-law configuration (no training)
ROUTED_BUILD_HEAD = served_pins.build_refusal_head("routed")
OTHER_BUILD_HEAD = ("API execution or metric error: ValueError: GANTrainer supports unconditional scalar GANs with "
                    "particle priors and no encoder")


def _refusal_receipt(head=ROUTED_BUILD_HEAD, **over):
    return dict({"status": "ERROR", "completed_updates": 0, "observations": [], "recipe": None,
                 "failed_bounds": [head]}, **over)


def test_build_refusal_evidence_unit(monkeypatch):
    """Only master's exact routed-row refusal, with zero updates / no observation / no resolved recipe, a tap that
    never attached, and a declaration implying routed rows, maps to a config BLOCK; everything else stays ERROR."""
    def tap():
        return tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b1fix-refusal-unit"), identity=common.ID_R8A)
    failures, head, decl = rev.build_refusal_evidence(_refusal_receipt(), tap(), "e22_routed")
    assert head == ROUTED_BUILD_HEAD and decl["row_policy"] == "routed_paired" and decl["name"] == "e22_routed"
    assert failures == served_pins.build_refusal_failures(head, decl) and len(failures) == 1
    assert served_pins.classify_pin_failures(failures) == [("config", failures[0])]
    attached = tap()
    attached.fixture = object()
    for label, receipt, t, name in (
            ("declaration has independent rows", _refusal_receipt(), tap(), "e22"),
            ("another master build error", _refusal_receipt(OTHER_BUILD_HEAD), tap(), "e22_routed"),
            ("head with a suffix", _refusal_receipt(ROUTED_BUILD_HEAD + " (x)"), tap(), "e22_routed"),
            ("updates completed", _refusal_receipt(completed_updates=1), tap(), "e22_routed"),
            ("an observation", _refusal_receipt(observations=[{"step": 0}]), tap(), "e22_routed"),
            ("a resolved recipe", _refusal_receipt(recipe={"name": "e22_routed"}), tap(), "e22_routed"),
            ("receipt INCOMPLETE", _refusal_receipt(status="INCOMPLETE"), tap(), "e22_routed"),
            ("tap attached", _refusal_receipt(), attached, "e22_routed"),
            ("no tap", _refusal_receipt(), None, "e22_routed")):
        assert rev.build_refusal_evidence(receipt, t, name) is None, label
    monkeypatch.setattr(served_pins, "BUILD_REFUSALS", {})                  # mapping withdrawn: stays ERROR
    assert rev.build_refusal_evidence(_refusal_receipt(), tap(), "e22_routed") is None


def test_set_build_refusal_records_and_status_unit():
    out = fresh("b1fix-set-refusal")
    t = tapmod.ExactTap(rows=256, dim=2, out_dir=out, identity=common.ID_R8A)
    failures, head, decl = rev.build_refusal_evidence(_refusal_receipt(), t, "e22_routed")
    with pytest.raises(RuntimeError, match="do not follow"):
        t.set_build_refusal(["routed control active: recipe.row_policy='x'"], head, decl)
    t.set_build_refusal(failures, head, decl)
    t.close()
    doc = json.loads((out / "exact-tap.json").read_text())
    assert doc["status"] == "BLOCKED" and doc["blocked_source"] == served_pins.BUILD_REFUSAL_SOURCE
    assert doc["blocked_pins"] is None and doc["case"] is None and doc["recipe"] is None and doc["checks"] == []
    assert doc["build_refusal"]["receipt_head"] == head and doc["build_refusal"]["category"] == "routed"
    assert doc["build_refusal"]["declared_recipe"] == decl and doc["blocked_pin_classes"] == [["config", failures[0]]]
    status, reason = _status(_refusal_receipt(), t)
    assert status == "BLOCKED" and reason == f"master build refusal: {failures[0]}"
    evidence = rev.blocked_pin_evidence(_refusal_receipt(), t)
    assert evidence["blocked_failures_source"] == "master build refusal" and evidence["blocked_failures"] == failures
    with pytest.raises(RuntimeError, match="never attached"):
        t.set_build_refusal(failures, head, decl)                          # single use: already blocked
    pin = tapmod.ExactTap(rows=256, dim=2, out_dir=fresh("b1fix-pin-source"), identity=common.ID_R8A)
    pin.set_blocked(tapmod.TapPinError("x"))
    assert pin.blocked_source == served_pins.TAP_PIN_SOURCE


@needs_media
def test_e22_routed_master_build_refusal_is_blocked_and_other_build_errors_stay_error():
    """Real master runs (0 updates: master refuses to construct the host). e22_routed (routed rows) -> BLOCKED with a
    config-class routed failure recorded by the never-attached tap; ddgan (model family, not a declared served-law
    configuration) -> ERROR, no BLOCK. Nothing trains and nothing is scored."""
    out = fresh("b1fix-r8a-e22_routed-p2")
    cell = rev.run(["--identity", common.ID_R8A, "--recipe", "e22_routed", "--out", str(out), "--steps", "2",
                    "--log", "test_tap__b1fix-r8a-e22_routed-p2"])
    assert cell["status"] == "BLOCKED" and cell["reason"].startswith("master build refusal: routed control active")
    assert cell["completed_updates"] == 0 and cell["execution_status"] == "ERROR" and cell["recipe"] is None
    assert cell["blocked_failures_source"] == "master build refusal"
    doc = json.loads((out / "exact-tap.json").read_text())
    receipt = json.loads((out / "host" / "receipt.json").read_text())
    assert receipt["failed_bounds"][0] == ROUTED_BUILD_HEAD and receipt["completed_updates"] == 0
    assert doc["blocked_source"] == served_pins.BUILD_REFUSAL_SOURCE and doc["blocked_failures"] == cell["blocked_failures"]
    assert doc["blocked_pin_classes"] == cell["blocked_pin_classes"] == [["config", doc["blocked_failures"][0]]]
    assert not (out / "exact-tables.npz").exists() and "PASS" not in (out / "exact-tap.json").read_text()
    other = fresh("b1fix-r8a-ddgan-p2")
    cell = rev.run(["--identity", common.ID_R8A, "--recipe", "ddgan", "--out", str(other), "--steps", "2",
                    "--log", "test_tap__b1fix-r8a-ddgan-p2"])
    doc = json.loads((other / "exact-tap.json").read_text())
    assert cell["status"] == "ERROR" and cell["reason"] == OTHER_BUILD_HEAD and "blocked_failures" not in cell
    assert doc["status"] == "CLOSED" and doc["blocked_source"] is None and doc["build_refusal"] is None

"""Tests for the H1 host and run-once runner (policy v3 step A, builder B4).

Binding decisions: D3 (H1 host = ring8 host with 1-D output/critic input), D1 (run once; allocation masses),
D4 (sustained exact gate), D7 (served-law pins; recipe named explicitly). Spec: v3/SPEC-A.md section 4.3.

Hard rules (SPEC-A section 0): no H1 training (Line3Fixture.step is never called; an autouse guard makes any call
fail), no H1 run (run_h1.run is only exercised on refusal/preflight paths that stop before the lock), no declared
reference value is computed (H1 cards and metrics here are synthetic numbers; the observe test binds a synthetic
scorer), training only as <=100-update prefixes of the master ring8 case. Locks live in pytest temp directories.
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest
import torch

V3 = Path(__file__).resolve().parents[1]
if str(V3 / "lib") not in sys.path:
    sys.path.insert(0, str(V3 / "lib"))
import common  # noqa: E402

common.ensure_master_on_path()
torch.set_num_threads(1)

import h1_host  # noqa: E402
from benchmarks.toy_audit import api_contract as contract  # noqa: E402
from benchmarks.toy_audit import api_run  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture  # noqa: E402
from experiments.forge.state import state_digest  # noqa: E402

_spec = importlib.util.spec_from_file_location("run_h1", V3 / "run" / "run_h1.py")
run_h1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_h1)

RING8 = "api-ring8-acquire"
MEDIA = importlib.util.find_spec("matplotlib") is not None and importlib.util.find_spec("PIL") is not None
PARITY_LOG = V3 / "logs" / "test-h1-runner-parity.log"


@pytest.fixture(autouse=True)
def no_h1_training(monkeypatch):
    """Safety net: any Line3Fixture.step call or H1 build/run from run_h1 fails the test immediately."""
    def forbidden(*args, **kwargs):
        raise AssertionError("H1 training/run attempted in step A")
    monkeypatch.setattr(h1_host.Line3Fixture, "step", forbidden)
    real_build = h1_host.build_line3

    def guarded_build(*args, **kwargs):
        if not kwargs.get("construction_only"):
            raise AssertionError("non-construction-only H1 build attempted in step A")
        return real_build(*args, **kwargs)
    monkeypatch.setattr(h1_host, "build_line3", guarded_build)
    yield


def _ring8_case():
    return contract.discover()[RING8]


def _ring8(recipe="unified_v20", max_steps=None):
    return contract.build(_ring8_case(), device="cpu", seed=0, recipe_name=recipe, max_steps=max_steps)


def _synthetic_card(taus=None, layout="gap_v3"):
    """A structurally complete H1 card with SYNTHETIC thresholds (never derived from any reference value)."""
    taus = taus or {"mass_tv": 0.05, "min_mass_ratio": 0.20, "comp_w1": 0.30, "comp_ks": 0.10,
                    "outlier_mass": 0.02, "mix_ks": 0.05}
    lattice_m = {"kind": "multiples", "step": 1 / 256}
    gates = [
        {"metric": "mass_tv", "op": "<=", "class": "mass", "badness": "x", "eps_g": None, "lattice": lattice_m,
         "catches": ["tv0.10"]},
        {"metric": "min_mass_ratio", "op": ">=", "class": "mass", "badness": "1-x", "eps_g": None,
         "lattice": {"kind": "ratios", "rows": 256, "alloc": [128, 77, 51]}, "catches": ["collapse_k2"]},
        {"metric": "comp_w1", "op": "<=", "class": "scale", "badness": "x", "eps_g": 0.001, "lattice": None,
         "catches": ["deltas3", "width0.75", "width0.9", "width1.1", "width1.33"]},
        {"metric": "comp_ks", "op": "<=", "class": "scale", "badness": "x", "eps_g": 0.001, "lattice": None,
         "catches": ["shape_swap", "edge_blur"]},
        {"metric": "outlier_mass", "op": "<=", "class": "mass", "badness": "x", "eps_g": None, "lattice": lattice_m,
         "catches": ["stray4", "bridge6"]},
        {"metric": "mix_ks", "op": "<=", "class": "scale", "badness": "x", "eps_g": 0.001, "lattice": None,
         "catches": ["gauss_mm"]},
    ]
    defects = {name: {"constructor": "synthetic", "params": {}} for gate in gates for name in gate["catches"]}
    card = {"id": common.ID_H1, "cohort": "atoms", "rows": 256, "dim": 1, "gates": gates, "structural": [],
            "validity": ["rows==256", "sum_w==1", "finite"], "defects": defects,
            "witness": {"constructor": "synthetic", "params": {}}}
    if layout == "gap_v3":     # gap_v3.thresholds_block layout: the admission flag lives in thresholds
        card["thresholds"] = {"gates": {f"{g['metric']}{g['op']}": {"tau": taus[g["metric"]], "zero": 0.0}
                                        for g in gates}, "admitted": True}
    else:                      # other accepted threshold layouts carry the derivation's admission record
        card["thresholds"] = dict(taus) if layout == "flat" else [{"metric": m, "tau": t} for m, t in taus.items()]
        card["admission"] = {"admitted": True}
    return card


def _passing_metrics():
    """Hand-made metric dict (not computed from any table) that passes the synthetic card."""
    return {"valid": True, "rows": 256, "sum_w": 1.0, "cell_masses": [0.5, 0.30078125, 0.19921875],
            "mass_tv": 0.0, "min_mass_ratio": 1.0, "comp_w1": 0.01, "comp_w1_by_k": [0.01, 0.005, 0.002],
            "comp_ks": 0.02, "comp_ks_by_k": [0.02, 0.01, 0.01], "outlier_mass": 0.0, "mix_ks": 0.01}


# ------------------------------------------------------------------------------------------------ case

def test_line3_case_contract():
    case = h1_host.line3_case()
    contract.validate_case(case)
    assert case["id"] == common.ID_H1 and case["kind"] == "line3"
    assert (case["default_steps"], case["batch_size"], case["particles"], case["z_dim"], case["eval_samples"]) == \
        (1200, 128, 256, 4, 4096)
    assert (case["evaluation_observations"], case["terminal_observations"], case["protocol_seed"]) == (24, 5, 0)
    assert case["profile"] == {"init_std": 0.5}
    assert case["host"]["G"] == {"class": "lib.toy_models.SimpleMLPGenerator", "z_dim": 4, "hidden_dim": 96,
                                 "n_hidden": 3, "out_dim": 1}
    assert case["host"]["D"] == {"class": "lib.toy_models.SimpleMLPDiscriminator", "in_dim": 1, "hidden_dim": 96,
                                 "n_hidden": 3, "fourier": 3}
    assert case["law_sha256"] == common.json_sha256(case["law"])
    assert case["law"]["allocation"] == [128, 77, 51]
    assert contract.metric_observations(case) == 24
    json.dumps(case, allow_nan=False)  # state_dict's case digest requires a finite JSON case


def test_declared_law_parameters_match_case():
    pytest.importorskip("line3_law")
    sha = h1_host.check_declared_law()
    assert isinstance(sha, str) and len(sha) == 64


# ----------------------------------------------------------------------------------- construction only

def test_construction_only_matches_master_ring8_prior():
    rng_before = torch.get_rng_state()
    h1 = h1_host.build_line3(recipe_name="unified_v20", construction_only=True)
    assert torch.equal(torch.get_rng_state(), rng_before), "construction must not consume the caller's RNG"
    ring = _ring8("unified_v20")
    assert isinstance(h1, VectorFixture) and type(h1) is h1_host.Line3Fixture
    # Prior z equals the master ring8 fixture's prior z for the same recipe/seed.
    assert h1.trainer.prior.z.shape == (256, 4)
    assert torch.equal(h1.trainer.prior.z.detach(), ring.trainer.prior.z.detach())
    # Recipe dicts equal (nothing excepted).
    assert h1.recipe.to_dict() == ring.recipe.to_dict()
    # Shapes: G out 1, D in 1 (Fourier 3), everything else the ring8 host.
    g_lin = [m for m in h1.trainer.G.modules() if isinstance(m, torch.nn.Linear)]
    r_lin = [m for m in ring.trainer.G.modules() if isinstance(m, torch.nn.Linear)]
    assert [(m.in_features, m.out_features) for m in g_lin] == [(4, 96), (96, 96), (96, 96), (96, 1)]
    assert [(m.in_features, m.out_features) for m in r_lin] == [(4, 96), (96, 96), (96, 96), (96, 2)]
    d_lin = [m for m in h1.trainer.D.modules() if isinstance(m, torch.nn.Linear)]
    assert h1.trainer.D.fourier == 3 and d_lin[0].in_features == 1 + 2 * 3 * 1
    assert [(m.in_features, m.out_features) for m in d_lin[1:]] == [(96, 96), (96, 96), (96, 1)]
    with torch.no_grad():
        assert h1.trainer.G(torch.zeros(3, 4)).shape == (3, 1)
        assert h1.trainer.D(torch.zeros(3, 1)).shape == (3,)
    # Zero updates; inherited state export works on the new kind.
    assert h1.completed_steps == 0 and h1.trainer.completed_steps == 0
    state = h1.state_dict()
    assert state["completed_steps"] == 0 and state["case_id"] == common.ID_H1
    assert h1.card is None and h1.construction_only is True
    # Overrides __init__, step and observe and nothing else (state_dict/load_state_dict inherited).
    overridden = {name for name in vars(h1_host.Line3Fixture) if name in vars(VectorFixture)}
    assert overridden - {"__doc__", "__module__"} == {"__init__", "step", "observe"}


def test_host_refuses_without_card_or_named_recipe():
    case = h1_host.line3_case()
    with pytest.raises(h1_host.H1RefusedError):
        h1_host.Line3Fixture(case, recipe_name="unified_v20")
    with pytest.raises(ValueError):
        h1_host.Line3Fixture(case, recipe_name="auto", construction_only=True)
    with pytest.raises(contract.UnsupportedRecipeOverrides):
        h1_host.Line3Fixture(case, recipe_name="unified_v20", recipe_overrides={"lr_g": 1e-3},
                             construction_only=True)
    bad = dict(case, host=dict(case["host"], D=dict(case["host"]["D"], fourier=2)))
    with pytest.raises(ValueError):
        h1_host.Line3Fixture(bad, recipe_name="unified_v20", construction_only=True)


# --------------------------------------------------------------------------------------- card and gate

@pytest.mark.parametrize("layout", ["gap_v3", "flat", "list"])
def test_card_layouts_parse_identically(layout):
    card = _synthetic_card(layout=layout)
    gates = h1_host.card_gates(card)
    assert [g[0] for g in gates] == list(h1_host.H1_GATES)
    assert dict((g[0], g[3]) for g in gates) == {"mass_tv": 0.05, "min_mass_ratio": 0.20, "comp_w1": 0.30,
                                                 "comp_ks": 0.10, "outlier_mass": 0.02, "mix_ks": 0.05}


def test_card_validation_refuses_malformed_cards():
    def broken(mutate):
        card = _synthetic_card()
        mutate(card)
        with pytest.raises(h1_host.H1RefusedError):
            h1_host.validate_card(card)
    broken(lambda c: c.update(thresholds=None))
    broken(lambda c: c.update(id=common.ID_R8A))
    broken(lambda c: c.update(dim=2))
    broken(lambda c: c.update(admitted=False))
    broken(lambda c: c["gates"].pop())
    broken(lambda c: c["gates"][1].update(badness="x"))          # a >= mass gate must be scored on 1-x
    broken(lambda c: c["gates"][2].update(op=">="))
    broken(lambda c: c["thresholds"]["gates"].pop("mix_ks<="))
    broken(lambda c: c["thresholds"]["gates"]["comp_ks<="].update(tau=float("nan")))


def test_joint_gate_semantics_and_gap_v3_agreement():
    card = _synthetic_card()
    base = _passing_metrics()
    cases = [("pass", base, True)]
    for metric, bad in (("mass_tv", 0.06), ("min_mass_ratio", 0.79), ("comp_w1", 0.31), ("comp_ks", 0.11),
                        ("outlier_mass", 0.03), ("mix_ks", 0.051), ("comp_w1", math.inf), ("mix_ks", math.nan)):
        cases.append((f"{metric}={bad}", dict(base, **{metric: bad}), False))
    cases += [("boundary mass_tv", dict(base, mass_tv=0.05), True),
              ("boundary min_mass_ratio", dict(base, min_mass_ratio=0.8), True),
              ("invalid", dict(base, valid=False), False), ("rows", dict(base, rows=255), False),
              ("sum_w", dict(base, sum_w=1.0 + 1e-9), False), ("missing", {k: v for k, v in base.items()
                                                                          if k != "comp_ks"}, False)]
    try:
        import gap_v3
    except ImportError:
        gap_v3 = None
    for label, metrics, expected in cases:
        passed, failed = h1_host.joint_gate(metrics, card)
        assert passed is expected, (label, failed)
        assert bool(failed) is (not expected)
        if gap_v3 is not None:
            assert gap_v3.joint_gate(card, metrics)["passed"] is expected, label
            assert h1_host.gap_v3_cross_check(metrics, card, passed)["agrees"] is True


def test_flatten_metrics_orders_gates_first():
    flat = h1_host.flatten_metrics(dict(_passing_metrics(), source="ignored-string"))
    assert list(flat)[:6] == list(h1_host.H1_GATES)
    assert flat["cell_masses_2"] == 0.19921875 and flat["comp_ks_by_k_0"] == 0.02 and flat["valid"] is True
    assert "source" not in flat and all(isinstance(v, (bool, int, float)) for v in flat.values())


# ----------------------------------------------------------------------------------------- served law

def test_served_law_pins_table_and_membership_on_master_ring8():
    ring = _ring8("unified_v20")
    pins = h1_host.served_law_pins(ring.trainer, 256)
    assert pins["served_source"] == "fast" and pins["code_law"] == "table" and not pins["latent_controller_active"]
    before = state_digest(ring.state_dict())
    table = h1_host.served_table(ring.trainer, 256)
    assert table.shape == (256, 2) and table.dtype == np.float32
    draws = ring.trainer.sample(4096, generator=torch.Generator().manual_seed(10000), output_noise=False)
    assert h1_host.membership_max_dev(draws.numpy(), table) <= 1e-5
    assert np.array_equal(table, h1_host.served_table(ring.trainer, 256))
    assert state_digest(ring.state_dict()) == before
    try:
        import tap
    except ImportError:
        return
    _, failures = tap.served_law_pins(ring, 256)
    assert failures == []


def test_served_law_pins_block_dv12_recipe():
    ring = _ring8("atlas")
    with pytest.raises(h1_host.H1PinError, match="DV12"):
        h1_host.served_law_pins(ring.trainer, 256)
    try:
        import tap
    except ImportError:
        return
    _, failures = tap.served_law_pins(ring, 256)
    assert failures, "tap and H1 host must agree that this served law is not a table law"


def test_membership_rejects_non_rows_and_never_measures_a_nonfinite_table():
    """Amendment B-0: a non-finite served table is never measured (observe records it as a non-finite check with
    membership null); non-finite draws beside a finite table are not table rows (pin failure)."""
    finite = np.array([[0.0], [1.0], [2.0]], dtype=np.float32)
    assert h1_host.membership_max_dev(np.array([[0.0], [1.0 + 1e-7], [2.0]]), finite) <= 1e-6
    with pytest.raises(h1_host.H1PinError):
        h1_host.membership_max_dev(np.array([[0.5]]), finite)
    with pytest.raises(h1_host.H1PinError, match="non-finite draws with a finite table"):
        h1_host.membership_max_dev(np.array([[0.0], [np.nan]]), finite)
    nonfinite = np.array([[0.0], [1.0], [np.nan]], dtype=np.float32)
    with pytest.raises(ValueError, match="non-finite served table"):
        h1_host.membership_max_dev(np.array([[0.0], [np.nan]]), nonfinite)


def _nan_output_layer(fixture):
    """Deliberate damage (test-only): the generator's output layer weights become NaN."""
    layer = [m for m in fixture.trainer.G.modules() if isinstance(m, torch.nn.Linear)][-1]
    with torch.no_grad():
        layer.weight.fill_(float("nan"))


# ------------------------------------------------------------------------------- observe (synthetic)

class _SyntheticScorerLine3(h1_host.Line3Fixture):
    """Test-only: binds a synthetic scorer so no H1-law metric of any host table is computed in step A."""
    calls = []

    @staticmethod
    def _fake(table, table_sha256):
        _SyntheticScorerLine3.calls.append((table.shape, table.dtype, table_sha256 == common.table_sha256(table)))
        return _passing_metrics()

    exact_scorer = _fake


def test_observe_contract_with_synthetic_scorer(tmp_path):
    pytest.importorskip("line3_law")
    _SyntheticScorerLine3.calls.clear()
    fixture = h1_host.build_line3(recipe_name="unified_v20", construction_only=True, card=_synthetic_card(),
                                  fixture_class=_SyntheticScorerLine3)
    before = state_digest(fixture.state_dict())
    with api_run.isolated_evaluation():
        observation = fixture.observe(n=512, seed=10000)
    assert state_digest(fixture.state_dict()) == before and fixture.completed_steps == 0
    assert _SyntheticScorerLine3.calls == [((256, 1), np.dtype("float32"), True)]
    exact = observation.pop("exact")
    record = contract.validate_observation(observation)
    assert record["passed"] is True and record["failed_bounds"] == []
    assert [v["kind"] for v in record["views"]] == ["scatter", "line", "bar"]
    assert exact["table"].shape == (256, 1) and exact["table_sha256"] == common.table_sha256(exact["table"])
    assert exact["served_source"] == "fast" and exact["membership_max_dev"] <= 1e-5
    assert exact["pins"]["num_particles"] == 256 and exact["card_sha256"] == common.json_sha256(_synthetic_card())
    # The provenance-guarded scorer is the class default; only this test subclass rebinds it.
    assert h1_host.Line3Fixture.exact_scorer is h1_host.score_line3_table
    if MEDIA:  # the H1 views (padded 1-D scatter, ECDF line, cell-mass bars) render through api_run.render_gif
        record.update(step=0)
        gif = tmp_path / "h1-views.gif"
        api_run.render_gif(h1_host.line3_case(), [record], gif, full_budget=False, requested_steps=1200)
        from PIL import Image
        with Image.open(gif) as decoded:
            assert decoded.n_frames == 1


def test_observe_records_a_nonfinite_table_without_scoring_it():
    """Amendment B-0 on a construction-only synthetic H1 fixture (no update): NaN output weights -> the observation
    carries exact.nonfinite with verified pins, membership null and no metrics; the scorer is never called."""
    pytest.importorskip("line3_law")
    import served_pins
    _SyntheticScorerLine3.calls.clear()
    fixture = h1_host.build_line3(recipe_name="unified_v20", construction_only=True, card=_synthetic_card(),
                                  fixture_class=_SyntheticScorerLine3)
    _nan_output_layer(fixture)
    before = state_digest(fixture.state_dict())
    with api_run.isolated_evaluation():
        observation = fixture.observe(n=512, seed=10000)
    assert state_digest(fixture.state_dict()) == before and fixture.completed_steps == 0
    assert _SyntheticScorerLine3.calls == []                              # never scored
    exact = observation["exact"]
    assert exact["nonfinite"] is True and exact["nonfinite_entries"] > 0
    assert exact["membership_max_dev"] is None and exact["membership_max_ratio"] is None
    assert exact["membership_reason"] == served_pins.NONFINITE_MEMBERSHIP_REASON
    assert exact["table_sha256"] == common.table_sha256(exact["table"]) and not np.isfinite(exact["table"]).all()
    assert served_pins.h1_pin_failures(exact["pins"], 256) == []
    assert observation["passed"] is False and observation["metrics"] == {}


# ------------------------------------------------------------------------- runner parity (ring8 control)

def test_runner_parity_against_run_case_on_ring8_prefix(tmp_path):
    case = _ring8_case()
    PARITY_LOG.parent.mkdir(parents=True, exist_ok=True)
    PARITY_LOG.write_text("")
    master = api_run.run_case(case, tmp_path / "master", device="cpu", recipe_name="unified_v20", steps=100, seed=0)
    ours = h1_host.exact_run(
        case, tmp_path / "v3",
        build=lambda: contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=100),
        steps=100, seed=0, device="cpu", log=h1_host.JsonlLog(PARITY_LOG))
    # Without matplotlib/Pillow both runners end ERROR at the GIF step after identical observations.
    assert master["status"] == ours["status"] == ("COMPLETE" if MEDIA else "ERROR")
    assert master["protocol"] == ours["protocol"]
    assert [o["step"] for o in master["observations"]] == [o["step"] for o in ours["observations"]]
    assert len(ours["observations"]) == len(ours["protocol"]["evaluation_steps"])
    for a, b in zip(master["observations"], ours["observations"]):
        assert a["metrics"] == b["metrics"], a["step"]
        assert (a["passed"], a["failed_bounds"]) == (b["passed"], b["failed_bounds"]), a["step"]
    for key in ("initial_state_sha256", "initial_models", "batch_sequence_sha256"):
        assert master["reproducibility"][key] == ours["reproducibility"][key], key
    for key in ("recipe", "metric_passed", "sustained_metric_passed", "default_protocol_complete",
                "failed_bounds", "completed_updates", "gif_frames", "source_unchanged"):
        assert master[key] == ours[key], key
    # Documented deviation: a non-COMPLETE status keeps verdict == status (AGENTS.md), never "FAIL".
    assert ours["verdict"] == (master["verdict"] if MEDIA else "ERROR")
    with np.load(tmp_path / "master" / "observations.npz") as a, np.load(tmp_path / "v3" / "observations.npz") as b:
        assert sorted(a.files) == sorted(b.files)
        assert all(np.array_equal(a[k], b[k]) for k in a.files)
    final = [state_digest(torch.load(tmp_path / d / "final-state.pt", weights_only=False)) for d in ("master", "v3")]
    assert final[0] == final[1]
    lines = [json.loads(line) for line in PARITY_LOG.read_text().splitlines()]
    assert sum("step" in line for line in lines) == len(ours["observations"]) and lines[-1]["event"] == "end"


def test_exact_records_written_per_check_on_ring8_prefix(tmp_path):
    """The H1 exact-file path (tables + records after every check), exercised on a 4-update ring8 prefix."""
    case = _ring8_case()

    def scorer(fixture, n, seed):
        observation = fixture.observe(n=n, seed=seed)
        pins = h1_host.served_law_pins(fixture.trainer, 256)
        table = h1_host.served_table(fixture.trainer, 256)
        draws = observation["views"][0]["samples"]
        observation["exact"] = {"table": table, "table_sha256": common.table_sha256(table),
                                "served_source": pins["served_source"], "pins": pins,
                                "membership_max_dev": h1_host.membership_max_dev(np.asarray(draws), table),
                                "membership_max_ratio": h1_host.membership_stats(np.asarray(draws), table)[1]}
        return observation

    receipt = h1_host.exact_run(
        case, tmp_path / "host", build=lambda: contract.build(case, device="cpu", seed=0, recipe_name="unified_v20",
                                                              max_steps=4),
        steps=4, seed=0, device="cpu", frames=2, scorer=scorer, exact_dir=tmp_path, log=lambda event: None)
    assert receipt["status"] == ("COMPLETE" if MEDIA else "ERROR")
    assert [o["step"] for o in receipt["observations"]] == [0, 1, 2, 3, 4]
    document = json.loads((tmp_path / "exact-tap.json").read_text())
    assert [r["step"] for r in document["records"]] == [0, 1, 2, 3, 4]
    assert document["tables_sha256"] == common.sha256_file(tmp_path / "exact-tables.npz")
    assert document["recipe"] == receipt["recipe"] and document["master_commit"] == common.MASTER_COMMIT
    # Fixer R4-7: the document closes with the run (CLOSED on COMPLETE, else the receipt's status), and every
    # recorded check re-verifies under the scorer's pin rules.
    assert document["status"] == ("CLOSED" if receipt["status"] == "COMPLETE" else receipt["status"])
    import served_pins
    assert all(served_pins.h1_pin_failures(r["pins"], 256) == [] for r in document["records"])
    assert all(served_pins.membership_ok(r["membership_max_ratio"]) for r in document["records"])
    with np.load(tmp_path / "exact-tables.npz") as tables:
        for record in document["records"]:
            assert common.table_sha256(tables[f"step{record['step']}"]) == record["table_sha256"]
            assert len(record["state_digest"]) == 64
    assert all("table" not in o["exact"] and o["exact"]["pins_sha256"] for o in receipt["observations"])


def test_exact_loop_divergence_is_recorded_and_stops_the_run_on_ring8_prefix(tmp_path):
    """Amendment B-0 through the H1 exact loop on a 4-update ring8 prefix (never the H1 law): the output layer is
    NaN-damaged after update 2; the check at 2 records the non-finite table (pins verified, membership null), the
    loop stops with ServedOutputDiverged (receipt ERROR at 2) and run_h1 writes the cell as DIVERGED."""
    import served_pins
    case = _ring8_case()

    def build():
        fixture = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=4)
        inner = fixture.step

        def step(self_fixture):
            out = inner()
            if self_fixture.completed_steps == 2:
                _nan_output_layer(self_fixture)
            return out
        fixture.step = step.__get__(fixture)
        return fixture

    def scorer(fixture, n, seed):
        pins = h1_host.served_law_pins(fixture.trainer, 256)
        table = h1_host.served_table(fixture.trainer, 256)
        exact = {"table": table, "table_sha256": common.table_sha256(table), "served_source": pins["served_source"],
                 "pins": pins}
        if not np.isfinite(table).all():   # the H1 observe contract (master's ring8 observe would refuse NaN)
            exact.update(nonfinite=True, membership_max_dev=None, membership_max_ratio=None,
                         membership_reason=served_pins.NONFINITE_MEMBERSHIP_REASON)
            return {"metrics": {}, "passed": False, "failed_bounds": ["non-finite"], "views": [], "exact": exact}
        observation = fixture.observe(n=n, seed=seed)
        draws = np.asarray(observation["views"][0]["samples"])
        exact.update(nonfinite=False, membership_max_dev=h1_host.membership_max_dev(draws, table),
                     membership_max_ratio=h1_host.membership_stats(draws, table)[1])
        observation["exact"] = exact
        return observation

    receipt = h1_host.exact_run(case, tmp_path / "host", build=build, steps=4, seed=0, device="cpu", frames=2,
                                scorer=scorer, exact_dir=tmp_path, log=lambda event: None)
    assert receipt["status"] == "ERROR" and receipt["completed_updates"] == 2
    assert "ServedOutputDiverged" in receipt["failed_bounds"][0]
    assert [o["step"] for o in receipt["observations"]] == [0, 1]
    document = json.loads((tmp_path / "exact-tap.json").read_text())
    assert [r["step"] for r in document["records"]] == [0, 1, 2] and document["diverged_step"] == 2
    assert document["status"] == "ERROR" and document["records"][-1]["stopped_by"] == "tap"
    assert served_pins.tap_document_failures(document, 256, diverged=True) == []
    assert served_pins.tap_document_failures(document, 256)                  # never a scored COMPLETE tap
    step, reason = run_h1.diverged_evidence(tmp_path, receipt)
    assert step == 2 and reason.startswith("non-finite served table at update 2 (exact validity FAIL)")
    h1case = h1_host.line3_case()
    inputs = {"recipe_name": "unified_v20", "recipe_json_sha256": None}
    cell = run_h1.write_cell(tmp_path, h1case, receipt, inputs, 1, tmp_path / "lock")
    assert cell["status"] == "DIVERGED" and cell["verdict"] == "FAIL" and cell["diverged_step"] == 2
    assert cell["label"] == "not confirmed at seed 0 (diverged)" and cell["fail_kind"] == "diverged_nonfinite"
    # Tampering with the recorded table makes the evidence disappear (the cell stays ERROR).
    with np.load(tmp_path / "exact-tables.npz") as tables:
        kept = {k: np.nan_to_num(tables[k]) for k in tables.files}
    np.savez(tmp_path / "exact-tables.npz", **kept)
    assert run_h1.diverged_evidence(tmp_path, receipt) is None
    assert run_h1.write_cell(tmp_path, h1case, receipt, inputs, 1, tmp_path / "lock")["status"] == "ERROR"


def test_exact_loop_in_update_stop_is_recorded_on_ring8_prefix(tmp_path):
    """Fixer (B-0) through the H1 exact loop on a 4-update ring8 prefix (never the H1 law): the output layer is
    NaN-damaged at the entry of update 3, unified_v20's own guard raises inside it; the loop reads the served table
    after the failure (pins verified) and records the in-update stop at completed update 2 (after the finite check
    at 2). run_h1 writes the cell DIVERGED; a different receipt head or a finite stop table leaves it ERROR."""
    import served_pins
    case = _ring8_case()

    def build():
        fixture = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=4)
        inner = fixture.step

        def step(self_fixture):
            if self_fixture.completed_steps == 2:
                _nan_output_layer(self_fixture)
            return inner()
        fixture.step = step.__get__(fixture)
        return fixture

    def scorer(fixture, n, seed):
        pins = h1_host.served_law_pins(fixture.trainer, 256)
        table = h1_host.served_table(fixture.trainer, 256)
        observation = fixture.observe(n=n, seed=seed)
        draws = np.asarray(observation["views"][0]["samples"])
        observation["exact"] = {"table": table, "table_sha256": common.table_sha256(table),
                                "served_source": pins["served_source"], "pins": pins, "nonfinite": False,
                                "membership_max_dev": h1_host.membership_max_dev(draws, table),
                                "membership_max_ratio": h1_host.membership_stats(draws, table)[1]}
        return observation

    receipt = h1_host.exact_run(case, tmp_path / "host", build=build, steps=4, seed=0, device="cpu", frames=2,
                                scorer=scorer, exact_dir=tmp_path, log=lambda event: None)
    head = receipt["failed_bounds"][0]
    assert receipt["status"] == "ERROR" and receipt["completed_updates"] == 2
    assert head == "API execution or metric error: ValueError: nonfinite direction_blend protected gradient"
    assert [o["step"] for o in receipt["observations"]] == [0, 1, 2]
    document = json.loads((tmp_path / "exact-tap.json").read_text())
    last = document["records"][-1]
    assert [r["step"] for r in document["records"]] == [0, 1, 2, 2] and document["diverged_step"] == 2
    assert last["stopped_by"] == "step" and last["table_key"] == "stop2" and last["stopped_in_update"] == 3
    assert last["protocol_check"] is False and head == served_pins.RECEIPT_ERROR_PREFIX + last["host_error"]
    assert served_pins.tap_document_failures(document, 256, diverged=True) == []
    with np.load(tmp_path / "exact-tables.npz") as tables:
        assert not np.isfinite(tables["stop2"]).all() and np.isfinite(tables["step2"]).all()
    step, reason = run_h1.diverged_evidence(tmp_path, receipt)
    assert step == 2 and reason.startswith("non-finite served table at update 2 (exact validity FAIL); the run "
                                           "stopped inside update 3")
    h1case = h1_host.line3_case()
    inputs = {"recipe_name": "unified_v20", "recipe_json_sha256": None}
    cell = run_h1.write_cell(tmp_path, h1case, receipt, inputs, 1, tmp_path / "lock")
    assert cell["status"] == "DIVERGED" and cell["label"] == "not confirmed at seed 0 (diverged)"
    other = dict(receipt, failed_bounds=["API execution or metric error: RuntimeError: unrelated"])
    assert run_h1.diverged_evidence(tmp_path, other) is None
    with np.load(tmp_path / "exact-tables.npz") as tables:
        kept = {k: np.nan_to_num(tables[k]) for k in tables.files}
    np.savez(tmp_path / "exact-tables.npz", **kept)
    assert run_h1.diverged_evidence(tmp_path, receipt) is None


def test_exact_loop_in_update_stop_with_a_finite_table_stays_error(tmp_path):
    case = _ring8_case()

    def build():
        fixture = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=4)

        def step(self_fixture):
            raise RuntimeError("deliberate infrastructure fault in step")
        fixture.step = step.__get__(fixture)
        return fixture

    def scorer(fixture, n, seed):
        pins = h1_host.served_law_pins(fixture.trainer, 256)
        table = h1_host.served_table(fixture.trainer, 256)
        observation = fixture.observe(n=n, seed=seed)
        draws = np.asarray(observation["views"][0]["samples"])
        observation["exact"] = {"table": table, "table_sha256": common.table_sha256(table),
                                "served_source": pins["served_source"], "pins": pins, "nonfinite": False,
                                "membership_max_dev": h1_host.membership_max_dev(draws, table),
                                "membership_max_ratio": h1_host.membership_stats(draws, table)[1]}
        return observation

    receipt = h1_host.exact_run(case, tmp_path / "host", build=build, steps=4, seed=0, device="cpu", frames=2,
                                scorer=scorer, exact_dir=tmp_path, log=lambda event: None)
    document = json.loads((tmp_path / "exact-tap.json").read_text())
    assert receipt["status"] == "ERROR" and document["diverged_step"] is None
    assert document["step_stop"]["served_table_finite"] is True and len(document["records"]) == 1
    assert run_h1.diverged_evidence(tmp_path, receipt) is None


# ------------------------------------------------------------------------------------- run-once lock

INPUTS = {"identity": common.ID_H1, "card_sha256": "c" * 64, "recipe_name": "unified_v20", "seed": 0}


def _lock_with(tmp_path, status, checks, produced):
    run_h1.acquire_lock(tmp_path, {"action": "first", "attempt": 1}, INPUTS, tmp_path / "out1")
    run_h1.update_attempt(tmp_path, 1, status=status, checks_recorded=checks, metric_produced=produced)
    return run_h1.read_lock(tmp_path)


def test_lock_first_attempt_is_exclusive(tmp_path):
    assert run_h1.lock_decision(None) == {"action": "first", "attempt": 1}
    assert run_h1.acquire_lock(tmp_path, {"action": "first", "attempt": 1}, INPUTS, tmp_path / "o") == 1
    lock = run_h1.read_lock(tmp_path)
    assert lock["attempts"][0]["status"] == "RUNNING" and lock["attempts"][0]["inputs"] == INPUTS
    with pytest.raises(run_h1.LockRefused):
        run_h1.acquire_lock(tmp_path, {"action": "first", "attempt": 1}, INPUTS, tmp_path / "o")
    with pytest.raises(run_h1.LockRefused):                     # a RUNNING attempt is live or crashed
        run_h1.lock_decision(lock)


@pytest.mark.parametrize("status,checks,produced", [("COMPLETE", 25, True), ("BLOCKED", 0, False),
                                                    ("INCOMPLETE", 3, True), ("ERROR", 1, True),
                                                    ("ERROR", 0, True), ("DIVERGED", 0, True),
                                                    ("DIVERGED", 0, False), ("DIVERGED", 7, True)])
def test_lock_refuses_final_attempts(tmp_path, status, checks, produced):
    with pytest.raises(run_h1.LockRefused):
        run_h1.lock_decision(_lock_with(tmp_path, status, checks, produced))


def test_lock_allows_exactly_one_retry_after_metricless_error(tmp_path):
    lock = _lock_with(tmp_path, "ERROR", 0, False)
    decision = run_h1.lock_decision(lock)
    assert decision["action"] == "retry" and decision["attempt"] == 2 and decision["retry_of"] == 1
    with pytest.raises(run_h1.LockRefused):                     # identical inputs required
        run_h1.acquire_lock(tmp_path, decision, dict(INPUTS, recipe_name="empf"), tmp_path / "out2")
    assert run_h1.acquire_lock(tmp_path, decision, INPUTS, tmp_path / "out2") == 2
    assert (tmp_path / run_h1.RETRY_CLAIM_NAME).exists()
    run_h1.update_attempt(tmp_path, 2, status="ERROR", checks_recorded=0, metric_produced=False)
    with pytest.raises(run_h1.LockRefused):                     # the single retry is used
        run_h1.lock_decision(run_h1.read_lock(tmp_path))
    with pytest.raises(run_h1.LockRefused):                     # the retry claim is exclusive
        run_h1.acquire_lock(tmp_path, decision, INPUTS, tmp_path / "out3")


def test_retry_with_changed_v3_source_bytes_is_refused(tmp_path):
    """Fixer finding R2H-5: the retry identity binds the bytes of every v3 source the run executes."""
    shas = run_h1.v3_source_sha256()
    assert set(shas) == set(run_h1.V3_BOUND_SOURCES) and all(isinstance(v, str) and len(v) == 64 for v in shas.values())
    assert {"run/run_h1.py", "lib/h1_host.py", "lib/exact_eval.py", "lib/line3_law.py", "lib/common.py",
            "lib/gap_v3.py", "lib/served_pins.py"} <= set(shas)
    inputs = dict(INPUTS, v3_source_sha256=shas)
    run_h1.acquire_lock(tmp_path, {"action": "first", "attempt": 1}, inputs, tmp_path / "out1")
    run_h1.update_attempt(tmp_path, 1, status="ERROR", checks_recorded=0, metric_produced=False)
    decision = run_h1.lock_decision(run_h1.read_lock(tmp_path))
    edited = dict(shas, **{"lib/exact_eval.py": "0" * 64})
    with pytest.raises(run_h1.LockRefused, match="identical inputs"):
        run_h1.acquire_lock(tmp_path, decision, dict(INPUTS, v3_source_sha256=edited), tmp_path / "out2")
    assert len(run_h1.read_lock(tmp_path)["attempts"]) == 1
    assert run_h1.acquire_lock(tmp_path, decision, inputs, tmp_path / "out2") == 2


def test_retry_with_changed_master_source_bytes_is_refused(tmp_path):
    """Fixer finding R2H-5: the master commit alone does not bind worktree bytes; master_source_sha256 does."""
    sha = run_h1.master_source_sha256()
    assert len(sha) == 64 and sha == run_h1.master_source_sha256()
    fake = tmp_path / "fake_master"
    for rel in run_h1.MASTER_BOUND_DIRS:
        (fake / rel).mkdir(parents=True)
        (fake / rel / "m.py").write_text("x = 1\n")
    before = run_h1.master_source_sha256(fake)
    (fake / "particlegan" / "m.py").write_text("x = 2\n")
    assert run_h1.master_source_sha256(fake) != before
    lock = tmp_path / "lock"
    inputs = dict(INPUTS, master_source_sha256=sha)
    run_h1.acquire_lock(lock, {"action": "first", "attempt": 1}, inputs, tmp_path / "out1")
    run_h1.update_attempt(lock, 1, status="ERROR", checks_recorded=0, metric_produced=False)
    decision = run_h1.lock_decision(run_h1.read_lock(lock))
    with pytest.raises(run_h1.LockRefused, match="master source bytes"):
        run_h1.acquire_lock(lock, decision, dict(inputs, master_source_sha256="0" * 64), tmp_path / "out2")
    assert run_h1.acquire_lock(lock, decision, inputs, tmp_path / "out2") == 2


@pytest.mark.parametrize("flags", ["thresholds_false", "no_flag", "top_true_thresholds_false"])
def test_unadmitted_card_is_refused_and_takes_no_lock(tmp_path, flags):
    """Fixer finding R2H-1: D5 admission is read with gap_v3's rule (thresholds.admitted / admission.admitted);
    a card that is not admitted, or carries no admission flag, never passes card_gates and never takes the lock."""
    pytest.importorskip("line3_law")
    pytest.importorskip("exact_eval")
    real = _real_lock_state()
    card = _synthetic_card()
    if flags == "thresholds_false":
        card["thresholds"]["admitted"] = False
        card["thresholds"]["admission_failures"] = ["(c) synthetic defect not separated"]
    elif flags == "no_flag":
        del card["thresholds"]["admitted"]
    else:
        card["admitted"] = True
        card["thresholds"]["admitted"] = False
    with pytest.raises(h1_host.H1RefusedError, match="not admitted"):
        h1_host.card_gates(card)
    path = tmp_path / "card.json"
    path.write_text(json.dumps(card))
    with pytest.raises((h1_host.H1RefusedError, ValueError)):
        run_h1.run(path, tmp_path / "never", recipe_name="unified_v20", lock_dir=tmp_path, log_path=tmp_path / "l")
    assert not (tmp_path / run_h1.LOCK_NAME).exists() and not (tmp_path / "never").exists()
    assert not (tmp_path / "l").exists() and _real_lock_state() == real


def test_lock_refuses_malformed(tmp_path):
    (tmp_path / run_h1.LOCK_NAME).write_text("{not json")
    with pytest.raises(run_h1.LockRefused):
        run_h1.lock_decision(run_h1.read_lock(tmp_path))
    with pytest.raises(run_h1.LockRefused):
        run_h1.lock_decision({"schema": run_h1.LOCK_SCHEMA, "identity": common.ID_H1, "attempts": []})


def _real_lock_state():
    path = run_h1.lock_path()
    return path.read_bytes() if path.exists() else None


def test_run_refuses_on_completed_lock_before_anything(tmp_path):
    real = _real_lock_state()
    _lock_with(tmp_path, "COMPLETE", 25, True)
    snapshot = (tmp_path / run_h1.LOCK_NAME).read_bytes()
    bad_card = tmp_path / "card.json"
    bad_card.write_text(json.dumps(dict(_synthetic_card(), thresholds=None)))
    with pytest.raises(run_h1.LockRefused):
        run_h1.run(bad_card, tmp_path / "never", recipe_name="auto", lock_dir=tmp_path,
                   log_path=tmp_path / "h1.log")
    assert (tmp_path / run_h1.LOCK_NAME).read_bytes() == snapshot
    assert not (tmp_path / "never").exists() and not (tmp_path / "h1.log").exists()
    assert _real_lock_state() == real


def test_run_preflight_failures_write_no_lock(tmp_path):
    pytest.importorskip("line3_law")
    pytest.importorskip("exact_eval")
    real = _real_lock_state()
    unfrozen = tmp_path / "unfrozen.json"
    unfrozen.write_text(json.dumps(dict(_synthetic_card(), thresholds=None)))
    with pytest.raises(h1_host.H1RefusedError):
        run_h1.run(unfrozen, tmp_path / "never", recipe_name="auto", lock_dir=tmp_path, log_path=tmp_path / "l")
    card = tmp_path / "card.json"
    card.write_text(json.dumps(_synthetic_card()))
    with pytest.raises(ValueError, match="named explicitly"):    # valid card, 'auto' recipe refused
        run_h1.run(card, tmp_path / "never", recipe_name="auto", lock_dir=tmp_path, log_path=tmp_path / "l")
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(ValueError, match="not bound"):   # v4 gap 2: a card outside the step-C manifest is refused
        run_h1.run(card, existing, recipe_name="unified_v20", lock_dir=tmp_path, log_path=tmp_path / "l",
                   manifest_dir=tmp_path / "no-manifest")
    # the fresh-output-dir refusal after a verified selection is covered in test_v4.py (gap 5)
    assert not (tmp_path / run_h1.LOCK_NAME).exists() and not (tmp_path / "never").exists()
    assert not (tmp_path / "l").exists() and _real_lock_state() == real


def test_lock_location_is_fixed_for_the_cli():
    assert run_h1.LOCK_DIR == common.V3 / "confirmation"
    assert run_h1.lock_path() == common.V3 / "confirmation" / "H1-RUN-LOCK.json"
    assert inspect.signature(run_h1.run).parameters["lock_dir"].default == run_h1.LOCK_DIR
    assert "--lock" not in inspect.getsource(run_h1.main)       # the CLI cannot redirect the run-once lock


# ------------------------------------------------------------------------------------------ amendment B-1
def test_blocked_h1_loop_records_pin_failure_classes(tmp_path):
    """Symmetry with the ring8 tap: an exact loop BLOCKED on a pin (e22: DV12, at the step-0 check, no update)
    records the failure messages and their served_pins classes in the receipt and the exact document. atlas also
    trips the H1-only 'feature-cell selection on' pin, which is not an enumerated served-law configuration and so
    classifies runtime (unknown counts as runtime): a mixed H1 block, never config-only."""
    import served_pins
    with pytest.raises(h1_host.H1PinError) as caught:
        h1_host.served_law_pins(_ring8("e22").trainer, 256)
    assert served_pins.classify_pin_failures(caught.value.failures) == [("config", caught.value.failures[0])]
    with pytest.raises(h1_host.H1PinError) as mixed:
        h1_host.served_law_pins(_ring8("atlas").trainer, 256)
    assert [c for c, _ in served_pins.classify_pin_failures(mixed.value.failures)] == ["config", "runtime"]
    assert mixed.value.failures[1] == "feature-cell selection on"
    case = _ring8_case()

    def scorer(fixture, n, seed):
        observation = fixture.observe(n=n, seed=seed)
        h1_host.served_law_pins(fixture.trainer, 256)        # raises H1PinError (DV12) before any exact record
        return observation

    receipt = h1_host.exact_run(
        case, tmp_path / "host", build=lambda: contract.build(case, device="cpu", seed=0, recipe_name="e22",
                                                              max_steps=4),
        steps=4, seed=0, device="cpu", frames=2, scorer=scorer, exact_dir=tmp_path, log=lambda event: None)
    assert receipt["status"] == "BLOCKED" and receipt["completed_updates"] == 0
    failures = receipt["blocked_failures"]
    assert len(failures) == 1 and failures[0].startswith("DV12/latent perturbation on")
    assert receipt["blocked_pin_classes"] == [["config", failures[0]]]
    document = json.loads((tmp_path / "exact-tap.json").read_text())
    assert document["status"] == "BLOCKED" and document["records"] == []
    assert document["blocked_pin_classes"] == receipt["blocked_pin_classes"] and document["blocked_failures"] == failures

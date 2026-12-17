"""Smoke tests for v3/controls/capacity.py (stationary capacity control; diagnostic cohort only).

SYNTHETIC laws and tables only. The declared H1 law (line3_law.DECLARED), the declared ring8 (8 modes, radius 3,
sigma .07) and their witness/defect tables are never built, fitted or scored here:
  - line3: SYN_A of tests/test_line3_law.py at 256 rows with masses .5/.3/.2 (allocation 128/77/51), the law the
    step-B CAPACITY.procedure_calibration names. bridge6 is re-targeted into this law's cells (the declared targets
    -0.55 / 1.70 lie outside them, so tables.line3_move(require_same_cell=True) refuses them).
  - ring: 6 modes, radius 2, sigma .1 (catalog: RING8_DEFECTS with d_collapse7 -> d_collapse5); plus the 8-mode
    radius-2 sigma-.1 calibration ring that RING8_ATTAINABILITY.procedure_calibration names (fit numbers only).
Gates follow the declared card forms (make_declarations.h1_gates / ring8_gates) with thresholds derived on the
synthetic law by gap_v3.derive_exact (pattern: controls/run_controls.py control 5, tests/test_gap_v3.py).

exact_eval.score_table is hard-wired to the declared identities, so capacity.run is exercised through a synthetic
scorer patched into capacity's own namespace (`capacity.exact_eval`); the real exact_eval module is untouched. The
scorer applies score_table's provenance checks (shape, float dtype, float32-exact values, sha256) and evaluates the
float32 values of the synthetic law, as score_table does for a declared identity.

Tests marked `slow` run the declared 20000-step procedure (about 10 s per fit on one CPU thread) or a fresh process;
deselect them with -m "not slow". Determinism uses reduced steps because fit() exposes `steps`.
"""
from __future__ import annotations

import copy
import json
import math
import os
import subprocess
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True   # never write bytecode into the read-only master worktree / other builders' dirs
V3 = Path(__file__).resolve().parents[1]
for _p in (V3 / "lib", V3 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402

import capacity  # noqa: E402
import common  # noqa: E402
import exact_eval as E  # noqa: E402
import gap_v3  # noqa: E402
import line3_law as L  # noqa: E402
import tables  # noqa: E402

slow = pytest.mark.slow
ROWS = 256
DECLARED_STEPS = 20000
DET_STEPS = 300                   # determinism only (fit exposes `steps`); every PASS test uses the declared 20000

# ------------------------------------------------------------------ synthetic line3 law (never the declared H1 law)
SYN_LINE3 = L.Line3Law(components=(L.normal(-2.5, .3), L.uniform(-.5, .9), L.laplace(2.4, .15)),
                       masses=(.5, .3, .2), boundaries=(-1.1, 1.4),
                       cores=((-3.8, -1.2), (-.55, .95), (1.6, 3.3)), rows=ROWS, name="syn-A-256-capacity")
LINE3_ID = "synthetic-line3-capacity"
LINE3_DEFECTS = dict(tables.LINE3_DEFECTS)
LINE3_DEFECTS["bridge6"] = partial(tables.line3_move, moves=((0, 3, -1.15), (2, 3, 1.50)), require_same_cell=True)

# ------------------------------------------------------------------ synthetic rings (never the declared ring8)
RING6 = dict(modes=6, radius=2.0, sigma=.1)
C6 = tables.ring_centers(RING6["modes"], RING6["radius"])
RING6_ID = "synthetic-ring6-capacity"
_C5 = "d_collapse5"
RING6_DEFECTS = {(_C5 if n == "d_collapse7" else n): (partial(tables.ring_collapse, keep=5) if n == "d_collapse7"
                                                      else f) for n, f in tables.RING8_DEFECTS.items()}
RING6_CATCH = {k: [_C5 if d == "d_collapse7" else d for d in v] for k, v in tables.RING8_CATCH.items()}
RING_CAL = dict(modes=8, radius=2.0, sigma=.1)     # step-B ring calibration ring (RING8_ATTAINABILITY)


def _w32(X):
    """A table as float32 (what capacity.fit casts its witness to and what a served table carries)."""
    return np.ascontiguousarray(X, dtype=common.TABLE_DTYPE)


def _f32(X):
    """The float32 values of a table in float64 (score_table hashes and evaluates exactly these)."""
    return _w32(X).astype(np.float64)


def line3_metrics(X):
    return E.line3_exact_metrics(_f32(X), law=SYN_LINE3, rows=ROWS)


def ring6_metrics(X):
    return E.ring8_exact_metrics(_f32(X), centers=C6, sigma=RING6["sigma"], rows=ROWS)


def _gate(catch, metric, op, cls, badness="x", lattice=None, eps_g=None):
    return {"metric": metric, "op": op, "class": cls, "badness": badness, "eps_g": eps_g, "lattice": lattice,
            "catches": list(catch[metric + op])}


def line3_card():
    """make_declarations.h1_gates form on the synthetic law (comp_ks floor 1/(2 min a_k), mix_ks floor 1/512)."""
    C, alloc = tables.LINE3_CATCH, list(SYN_LINE3.alloc)
    m256 = {"kind": "multiples", "step": 1 / ROWS}
    return {"id": LINE3_ID, "synthetic_control_card": True, "cohort": "atoms", "rows": ROWS, "dim": 1,
            "gates": [_gate(C, "mass_tv", "<=", "mass", lattice=m256),
                      _gate(C, "min_mass_ratio", ">=", "mass", badness="1-x",
                            lattice={"kind": "ratios", "rows": ROWS, "alloc": alloc}),
                      _gate(C, "comp_w1", "<=", "scale", eps_g="witness"),
                      _gate(C, "comp_ks", "<=", "scale", eps_g=1 / (2 * min(alloc))),
                      _gate(C, "outlier_mass", "<=", "mass", lattice=m256),
                      _gate(C, "mix_ks", "<=", "scale", eps_g=1 / (2 * ROWS))],
            "structural": [], "validity": [f"rows=={ROWS}", "sum_w==1", "finite"],
            "defects": {n: tables.constructor_spec(f) for n, f in LINE3_DEFECTS.items()},
            "witness": tables.constructor_spec(tables.line3_witness), "thresholds": None}


def ring6_card():
    """make_declarations.ring8_gates form on the synthetic ring (radial KS floor 1/(2 min n_mode))."""
    lat = {"kind": "multiples", "step": 1 / ROWS}
    n_min = int(min(tables.allocate([1 / RING6["modes"]] * RING6["modes"], ROWS)))
    C = RING6_CATCH
    return {"id": RING6_ID, "synthetic_control_card": True, "cohort": "atoms", "rows": ROWS, "dim": 2,
            "gates": [_gate(C, "hq", ">=", "mass", badness="1-x", lattice=lat),
                      _gate(C, "mass_tv", "<=", "mass", lattice=lat),
                      _gate(C, "min_cov_eigen", ">=", "scale"),
                      _gate(C, "max_cov_eigen", "<=", "scale"),
                      _gate(C, "max_radial_ks", "<=", "scale", eps_g=1 / (2 * n_min))],
            "structural": [["modes", "==", RING6["modes"], list(C["modes=="])]],
            "validity": [f"rows=={ROWS}", "sum_w==1", "finite"],
            "defects": {n: tables.constructor_spec(f) for n, f in RING6_DEFECTS.items()},
            "witness": tables.constructor_spec(tables.ring8_witness), "thresholds": None}


def line3_refs():
    w = tables.build(line3_card()["witness"], SYN_LINE3, ROWS)
    return w, {n: tables.build(s, SYN_LINE3, ROWS) for n, s in line3_card()["defects"].items()}


def ring6_refs():
    args = (C6, RING6["sigma"], ROWS)
    w = tables.build(ring6_card()["witness"], *args)
    return w, {n: tables.build(s, *args) for n, s in ring6_card()["defects"].items()}


def freeze(card, metrics_fn, witness, defects, oracle):
    """Thresholds derived on the synthetic law (gap rule v3), frozen into a copy of the card."""
    der = gap_v3.derive_exact(card, metrics_fn(witness), {n: metrics_fn(T) for n, T in defects.items()}, oracle)
    assert der["admitted"], der["admission"]["failures"]
    out = copy.deepcopy(card)
    out["thresholds"] = gap_v3.thresholds_block(der)
    return out


def synthetic_exact_eval(identity, dim, metrics_fn, calls):
    """Stand-in for capacity.exact_eval: score_table's provenance checks, evaluated on the synthetic law."""
    assert identity not in E.EXACT_IDENTITIES

    def score_table(identity_id, table, table_sha256, w=None):
        calls.append(("score_table", identity_id))
        if identity_id != identity:
            raise ValueError(f"{identity_id!r} is not the synthetic identity {identity!r}")
        if w is not None or not isinstance(table, np.ndarray) or table.shape != (ROWS, dim) or table.dtype.kind != "f":
            raise ValueError("synthetic scorer: not a uniform-weight (rows, dim) float ndarray")
        f32 = np.ascontiguousarray(table, dtype=common.TABLE_DTYPE)
        if not np.array_equal(f32.astype(table.dtype), table, equal_nan=True):
            raise ValueError("table values are not exactly representable in float32")
        if common.table_sha256(table) != table_sha256:
            raise ValueError("table sha256 mismatch")
        m = metrics_fn(f32)
        m.update(identity=identity_id, table_sha256=table_sha256)
        return m

    return SimpleNamespace(score_table=score_table)


def run_synthetic(identity, card, witness, metrics_fn, dim):
    """capacity.run on a synthetic card (declared 20000 steps); returns (rec, fitted, scorer calls, log events)."""
    calls, events = [], []
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(capacity, "exact_eval", synthetic_exact_eval(identity, dim, metrics_fn, calls))
        rec, fitted = capacity.run(identity, card, witness, log=lambda ev, **kw: events.append((ev, kw)), tag="syn")
    return rec, fitted, calls, events


def declared_latents(n=ROWS):
    D = capacity.DECLARED
    return D["latent_std"] * torch.randn(n, D["z_dim"], generator=torch.Generator().manual_seed(D["latent_seed"]))


@pytest.fixture(scope="module", autouse=True)
def _restore_torch_threads():
    """capacity.fit sets torch.set_num_threads(1) (declared); restore the process value for later test files."""
    n = torch.get_num_threads()
    yield
    torch.set_num_threads(n)


@pytest.fixture(scope="module")
def line3_case():
    W, D = line3_refs()
    card = freeze(line3_card(), line3_metrics, W, D, E.line3_oracle_metrics(law=SYN_LINE3))
    rec, fitted, calls, events = run_synthetic(LINE3_ID, card, W, line3_metrics, 1)
    return SimpleNamespace(W=W, card=card, rec=rec, fitted=fitted, calls=calls, events=events)


@pytest.fixture(scope="module")
def ring6_case():
    W, D = ring6_refs()
    card = freeze(ring6_card(), ring6_metrics, W, D, E.ring8_oracle_metrics(centers=C6, sigma=RING6["sigma"]))
    rec, fitted, calls, events = run_synthetic(RING6_ID, card, W, ring6_metrics, 2)
    return SimpleNamespace(W=W, card=card, rec=rec, fitted=fitted, calls=calls, events=events)


def _common_record_checks(case, identity, dim):
    rec, card = case.rec, case.card
    assert rec["steps"] == DECLARED_STEPS == capacity.DECLARED["steps"]
    assert rec["declared"] == dict(capacity.DECLARED, out_dim=dim)
    assert case.fitted.shape == (ROWS, dim) and case.fitted.dtype == np.float32 and case.fitted.flags.c_contiguous
    assert rec["fitted_table_sha256"] == common.table_sha256(case.fitted)
    assert rec["identity"] == identity and case.calls == [("score_table", identity)]
    assert rec["target_sha256"] == common.table_sha256(capacity._assign(declared_latents(), _w32(case.W)))
    assert set(rec["gate_values"]) == {gap_v3.gate_key(g) for g in card["gates"]}
    trace_steps = [s for s, _ in rec["loss_trace"]]
    assert trace_steps == [1, 10, 100, 1000] + list(range(2000, DECLARED_STEPS + 1, 2000))
    assert [ev for ev, _ in case.events] == ["syn_fit"] * len(trace_steps)
    assert [kw["step"] for _, kw in case.events] == trace_steps
    assert all(math.isfinite(v) for _, v in rec["loss_trace"])


# ------------------------------------------------------------------ (1) synthetic line3: declared procedure PASS
@slow
def test_line3_declared_procedure_passes_the_synthetic_frozen_gate(line3_case):
    rec, card = line3_case.rec, line3_case.card
    _common_record_checks(line3_case, LINE3_ID, 1)
    assert rec["passed"] is True and rec["failed"] == [] and rec["valid"] is True
    assert rec["structural_values"] == {}
    m = line3_metrics(line3_case.fitted)                       # independent re-score of the fitted table
    assert gap_v3.joint_gate(card, m)["passed"]
    assert rec["gate_values"] == {gap_v3.gate_key(g): m[g["metric"]] for g in card["gates"]}
    th = gap_v3.frozen(card)
    for g in card["gates"]:                                    # every gate passes on the badness scale
        assert gap_v3.passes(gap_v3.eff_op(g), gap_v3.bval(g, m[g["metric"]]), th[gap_v3.gate_key(g)]["tau"])


@slow
def test_line3_fit_reproduces_the_disclosed_step_b_calibration(line3_case):
    """make_declarations CAPACITY.procedure_calibration (synthetic SYN_A, 256 rows): max |error| .0025,
    comp_ks .00980 -> .00996, mix_ks .00196 -> .00337 (each within half a unit of its last stated digit)."""
    mw, mf = line3_metrics(line3_case.W), line3_metrics(line3_case.fitted)
    assert abs(line3_case.rec["max_abs_error"] - .0025) <= 5e-5
    assert abs(mw["comp_ks"] - .00980) <= 5e-6 and abs(mf["comp_ks"] - .00996) <= 5e-6
    assert abs(mw["mix_ks"] - .00196) <= 5e-6 and abs(mf["mix_ks"] - .00337) <= 5e-6


@slow
def test_line3_gate_is_not_vacuous_on_the_fitted_table(line3_case):
    """Deliberate damage to the fitted table and an under-trained fit both FAIL the same frozen gate."""
    card, fitted = line3_case.card, line3_case.fitted
    bad = fitted.copy()
    bad[:3] = -6.0                                             # 3 fitted rows moved outside every core
    jb = gap_v3.joint_gate(card, line3_metrics(bad))
    assert not jb["passed"] and "outlier_mass<=" in jb["failed"]
    nan = fitted.copy()
    nan[0, 0] = np.nan
    jn = gap_v3.joint_gate(card, line3_metrics(nan))
    assert not jn["passed"] and "validity" in jn["failed"]
    short, _ = capacity.fit(line3_case.W, steps=100)
    assert not gap_v3.joint_gate(card, line3_metrics(short))["passed"]


# ------------------------------------------------------------------ (2) synthetic ring: the 2-D assignment path
@slow
def test_ring6_two_dim_assignment_path_fits_and_passes(ring6_case):
    rec, card, W, fitted = ring6_case.rec, ring6_case.card, ring6_case.W, ring6_case.fitted
    _common_record_checks(ring6_case, RING6_ID, 2)
    assert rec["passed"] is True and rec["failed"] == [] and rec["valid"] is True
    assert rec["structural_values"] == {"modes==6": RING6["modes"]}
    m = ring6_metrics(fitted)
    assert gap_v3.joint_gate(card, m)["passed"] and m["modes"] == RING6["modes"]
    assert rec["gate_values"] == {gap_v3.gate_key(g): m[g["metric"]] for g in card["gates"]}
    target = capacity._assign(declared_latents(), _w32(W)).numpy()
    mode = lambda X: np.argmin(((X[:, None, :] - C6[None]) ** 2).sum(-1), axis=1)  # noqa: E731
    assert (mode(fitted.astype(np.float64)) == mode(target.astype(np.float64))).all()   # every row in its mode
    assert rec["max_abs_error"] == float(np.max(np.abs(fitted - target))) and rec["max_abs_error"] < .01


@slow
def test_ring_fit_reproduces_the_disclosed_step_b_calibration():
    """make_declarations RING8_ATTAINABILITY.procedure_calibration (synthetic ring: 8 modes, radius 2, sigma .1;
    not the declared radius-3 sigma-.07 ring): max |error| .0017, radial KS .0156 -> .0204 (fit numbers only)."""
    C = tables.ring_centers(RING_CAL["modes"], RING_CAL["radius"])
    W = tables.ring8_witness(C, RING_CAL["sigma"], ROWS)
    fitted, rec = capacity.fit(W)
    assert rec["steps"] == DECLARED_STEPS and rec["declared"]["out_dim"] == 2
    ks = lambda X: E.ring8_exact_metrics(_f32(X), centers=C, sigma=RING_CAL["sigma"], rows=ROWS)["max_radial_ks"]  # noqa: E731
    assert abs(rec["max_abs_error"] - .0017) <= 5e-5
    assert abs(ks(W) - .0156) <= 5e-5 and abs(ks(fitted) - .0204) <= 5e-5


def test_synthetic_laws_are_not_the_declared_ones():
    """Parameters only (nothing is built or scored for the declared identities)."""
    assert SYN_LINE3.to_dict()["components"] != L.DECLARED.to_dict()["components"]
    assert SYN_LINE3.boundaries != L.DECLARED.boundaries and SYN_LINE3.cores != L.DECLARED.cores
    for ring in (RING6, RING_CAL):
        assert (ring["modes"], ring["radius"], ring["sigma"]) != (E.RING8_K, E.RING8_RADIUS, E.RING8_SIGMA)
        assert ring["radius"] != E.RING8_RADIUS and ring["sigma"] != E.RING8_SIGMA
    assert LINE3_ID not in E.EXACT_IDENTITIES and RING6_ID not in E.EXACT_IDENTITIES


def test_assignment_is_the_declared_monotone_permutation():
    z = declared_latents()
    w1 = _w32(tables.line3_witness(SYN_LINE3, ROWS))
    t1 = capacity._assign(z, w1).numpy()
    assert t1.dtype == np.float32 and t1.shape == (ROWS, 1)
    order = torch.argsort(z[:, 0], stable=True).numpy()
    assert np.array_equal(t1[order, 0], np.sort(w1[:, 0], kind="stable"))
    w2 = _w32(tables.ring8_witness(C6, RING6["sigma"], ROWS))
    t2 = capacity._assign(z, w2).numpy()
    order = torch.argsort(torch.atan2(z[:, 1], z[:, 0]), stable=True).numpy()
    ang = np.arctan2(t2[order, 1], t2[order, 0])
    assert (np.diff(ang) >= 0).all()                           # z-angle order receives witness-angle order
    key = lambda A: sorted(map(tuple, A.tolist()))  # noqa: E731
    assert key(t2) == key(w2)                                   # a permutation of the witness rows
    with pytest.raises(ValueError, match="no declared assignment for out_dim 3"):
        capacity.fit(np.zeros((ROWS, 3), dtype=np.float32), steps=1)


# ------------------------------------------------------------------ (3) determinism
def test_fit_is_bitwise_deterministic_and_isolated_from_global_rng():
    for W in (tables.line3_witness(SYN_LINE3, ROWS), tables.ring8_witness(C6, RING6["sigma"], ROWS)):
        torch.manual_seed(1)
        np.random.seed(1)
        a_tab, a_rec = capacity.fit(W, steps=DET_STEPS)
        torch.manual_seed(987654)
        torch.rand(1000)
        np.random.seed(5)
        b_tab, b_rec = capacity.fit(W, steps=DET_STEPS)
        assert a_tab.tobytes() == b_tab.tobytes() and common.table_sha256(a_tab) == common.table_sha256(b_tab)
        assert json.dumps(a_rec, sort_keys=True) == json.dumps(b_rec, sort_keys=True)
        assert a_rec["steps"] == DET_STEPS and torch.get_num_threads() == 1


_FRESH = """
import json, sys
sys.dont_write_bytecode = True
sys.path[:0] = [sys.argv[1] + "/lib", sys.argv[1] + "/controls"]
import numpy as np
import common
common.configure(*json.loads(sys.argv[4]))          # the fixture checkout (no environment override exists)
import capacity
W = np.load(sys.argv[2])
tab, rec = capacity.fit(W, steps=int(sys.argv[3]))
print(json.dumps(dict(sha=common.table_sha256(tab), rec=rec), sort_keys=True))
"""


@slow
def test_fit_is_bitwise_deterministic_in_a_fresh_process(tmp_path):
    W = tables.line3_witness(SYN_LINE3, ROWS)
    np.save(tmp_path / "w.npy", W)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(common.MASTER))
    checkout = json.dumps([str(common.MASTER), common.MASTER_COMMIT_FULL, common.MASTER_SOURCE_SHA256])
    out = subprocess.run([sys.executable, "-B", "-c", _FRESH, str(V3), str(tmp_path / "w.npy"), str(DET_STEPS),
                          checkout],
                         cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=200)
    assert out.returncode == 0, out.stderr[-2000:]
    fresh = json.loads(out.stdout.strip().splitlines()[-1])
    tab, rec = capacity.fit(W, steps=DET_STEPS)
    assert fresh["sha"] == common.table_sha256(tab)
    assert fresh["rec"] == json.loads(json.dumps(rec))


# ------------------------------------------------------------------ (4) refusal of a card that is not frozen
def _stubbed(monkeypatch, identity, dim, metrics_fn):
    calls = []

    def fit(witness, *, steps=capacity.DECLARED["steps"], log=None, tag="capacity"):
        calls.append(("fit", steps))
        return np.ascontiguousarray(witness, dtype=np.float32).reshape(ROWS, dim), {"steps": 0}

    monkeypatch.setattr(capacity, "fit", fit)
    monkeypatch.setattr(capacity, "exact_eval", synthetic_exact_eval(identity, dim, metrics_fn, calls))
    return calls


@pytest.mark.parametrize("kind", ["line3", "ring6"])
def test_run_refuses_a_card_with_null_thresholds(monkeypatch, kind):
    ident, card, W, fn, dim = ((LINE3_ID, line3_card(), tables.line3_witness(SYN_LINE3, ROWS), line3_metrics, 1)
                               if kind == "line3" else
                               (RING6_ID, ring6_card(), tables.ring8_witness(C6, RING6["sigma"], ROWS),
                                ring6_metrics, 2))
    assert card["thresholds"] is None
    _stubbed(monkeypatch, ident, dim, fn)
    with pytest.raises(gap_v3.CardError, match="thresholds are null"):
        capacity.run(ident, card, W)
    for th, msg in (({"gates": {}}, "no frozen tau/zero"), ("frozen", "thresholds must be")):
        with pytest.raises(gap_v3.CardError, match=msg):
            capacity.run(ident, dict(card, thresholds=th), W)


def test_run_refuses_null_thresholds_before_fitting_or_scoring(monkeypatch):
    """Fixer (B-1 review): capacity.run checks the card (gap_v3.frozen) before the 20000-step fit and before
    exact_eval.score_table, so a non-frozen card never gets a fitted table scored against its law."""
    calls = _stubbed(monkeypatch, LINE3_ID, 1, line3_metrics)
    with pytest.raises(gap_v3.CardError, match="thresholds are null"):
        capacity.run(LINE3_ID, line3_card(), tables.line3_witness(SYN_LINE3, ROWS))
    assert calls == []


def test_run_refuses_a_card_of_another_identity_before_fitting_or_scoring(monkeypatch):
    """Fixer (B-1 review): one identity's (frozen-shaped) card never gates another identity's table."""
    card = line3_card()
    card["thresholds"] = {"gates": {gap_v3.gate_key(g): {"tau": 1.0, "zero": 0.0} for g in card["gates"]}}
    gap_v3.frozen(card)                                       # frozen-shaped: only the id differs
    calls = _stubbed(monkeypatch, RING6_ID, 1, line3_metrics)
    with pytest.raises(gap_v3.CardError, match="card id"):
        capacity.run(RING6_ID, card, tables.line3_witness(SYN_LINE3, ROWS))
    assert calls == []

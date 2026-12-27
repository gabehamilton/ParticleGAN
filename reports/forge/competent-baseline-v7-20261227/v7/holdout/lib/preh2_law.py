"""Pre-H2 law `api-line1d-preh2-exact` (v6 stage P): loader, provenance guard, oracle, control builders and the
coherent-offset band.

Design: placement/preh2/DESIGN.md 3.3 (C6) and critique I4, I11. The law is never typed into this file:
``DECLARED()`` and ``CATALOG()`` read the bound draw result v6/preh2/draw/draw-result.json (sidecar-checked; once the
step-B card exists, also its draw.result_file_sha256) and rebuild the law from the draw's spec, which must reproduce
the draw's law_sha256. Before P1 they raise LawNotDrawn, so no pre-H2 scorer can exist before the law does. Under
pytest the result path comes only from $PREH2_TEST_DRAW_RESULT and the real path is refused (critique I11).

The evaluator is H1's (exact_eval.line3_exact_metrics) and the witness/defect constructors are H1's (tables.line3_*),
both v6 byte copies. score_table is the guard: it refuses anything but a hashed (256, 1) float32 table of THIS
identity and evaluates with law=DECLARED() looked up at call time. Nothing here derives a threshold or a verdict.
"""
from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping
from pathlib import Path

import numpy as np

try:  # imported as lib.preh2_law
    from . import common, exact_eval, line3_law, tables  # type: ignore
except ImportError:  # imported with v6/lib on sys.path
    import common  # type: ignore
    import exact_eval  # type: ignore
    import line3_law  # type: ignore
    import tables  # type: ignore

IDENTITY = common.ID_PREH2
IDENTITY_R2 = IDENTITY + "-r2"
ROWS = common.ROWS
GUARD_VERSION = "v6-preh2-guard-1"
DRAW_RESULT = common.PREH2_DIR / "draw" / "draw-result.json"
TEST_ENV = "PREH2_TEST_DRAW_RESULT"
REFUSED_IDS = (common.ID_H1, common.ID_PROXY, common.ID_PREH1, common.ID_R8A, common.ID_R8H, common.ID_G1D)

GATES = {"mass_tv": ("<=", "mass"), "min_mass_ratio": (">=", "mass"), "comp_w1": ("<=", "scale"),
         "comp_ks": ("<=", "scale"), "outlier_mass": ("<=", "mass"), "mix_ks": ("<=", "scale")}

# Power controls (pre-H1 critique I4, unchanged), declared before any threshold exists; neither changes a tau.
V4_MISS_MIX_KS = 0.0233
RANK_BLOCK = {"start": 18, "size": 11, "shift": 6}

# Coherent-offset band (pre-H2 critique I4; owner decision 9). delta*(k, s) = the smallest d in OFFSET_GRID for which
# moving every witness row of component k by s*d fails the frozen joint gate. Gating: pre-H1's min delta* (computed by
# code from the frozen pre-H1 card) <= min over (k, s) of delta* <= OFFSET_U, the coherent laplace offset of the scored
# v5 miss (placement/v5-verify/diagnosis.md: -.0076 at update 1200), an owner-chosen point of the observed miss range
# (decision 9), not a derived bound; on OFFSET_GRID the effective cap is .0075. Failing the band is NOT_ADMITTED, never
# FAIL.
OFFSET_GRID = tuple(round(0.0005 * i, 4) for i in range(1, 61))
OFFSET_U = 0.0076
PREH1_CARD = common.O / "v5" / "preh1" / f"{common.ID_PREH1}.json"
PREH1_CARD_SHA256 = "7702dc2eaa9457ac24a9cf55b5b14aa83d43fe505d2f76834bd347f654e94e5a"
PREH1_RESULT = common.O / "v5" / "preh1" / "draw" / "draw-result.json"
PREH1_RESULT_SHA256 = "9f01a5964c37a8005026c6dbc6a8569741818f78542a733e549045c4a4052598"
PREH1_LAW_SHA256 = "fed92f2054d61cee0b9506ab5b9b98cb454a53fc35041d2eea0815a9451a6179"


class LawNotDrawn(RuntimeError):
    """No bound pre-H2 draw result exists (before P1), or a test tried to load the real one."""


# ---------------------------------------------------------------- loader (C6)
def law_from_spec(spec, name):
    """The Line3Law of a preh1/preh2 draw spec (integer hundredths), preh1_draw.law_of's construction."""
    make = {"normal": line3_law.normal, "uniform": line3_law.uniform, "laplace": line3_law.laplace}
    return line3_law.Line3Law(
        components=tuple(make[f](p[0] / 100, p[1] / 100) for f, p in zip(spec["families"], spec["params_c"])),
        masses=tuple(m / 100 for m in spec["masses_pct"]), boundaries=tuple(b / 100 for b in spec["boundaries_c"]),
        cores=tuple((lo / 100, hi / 100) for lo, hi in spec["cores_c"]), rows=ROWS, name=name)


def result_path():
    if os.environ.get("PYTEST_CURRENT_TEST"):
        p = os.environ.get(TEST_ENV)
        if not p:
            raise LawNotDrawn(f"under pytest the pre-H2 draw result comes only from ${TEST_ENV}")
        p = Path(p).resolve()
        if p.is_relative_to(common.PREH2_DIR.resolve()) or p.is_relative_to((common.V6 / "preh2-r2").resolve()):
            raise LawNotDrawn("tests never load the real pre-H2 draw result")
        return p
    return DRAW_RESULT


_CACHE = {}


def _load():
    path = result_path()
    if str(path) in _CACHE:
        return _CACHE[str(path)]
    if not path.is_file():
        raise LawNotDrawn(f"{path.name} missing: no pre-H2 law exists before P1")
    side = path.with_suffix(".sha256")
    sha = common.sha256_file(path)
    if not side.is_file() or side.read_text().split() != [sha, path.name]:
        raise LawNotDrawn(f"{side.name} does not bind {path.name}")
    card = common.PREH2_STEP_B / f"{IDENTITY}.json"
    if path == DRAW_RESULT and card.is_file() and json.loads(card.read_text())["draw"]["result_file_sha256"] != sha:
        raise LawNotDrawn("the draw result is not the one the step-B card binds")
    doc = json.loads(path.read_text())
    res = doc["result"]
    if res.get("status") != "ACCEPTED" or doc.get("identity") not in (IDENTITY, IDENTITY_R2):
        raise LawNotDrawn(f"{path.name}: no accepted pre-H2 law")
    law = law_from_spec(res["spec"], res["identity"])
    if law.sha256() != res["law_sha256"]:
        raise LawNotDrawn("the law rebuilt from the draw spec does not reproduce law_sha256")
    d = res["derived"]
    catalog = dict(witness=d["witness"], defects=d["defects"], catch_map=d["catch_map"], damage_x=d["damage_x"],
                   comp_ks_eps_g=d["comp_ks_eps_g"], allocation=d["allocation"])
    _CACHE[str(path)] = (law, catalog, dict(file_sha256=sha, result_sha256=doc["result_sha256"],
                                            law_sha256=res["law_sha256"]))
    return _CACHE[str(path)]


def DECLARED():  # noqa: N802  (a call, never a definition-time default)
    return _load()[0]


def CATALOG():  # noqa: N802
    return _load()[1]


def DRAW():  # noqa: N802
    return _load()[2]


def catalog_of(derived):
    """The CATALOG form of a draw's ``derived`` block (synthetic laws in tests)."""
    return dict(witness=derived["witness"], defects=derived["defects"], catch_map=derived["catch_map"],
                damage_x=derived["damage_x"], comp_ks_eps_g=derived["comp_ks_eps_g"],
                allocation=derived["allocation"])


# ---------------------------------------------------------------- law descriptions
def formula(law=None):
    law = DECLARED() if law is None else law
    parts = []
    for c, m in zip(law.components, law.masses):
        body = {"normal": f"N({c.a:.2f}, {c.b:.2f}^2)", "uniform": f"U[{c.a:.2f}, {c.b:.2f}]",
                "laplace": f"Laplace({c.a:.2f}, b={c.b:.2f})"}[c.kind]
        parts.append(f".{round(m * 100):02d} {body}")
    return " + ".join(parts)


def law_block(law=None):
    law = DECLARED() if law is None else law
    d = law.to_dict()
    d.update(formula=formula(law),
             mass_reference=f"allocation a_k/{law.rows} = {list(law.alloc)} (never the raw masses)",
             sampler_call="line3_law.sample_line3(n, generator, law=<this law>): u = rand(n), v = rand(n), "
                          "g = randn(n) float32 in this order; component by u against cumsum(masses)")
    return d


def narrowest(law=None):
    law = DECLARED() if law is None else law
    sds = [c.sd for c in law.components]
    return sds.index(min(sds))


def rank_block(law, rows, k=None, start=RANK_BLOCK["start"], size=RANK_BLOCK["size"], shift=RANK_BLOCK["shift"]):
    """Power control (i): component k's (default: the narrowest) witness ranks start..start+size-1 take the witness
    values of ranks +shift."""
    v = tables.as_line3_law(law)
    a = v.alloc(rows)
    k = narrowest(law) if k is None else int(k)
    n = int(a[k])
    if not (0 <= start and start + size - 1 + shift < n and size >= 1 and shift >= 1):
        raise ValueError(f"rank block {start}..{start + size - 1} + {shift} does not fit a {n}-row component")
    X = tables.line3_witness(v, rows)
    base = int(np.sum(a[:k]))
    r = np.arange(start, start + size)
    X[base + r, 0] = v.quantile(k, (r + shift + .5) / n)
    return X


def damage_x(law=None):
    law = DECLARED() if law is None else law
    return round(float(law.cores[0][0]) - 1.0, 2)


def build(spec, law=None):
    return tables.build(spec, law=DECLARED() if law is None else law, rows=ROWS)


# ---------------------------------------------------------------- the guard
def score_table(identity_id, table, table_sha256, w=None):
    """Pre-H2 scoring through the provenance guard; law=DECLARED() read at call time."""
    return _guarded(identity_id, table, table_sha256, w, DECLARED(), GUARD_VERSION)


def synthetic_scorer(law):
    """TESTS ONLY: the same guard on a synthetic law (guard '<GUARD_VERSION>-synthetic'); refuses a law named as the
    pre-H2 identity."""
    if law.name in (IDENTITY, IDENTITY_R2):
        raise ValueError("synthetic_scorer refuses a law named as the pre-H2 identity (use score_table)")

    def scorer(identity_id, table, table_sha256, w=None):
        return _guarded(identity_id, table, table_sha256, w, law, GUARD_VERSION + "-synthetic")
    return scorer


def _guarded(identity_id, table, table_sha256, w, law, guard):
    if isinstance(table, Mapping):
        raise ValueError(f"score_table refuses a dict (source={table.get('source')!r}); only a served ndarray table "
                         "is scored")
    if not isinstance(table, np.ndarray):
        raise ValueError(f"score_table needs a numpy ndarray table, got {type(table).__name__}")
    if identity_id != IDENTITY:
        raise ValueError(f"{identity_id!r} is not the pre-H2 identity {IDENTITY!r}")
    if table.shape != (ROWS, 1):
        raise ValueError(f"{identity_id}: table shape {table.shape} != {(ROWS, 1)}")
    if table.dtype.kind != "f":
        raise ValueError(f"table dtype {table.dtype} is not floating point")
    f32 = np.ascontiguousarray(table, dtype=common.TABLE_DTYPE)
    if not np.array_equal(f32.astype(table.dtype), table, equal_nan=True):
        raise ValueError("table values are not exactly representable in float32 (the hash binds float32 bytes)")
    observed = common.table_sha256(table)
    if observed != table_sha256:
        raise ValueError(f"table sha256 mismatch: observed {observed}, expected {table_sha256}")
    metrics = exact_eval.line3_exact_metrics(f32.astype(np.float64), w, law=law, rows=ROWS)
    metrics.update(identity=identity_id, table_sha256=observed, evaluator=exact_eval.EVALUATOR_VERSION,
                   guard=guard, law_sha256=law.sha256(),
                   weights="uniform 1/P" if w is None else
                   "sha256:" + common.sha256_bytes(np.ascontiguousarray(w, dtype="<f8").tobytes()))
    return metrics


def oracle_metrics(law=None):
    return exact_eval.line3_oracle_metrics(law=DECLARED() if law is None else law, grid_points=200001, tail=1e-17)


def core_fractions(x, law=None):
    law = DECLARED() if law is None else law
    x = np.asarray(x, dtype=np.float64).reshape(-1)
    return [float(np.mean((x >= lo) & (x <= hi))) for lo, hi in law.cores]


def binomial_ok(fractions, masses, n, z=4.0):
    return all(abs(f - m) <= z * math.sqrt(m * (1 - m) / n) for f, m in zip(fractions, masses))


# ---------------------------------------------------------------- coherent-offset band (critique I4)
def shifted(witness, law, k, delta):
    """The float32 witness with component k's rows moved by delta (float64 arithmetic, cast to float32)."""
    a = law.alloc
    base = int(sum(a[:k]))
    X = np.asarray(witness, dtype=np.float32).astype(np.float64).copy()
    X[base:base + a[k], 0] += delta
    return np.ascontiguousarray(X.astype(common.TABLE_DTYPE))


def offset_table(card, law, witness, metrics_fn, joint_gate):
    """{"k+"/"k-": delta*} (None when no grid value fails): the smallest d in OFFSET_GRID for which moving component
    k's witness rows by +-d fails ``joint_gate(card, metrics_fn(table))``."""
    out = {}
    for k in range(law.K):
        for s, tag in ((1, "+"), (-1, "-")):
            out[f"{k}{tag}"] = next((d for d in OFFSET_GRID
                                     if not joint_gate(card, metrics_fn(shifted(witness, law, k, s * d)))), None)
    return out


def offset_min(table):
    vals = [v for v in table.values() if v is not None]
    return min(vals) if len(vals) == len(table) else None


def preh1_reference():
    """(pre-H1 law, frozen pre-H1 card): the law rebuilt from the bound v5 draw result, sha-checked against the frozen
    card (control 7's second wrong law, control 9's second negative stream, the offset band's lower bound)."""
    if common.sha256_file(PREH1_CARD) != PREH1_CARD_SHA256 or common.sha256_file(PREH1_RESULT) != PREH1_RESULT_SHA256:
        raise ValueError("the pre-H1 card or draw result is not the bound file")
    card = json.loads(PREH1_CARD.read_text())
    law = law_from_spec(json.loads(PREH1_RESULT.read_text())["result"]["spec"], common.ID_PREH1)
    if law.sha256() != PREH1_LAW_SHA256 or card["law"]["law_object_sha256"] != PREH1_LAW_SHA256:
        raise ValueError("the pre-H1 law does not rebuild")
    return law, card


def preh1_offset_reference():
    """(min delta*, table) of the frozen pre-H1 card: its law, its witness and its frozen thresholds, scored by
    exact_eval.line3_exact_metrics under the pre-H1 law."""
    import gap_v3
    law, card = preh1_reference()
    W = np.ascontiguousarray(tables.build(card["witness"], law=law, rows=ROWS).astype(common.TABLE_DTYPE))
    fn = lambda T: exact_eval.line3_exact_metrics(T.astype(np.float64), None, law=law, rows=ROWS)  # noqa: E731
    table = offset_table(card, law, W, fn, lambda c, m: gap_v3.joint_gate(c, m)["passed"])
    return offset_min(table), table


def offset_band(table, lower, upper=OFFSET_U):
    m = offset_min(table)
    ok = m is not None and lower is not None and lower <= m <= upper
    return dict(min=m, lower=lower, upper=upper, passed=bool(ok), table=dict(table),
                rule="pre-H1 min delta* <= min_(k,s) delta* <= .0076 (owner decision 9)")


_OFFSET_LOWER = {}


def offset_lower():
    """pre-H1's min delta* (cached per process)."""
    if "v" not in _OFFSET_LOWER:
        _OFFSET_LOWER["v"] = preh1_offset_reference()[0]
    return _OFFSET_LOWER["v"]


# ---------------------------------------------------------------- the card's gates and the admissibility preview
def card_gates(law, catalog):
    """H1's six gates with the law-relative lattice/eps_g and the catalog's catch map (the step-B card's gates)."""
    m256 = {"kind": "multiples", "step": 1 / 256}
    C = catalog["catch_map"]

    def g(metric, op, cls, eps_g=None, lattice=None, why=None):
        out = dict(metric=metric, op=op, **{"class": cls}, badness="1-x" if op == ">=" else "x", eps_g=eps_g,
                   lattice=lattice, catches=list(C[f"{metric}{op}"]))
        if why:
            out["eps_g_reason"] = why
        return out
    return [g("mass_tv", "<=", "mass", lattice=m256),
            g("min_mass_ratio", ">=", "mass", lattice={"alloc": list(law.alloc), "kind": "ratios", "rows": ROWS}),
            g("comp_w1", "<=", "scale", eps_g="witness", why="the witness's own constructive W1 (D2)"),
            g("comp_ks", "<=", "scale", eps_g=catalog["comp_ks_eps_g"],
              why=f"1/(2n) for the {min(law.alloc)}-row smallest component table"),
            g("outlier_mass", "<=", "mass", lattice=m256),
            g("mix_ks", "<=", "scale", eps_g=1 / 512, why="1/(2n) for the 256-row table")]


def _as_table(X):
    T = np.ascontiguousarray(np.asarray(X, dtype=np.float64).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def preview(card, law, scorer, lower=None, gating=True):
    """The deterministic, fixture-free part of admission (admit_preh2.admit and the draw's ``admissible``
    criterion): reference tables, edge margins, scores, oracle, gap_v3.derive_exact, power (ii) and the
    coherent-offset band on the derived thresholds. Returns a dict; ``failures`` empty = admissible."""
    import gap_v3
    import copy
    refs = {"witness": _as_table(build(card["witness"], law))}
    for name, spec in card["defects"].items():
        refs[name] = _as_table(build(spec, law))
    margins = {n: law.edge_margin(T.astype(np.float64)) for n, (T, _) in refs.items()}
    close = sorted(n for n, (m, _) in margins.items() if not m >= line3_law.EDGE_MARGIN_MIN)
    metrics = {name: scorer(IDENTITY, T, sha) for name, (T, sha) in refs.items()}
    oracle = oracle_metrics(law)
    der = gap_v3.derive_exact(card, metrics["witness"], {k: v for k, v in metrics.items() if k != "witness"}, oracle)
    fails = list(der["admission"]["failures"])
    if close:
        fails.append(f"edge margin: {close} within {1e-6} of an edge (INDETERMINATE)")
    tau_mix = next((r["tau"] for r in der["gates"] if r["key"] == "mix_ks<="), None)
    power_ii = tau_mix is not None and tau_mix <= V4_MISS_MIX_KS
    if tau_mix is not None and not power_ii:
        fails.append(f"power (ii): tau(mix_ks<=) {tau_mix} > {V4_MISS_MIX_KS} (the v4 miss would pass)")
    tmp = copy.deepcopy(card)
    tmp["thresholds"] = gap_v3.thresholds_block(der)
    band = None
    if der["admitted"]:
        lower = offset_lower() if lower is None else lower
        fn = lambda X: scorer(IDENTITY, X, common.table_sha256(X))  # noqa: E731
        table = offset_table(tmp, law, refs["witness"][0], fn, lambda c, m: gap_v3.joint_gate(c, m)["passed"])
        band = dict(offset_band(table, lower), gating=gating,
                    lower_source="pre-H1's min delta* (preh1_offset_reference on the frozen pre-H1 card)")
        if gating and not band["passed"]:
            fails.append(f"coherent-offset band: min delta* {band['min']} not in [{lower}, {OFFSET_U}]")
    return dict(failures=fails, derivation=der, refs=refs, margins=margins, metrics=metrics, oracle=oracle,
                card=tmp, tau_mix=tau_mix, power_ii=power_ii, band=band)


def draw_preview(law, derived):
    """The draw's ``admissible`` criterion (critique I4, owner decision 9): preview() on the card skeleton
    (H1's gates, the derived catalog) with the guarded evaluator under ``law`` (guard '<GUARD_VERSION>-preview')."""
    cat = catalog_of(derived)
    card = dict(id=IDENTITY, cohort="atoms", gates=card_gates(law, cat), structural=[], witness=cat["witness"],
                defects=cat["defects"], catch_map=cat["catch_map"], thresholds=None)

    def scorer(identity_id, table, table_sha256, w=None):
        return _guarded(identity_id, table, table_sha256, w, law, GUARD_VERSION + "-preview")
    pv = preview(card, law, scorer)
    taus = {r["key"]: r.get("tau") for r in pv["derivation"]["gates"]}
    return dict(failures=pv["failures"], taus=taus, band=pv["band"])

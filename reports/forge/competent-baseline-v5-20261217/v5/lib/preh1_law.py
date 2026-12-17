"""Pre-H1 law `api-line1d-preh1-exact` (v5 stage P): declared parameters, catalog literals, provenance guard, oracle.

Binding: placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md decision 1; design placement/preh1/DESIGN.md.
The law was drawn by rule preh1-law-draw-v1 (lib/preh1_draw.py, v5/preh1/draw/draw-result.json). The literals below
equal the draw; declare_preh1.py (P2) refuses unless DECLARED.sha256() and the catalog equal draw-result.json.

    P = .35 U[-3.05, -2.11] + .20 N(-0.90, 0.18^2) + .45 Laplace(1.65, b=.11)     allocation 90/51/115

The evaluator is H1's (exact_eval.line3_exact_metrics, the same six gate metrics) and the witness/defect constructors
are H1's (tables.line3_*), both byte copies of v4 and law-parametric. Only the guard is new: score_table refuses
anything but a hashed (256, 1) float32 table of THIS identity and always evaluates with law=DECLARED, looked up at
call time (never a definition-time default; critique I7). Nothing here derives a threshold or a verdict.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np

try:  # imported as lib.preh1_law (namespace package rooted at v5/)
    from . import common, exact_eval, line3_law, tables  # type: ignore
except ImportError:  # imported with v5/lib itself on sys.path
    import common  # type: ignore
    import exact_eval  # type: ignore
    import line3_law  # type: ignore
    import tables  # type: ignore

IDENTITY = common.ID_PREH1
ROWS = common.ROWS
GUARD_VERSION = "v5-preh1-guard-1"
DRAW_LAW_SHA256 = "fed92f2054d61cee0b9506ab5b9b98cb454a53fc35041d2eea0815a9451a6179"   # draw-result law_sha256
DRAW_RESULT_SHA256 = "2d71a381aa3a840b22e0e4336fa163f265643e00961408360148cd0703761152"  # its result_sha256

DECLARED = line3_law.Line3Law(
    components=(line3_law.uniform(-3.05, -2.11), line3_law.normal(-0.90, 0.18), line3_law.laplace(1.65, 0.11)),
    masses=(0.35, 0.20, 0.45),
    boundaries=(-1.86, 0.40),
    cores=((-3.07, -2.09), (-1.62, -0.18), (0.99, 2.31)),
    rows=ROWS,
    name=IDENTITY,
)

# The six H1 gates (metric -> raw op, class); preh1_host/declare assert equality with h1_host.H1_GATES.
GATES = {"mass_tv": ("<=", "mass"), "min_mass_ratio": (">=", "mass"), "comp_w1": ("<=", "scale"),
         "comp_ks": ("<=", "scale"), "outlier_mass": ("<=", "mass"), "mix_ks": ("<=", "scale")}

# draw-result.json result.derived (law-relative H1 catalog rules of preh1-law-draw-v1), literally.
WITNESS = {"constructor": "tables.line3_witness", "params": {}}
DEFECTS = {
    "collapse_k1": {"constructor": "tables.line3_collapse", "params": {"drop": 1}},
    "deltas3": {"constructor": "tables.line3_deltas", "params": {}},
    "gauss_mm": {"constructor": "tables.line3_gauss_mm", "params": {}},
    "tv0.10": {"constructor": "tables.line3_tv", "params": {"masses": [0.3, 0.15, 0.55]}},
    "width0.75": {"constructor": "tables.line3_width", "params": {"f": 0.75}},
    "width0.9": {"constructor": "tables.line3_width", "params": {"f": 0.9}},
    "width1.1": {"constructor": "tables.line3_width", "params": {"f": 1.1}},
    "width1.33": {"constructor": "tables.line3_width", "params": {"f": 1.33}},
    "shape_swap": {"constructor": "tables.line3_shape_swap", "params": {"components": [0, 2]}},
    "edge_blur": {"constructor": "tables.line3_edge_blur", "params": {"k": 0, "s": 0.094, "tol": 1e-12}},
    "stray4": {"constructor": "tables.line3_move", "params": {"moves": [[0, 2, -5.29], [2, 2, 3.21]]}},
    "bridge6": {"constructor": "tables.line3_move", "params": {"moves": [[0, 3, -1.98], [2, 3, 0.69]],
                                                               "require_same_cell": True}},
}
CATCH = {"mass_tv<=": ["tv0.10"], "min_mass_ratio>=": ["collapse_k1"],
         "comp_w1<=": ["deltas3", "width0.75", "width0.9", "width1.1", "width1.33"],
         "comp_ks<=": ["shape_swap", "edge_blur"], "outlier_mass<=": ["stray4", "bridge6"], "mix_ks<=": ["gauss_mm"]}
DAMAGE_X = -4.07                       # core 0 lower end - 1.00 (outside every core)
COMP_KS_EPS_G = 1 / 102                # 1/(2n), n = 51 rows (the smallest component)

# Power controls (critique I4), declared at P2 before any threshold exists; neither changes a tau.
V4_MISS_MIX_KS = 0.0233                # the observed v4 proxy miss (t4_nash_v3_placement, update 1200)
RANK_BLOCK = {"start": 18, "size": 11, "shift": 6}   # v4 miss: ranks 18-28 of the narrow component, ~6/256


def formula(law=None):
    law = DECLARED if law is None else law
    parts = []
    for c, m in zip(law.components, law.masses):
        body = {"normal": f"N({c.a:.2f}, {c.b:.2f}^2)", "uniform": f"U[{c.a:.2f}, {c.b:.2f}]",
                "laplace": f"Laplace({c.a:.2f}, b={c.b:.2f})"}[c.kind]
        parts.append(f".{round(m * 100):02d} {body}")      # preh1_draw.formula's format (masses on a .05 grid)
    return " + ".join(parts)


def law_block(law=None):
    """The JSON law block of the case and card: Line3Law.to_dict() plus formula, mass reference and sampler."""
    law = DECLARED if law is None else law
    d = law.to_dict()
    d.update(formula=formula(law),
             mass_reference=f"allocation a_k/{law.rows} = {list(law.alloc)} (never the raw masses)",
             sampler_call="line3_law.sample_line3(n, generator, law=<this law>): u = rand(n), v = rand(n), "
                          "g = randn(n) float32 in this order; component by u against cumsum(masses)")
    return d


def narrowest(law=None):
    """Index of the smallest-sd component (ties to the lower index)."""
    law = DECLARED if law is None else law
    sds = [c.sd for c in law.components]
    return sds.index(min(sds))


def rank_block(law, rows, k=None, start=RANK_BLOCK["start"], size=RANK_BLOCK["size"], shift=RANK_BLOCK["shift"]):
    """Power control (critique I4): on the witness, component k's (default: the narrowest) atoms at within-component
    ranks start..start+size-1 take the witness values of ranks +shift, i.e. Q_k((r + shift + .5)/a_k). Mass, cells
    and cores are unchanged; the table CDF lags the law by about shift/rows over [x_start, x_start+shift)."""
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
    """Damage-control target: core 0's lower end minus 1.00 (outside every core); -4.07 for DECLARED."""
    law = DECLARED if law is None else law
    return round(float(law.cores[0][0]) - 1.0, 2)


def build(spec, law=None):
    """A reference table from its card form (tables.build with law and rows 256), float64 (rows, 1)."""
    return tables.build(spec, law=DECLARED if law is None else law, rows=ROWS)


def score_table(identity_id, table, table_sha256, w=None):
    """Pre-H1 scoring through the provenance guard (exact_eval.score_table rules): refuses a dict (oracle) or any
    non-ndarray, any identity but pre-H1 (H1 and the proxy included), a shape other than (256, 1), a non-float dtype,
    values not exactly float32, and a sha256 mismatch. Evaluates exactly the hashed float32 values with
    exact_eval.line3_exact_metrics(X, w, law=DECLARED, rows=256), DECLARED read at call time."""
    return _guarded(identity_id, table, table_sha256, w, DECLARED, GUARD_VERSION)


def synthetic_scorer(law):
    """TESTS ONLY: the same guard on a synthetic law. Metrics carry guard '<GUARD_VERSION>-synthetic' and the
    synthetic law sha, so they can never be taken for pre-H1 results (run_preh1 marks such cells INVALID)."""
    if law.sha256() == DRAW_LAW_SHA256:
        raise ValueError("synthetic_scorer refuses the declared pre-H1 law (use score_table)")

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
        raise ValueError(f"{identity_id!r} is not the pre-H1 identity {IDENTITY!r}")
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
    """Admission check (a) only: exact_eval.line3_oracle_metrics(law, grid_points=200001, tail=1e-17)."""
    return exact_eval.line3_oracle_metrics(law=DECLARED if law is None else law, grid_points=200001, tail=1e-17)


def core_fractions(x, law=None):
    """Fractions of x inside each closed core of law (sampler-binding control; cores, not cells, so a stream of
    another law fails clearly while the declared law loses at most its tail mass, .00113 for DECLARED)."""
    law = DECLARED if law is None else law
    x = np.asarray(x, dtype=np.float64).reshape(-1)
    return [float(np.mean((x >= lo) & (x <= hi))) for lo, hi in law.cores]


def binomial_ok(fractions, masses, n, z=4.0):
    """Every |fraction_k - mass_k| <= z binomial sd (sampler-binding control)."""
    return all(abs(f - m) <= z * math.sqrt(m * (1 - m) / n) for f, m in zip(fractions, masses))

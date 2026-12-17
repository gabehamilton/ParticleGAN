"""Policy v3 witness and defect table constructors (code only: nothing here scores, gates or samples).

Binding: ruling 1 (the pass bar is anchored on the constructive witness realizable at the task's capacity: the
quantile-stratified atom table), ruling 2 (the defect catalog is frozen in a hashed declaration before any rate is
computed; this file is the catalog's code), D2 (typed rule, canonical witness only), D7 (ring8 re-declared as exact
pure-atom identities with the REVISION-2 catalog verbatim), D1 (H1 `api-line3-shapes-exact` confirmation-stage catalog,
mass allocation 128/77/51). Spec: v3/SPEC-A.md section 3.

Every constructor is a pure, deterministic function of its law parameters plus its defect parameters and returns a
new float64 (rows x d) array (ring: d = 2, mode-major; line3: d = 1, component-major). No RNG is consumed, no metric or
gate is evaluated. Declared law parameters are bound in step B (card `params`); tests use synthetic laws.

Ring law parameters: `(centers (K, 2), sigma, rows)`. Constructors that need ring geometry (gauss_mm, arc stray) require
phase-0, origin-centred, equally spaced centers (`ring_centers(K, radius)` within 1e-12) and raise otherwise.

Line3 law parameter (see `_LawView`): B1's `line3_law.Line3Law` object (declared: `line3_law.DECLARED`), a plain dict
(`DictLine3Law`, also accepts `Line3Law.to_dict()` output), or a method-style duck object:
  law.masses            nominal component masses (sequence, K)
  law.kinds             component kinds, each "normal" | "uniform" | "laplace" (sequence, K)
  law.alloc(rows)       optional; integer allocation; must equal `allocate(law.masses, rows)` (checked)
  law.quantile_k(k, u)  component-k quantile, vectorized over a float64 ndarray u, same shape out
  law.median(k)         component-k median (float)
  law.component_moments(k) -> (mean, sd)
  law.cells             optional; K half-open cells [lo, hi) as pairs, or the K-1 interior edges (needed by bridge6)
  law.uniform_bounds(k) optional; else taken from quantile_k(k, [0, 1]) for a "uniform" component (edge_blur)
Allocation is always `allocate(masses, rows)` (largest remainder); a law that declares `rows` refuses other row counts.
The DECLARED H1 tables are constructed from `line3_law.DECLARED` only (one quantile source for the witness, the defects
and B1's evaluator). The dict path's closed forms agree with line3_law to a few ulps but are NOT byte-bound; use them
for synthetic laws.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from functools import partial
import numpy as np
from scipy import special

__all__ = [
    "GOLDEN", "allocate", "stratified_unit", "stratified_table", "median_ranks",
    "ring_centers", "ring_mass_vec", "ring8_witness", "ring_collapse", "ring_deltas", "ring_gauss_mm", "ring_tv",
    "ring_width", "ring_stray",
    "DictLine3Law", "as_line3_law", "uniform_normal_conv_cdf", "line3_witness", "line3_collapse", "line3_deltas",
    "line3_gauss_mm", "line3_tv", "line3_width", "line3_shape_swap", "line3_edge_blur", "line3_move",
    "RING8_DEFECTS", "LINE3_DEFECTS", "RING8_CATCH", "LINE3_CATCH", "CONSTRUCTORS", "constructor_spec", "build",
]

# ====================================================================== 3.1 shared (copies of P1-admission-v2/p1common.py)
GOLDEN = math.pi * (3 - math.sqrt(5))


def stratified_unit(k):
    """Copy of p1common.stratified_unit: k-point quantile-stratified standard 2-D normal table, radius at the chi2(2)
    quantile midpoints sqrt(-2 ln(1-(i+.5)/k)), angle i * golden angle."""
    i = np.arange(k)
    r = np.sqrt(-2 * np.log(1 - (i + .5) / k))
    th = i * GOLDEN
    return np.stack([r * np.cos(th), r * np.sin(th)], 1)


def allocate(masses, rows):
    """Copy of p1common.allocate: floor(rows*m) then largest remainder, ties to the lower component index."""
    m = np.asarray(masses, dtype=np.float64)
    m = m / m.sum()
    raw = rows * m
    base = np.floor(raw + 1e-12).astype(int)
    rem = raw - base
    order = sorted(range(len(m)), key=lambda k: (-round(rem[k], 12), k))
    for k in order[: rows - int(base.sum())]:
        base[k] += 1
    assert base.sum() == rows
    return base


def stratified_table(means, covs, masses, rows):
    """Copy of p1common.stratified_table: per component k, n_k = allocate(masses)[k] rows; atoms = mean_k + L_k s_i,
    L_k = cholesky(cov_k), s_i = stratified_unit(n_k)[i]. Mode-major order."""
    means, covs = np.asarray(means, dtype=np.float64), np.asarray(covs, dtype=np.float64)
    out = []
    for k, n_k in enumerate(allocate(masses, rows)):
        L = np.linalg.cholesky(covs[k])
        out.append(means[k] + stratified_unit(int(n_k)) @ L.T)
    return np.concatenate(out)


def median_ranks(n, j):
    """The j indices of 0..n-1 closest to (n-1)/2, lower index first on ties (SPEC-A 3.3).
    (128, 2) -> [63, 64]; (128, 3) -> [63, 64, 62]; (51, 2) -> [25, 24]; (51, 3) -> [25, 24, 26]."""
    n, j = int(n), int(j)
    if n < 0 or not 0 <= j <= n:
        raise ValueError(f"median_ranks needs 0 <= j <= n, got n={n}, j={j}")
    return sorted(range(n), key=lambda i: (abs(2 * i - (n - 1)), i))[:j]


def _rows(rows):
    if isinstance(rows, bool) or int(rows) != rows or int(rows) < 1:
        raise ValueError(f"rows must be a positive integer, got {rows!r}")
    return int(rows)


# ====================================================================== 3.2 ring8 (REVISION-2 list verbatim)
def ring_centers(modes, radius):
    """Phase-0 ring centers, the expression of competent-baseline/lib/rankmetrics.make_task("ring8") (= E1 C for
    modes=8, radius=3)."""
    a = np.arange(modes) * 2 * math.pi / modes
    return radius * np.stack([np.cos(a), np.sin(a)], 1)


def _ring_args(centers, sigma, rows):
    C = np.asarray(centers, dtype=np.float64)
    if C.ndim != 2 or C.shape[1] != 2 or len(C) < 1 or not np.isfinite(C).all():
        raise ValueError(f"ring centers must be a finite (K, 2) array, got shape {C.shape}")
    sigma = float(sigma)
    if not (math.isfinite(sigma) and sigma > 0):
        raise ValueError(f"sigma must be finite and > 0, got {sigma!r}")
    return C, sigma, _rows(rows)


def _ring_radius(C):
    """Radius of a phase-0 origin-centred equally spaced ring; raises if C is not one."""
    R = float(np.linalg.norm(C[0]))
    if not (R > 0 and np.allclose(C, ring_centers(len(C), R), rtol=0, atol=1e-12 * max(1.0, R))):
        raise ValueError("centers are not a phase-0 origin-centred equally spaced ring")
    return R


def _ring_counts(C, rows):
    K = len(C)
    return allocate([1 / K] * K, rows)


def _e1_unit(k):
    """E1 references.stratified_atoms' unit table, kept expression-for-expression (its angle is evaluated as
    (arange*pi)*(3-sqrt5), not arange*GOLDEN, so it is NOT bitwise stratified_unit)."""
    r = np.sqrt(-2 * np.log(1 - (np.arange(k) + .5) / k))
    th = np.arange(k) * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(th), r * np.sin(th)], 1)


def ring8_witness(centers, sigma, rows):
    """Canonical ring witness = E1 R1_ATOMS construction: per mode, center + sigma * stratified unit table, mode-major,
    rows allocated equally over the K modes (32/mode for the declared ring8)."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    return np.concatenate([C[k] + _e1_unit(int(n)) * sigma for k, n in enumerate(_ring_counts(C, rows))])


def ring_mass_vec(modes, t):
    """Generalized E1 mass_vec: first half of the modes +t/(K/2), second half -t/(K/2), around 1/K (TV = t)."""
    if modes % 2:
        raise ValueError("ring_mass_vec needs an even mode count")
    h = modes // 2
    d = np.r_[np.full(h, t / h), np.full(h, -t / h)]
    return 1 / modes + d


def ring_collapse(centers, sigma, rows, keep):
    """d_collapse7 = stratified_table(first `keep` centers, cov, [1/keep]*keep, rows)."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    keep = int(keep)
    if not 1 <= keep <= len(C):
        raise ValueError(f"keep must be in 1..{len(C)}")
    cov = np.eye(2) * sigma ** 2
    return stratified_table(C[:keep], [cov] * keep, [1 / keep] * keep, rows)


def ring_deltas(centers, sigma, rows):
    """d_deltas8 = each center repeated rows/K times, mode-major (sigma unused; uniform signature)."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    return np.repeat(C, _ring_counts(C, rows), axis=0)


def ring_gauss_mm(centers, sigma, rows):
    """d_gauss_mm = sqrt(R^2/2 + sigma^2) * stratified_unit(rows) (declared ring8: sqrt(4.5 + .07^2))."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    R = _ring_radius(C)
    return math.sqrt(R ** 2 / 2 + sigma ** 2) * stratified_unit(rows)


def ring_tv(centers, sigma, rows, t):
    """d_tv0.1 = stratified_table(C, cov, ring_mass_vec(K, t), rows)."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    K = len(C)
    cov = np.eye(2) * sigma ** 2
    return stratified_table(C, [cov] * K, ring_mass_vec(K, t), rows)


def ring_width(centers, sigma, rows, f):
    """d_width{f} = stratified_table(C, cov * f^2, 1/K, rows)."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    K = len(C)
    cov = np.eye(2) * sigma ** 2
    return stratified_table(C, [cov * f ** 2] * K, [1 / K] * K, rows)


def ring_stray(centers, sigma, rows, n_moved, where):
    """Generalized E1 moved_atoms on ring8_witness: atom i (mode m = i % K) at index start_m + n_m//2 + i//K moves to
    center_m + where*sigma*unit(center_m), or for where == "arc" to the ring point at angle (m+.5)*2pi/K."""
    C, sigma, rows = _ring_args(centers, sigma, rows)
    a = ring8_witness(C, sigma, rows)
    K = len(C)
    counts = _ring_counts(C, rows)
    starts = np.r_[0, np.cumsum(counts)[:-1]]
    R = _ring_radius(C) if where == "arc" else None
    for i in range(int(n_moved)):
        m = i % K
        if i // K >= counts[m] - counts[m] // 2:
            raise ValueError(f"n_moved={n_moved} exceeds the upper half of mode {m} ({counts[m]} rows)")
        idx = int(starts[m]) + int(counts[m]) // 2 + i // K
        u = C[m] / np.linalg.norm(C[m])
        if where == "arc":
            ang = (m + .5) * 2 * math.pi / K
            a[idx] = R * np.array([math.cos(ang), math.sin(ang)])
        else:
            a[idx] = C[m] + float(where) * sigma * u
    return a


# ====================================================================== 3.3 line3 (H1) law adapter
_KINDS = {"normal": "normal", "gaussian": "normal", "uniform": "uniform", "laplace": "laplace"}
# (first parameter names, second parameter names); "a"/"b" is line3_law.Component.to_dict()'s form.
_PARAMS = {"normal": (("loc", "mean", "mu", "a"), ("scale", "sd", "sigma", "b")),
           "uniform": (("low", "lo", "a"), ("high", "hi", "b")),
           "laplace": (("loc", "mu", "mean", "a"), ("scale", "b"))}


def _norm_ppf(u):
    """Standard normal quantile: scipy.special.ndtri, the same function line3_law.Component.quantile uses."""
    return special.ndtri(np.asarray(u, dtype=np.float64))


def _norm_cdf(x):
    return special.ndtr(np.asarray(x, dtype=np.float64))


def _closed_quantile(kind, p0, p1, u):
    """Dict-path component quantile: normal a + b ndtri(u); uniform a + (b - a) u; laplace a + b (log 2u | -log 2(1-u)).
    Agrees with line3_law.Component.quantile to a few ulps (not byte-bound; see the module docstring)."""
    u = np.asarray(u, dtype=np.float64)
    if kind == "normal":
        return p0 + p1 * special.ndtri(u)
    if kind == "uniform":
        return p0 + (p1 - p0) * u
    lower = u < 0.5
    t = np.where(lower, 2.0 * u, 2.0 * (1.0 - u))
    with np.errstate(divide="ignore"):
        lt = np.log(t)
    return p0 + p1 * np.where(lower, lt, -lt)


def _parse_cells(cells, K):
    """K half-open cells [lo, hi) from pairs or from K-1 interior edges; None stays None."""
    if cells is None:
        return None
    if callable(cells):
        cells = cells()
    c = [tuple(map(float, p)) if np.ndim(p) else float(p) for p in cells]
    if all(isinstance(p, float) for p in c):                    # interior edges
        if len(c) != K - 1 or any(b <= a for a, b in zip(c, c[1:])):
            raise ValueError(f"cell edges must be {K - 1} increasing values")
        e = [-math.inf] + c + [math.inf]
        return [(e[k], e[k + 1]) for k in range(K)]
    if len(c) != K or any(len(p) != 2 or not p[0] < p[1] for p in c):
        raise ValueError(f"cells must be {K} (lo, hi) pairs with lo < hi")
    return c


class DictLine3Law:
    """Closed-form 1-D mixture law from a plain dict (synthetic laws, dict-declared laws, line3_law.to_dict() output):
    {"masses": [...], "components": [{"kind": "normal", "loc", "scale"} | {"kind": "uniform", "low", "high"} |
    {"kind": "laplace", "loc", "scale"}, ...], optional "cells" (pairs or K-1 edges) or "boundaries" (K-1 edges),
    optional "rows" (+ "allocation", checked)}. Parameter aliases in _PARAMS. For synthetic laws (see module doc)."""

    def __init__(self, spec):
        masses, comps = spec["masses"], spec["components"]
        if len(masses) != len(comps):
            raise ValueError("masses and components differ in length")
        self.masses = np.asarray(masses, dtype=np.float64)
        kinds, params = [], []
        for c in comps:
            kind = _KINDS[str(c["kind"]).lower()]
            vals = []
            for names in _PARAMS[kind]:
                hit = [n for n in names if n in c]
                if len(hit) != 1:
                    raise ValueError(f"{kind} component needs exactly one of {names}, got {sorted(c)}")
                vals.append(float(c[hit[0]]))
            ok = vals[1] > vals[0] if kind == "uniform" else vals[1] > 0
            if not (ok and all(math.isfinite(x) for x in vals)):
                raise ValueError(f"bad {kind} parameters {vals}")
            kinds.append(kind)
            params.append(tuple(vals))
        self.kinds, self.params = tuple(kinds), tuple(params)
        cells = spec.get("cells")
        cells = None if isinstance(cells, str) else cells          # line3_law.to_dict() carries a text description
        if cells is not None and spec.get("boundaries") is not None:
            raise ValueError("give either cells or boundaries, not both")
        self.cells = _parse_cells(cells if cells is not None else spec.get("boundaries"), len(kinds))
        self.rows = None if spec.get("rows") is None else _rows(spec["rows"])
        if "allocation" in spec:
            if self.rows is None or list(spec["allocation"]) != allocate(self.masses, self.rows).tolist():
                raise ValueError("dict allocation disagrees with allocate(masses, rows)")

    def alloc(self, rows):
        return allocate(self.masses, rows)

    def quantile_k(self, k, u):
        return _closed_quantile(self.kinds[k], *self.params[k], u)

    def median(self, k):
        kind, (p0, p1) = self.kinds[k], self.params[k]
        return (p0 + p1) / 2 if kind == "uniform" else p0

    def component_moments(self, k):
        kind, (p0, p1) = self.kinds[k], self.params[k]
        if kind == "normal":
            return p0, p1
        if kind == "uniform":
            return (p0 + p1) / 2, (p1 - p0) / math.sqrt(12)
        return p0, math.sqrt(2) * p1

    def uniform_bounds(self, k):
        if self.kinds[k] != "uniform":
            raise ValueError(f"component {k} is {self.kinds[k]}, not uniform")
        return self.params[k]


def _value(obj, name):
    v = getattr(obj, name)
    return v() if callable(v) else v


class _LawView:
    """Validated wrapper around any line3 law. Accepted shapes:
    (1) a dict (DictLine3Law);
    (2) a components-style object (line3_law.Line3Law): law.components[k] with .kind, .quantile(u), .median, .mean,
        .sd (and .a/.b for a uniform), law.masses, law.boundaries, law.alloc (tuple for law.rows), law.rows;
    (3) a method-style object: law.masses, law.kinds, law.quantile_k(k, u), law.median(k), law.component_moments(k),
        optional law.alloc(rows), law.cells / law.cell_edges / law.boundaries, law.uniform_bounds(k).
    A law that declares `rows` refuses any other row count."""

    def __init__(self, law):
        if isinstance(law, Mapping):
            law = DictLine3Law(law)
        self.law = law
        self.masses = np.asarray(_value(law, "masses"), dtype=np.float64).reshape(-1)
        self.K = len(self.masses)
        comps = None if hasattr(law, "quantile_k") else getattr(law, "components", None)
        self._comps = None if comps is None else tuple(comps)
        kinds = [c.kind for c in self._comps] if self._comps is not None else _value(law, "kinds")
        self.kinds = tuple(_KINDS.get(str(k).lower(), str(k).lower()) for k in kinds)
        if len(self.kinds) != self.K or self.K < 1 or not (np.isfinite(self.masses).all() and (self.masses > 0).all()):
            raise ValueError("line3 law needs K positive finite masses and K kinds")
        cells = None
        for name in ("cells", "cell_edges", "boundaries"):
            cells = getattr(law, name, None)
            if cells is not None:
                break
        self.cells = _parse_cells(cells, self.K)

    def alloc(self, rows):
        rows = _rows(rows)
        law_rows = getattr(self.law, "rows", None)
        if law_rows is not None and int(law_rows) != rows:
            raise ValueError(f"law declares rows={law_rows}; constructor asked for rows={rows}")
        a = allocate(self.masses, rows)
        f = getattr(self.law, "alloc", None)
        if f is not None:
            b = np.asarray(f(rows) if callable(f) else f).reshape(-1)
            if b.shape != a.shape or not np.array_equal(b, a):
                raise ValueError(f"law alloc {b.tolist()} disagrees with allocate(masses, {rows}) = {a.tolist()}")
        return a

    def quantile(self, k, u):
        u = np.asarray(u, dtype=np.float64)
        raw = self._comps[k].quantile(u) if self._comps is not None else self.law.quantile_k(k, u)
        q = np.asarray(raw, dtype=np.float64)
        if q.shape != u.shape:
            raise ValueError(f"component {k} quantile returned shape {q.shape}, expected {u.shape}")
        inner = (u > 0) & (u < 1)
        if not np.isfinite(q[inner]).all():
            raise ValueError(f"component {k} quantile is not finite inside (0, 1)")
        return q

    def median(self, k):
        return float(_value(self._comps[k], "median") if self._comps is not None else self.law.median(k))

    def moments(self, k):
        if self._comps is not None:
            m, s = _value(self._comps[k], "mean"), _value(self._comps[k], "sd")
        else:
            m, s = self.law.component_moments(k)
        m, s = float(m), float(s)
        if not (math.isfinite(m) and math.isfinite(s) and s > 0):
            raise ValueError(f"component {k} moments ({m}, {s}) are not finite with sd > 0")
        return m, s

    def uniform_bounds(self, k):
        if self.kinds[k] != "uniform":
            raise ValueError(f"component {k} is {self.kinds[k]!r}, not uniform")
        f = getattr(self.law, "uniform_bounds", None)
        if f is not None:
            lo, hi = f(k)
        elif self._comps is not None and hasattr(self._comps[k], "a") and hasattr(self._comps[k], "b"):
            lo, hi = self._comps[k].a, self._comps[k].b
        else:
            lo, hi = self.quantile(k, np.array([0.0, 1.0]))
        lo, hi = float(lo), float(hi)
        if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
            raise ValueError(f"uniform bounds of component {k} are invalid: ({lo}, {hi})")
        return lo, hi


def as_line3_law(law):
    """Normalize a line3 law (dict, line3_law.Line3Law, or method-style object) into the validated view."""
    return law if isinstance(law, _LawView) else _LawView(law)


def _qtable(v, k, n):
    """Component-k quantile table Q_k((i+.5)/n), i = 0..n-1."""
    return v.quantile(k, (np.arange(int(n)) + .5) / int(n)) if n else np.empty(0)


def _col(blocks):
    return np.concatenate(blocks).astype(np.float64).reshape(-1, 1)


# ====================================================================== 3.3 line3 (H1) constructors
def line3_witness(law, rows):
    """Canonical witness x_{k,i} = Q_k((i+.5)/a_k), a = allocation, component-major, shape (rows, 1)."""
    v = as_line3_law(law)
    return _col([_qtable(v, k, n) for k, n in enumerate(v.alloc(rows))])


def line3_collapse(law, rows, drop):
    """collapse_k{drop}: component `drop`'s rows reassigned by re-allocating `rows` over the remaining nominal masses
    (renormalized) and building their quantile tables (declared H1: [.5, .3]/.8 -> 160/96)."""
    v = as_line3_law(law)
    rows, drop = _rows(rows), int(drop)
    keep = [k for k in range(v.K) if k != drop]
    if len(keep) != v.K - 1 or not keep:
        raise ValueError(f"drop={drop} is not a component index of a K={v.K} law with K >= 2")
    m = v.masses[keep]
    return _col([_qtable(v, k, n) for k, n in zip(keep, allocate(m / m.sum(), rows))])


def line3_deltas(law, rows):
    """deltas3: every atom at its component median (allocation rows)."""
    v = as_line3_law(law)
    return _col([np.full(int(n), v.median(k)) for k, n in enumerate(v.alloc(rows))])


def line3_gauss_mm(law, rows):
    """gauss_mm: rows-quantile table of the normal moment-matched to the allocation-weighted law (p_k = a_k/rows)."""
    v = as_line3_law(law)
    rows = _rows(rows)
    p = v.alloc(rows) / rows
    mus, sds = np.array([v.moments(k) for k in range(v.K)]).T
    mean = float(np.sum(p * mus))
    sd = math.sqrt(float(np.sum(p * (sds ** 2 + (mus - mean) ** 2))))
    return _col([mean + sd * _norm_ppf((np.arange(rows) + .5) / rows)])


def line3_tv(law, rows, masses):
    """tv0.10: quantile tables at the allocation of the declared defect masses (H1: .60/.25/.15)."""
    v = as_line3_law(law)
    if len(masses) != v.K:
        raise ValueError(f"tv masses need {v.K} entries")
    return _col([_qtable(v, k, n) for k, n in enumerate(allocate(masses, _rows(rows)))])


def line3_width(law, rows, f):
    """width{f}: each witness atom moved to median_k + f (x - median_k)."""
    v = as_line3_law(law)
    f = float(f)
    blocks = []
    for k, n in enumerate(v.alloc(rows)):
        med = v.median(k)
        blocks.append(med + f * (_qtable(v, k, n) - med))
    return _col(blocks)


def line3_shape_swap(law, rows, components):
    """shape_swap: the listed components' rows replaced by the quantile tables (same row counts) of their moment-matched
    normals mean_k + sd_k * Phi^-1((i+.5)/a_k); other components keep the witness rows."""
    v = as_line3_law(law)
    comps = {int(k) for k in components}
    if not comps <= set(range(v.K)):
        raise ValueError(f"shape_swap components {sorted(comps)} outside 0..{v.K - 1}")
    blocks = []
    for k, n in enumerate(v.alloc(rows)):
        if k in comps:
            m, s = v.moments(k)
            blocks.append(m + s * _norm_ppf((np.arange(int(n)) + .5) / int(n)))
        else:
            blocks.append(_qtable(v, k, n))
    return _col(blocks)


def _G(y):
    """Antiderivative of the standard normal CDF: y Phi(y) + phi(y)."""
    return y * _norm_cdf(y) + np.exp(-.5 * y * y) / math.sqrt(2 * math.pi)


def uniform_normal_conv_cdf(x, a, b, s):
    """Exact CDF of U[a, b] + N(0, s^2): F(x) = s/(b-a) [G((x-a)/s) - G((x-b)/s)], clipped to [0, 1]."""
    x = np.asarray(x, dtype=np.float64)
    return np.clip(s / (b - a) * (_G((x - a) / s) - _G((x - b) / s)), 0.0, 1.0)


def _edge_blur_quantiles(a, b, s, n, tol=1e-12, max_iter=200):
    """Quantile table x_i = F^-1((i+.5)/n) of U[a,b] * N(0,s^2) by vectorized bisection until every bracket is <= tol."""
    u = (np.arange(int(n)) + .5) / int(n)
    lo, hi = np.full(u.shape, a - 12 * s), np.full(u.shape, b + 12 * s)
    if not (uniform_normal_conv_cdf(lo[:1], a, b, s)[0] < u.min() and uniform_normal_conv_cdf(hi[:1], a, b, s)[0] > u.max()):
        raise ValueError("edge_blur bisection bracket does not contain every target")
    for _ in range(max_iter):
        if float(np.max(hi - lo)) <= tol:
            return .5 * (lo + hi)
        mid = .5 * (lo + hi)
        left = uniform_normal_conv_cdf(mid, a, b, s) < u
        lo, hi = np.where(left, mid, lo), np.where(left, hi, mid)
    raise RuntimeError(f"edge_blur bisection did not reach tol={tol} in {max_iter} iterations")


def line3_edge_blur(law, rows, k, s, tol=1e-12):
    """edge_blur: uniform component k's rows = quantile table of U[lo, hi] convolved with N(0, s^2), exact CDF inverted
    by bisection to bracket width <= tol (H1: k=1, s=.08, tol=1e-12); other components keep the witness rows."""
    v = as_line3_law(law)
    k, s = int(k), float(s)
    if not (math.isfinite(s) and s > 0):
        raise ValueError("edge_blur needs s > 0")
    lo, hi = v.uniform_bounds(k)
    return _col([_edge_blur_quantiles(lo, hi, s, n, tol) if j == k else _qtable(v, j, n)
                 for j, n in enumerate(v.alloc(rows))])


def line3_move(law, rows, moves, require_same_cell=False, cells=None):
    """stray4 / bridge6: on the witness, for each (k, j, target) the j component-k atoms at median_ranks(a_k, j) are set
    to target (positions keep their rows; component-major order is the row origin). require_same_cell: every target
    must lie in its component's cell [lo, hi) (cells from the argument, else law.cells; missing cells raise)."""
    v = as_line3_law(law)
    a = v.alloc(rows)
    starts = np.r_[0, np.cumsum(a)[:-1]]
    if require_same_cell:
        cells = _parse_cells(cells, v.K) if cells is not None else v.cells
        if cells is None:
            raise ValueError("require_same_cell needs cells (argument or law.cells)")
    X = line3_witness(v, rows)
    seen = set()
    for k, j, target in moves:
        k, j, target = int(k), int(j), float(target)
        if not 0 <= k < v.K or not math.isfinite(target):
            raise ValueError(f"bad move {(k, j, target)}")
        if require_same_cell and not cells[k][0] <= target < cells[k][1]:
            raise ValueError(f"target {target} is outside cell {k} {cells[k]}")
        for r in median_ranks(int(a[k]), j):
            idx = int(starts[k]) + r
            if idx in seen:
                raise ValueError(f"moves overlap at row {idx}")
            seen.add(idx)
            X[idx, 0] = target
    return X


# ====================================================================== registries and catch maps (names exactly)
RING8_DEFECTS = {
    "d_collapse7": partial(ring_collapse, keep=7),
    "d_deltas8": partial(ring_deltas),
    "d_gauss_mm": partial(ring_gauss_mm),
    "d_tv0.1": partial(ring_tv, t=.1),
    "d_width0.75": partial(ring_width, f=.75),
    "d_width0.9": partial(ring_width, f=.9),
    "d_width1.1": partial(ring_width, f=1.1),
    "d_width1.33": partial(ring_width, f=1.33),
    "d_stray1_5sig": partial(ring_stray, n_moved=1, where="5"),
    "d_stray4_10sig": partial(ring_stray, n_moved=4, where="10"),
    "d_stray1_arc": partial(ring_stray, n_moved=1, where="arc"),
}
# v2 verbatim (P1-admission-v2/DECLARATION.json catch_map.ring8); "modes==" is the structural gate.
RING8_CATCH = {
    "modes==": ["d_collapse7"],
    "hq>=": ["d_gauss_mm"],
    "mass_tv<=": ["d_tv0.1"],
    "min_cov_eigen>=": ["d_deltas8", "d_width0.75"],
    "max_cov_eigen<=": ["d_width1.33", "d_stray1_5sig", "d_stray4_10sig", "d_stray1_arc"],
    "max_radial_ks<=": ["d_width0.9", "d_width1.1"],
}

LINE3_DEFECTS = {
    "collapse_k2": partial(line3_collapse, drop=2),
    "deltas3": partial(line3_deltas),
    "gauss_mm": partial(line3_gauss_mm),
    "tv0.10": partial(line3_tv, masses=(.60, .25, .15)),
    "width0.75": partial(line3_width, f=.75),
    "width0.9": partial(line3_width, f=.9),
    "width1.1": partial(line3_width, f=1.1),
    "width1.33": partial(line3_width, f=1.33),
    "shape_swap": partial(line3_shape_swap, components=(1, 2)),
    "edge_blur": partial(line3_edge_blur, k=1, s=.08, tol=1e-12),
    "stray4": partial(line3_move, moves=((0, 2, -5.00), (2, 2, 4.30))),
    "bridge6": partial(line3_move, moves=((0, 3, -0.55), (2, 3, 1.70)), require_same_cell=True),
}
LINE3_CATCH = {
    "mass_tv<=": ["tv0.10"],
    "min_mass_ratio>=": ["collapse_k2"],
    "comp_w1<=": ["deltas3", "width0.75", "width0.9", "width1.1", "width1.33"],
    "comp_ks<=": ["shape_swap", "edge_blur"],
    "outlier_mass<=": ["stray4", "bridge6"],
    "mix_ks<=": ["gauss_mm"],
}

CONSTRUCTORS = {f.__name__: f for f in (
    ring8_witness, ring_collapse, ring_deltas, ring_gauss_mm, ring_tv, ring_width, ring_stray,
    line3_witness, line3_collapse, line3_deltas, line3_gauss_mm, line3_tv, line3_width, line3_shape_swap,
    line3_edge_blur, line3_move)}


def _jsonable(x):
    if isinstance(x, (tuple, list)):
        return [_jsonable(e) for e in x]
    if isinstance(x, np.generic):
        return x.item()
    return x


def constructor_spec(entry):
    """Card form {"constructor": "tables.<name>", "params": {defect params}} of a registry entry or a constructor."""
    func, kw = (entry.func, entry.keywords) if isinstance(entry, partial) else (entry, {})
    if CONSTRUCTORS.get(func.__name__) is not func:
        raise ValueError(f"{func!r} is not a registered constructor")
    return {"constructor": "tables." + func.__name__, "params": {k: _jsonable(v) for k, v in sorted(kw.items())}}


def build(spec, *law_args, **law_kwargs):
    """Construct a table from its card form: CONSTRUCTORS[name](*law_args, **law_kwargs, **spec["params"])."""
    name = spec["constructor"]
    name = name[len("tables."):] if name.startswith("tables.") else name
    return CONSTRUCTORS[name](*law_args, **law_kwargs, **spec.get("params", {}))

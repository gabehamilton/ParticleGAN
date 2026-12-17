"""Proxy 1-D law, exact evaluator, oracle and witness/defect constructors of `api-line1d-proxy-exact` (policy v4, D5).

Owner decision D5 (2026-12-16): a NEW scored proxy 1-D table identity on the H1 host shape (1-D output, 256-row
zero-sigma particle table, task-owned architecture/initialization/budget/cadence), GATING for every candidate, with
thresholds frozen from a canonical witness plus defect constructions before any candidate runs. Its law must differ
from H1's; H1's references, witness and law module are never read or imported here.

Declared law (DECLARED; SPEC-B section 3):
    P = .35 N(-1.50, .15^2) + .65 N(+1.50, .45^2)
Why it is a fair 1-D test of the table path: it is multimodal with UNEQUAL widths (3:1) and UNEQUAL masses
(.35/.65), so it is asymmetric (mean .45, the narrow mode on the minority side): a table must split its rows by
mass, place a narrow and a wide mode, and keep the empty gap between them empty. It differs from H1 in every
parameter family: two Gaussian components (H1 has three components of different families), other locations, widths,
masses, cells and cores.

Mass is scored against the finite allocation a = allocate([.35, .65], 256) = (90, 166) (largest remainder), cells
c0 = (-inf, -0.60), c1 = [-0.60, inf), cores K_k = [mu_k - 4 sd_k, mu_k + 4 sd_k] = [-2.10, -0.90] and [-0.30, 3.30].

Exact metrics of a weighted table (default weights 1/P; evaluated in float64 on the float32 bytes that were hashed):
    cell_tv       = 1/2 sum_k |m_k - a_k/256|, m_k the table mass in cell k               (mass gate, <=)
    outside_mass  = table mass outside every core                                          (mass gate, <=)
    comp_w1_rel   = max_k W1(table | cell k, N(mu_k, sd_k^2)) / sd_k  (inf for an empty cell) (scale gate, <=)
    comp_log_sd   = max_k |ln(sd_hat_k / sd_k)|, sd_hat_k the weighted sd of the table in cell k (inf if 0 or empty)
                                                                                           (scale gate, <=)
    mix_ks        = sup_x |F_table(x) - F_a(x)|, F_a = sum_k (a_k/256) Phi((x - mu_k)/sd_k)  (scale gate, <=)
Validity (as exact_eval): P == 256, all finite, every weight > 0, |sum w - 1| <= 1e-12; an invalid table gets NaN
metrics (never passes). Rows are coalesced first, so results do not depend on row order.

Nothing here computes a threshold or a verdict. Constructors are pure functions of the law parameters plus their
defect parameters (no RNG); tests use synthetic laws of the same family (ProxyLaw(...)).
"""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
from scipy import integrate, optimize, special

try:  # imported as lib.proxy_law (namespace package rooted at v4/)
    from . import common, exact_eval, tables  # type: ignore
except ImportError:  # imported with v4/lib itself on sys.path
    import common  # type: ignore
    import exact_eval  # type: ignore
    import tables  # type: ignore

IDENTITY = common.ID_PROXY
EVALUATOR_VERSION = "v4-proxy-exact-eval-1"
GATE_METRICS = ("cell_tv", "outside_mass", "comp_w1_rel", "comp_log_sd", "mix_ks")
SUM_TOL = 1e-12


def _phi(z):
    return np.exp(-0.5 * np.square(z)) / math.sqrt(2.0 * math.pi)


def _G(z):
    """Antiderivative of the standard normal cdf: integral Phi = z Phi(z) + phi(z)."""
    z = np.asarray(z, dtype=np.float64)
    return z * special.ndtr(z) + _phi(z)


class ProxyLaw:
    """Two-component 1-D Gaussian mixture with a cell boundary and 4-sd cores (parametric for synthetic tests)."""

    def __init__(self, means, sds, masses, boundary, *, rows=common.ROWS, core_sds=4.0):
        self.means = tuple(float(m) for m in means)
        self.sds = tuple(float(s) for s in sds)
        self.masses = tuple(float(p) for p in masses)
        self.boundary = float(boundary)
        self.rows = int(rows)
        self.core_sds = float(core_sds)
        if len(self.means) != 2 or len(self.sds) != 2 or len(self.masses) != 2:
            raise ValueError("the proxy law has exactly two components")
        if not all(s > 0 for s in self.sds) or not all(p > 0 for p in self.masses) or \
                abs(math.fsum(self.masses) - 1.0) > 1e-12 or not self.means[0] < self.means[1]:
            raise ValueError("components need sd > 0, masses > 0 summing to 1, and mu_0 < mu_1")
        self.alloc = tuple(int(a) for a in tables.allocate(self.masses, self.rows))
        self.cores = tuple((m - self.core_sds * s, m + self.core_sds * s) for m, s in zip(self.means, self.sds))
        if not self.cores[0][1] < self.boundary < self.cores[1][0]:
            raise ValueError("the cell boundary must lie in the gap between the two cores")

    def to_dict(self):
        return dict(kind="line1d_proxy_gauss2", family="normal", means=list(self.means), sds=list(self.sds),
                    masses=list(self.masses), rows=self.rows, allocation=list(self.alloc), boundary=self.boundary,
                    cells=[[None, self.boundary], [self.boundary, None]], core_sds=self.core_sds,
                    cores=[list(c) for c in self.cores])

    def sha256(self):
        return common.json_sha256(self.to_dict())

    # ---- distribution functions
    def cdf_k(self, k, x):
        return special.ndtr((np.asarray(x, dtype=np.float64) - self.means[k]) / self.sds[k])

    def quantile_k(self, k, u):
        return self.means[k] + self.sds[k] * special.ndtri(np.asarray(u, dtype=np.float64))

    def law_cdf(self, x):
        return sum(p * self.cdf_k(k, x) for k, p in enumerate(self.masses))

    def alloc_cdf(self, x):
        """The allocation-weighted mixture cdf F_a that mix_ks scores against."""
        return sum((a / self.rows) * self.cdf_k(k, x) for k, a in enumerate(self.alloc))

    def cell_of(self, x):
        return (np.asarray(x, dtype=np.float64) >= self.boundary).astype(int)

    def in_core(self, x):
        x = np.asarray(x, dtype=np.float64)
        return np.logical_or.reduce([(x >= lo) & (x <= hi) for lo, hi in self.cores])

    # ---- training data (the true law, never the allocation)
    def sample(self, n, generator):
        """float32 (n, 1) draws. Order of consumption: u = rand(n), then g = randn(n), from ``generator``.
        Component 0 iff u < masses[0]; x = mu_k + sd_k g."""
        import torch
        u = torch.rand(n, generator=generator, dtype=torch.float64)
        g = torch.randn(n, generator=generator, dtype=torch.float64)
        first = u < self.masses[0]
        x = torch.where(first, self.means[0] + self.sds[0] * g, self.means[1] + self.sds[1] * g)
        return x.to(torch.float32).reshape(n, 1)


DECLARED = ProxyLaw(means=(-1.50, 1.50), sds=(0.15, 0.45), masses=(0.35, 0.65), boundary=-0.60)


# ---------------------------------------------------------------- exact table metrics
def _w1_rel_normal(x, w, mu, sd):
    """W1(weighted atoms, N(mu, sd^2)) / sd, exact: integral |F_w - Phi| over standardized z, split at Phi^-1(level)."""
    z = (np.asarray(x, dtype=np.float64) - mu) / sd
    uniq, inv = np.unique(z, return_inverse=True)
    g = exact_eval._group_fsum(np.asarray(inv).reshape(-1), np.asarray(w, dtype=np.float64), len(uniq))
    c = np.cumsum(g) / math.fsum(g.tolist())
    c[-1] = 1.0
    parts = [float(_G(uniq[0])), float(_G(-uniq[-1]))]          # level 0 left of the first atom, 1 right of the last
    for j in range(len(uniq) - 1):
        a, b, lev = float(uniq[j]), float(uniq[j + 1]), float(c[j])
        t = min(max(float(special.ndtri(lev)), a), b)
        Ga, Gt, Gb = (float(v) for v in _G(np.array([a, t, b])))
        parts.append(lev * (t - a) - (Gt - Ga) + (Gb - Gt) - lev * (b - t))
    return math.fsum(parts)


def _invalid(P, sum_w, reasons):
    nan = float("nan")
    return dict(source="exact_table", valid=False, reasons=list(reasons), rows=P, sum_w=sum_w, cell_counts=None,
                cell_masses=None, **{m: nan for m in GATE_METRICS}, comp_w1_rel_per=[nan, nan],
                comp_log_sd_per=[nan, nan], comp_sd=[nan, nan])


def exact_metrics(X, w=None, *, law=DECLARED, rows=None):
    """Exact proxy metrics of a (P, 1) table with weights w (default 1/P). See the module docstring."""
    rows = law.rows if rows is None else rows
    X, w, P, sum_w, reasons = exact_eval._validate(X, w, dim=1, rows=rows)
    if reasons:
        return _invalid(P, sum_w, reasons)
    Xc, wc = exact_eval.coalesce(X, w)
    x = Xc[:, 0]
    cell = law.cell_of(x)
    masses = [math.fsum(wc[cell == k].tolist()) for k in range(2)]
    counts = [int(np.count_nonzero(law.cell_of(X[:, 0]) == k)) for k in range(2)]
    cell_tv = 0.5 * math.fsum(abs(masses[k] - law.alloc[k] / law.rows) for k in range(2))
    outside = math.fsum(wc[~law.in_core(x)].tolist())
    w1, lsd, sds = [], [], []
    for k in range(2):
        sel = cell == k
        if not sel.any():
            w1.append(math.inf), lsd.append(math.inf), sds.append(0.0)
            continue
        xk, wk = x[sel], wc[sel] / math.fsum(wc[sel].tolist())
        w1.append(_w1_rel_normal(xk, wk, law.means[k], law.sds[k]))
        mean = math.fsum((wk * xk).tolist())
        sd = math.sqrt(max(math.fsum((wk * np.square(xk - mean)).tolist()), 0.0))
        sds.append(sd)
        lsd.append(abs(math.log(sd / law.sds[k])) if sd > 0 else math.inf)
    ks = exact_eval.weighted_ks(x, wc, law.alloc_cdf)
    return dict(source="exact_table", valid=True, reasons=[], rows=P, sum_w=sum_w, cell_counts=counts,
                cell_masses=masses, cell_tv=cell_tv, outside_mass=outside, comp_w1_rel=max(w1),
                comp_w1_rel_per=w1, comp_log_sd=max(lsd), comp_log_sd_per=lsd, comp_sd=sds, mix_ks=ks)


def score_table(identity_id, table, table_sha256, w=None):
    """Proxy scoring through the provenance guard (the exact_eval.score_table rules): refuses a dict (oracle) or a
    non-ndarray, another identity, a shape other than (256, 1), a non-float dtype, values not exactly float32, and a
    sha256 mismatch. Evaluates exactly the float32 values that were hashed, with the DECLARED law."""
    if isinstance(table, Mapping):
        raise ValueError(f"score_table refuses a dict (source={table.get('source')!r}); only a served ndarray table "
                         "is scored")
    if not isinstance(table, np.ndarray):
        raise ValueError(f"score_table needs a numpy ndarray table, got {type(table).__name__}")
    if identity_id != IDENTITY:
        raise ValueError(f"{identity_id!r} is not the proxy identity {IDENTITY!r}")
    if table.shape != (common.ROWS, 1):
        raise ValueError(f"{identity_id}: table shape {table.shape} != {(common.ROWS, 1)}")
    if table.dtype.kind != "f":
        raise ValueError(f"table dtype {table.dtype} is not floating point")
    f32 = np.ascontiguousarray(table, dtype=common.TABLE_DTYPE)
    if not np.array_equal(f32.astype(table.dtype), table, equal_nan=True):
        raise ValueError("table values are not exactly representable in float32 (the hash binds float32 bytes)")
    observed = common.table_sha256(table)
    if observed != table_sha256:
        raise ValueError(f"table sha256 mismatch: observed {observed}, expected {table_sha256}")
    metrics = exact_metrics(f32.astype(np.float64), w, law=DECLARED, rows=common.ROWS)
    metrics.update(identity=identity_id, table_sha256=observed, evaluator=EVALUATOR_VERSION,
                   weights="uniform 1/P" if w is None else
                   "sha256:" + common.sha256_bytes(np.ascontiguousarray(w, dtype="<f8").tobytes()))
    return metrics


# ---------------------------------------------------------------- closed-form oracle (admission check (a) only)
def oracle_metrics(law=DECLARED):
    """Metrics of the law itself (source 'oracle_closed_form'), with stated absolute error bounds per metric.
    cell_tv / outside_mass: ndtr closed forms. comp_w1_rel / comp_log_sd: the law restricted to cell k against N_k
    (adaptive quadrature; bound = 10 x the reported quadrature error + 1e-12). mix_ks: |pi_0 - a_0/rows| times
    max_x (Phi_0 - Phi_1) (bounded scalar maximisation; bound 1e-9)."""
    b = law.boundary
    L = lambda x: float(law.law_cdf(x))  # noqa: E731
    p0 = L(b)
    cell_m = [p0, 1.0 - p0]
    cell_tv = 0.5 * math.fsum(abs(cell_m[k] - law.alloc[k] / law.rows) for k in range(2))
    in_core = math.fsum(L(hi) - L(lo) for lo, hi in law.cores)
    w1, lsd, err_w1, err_sd = [], [], [], []
    for k in range(2):
        mu, sd = law.means[k], law.sds[k]
        lo, hi = (-math.inf, b) if k == 0 else (b, math.inf)
        mass = cell_m[k]
        pdf = lambda x: sum(p * _phi((x - m) / s) / s for p, m, s in zip(law.masses, law.means, law.sds)) / mass  # noqa: E731,E501
        F = (lambda x: L(x) / mass) if k == 0 else (lambda x: (L(x) - p0) / mass)
        a_, b_ = max(lo, mu - 40 * sd), min(hi, mu + 40 * sd)
        inside, e1 = integrate.quad(lambda x: abs(F(x) - float(special.ndtr((x - mu) / sd))), a_, b_, limit=400,
                                    points=[mu], epsabs=1e-13, epsrel=1e-12)
        # outside the cell the restricted law cdf is 0 (left of c1) or 1 (right of c0): closed form tails
        tail = float(_G((b - mu) / sd)) if k == 1 else float(_G(-(b - mu) / sd))
        w1.append((inside + tail * sd) / sd)
        err_w1.append((10 * e1) / sd + 1e-12)
        m1, e2 = integrate.quad(lambda x: x * pdf(x), a_, b_, limit=400, points=[mu], epsabs=1e-13, epsrel=1e-12)
        m2, e3 = integrate.quad(lambda x: (x - m1) ** 2 * pdf(x), a_, b_, limit=400, points=[mu], epsabs=1e-13,
                                epsrel=1e-12)
        lsd.append(abs(0.5 * math.log(m2) - math.log(sd)))
        err_sd.append(10 * (e2 + e3) / max(m2, 1e-300) + 1e-12)
    d = law.masses[0] - law.alloc[0] / law.rows
    res = optimize.minimize_scalar(lambda x: -(float(law.cdf_k(0, x)) - float(law.cdf_k(1, x))),
                                   bounds=(law.means[0], law.means[1]), method="bounded",
                                   options=dict(xatol=1e-12))
    ks = abs(d) * float(-res.fun)
    return dict(source="oracle_closed_form", valid=True, rows=law.rows, sum_w=1.0, cell_masses=cell_m,
                cell_tv=cell_tv, outside_mass=max(0.0, 1.0 - in_core), comp_w1_rel=max(w1), comp_w1_rel_per=w1,
                comp_log_sd=max(lsd), comp_log_sd_per=lsd, mix_ks=ks,
                error_bounds=dict(cell_tv=1e-12, outside_mass=1e-12, comp_w1_rel=max(err_w1),
                                  comp_log_sd=max(err_sd), mix_ks=1e-9),
                note="law restricted to each cell against its component; mix_ks against the allocation cdf F_a")


# ---------------------------------------------------------------- witness and defect constructors (pure, no RNG)
def _mid_quantiles(law, k, n):
    return law.quantile_k(k, (np.arange(n, dtype=np.float64) + 0.5) / n)


def proxy_witness(law):
    """Canonical witness: a_k rows of component k at its midpoint quantiles (j + .5)/a_k, component-major."""
    return np.concatenate([_mid_quantiles(law, k, a) for k, a in enumerate(law.alloc)]).reshape(-1, 1)


def proxy_tv(law, t):
    """round(t * rows) rows move from component 0 to component 1 (each side re-placed at its midpoint quantiles)."""
    moved = int(round(t * law.rows))
    n0, n1 = law.alloc[0] - moved, law.alloc[1] + moved
    if n0 < 0:
        raise ValueError("cannot move more rows than component 0 holds")
    parts = ([_mid_quantiles(law, 0, n0)] if n0 else []) + [_mid_quantiles(law, 1, n1)]
    return np.concatenate(parts).reshape(-1, 1)


def proxy_drop(law, k):
    """Mode drop: every row at the midpoint quantiles of the other component."""
    return _mid_quantiles(law, 1 - int(k), law.rows).reshape(-1, 1)


def proxy_stray(law, where):
    """The witness with ONE row of component 1 moved outside every core but kept in cell 1: where 'gap' -> the lowest
    row to the midpoint of the boundary and core 1's lower edge (in the empty gap); 'far' -> the highest row to
    mu_1 + 8 sd_1."""
    W = proxy_witness(law)
    a0 = law.alloc[0]
    if where == "gap":
        W[a0, 0] = 0.5 * (law.boundary + law.cores[1][0])
    elif where == "far":
        W[-1, 0] = law.means[1] + 8.0 * law.sds[1]
    else:
        raise ValueError(f"unknown stray location {where!r}")
    return W


def proxy_shift(law, k, d):
    """Component k's witness rows shifted by d * sd_k."""
    W = proxy_witness(law)
    lo = 0 if int(k) == 0 else law.alloc[0]
    W[lo:lo + law.alloc[int(k)], 0] += float(d) * law.sds[int(k)]
    return W


def proxy_deltas(law):
    """Every component's rows at its mean (zero width)."""
    return np.concatenate([np.full(a, law.means[k]) for k, a in enumerate(law.alloc)]).reshape(-1, 1)


def proxy_width(law, f):
    """Every component's witness rows scaled about its mean by f."""
    W = proxy_witness(law)
    lo = 0
    for k, a in enumerate(law.alloc):
        W[lo:lo + a, 0] = law.means[k] + float(f) * (W[lo:lo + a, 0] - law.means[k])
        lo += a
    return W


def proxy_gauss_mm(law):
    """Unimodal moment match: rows at the midpoint quantiles of N(m, v), m and v the allocation-weighted moments."""
    p = np.asarray(law.alloc, dtype=np.float64) / law.rows
    mu, sd = np.asarray(law.means), np.asarray(law.sds)
    m = float(np.sum(p * mu))
    v = float(np.sum(p * (sd ** 2 + mu ** 2)) - m * m)
    u = (np.arange(law.rows, dtype=np.float64) + 0.5) / law.rows
    return (m + math.sqrt(v) * special.ndtri(u)).reshape(-1, 1)


CONSTRUCTORS = {f.__name__: f for f in (proxy_witness, proxy_tv, proxy_drop, proxy_stray, proxy_shift, proxy_deltas,
                                       proxy_width, proxy_gauss_mm)}

# The declared defect catalog and catch map (frozen in the step-B card; tests use them with synthetic laws).
DEFECTS = {
    "d_tv0.1": {"constructor": "proxy_law.proxy_tv", "params": {"t": 0.1}},
    "d_drop0": {"constructor": "proxy_law.proxy_drop", "params": {"k": 0}},
    "d_stray1_gap": {"constructor": "proxy_law.proxy_stray", "params": {"where": "gap"}},
    "d_stray1_far": {"constructor": "proxy_law.proxy_stray", "params": {"where": "far"}},
    "d_shift0_1sd": {"constructor": "proxy_law.proxy_shift", "params": {"k": 0, "d": 1.0}},
    "d_deltas": {"constructor": "proxy_law.proxy_deltas", "params": {}},
    "d_width0.75": {"constructor": "proxy_law.proxy_width", "params": {"f": 0.75}},
    "d_width1.33": {"constructor": "proxy_law.proxy_width", "params": {"f": 1.33}},
    "d_gauss_mm": {"constructor": "proxy_law.proxy_gauss_mm", "params": {}},
}
CATCH = {
    "cell_tv<=": ["d_tv0.1", "d_drop0"],
    "outside_mass<=": ["d_stray1_gap", "d_stray1_far"],
    "comp_w1_rel<=": ["d_shift0_1sd", "d_deltas"],
    "comp_log_sd<=": ["d_width0.75", "d_width1.33"],
    "mix_ks<=": ["d_gauss_mm"],
}
WITNESS = {"constructor": "proxy_law.proxy_witness", "params": {}}


def build(spec, law=DECLARED):
    """Construct a table from its card form {"constructor": "proxy_law.<name>", "params": {...}} (float64 (rows, 1))."""
    name = spec["constructor"]
    name = name[len("proxy_law."):] if name.startswith("proxy_law.") else name
    if name not in CONSTRUCTORS:
        raise ValueError(f"unknown proxy constructor {spec['constructor']!r}")
    out = np.asarray(CONSTRUCTORS[name](law, **spec.get("params", {})), dtype=np.float64)
    if out.shape != (law.rows, 1):
        raise ValueError(f"{name}: built shape {out.shape} != ({law.rows}, 1)")
    return out

"""Exact (weighted, full-table) evaluators for the pure-atom identities of policy v3 (step A, builder B1).

Binding: ruling 3 (exact scoring of a finite served law: score the full row table with its weights; new identity
suffix), D7 (`api-ring8-acquire-exact` / `api-ring8-hold-exact`: weighted form of master
`definition_quality.ring_metrics`, count floor 32 restated as the mass floor 32/4096), D1 (H1
`api-line3-shapes-exact`: masses scored against the allocation, gates G1-G6), D4 (exact sustained PASS is built on
these per-check metrics). Spec: v3/SPEC-A.md section 2 (2.1 ring8, 2.2 line3, 2.3 oracle closed forms, 2.4
provenance guard).

Conventions
- Inputs: a served table X (P x d) and weights w (P,), default 1/P each. Evaluated in float64.
- Validity: P == rows, all finite, every w > 0, |sum(w) - 1| <= 1e-12. Invalid input never raises for non-finite
  values; it returns `valid=False`, the reasons, `modes=0` and NaN for every other gate metric, so no gate can pass.
  Malformed shapes (wrong ndim / dimension / weight length) raise ValueError (master `_array` precedent).
- Canonical form: rows are coalesced (identical rows merged, weights summed with math.fsum) and sorted before any
  metric is computed, so results are bit-identical under any row permutation, and under coalescing whenever the
  merged weights sum exactly (e.g. the 1/256 weights of the tap).
- Table metrics carry `source="exact_table"`; oracle dicts carry `source="oracle_closed_form"` and are refused by
  `score_table` (wrong-evaluator control).
- Non-finite metric values (NaN for invalid input, inf for an empty H1 cell's W1) are kept as floats; use
  `json_safe()` before `common.write_json` (which forbids NaN/inf).
No thresholds and no verdicts are computed here.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
from scipy import optimize

try:  # imported as lib.exact_eval (namespace package rooted at v3/)
    from . import common  # type: ignore
    from . import line3_law  # type: ignore
except ImportError:  # imported with v3/lib itself on sys.path
    import common  # type: ignore
    import line3_law  # type: ignore

EVALUATOR_VERSION = "v3-exact-eval-1"
SUM_TOL = 1e-12                 # |sum(w) - 1| tolerance (SPEC-A 2)
FLOOR_TOL = 1e-12               # mass-floor tolerance (SPEC-A 2.1)

# ring8 declared parameters (D7; master definition_quality.ring_metrics)
RING8_K = 8
RING8_RADIUS = 3.0
RING8_SIGMA = 0.07
RING8_QUALITY_SIGMAS = 3
RING8_MASS_FLOOR = 32 / 4096    # D-opus 1.1: master's 32-of-4096 count floor restated as a mass floor

_LAW_ROWS = object()            # sentinel: line3 expected rows default to law.rows

EXACT_IDENTITIES = {
    common.ID_R8A: {"evaluator": "ring8_exact_metrics", "shape": (common.ROWS, 2)},
    common.ID_R8H: {"evaluator": "ring8_exact_metrics", "shape": (common.ROWS, 2)},
    common.ID_H1: {"evaluator": "line3_exact_metrics", "shape": (common.ROWS, 1)},
}


# ---------------------------------------------------------------- shared helpers
def _validate(X, w, *, dim, rows):
    """Return (X64, w64, P, sum_w, reasons). Raises only for malformed shapes, never for non-finite values."""
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2 or X.shape[1] != dim:
        raise ValueError(f"expected a (P, {dim}) table, got shape {X.shape}")
    P = int(X.shape[0])
    if w is None:
        w = np.full(P, 1.0 / P) if P else np.zeros(0)
    else:
        w = np.asarray(w, dtype=np.float64)
        if w.shape != (P,):
            raise ValueError(f"weights must have shape ({P},), got {w.shape}")
    reasons = []
    if rows is not None and P != rows:
        reasons.append(f"rows: P={P} != {rows}")
    if P == 0:
        reasons.append("empty table")
    if not np.isfinite(X).all():
        reasons.append("non-finite table entries")
    w_finite = bool(np.isfinite(w).all())
    if not w_finite:
        reasons.append("non-finite weights")
    elif (w <= 0).any():
        reasons.append("non-positive weight")
    sum_w = math.fsum(w.tolist()) if w_finite else float("nan")
    if not abs(sum_w - 1.0) <= SUM_TOL:
        reasons.append(f"sum_w={sum_w!r} not within {SUM_TOL} of 1")
    return X, w, P, sum_w, reasons


def _group_fsum(inv, w, n_groups):
    """Correctly rounded per-group weight sums (order independent)."""
    counts = np.bincount(inv, minlength=n_groups)
    out = np.zeros(n_groups, dtype=np.float64)
    single = counts == 1
    if single.all():
        out[inv] = w
        return out
    mask = single[inv]
    out[inv[mask]] = w[mask]
    order = np.argsort(inv, kind="stable")
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    ws = w[order]
    for gidx in np.flatnonzero(~single & (counts > 0)):
        out[gidx] = math.fsum(ws[starts[gidx]:starts[gidx] + counts[gidx]].tolist())
    return out


def coalesce(X, w):
    """Canonical (sorted unique rows, fsum-merged weights). -0.0 is folded into +0.0 first."""
    X = np.asarray(X, dtype=np.float64) + 0.0
    w = np.asarray(w, dtype=np.float64)
    Xc, inv = np.unique(X, axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    return Xc, _group_fsum(inv, w, len(Xc))


def weighted_ks(values, weights, cdf, *, total=None):
    """sup_x |F_w(x) - cdf(x)| for the weighted ECDF F_w and a continuous cdf, checking both sides of every jump.

    Equal values are grouped first (tie-aware); F_w right limits are cumsum(group weights)/total with the last
    forced to 1. With equal weights this equals master `definition_quality._ks`.
    """
    values = np.asarray(values, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    uniq, inv = np.unique(values, return_inverse=True)
    g = _group_fsum(np.asarray(inv).reshape(-1), weights, len(uniq))
    total = math.fsum(g.tolist()) if total is None else float(total)
    right = np.cumsum(g) / total
    right[-1] = 1.0
    left = np.concatenate([[0.0], right[:-1]])
    F = np.asarray(cdf(uniq), dtype=np.float64)
    return float(max(np.max(right - F), np.max(F - left)))


def w1_table_vs_component(x, weights, component):
    """Exact W1(table, law) = integral_0^1 |Q_tab(u) - Q(u)| du via closed-form partial means of Q (no grid).

    x: atom locations (any order), weights > 0 (normalised internally). On each step [U_{j-1}, U_j) of the table
    quantile, the integrand changes sign once at m = clip(F(x_j), U_{j-1}, U_j) (Q monotone, Q(u) <= x iff u <= F(x)).
    """
    x = np.asarray(x, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    xs, inv = np.unique(x, return_inverse=True)
    g = _group_fsum(np.asarray(inv).reshape(-1), weights, len(xs))
    total = math.fsum(g.tolist())
    hi = np.minimum(np.cumsum(g) / total, 1.0)
    hi[-1] = 1.0
    hi = np.maximum.accumulate(hi)
    lo = np.concatenate([[0.0], hi[:-1]])
    m = np.clip(component.cdf(xs), lo, hi)
    left = xs * (m - lo) - component.partial_mean(lo, m)       # integral_lo^m (x - Q) du  >= 0
    right = component.partial_mean(m, hi) - xs * (hi - m)      # integral_m^hi (Q - x) du  >= 0
    pieces = np.maximum(left, 0.0) + np.maximum(right, 0.0)    # clamp rounding-level negatives only
    return float(math.fsum(pieces.tolist()))


def json_safe(value):
    """Recursively replace non-finite floats by the strings 'NaN', 'Infinity', '-Infinity' (for write_json)."""
    if isinstance(value, Mapping):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (float, np.floating)):
        f = float(value)
        if math.isnan(f):
            return "NaN"
        if math.isinf(f):
            return "Infinity" if f > 0 else "-Infinity"
        return f
    if isinstance(value, np.integer):
        return int(value)
    return value


# ---------------------------------------------------------------- 2.1 ring8 (D7)
def ring8_centers(*, shift=(0.0, 0.0), radius=RING8_RADIUS, k=RING8_K):
    """Declared ring centers, computed exactly as master ring_metrics does (bit-identical for the defaults)."""
    angles = np.arange(k) * 2 * math.pi / k
    return radius * np.stack([np.cos(angles), np.sin(angles)], 1) + np.asarray(shift)


def _ring8_invalid(K, P, sum_w, reasons):
    nan = float("nan")
    return dict(source="exact_table", valid=False, invalid_reasons=list(reasons), rows=P, sum_w=sum_w,
                hq=nan, modes=0, mass_tv=nan, mode_masses=[nan] * K, covariance_eigenvalues=[[nan, nan] for _ in range(K)],
                min_cov_eigen=nan, max_cov_eigen=nan, radial_ks=[nan] * K, max_radial_ks=nan)


def ring8_exact_metrics(X, w=None, *, shift=(0.0, 0.0), centers=None, sigma=RING8_SIGMA, rows=common.ROWS,
                        mass_floor=RING8_MASS_FLOOR, quality_sigmas=RING8_QUALITY_SIGMAS):
    """Weighted ring metrics (SPEC-A 2.1). `centers` (K x 2) default to the declared ring; `shift` is added to them.

    rows: expected table rows (validity P == rows); None skips the row-count check (synthetic/coalesced tables).
    """
    C = ring8_centers(shift=shift) if centers is None else np.asarray(centers, dtype=np.float64) + np.asarray(shift)
    if C.ndim != 2 or C.shape[1] != 2:
        raise ValueError("ring centers must be (K, 2)")
    K = len(C)
    X, w, P, sum_w, reasons = _validate(X, w, dim=2, rows=rows)
    if reasons:
        return _ring8_invalid(K, P, sum_w, reasons)
    Xc, wc = coalesce(X, w)
    distances = np.linalg.norm(Xc[:, None] - C[None], axis=2)
    ids = distances.argmin(1)                                    # ties to the lower index (numpy argmin)
    quality = distances[np.arange(len(Xc)), ids] <= quality_sigmas * sigma
    hq = math.fsum(wc[quality].tolist())
    mode_masses, eigenvalues, radial_ks, modes = [], [], [], 0
    for k in range(K):
        sel = ids == k
        m_k = math.fsum(wc[sel].tolist())
        mode_masses.append(m_k)
        if math.fsum(wc[sel & quality].tolist()) > 0:
            modes += 1
        if m_k > 0 and m_k >= mass_floor - FLOOR_TOL:
            z = (Xc[sel] - C[k]) / sigma
            wh = wc[sel] / m_k
            mu = wh @ z
            d = z - mu
            cov = (d * wh[:, None]).T @ d                        # biased weighted covariance
            eigenvalues.append(np.linalg.eigvalsh(cov).tolist())
            radial_ks.append(weighted_ks((z * z).sum(1), wc[sel], lambda s: 1 - np.exp(-s / 2), total=m_k))
        else:
            eigenvalues.append([0.0, 0.0])
            radial_ks.append(1.0)
    eig = np.asarray(eigenvalues, dtype=np.float64)
    mass_tv = math.fsum(abs(m - 1.0 / K) for m in mode_masses) / 2
    return dict(source="exact_table", valid=True, invalid_reasons=[], rows=P, sum_w=sum_w, hq=float(hq),
                modes=int(modes), mass_tv=float(mass_tv), mode_masses=[float(m) for m in mode_masses],
                covariance_eigenvalues=[[float(a), float(b)] for a, b in eigenvalues],
                min_cov_eigen=float(eig.min()), max_cov_eigen=float(eig.max()),
                radial_ks=[float(v) for v in radial_ks], max_radial_ks=float(max(radial_ks)))


# ---------------------------------------------------------------- 2.2 line3 (D1)
def _line3_invalid(K, P, sum_w, reasons):
    nan = float("nan")
    return dict(source="exact_table", valid=False, invalid_reasons=list(reasons), rows=P, sum_w=sum_w,
                cell_masses=[nan] * K, mass_tv=nan, min_mass_ratio=nan, comp_w1=nan, comp_w1_by_k=[nan] * K,
                comp_w1_raw_by_k=[nan] * K, comp_ks=nan, comp_ks_by_k=[nan] * K, outlier_mass=nan, mix_ks=nan)


def line3_exact_metrics(X, w=None, *, law=line3_law.DECLARED, rows=_LAW_ROWS):
    """H1 gate metrics G1-G6 on a weighted 1-D table (SPEC-A 2.2).

    comp_w1_by_k[k] = W1(cell-k conditional table, law_k) / sd_k (so comp_w1 = max of it); comp_w1_raw_by_k is the
    un-normalised W1. A zero-mass cell gives W1 = inf, KS = 1. rows: expected rows (default law.rows; None skips).
    """
    rows = law.rows if rows is _LAW_ROWS else rows
    K = law.K
    X, w, P, sum_w, reasons = _validate(X, w, dim=1, rows=rows)
    if reasons:
        return _line3_invalid(K, P, sum_w, reasons)
    Xc, wc = coalesce(X, w)
    x = Xc[:, 0]
    cell = law.cell_index(x)
    p = law.p
    cell_masses = [math.fsum(wc[cell == k].tolist()) for k in range(K)]
    w1_raw, w1_norm, ks = [], [], []
    for k in range(K):
        sel = cell == k
        comp = law.components[k]
        if cell_masses[k] > 0:
            raw = w1_table_vs_component(x[sel], wc[sel], comp)
            w1_raw.append(raw)
            w1_norm.append(raw / comp.sd)
            ks.append(weighted_ks(x[sel], wc[sel], comp.cdf, total=cell_masses[k]))
        else:
            w1_raw.append(math.inf)
            w1_norm.append(math.inf)
            ks.append(1.0)
    outlier = math.fsum(wc[~law.in_core(x)].tolist())
    mix = weighted_ks(x, wc, lambda t: line3_law.mixture_cdf(t, law=law))
    return dict(source="exact_table", valid=True, invalid_reasons=[], rows=P, sum_w=sum_w,
                cell_masses=[float(m) for m in cell_masses],
                mass_tv=float(math.fsum(abs(m - pk) for m, pk in zip(cell_masses, p)) / 2),
                min_mass_ratio=float(min(m / pk for m, pk in zip(cell_masses, p))),
                comp_w1=float(max(w1_norm)), comp_w1_by_k=[float(v) for v in w1_norm],
                comp_w1_raw_by_k=[float(v) for v in w1_raw],
                comp_ks=float(max(ks)), comp_ks_by_k=[float(v) for v in ks],
                outlier_mass=float(outlier), mix_ks=float(mix))


# ---------------------------------------------------------------- 2.3 oracle closed forms (admission check (a) only)
def ring8_oracle_metrics(*, shift=(0.0, 0.0), centers=None, sigma=RING8_SIGMA,
                         quality_sigmas=RING8_QUALITY_SIGMAS, max_error=1e-12):
    """Gate values of the continuous equal-mass isotropic ring law itself, by closed form.

    hq = 1 - exp(-q^2/2) (q = quality_sigmas; the quality disk lies inside its Voronoi cell), modes = K,
    masses 1/K, whitened eigenvalues 1, radial KS 0, mass_tv 0. Ignored: cross-cell tails. Stated bound with
    r = d_min/(2 sigma): own-mode mass outside its cell <= exp(-r^2/2) (exact 2-D radial tail); a foreign mode's
    sample inside a quality disk <= exp(-(d_min/sigma - q)^2/2); second-moment perturbations <=
    (r^2 + 2) exp(-r^2/2) per mode. `error_bound` = 4 K (r^2 + 3) exp(-r^2/2) + K exp(-(d_min/sigma - q)^2/2)
    covers every reported metric; raises ValueError if it exceeds max_error (closed form not accurate).
    """
    C = ring8_centers(shift=shift) if centers is None else np.asarray(centers, dtype=np.float64) + np.asarray(shift)
    K = len(C)
    diff = C[:, None] - C[None]
    dist = np.sqrt((diff ** 2).sum(-1))
    d_min = float(dist[~np.eye(K, dtype=bool)].min())
    q = float(quality_sigmas)
    if not q * sigma < d_min / 2:
        raise ValueError("quality disks overlap Voronoi boundaries; the closed form does not apply")
    r = d_min / (2 * sigma)
    bound = 4 * K * (r * r + 3) * math.exp(-r * r / 2) + K * math.exp(-((d_min / sigma - q) ** 2) / 2)
    if not bound <= max_error:
        raise ValueError(f"oracle closed-form error bound {bound!r} exceeds {max_error!r}")
    return dict(source="oracle_closed_form", valid=True, rows=None, sum_w=1.0,
                hq=float(-math.expm1(-q * q / 2)), modes=K, mass_tv=0.0, mode_masses=[1.0 / K] * K,
                covariance_eigenvalues=[[1.0, 1.0] for _ in range(K)], min_cov_eigen=1.0, max_cov_eigen=1.0,
                radial_ks=[0.0] * K, max_radial_ks=0.0, error_bound=float(bound),
                method="closed form, isotropic Gaussian modes; cross-cell tails bounded by error_bound")


def _abs_moment(comp, lo, hi, x0):
    """integral_{[lo,hi]} |x - x0| dP for one component (partial means in the quantile domain)."""
    total = 0.0
    for a, b, sign in ((lo, min(hi, x0), -1.0), (max(lo, x0), hi, 1.0)):
        if b <= a:
            continue
        ua, ub = float(comp.cdf(a)), float(comp.cdf(b))
        pm = float(comp.partial_mean(ua, ub))
        total += sign * (pm - x0 * comp.mass(a, b))
    return max(total, 0.0)


def _sup_abs(fn, lipschitz, xa, xb, grid_points):
    """sup_{[xa,xb]} |fn| by grid + bounded refinement around the best grid points.

    Returns (value, slack): value is attained (a lower bound of the sup); sup <= value + slack, with
    slack = grid_max + L h / 2 - value (L = Lipschitz constant of fn)."""
    xs = np.linspace(xa, xb, int(grid_points))
    h = float(xs[1] - xs[0])
    vals = np.abs(fn(xs))
    grid_max = float(vals.max())
    best = grid_max
    for i in np.argsort(vals)[-8:]:
        a, b = xs[max(i - 1, 0)], xs[min(i + 1, len(xs) - 1)]
        res = optimize.minimize_scalar(lambda t: -abs(float(fn(np.asarray([t]))[0])), bounds=(a, b),
                                       method="bounded", options={"xatol": 1e-13})
        best = max(best, -float(res.fun))
    return best, grid_max + lipschitz * h / 2 - best


def line3_oracle_metrics(*, law=line3_law.DECLARED, grid_points=200001, tail=1e-17):
    """Gate values of the continuous line3 law itself (SPEC-A 2.3), flagged source="oracle_closed_form".

    - cell_masses: exact closed form sum_j pi_j P_j(cell k) (includes cross-cell leakage); mass_tv and
      min_mass_ratio against the allocation p_k (D1).
    - comp_w1 = comp_ks = 0 by declaration (cell-k law taken as law_k); `error_bounds` gives rigorous bounds for the
      leakage it ignores: KS_k <= TV = (|pi_k/m_k - 1| (1 - o_k) + o_k + L_k/m_k)/2 and, by Kantorovich-Rubinstein
      with x0 = median_k, W1_k <= |pi_k/m_k - 1| A_k(cell) + A_k(outside) + sum_{j!=k} pi_j A_j(cell)/m_k,
      A_j(S) = integral_S |x - x0| dP_j (o_k = own mass outside cell k, L_k = foreign mass inside it).
    - outlier_mass: exact closed form (tails outside the cores, declared masses pi).
    - mix_ks = sup_x |F_law - F_alloc| by grid + refinement; bound = Lipschitz grid slack + tail.
    """
    K = law.K
    pi = np.asarray(law.masses, dtype=np.float64)
    p = law.p
    comps = law.components
    cells = [law.cell_bounds(k) for k in range(K)]
    P_in = np.array([[comps[j].mass(*cells[k]) for k in range(K)] for j in range(K)])   # P_j(cell k)
    cell_masses = [math.fsum((pi * P_in[:, k]).tolist()) for k in range(K)]
    mass_tv = math.fsum(abs(m - pk) for m, pk in zip(cell_masses, p)) / 2
    min_mass_ratio = min(m / pk for m, pk in zip(cell_masses, p))

    ks_bound, w1_bound = [], []
    for k in range(K):
        m_k, comp = cell_masses[k], comps[k]
        lo, hi = cells[k]
        x0 = comp.median
        o_k = 1.0 - P_in[k, k]
        L_k = math.fsum(pi[j] * P_in[j, k] for j in range(K) if j != k)
        ratio = abs(pi[k] / m_k - 1.0)
        ks_bound.append((ratio * P_in[k, k] + o_k + L_k / m_k) / 2 + 1e-15)
        a_cell = _abs_moment(comp, lo, hi, x0)
        a_out = _abs_moment(comp, -math.inf, lo, x0) + _abs_moment(comp, hi, math.inf, x0)
        a_leak = math.fsum(pi[j] * _abs_moment(comps[j], lo, hi, x0) for j in range(K) if j != k)
        w1_bound.append((ratio * a_cell + a_out + a_leak / m_k + 1e-14) / comp.sd)

    outside = []
    for j, comp in enumerate(comps):
        pieces = [comp.mass(-math.inf, law.cores[0][0])]
        pieces += [comp.mass(law.cores[i][1], law.cores[i + 1][0]) for i in range(K - 1)]
        pieces.append(comp.mass(law.cores[-1][1], math.inf))
        outside.append(pi[j] * math.fsum(pieces))
    outlier_mass = math.fsum(outside)

    d = pi - p
    if not np.any(d):
        mix_ks, mix_bound = 0.0, 0.0
    else:
        xa = min(float(c.quantile(tail)) for c in comps)
        xb = max(float(c.isf(tail)) for c in comps)
        lip = float(np.sum(np.abs(d) * np.array([c.max_pdf for c in comps])))

        def diff_cdf(t):
            out = np.zeros(np.shape(t))
            for kk, c in enumerate(comps):
                out = out + d[kk] * c.cdf(t)
            return out

        mix_ks, slack = _sup_abs(diff_cdf, lip, xa, xb, grid_points)
        mix_bound = max(slack, 0.0) + float(np.sum(np.abs(d))) * max(tail, 1e-16) + 1e-15
    return dict(source="oracle_closed_form", valid=True, rows=None, sum_w=1.0,
                cell_masses=[float(m) for m in cell_masses], mass_tv=float(mass_tv),
                min_mass_ratio=float(min_mass_ratio), comp_w1=0.0, comp_w1_by_k=[0.0] * K,
                comp_ks=0.0, comp_ks_by_k=[0.0] * K, outlier_mass=float(outlier_mass), mix_ks=float(mix_ks),
                error_bounds=dict(cell_masses=1e-15, mass_tv=1e-15, min_mass_ratio=1e-14,
                                  comp_w1_by_k=[float(b) for b in w1_bound], comp_w1=float(max(w1_bound)),
                                  comp_ks_by_k=[float(b) for b in ks_bound], comp_ks=float(max(ks_bound)),
                                  outlier_mass=1e-15, mix_ks=float(mix_bound)),
                method="closed-form CDFs/partial means; mix_ks by grid+refinement with Lipschitz bound; "
                       "comp_w1/comp_ks taken as 0 with leakage bounds")


# ---------------------------------------------------------------- 2.4 provenance guard
def score_table(identity_id, table, table_sha256, w=None):
    """Score a served table for an exact identity after verifying its provenance (SPEC-A 2.4).

    Raises ValueError on: a dict (e.g. an oracle_closed_form dict) or any non-ndarray input, an unknown/non-exact
    identity, a wrong shape, a non-float dtype or values not exactly representable in float32 (the hash binds the
    float32 bytes), and a sha256 mismatch. Evaluates exactly the float32 values that were hashed.
    """
    if isinstance(table, Mapping):
        source = table.get("source") if hasattr(table, "get") else None
        raise ValueError(f"score_table refuses a dict (source={source!r}); only a served ndarray table is scored")
    if not isinstance(table, np.ndarray):
        raise ValueError(f"score_table needs a numpy ndarray table, got {type(table).__name__}")
    spec = EXACT_IDENTITIES.get(identity_id)
    if spec is None:
        raise ValueError(f"{identity_id!r} is not an exact (pure-atom) identity")
    if table.shape != spec["shape"]:
        raise ValueError(f"{identity_id}: table shape {table.shape} != {spec['shape']}")
    if table.dtype.kind != "f":
        raise ValueError(f"table dtype {table.dtype} is not floating point")
    f32 = np.ascontiguousarray(table, dtype=common.TABLE_DTYPE)
    if not np.array_equal(f32.astype(table.dtype), table, equal_nan=True):
        raise ValueError("table values are not exactly representable in float32 (the hash binds float32 bytes)")
    observed = common.table_sha256(table)
    if observed != table_sha256:
        raise ValueError(f"table sha256 mismatch: observed {observed}, expected {table_sha256}")
    X = f32.astype(np.float64)
    if spec["evaluator"] == "ring8_exact_metrics":
        metrics = ring8_exact_metrics(X, w, shift=(0.0, 0.0), rows=common.ROWS)
    else:
        metrics = line3_exact_metrics(X, w, law=line3_law.DECLARED, rows=common.ROWS)
    metrics.update(identity=identity_id, table_sha256=observed, evaluator=EVALUATOR_VERSION,
                   weights="uniform 1/P" if w is None else
                   "sha256:" + common.sha256_bytes(np.ascontiguousarray(w, dtype="<f8").tobytes()))
    return metrics

"""Tests for v3/lib/exact_eval.py (policy v3 step A, builder B1).

Binding: ruling 3 (exact weighted scoring of finite served laws), D7 (ring8 exact = weighted master ring_metrics with
the 32/4096 mass floor), D1 (H1 gates scored against the allocation), D4 (per-check exact metrics). SPEC-A 0, 2, 6.4,
6.8. Hard rule: no declared reference value is computed. Every table here is SYNTHETIC (random points, synthetic
centers/sigmas/laws) or hand-computable; the declared ring8 witness/defects and the declared H1 law's quantile
tables are never scored, and oracle closed forms are only evaluated on synthetic laws.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # never write bytecode into the read-only master worktree
LIB = Path(__file__).resolve().parents[1] / "lib"   # v3 siblings are flat modules (master owns the name `lib`)
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402
from scipy import integrate  # noqa: E402

import common  # noqa: E402
import exact_eval as E  # noqa: E402
import line3_law as L  # noqa: E402

common.ensure_master_on_path()
from benchmarks.toy_audit import definition_quality as DQ  # noqa: E402  (read-only master evaluator)

NAN, INF = float("nan"), float("inf")
C6 = E.ring8_centers(radius=2.0, k=6)                  # synthetic ring: 6 modes, radius 2
RING6 = dict(centers=C6, sigma=.1)
SYN_A = L.Line3Law(components=(L.normal(-2.5, .3), L.uniform(-.5, .9), L.laplace(2.4, .15)),
                   masses=(.35, .4, .25), boundaries=(-1.1, 1.4),
                   cores=((-3.8, -1.2), (-.55, .95), (1.6, 3.3)), rows=200, name="syn-A")
SYN_B = L.Line3Law(components=(L.laplace(-3.0, .3), L.normal(.5, .2), L.uniform(2.0, 3.5)),
                   masses=(.2, .5, .3), boundaries=(-1.6, 1.4),
                   cores=((-4.5, -1.7), (-.3, 1.3), (1.95, 3.55)), rows=300, name="syn-B")
LEAKY = L.Line3Law(components=(L.normal(-1.0, .4), L.uniform(-.2, .8), L.laplace(1.6, .25)),
                   masses=(.45, .3, .25), boundaries=(-.25, 1.05),
                   cores=((-2.2, -.3), (-.22, .82), (1.1, 2.9)), rows=128, name="syn-leaky")
RING_GATES = ("hq", "mass_tv", "min_cov_eigen", "max_cov_eigen", "max_radial_ks")
LINE3_GATES = ("mass_tv", "min_mass_ratio", "comp_w1", "comp_ks", "outlier_mass", "mix_ks")


def _ring_points(rng, centers, sigma, counts, scales, strays=0):
    out = []
    for c, n, s in zip(centers, counts, scales):
        A = np.eye(2) * s + rng.normal(size=(2, 2)) * .25          # anisotropic, non-unit width
        out.append(c + sigma * rng.normal(size=(int(n), 2)) @ A.T)
    if strays:
        out.append(rng.uniform(-4, 4, size=(strays, 2)))
    return np.concatenate(out)


def _metric_items(m, skip=("rows",)):
    return {k: v for k, v in m.items() if k not in skip}


def _assert_close(a, b, tol, skip=("rows",)):
    a, b = _metric_items(a, skip), _metric_items(b, skip)
    assert a.keys() == b.keys()
    for k in a:
        if isinstance(a[k], (int, float)) and not isinstance(a[k], bool):
            assert abs(a[k] - b[k]) <= tol or a[k] == b[k], (k, a[k], b[k])
        elif isinstance(a[k], list) and a[k] and not isinstance(a[k][0], str):
            assert np.allclose(np.asarray(a[k], float), np.asarray(b[k], float), rtol=0, atol=tol), k
        else:
            assert a[k] == b[k], k


def _no_gate_can_pass(m, keys):
    assert m["valid"] is False and m["invalid_reasons"]
    for k in keys:
        v = m[k]
        assert not (v <= 1e308) and not (v >= -1e308), (k, v)     # NaN: fails every <= and >= comparison


# ------------------------------------------------------------------ 2.1 parity control (SPEC-A 2.1, control 8)
@pytest.mark.parametrize("shift", [(0., 0.), (1., 0.)])
@pytest.mark.parametrize("as_float32", [False, True])
def test_ring8_parity_with_master_ring_metrics(shift, as_float32):
    rng = np.random.default_rng(2026)
    C = E.ring8_centers(shift=shift)
    pts = _ring_points(rng, C, .07, rng.integers(32, 90, 8), rng.uniform(.6, 1.6, 8), strays=9)
    theta = rng.uniform(0, 2 * np.pi, 40)                         # a 9th block: 40 rows around mode 3 at 5 sigma
    pts = np.concatenate([pts, C[3] + .35 * np.stack([np.cos(theta), np.sin(theta)], 1)])
    pts = pts[rng.permutation(len(pts))]
    if as_float32:
        pts = pts.astype(np.float32).astype(np.float64)
    ids = np.linalg.norm(pts[:, None] - C[None], axis=2).argmin(1)
    assert np.bincount(ids, minlength=8).min() >= 32 and len(np.unique(pts, axis=0)) == len(pts)
    ref = DQ.ring_metrics(pts, shift=shift)
    got = E.ring8_exact_metrics(pts, shift=shift, rows=len(pts))
    assert got["valid"] and got["source"] == "exact_table"
    assert got["modes"] == ref["modes"]
    for key in ("hq", "mass_tv", "max_radial_ks"):
        assert abs(got[key] - ref[key]) <= 1e-12, key
    eig_ref = np.asarray(ref["covariance_eigenvalues"])
    assert np.max(np.abs(np.asarray(got["covariance_eigenvalues"]) - eig_ref)) <= 1e-12
    assert abs(got["min_cov_eigen"] - eig_ref.min()) <= 1e-12 and abs(got["max_cov_eigen"] - eig_ref.max()) <= 1e-12


def test_ring8_declared_centers_bit_identical_to_master_formula():
    angles = np.arange(8) * 2 * math.pi / 8
    master_centers = 3 * np.stack([np.cos(angles), np.sin(angles)], 1) + np.asarray((1., 0.))
    assert np.array_equal(E.ring8_centers(shift=(1., 0.)), master_centers)


def test_weighted_ks_equals_master_ks_for_equal_weights_and_brute_force_with_ties():
    rng = np.random.default_rng(4)
    v = rng.exponential(2., 300)
    cdf = lambda s: 1 - np.exp(-s / 2)
    assert abs(E.weighted_ks(v, np.full(300, 1 / 300), cdf) - DQ._ks(v, cdf)) <= 1e-12
    vt = rng.choice(np.round(rng.exponential(2., 40), 2), 150)        # many ties
    w = rng.uniform(.1, 3., 150)
    W = w.sum()
    brute = 0.
    for u in np.unique(vt):
        fl, fr, F = w[vt < u].sum() / W, w[vt <= u].sum() / W, float(cdf(u))
        brute = max(brute, fr - F, F - fl)
    assert abs(E.weighted_ks(vt, w, cdf) - brute) <= 1e-12
    assert abs(E.weighted_ks(vt, np.full(150, 1 / 150), cdf) - DQ._ks(vt, cdf)) <= 1e-12


# ------------------------------------------------------------------ invariance: weighted == coalesced == permuted
def test_ring_weighted_equals_coalesced_equals_permuted():
    rng = np.random.default_rng(3)
    pool = _ring_points(rng, C6, .1, [15] * 6, [1.] * 6, strays=6)
    X = pool[rng.integers(0, len(pool), 256)]
    base = E.ring8_exact_metrics(X, **RING6)
    assert base["valid"] and len(np.unique(X, axis=0)) < 256
    perm = rng.permutation(256)
    assert E.ring8_exact_metrics(X[perm], **RING6) == base                  # bit-identical
    uniq, inv = np.unique(X, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    wc = np.bincount(inv, minlength=len(uniq)) / 256                       # dyadic: exact merged weights
    co = E.ring8_exact_metrics(uniq[::-1], wc[::-1], rows=len(uniq), **RING6)
    assert _metric_items(co) == _metric_items(base)                         # bit-identical except rows
    w = rng.uniform(.5, 2., 256)
    w = w / w.sum()
    a = E.ring8_exact_metrics(X, w, **RING6)
    assert a["valid"] and E.ring8_exact_metrics(X[perm], w[perm], **RING6) == a
    wc2 = np.zeros(len(uniq))
    np.add.at(wc2, inv, w)
    _assert_close(E.ring8_exact_metrics(uniq, wc2, rows=len(uniq), **RING6), a, 1e-12)


def test_line3_weighted_equals_coalesced_equals_permuted():
    rng = np.random.default_rng(8)
    pool = L.sample_line3(90, torch.Generator().manual_seed(5), law=SYN_B).numpy().astype(np.float64)
    X = pool[rng.integers(0, 90, 256)]
    base = E.line3_exact_metrics(X, law=SYN_B, rows=256)
    assert base["valid"]
    perm = rng.permutation(256)
    assert E.line3_exact_metrics(X[perm], law=SYN_B, rows=256) == base
    uniq, inv = np.unique(X, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    wc = np.bincount(inv, minlength=len(uniq)) / 256
    co = E.line3_exact_metrics(uniq[::-1], wc[::-1], law=SYN_B, rows=None)
    assert _metric_items(co) == _metric_items(base)
    w = rng.uniform(.5, 2., 256)
    w = w / w.sum()
    a = E.line3_exact_metrics(X, w, law=SYN_B, rows=256)
    assert E.line3_exact_metrics(X[perm], w[perm], law=SYN_B, rows=256) == a
    wc2 = np.zeros(len(uniq))
    np.add.at(wc2, inv, w)
    _assert_close(E.line3_exact_metrics(uniq, wc2, law=SYN_B, rows=None), a, 1e-12)


def test_negative_zero_coalesces_with_zero():
    X = np.array([[0.], [-0.], [1.], [-1.]])
    a = E.line3_exact_metrics(X, law=SYN_A, rows=None)
    b = E.line3_exact_metrics(np.array([[0.], [0.], [1.], [-1.]]), law=SYN_A, rows=None)
    assert a == b


# ------------------------------------------------------------------ validity: NaN/inf never passes, never raises
@pytest.mark.parametrize("bad", [NAN, INF, -INF])
def test_nonfinite_table_never_passes(bad, tmp_path):
    rng = np.random.default_rng(1)
    X = C6[rng.integers(0, 6, 256)] + .1 * rng.normal(size=(256, 2))
    X[17, 1] = bad
    m = E.ring8_exact_metrics(X, **RING6)
    _no_gate_can_pass(m, RING_GATES)
    assert m["modes"] == 0 and "non-finite table entries" in m["invalid_reasons"]
    Y = rng.normal(size=(200, 1))
    Y[3, 0] = bad
    m3 = E.line3_exact_metrics(Y, law=SYN_A)
    _no_gate_can_pass(m3, LINE3_GATES)
    path = tmp_path / "m.json"
    common.write_json(path, E.json_safe({"ring": m, "line3": m3}))     # NaN-safe serialisation
    assert json.loads(path.read_text())["ring"]["hq"] == "NaN"


@pytest.mark.parametrize("case", ["nan_w", "inf_w", "zero_w", "neg_w", "sum_w", "rows"])
def test_invalid_weights_and_rows_never_pass(case):
    rng = np.random.default_rng(2)
    X = C6[rng.integers(0, 6, 256)] + .05 * rng.normal(size=(256, 2))
    w = np.full(256, 1 / 256)
    rows = 256
    if case == "nan_w":
        w[5] = NAN
    elif case == "inf_w":
        w[5] = INF
    elif case == "zero_w":
        w[5], w[6] = 0., 2 / 256
    elif case == "neg_w":
        w[5], w[6] = -1 / 256, 3 / 256
    elif case == "sum_w":
        w[5] += 1e-9
    else:
        rows = 255
    _no_gate_can_pass(E.ring8_exact_metrics(X, w, rows=rows, **RING6), RING_GATES)
    Y = np.sort(rng.normal(size=(256, 1)), axis=0)
    _no_gate_can_pass(E.line3_exact_metrics(Y, w, law=SYN_A, rows=rows), LINE3_GATES)


def test_sum_tolerance_and_row_default():
    rng = np.random.default_rng(12)
    X = C6[rng.integers(0, 6, 256)] + .05 * rng.normal(size=(256, 2))
    w = np.full(256, 1 / 256)
    w[0] += 5e-13
    assert E.ring8_exact_metrics(X, w, **RING6)["valid"]
    assert not E.ring8_exact_metrics(X[:100], **RING6)["valid"]            # default rows = 256
    assert E.ring8_exact_metrics(X[:100], rows=None, **RING6)["valid"]
    assert not E.line3_exact_metrics(np.zeros((256, 1)), law=SYN_A)["valid"]  # SYN_A declares 200 rows


def test_malformed_shapes_raise():
    with pytest.raises(ValueError):
        E.ring8_exact_metrics(np.zeros((256, 3)), **RING6)
    with pytest.raises(ValueError):
        E.ring8_exact_metrics(np.zeros(256), **RING6)
    with pytest.raises(ValueError):
        E.ring8_exact_metrics(np.zeros((256, 2)), np.full(255, 1 / 255), **RING6)
    with pytest.raises(ValueError):
        E.line3_exact_metrics(np.zeros((200, 2)), law=SYN_A)


# ------------------------------------------------------------------ mass floor (D-opus 1.1)
def test_mass_floor_is_by_mass_on_256_rows():
    rng = np.random.default_rng(6)
    counts = [2, 1, 60, 60, 60, 73]
    X = np.concatenate([C6[k] + .05 * rng.normal(size=(n, 2)) for k, n in enumerate(counts)])
    m = E.ring8_exact_metrics(X, **RING6)
    assert m["valid"] and m["mode_masses"][0] == 2 / 256 and m["mode_masses"][1] == 1 / 256
    assert m["covariance_eigenvalues"][0] != [0., 0.] and m["radial_ks"][0] < 1     # 2/256 = 32/4096: measured
    assert m["covariance_eigenvalues"][1] == [0., 0.] and m["radial_ks"][1] == 1.   # 1/256 < floor: floored
    assert abs(m["min_cov_eigen"]) <= 1e-12 and m["max_radial_ks"] == 1.      # 2-row mode: rank-1 covariance
    assert m["modes"] == 6 and m["hq"] == 1.


def test_mass_floor_at_4096_rows_and_tolerance():
    rng = np.random.default_rng(9)
    counts = [32, 31, 1000, 1000, 1000, 1033]
    X = np.concatenate([C6[k] + .05 * rng.normal(size=(n, 2)) for k, n in enumerate(counts)])
    m = E.ring8_exact_metrics(X, rows=4096, **RING6)
    assert m["valid"] and m["mode_masses"][0] == 32 / 4096
    assert m["covariance_eigenvalues"][0][0] > 0 and m["radial_ks"][0] < 1
    assert m["covariance_eigenvalues"][1] == [0., 0.] and m["radial_ks"][1] == 1.
    for delta, measured in ((5e-13, True), (5e-12, False)):
        w = np.full(4096, 1 / 4096)
        w[:32] -= delta / 32
        w[100] += delta
        mm = E.ring8_exact_metrics(X, w, rows=4096, **RING6)
        assert mm["valid"] and abs(mm["mode_masses"][0] - (32 / 4096 - delta)) < 1e-15
        assert (mm["radial_ks"][0] < 1) is measured and (mm["covariance_eigenvalues"][0] != [0., 0.]) is measured


# ------------------------------------------------------------------ hand-computable toys
def test_ring_hand_computed_toy_and_argmin_ties():
    C = np.array([[2., 0.], [0., 2.], [-2., 0.], [0., -2.]])
    s = .1
    offs = s * np.array([[1., 0.], [-1., 0.], [0., 1.], [0., -1.]])
    X = np.concatenate([c + offs for c in C])
    m = E.ring8_exact_metrics(X, centers=C, sigma=s, rows=16)
    assert m["hq"] == 1. and m["modes"] == 4 and m["mass_tv"] == 0. and m["mode_masses"] == [.25] * 4
    assert np.allclose(m["covariance_eigenvalues"], .5, rtol=0, atol=1e-12)
    assert np.allclose(m["radial_ks"], math.exp(-.5), rtol=0, atol=1e-12)
    X2 = X.copy()
    X2[4] = [0., 0.]           # a mode-1 row moved to the origin: equidistant from all 4 centers -> lowest index 0
    m2 = E.ring8_exact_metrics(X2, centers=C, sigma=s, rows=16)
    assert m2["mode_masses"] == [5 / 16, 3 / 16, 4 / 16, 4 / 16]
    assert m2["hq"] == 15 / 16 and m2["modes"] == 4 and m2["mass_tv"] == 1 / 16


def test_line3_hand_computed_toy_empty_cell():
    X = np.array([[-3.0], [-2.0], [-1.15], [-1.1], [0.0], [.95], [1.39]])
    m = E.line3_exact_metrics(X, law=SYN_A, rows=7)
    p = np.array([70, 80, 50]) / 200
    assert m["valid"] and SYN_A.alloc == (70, 80, 50)
    assert np.allclose(m["cell_masses"], [3 / 7, 4 / 7, 0.], rtol=0, atol=1e-15)   # -1.1 is in cell 1
    assert m["min_mass_ratio"] == 0.
    assert abs(m["mass_tv"] - (abs(3 / 7 - p[0]) + abs(4 / 7 - p[1]) + p[2]) / 2) <= 1e-15
    assert abs(m["outlier_mass"] - 3 / 7) <= 1e-15             # -1.15, -1.1, 1.39 outside; .95 is a closed end
    assert m["comp_w1_by_k"][2] == INF and m["comp_w1"] == INF and m["comp_ks_by_k"][2] == 1. and m["comp_ks"] == 1.
    brute = 0.
    for x in X[:, 0]:
        F = float(L.mixture_cdf(x, law=SYN_A))
        brute = max(brute, (X[:, 0] <= x).mean() - F, F - (X[:, 0] < x).mean())
    assert abs(m["mix_ks"] - brute) <= 1e-12


def test_line3_quantile_witness_of_synthetic_law():
    law = SYN_A
    X = np.concatenate([c.quantile((np.arange(a) + .5) / a) for c, a in zip(law.components, law.alloc)])[:, None]
    m = E.line3_exact_metrics(X, law=law)
    assert m["valid"] and m["mass_tv"] <= 1e-15 and abs(m["min_mass_ratio"] - 1) <= 1e-15
    assert m["outlier_mass"] == 0.
    for k, a in enumerate(law.alloc):
        assert abs(m["comp_ks_by_k"][k] - 1 / (2 * a)) <= 1e-12           # midpoint quantile table: KS = 1/(2n)
        sel = law.cell_index(X[:, 0]) == k
        ref = _w1_quad(X[sel, 0], np.ones(sel.sum()), law.components[k])
        assert abs(m["comp_w1_raw_by_k"][k] - ref) <= 1e-9
        assert abs(m["comp_w1_by_k"][k] - ref / law.sd(k)) <= 1e-9
    assert m["comp_w1"] == max(m["comp_w1_by_k"]) and m["comp_ks"] == max(m["comp_ks_by_k"])
    moved = X.copy()
    moved[-3:, 0] = 5.0                                                 # damage: 3 cell-2 atoms leave the core
    assert abs(E.line3_exact_metrics(moved, law=law)["outlier_mass"] - 3 / 200) <= 1e-15


# ------------------------------------------------------------------ exact W1 vs numeric quadrature
def _w1_quad(x, w, comp):
    """Independent x-domain reference: integral |F_tab(t) - F(t)| dt by adaptive quadrature between breakpoints."""
    order = np.argsort(x, kind="stable")
    xs, ws = np.asarray(x, float)[order], np.asarray(w, float)[order]
    Fs = np.cumsum(ws) / ws.sum()
    lo_c = {"normal": comp.a - 40 * comp.b, "laplace": comp.a - 80 * comp.b, "uniform": comp.a}[comp.kind]
    hi_c = {"normal": comp.a + 40 * comp.b, "laplace": comp.a + 80 * comp.b, "uniform": comp.b}[comp.kind]
    lo, hi = min(xs[0], lo_c) - 1., max(xs[-1], hi_c) + 1.
    kinks = [comp.a, comp.b] if comp.kind == "uniform" else [comp.a]
    cross = [float(comp.quantile(min(max(f, 0.), 1.))) for f in Fs]
    bps = np.unique(np.clip(np.concatenate([[lo, hi], xs, kinks, cross]), lo, hi))
    total = 0.
    for a, b in zip(bps[:-1], bps[1:]):
        mid = .5 * (a + b)
        i = np.searchsorted(xs, mid, side="right")
        c = 0. if i == 0 else Fs[i - 1]
        val, _ = integrate.quad(lambda t: abs(c - float(comp.cdf(t))), a, b, epsabs=1e-15, epsrel=1e-13,
                                limit=200)
        total += val
    return total


@pytest.mark.parametrize("law_k", [(SYN_A, 0), (SYN_A, 1), (SYN_A, 2), (SYN_B, 0), (SYN_B, 1), (SYN_B, 2),
                                   (LEAKY, 2)])
def test_w1_closed_form_vs_quadrature(law_k):
    law, k = law_k
    comp = law.components[k]
    rng = np.random.default_rng(100 + k)
    x = comp.quantile(rng.uniform(0, 1, 37))
    spread = comp.sd
    x = np.concatenate([x, [comp.median - 4 * spread, comp.median + 5 * spread], x[:4]])   # outliers + ties
    w = rng.uniform(.2, 3., len(x))
    got = E.w1_table_vs_component(x, w, comp)
    ref = _w1_quad(x, w, comp)
    assert abs(got - ref) <= 1e-9, (got, ref)
    assert E.w1_table_vs_component(x[::-1], w[::-1], comp) == got


def test_line3_metrics_w1_and_ks_match_references_on_random_table():
    law = SYN_B
    rng = np.random.default_rng(21)
    X = L.sample_line3(300, torch.Generator().manual_seed(3), law=law).numpy().astype(np.float64)
    w = rng.uniform(.5, 1.5, 300)
    w = w / w.sum()
    m = E.line3_exact_metrics(X, w, law=law)
    assert m["valid"]
    x = X[:, 0]
    cells = law.cell_index(x)
    for k in range(law.K):
        sel = cells == k
        comp = law.components[k]
        assert abs(m["comp_w1_raw_by_k"][k] - _w1_quad(x[sel], w[sel], comp)) <= 1e-9
        Wk = w[sel].sum()
        brute = 0.
        for v in np.unique(x[sel]):
            F = float(comp.cdf(v))
            brute = max(brute, w[sel][x[sel] <= v].sum() / Wk - F, F - w[sel][x[sel] < v].sum() / Wk)
        assert abs(m["comp_ks_by_k"][k] - brute) <= 1e-12
        assert abs(m["cell_masses"][k] - Wk) <= 1e-15
    assert abs(m["outlier_mass"] - w[~law.in_core(x)].sum()) <= 1e-15


# ------------------------------------------------------------------ 2.3 oracle closed forms (synthetic laws only)
def test_ring_oracle_closed_form_on_synthetic_ring():
    o = E.ring8_oracle_metrics(**RING6)
    assert o["source"] == "oracle_closed_form" and o["modes"] == 6
    assert abs(o["hq"] - (1 - math.exp(-4.5))) <= 1e-15 and o["error_bound"] < 1e-12
    assert o["mode_masses"] == [1 / 6] * 6 and o["max_radial_ks"] == 0. and o["min_cov_eigen"] == 1.
    rng = np.random.default_rng(13)
    N = 120_000
    X = C6[rng.integers(0, 6, N)] + .1 * rng.normal(size=(N, 2))
    m = E.ring8_exact_metrics(X, rows=None, **RING6)
    assert abs(m["hq"] - o["hq"]) < .004 and m["mass_tv"] < .01 and m["modes"] == 6
    assert abs(m["min_cov_eigen"] - 1) < .05 and abs(m["max_cov_eigen"] - 1) < .05 and m["max_radial_ks"] < .025
    with pytest.raises(ValueError):
        E.ring8_oracle_metrics(centers=C6, sigma=.3)          # tails too heavy for the closed form
    with pytest.raises(ValueError):
        E.ring8_oracle_metrics(centers=C6, sigma=.5)          # quality disks cross Voronoi boundaries


def _cond_cdf(law, k, x):
    lo, hi = law.cell_bounds(k)
    G = lambda t: sum(law.masses[j] * float(law.components[j].cdf(t)) for j in range(law.K))
    m = G(hi) - G(lo)
    x = np.asarray(x, float)
    xc = np.clip(x, lo, hi)
    Gx = sum(law.masses[j] * law.components[j].cdf(xc) for j in range(law.K))
    return np.where(x < lo, 0., np.where(x >= hi, 1., (Gx - G(lo)) / m))


def test_line3_oracle_on_leaky_synthetic_law():
    law = LEAKY
    o = E.line3_oracle_metrics(law=law)
    assert o["source"] == "oracle_closed_form" and o["comp_w1"] == 0. and o["comp_ks"] == 0.
    pdf = lambda t: sum(law.masses[j] * float(law.components[j].pdf(t)) for j in range(law.K))
    brk = sorted({c.a for c in law.components} | {c.b for c in law.components if c.kind == "uniform"})
    for k in range(law.K):
        lo, hi = law.cell_bounds(k)
        a, b = max(lo, -12.), min(hi, 12.)
        edges = sorted({a, b} | {q for q in brk if a < q < b})
        ref = sum(integrate.quad(pdf, s0, s1, epsabs=1e-14, epsrel=1e-13, limit=200)[0]
                  for s0, s1 in zip(edges[:-1], edges[1:]))
        assert abs(o["cell_masses"][k] - ref) <= 1e-10
    p = law.p
    assert abs(o["mass_tv"] - sum(abs(m - q) for m, q in zip(o["cell_masses"], p)) / 2) <= 1e-15
    assert abs(o["min_mass_ratio"] - min(m / q for m, q in zip(o["cell_masses"], p))) <= 1e-15
    inside = sum(integrate.quad(pdf, lo, hi, points=[q for q in brk if lo < q < hi] or None, epsabs=1e-14,
                                epsrel=1e-13, limit=200)[0] for lo, hi in law.cores)
    assert abs(o["outlier_mass"] - (1 - inside)) <= 1e-10
    xs = np.linspace(-8, 9, 2_000_001)
    d = np.asarray(law.masses) - p
    brute = np.max(np.abs(sum(d[j] * law.components[j].cdf(xs) for j in range(law.K))))
    assert o["mix_ks"] >= brute - 1e-12 and o["mix_ks"] - brute <= o["error_bounds"]["mix_ks"] + 1e-12
    assert o["error_bounds"]["mix_ks"] < 1e-6
    for k in range(law.K):                                      # leakage bounds dominate the true conditional gaps
        comp = law.components[k]
        gap = np.abs(_cond_cdf(law, k, xs) - comp.cdf(xs))
        assert 0 < gap.max() <= o["error_bounds"]["comp_ks_by_k"][k]
        lo, hi = law.cell_bounds(k)
        pts = sorted({q for q in brk + [lo, hi] if -12 < q < 12})
        segs = zip([-12.] + pts, pts + [12.])
        w1 = sum(integrate.quad(lambda t: abs(float(_cond_cdf(law, k, t)) - float(comp.cdf(t))), s0, s1,
                                epsabs=1e-14, epsrel=1e-12, limit=400)[0] for s0, s1 in segs)
        assert 0 < w1 / comp.sd <= o["error_bounds"]["comp_w1_by_k"][k]


def test_line3_oracle_mix_ks_zero_when_allocation_is_exact():
    o = E.line3_oracle_metrics(law=SYN_A)       # .35/.4/.25 x 200 rows: allocation equals the masses
    assert o["mix_ks"] == 0. and o["error_bounds"]["mix_ks"] == 0.


# ------------------------------------------------------------------ 2.4 provenance guard (control 4)
def _f32_table(rng, shape):
    return rng.uniform(-4, 4, size=shape).astype(np.float32)


def test_score_table_accepts_bound_tables():
    rng = np.random.default_rng(31)
    t = _f32_table(rng, (256, 2))
    sha = common.table_sha256(t)
    m = E.score_table(common.ID_R8A, t, sha)
    assert m["identity"] == common.ID_R8A and m["table_sha256"] == sha and m["evaluator"] == E.EVALUATOR_VERSION
    assert _metric_items(m, skip=("identity", "table_sha256", "evaluator", "weights")) == \
        E.ring8_exact_metrics(t.astype(np.float64))
    assert E.score_table(common.ID_R8H, t, sha)["identity"] == common.ID_R8H
    t64 = t.astype(np.float64)                                       # float32-exact float64 hashes identically
    assert common.table_sha256(t64) == sha and E.score_table(common.ID_R8A, t64, sha)["valid"]
    h = _f32_table(rng, (256, 1))
    mh = E.score_table(common.ID_H1, h, common.table_sha256(h))
    assert set(LINE3_GATES) <= set(mh) and mh["identity"] == common.ID_H1


def test_score_table_rejects_oracle_dict_sha_mismatch_and_wrong_shape():
    rng = np.random.default_rng(32)
    t = _f32_table(rng, (256, 2))
    sha = common.table_sha256(t)
    oracle = E.ring8_oracle_metrics(**RING6)
    for bad in (oracle, E.line3_oracle_metrics(law=SYN_A), {"table": t}):
        with pytest.raises(ValueError):
            E.score_table(common.ID_R8A, bad, sha)
    t2 = t.copy()
    t2[0, 0] = np.nextafter(t2[0, 0], np.float32(np.inf))
    with pytest.raises(ValueError, match="sha256 mismatch"):
        E.score_table(common.ID_R8A, t2, sha)
    for ident, shape in ((common.ID_R8A, (255, 2)), (common.ID_R8A, (256, 1)), (common.ID_R8A, (256,)),
                         (common.ID_H1, (256, 2)), (common.ID_H1, (257, 1)), (common.ID_R8H, (2, 256))):
        bad = _f32_table(rng, shape)
        with pytest.raises(ValueError):
            E.score_table(ident, bad, common.table_sha256(bad))
    for bad in (t.tolist(), torch.from_numpy(t)):
        with pytest.raises(ValueError):
            E.score_table(common.ID_R8A, bad, sha)
    with pytest.raises(ValueError):
        E.score_table(common.ID_G1D, t, sha)                           # continuous identity: not exact
    with pytest.raises(ValueError):
        E.score_table(common.ID_R8A, t.astype(np.float64) + 1e-12, sha)  # not float32-exact
    ti = np.zeros((256, 2), dtype=np.int32)
    with pytest.raises(ValueError):
        E.score_table(common.ID_R8A, ti, common.table_sha256(ti))


def test_score_table_nonfinite_table_scores_invalid_without_raising():
    rng = np.random.default_rng(33)
    t = _f32_table(rng, (256, 1))
    t[10, 0] = np.nan
    m = E.score_table(common.ID_H1, t, common.table_sha256(t))
    _no_gate_can_pass(m, LINE3_GATES)

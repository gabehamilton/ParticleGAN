"""Tests for v3/lib/tables.py (builder B2: witness and defect constructors).

Binding: rulings 1-2, D1, D2, D7; SPEC-A sections 0 and 3. Every property involving positions is tested on SYNTHETIC
laws (other centers/radii/sigmas/masses/rows). The declared ring8 / H1 tables are only CONSTRUCTED (shape, row count,
finiteness, determinism, hash stability, byte parity with E1/p1common); no table is scored with any metric or gate.
E1-nulls/references.py and P1-admission-v2/p1common.py put another worktree (work/wt-master) first on sys.path and
import torch/master benchmarks, so they are imported only inside an isolated `python -B` subprocess.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

V3 = Path(__file__).resolve().parents[1]
if str(V3 / "lib") not in sys.path:
    sys.path.insert(0, str(V3 / "lib"))
import common  # noqa: E402
import tables as T  # noqa: E402

O = common.O


def _same(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def _sub_env():
    return dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


# ------------------------------------------------------------------ synthetic laws (never the declared ones)
RING4 = dict(centers=T.ring_centers(4, 2.0), sigma=.1, rows=64)            # 16 rows / mode
RING8_SYN = dict(centers=T.ring_centers(8, 2.5), sigma=.12, rows=128)      # registry needs 8 modes; 16 rows / mode


def _comp(kind, p0, p1):
    names = {"normal": ("loc", "scale"), "uniform": ("low", "high"), "laplace": ("loc", "scale")}[kind]
    return {"kind": kind, names[0]: p0, names[1]: p1}


LINE3_SYN = {"masses": [.5, .3, .2], "cells": [-2.0, 2.2],                 # same masses -> allocation 128/77/51
             "components": [_comp("normal", -4.0, .5), _comp("uniform", -1.0, 1.5), _comp("laplace", 3.5, .2)]}
LINE3_SYN_H1CELLS = {"masses": [.45, .35, .2], "cells": [[-math.inf, -0.30], [-0.30, 1.46], [1.46, math.inf]],
                     "components": [_comp("normal", -1.5, .25), _comp("uniform", 0.0, 1.2), _comp("laplace", 2.2, .1)]}
LINE2_SYN = {"masses": [.6, .4], "cells": [1.5],
             "components": [_comp("normal", 0.0, .5), _comp("uniform", 2.0, 3.0)]}

# Declared parameters, used ONLY for construction checks (shape/row count/determinism/hash, parity bytes).
RING8_DECL = dict(centers=T.ring_centers(8, 3.0), sigma=.07, rows=256)
H1_DECL = {"masses": [.5, .3, .2], "cells": [-0.30, 1.46],
           "components": [_comp("normal", -2.0, .30), _comp("uniform", 0.20, 1.00), _comp("laplace", 2.60, .12)]}


def _blocks(law, rows):
    a = T.as_line3_law(law).alloc(rows)
    s = np.r_[0, np.cumsum(a)]
    return [slice(int(s[k]), int(s[k + 1])) for k in range(len(a))]


def _cell_counts(X, edges):
    return np.bincount(np.searchsorted(np.asarray(edges), X[:, 0], side="right"), minlength=len(edges) + 1)


# ================================================================== 3.1 shared
@pytest.mark.parametrize("n,j,expected", [(128, 2, [63, 64]), (128, 3, [63, 64, 62]), (51, 2, [25, 24]),
                                          (51, 3, [25, 24, 26])])
def test_median_ranks_spec_cases(n, j, expected):
    assert T.median_ranks(n, j) == expected


def test_median_ranks_properties():
    for n in range(1, 14):
        for j in range(n + 1):
            r = T.median_ranks(n, j)
            assert len(r) == len(set(r)) == j
            assert not r or max(r) - min(r) == j - 1                       # a contiguous run around the middle
            d = [abs(2 * i - (n - 1)) for i in r]
            assert d == sorted(d)
        assert sorted(T.median_ranks(n, n)) == list(range(n))
    for bad in [(5, 6), (5, -1)]:
        with pytest.raises(ValueError):
            T.median_ranks(*bad)


def test_allocate_sums_and_ties():
    rng = np.random.default_rng(20261215)
    for rows in (1, 7, 64, 255, 256, 1000):
        for K in (1, 2, 3, 5, 8):
            m = rng.dirichlet(np.ones(K))
            a = T.allocate(m, rows)
            assert a.sum() == rows and np.all(np.abs(a - rows * m) < 1)
    assert T.allocate([1, 1, 1], 256).tolist() == [86, 85, 85]
    assert T.allocate([1 / 7] * 7, 256).tolist() == [37, 37, 37, 37, 36, 36, 36]
    assert T.allocate([.5, .3, .2], 256).tolist() == [128, 77, 51]                 # SPEC-A 2.2 allocation
    assert T.allocate([.60, .25, .15], 256).tolist() == [154, 64, 38]
    assert T.allocate(np.array([.5, .3]) / .8, 256).tolist() == [160, 96]


# ------------------------------------------------------------------ parity with E1 / p1common (isolated subprocess)
_PARITY_INPUTS = {
    "mass_vec_t": [.025, .05, .1],
    "allocate": [[[1, 1, 1], 256], [[.15, .15, .15, .15, .1, .1, .1, .1], 256], [[.5, .3, .2], 256],
                 [[.2, .2, .2, .2, .2], 7], [[.31, .29, .4], 100], [[1 / 7] * 7, 256], [[.6, .25, .15], 256]],
    "unit_k": [1, 2, 7, 32, 77, 256],
    "strat": [{"means": [[0., 0.], [1.5, -.5], [-2., 1.]], "covs": [[[.04, .01], [.01, .09]], [[.01, 0.], [0., .02]],
                                                                    [[.25, -.1], [-.1, .16]]],
               "masses": [.2, .5, .3], "rows": 100},
              {"means": [[1., 1.]], "covs": [[[.04, 0.], [0., .04]]], "masses": [1.], "rows": 33}],
    "widths": [.75, .9, 1.1, 1.33],
}

_PARITY_SCRIPT = r'''
import json, sys
sys.dont_write_bytecode = True
O, inp_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
inp = json.load(open(inp_path))
sys.path.insert(0, O + "/P1-admission-v2"); sys.path.insert(0, O + "/E1-nulls")
import numpy as np
import references as E1
import p1common as P1
r = {"E1_C": E1.C, "E1_SIG": np.float64(E1.SIG), "R1_ATOMS": E1.R1_ATOMS,
     "moved_1_5": E1.moved_atoms(1, "5"), "moved_4_10": E1.moved_atoms(4, "10"), "moved_1_arc": E1.moved_atoms(1, "arc"),
     "collapse7": P1.stratified_table(E1.C[:7], [P1.RING_COV] * 7, [1 / 7] * 7, 256),
     "tv0.1": P1.stratified_table(E1.C, [P1.RING_COV] * 8, E1.mass_vec(.1), 256),
     "unit256": P1.stratified_unit(256)}
for t in inp["mass_vec_t"]: r["mass_vec_%r" % t] = E1.mass_vec(t)
for i, (m, rows) in enumerate(inp["allocate"]): r["alloc_%d" % i] = P1.allocate(m, rows)
for k in inp["unit_k"]: r["unit_%d" % k] = P1.stratified_unit(k)
for i, c in enumerate(inp["strat"]): r["strat_%d" % i] = P1.stratified_table(c["means"], c["covs"], c["masses"], c["rows"])
for w in inp["widths"]: r["width_%r" % w] = P1.stratified_table(E1.C, [P1.RING_COV * w ** 2] * 8, [1 / 8] * 8, 256)
np.savez(out, **r)
decl = json.load(open(O + "/P1-admission-v2/DECLARATION.json"))
json.dump({"p1_catch_ring8": P1.CATCH["ring8"], "decl_catch_ring8": decl["catch_map"]["ring8"],
           "e1_file": E1.__file__, "p1_file": P1.__file__}, open(out + ".json", "w"))
'''


@pytest.fixture(scope="module")
def parity(tmp_path_factory):
    d = tmp_path_factory.mktemp("parity")
    inp, out = d / "inputs.json", d / "ref.npz"
    inp.write_text(json.dumps(_PARITY_INPUTS))
    p = subprocess.run([sys.executable, "-B", "-c", _PARITY_SCRIPT, str(O), str(inp), str(out)], cwd=d, env=_sub_env(),
                       capture_output=True, text=True, timeout=200)
    assert p.returncode == 0, p.stderr[-3000:]
    with np.load(out) as z:
        ref = {k: z[k] for k in z.files}
    ref.update(json.loads(Path(str(out) + ".json").read_text()))
    return ref


def test_parity_e1_ring8_witness_centers_and_strays(parity):
    """ring8_witness == E1 R1_ATOMS bytes; d_stray* == E1.moved_atoms bytes; centers/mass_vec == E1 bytes."""
    C, sig = parity["E1_C"], float(parity["E1_SIG"])
    assert sig == .07 and parity["e1_file"].endswith("E1-nulls/references.py")
    assert _same(T.ring_centers(8, 3.0), C)
    assert _same(T.ring8_witness(C, sig, 256), parity["R1_ATOMS"])
    for name, key in [("d_stray1_5sig", "moved_1_5"), ("d_stray4_10sig", "moved_4_10"), ("d_stray1_arc", "moved_1_arc")]:
        assert _same(T.RING8_DEFECTS[name](C, sig, 256), parity[key]), name
    for t in _PARITY_INPUTS["mass_vec_t"]:
        assert _same(T.ring_mass_vec(8, t), parity["mass_vec_%r" % t])


def test_parity_p1_allocate_unit_table(parity):
    for i, (m, rows) in enumerate(_PARITY_INPUTS["allocate"]):
        assert np.array_equal(T.allocate(m, rows), parity["alloc_%d" % i])
    for k in _PARITY_INPUTS["unit_k"]:
        assert _same(T.stratified_unit(k), parity["unit_%d" % k])
    for i, c in enumerate(_PARITY_INPUTS["strat"]):
        assert _same(T.stratified_table(c["means"], c["covs"], c["masses"], c["rows"]), parity["strat_%d" % i])


def test_parity_ring8_stratified_defects_with_p1_forms(parity):
    """Declared-form construction parity only (spec 3.2 formulas through p1common); nothing is scored."""
    C, sig = parity["E1_C"], float(parity["E1_SIG"])
    D = T.RING8_DEFECTS
    for w in _PARITY_INPUTS["widths"]:
        assert _same(D["d_width%g" % w](C, sig, 256), parity["width_%r" % w])
    assert _same(D["d_tv0.1"](C, sig, 256), parity["tv0.1"])
    assert _same(D["d_collapse7"](C, sig, 256), parity["collapse7"])
    assert _same(D["d_deltas8"](C, sig, 256), np.repeat(C, 32, axis=0))
    assert _same(D["d_gauss_mm"](C, sig, 256), math.sqrt(4.5 + .07 ** 2) * parity["unit256"])


def test_ring8_catch_map_is_v2_verbatim(parity):
    assert T.RING8_CATCH == parity["p1_catch_ring8"] == parity["decl_catch_ring8"]


# ================================================================== 3.2 ring (synthetic laws)
def test_ring_witness_mode_major_synthetic():
    C, s, rows = RING4["centers"], RING4["sigma"], RING4["rows"]
    W = T.ring8_witness(**RING4)
    assert W.shape == (64, 2) and W.dtype == np.float64
    ids = np.argmin(((W[:, None, :] - C[None]) ** 2).sum(-1), 1)
    assert ids.tolist() == np.repeat(np.arange(4), 16).tolist()
    r_expected = np.sqrt(-2 * np.log(1 - (np.arange(16) + .5) / 16))
    for k in range(4):
        r = np.linalg.norm(W[16 * k:16 * (k + 1)] - C[k], axis=1) / s
        assert np.allclose(r, r_expected, rtol=0, atol=1e-12)


@pytest.mark.parametrize("f", [.75, .9, 1.1, 1.33])
def test_ring_width_scales_deviations_about_center_exactly(f):
    C = RING4["centers"]
    W0, Wf = T.ring8_witness(**RING4), T.ring_width(**RING4, f=f)
    Cr = np.repeat(C, 16, axis=0)
    assert np.allclose(Wf - Cr, f * (W0 - Cr), rtol=0, atol=1e-14)                # a few ulps at |x|~2


def test_ring_collapse_deltas_tv_gauss_synthetic():
    C, s = RING4["centers"], RING4["sigma"]

    def ids(X):
        return np.argmin(((X[:, None, :] - C[None]) ** 2).sum(-1), 1)

    col = T.ring_collapse(**RING4, keep=3)
    assert col.shape == (64, 2)
    assert np.bincount(ids(col), minlength=4).tolist() == [22, 21, 21, 0]
    assert np.all(np.diff(ids(col)) >= 0)                                          # mode-major
    dl = T.ring_deltas(**RING4)
    assert _same(dl, np.repeat(C, 16, axis=0))
    mv = T.ring_mass_vec(4, .1)
    assert np.isclose(mv.sum(), 1) and np.isclose(np.abs(mv - .25).sum() / 2, .1)
    tv = T.ring_tv(**RING4, t=.1)
    assert np.bincount(ids(tv), minlength=4).tolist() == T.allocate(mv, 64).tolist() == [19, 19, 13, 13]
    gm = T.ring_gauss_mm(**RING4)
    assert _same(gm, math.sqrt(2.0 ** 2 / 2 + s ** 2) * T.stratified_unit(64))


def test_ring_stray_synthetic_indices_and_positions():
    C, s = RING4["centers"], RING4["sigma"]
    W = T.ring8_witness(**RING4)
    X = T.ring_stray(**RING4, n_moved=5, where="10")
    changed = np.flatnonzero(np.any(X != W, axis=1)).tolist()
    assert changed == sorted({(i % 4) * 16 + 8 + i // 4 for i in range(5)}) == [8, 9, 24, 40, 56]
    for i in range(5):
        m = i % 4
        assert np.allclose(X[m * 16 + 8 + i // 4], C[m] * (1 + 10 * s / 2.0), rtol=0, atol=1e-14)
    A = T.ring_stray(**RING4, n_moved=1, where="arc")
    assert np.flatnonzero(np.any(A != W, axis=1)).tolist() == [8]
    assert np.allclose(A[8], 2.0 * np.array([math.cos(math.pi / 4), math.sin(math.pi / 4)]), rtol=0, atol=1e-15)
    assert np.isclose(np.linalg.norm(A[8] - C[0]), np.linalg.norm(A[8] - C[1]), rtol=0, atol=1e-14)
    with pytest.raises(ValueError):                                                # upper half holds 8 rows/mode
        T.ring_stray(**RING4, n_moved=33, where="5")


def test_ring_geometry_and_argument_validation():
    shifted = RING4["centers"] + np.array([.3, 0.])
    with pytest.raises(ValueError):
        T.ring_gauss_mm(shifted, .1, 64)
    with pytest.raises(ValueError):
        T.ring_stray(shifted, .1, 64, 1, "arc")
    assert T.ring_stray(shifted, .1, 64, 1, "5").shape == (64, 2)                    # sigma-stray needs no ring
    for bad in [dict(sigma=0.), dict(sigma=float("nan")), dict(rows=0), dict(rows=2.5), dict(centers=np.zeros((4, 3)))]:
        with pytest.raises(ValueError):
            T.ring8_witness(**{**RING4, **bad})
    with pytest.raises(ValueError):
        T.ring_mass_vec(5, .1)


def test_ring8_registry_on_synthetic_ring8():
    assert list(T.RING8_DEFECTS) == ["d_collapse7", "d_deltas8", "d_gauss_mm", "d_tv0.1", "d_width0.75", "d_width0.9",
                                     "d_width1.1", "d_width1.33", "d_stray1_5sig", "d_stray4_10sig", "d_stray1_arc"]
    for name, ctor in T.RING8_DEFECTS.items():
        X = ctor(**RING8_SYN)
        assert X.shape == (128, 2) and X.dtype == np.float64 and np.isfinite(X).all(), name
        spec = json.loads(json.dumps(T.constructor_spec(ctor)))
        assert spec["constructor"].startswith("tables.")
        assert _same(T.build(spec, **RING8_SYN), X), name
        X[:] = 0                                                                   # constructors return fresh arrays
        assert _same(ctor(**RING8_SYN), T.build(spec, **RING8_SYN)), name


# ================================================================== 3.3 line3 (synthetic laws)
def test_line3_dict_law_closed_forms_match_scipy():
    st = pytest.importorskip("scipy.stats")
    law = T.DictLine3Law(LINE3_SYN)
    ref = [st.norm(-4.0, .5), st.uniform(-1.0, 2.5), st.laplace(3.5, .2)]
    u = np.array([1e-9, .001, .1, .25, .5, .75, .9, .999, 1 - 1e-9])
    for k, d in enumerate(ref):
        assert np.allclose(law.quantile_k(k, u), d.ppf(u), rtol=0, atol=1e-11)
        assert math.isclose(law.median(k), d.median(), abs_tol=1e-15)
        m, sd = law.component_moments(k)
        assert math.isclose(m, d.mean(), abs_tol=1e-14) and math.isclose(sd, d.std(), rel_tol=1e-14)
    assert law.alloc(256).tolist() == [128, 77, 51]


@pytest.mark.parametrize("law,rows", [(LINE3_SYN, 256), (LINE2_SYN, 90), (LINE3_SYN_H1CELLS, 101)])
def test_line3_witness_component_major(law, rows):
    v = T.as_line3_law(law)
    W = T.line3_witness(law, rows)
    assert W.shape == (rows, 1) and W.dtype == np.float64
    edges = np.array([c[1] for c in v.cells[:-1]])
    for k, sl in enumerate(_blocks(law, rows)):
        n = sl.stop - sl.start
        assert _same(W[sl, 0], v.quantile(k, (np.arange(n) + .5) / n))
        assert np.all(np.diff(W[sl, 0]) > 0)
        assert np.all(np.searchsorted(edges, W[sl, 0], side="right") == k)          # synthetic cells hold their comp


@pytest.mark.parametrize("f", [.75, .9, 1.1, 1.33])
def test_line3_width_scales_deviations_about_median_exactly(f):
    v = T.as_line3_law(LINE3_SYN)
    W0, Wf = T.line3_witness(LINE3_SYN, 256), T.LINE3_DEFECTS["width%g" % f](LINE3_SYN, 256)
    for k, sl in enumerate(_blocks(LINE3_SYN, 256)):
        med = v.median(k)
        assert _same(Wf[sl, 0], med + f * (W0[sl, 0] - med))
        dev0, devf = W0[sl, 0] - med, Wf[sl, 0] - med
        nz = np.abs(dev0) > 1e-9
        assert np.allclose(devf[nz] / dev0[nz], f, rtol=1e-9, atol=0)


def test_line3_deltas_collapse_tv_synthetic():
    v = T.as_line3_law(LINE3_SYN)
    D = T.LINE3_DEFECTS
    dl = D["deltas3"](LINE3_SYN, 256)
    for k, sl in enumerate(_blocks(LINE3_SYN, 256)):
        assert np.all(dl[sl, 0] == v.median(k))
    col = D["collapse_k2"](LINE3_SYN, 256)
    assert col.shape == (256, 1)
    assert _same(col[:160, 0], v.quantile(0, (np.arange(160) + .5) / 160))
    assert _same(col[160:, 0], v.quantile(1, (np.arange(96) + .5) / 96))
    col2 = T.line3_collapse(LINE2_SYN, 90, drop=1)
    assert _same(col2[:, 0], T.as_line3_law(LINE2_SYN).quantile(0, (np.arange(90) + .5) / 90))
    tv = D["tv0.10"](LINE3_SYN, 256)
    for k, (lo, n) in enumerate([(0, 154), (154, 64), (218, 38)]):
        assert _same(tv[lo:lo + n, 0], v.quantile(k, (np.arange(n) + .5) / n))
    with pytest.raises(ValueError):
        T.line3_tv(LINE2_SYN, 90, masses=(.6, .25, .15))


def test_line3_gauss_mm_allocation_weighted_synthetic():
    st = pytest.importorskip("scipy.stats")
    a = np.array([128, 77, 51]) / 256
    mus = np.array([-4.0, .25, 3.5])
    sds = np.array([.5, 2.5 / math.sqrt(12), math.sqrt(2) * .2])
    mean = float((a * mus).sum())
    sd = math.sqrt(float((a * (sds ** 2 + mus ** 2)).sum()) - mean ** 2)
    G = T.LINE3_DEFECTS["gauss_mm"](LINE3_SYN, 256)
    assert G.shape == (256, 1) and np.all(np.diff(G[:, 0]) > 0)
    assert np.allclose(G[:, 0], st.norm(mean, sd).ppf((np.arange(256) + .5) / 256), rtol=0, atol=1e-11)


def test_line3_shape_swap_synthetic():
    st = pytest.importorskip("scipy.stats")
    v = T.as_line3_law(LINE3_SYN)
    W, S = T.line3_witness(LINE3_SYN, 256), T.LINE3_DEFECTS["shape_swap"](LINE3_SYN, 256)
    b = _blocks(LINE3_SYN, 256)
    assert _same(S[b[0]], W[b[0]])
    for k in (1, 2):
        n = b[k].stop - b[k].start
        m, sd = v.moments(k)
        assert np.allclose(S[b[k], 0], st.norm(m, sd).ppf((np.arange(n) + .5) / n), rtol=0, atol=1e-11)


def test_edge_blur_cdf_closed_form_matches_quadrature():
    integrate = pytest.importorskip("scipy.integrate")
    st = pytest.importorskip("scipy.stats")
    a, b, s = -1.0, 1.5, .1
    for x in np.linspace(a - .6, b + .6, 17):
        q, _ = integrate.quad(lambda t: st.norm.cdf((x - t) / s), a, b, epsabs=1e-14, epsrel=1e-13, limit=200)
        assert abs(T.uniform_normal_conv_cdf(x, a, b, s) - q / (b - a)) < 1e-12, x


def test_edge_blur_inversion_accuracy_synthetic_uniform():
    a, b, s, n = -1.0, 1.5, .1, 77
    E = T.line3_edge_blur(LINE3_SYN, 256, k=1, s=s)
    W = T.line3_witness(LINE3_SYN, 256)
    bl = _blocks(LINE3_SYN, 256)
    assert _same(E[bl[0]], W[bl[0]]) and _same(E[bl[2]], W[bl[2]])
    x = E[bl[1], 0]
    u = (np.arange(n) + .5) / n
    assert np.max(np.abs(T.uniform_normal_conv_cdf(x, a, b, s) - u)) <= 1e-12
    assert np.all(np.diff(x) > 0)
    assert np.allclose(x + x[::-1], a + b, rtol=0, atol=1e-11)                      # symmetric law
    tiny = T.line3_edge_blur(LINE3_SYN, 256, k=1, s=1e-7)[bl[1], 0]
    assert np.allclose(tiny, a + (b - a) * u, rtol=0, atol=1e-6)                     # s -> 0 gives the uniform table
    assert _same(T.LINE3_DEFECTS["edge_blur"](LINE3_SYN, 256), T.line3_edge_blur(LINE3_SYN, 256, k=1, s=.08))
    with pytest.raises(ValueError):                                                 # component 0 is not uniform
        T.line3_edge_blur(LINE3_SYN, 256, k=0, s=.08)


def test_line3_stray4_and_bridge_move_exactly_the_median_rank_atoms():
    W = T.line3_witness(LINE3_SYN, 256)
    S = T.LINE3_DEFECTS["stray4"](LINE3_SYN, 256)
    ch = np.flatnonzero(S[:, 0] != W[:, 0]).tolist()
    assert ch == [63, 64, 229, 230]                                                 # 205 + {24, 25}
    assert S[63, 0] == S[64, 0] == -5.0 and S[229, 0] == S[230, 0] == 4.30
    B = T.line3_move(LINE3_SYN, 256, ((0, 3, -2.6), (2, 3, 2.4)), require_same_cell=True)
    assert np.flatnonzero(B[:, 0] != W[:, 0]).tolist() == [62, 63, 64, 229, 230, 231]
    assert B[62:65, 0].tolist() == [-2.6] * 3 and B[229:232, 0].tolist() == [2.4] * 3
    edges = [-2.0, 2.2]
    assert _cell_counts(B, edges).tolist() == _cell_counts(W, edges).tolist() == [128, 77, 51]


def test_bridge6_registry_keeps_cell_masses_and_guards_cells():
    """Registry bridge6 (targets -0.55 / 1.70) on a synthetic law that uses the H1 cell edges: exactly the median-rank
    atoms move and synthetic cell counts are unchanged; a law whose cells exclude the targets, or no cells, raises."""
    rows = 256
    W = T.line3_witness(LINE3_SYN_H1CELLS, rows)
    B = T.LINE3_DEFECTS["bridge6"](LINE3_SYN_H1CELLS, rows)
    a = T.as_line3_law(LINE3_SYN_H1CELLS).alloc(rows)
    s2 = int(a[0] + a[1])
    expect = sorted([r for r in T.median_ranks(a[0], 3)] + [s2 + r for r in T.median_ranks(a[2], 3)])
    assert np.flatnonzero(B[:, 0] != W[:, 0]).tolist() == expect
    edges = [-0.30, 1.46]
    assert _cell_counts(B, edges).tolist() == _cell_counts(W, edges).tolist() == a.tolist()
    with pytest.raises(ValueError):                                                 # -0.55 is not in synthetic c0
        T.LINE3_DEFECTS["bridge6"](LINE3_SYN, rows)
    with pytest.raises(ValueError):                                                 # no cells -> cannot verify
        T.LINE3_DEFECTS["bridge6"]({k: v for k, v in LINE3_SYN_H1CELLS.items() if k != "cells"}, rows)
    with pytest.raises(ValueError):                                                 # overlapping moves
        T.line3_move(LINE3_SYN, rows, ((0, 2, -3.), (0, 3, -3.1)))


def test_line3_registry_and_catch_map():
    assert list(T.LINE3_DEFECTS) == ["collapse_k2", "deltas3", "gauss_mm", "tv0.10", "width0.75", "width0.9",
                                     "width1.1", "width1.33", "shape_swap", "edge_blur", "stray4", "bridge6"]
    assert T.LINE3_CATCH == {
        "mass_tv<=": ["tv0.10"], "min_mass_ratio>=": ["collapse_k2"],
        "comp_w1<=": ["deltas3", "width0.75", "width0.9", "width1.1", "width1.33"],
        "comp_ks<=": ["shape_swap", "edge_blur"], "outlier_mass<=": ["stray4", "bridge6"], "mix_ks<=": ["gauss_mm"]}
    for reg, catch in [(T.RING8_DEFECTS, T.RING8_CATCH), (T.LINE3_DEFECTS, T.LINE3_CATCH)]:
        caught = [d for v in catch.values() for d in v]
        assert sorted(caught) == sorted(reg) and len(caught) == len(set(caught))     # each defect caught exactly once
    for name, ctor in T.LINE3_DEFECTS.items():
        X = ctor(LINE3_SYN_H1CELLS, 256)
        assert X.shape == (256, 1) and np.isfinite(X).all(), name
        spec = json.loads(json.dumps(T.constructor_spec(ctor)))
        assert _same(T.build(spec, LINE3_SYN_H1CELLS, 256), X), name


class _DuckLaw:
    """Minimal duck-typed law (scipy-backed) mirroring the documented object interface."""

    def __init__(self, alloc_override=None, bad_shape=False):
        st = pytest.importorskip("scipy.stats")
        self._d = [st.norm(-4.0, .5), st.uniform(-1.0, 2.5), st.laplace(3.5, .2)]
        self.masses = (.5, .3, .2)
        self.kinds = ("normal", "uniform", "laplace")
        self.cells = (-2.0, 2.2)
        self._alloc, self._bad = alloc_override, bad_shape

    def alloc(self, rows):
        return np.array(self._alloc) if self._alloc is not None else T.allocate(self.masses, rows)

    def quantile_k(self, k, u):
        q = self._d[k].ppf(u)
        return q[:-1] if self._bad else q

    def median(self, k):
        return float(self._d[k].median())

    def component_moments(self, k):
        return float(self._d[k].mean()), float(self._d[k].std())


def test_duck_typed_law_matches_dict_law_and_is_validated():
    duck, dct = _DuckLaw(), LINE3_SYN
    for name in ["witness"] + list(T.LINE3_DEFECTS):
        f = T.line3_witness if name == "witness" else T.LINE3_DEFECTS[name]
        if name == "bridge6":
            continue                                                                # targets outside synthetic cells
        assert np.allclose(f(duck, 256), f(dct, 256), rtol=0, atol=1e-11), name
    with pytest.raises(ValueError):
        T.line3_witness(_DuckLaw(alloc_override=[127, 78, 51]), 256)
    with pytest.raises(ValueError):
        T.line3_witness(_DuckLaw(bad_shape=True), 256)


# ================================================================== declared constructors: construction-only checks
def _declared_shas(with_b1=False):
    ring = {"witness": common.table_sha256(T.ring8_witness(**RING8_DECL))}
    ring.update({n: common.table_sha256(f(**RING8_DECL)) for n, f in T.RING8_DEFECTS.items()})
    out = {"ring8": ring}
    laws = [("line3", H1_DECL)]
    if with_b1:
        import line3_law as L
        laws.append(("line3_b1", L.DECLARED))
    for key, law in laws:
        line = {"witness": common.table_sha256(T.line3_witness(law, 256))}
        line.update({n: common.table_sha256(f(law, 256)) for n, f in T.LINE3_DEFECTS.items()})
        out[key] = line
    return out


_FRESH_SCRIPT = r'''
import json, math, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import common, tables as T
h1 = json.loads(sys.argv[2])
C = T.ring_centers(8, 3.0)
ring = {"witness": common.table_sha256(T.ring8_witness(C, .07, 256))}
ring.update({n: common.table_sha256(f(C, .07, 256)) for n, f in T.RING8_DEFECTS.items()})
line = {"witness": common.table_sha256(T.line3_witness(h1, 256))}
line.update({n: common.table_sha256(f(h1, 256)) for n, f in T.LINE3_DEFECTS.items()})
heavy = sorted(m for m in ("torch", "particlegan", "benchmarks", "line3_law") if m in sys.modules)
import line3_law as L
b1 = {"witness": common.table_sha256(T.line3_witness(L.DECLARED, 256))}
b1.update({n: common.table_sha256(f(L.DECLARED, 256)) for n, f in T.LINE3_DEFECTS.items()})
print(json.dumps({"ring8": ring, "line3": line, "line3_b1": b1, "heavy": heavy}))
'''


def test_declared_tables_shape_rows_determinism():
    """Construction only (allowed in step A): shapes, row counts, finiteness, fresh arrays, distinct tables."""
    for name, f in [("witness", T.ring8_witness)] + list(T.RING8_DEFECTS.items()):
        X = f(**RING8_DECL)
        assert X.shape == (256, 2) and X.dtype == np.float64 and np.isfinite(X).all(), name
        assert _same(X, f(**RING8_DECL)), name
    assert len(T.as_line3_law(H1_DECL).alloc(256)) == 3
    assert T.as_line3_law(H1_DECL).alloc(256).tolist() == [128, 77, 51]
    for name, f in [("witness", T.line3_witness)] + list(T.LINE3_DEFECTS.items()):
        X = f(H1_DECL, 256)
        assert X.shape == (256, 1) and X.dtype == np.float64 and np.isfinite(X).all(), name
        assert _same(X, f(H1_DECL, 256)), name
    shas = _declared_shas()
    for fam in shas.values():
        assert len(set(fam.values())) == len(fam)                                   # every declared table differs


def test_declared_table_hashes_stable_in_fresh_process(tmp_path):
    p = subprocess.run([sys.executable, "-B", "-c", _FRESH_SCRIPT, str(V3 / "lib"), json.dumps(H1_DECL)], cwd=tmp_path,
                       env=_sub_env(), capture_output=True, text=True, timeout=200)
    assert p.returncode == 0, p.stderr[-3000:]
    fresh = json.loads(p.stdout.strip().splitlines()[-1])
    assert fresh.pop("heavy") == []                                     # numpy/scipy.special/stdlib only
    assert fresh == _declared_shas(with_b1=True)


# ================================================================== integration with B1's lib/line3_law.py
def _b1_synthetic(L, boundaries, cores=((-6.0, -2.1), (-1.02, 1.52), (2.3, 4.7))):
    return L.Line3Law(components=(L.normal(-4.0, .5), L.uniform(-1.0, 1.5), L.laplace(3.5, .2)),
                      masses=(.5, .3, .2), boundaries=boundaries, cores=cores, rows=256)


def test_b1_line3_law_object_path_and_dict_path_synthetic():
    import line3_law as L
    law = _b1_synthetic(L, (-2.0, 2.2))
    W = T.line3_witness(law, 256)
    for k, sl in enumerate(_blocks(law, 256)):
        n = sl.stop - sl.start
        assert _same(W[sl, 0], law.components[k].quantile((np.arange(n) + .5) / n))
    for name in ["witness"] + [n for n in T.LINE3_DEFECTS if n != "bridge6"]:
        f = T.line3_witness if name == "witness" else T.LINE3_DEFECTS[name]
        X = f(law, 256)
        assert _same(X, f(law, 256)), name                                          # deterministic
        assert np.allclose(X, f(LINE3_SYN, 256), rtol=0, atol=1e-14), name          # dict path: ulps, not bytes
        assert np.allclose(X, f(law.to_dict(), 256), rtol=0, atol=1e-14), name
    with pytest.raises(ValueError):                                                 # -0.55 outside synthetic c0
        T.LINE3_DEFECTS["bridge6"](law, 256)
    with pytest.raises(ValueError):                                                 # law declares rows=256
        T.line3_witness(law, 128)


def test_b1_bridge6_keeps_cell_masses_synthetic():
    import line3_law as L
    law = L.Line3Law(components=(L.normal(-1.5, .25), L.uniform(0.0, 1.2), L.laplace(2.2, .1)), masses=(.45, .35, .2),
                     boundaries=(-0.30, 1.46), cores=((-2.5, -0.5), (-0.02, 1.22), (1.6, 2.8)), rows=256)
    W, B = T.line3_witness(law, 256), T.LINE3_DEFECTS["bridge6"](law, 256)
    assert np.bincount(law.cell_index(B[:, 0]), minlength=3).tolist() == \
        np.bincount(law.cell_index(W[:, 0]), minlength=3).tolist() == list(law.alloc)
    a = law.alloc
    expect = sorted(T.median_ranks(a[0], 3) + [a[0] + a[1] + r for r in T.median_ranks(a[2], 3)])
    assert np.flatnonzero(B[:, 0] != W[:, 0]).tolist() == expect


def test_b1_declared_law_construction_only():
    """Construction only with line3_law.DECLARED (the binding source for declared H1 tables): shapes, finiteness,
    determinism; the dict / to_dict() paths agree to ulps (not bound). No table is scored."""
    import line3_law as L
    D = L.DECLARED
    assert list(D.alloc) == T.as_line3_law(D).alloc(256).tolist()
    for name in ["witness"] + list(T.LINE3_DEFECTS):
        f = T.line3_witness if name == "witness" else T.LINE3_DEFECTS[name]
        X = f(D, 256)
        assert X.shape == (256, 1) and X.dtype == np.float64 and np.isfinite(X).all(), name
        assert common.table_sha256(X) == common.table_sha256(f(D, 256)), name
        assert np.allclose(X, f(H1_DECL, 256), rtol=0, atol=1e-14), name
        assert np.allclose(X, f(D.to_dict(), 256), rtol=0, atol=1e-14), name

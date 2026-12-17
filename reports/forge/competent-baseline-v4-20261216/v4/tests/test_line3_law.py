"""Tests for v3/lib/line3_law.py (policy v3 step A, builder B1).

Binding: D1 (H1 law, allocation 128/77/51 as the mass reference), D3 (declared data sampler for the H1 host),
ruling 3 (exact closed forms). SPEC-A sections 0 and 2.2.
Every closed-form test runs on SYNTHETIC laws. The DECLARED law is used only for structural constants (its stated
parameters/allocation) and for the sampler's draw-order/determinism contract; nothing here scores a table of it.
"""
from __future__ import annotations

import ast
import hashlib
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # never write bytecode into the read-only master worktree / other builders' dirs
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

# ------------------------------------------------------------------ synthetic laws (never the declared H1 law)
SYN_A = L.Line3Law(components=(L.normal(-2.5, .3), L.uniform(-.5, .9), L.laplace(2.4, .15)),
                   masses=(.35, .4, .25), boundaries=(-1.1, 1.4),
                   cores=((-3.8, -1.2), (-.55, .95), (1.6, 3.3)), rows=200, name="syn-A")
SYN_B = L.Line3Law(components=(L.laplace(-3.0, .3), L.normal(.5, .2), L.uniform(2.0, 3.5)),
                   masses=(.2, .5, .3), boundaries=(-1.6, 1.4),
                   cores=((-4.5, -1.7), (-.3, 1.3), (1.95, 3.55)), rows=300, name="syn-B")
SYN_C = L.Line3Law(components=(L.normal(0., 1.), L.laplace(5., .5), L.uniform(8., 9.), L.normal(12., .3)),
                   masses=(.1, .2, .3, .4), boundaries=(3., 7., 10.5),
                   cores=((-4., 2.5), (3.5, 6.5), (7.9, 9.1), (11., 13.)), rows=97, name="syn-C")
SYNTHETIC = (SYN_A, SYN_B, SYN_C)
COMPONENTS = [(law.name, k, c) for law in SYNTHETIC for k, c in enumerate(law.components)]


def _p1_allocate():
    """p1common.allocate, extracted read-only via ast (importing p1common would import the B2 harness)."""
    src = (common.O / "P1-admission-v2" / "p1common.py").read_text()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "allocate")
    ns = {"np": np}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "p1common.allocate", "exec"), ns)
    return ns["allocate"], fn


# ------------------------------------------------------------------ allocation
def test_allocate_matches_p1common_on_synthetic_inputs():
    p1_allocate, _ = _p1_allocate()
    rng = np.random.default_rng(11)
    cases = [([1, 1, 1], 256), ([1, 1, 1], 100), ([.25, .25, .25, .25], 7), ([.6, .25, .15], 256),
             ([.1, .2, .3, .4], 97), ([1 / 3, 2 / 3], 5), ([.5, .5], 3)]
    for _ in range(300):
        k = int(rng.integers(1, 7))
        cases.append((rng.dirichlet(np.ones(k)).tolist(), int(rng.integers(k, 600))))
    for masses, rows in cases:
        assert L.allocate(masses, rows).tolist() == p1_allocate(masses, rows).tolist(), (masses, rows)


def test_allocate_is_verbatim_copy_of_p1common():
    _, fn = _p1_allocate()
    mine = next(n for n in ast.parse(Path(L.__file__).read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == "allocate")
    strip = lambda f: [ast.dump(s) for s in f.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    assert strip(mine) == strip(fn)


def test_declared_structure_matches_spec():
    """Structural constants stated in SPEC-A 2.2 (no gate value is computed)."""
    d = L.DECLARED
    assert d.alloc == (128, 77, 51)
    assert d.rows == 256 and d.name == common.ID_H1
    assert [(c.kind, c.a, c.b) for c in d.components] == [("normal", -2.0, .3), ("uniform", .2, 1.0),
                                                          ("laplace", 2.6, .12)]
    assert d.masses == (.5, .3, .2) and d.boundaries == (-.3, 1.46)
    assert d.cores == ((-3.2, -.8), (.18, 1.02), (1.88, 3.32))
    assert d.sd(0) == .3 and math.isclose(d.sd(1), .8 / math.sqrt(12), rel_tol=0, abs_tol=1e-16)
    assert math.isclose(d.sd(2), math.sqrt(2) * .12, rel_tol=0, abs_tol=1e-16)
    assert np.array_equal(d.p, np.array([128, 77, 51]) / 256)
    assert len(d.sha256()) == 64 and d.sha256() == L.DECLARED.sha256()


def test_cells_and_cores_semantics():
    law = SYN_A
    assert law.cell_index([-5, -1.1 - 1e-12, -1.1, 0., 1.4 - 1e-12, 1.4, 9.]).tolist() == [0, 0, 1, 1, 1, 2, 2]
    assert law.cell_bounds(0) == (-math.inf, -1.1) and law.cell_bounds(2) == (1.4, math.inf)
    assert law.in_core([-3.8, -1.2, -1.19, -.55, .95, 1.6, 3.3, 3.31]).tolist() == [True, True, False, True,
                                                                                    True, True, True, False]


def test_edges_compare_stored_float32_values_and_edge_margin():
    """R1-M1 (synthetic law only): edges compare the stored float32 value in float64, so a row nominally on an edge
    may land on either side; edge_margin reports how close a table comes to any edge."""
    law = SYN_A
    x32 = np.float32(-1.1)                                 # nearest float32 to the boundary -1.1 lies below it
    assert float(x32) < -1.1 and law.cell_index([x32]).tolist() == [0] and law.cell_index([-1.1]).tolist() == [1]
    lo32 = np.float32(-3.8)
    assert law.in_core([lo32]).tolist() == [float(lo32) >= -3.8]
    m, e = law.edge_margin(np.array([x32, 0.2], dtype=np.float32))
    assert e == -1.1 and 0 < m < L.EDGE_MARGIN_MIN
    m, e = law.edge_margin(np.array([0.2, -2.5]))
    assert m == pytest.approx(.75) and e in (-.55, .95)
    assert law.edge_margin(np.array([np.nan])) == (math.inf, None)
    assert law.edges() == sorted({-1.1, 1.4, -3.8, -1.2, -.55, .95, 1.6, 3.3})


def test_law_validation():
    with pytest.raises(ValueError):
        L.Line3Law(components=SYN_A.components, masses=(.5, .5), boundaries=(0.,), cores=((0, 1), (2, 3)))
    with pytest.raises(ValueError):
        L.Line3Law(components=SYN_A.components, masses=(.5, .3, .3), boundaries=SYN_A.boundaries, cores=SYN_A.cores)
    with pytest.raises(ValueError):
        L.Line3Law(components=SYN_A.components, masses=SYN_A.masses, boundaries=(1., 0.), cores=SYN_A.cores)
    with pytest.raises(ValueError):
        L.uniform(1., 1.)
    with pytest.raises(ValueError):
        L.normal(0., 0.)
    with pytest.raises(Exception):
        SYN_A.rows = 5  # frozen


# ------------------------------------------------------------------ closed forms
@pytest.mark.parametrize("name,k,comp", COMPONENTS)
def test_quantile_cdf_round_trips(name, k, comp):
    u = np.concatenate([np.linspace(1e-6, 1 - 1e-6, 2001), [1e-12, .5, 1 - 1e-12]])
    assert np.max(np.abs(comp.cdf(comp.quantile(u)) - u)) <= 1e-12
    lo, hi = comp.quantile(1e-4), comp.quantile(1 - 1e-4)
    x = np.linspace(lo, hi, 2001)
    assert np.max(np.abs(comp.quantile(comp.cdf(x)) - x) / (1 + np.abs(x))) <= 1e-10
    assert np.max(np.abs(comp.cdf(x) + comp.sf(x) - 1)) <= 1e-15
    t = np.array([1e-300, 1e-17, 1e-6, .3, .5, .7])            # isf resolves upper tails that 1 - t cannot
    err = np.abs(comp.sf(comp.isf(t)) - t)
    assert (err.max() <= 1e-15) if comp.kind == "uniform" else (np.max(err / t) <= 1e-9)
    um = np.linspace(1e-6, 1 - 1e-6, 2001)
    assert np.max(np.abs(comp.isf(um) - comp.quantile(1 - um))) <= 1e-8
    assert comp.quantile(0.) == (comp.a if comp.kind == "uniform" else -math.inf)
    assert comp.quantile(1.) == (comp.b if comp.kind == "uniform" else math.inf)


@pytest.mark.parametrize("name,k,comp", COMPONENTS)
def test_pdf_integrates_to_cdf(name, k, comp):
    for a, b in ((comp.quantile(.01), comp.quantile(.4)), (comp.quantile(.3), comp.quantile(.97))):
        pts = [p for p in (comp.a, comp.b) if a < p < b]
        val, _ = integrate.quad(comp.pdf, a, b, points=pts or None, epsabs=1e-14, epsrel=1e-13, limit=200)
        assert abs(val - (comp.cdf(b) - comp.cdf(a))) <= 1e-10


@pytest.mark.parametrize("name,k,comp", COMPONENTS)
def test_partial_means_vs_quadrature(name, k, comp):
    rng = np.random.default_rng(5 + k)
    pairs = [(0., 1.), (0., .5), (.5, 1.), (0., .013), (.987, 1.), (.2, .2), (.49, .51)]
    pairs += [tuple(sorted(rng.uniform(0, 1, 2))) for _ in range(25)]
    for u0, u1 in pairs:
        pts = [.5] if u0 < .5 < u1 else None
        ref, _ = integrate.quad(lambda t: float(comp.quantile(t)), u0, u1, points=pts, epsabs=1e-14,
                                epsrel=1e-13, limit=400)
        got = float(L.partial_mean_k(k, u0, u1, law=next(l for l in SYNTHETIC if l.name == name)))
        assert abs(got - ref) <= 1e-9, (u0, u1, got, ref)
    assert abs(float(comp.partial_mean(0., 1.)) - comp.mean) <= 1e-12
    assert abs(float(comp.partial_mean(0., .3) + comp.partial_mean(.3, 1.)) - comp.mean) <= 1e-12
    assert float(comp.partial_mean(.4, .4)) == 0.0


def test_mixture_cdf_uses_allocation_weights():
    law = SYN_C   # 97 rows: allocation weights differ from the declared masses
    p = np.asarray(L.allocate(law.masses, law.rows), dtype=float) / law.rows
    assert not np.allclose(p, law.masses)
    x = np.linspace(-6, 15, 501)
    ref = sum(p[k] * law.components[k].cdf(x) for k in range(law.K))
    assert np.max(np.abs(L.mixture_cdf(x, law=law) - ref)) <= 1e-15
    alt = sum(law.masses[k] * law.components[k].cdf(x) for k in range(law.K))
    assert np.max(np.abs(L.mixture_cdf(x, law=law, weights=law.masses) - alt)) <= 1e-15
    assert L.mixture_cdf(-1e9, law=law) == 0.0 and abs(float(L.mixture_cdf(1e9, law=law)) - 1) <= 1e-15
    assert np.all(np.diff(L.mixture_cdf(x, law=law)) >= 0)


# ------------------------------------------------------------------ sampler (declared data stream; no scoring)
def _spec_reference(n, seed):
    """Independent re-implementation of the SPEC-A 2.2 sampler text for the declared H1 law."""
    g = torch.Generator().manual_seed(seed)
    u = torch.rand(n, generator=g)
    v = torch.rand(n, generator=g)
    z = torch.randn(n, generator=g)
    u, v, z = u.numpy().astype(np.float64), v.numpy().astype(np.float64), z.numpy().astype(np.float64)
    x0 = -2 + .3 * z
    x1 = .2 + .8 * v
    x2 = 2.6 - .12 * np.sign(v - .5) * np.log(np.maximum(1 - 2 * np.abs(v - .5), 2.0 ** -24))
    x = np.where(u < .5, x0, np.where(u < .8, x1, x2))
    return x.astype(np.float32)[:, None], g


@pytest.mark.parametrize("n", [1, 7, 15, 16, 17, 257, 1000])
def test_sampler_draw_order_and_formulas(n):
    seed = 31 + n
    g = torch.Generator().manual_seed(seed)
    x = L.sample_line3(n, g)
    ref, g_ref = _spec_reference(n, seed)
    assert x.dtype == torch.float32 and tuple(x.shape) == (n, 1)
    assert x.numpy().tobytes() == ref.tobytes()
    assert torch.equal(g.get_state(), g_ref.get_state())   # consumed exactly rand(n), rand(n), randn(n)
    # the next draw continues from the same stream position
    assert torch.equal(torch.rand(3, generator=g), torch.rand(3, generator=g_ref))


def test_sampler_determinism_fixed_bytes():
    a = L.sample_line3(64, torch.Generator().manual_seed(20261215)).numpy().tobytes()
    b = L.sample_line3(64, torch.Generator().manual_seed(20261215)).numpy().tobytes()
    assert a == b
    assert hashlib.sha256(a).hexdigest() == "ade616c960b178d321652a1f122e0ef664c11ed9f6c02ab94f94440b6e6e4a76"  # torch 2.15.0 CPU, seed 20261215, n=64


def test_laplace_transform_matches_quantile_and_floor():
    comp = L.laplace(2.4, .15)
    v = torch.tensor([1e-6, .1, .25, .5, .75, .9, 1 - 2.0 ** -24], dtype=torch.float64)
    got = comp._transform(v, torch.zeros_like(v)).numpy()
    # the declared formula log(1 - 2|v - .5|) cancels near v = 0 (relative error ~1e-16/v), hence 1e-10
    assert np.max(np.abs(got - comp.quantile(v.numpy()))) <= 1e-10
    floor = comp._transform(torch.zeros(1, dtype=torch.float64), torch.zeros(1, dtype=torch.float64)).item()
    assert floor == pytest.approx(2.4 + .15 * math.log(2.0 ** -24), abs=1e-14)


def test_sampler_generic_law_distribution():
    law = SYN_B
    x = L.sample_line3(200_000, torch.Generator().manual_seed(7), law=law).numpy()[:, 0].astype(np.float64)
    ks = E.weighted_ks(x, np.full(len(x), 1 / len(x)), lambda t: L.mixture_cdf(t, law=law, weights=law.masses))
    assert ks < .006
    comp_ids = law.cell_index(x)
    frac = np.bincount(comp_ids, minlength=3) / len(x)
    assert np.max(np.abs(frac - np.asarray(law.masses))) < .006

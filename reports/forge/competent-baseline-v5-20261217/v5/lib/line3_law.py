"""H1 line3 law: closed forms, allocation and the declared training sampler (policy v3, step A, builder B1).

Binding: D1 (H1 `api-line3-shapes-exact` is the sole confirmation law; masses are scored against the finite
allocation 128/77/51, never against .5/.3/.2), D3 (the law is the only task delta on the ring8 host; this module
supplies its data sampler), ruling 3 (exact scoring of a finite served law needs exact law closed forms).
Spec: v3/SPEC-A.md section 2.2.

The law is a parameter object (`Line3Law`) so tests run on SYNTHETIC laws; `DECLARED` holds the H1 parameters.
Nothing here evaluates a gate. Importing this module computes no reference value.

Closed forms (float64, vectorised over numpy arrays):
  cdf_k / sf_k / pdf_k / quantile_k   per component k
  partial_mean_k(k, u0, u1)           = integral_{u0}^{u1} Q_k(u) du   (exact antiderivatives, no quadrature)
  mixture_cdf(x)                      = sum_k p_k F_k(x) with the ALLOCATION weights p_k = a_k / rows by default
Sampler: `sample_line3(n, generator)` ALWAYS draws u = rand(n), v = rand(n), g = randn(n) (float32, in that
order, from `generator`), selects the component from u against the cumulative DECLARED MIXTURE masses (.5, .8),
evaluates the declared formulas in float64 from those float32 draws and returns float32 (n, 1).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import special

try:  # imported as lib.line3_law (namespace package rooted at v3/)
    from . import common  # type: ignore
except ImportError:  # imported with v3/lib itself on sys.path
    import common  # type: ignore

KINDS = ("normal", "uniform", "laplace")
_SQRT2PI = math.sqrt(2 * math.pi)
LAPLACE_SAMPLER_FLOOR = 2.0 ** -24   # declared floor inside the Laplace inverse-CDF sampler (SPEC-A 2.2)
EDGE_MARGIN_MIN = 1e-6               # rows closer than this to a cell/core edge are on the float32 grid (R1-M1)


def allocate(masses, rows):
    """Integer row allocation by mass: floor(rows*m) then largest remainder, ties to the lower component index.

    Verbatim copy of P1-admission-v2/p1common.py:allocate (SPEC-A 3.1); tests compare it with the original.
    """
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


def _phi(z):
    z = np.asarray(z, dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore"):
        return np.exp(-0.5 * z * z) / _SQRT2PI


@dataclass(frozen=True)
class Component:
    """One 1-D component. normal(a=loc, b=sd); uniform(a=lo, b=hi); laplace(a=loc, b=scale)."""

    kind: str
    a: float
    b: float

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown component kind {self.kind!r}")
        if not (math.isfinite(self.a) and math.isfinite(self.b)):
            raise ValueError("component parameters must be finite")
        if self.kind == "uniform" and not self.b > self.a:
            raise ValueError("uniform needs lo < hi")
        if self.kind != "uniform" and not self.b > 0:
            raise ValueError("scale must be positive")

    # ---- moments
    @property
    def mean(self) -> float:
        return (self.a + self.b) / 2 if self.kind == "uniform" else float(self.a)

    @property
    def median(self) -> float:
        return self.mean

    @property
    def sd(self) -> float:
        if self.kind == "normal":
            return float(self.b)
        if self.kind == "uniform":
            return (self.b - self.a) / math.sqrt(12)
        return math.sqrt(2) * self.b

    @property
    def max_pdf(self) -> float:
        if self.kind == "normal":
            return 1 / (self.b * _SQRT2PI)
        if self.kind == "uniform":
            return 1 / (self.b - self.a)
        return 1 / (2 * self.b)

    # ---- distribution functions (float64)
    def cdf(self, x):
        x = np.asarray(x, dtype=np.float64)
        if self.kind == "normal":
            return special.ndtr((x - self.a) / self.b)
        if self.kind == "uniform":
            return np.clip((x - self.a) / (self.b - self.a), 0.0, 1.0)
        e = 0.5 * np.exp(-np.abs(x - self.a) / self.b)
        return np.where(x < self.a, e, 1.0 - e)

    def sf(self, x):
        x = np.asarray(x, dtype=np.float64)
        if self.kind == "normal":
            return special.ndtr((self.a - x) / self.b)
        if self.kind == "uniform":
            return np.clip((self.b - x) / (self.b - self.a), 0.0, 1.0)
        e = 0.5 * np.exp(-np.abs(x - self.a) / self.b)
        return np.where(x < self.a, 1.0 - e, e)

    def pdf(self, x):
        x = np.asarray(x, dtype=np.float64)
        if self.kind == "normal":
            return _phi((x - self.a) / self.b) / self.b
        if self.kind == "uniform":
            return np.where((x >= self.a) & (x <= self.b), 1.0 / (self.b - self.a), 0.0)
        return np.exp(-np.abs(x - self.a) / self.b) / (2 * self.b)

    def quantile(self, u):
        u = np.asarray(u, dtype=np.float64)
        if self.kind == "normal":
            return self.a + self.b * special.ndtri(u)
        if self.kind == "uniform":   # exact at both ends (a at u=0, b at u=1)
            return np.where(u < 0.5, self.a + (self.b - self.a) * u, self.b - (self.b - self.a) * (1.0 - u))
        lower = u < 0.5
        t = np.where(lower, 2.0 * u, 2.0 * (1.0 - u))
        with np.errstate(divide="ignore"):
            lt = np.log(t)
        return self.a + self.b * np.where(lower, lt, -lt)

    def isf(self, t):
        """Inverse survival function: x with sf(x) = t (tail-accurate upper quantiles)."""
        t = np.asarray(t, dtype=np.float64)
        if self.kind == "normal":
            return self.a - self.b * special.ndtri(t)
        if self.kind == "uniform":
            return np.where(t < 0.5, self.b - (self.b - self.a) * t, self.a + (self.b - self.a) * (1.0 - t))
        lower = t < 0.5
        s = np.where(lower, 2.0 * t, 2.0 * (1.0 - t))
        with np.errstate(divide="ignore"):
            ls = np.log(s)
        return self.a + self.b * np.where(lower, -ls, ls)

    def partial_mean(self, u0, u1):
        """integral_{u0}^{u1} Q(u) du for 0 <= u0, u1 <= 1 (closed form; signed, so u1 < u0 gives the negative)."""
        u0 = np.asarray(u0, dtype=np.float64)
        u1 = np.asarray(u1, dtype=np.float64)
        du = u1 - u0
        if self.kind == "normal":
            return self.a * du + self.b * (_phi(special.ndtri(u0)) - _phi(special.ndtri(u1)))
        if self.kind == "uniform":
            return self.a * du + (self.b - self.a) * du * (u1 + u0) / 2
        return self.a * du + self.b * (_laplace_j(u1) - _laplace_j(u0))

    def mass(self, lo, hi) -> float:
        """P(lo <= X <= hi) for scalars (continuous law), using the tail-accurate side."""
        lo, hi = float(lo), float(hi)
        if hi <= lo:
            return 0.0
        med = self.median
        if hi <= med:
            return float(self.cdf(hi) - self.cdf(lo))
        if lo >= med:
            return float(self.sf(lo) - self.sf(hi))
        return float(1.0 - self.cdf(lo) - self.sf(hi))

    # ---- declared sampler transform (torch float64 tensors v, g)
    def _transform(self, v, g):
        import torch

        if self.kind == "normal":
            return self.a + self.b * g
        if self.kind == "uniform":
            return self.a + (self.b - self.a) * v
        c = v - 0.5
        return self.a - self.b * torch.sign(c) * torch.log(torch.clamp(1.0 - 2.0 * torch.abs(c),
                                                                      min=LAPLACE_SAMPLER_FLOOR))

    def to_dict(self):
        return {"kind": self.kind, "a": float(self.a), "b": float(self.b)}


def _laplace_j(u):
    """Antiderivative of the standardised Laplace quantile (Q-a)/b; continuous at .5 (value -1/2)."""
    u = np.asarray(u, dtype=np.float64)
    r = 1.0 - u
    lower = special.xlogy(u, 2.0 * u) - u
    upper = special.xlogy(r, 2.0 * r) - r
    return np.where(u <= 0.5, lower, upper)


def normal(loc, sd) -> Component:
    return Component("normal", float(loc), float(sd))


def uniform(lo, hi) -> Component:
    return Component("uniform", float(lo), float(hi))


def laplace(loc, b) -> Component:
    return Component("laplace", float(loc), float(b))


@dataclass(frozen=True)
class Line3Law:
    """A 1-D K-component mixture with K cells and K closed cores.

    masses: declared mixture masses (sampler, oracle). Scoring uses the allocation p_k = allocate(masses, rows)/rows.
    boundaries: K-1 increasing cell boundaries; cell 0 = (-inf, b_0), cell k = [b_{k-1}, b_k), cell K-1 = [b_{K-2}, inf).
    cores: K closed intervals [lo_k, hi_k] (disjoint, increasing).
    """

    components: tuple
    masses: tuple
    boundaries: tuple
    cores: tuple
    rows: int = 256
    name: str = "synthetic"
    _alloc: tuple = field(default=(), init=False, repr=False, compare=False)

    def __post_init__(self):
        comps = tuple(self.components)
        if not comps or not all(isinstance(c, Component) or hasattr(c, "partial_mean") for c in comps):
            raise ValueError("components must be Component objects")
        K = len(comps)
        masses = tuple(float(m) for m in self.masses)
        bounds = tuple(float(b) for b in self.boundaries)
        cores = tuple((float(lo), float(hi)) for lo, hi in self.cores)
        if len(masses) != K or len(bounds) != K - 1 or len(cores) != K:
            raise ValueError("need K masses, K-1 boundaries and K cores")
        if any(not (m > 0 and math.isfinite(m)) for m in masses) or abs(math.fsum(masses) - 1) > 1e-12:
            raise ValueError("masses must be positive and sum to 1")
        if any(not math.isfinite(b) for b in bounds) or any(b1 <= b0 for b0, b1 in zip(bounds, bounds[1:])):
            raise ValueError("boundaries must be finite and strictly increasing")
        if any(not (lo <= hi) for lo, hi in cores) or any(c1[0] <= c0[1] for c0, c1 in zip(cores, cores[1:])):
            raise ValueError("cores must be ordered, disjoint closed intervals")
        if int(self.rows) != self.rows or self.rows < K:
            raise ValueError("rows must be an integer >= K")
        object.__setattr__(self, "components", comps)
        object.__setattr__(self, "masses", masses)
        object.__setattr__(self, "boundaries", bounds)
        object.__setattr__(self, "cores", cores)
        object.__setattr__(self, "rows", int(self.rows))
        alloc = tuple(int(a) for a in allocate(masses, self.rows))
        if min(alloc) < 1:
            raise ValueError("every component needs at least one allocated row")
        object.__setattr__(self, "_alloc", alloc)

    @property
    def K(self) -> int:
        return len(self.components)

    @property
    def alloc(self) -> tuple:
        """Integer allocation a_k (largest remainder, ties to the lower index)."""
        return self._alloc

    @property
    def p(self) -> np.ndarray:
        """Allocation weights p_k = a_k / rows (the D1 mass reference)."""
        return np.asarray(self._alloc, dtype=np.float64) / self.rows

    def sd(self, k) -> float:
        return self.components[k].sd

    def cell_bounds(self, k):
        lo = -math.inf if k == 0 else self.boundaries[k - 1]
        hi = math.inf if k == self.K - 1 else self.boundaries[k]
        return lo, hi

    def cell_index(self, x):
        """Cell of each x: searchsorted(boundaries, x, 'right'), so a boundary value belongs to the upper cell.

        Edge convention (fixer finding R1-M1): the comparison is in float64 against the float64 declared edges.
        Scored tables are float32 (score_table casts), so a row that NOMINALLY sits on an edge is the float32 value
        nearest to it and may fall on either side: float32(-0.3) = -0.30000001 lies in c0, not the upper cell. The
        convention is exact for the stored float32 values; use edge_margin() to see how close a table comes."""
        return np.searchsorted(np.asarray(self.boundaries, dtype=np.float64), np.asarray(x, dtype=np.float64),
                               side="right")

    def in_core(self, x):
        """Closed cores [lo, hi], compared in float64 (same float32 caveat as cell_index: float32(-3.2) =
        -3.2000000477 is outside a core whose lower end is -3.2, while float32(3.32) = 3.3199999 is inside)."""
        x = np.asarray(x, dtype=np.float64)
        out = np.zeros(x.shape, dtype=bool)
        for lo, hi in self.cores:
            out |= (x >= lo) & (x <= hi)
        return out

    def edges(self):
        """Every cell boundary and core endpoint (float64, sorted)."""
        return sorted({float(b) for b in self.boundaries} | {float(v) for c in self.cores for v in c})

    def edge_margin(self, x):
        """(margin, edge): the smallest |x - edge| in float64 over the finite x and every edge, and that edge
        ((inf, None) if no finite x). A margin below EDGE_MARGIN_MIN means a row sits within float32 rounding of an
        edge, where its side is decided by the float32 value (fixer finding R1-M1; a step-B/C check on the declared
        witness/defect tables, never run on them in step A)."""
        x = np.asarray(x, dtype=np.float64).reshape(-1)
        x = x[np.isfinite(x)]
        if not len(x):
            return math.inf, None
        e = np.asarray(self.edges(), dtype=np.float64)
        d = np.abs(x[:, None] - e[None, :])
        i, j = np.unravel_index(int(np.argmin(d)), d.shape)
        return float(d[i, j]), float(e[j])

    def to_dict(self):
        return {"family": "line3", "name": self.name, "components": [c.to_dict() for c in self.components],
                "masses": list(self.masses), "allocation": list(self.alloc), "rows": self.rows,
                "boundaries": list(self.boundaries), "cores": [list(c) for c in self.cores],
                "cells": "c0=(-inf,b0), ck=[b_{k-1},b_k), c_last=[b_last,inf)",
                "sampler": "u=rand(n), v=rand(n), g=randn(n) float32; component by u vs cumsum(masses); "
                           "normal a+b*g, uniform a+(b-a)*v, laplace a-b*sign(v-.5)*log(max(1-2|v-.5|,2**-24)); "
                           "float64 arithmetic, float32 output (n,1)"}

    def sha256(self) -> str:
        return common.json_sha256(self.to_dict())


# H1 `api-line3-shapes-exact` (D1, SPEC-A 2.2). Parameters only: nothing is evaluated at import.
DECLARED = Line3Law(
    components=(normal(-2.00, 0.30), uniform(0.20, 1.00), laplace(2.60, 0.12)),
    masses=(0.50, 0.30, 0.20),
    boundaries=(-0.30, 1.46),
    cores=((-3.20, -0.80), (0.18, 1.02), (1.88, 3.32)),
    rows=common.ROWS,
    name=common.ID_H1,
)


# ---------------------------------------------------------------- module-level closed forms (SPEC-A names)
def cdf_k(k, x, *, law=DECLARED):
    return law.components[k].cdf(x)


def sf_k(k, x, *, law=DECLARED):
    return law.components[k].sf(x)


def pdf_k(k, x, *, law=DECLARED):
    return law.components[k].pdf(x)


def quantile_k(k, u, *, law=DECLARED):
    return law.components[k].quantile(u)


def partial_mean_k(k, u0, u1, *, law=DECLARED):
    """integral_{u0}^{u1} Q_k(u) du (closed form)."""
    return law.components[k].partial_mean(u0, u1)


def mixture_cdf(x, *, law=DECLARED, weights=None):
    """sum_k p_k F_k(x); weights default to the allocation p_k = a_k/rows (D1), not the declared masses."""
    w = law.p if weights is None else np.asarray(weights, dtype=np.float64)
    x = np.asarray(x, dtype=np.float64)
    out = np.zeros(x.shape, dtype=np.float64)
    for k, comp in enumerate(law.components):
        out = out + w[k] * comp.cdf(x)
    return out


def sample_line3(n, generator, *, law=DECLARED):
    """Declared training sampler: FloatTensor (n, 1). Consumes exactly rand(n), rand(n), randn(n) from `generator`.

    Component 0 if u < c_0, k if c_{k-1} <= u < c_k, else K-1, where c = cumsum(law.masses) (H1: .5, .8).
    Values: normal a + b g; uniform a + (b - a) v; laplace a - b sign(v - .5) log(max(1 - 2|v - .5|, 2**-24)).
    Arithmetic in float64 from the float32 draws; output cast to float32. Not tuned (SPEC-A 2.2).
    """
    import torch

    n = int(n)
    device = generator.device
    u = torch.rand(n, generator=generator, dtype=torch.float32, device=device)
    v = torch.rand(n, generator=generator, dtype=torch.float32, device=device)
    g = torch.randn(n, generator=generator, dtype=torch.float32, device=device)
    u64, v64, g64 = u.double(), v.double(), g.double()
    cum = np.cumsum(np.asarray(law.masses, dtype=np.float64))
    comp = torch.zeros(n, dtype=torch.long, device=device)
    for c in cum[:-1]:
        comp += (u64 >= float(c)).long()
    x = torch.zeros(n, dtype=torch.float64, device=device)
    for k, component in enumerate(law.components):
        x = torch.where(comp == k, component._transform(v64, g64), x)
    return x.to(torch.float32).unsqueeze(1)

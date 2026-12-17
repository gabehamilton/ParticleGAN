"""P1 (policy v2 admission, references only) shared definitions.

REVISION-2 section 2, applied through the unmodified host scorer path B2 used (api_vectors.score_case via b2common), with the
host's shared-seed sustained law (one eval draw reused at all 5 terminal checks, so a static reference's sustained pass equals
its single-check pass: one check per replicate).

Seeds (fresh, disjoint from every earlier block: E1 int 10000+/50000+, B2 [s,1..3] 40000-53999, V-dev 60000-60999,
VF2 [s,11..13] 70000-76999): replicate seed s feeds default_rng([s,1]) = eval draw (shared by every reference of the same
replicate: paired), default_rng([s,2]) = atom table redraw, default_rng([s,3]) = extra (jitter).
  gap-rule threshold estimation: s = 80000 .. 87999 (8000 replicates)
  admission measurement:         s = 90000 .. 90000+n-1 (n >= 4000 per reference, raised until every CP half-width <= .01;
                                 capped at 10000 so the block stays inside 90000..99999)
No training of any kind.
"""
from __future__ import annotations
import math, os, sys
from copy import deepcopy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
sys.path.insert(0, OUT + "/B2-identities")
import b2common as bc  # noqa: E402  (unmodified B2 harness: host cases, E1 generators, holdout law, streams, CP)

E1 = bc.E1
N = bc.N
T_BASE, A_BASE = 80000, 90000
T_REPS = 8000
A_MIN, A_MAX = 4000, 10000
ALPHA = .05
HALF_WIDTH = .01
DEFECT_Q = .10            # REVISION-2: U = the defect's quantile at .10 (pass side)
streams = bc.streams


# ------------------------------------------------------------------ constructive witness (quantile-stratified table)
GOLDEN = math.pi * (3 - math.sqrt(5))


def stratified_unit(k):
    """k-point quantile-stratified standard 2-D normal table (E1 / calibration/witness.py construction): radius at the
    chi2(2) quantile midpoints sqrt(-2 ln(1-(i+.5)/k)), angle i * golden angle."""
    i = np.arange(k)
    r = np.sqrt(-2 * np.log(1 - (i + .5) / k))
    th = i * GOLDEN
    return np.stack([r * np.cos(th), r * np.sin(th)], 1)


def allocate(masses, rows):
    """Integer row allocation by mass: floor(rows*m) then largest remainder, ties to the lower component index."""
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
    """Witness: per component k, n_k = allocate(masses)[k] rows; atoms = mean_k + L_k s_i, L_k = cholesky(cov_k),
    s_i = stratified_unit(n_k)[i]. Mode-major order."""
    means, covs = np.asarray(means, dtype=np.float64), np.asarray(covs, dtype=np.float64)
    out = []
    for k, n_k in enumerate(allocate(masses, rows)):
        L = np.linalg.cholesky(covs[k])
        out.append(means[k] + stratified_unit(int(n_k)) @ L.T)
    return np.concatenate(out)


def stratified_1d_check():
    """Control: the general construction reproduces E1's R1_ATOMS (ring8 witness) for 8 equal modes, 32 rows each."""
    cov = np.eye(2) * E1.SIG ** 2
    t = stratified_table(E1.C, [cov] * 8, [1 / 8] * 8, 256)
    return float(np.abs(t - E1.R1_ATOMS).max())


def serve(atoms, ev):
    return E1.serve(atoms, ev)


# ------------------------------------------------------------------ ring8
RING_SIG = E1.SIG
RING_COV = np.eye(2) * RING_SIG ** 2


def ring_witness():
    """Declared == E1 R1_ATOMS (same construction; the general stratified_table differs by <= 2.3e-15 from matmul
    rounding, recorded as a control). The E1 bytes are used so the stray defects (E1 moved_atoms) sit on the witness."""
    return E1.R1_ATOMS.copy()


def ring_refs():
    S, orc = RING_SIG, E1.oracle_ring
    W = ring_witness()
    R = {"oracle": lambda s: orc(streams(s)[0]),
         "witness": lambda s: serve(W, streams(s)[0])}
    # display bands
    for j in (.1, .2):
        R[f"band_witness_jit{j:g}"] = (lambda j: lambda s: (lambda ev, _, ex: serve(W, ev) + j * S * ex.standard_normal((N, 2)))(*streams(s)))(j)
    for n in (256, 2048, 4096):
        R[f"band_iid{n}"] = (lambda n: lambda s: (lambda ev, at, _: serve(orc(at, n), ev))(*streams(s)))(n)
    # declared defects (REVISION-2 list), primary forms
    R["d_collapse7"] = lambda s: orc(streams(s)[0], modes=range(7))
    R["d_deltas8"] = lambda s: E1.C[streams(s)[0].integers(0, 8, N)]
    R["d_gauss_mm"] = lambda s: streams(s)[0].standard_normal((N, 2)) * math.sqrt(4.5 + S ** 2)
    R["d_tv0.1"] = lambda s: orc(streams(s)[0], masses=E1.mass_vec(.1))
    for w in (.9, 1.1, .75, 1.33):
        R[f"d_width{w:g}"] = (lambda w: lambda s: orc(streams(s)[0], sigma=S * w))(w)
    for name, (k, where) in {"d_stray1_5sig": (1, "5"), "d_stray4_10sig": (4, "10"), "d_stray1_arc": (1, "arc")}.items():
        at = E1.moved_atoms(k, where)          # witness table with k atoms moved (E1 construction)
        R[name] = (lambda at: lambda s: serve(at, streams(s)[0]))(at)
    # witness-form sensitivity (not binding): the stratified 256-row table of the defective law
    for w in (.9, 1.1):
        tw = stratified_table(E1.C, [RING_COV * w ** 2] * 8, [1 / 8] * 8, 256)
        R[f"s_wf_width{w:g}"] = (lambda tw: lambda s: serve(tw, streams(s)[0]))(tw)
    ttv = stratified_table(E1.C, [RING_COV] * 8, E1.mass_vec(.1), 256)
    R["s_wf_tv0.1"] = lambda s: serve(ttv, streams(s)[0])
    return R


# ------------------------------------------------------------------ gaussian1d (continuous served law: witness = oracle)
def g1d_refs():
    mu, sd = 2., .5
    R = {"oracle": lambda s: mu + sd * streams(s)[0].standard_normal((N, 1))}
    R["witness"] = R["oracle"]
    R["band_iid256_jit.025"] = lambda s: (lambda ev, at, ex: serve(mu + sd * at.standard_normal((256, 1)), ev)
                                          + .025 * ex.standard_normal((N, 1)))(*streams(s))
    for d in (.1, .2):
        R[f"d_meanshift{d:g}"] = (lambda d: lambda s: mu + d * sd + sd * streams(s)[0].standard_normal((N, 1)))(d)
    for f in (.9, 1.1):
        R[f"d_std{f:g}"] = (lambda f: lambda s: mu + f * sd * streams(s)[0].standard_normal((N, 1)))(f)
    return R


# ------------------------------------------------------------------ gaussian2d (20000 pure atoms)
G2D_MU, G2D_SD = np.array([1., 1.]), .2


def g2d_witness():
    return stratified_table([G2D_MU], [np.eye(2) * G2D_SD ** 2], [1.], 20000)


def g2d_refs():
    mu, sd = G2D_MU, G2D_SD
    u = np.array([1., 1.]) / math.sqrt(2)
    W = g2d_witness()
    return {"oracle": lambda s: mu + sd * streams(s)[0].standard_normal((N, 2)),
            "witness": lambda s: serve(W, streams(s)[0]),
            "band_iid20000": lambda s: (lambda ev, at, _: serve(mu + sd * at.standard_normal((20000, 2)), ev))(*streams(s)),
            "d_meanshift0.2": lambda s: mu + .2 * sd * u + sd * streams(s)[0].standard_normal((N, 2)),
            "d_width0.9": lambda s: mu + .9 * sd * streams(s)[0].standard_normal((N, 2)),
            "d_width1.1": lambda s: mu + 1.1 * sd * streams(s)[0].standard_normal((N, 2))}


# ------------------------------------------------------------------ mix5 holdout (B2 law and host, 256 rows)
HOLD_M, HOLD_C, HOLD_W = (np.asarray(bc.HOLD_LAW[k], dtype=np.float64) for k in ("means", "covariances", "masses"))


def hold_witness():
    return stratified_table(HOLD_M, HOLD_C, HOLD_W, 256)


def hold_refs():
    m, c, w = HOLD_M, HOLD_C, HOLD_W
    W = hold_witness()
    repo_w = bc.hold_strat_atoms()                      # B2's witness (repo finite_cloud_witness), display only
    R = {"oracle": lambda s: bc.mix_sample(streams(s)[0], N, m, c, w),
         "witness": lambda s: serve(W, streams(s)[0]),
         "band_iid256": lambda s: (lambda ev, at, _: serve(bc.mix_sample(at, 256, m, c, w), ev))(*streams(s)),
         "band_repo_witness256": lambda s: serve(repo_w, streams(s)[0])}
    laws = bc.hold_defect_laws()                        # B2: collapse4, gauss_mm, tv0.1, width0.75, width1.33, isotropic
    laws["width0.9"] = (m, c * .9 ** 2, w)
    laws["width1.1"] = (m, c * 1.1 ** 2, w)
    for name, law in laws.items():
        R["d_" + name] = (lambda law: lambda s: bc.mix_sample(streams(s)[0], N, *law))(law)
    R["d_deltas5"] = lambda s: m[streams(s)[0].choice(5, N, p=w)]
    moved = bc.hold_move4(W)                            # B2's stray rule applied to the declared witness
    R["d_stray4_10sig"] = lambda s: serve(moved, streams(s)[0])
    for f in (.9, 1.1):
        tw = stratified_table(m, c * f ** 2, w, 256)
        R[f"s_wf_width{f:g}"] = (lambda tw: lambda s: serve(tw, streams(s)[0]))(tw)
    ttv = stratified_table(m, c, laws["tv0.1"][2], 256)
    R["s_wf_tv0.1"] = lambda s: serve(ttv, streams(s)[0])
    return R


def hold_case_v2(case_id, thresholds):
    """B2's proposed _case entry with a different id/thresholds (law, host, rows, budget unchanged)."""
    c = bc.hold_case(thresholds)
    c = deepcopy(c)
    c["id"] = case_id
    return c


TASKS = {
    "ring8": dict(case=bc.ring_case, refs=ring_refs, keys=bc.TASKS["ring8"]["keys"]),
    "gaussian1d": dict(case=bc.g1d_case, refs=g1d_refs, keys=bc.TASKS["gaussian1d"]["keys"]),
    "gaussian2d": dict(case=bc.g2d_case, refs=g2d_refs, keys=bc.TASKS["gaussian2d"]["keys"]),
    "holdout": dict(case=bc.hold_case, refs=hold_refs, keys=bc.TASKS["holdout"]["keys"]),
}

# ------------------------------------------------------------------ gates
ORIG = {
    "ring8": [["modes", "==", 8], ["hq", ">=", .90], ["mass_tv", "<=", .075], ["min_cov_eigen", ">=", .5],
              ["max_cov_eigen", "<=", 1.5], ["max_radial_ks", "<=", .10]],
    "gaussian1d": [["mean_error_sigma", "<=", .2], ["std_ratio", ">=", .8], ["std_ratio", "<=", 1.2], ["cdf_ks", "<=", .05]],
    "gaussian2d": [["mean_error_sigma", "<=", .10], ["min_cov_eigen", ">=", .85], ["max_cov_eigen", "<=", 1.15],
                   ["radial_ks", "<=", .075], ["max_projection_ks", "<=", .06]],
    # mix5 "original" = B2's gates for api-mix5-aniso-unequal-cal256 (holdout-card.json)
    "holdout": [["sw1_normalized", "<=", .108], ["mass_tv", "<=", .1065], ["hq", ">=", .9682],
                ["resolved_core_covariance_error", "<=", .3443], ["resolved_core_min_eigen_ratio", ">=", .3583],
                ["resolved_max_component_spill", "<=", .08784], ["min_mass_ratio", ">=", .5989],
                ["projection_ks", "<=", .1282]],
}
VALIDITY = {"ring8": [["sample_count", ">=", 4096]],
            "gaussian1d": [["sample_count", ">=", 4096], ["finite_fraction", "==", 1.0]],
            "gaussian2d": [["sample_count", ">=", 1024]],
            "holdout": [["sample_count", ">=", 4096]]}


def gkey(metric, op):
    return f"{metric}{op}"


# Declared catch map (REVISION-2: "each defect that gate is declared to catch"). Fixed in DECLARATION.json before any
# 80000+/90000+ draw. Gates without a declared defect keep the identity's original threshold.
CATCH = {
    "ring8": {"modes==": ["d_collapse7"], "hq>=": ["d_gauss_mm"], "mass_tv<=": ["d_tv0.1"],
              "min_cov_eigen>=": ["d_deltas8", "d_width0.75"],
              "max_cov_eigen<=": ["d_width1.33", "d_stray1_5sig", "d_stray4_10sig", "d_stray1_arc"],
              "max_radial_ks<=": ["d_width0.9", "d_width1.1"]},
    "gaussian1d": {"mean_error_sigma<=": ["d_meanshift0.1", "d_meanshift0.2"], "std_ratio>=": ["d_std0.9"],
                   "std_ratio<=": ["d_std1.1"], "cdf_ks<=": []},
    "gaussian2d": {"mean_error_sigma<=": ["d_meanshift0.2"], "min_cov_eigen>=": ["d_width0.9"],
                   "max_cov_eigen<=": ["d_width1.1"], "radial_ks<=": [], "max_projection_ks<=": []},
    "holdout": {"min_mass_ratio>=": ["d_collapse4"], "resolved_core_min_eigen_ratio>=": ["d_deltas5", "d_width0.75"],
                "hq>=": ["d_gauss_mm"], "mass_tv<=": ["d_tv0.1"],
                "resolved_core_covariance_error<=": ["d_isotropic", "d_width0.9", "d_width1.1"],
                "resolved_max_component_spill<=": ["d_width1.33", "d_stray4_10sig"],
                "sw1_normalized<=": [], "projection_ks<=": []},
}
DEFECTS = {t: sorted({d for v in CATCH[t].values() for d in v}) for t in CATCH}
QGATES = {t: [g for g in ORIG[t] if g[1] != "=="] for t in ORIG}      # quantile gates; G = len
G = {t: len(QGATES[t]) for t in QGATES}


def refs_for(task, phase):
    names = list(TASKS[task]["refs"]().keys())
    if phase == "T":
        return [r for r in names if r in ("oracle", "witness") or r.startswith("d_")]
    return names


# ------------------------------------------------------------------ evaluation helpers
gate_pass, joint_pass, exceedance = bc.gate_pass, bc.joint_pass, bc.exceedance


def cp(k, n, a=ALPHA):
    lo, hi = bc.clopper_pearson(k, n, a)
    return lo, hi


def sig_round(x, digits=4):
    if x == 0 or not math.isfinite(x):
        return float(x)
    return float(f"{x:.{digits}g}")

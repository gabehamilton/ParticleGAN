"""Reference served-law generators for E1. gen(rep) -> (4096, d) array. Eval seed = 10000+rep (shared across references
for paired comparison); per-replicate atom redraws use seed 50000+rep; jitter uses a separate stream."""
import math, sys
import numpy as np
sys.path.insert(0, "/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/lib")
from rankmetrics import make_task, N_SERVED

SIG = .07
ring = make_task("ring8"); C = ring.centers


def _eval_rng(rep): return np.random.default_rng(10000 + rep)
def _atom_rng(rep): return np.random.default_rng(50000 + rep)
def _jit_rng(rep): return np.random.default_rng([10000 + rep, 7])


def oracle_ring(rng, n=N_SERVED, sigma=SIG, masses=None, modes=range(8)):
    modes = np.array(list(modes))
    ids = rng.choice(modes, n, p=masses) if masses is not None else modes[rng.integers(0, len(modes), n)]
    return C[ids] + sigma * rng.standard_normal((n, 2))


def stratified_atoms(k=32):
    r = np.sqrt(-2 * np.log(1 - (np.arange(k) + .5) / k)); th = np.arange(k) * math.pi * (3 - math.sqrt(5))
    s = np.stack([r * np.cos(th), r * np.sin(th)], 1) * SIG        # same recipe as calibration/witness.py
    return np.concatenate([C[i] + s for i in range(8)])            # (256,2), 32 atoms per mode, mode-major


R1_ATOMS = stratified_atoms()


def serve(atoms, rng, n=N_SERVED):
    return atoms[rng.integers(0, len(atoms), n)]


def moved_atoms(n_moved, where):
    a = R1_ATOMS.copy()
    for i in range(n_moved):
        m = i % 8; idx = m * 32 + 16 + i // 8                 # mid-radius atom of mode m (mode round-robin)
        u = C[m] / np.linalg.norm(C[m])
        if where == "arc":
            ang = (m + .5) * 2 * math.pi / 8; a[idx] = 3 * np.array([math.cos(ang), math.sin(ang)])
        else:
            a[idx] = C[m] + float(where) * SIG * u
    return a


def mass_vec(t):
    d = np.r_[np.full(4, t / 4), np.full(4, -t / 4)]
    return 1 / 8 + d


def ring_refs():
    R = {}
    R["R0_oracle"] = lambda rep: oracle_ring(_eval_rng(rep))
    R["R1_strat256"] = lambda rep: serve(R1_ATOMS, _eval_rng(rep))
    for n in (256, 2048, 4096):
        R[f"R2_iid{n}"] = (lambda n: lambda rep: serve(oracle_ring(_atom_rng(rep), n), _eval_rng(rep)))(n)
    for j in (.05, .1, .2, .5):
        R[f"R3_jit{j:g}"] = (lambda j: lambda rep: (lambda p: p + j * SIG * _jit_rng(rep).standard_normal(p.shape))(serve(R1_ATOMS, _eval_rng(rep))))(j)
    for k in (1, 4, 16):
        for w in ("5", "10", "arc"):
            at = moved_atoms(k, w)
            R[f"R4_{k}atoms_{w}{'sig' if w != 'arc' else ''}"] = (lambda at: lambda rep: serve(at, _eval_rng(rep)))(at)
    for s in (.8, .9, 1.1, 1.25):
        R[f"R5_sigma{s:g}"] = (lambda s: lambda rep: oracle_ring(_eval_rng(rep), sigma=SIG * s))(s)
    for t in (.025, .05, .1):
        R[f"R6_tv{t:g}"] = (lambda t: lambda rep: oracle_ring(_eval_rng(rep), masses=mass_vec(t)))(t)
    R["R7_deltas8"] = lambda rep: C[_eval_rng(rep).integers(0, 8, N_SERVED)]
    R["R7_collapse7"] = lambda rep: oracle_ring(_eval_rng(rep), modes=range(7))
    R["R7_gauss_moment_matched"] = lambda rep: _eval_rng(rep).standard_normal((N_SERVED, 2)) * math.sqrt(4.5 + SIG ** 2)
    return R


def g1d_refs():
    t = make_task("gaussian1d"); mu, sd = t.centers[0, 0], t.sigma
    n_rows = t.spec["particles"]
    R = {"G0_oracle": lambda rep: mu + sd * _eval_rng(rep).standard_normal((N_SERVED, 1))}
    for d in (.05, .1, .2):
        R[f"G_meanshift{d:g}"] = (lambda d: lambda rep: mu + d * sd + sd * _eval_rng(rep).standard_normal((N_SERVED, 1)))(d)
    for s in (.9, .95, 1.05, 1.1):
        R[f"G_std{s:g}"] = (lambda s: lambda rep: mu + s * sd * _eval_rng(rep).standard_normal((N_SERVED, 1)))(s)
    R[f"G_iid{n_rows}atoms"] = lambda rep: serve(mu + sd * _atom_rng(rep).standard_normal((n_rows, 1)), _eval_rng(rep))
    R[f"G_iid{n_rows}atoms_jit.025"] = lambda rep: serve(mu + sd * _atom_rng(rep).standard_normal((n_rows, 1)), _eval_rng(rep)) + .025 * _jit_rng(rep).standard_normal((N_SERVED, 1))
    return R, n_rows


def g2d_refs():
    mu = np.array([1., 1.]); sd = .2
    R = {"H0_oracle": lambda rep: mu + sd * _eval_rng(rep).standard_normal((N_SERVED, 2)),
         "H_iid20000atoms": lambda rep: serve(mu + sd * _atom_rng(rep).standard_normal((20000, 2)), _eval_rng(rep))}
    for s in (.9, 1.1):
        R[f"H_width{s:g}"] = (lambda s: lambda rep: mu + s * sd * _eval_rng(rep).standard_normal((N_SERVED, 2)))(s)
    return R


def all_refs():
    g1, _ = g1d_refs()
    return {"ring8": ring_refs(), "gaussian1d": g1, "gaussian2d": g2d_refs()}

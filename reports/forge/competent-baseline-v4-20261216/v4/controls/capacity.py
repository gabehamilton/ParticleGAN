"""Stationary capacity controls (diagnostic cohort only; never a candidate cell, never evidence of learned quality).

Question: can the host's generator class place the canonical witness table of an exact identity? No candidate
trainer, no recipe, no data sampler. Declared procedure (step-B cards, `capacity_control` / `attainability_diagnostic`):

    G = master SimpleMLPGenerator(4, 96, 3, out_dim), public init.deterministic_orthogonal_(G, seed=0)
    z = 0.5 * randn(256, 4, generator=manual_seed(0)), float32, frozen
    assignment (fixed, monotone): out_dim 1 -> rows sorted by z[:,0] take the witness values sorted ascending;
                                  out_dim 2 -> rows sorted by atan2(z[:,1], z[:,0]) take the witness rows sorted by
                                  atan2(y, x) (stable sorts)
    Adam(lr=1e-3) with CosineAnnealingLR(T_max=20000, eta_min=0), full-batch MSE, 20000 steps, float32, CPU, 1 thread
    PASS iff the fitted table G(z), scored by exact_eval.score_table, passes the frozen joint gate of the identity.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True
V3 = Path(__file__).resolve().parents[1]   # the v4 harness root
for _p in (V3, V3 / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib import common  # noqa: E402

common.ensure_master_on_path()
import numpy as np  # noqa: E402
import torch  # noqa: E402

import exact_eval  # noqa: E402
import gap_v3  # noqa: E402
import h1_host  # noqa: E402  (exposes master SimpleMLPGenerator and particlegan.init, imported as the H1 host does)

DECLARED = dict(z_dim=4, hidden_dim=96, n_hidden=3, init_seed=0, latent_seed=0, latent_std=0.5, lr=1e-3,
                steps=20000, schedule="CosineAnnealingLR(T_max=steps, eta_min=0)")


def _assign(z, w):
    """Fixed monotone assignment of witness rows to latent rows (see module docstring)."""
    n, d = w.shape
    if d == 1:
        zo = torch.argsort(z[:, 0], stable=True).numpy()
        wo = np.argsort(w[:, 0], kind="stable")
    elif d == 2:
        zo = torch.argsort(torch.atan2(z[:, 1], z[:, 0]), stable=True).numpy()
        wo = np.argsort(np.arctan2(w[:, 1], w[:, 0]), kind="stable")
    else:
        raise ValueError(f"no declared assignment for out_dim {d}")
    target = np.empty_like(w)
    target[zo] = w[wo]
    return torch.from_numpy(np.ascontiguousarray(target, dtype=np.float32))


def fit(witness, *, steps=DECLARED["steps"], log=None, tag="capacity"):
    """Fit G to the fixed assignment of the witness; returns (fitted float32 table (n, d), record)."""
    torch.set_num_threads(1)
    w = np.asarray(witness, dtype=np.float32)
    w = w.reshape(len(w), -1)
    n, d = w.shape
    G = h1_host.SimpleMLPGenerator(DECLARED["z_dim"], DECLARED["hidden_dim"], DECLARED["n_hidden"], d)
    h1_host.init.deterministic_orthogonal_(G, seed=DECLARED["init_seed"])
    z = DECLARED["latent_std"] * torch.randn(n, DECLARED["z_dim"],
                                             generator=torch.Generator().manual_seed(DECLARED["latent_seed"]))
    target = _assign(z, w)
    opt = torch.optim.Adam(G.parameters(), lr=DECLARED["lr"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps, eta_min=0.0)
    trace = []
    for step in range(1, steps + 1):
        opt.zero_grad(set_to_none=True)
        loss = torch.mean((G(z) - target) ** 2)
        loss.backward()
        opt.step()
        sched.step()
        if step in (1, 10, 100, 1000) or step % 2000 == 0:
            trace.append([step, float(loss.detach())])
            if log:
                log(f"{tag}_fit", step=step, mse=float(loss.detach()))
    with torch.no_grad():
        fitted = np.ascontiguousarray(G(z).detach().cpu().numpy().astype(np.float32))
    rec = dict(declared=dict(DECLARED, out_dim=d), steps=steps, loss_trace=trace,
               max_abs_error=float(np.max(np.abs(fitted - target.numpy()))),
               target_sha256=common.table_sha256(target.numpy()))
    return fitted, rec


def run(identity, card, witness, *, log=None, tag="capacity", scorer=None, steps=DECLARED["steps"]):
    """The control on a card whose thresholds are frozen (step C). Returns (record with `passed`, fitted table).
    Fixer (B-1 review): the card is checked BEFORE any fit or score: null/malformed thresholds (gap_v3.frozen) or a
    card of another identity raise gap_v3.CardError, so a non-frozen card never gets a table scored against a law.
    v4: ``scorer`` is the identity's provenance-guarded table scorer (default exact_eval.score_table; the proxy passes
    proxy_law.score_table). ``steps`` other than the declared 20000 is for tests only and is recorded."""
    gap_v3.frozen(card)
    if card.get("id") != identity:
        raise gap_v3.CardError(f"capacity.run: card id {card.get('id')!r} != identity {identity!r}")
    fitted, rec = fit(witness, log=log, tag=tag, steps=steps)
    sha = common.table_sha256(fitted)
    metrics = (scorer or exact_eval.score_table)(identity, fitted, sha)
    jg = gap_v3.joint_gate(card, metrics)
    rec.update(identity=identity, passed=bool(jg["passed"]), failed=jg["failed"], fitted_table_sha256=sha,
               gate_values={gap_v3.gate_key(g): metrics.get(g["metric"]) for g in card["gates"]},
               structural_values={s["label"]: metrics.get(s["metric"]) for s in gap_v3.structural_entries(card)},
               valid=metrics.get("valid"))
    return rec, fitted

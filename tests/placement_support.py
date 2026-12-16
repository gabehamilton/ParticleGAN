"""Shared hosts, data and digests for the placement tests; also the flag-off fixture generator.

``python tests/placement_support.py OUT.json COMMIT`` with ``PYTHONPATH`` set to a ParticleGAN
checkout writes, for every preset of the v3 38-candidate set, ``get_recipe(name).to_dict()``
and sha256 digests of the trainer state and per-update results after ``UPDATES`` updates on
a 2-D ParticlePrior host and a 1-D MoGParticlePrior host (or the exact construction/step
error). The frozen fixture ``fixtures/placement/flag_off_0181.json`` was written once from
the master 0.18.1 checkout (03ab6ad13); ``test_placement_preset.py`` recomputes it here.

The synthetic laws below are test fixtures only (a ring of Gaussians, a 1-D Gaussian and a
1-D exponential); no gate is scored on them and nothing is tuned on them.
"""
import hashlib
import json
import math
import sys

import torch

CANDIDATES = (
    "atlas", "axiom", "axiom_v6", "axiom_v7", "bcap", "bcap_adam", "bispf", "bispf_optimized", "cond_fiber",
    "e22", "e22_routed", "empf", "halloween", "k3p", "ka2", "minimal", "rgdt", "rhbi", "rhbi_optimized",
    "t1_coupling", "t1_prior", "t2_secant", "t4_arch", "t4_nash", "t4_nash_v3", "unified", "unified_v11",
    "unified_v12", "unified_v13", "unified_v14", "unified_v15", "unified_v16", "unified_v17", "unified_v18",
    "unified_v19", "unified_v20", "unified_v4", "wfr_core",
)
UPDATES = 12
HOSTS = ("particle2d", "mog1d")
PRESET = "t4_nash_v3_placement"


def digest(value):
    """Canonical sha256 of nested dict/list/tensor/scalar values (tensor bytes, dtype and shape)."""
    h = hashlib.sha256()

    def walk(x):
        if isinstance(x, dict):
            h.update(b"{%d" % len(x))
            for key in sorted(x, key=repr):
                h.update(repr(key).encode())
                walk(x[key])
        elif isinstance(x, (list, tuple)):
            h.update(b"[%d" % len(x))
            for item in x:
                walk(item)
        elif isinstance(x, torch.Tensor):
            t = x.detach().cpu().contiguous()
            h.update(f"T{t.dtype}{tuple(t.shape)}".encode())
            if t.numel():
                h.update(t.reshape(-1).view(torch.uint8).numpy().tobytes())
        elif isinstance(x, torch.Generator):
            walk(x.get_state())
        else:
            h.update(repr(x).encode())

    walk(value)
    return h.hexdigest()


def build(name, host, *, rows=64, batch=32, total_steps=40, **overrides):
    """GANTrainer on a small host: particle2d (ParticlePrior z_dim 4 -> R^2), mog1d (MoG z_dim 2,
    kernel .025 -> R), line1d (zero-sigma ParticlePrior z_dim 4 -> R)."""
    from benchmarks.locked_shared.mlp import SimpleMLPDiscriminator, SimpleMLPGenerator
    from particlegan import GANTrainer, get_recipe
    from particlegan.init import deterministic_orthogonal_

    mog = host == "mog1d"
    z_dim = 2 if mog else 4
    options = dict(num_particles=rows, z_dim=z_dim, batch_size=batch)
    if get_recipe(name).continuous_policy is None:  # as the toy hosts do: continuous policies own their clock
        options["total_steps"] = total_steps
    if mog:
        options.update(prior_kind="mog", sigma_rel=0, standardize=False)
    recipe = get_recipe(name, **options, **overrides)
    out = 2 if host == "particle2d" else 1
    G, D = SimpleMLPGenerator(z_dim, 32, 2, out), SimpleMLPDiscriminator(out, 32, 2)
    deterministic_orthogonal_(G, seed=0)
    deterministic_orthogonal_(D, seed=1)
    prior = recipe.make_prior(generator=torch.Generator().manual_seed(0), init_std=.5,
                              **({"sigma": .025} if mog else {}))
    deterministic_orthogonal_(prior, seed=2)
    return GANTrainer(recipe, G, D, prior=prior, seed=0)


def batch(generator, out, n=32):
    """ring of 8 Gaussians (R^2) or N(2, .5^2) (R)."""
    if out == 1:
        return 2 + .5 * torch.randn(n, 1, generator=generator)
    angle = torch.randint(8, (n,), generator=generator).float() * math.pi / 4
    return torch.stack([3 * angle.cos(), 3 * angle.sin()], 1) + .07 * torch.randn(n, 2, generator=generator)


def update_batches(host, update, *, scale_from=None, scale=3.0, n=32):
    """Critic and generator batches of one update, a pure function of the update index
    (a fresh process regenerates them); from ``scale_from`` on the data are scaled by ``scale``."""
    out = 2 if host == "particle2d" else 1
    g = torch.Generator().manual_seed(1000 + update)
    real, real_g = batch(g, out, n), batch(g, out, n)
    if scale_from is not None and update >= scale_from:
        real, real_g = scale * real, scale * real_g
    return real, real_g


def run(name, host, updates=UPDATES):
    torch.manual_seed(0)
    try:
        trainer = build(name, host)
        out = 2 if host == "particle2d" else 1
        data = torch.Generator().manual_seed(0)
        results = [trainer.step(batch(data, out), generator_real=batch(data, out)) for _ in range(updates)]
        return {"state_sha256": digest(trainer.state_dict()), "results_sha256": digest(results)}
    except Exception as error:  # noqa: BLE001 - the exact refusal is part of the identity
        return {"error": f"{type(error).__name__}: {error}"}


def snapshot():
    from particlegan import get_recipe
    torch.set_num_threads(1)
    return {"updates": UPDATES, "hosts": list(HOSTS),
            "recipes": {name: json.loads(json.dumps(get_recipe(name).to_dict())) for name in CANDIDATES},
            "trainers": {name: {host: run(name, host) for host in HOSTS} for name in CANDIDATES}}


if __name__ == "__main__":
    result = {"source_commit": sys.argv[2], "torch": torch.__version__, **snapshot()}
    with open(sys.argv[1], "w") as handle:
        json.dump(result, handle, indent=1, sort_keys=True)
        handle.write("\n")

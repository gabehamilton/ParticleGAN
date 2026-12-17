"""Shared hosts, data and digests for the placement tests; also the identity fixture generator.

``python tests/placement_support.py off OUT.json COMMIT`` with ``PYTHONPATH`` set to a ParticleGAN
checkout writes, for every recipe name ``get_recipe`` accepts there, ``get_recipe(name).to_dict()``
and sha256 digests of the trainer state and per-update results after ``UPDATES`` updates on a 2-D
ParticlePrior host and a 1-D MoGParticlePrior host (or the exact construction/step error), plus
the Forge public-trainer context of the ``t4-nash-v3`` idea on ``FORGE_TASKS`` (named-stream
manifest, consumed-stream digests and state digest). The frozen fixture
``fixtures/placement/flag_off_0181.json`` was written from the master 0.18.1 checkout (03ab6ad13).

``python tests/placement_support.py on OUT.json COMMIT`` (this branch) writes the same digests
for ``PRESET`` on ``FLAG_ON_HOSTS`` across its fit anneal and for the ``placement-target-table-v1``
idea on ``FORGE_TASKS`` (``fixtures/placement/flag_on.json``), so accidental numerics drift of the
flag-on path fails in-suite. Digests are exact floats: they are compared only on the recorded
``runtime`` (torch version, OS, machine); ``to_dict`` and stream bindings are compared everywhere.

The synthetic laws below are test fixtures only (a ring of Gaussians, a 1-D Gaussian and a
1-D exponential); no gate is scored on them and nothing is tuned on them.
"""
import hashlib
import json
import math
import platform
import sys
import tempfile
from pathlib import Path

import torch

UPDATES = 12
HOSTS = ("particle2d", "mog1d")
FLAG_ON_HOSTS = ("particle2d", "mog1d", "line1d")
FLAG_ON_TOTAL_STEPS = 16  # the fit anneal starts at update 10 of UPDATES
FORGE_TASKS = ("gaussian1d_smoke_v2", "ring16_acquisition_v2")
FORGE_UPDATES = 3
CONTROL_IDEA = "t4-nash-v3"
IDEA = "placement-target-table-v1"
PRESET = "t4_nash_v3_placement"
PLACEMENT_STREAM = ("noise", "placement", "anchors")


def accepted_names():
    """Every name ``get_recipe`` accepts (model families and presets), from its own refusal."""
    from particlegan import get_recipe
    try:
        get_recipe("\0")
    except ValueError as error:
        return tuple(str(error).split("; choose ", 1)[1].split(", "))
    raise AssertionError("get_recipe accepted an invalid name")


def runtime():
    return {"torch": torch.__version__, "system": platform.system(), "machine": platform.machine()}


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


def run(name, host, updates=UPDATES, **build_options):
    torch.manual_seed(0)
    try:
        trainer = build(name, host, **build_options)
        out = 2 if host == "particle2d" else 1
        data = torch.Generator().manual_seed(0)
        results = [trainer.step(batch(data, out), generator_real=batch(data, out)) for _ in range(updates)]
        return {"state_sha256": digest(trainer.state_dict()), "results_sha256": digest(results)}
    except Exception as error:  # noqa: BLE001 - the exact refusal is part of the identity
        return {"error": f"{type(error).__name__}: {error}"}


class ForgeRun:
    """A Forge public-trainer context exactly as the ``transfer_vector`` adapter builds and steps it
    (``experiments.forge.adapters._vector``), on CPU with protocol seed 0, for a few updates."""

    def __init__(self, idea, task_id, output, root=None):
        from experiments.forge.adapters import _Run
        from experiments.forge.api import task_formulation_context
        from experiments.forge.planning import load_idea
        from experiments.forge import precision
        from experiments.forge.vectorprofiles import build_vector_models, resolve_vector_spec
        if task_id == "gaussian1d_smoke_v2":
            from benchmarks.toy_audit.gaussian1d_quality import sample_target
        else:
            from benchmarks.transfer_suite.vector_tasks import sample_target
        import particlegan
        root = Path(particlegan.__file__).resolve().parents[1] if root is None else Path(root)
        self.task = json.loads((root / "configs/forge/tasks" / f"{task_id}.json").read_text())
        self.spec = resolve_vector_spec(self.task)
        protocol = json.loads((root / "configs/forge/protocols/screening.json").read_text())
        self.context = task_formulation_context(load_idea(root, idea), self.task, protocol, device="cpu", root=root)
        g, d = build_vector_models(self.context, self.spec)
        precision.prepare(self.context, self.task, g, d)
        self.trainer = self.context.build_trainer(g, d, max_steps=self.task["execution"]["steps"])
        self.run = _Run(self.context, self.trainer, output, self.task)
        self.data = self.context.streams.generator("data", component="target", purpose="training", device="cpu")
        self.sample_target = sample_target

    def step(self):
        completed = self.trainer.completed_steps
        self.run.step(self.sample_target(self.spec, self.context.recipe.batch_size, self.data, completed))

    def placement_key(self):
        bindings = self.context.streams.manifest()["bindings"]
        keys = [key for key, b in bindings.items() if (b["family"], b["component"], b["purpose"]) == PLACEMENT_STREAM]
        return keys[0] if keys else None


def forge_snapshot(idea, task_id, updates=FORGE_UPDATES):
    from experiments.forge.state import state_digest
    torch.manual_seed(0)  # the trainer checkpoints the global CPU RNG, which torch seeds randomly per process
    with tempfile.TemporaryDirectory() as folder:
        forge = ForgeRun(idea, task_id, Path(folder) / "run")
        for _ in range(updates):
            forge.step()
        return {"manifest": json.loads(json.dumps(forge.context.streams.manifest())),
                "streams_sha256": forge.context.streams.audit(),
                "state_sha256": state_digest(forge.context.state_dict())}


def stream_bindings(manifest):
    """The torch-independent part of a stream manifest: names, devices and derived seeds."""
    return {key: {k: v for k, v in binding.items() if k != "initial_state_sha256"}
            for key, binding in manifest["bindings"].items()}


def snapshot(names=None):
    """Flag-off identity: every accepted recipe name, both hosts, and the control idea's Forge context."""
    from particlegan import get_recipe
    names = accepted_names() if names is None else names
    torch.set_num_threads(1)
    return {"updates": UPDATES, "hosts": list(HOSTS),
            "recipes": {name: json.loads(json.dumps(get_recipe(name).to_dict())) for name in names},
            "trainers": {name: {host: run(name, host) for host in HOSTS} for name in names},
            "forge": {task_id: forge_snapshot(CONTROL_IDEA, task_id) for task_id in FORGE_TASKS}}


def flag_on_snapshot():
    """Flag-on identity of the preset (fit mode, through its anneal) and of the idea's Forge context."""
    torch.set_num_threads(1)
    return {"updates": UPDATES, "hosts": list(FLAG_ON_HOSTS), "total_steps": FLAG_ON_TOTAL_STEPS,
            "trainers": {host: run(PRESET, host, total_steps=FLAG_ON_TOTAL_STEPS) for host in FLAG_ON_HOSTS},
            "forge": {task_id: forge_snapshot(IDEA, task_id) for task_id in FORGE_TASKS}}


if __name__ == "__main__":
    mode, out, commit = sys.argv[1:4]
    body = {"off": snapshot, "on": flag_on_snapshot}[mode]()
    result = {"source_commit": commit, "runtime": runtime(), **body}
    with open(out, "w") as handle:
        json.dump(result, handle, indent=1, sort_keys=True)
        handle.write("\n")

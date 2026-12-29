"""Placement capability (Recipe.placement_*; particlegan/placement.py): continuation, 1-D/MoG
behaviour, fail-closed paths and semantic controls. CPU, seed 0, synthetic fixture laws only."""
import ast
import io
import json
import math
import os
import re
import subprocess
import sys
import tokenize
from copy import deepcopy
from pathlib import Path

import pytest
import torch

from particlegan import GANTrainer, get_recipe
from particlegan.placement import PlacementTable
from placement_support import PRESET, build, digest, update_batches

ROOT = Path(__file__).resolve().parents[1]
CONTINUATION = {"updates": 12, "total_steps": 16, "memory": 150, "scale_from": 6, "splits": (0, 2, 5, 9)}


def _mode(mode):
    """Loss mode (placement_lr 0, the declared ablation) or fit mode with 2 fit iterations."""
    return dict(placement_memory=CONTINUATION["memory"], placement_fit_steps=2,
                **({"placement_lr": 0.0} if mode == "loss" else {}))


def _out(host):
    return 2 if host == "particle2d" else 1


# ------------------------------------------------------------------ continuation (2.6-3)
_FRESH = r"""
import json, sys, torch
from placement_support import PRESET, build, digest, update_batches
host, mode, folder, spec = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
overrides = dict(placement_memory=spec["memory"], placement_fit_steps=2,
                 **({"placement_lr": 0.0} if mode == "loss" else {}))
out = {}
for split in spec["splits"]:
    trainer = build(PRESET, host, total_steps=spec["total_steps"], **overrides)
    trainer.load_state_dict(torch.load(f"{folder}/{split}.pt", weights_only=False))
    results = []
    for update in range(split, spec["updates"]):
        real, real_g = update_batches(host, update, scale_from=spec["scale_from"])
        results.append(trainer.step(real, generator_real=real_g))
    out[str(split)] = {"state": digest(trainer.state_dict()), "results": digest(results)}
print(json.dumps(out))
"""


@pytest.mark.parametrize("host", ["particle2d", "mog1d", "line1d"])
@pytest.mark.parametrize("mode", ["loss", "fit"])
def test_exact_continuation_in_a_fresh_process_across_boundaries(tmp_path, host, mode):
    spec = CONTINUATION
    trainer = build(PRESET, host, total_steps=spec["total_steps"], **_mode(mode))
    results, widths, lrs, tables = [], [], [], []
    for update in range(spec["updates"]):
        if update in spec["splits"]:
            torch.save(trainer.state_dict(), tmp_path / f"{update}.pt")
        tables.append(trainer._placement.table is not None)
        real, real_g = update_batches(host, update, scale_from=spec["scale_from"])
        results.append(trainer.step(real, generator_real=real_g))
        widths.append(trainer._placement.width.clone())
        lrs.append(None if trainer._placement_opt is None else trainer._placement_opt.param_groups[0]["lr"])
    # Every boundary falls inside the continuation window of one split.
    assert tables[:2] == [False, True]                                       # activation at update 0
    wrapped = [r["placement_wrapped"] for r in results]
    assert wrapped.index(True) == 2                                          # FIFO wrap at update 2
    assert torch.equal(widths[4], widths[5]) and bool((widths[6] > widths[5]).all())  # range doubling at 6
    if mode == "fit":
        assert lrs[9] == pytest.approx(1e-2) and lrs[10] < 1e-2              # anneal starts at update 10
    else:
        assert trainer._placement_opt is None
    expected = {str(s): {"state": digest(trainer.state_dict()), "results": digest(results[s:])}
                for s in spec["splits"]}
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "tests")])}
    done = subprocess.run([sys.executable, "-B", "-c", _FRESH, host, mode, str(tmp_path), json.dumps(spec)],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    assert json.loads(done.stdout.strip().splitlines()[-1]) == expected


def test_checkpoints_missing_or_carrying_placement_state_are_rejected():
    on = build(PRESET, "particle2d", total_steps=16, **_mode("fit"))
    real, real_g = update_batches("particle2d", 0)
    on.step(real, generator_real=real_g)
    state = on.state_dict()
    for key in ("placement", "placement_optimizer"):
        with pytest.raises(ValueError):
            build(PRESET, "particle2d", total_steps=16, **_mode("fit")).load_state_dict(
                {k: v for k, v in state.items() if k != key})
    off = build("t4_nash_v3", "particle2d", total_steps=16)
    with pytest.raises(ValueError):
        off.load_state_dict({**off.state_dict(), "placement": state["placement"]})
    with pytest.raises(ValueError):  # another capacity
        build(PRESET, "particle2d", total_steps=16, **{**_mode("fit"), "placement_memory": 151}).load_state_dict(state)
    damaged = deepcopy(state)
    damaged["placement"]["table"] = damaged["placement"]["table"][:-1]
    with pytest.raises(ValueError):
        build(PRESET, "particle2d", total_steps=16, **_mode("fit")).load_state_dict(damaged)


# ------------------------------------------------------------------ 1-D and MoG (2.6-4)
def test_target_reaches_seen_midpoint_quantiles_in_one_dimension():
    table = PlacementTable(rows=0, memory=4096, directions=1, bins=4096, inner_steps=1, sliced_step=1.0,
                           radial_step=1.0, anchors=4, radial_scale=2.0, shifts=1, shift_rows=16384,
                           generator=torch.Generator().manual_seed(0))
    data = torch.linspace(-1, 1, 2001, dtype=torch.float64)[:, None]
    target = table.update([data], torch.zeros(8, 1))
    expected = torch.quantile(data[:, 0], (torch.arange(8, dtype=torch.float64) + .5) / 8)
    assert torch.allclose(target[:, 0].sort().values, expected.to(target.dtype), atol=2e-3)


@pytest.mark.parametrize("host", ["mog1d", "line1d"])
def test_one_dimension_has_no_radial_step_and_draws_no_placement_rng(host):
    trainer = build(PRESET, host, total_steps=16, **_mode("fit"))
    fresh = torch.Generator().manual_seed(10).get_state()
    for update in range(4):
        real, real_g = update_batches(host, update)
        result = trainer.step(real, generator_real=real_g)
        assert result["placement_anchors_used"] == 0
    assert torch.equal(trainer._placement.generator.get_state(), fresh)
    ring = build(PRESET, "particle2d", total_steps=16, **_mode("fit"))
    used = []
    for update in range(12):  # 2-D: the radial pass moves rows on every update of a real run
        real, real_g = update_batches("particle2d", update)
        used.append(ring.step(real, generator_real=real_g)["placement_anchors_used"])
    assert min(used) > 0, used
    assert not torch.equal(ring._placement.generator.get_state(), fresh)


def test_mog_codes_are_component_means_and_serving_is_untouched():
    trainer = build(PRESET, "mog1d", total_steps=16, **_mode("fit"))
    base, codes = trainer._placement_codes()
    assert torch.equal(codes, base.means()) and len(codes) == 64
    for update in range(3):
        real, real_g = update_batches("mog1d", update)
        assert trainer.step(real, generator_real=real_g)["placement_rows"] == 64
    off = build("t4_nash_v3", "mog1d", total_steps=16)
    off.G.load_state_dict(trainer.G.state_dict())
    off.prior.load_state_dict(trainer.prior.state_dict())
    sample = lambda t: t.sample(512, generator=torch.Generator().manual_seed(5))
    assert torch.equal(sample(trainer), sample(off))


def test_zero_sigma_one_dimensional_table_plumbing():
    """Plumbing only (H1 host shape, NOT its law): 256 zero-sigma rows, z_dim 4, 1-D output,
    16 fit-mode updates on an exponential law. Nothing is scored or tuned here."""
    trainer = build(PRESET, "line1d", rows=256, batch=128, total_steps=1200)
    assert trainer.recipe.placement_fit_steps == 16
    g = torch.Generator().manual_seed(0)
    for _ in range(16):
        real = torch.empty(128, 1).exponential_(generator=g)
        result = trainer.step(real, generator_real=torch.empty(128, 1).exponential_(generator=g))
        assert result["placement_rows"] == 256 and math.isfinite(float(result["placement"]))
    assert all(torch.isfinite(p).all() for p in trainer.G.parameters())
    assert torch.isfinite(trainer._placement.table).all()


# ------------------------------------------------------------------ fail-closed (2.6-5)
def test_trainer_dispatch_regularizers_equal_the_static_generic_phase_predicate():
    from particlegan.recipes import OWN_GENERATOR_PHASE_REGULARIZERS
    source = (ROOT / "particlegan/training.py").read_text()
    found = set(re.findall(r'recipe\.prior_regularizer == "([a-z0-9_]+)"\s+and recipe\.t1_pullback_weight > 0', source))
    for group in re.findall(r'recipe\.prior_regularizer in \(([^)]*)\)\s+and recipe\.t1_pullback_weight > 0', source):
        found |= set(re.findall(r'"([a-z0-9_]+)"', group))
    assert found == OWN_GENERATOR_PHASE_REGULARIZERS


@pytest.mark.parametrize("name", ["unified_v20", "unified_v19", "minimal", "t4_arch", "axiom", "unified"])
def test_non_generic_generator_phase_recipes_are_rejected_at_construction(name):
    assert not get_recipe(name).generic_generator_phase
    with pytest.raises(ValueError, match="generic generator phase"):
        get_recipe(name, placement_weight=1.0)


def test_continuous_policy_manipulated_prior_and_caller_loops_fail_closed():
    with pytest.raises(ValueError, match="continuous_policy"):
        get_recipe("e22", placement_weight=1.0)
    from particlegan.priors import ManipulatedPrior, NormalNoiseManipulator
    trainer = build(PRESET, "particle2d")
    wrapped = ManipulatedPrior(deepcopy(trainer.prior), [NormalNoiseManipulator(.025)])
    with pytest.raises(ValueError, match="unmanipulated"):
        GANTrainer(trainer.recipe, deepcopy(trainer.G), deepcopy(trainer.D), prior=wrapped, seed=0)
    with pytest.raises(ValueError, match="only inside GANTrainer"):
        trainer.recipe.make_optimizers(deepcopy(trainer.G), deepcopy(trainer.D), deepcopy(trainer.prior))
    off = build("t4_nash_v3", "particle2d")
    with pytest.raises(ValueError, match="placement_generator requires"):
        GANTrainer(off.recipe, deepcopy(off.G), deepcopy(off.D), prior=deepcopy(off.prior), seed=0,
                   placement_generator=torch.Generator())
    shared = torch.Generator()
    with pytest.raises(ValueError, match="separate CPU stream"):
        GANTrainer(trainer.recipe, deepcopy(trainer.G), deepcopy(trainer.D), prior=deepcopy(trainer.prior),
                   seed=0, latent_generator=shared, placement_generator=shared)


def test_runtime_guard_stays_as_a_backstop(monkeypatch):
    trainer = build(PRESET, "particle2d")
    monkeypatch.setattr(GANTrainer, "_placement_fit", lambda self, real, real_g: None)  # a path without the term
    real, real_g = update_batches("particle2d", 0)
    with pytest.raises(RuntimeError, match="generic generator phase"):
        trainer.step(real, generator_real=real_g)


def test_forge_blocks_unsupported_hosts_and_admits_the_audited_vector_host():
    from experiments.forge.api import task_policy_blockers
    tasks = {path.stem: json.loads(path.read_text()) for path in (ROOT / "configs/forge/tasks").glob("*.json")}
    candidate = {"recipe_preset": PRESET}
    assert task_policy_blockers(tasks["gaussian1d_smoke_v2"], candidate) == []
    for name in ("img_stripes2", "model_ae_gan_multimodal", "t3_iso_scale_mass_8x", "cap_pure_adversarial_rotation",
                 "interp_sparse_arc", "clockfree_audit_measurement_v1"):
        blockers = task_policy_blockers(tasks[name], candidate)
        assert blockers and "placement" in blockers[0], name
    manipulated = {**candidate, "prior_mechanism": {"kind": "particles", "standardize": False,
                                                     "manipulators": [{"kind": "normal_noise", "sigma": .1}]}}
    assert "plain ParticlePrior" in task_policy_blockers(tasks["gaussian1d_smoke_v2"], manipulated)[0]
    assert task_policy_blockers(tasks["gaussian1d_smoke_v2"],
                                {"recipe_preset": "e22", "recipe_overrides": {"placement_weight": 1.0}})
    for name in ("img_stripes2", "gaussian1d_smoke_v2"):  # flag off: no placement blocker
        assert not any("placement" in b for b in task_policy_blockers(tasks[name], {"recipe_preset": "t4_nash_v3"}))


# ------------------------------------------------------------------ semantic controls (2.6-6)
def _train(host, updates, law, *, total_steps=None, **overrides):
    trainer = build(PRESET, host, total_steps=total_steps or updates, **overrides)
    for update in range(updates):
        real, real_g = law(update)
        trainer.step(real, generator_real=real_g)
    return trainer


def _served(trainer):
    with torch.no_grad():
        return trainer.G.forward(trainer._placement_codes()[1])


def test_wrong_target_control_table_and_served_rows_follow_the_seen_law():
    plain = _train("mog1d", 24, lambda u: update_batches("mog1d", u))
    moved = _train("mog1d", 24, lambda u: tuple(3 * x - 10 for x in update_batches("mog1d", u)))
    for trainer, mean, std in ((plain, 2.0, .5), (moved, -4.0, 1.5)):
        table, served = trainer._placement.table[:, 0], _served(trainer)[:, 0]
        assert abs(float(table.mean()) - mean) < .1 * std and abs(float(table.std()) / std - 1) < .15
        assert abs(float(served.mean()) - mean) < .25 * std
    assert float(_served(moved).mean()) < float(_served(plain).mean()) - 4


RING = dict(modes=4, radius=2.0, sigma=.1)


def _ring_law(update, n=32):
    """Test fixture: critic and generator batches of a 4-mode ring (the test, not the recipe, knows it)."""
    g = torch.Generator().manual_seed(2000 + update)

    def draw():
        k = torch.randint(RING["modes"], (n,), generator=g).float() * (2 * math.pi / RING["modes"])
        return RING["radius"] * torch.stack([k.cos(), k.sin()], 1) + RING["sigma"] * torch.randn(n, 2, generator=g)

    return draw(), draw()


def _ring_centres(dtype=torch.float32):
    angles = torch.arange(RING["modes"]) * (2 * math.pi / RING["modes"])
    return RING["radius"] * torch.stack([angles.cos(), angles.sin()], 1).to(dtype)


def _ring_modes(rows):
    """Mass TV and each mode's radial KS about its true centre against the Rayleigh law (inf if empty)."""
    centres = _ring_centres(rows.dtype)
    label = torch.cdist(rows, centres).argmin(1)
    mass = torch.bincount(label, minlength=RING["modes"]).double() / len(rows)
    ks = []
    for k in range(RING["modes"]):
        r = (rows[label == k] - centres[k]).norm(dim=1).double().sort().values
        n = len(r)
        cdf = 1 - torch.exp(-r.square() / (2 * RING["sigma"] ** 2))
        ks.append(math.inf if n == 0 else
                  float(torch.maximum(torch.arange(1, n + 1) / n - cdf, cdf - torch.arange(n) / n).max()))
    return .5 * float((mass - 1 / RING["modes"]).abs().sum()), ks


def _ring_gate(rows):
    """Synthetic ring8-style gate: mass TV + worst per-mode radial KS against the Rayleigh law."""
    tv, ks = _ring_modes(rows)
    return tv + max(ks)


def test_damage_control_perturbed_generator_or_permuted_table_worsens_the_ring_gate():
    trained = _train("particle2d", 40, _ring_law, total_steps=41)
    healthy_gate = _ring_gate(_served(trained))
    assert math.isfinite(healthy_gate)
    damaged_g, codes = deepcopy(trained.G), trained._placement_codes()[1]
    with torch.no_grad():
        g = torch.Generator().manual_seed(3)
        for p in damaged_g.parameters():
            p.add_(.1 * p.abs().mean() * torch.randn(p.shape, generator=g))
        assert _ring_gate(damaged_g(codes)) > healthy_gate + .1
    state = trained.state_dict()
    control, permuted = (build(PRESET, "particle2d", total_steps=41) for _ in range(2))
    control.load_state_dict(state)
    permuted.load_state_dict(state)
    permuted._placement.table = permuted._placement.table[torch.randperm(64, generator=torch.Generator().manual_seed(4))]
    real, real_g = _ring_law(40)
    for trainer in (control, permuted):
        trainer.step(real, generator_real=real_g)
    assert _ring_gate(_served(permuted)) > _ring_gate(_served(control)) + .1


# ------------------------------------------------------------------ d >= 2 table formulas (GAN-free)
def _table(**overrides):
    """A free PlacementTable with the preset's placement_* values; no generator is involved."""
    recipe = get_recipe(PRESET)
    names = ("rows", "memory", "directions", "bins", "inner_steps", "sliced_step", "radial_step", "anchors",
             "radial_scale", "shifts", "shift_rows")
    options = {name: getattr(recipe, f"placement_{name}") for name in names}
    return PlacementTable(**{**options, **overrides, "generator": torch.Generator().manual_seed(10)})


def _drive_ring(monkeypatch, updates=40, rows=64, **overrides):
    """Feed the 4-mode ring fixture (2 x 128 rows per update) to a free 64-row table. Returns the
    table, each update's ``last_anchors_used`` and the mean-shift anchors of the last radial pass
    (read from the ``torch.cdist(anchors, table)`` call; None if no radial pass ran)."""
    table, used, anchors = _table(**overrides), [], []
    original = torch.cdist

    def spy(a, b, *args, **kwargs):
        anchors.append(a.clone())
        return original(a, b, *args, **kwargs)

    current = .01 * torch.randn(rows, 2, generator=torch.Generator().manual_seed(1))
    with monkeypatch.context() as patch:
        patch.setattr(torch, "cdist", spy)
        for update in range(updates):
            current = table.update(list(_ring_law(update, n=128)), current)
            used.append(table.last_anchors_used)
    return table, used, (anchors[-1] if anchors else None)


def test_radial_step_moves_ring_rows_to_seen_radial_quantiles_about_mean_shift_anchors(monkeypatch):
    radial, used, anchors = _drive_ring(monkeypatch)
    sliced, used_off, anchors_off = _drive_ring(monkeypatch, radial_step=0.0)
    # Mean shift: every anchor of the last radial pass sits on a mode, and every mode has anchors.
    nearest = torch.cdist(anchors.double(), _ring_centres(torch.float64)).min(1)
    assert float(nearest.values.max()) < .2 * RING["sigma"]
    assert set(nearest.indices.tolist()) == set(range(RING["modes"]))
    # Telemetry: every update's radial pass moved rows; without the radial step nothing is drawn.
    assert min(used) > 0 and used_off == [0] * len(used_off) and anchors_off is None
    assert torch.equal(sliced.generator.get_state(), torch.Generator().manual_seed(10).get_state())
    # The radial step places each mode's rows at the seen radial quantiles: per-mode radial KS
    # about the true centres drops from the sliced-only level to near the 16-row floor (1/32).
    tv_on, ks_on = _ring_modes(radial.table)
    tv_off, ks_off = _ring_modes(sliced.table)
    assert tv_on <= 1 / 32 and tv_off <= 1 / 32
    ks_on, ks_off = sorted(ks_on), sorted(ks_off)
    assert (ks_on[1] + ks_on[2]) / 2 <= .07 and (ks_off[1] + ks_off[2]) / 2 >= .09, (ks_on, ks_off)
    assert max(ks_on) < max(ks_off) and sum(ks_on) < .6 * sum(ks_off), (ks_on, ks_off)


def test_sliced_step_reaches_projected_midpoint_quantiles_in_two_dimensions(monkeypatch):
    # One direction, frame (0, 1): step = sliced_step * dim / L = 1, so one move lands every
    # atom's y on the seen midpoint quantiles and leaves x where it was.
    table = _table(directions=1, sliced_step=.5, radial_step=0.0, inner_steps=1)
    data = torch.cat(_ring_law(0, n=8192))
    start = .01 * torch.randn(16, 2, generator=torch.Generator().manual_seed(1))
    target = table.update([data], start)
    levels = (torch.arange(16, dtype=torch.float64) + .5) / 16
    expected = torch.quantile(data[:, 1].double(), levels)
    assert torch.allclose(target[:, 1].double().sort().values, expected, atol=2e-3)
    assert torch.allclose(target[:, 0], start[:, 0], atol=1e-6)
    # All 128 directions (preset): every projection of the table matches the seen data's
    # projection far better than 64 iid draws of the same data do.
    sliced, _, _ = _drive_ring(monkeypatch, radial_step=0.0)
    seen = torch.cat([torch.cat(_ring_law(update, n=128)) for update in range(40)]).double()

    def projected_ks(rows):
        proj, ref = rows @ sliced.frame, (seen @ sliced.frame).sort(0).values
        out = []
        for j in range(proj.shape[1]):
            p = proj[:, j].sort().values
            n = len(p)
            cdf = torch.searchsorted(ref[:, j].contiguous(), p.contiguous(), right=True).double() / len(ref)
            out.append(float(torch.maximum(torch.arange(1, n + 1) / n - cdf, cdf - torch.arange(n) / n).max()))
        return out

    table_ks = projected_ks(sliced.table)
    iid_ks = projected_ks(seen[torch.randperm(len(seen), generator=torch.Generator().manual_seed(3))[:64]])
    assert sum(table_ks) / len(table_ks) <= .045 and max(table_ks) <= .07, (min(table_ks), max(table_ks))
    assert sum(table_ks) < .6 * sum(iid_ks)


def test_rng_isolation_anchor_count_changes_no_trainer_stream():
    runs = [build(PRESET, "particle2d", total_steps=16, placement_anchors=a, **_mode("fit")) for a in (64, 8)]
    sampled = [[], []]
    for i, trainer in enumerate(runs):
        for update in range(5):
            sampled[i].append(trainer.latent_generator.get_state().clone())
            real, real_g = update_batches("particle2d", update)
            trainer.step(real, generator_real=real_g)
    assert all(torch.equal(a, b) for a, b in zip(*sampled))
    first, second = (t.state_dict() for t in runs)
    assert digest(first["streams"]) == digest(second["streams"])
    assert torch.equal(first["cpu_rng"], second["cpu_rng"])
    assert not torch.equal(first["placement"]["generator"], second["placement"]["generator"])


@pytest.mark.parametrize("host", ["particle2d", "mog1d"])
def test_fit_targets_the_served_clean_function(host):
    trainer = build(PRESET, host, total_steps=16)
    real, real_g = update_batches(host, 0)
    trainer.step(real, generator_real=real_g)
    codes = trainer._placement_codes()[1]
    with torch.no_grad():
        direct = trainer.G.forward(codes)
        served = trainer.policy.generate(codes, sigma=0.0, stream=torch.Generator().manual_seed(9))
    assert torch.equal(direct, served)


def test_placement_module_is_blind_to_the_target_law():
    source = (ROOT / "particlegan/placement.py").read_text()
    literals = {tok.string for tok in tokenize.generate_tokens(io.StringIO(source).readline)
                if tok.type == tokenize.NUMBER}
    # .1 and 8 are the declared gap rule (placement_gap_levels): .1 sd wide, 8 rows on both sides
    assert literals <= {"0", "1", "2", "3", "4", "1.0", ".5", "1e-12", "1e-15", ".1", "8"}, literals
    numbers_3 = [tok for tok in tokenize.generate_tokens(io.StringIO(source).readline)
                 if tok.type == tokenize.NUMBER and tok.string == "3"]
    lines_3 = [tok.line for tok in numbers_3]  # the gap packet's schema and the d > 2 trig frame only
    assert len(lines_3) == 2 and "GAP_SCHEMA = 3" in lines_3[0] and "math.sqrt(3)" in lines_3[1]
    tree = ast.parse(source)
    imports = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
               for alias in node.names}
    assert imports == {"math", "torch"}
    table = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PlacementTable")
    public = {n.name for n in table.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
    assert public == {"update", "variance", "state_dict", "check_state", "load_state_dict", "wrapped"}
    update = next(n for n in table.body if isinstance(n, ast.FunctionDef) and n.name == "update")
    assert [a.arg for a in update.args.args] == ["self", "batches", "current"]


# ------------------------------------------------------------------ Forge public-trainer context
@pytest.mark.parametrize("task_id", ["gaussian1d_smoke_v2", "ring16_acquisition_v2"])
def test_forge_context_binds_checkpoints_and_restores_the_named_anchor_stream(tmp_path, task_id):
    """The idea through the Forge context exactly as the transfer_vector adapter runs it (CPU,
    protocol seed 0): the trainer draws anchors from the named stream, the checkpoint carries
    both copies consistently, and a fresh context continues bit for bit."""
    from experiments.forge.state import require_consistent_rng, require_same_formulation, state_digest
    from placement_support import CONTROL_IDEA, FORGE_UPDATES, IDEA, ForgeRun, stream_bindings
    forge = ForgeRun(IDEA, task_id, tmp_path / "run")
    key = forge.placement_key()
    stream = forge.context.streams._streams[key]
    assert forge.trainer._placement.generator is stream
    initial = stream.get_state().clone()
    control = ForgeRun(CONTROL_IDEA, task_id, tmp_path / "control")
    assert control.placement_key() is None and control.trainer._placement is None
    on, off = (stream_bindings(run.context.streams.manifest()) for run in (forge, control))
    assert {k: v for k, v in on.items() if k != key} == off
    for _ in range(FORGE_UPDATES):
        forge.step()
    two_d = forge.trainer._placement.table.shape[1] >= 2
    assert two_d == (task_id == "ring16_acquisition_v2")
    assert torch.equal(stream.get_state(), initial) != two_d  # 1-D: no radial step, no draws
    torch.save(forge.context.state_dict(), tmp_path / "state.pt")
    saved = torch.load(tmp_path / "state.pt", weights_only=True)
    require_consistent_rng(saved)
    assert torch.equal(saved["trainer"]["placement"]["generator"], saved["streams"]["states"][key])
    fresh = ForgeRun(IDEA, task_id, tmp_path / "fresh")
    fresh.context.load_state_dict(saved)
    require_same_formulation(saved, fresh.context.state_dict())
    assert state_digest(fresh.context.state_dict()) == state_digest(saved)
    for run in (forge, fresh):
        for _ in range(2):
            run.step()
    assert state_digest(fresh.context.state_dict()) == state_digest(forge.context.state_dict())
    assert fresh.context.streams.audit() == forge.context.streams.audit()
    # A checkpoint whose two copies of the anchor stream disagree, or that drops the binding, is refused.
    damaged = deepcopy(saved)
    damaged["trainer"]["placement"]["generator"] = torch.Generator().manual_seed(99).get_state()
    with pytest.raises(ValueError, match="placement"):
        require_consistent_rng(damaged)
    with pytest.raises(ValueError, match="mismatch"):
        ForgeRun(IDEA, task_id, tmp_path / "damaged").context.load_state_dict(damaged)
    unbound = deepcopy(saved)
    del unbound["streams"]["manifest"]["bindings"][key], unbound["streams"]["states"][key]
    with pytest.raises(ValueError, match="placement"):
        require_consistent_rng(unbound)


def test_flag_off_trainer_has_zero_placement_footprint():
    assert get_recipe("t4_nash_v3").to_dict() == get_recipe(
        "t4_nash_v3", placement_weight=0.0, placement_lr=0.0, placement_fit_steps=1).to_dict()
    trainer = build("t4_nash_v3", "particle2d")
    assert trainer._placement is None and trainer._placement_opt is None
    assert not any(key.startswith("placement") for key in trainer.state_dict())
    real, real_g = update_batches("particle2d", 0)
    assert not any(key.startswith("placement") for key in trainer.step(real, generator_real=real_g))

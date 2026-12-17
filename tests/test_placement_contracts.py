"""Placement restore, host and Forge contracts (PR #3 review). Each test fails on 912cbf71b; the three
restore-history and requires_grad tests added in the refix also fail on fd660d325.

CPU, seed 0, synthetic fixture batches only; nothing here is scored or tuned."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
import torch
from torch import nn

from particlegan import GANTrainer, get_recipe
from particlegan.init import deterministic_orthogonal_
from placement_support import CONTROL_IDEA, IDEA, PRESET, ForgeRun, build, digest, update_batches

ROOT = Path(__file__).resolve().parents[1]
FIT = dict(placement_memory=150, placement_fit_steps=2)


def _fit(**overrides):
    return build(PRESET, "particle2d", total_steps=16, **FIT, **overrides)


def _host(G=None, D=None, *, max_steps=None, **options):
    """The particle2d host with a caller-chosen generator/critic and execution cap."""
    from benchmarks.locked_shared.mlp import SimpleMLPDiscriminator, SimpleMLPGenerator
    recipe = get_recipe(PRESET, num_particles=64, z_dim=4, batch_size=32, total_steps=16, **FIT)
    G = SimpleMLPGenerator(4, 32, 2, 2) if G is None else G
    D = SimpleMLPDiscriminator(2, 32, 2) if D is None else D
    deterministic_orthogonal_(G, seed=0)
    deterministic_orthogonal_(D, seed=1)
    prior = recipe.make_prior(generator=torch.Generator().manual_seed(0), init_std=.5)
    deterministic_orthogonal_(prior, seed=2)
    return GANTrainer(recipe, G, D, prior=prior, seed=0, max_steps=max_steps, **options)


def _step(trainer, update):
    real, real_g = update_batches("particle2d", update)
    return trainer.step(real, generator_real=real_g)


# ------------------------------------------------------------------ restore (4957764064)
def test_restore_rejects_placement_packets_from_another_update():
    trainer = _fit()
    states = []
    for update in range(3):
        states.append(trainer.state_dict())
        _step(trainer, update)
    for i, j in ((1, 0), (0, 1)):  # table activation and Adam history must match completed_steps
        for key in ("placement", "placement_optimizer"):
            with pytest.raises(ValueError, match="placement"):
                _fit().load_state_dict({**states[i], key: states[j][key]})
    with pytest.raises(ValueError, match="placement"):  # Adam moments one update behind
        _fit().load_state_dict({**states[2], "placement_optimizer": states[1]["placement_optimizer"]})
    _fit().load_state_dict(states[2])


def test_restore_rejects_wrong_shaped_placement_moments_before_mutation():
    trainer = _fit()
    _step(trainer, 0)
    damaged = trainer.state_dict()
    moments = damaged["placement_optimizer"]["state"]
    key = next(k for k, v in moments.items() if v["exp_avg"].ndim == 2)
    moments[key]["exp_avg"] = moments[key]["exp_avg"].reshape(-1)
    fresh = _fit()
    before = digest(fresh.state_dict()["models"])
    with pytest.raises(ValueError, match="Adam"):
        fresh.load_state_dict(damaged)
    assert digest(fresh.state_dict()["models"]) == before


def test_restored_placement_optimizer_is_isolated_from_the_checkpoint_and_other_trainers():
    trainer = _fit()
    _step(trainer, 0)
    saved = trainer.state_dict()
    pristine = digest(saved["placement_optimizer"])
    first, second = _fit(), _fit()
    first.load_state_dict(saved)
    second.load_state_dict(saved)
    restored = digest(second.state_dict()["placement_optimizer"])
    _step(first, 1)
    assert digest(saved["placement_optimizer"]) == pristine
    assert digest(second.state_dict()["placement_optimizer"]) == restored


def _damaged_packets(state):
    """Every partial or out-of-step variant of a complete placement Adam packet."""
    keys = list(state["placement_optimizer"]["state"])
    for label, damage in (("all but one entry deleted", lambda s: [s.pop(k) for k in keys[1:]]),
                          ("one entry deleted", lambda s: s.pop(keys[-1])),
                          ("one entry a step behind", lambda s: s[keys[0]]["step"].sub_(1))):
        damaged = deepcopy(state)
        damage(damaged["placement_optimizer"]["state"])
        yield label, damaged


def test_restore_requires_every_reached_parameter_at_the_full_adam_history():
    trainer = _fit()
    for update in range(3):
        _step(trainer, update)
    saved = trainer.state_dict()
    entries = saved["placement_optimizer"]["state"]
    assert len(entries) == len(trainer._placement_opt.param_groups[0]["params"]) > 1
    assert {float(v["step"]) for v in entries.values()} == {3.0 * FIT["placement_fit_steps"]}
    for label, damaged in _damaged_packets(saved):
        fresh = _fit()
        before = digest(fresh.state_dict()["models"])
        with pytest.raises(ValueError, match="placement optimizer history"):
            fresh.load_state_dict(damaged)
        assert digest(fresh.state_dict()["models"]) == before, label
    _fit().load_state_dict(saved)


def test_restore_expects_no_adam_entry_for_a_parameter_the_placement_term_does_not_reach():
    from benchmarks.locked_shared.mlp import SimpleMLPGenerator

    class Detour(nn.Module):
        def __init__(self):
            super().__init__()
            self.body, self.unused = SimpleMLPGenerator(4, 32, 2, 2), nn.Linear(2, 2)  # unused: trainable, off-graph

        def forward(self, z):
            return self.body(z)

    def host():
        return _host(Detour())

    trainer = host()
    _step(trainer, 0)
    saved = trainer.state_dict()
    params = trainer._placement_opt.param_groups[0]["params"]
    index = next(i for i, p in enumerate(params) if p is trainer.G.unused.weight)
    assert index not in saved["placement_optimizer"]["state"]
    host().load_state_dict(saved)
    forged = deepcopy(saved)  # an entry for the unreached parameter is not a history this trainer can produce
    entry = next(iter(saved["placement_optimizer"]["state"].values()))
    zeros = torch.zeros_like(params[index].detach())
    forged["placement_optimizer"]["state"][index] = {**deepcopy(entry), "exp_avg": zeros, "exp_avg_sq": zeros.clone()}
    with pytest.raises(ValueError, match="placement"):
        host().load_state_dict(forged)


# ------------------------------------------------------------------ interrupted update (PR 4 review, 4965313370)
@pytest.mark.parametrize("where", ["fit_adam", "table"])
def test_an_update_interrupted_after_the_table_moved_blocks_saves_and_updates_until_restore(monkeypatch, where):
    """A failure after the table began moving (the first fit Adam step, or inside the table update after the
    seen rows were pushed) leaves placement.updates one ahead of completed_steps. The trainer refuses to save
    that state and refuses further updates before mutating anything; restoring the last completed checkpoint
    (same or fresh object) continues exactly as an uninterrupted run."""
    trainer, reference = _fit(), _fit()
    _step(trainer, 0)
    _step(reference, 0)
    good = trainer.state_dict()

    def fail(*args, **kwargs):
        raise RuntimeError("injected failure")

    monkeypatch.setattr(*((trainer._placement_opt, "step") if where == "fit_adam" else (trainer._placement, "_sliced")),
                        fail)
    with pytest.raises(RuntimeError, match="injected failure"):
        _step(trainer, 1)
    monkeypatch.undo()
    assert trainer._placement.updates == trainer.completed_steps + 1 == 2
    with pytest.raises(RuntimeError, match="interrupted update moved the placement table"):
        trainer.state_dict()
    before = digest(trainer._state_dict())
    with pytest.raises(RuntimeError, match="interrupted update moved the placement table"):
        _step(trainer, 1)
    assert digest(trainer._state_dict()) == before  # refused before any mutation, streams included
    fresh = _fit()
    for restored in (trainer, fresh):
        restored.load_state_dict(good)
    for update in (1, 2):
        for each in (trainer, fresh, reference):
            _step(each, update)
    assert digest(trainer.state_dict()) == digest(fresh.state_dict()) == digest(reference.state_dict())


# ------------------------------------------------------------------ frozen generator rows (4957764070)
def test_fit_trains_only_the_trainable_generator_parameters():
    from benchmarks.locked_shared.mlp import SimpleMLPGenerator
    G = SimpleMLPGenerator(4, 32, 2, 2)
    frozen = next(G.parameters())
    frozen.requires_grad_(False)
    trainer = _host(G)
    value = frozen.detach().clone()
    result = _step(trainer, 0)
    assert "placement" in result and torch.equal(frozen, value)
    assert frozen not in trainer._placement_opt.state
    assert all(p.requires_grad for p in trainer._placement_opt.param_groups[0]["params"])


@pytest.mark.parametrize("change", ["freeze", "unfreeze"])
def test_fit_refuses_requires_grad_changes_after_construction_before_any_update(change):
    from benchmarks.locked_shared.mlp import SimpleMLPGenerator
    G = SimpleMLPGenerator(4, 32, 2, 2)
    target = next(G.parameters())
    target.requires_grad_(change == "freeze")
    trainer = _host(G)
    _step(trainer, 0)
    target.requires_grad_(change == "unfreeze")
    target.grad = torch.ones_like(target)  # a stale gradient Adam would otherwise step a frozen tensor with
    before, value = digest(trainer.state_dict()), target.detach().clone()
    with pytest.raises(RuntimeError, match="placement fit parameters"):
        _step(trainer, 1)
    assert trainer.completed_steps == 1 and torch.equal(target, value)
    assert digest(trainer.state_dict()) == before


# ------------------------------------------------------------------ fit anneal horizon (4957764091)
def test_fit_anneal_follows_the_recipe_horizon_across_caps_and_extensions():
    full, capped = _host(), _host(max_steps=11)
    lrs = {"full": [], "capped": []}
    for update in range(16):
        if update == 11:
            capped.extend_execution(16)
        for name, trainer in (("full", full), ("capped", capped)):
            _step(trainer, update)
            lrs[name].append(trainer._placement_opt.param_groups[0]["lr"])
    assert lrs["full"] == lrs["capped"] and lrs["full"][9] == 1e-2 and lrs["full"][10] < 1e-2
    assert digest(full.state_dict()["models"]) == digest(capped.state_dict()["models"])


# ------------------------------------------------------------------ Forge receipt (4957764098)
def test_forge_receipt_counts_and_checks_the_placement_fit_budget(tmp_path):
    forge = ForgeRun(IDEA, "gaussian1d_smoke_v2", tmp_path / "run")
    forge.step()
    receipt = forge.run.receipt({}, save_state=False)
    guards = receipt["evidence"]["guards"]
    budget = forge.context.recipe.placement_fit_steps * forge.trainer.completed_steps
    assert budget == 16 and guards["optimizer_updates"]["placement"] == budget
    assert receipt["cost"]["optimizer_updates"]["placement"] == budget
    exercised = guards["hooks_exercised"]
    for state in forge.trainer._placement_opt.state.values():
        state["step"] -= 1  # one fit iteration missing from the observed Adam history
    damaged = forge.run.receipt({}, save_state=False)["evidence"]["guards"]
    assert damaged["optimizer_updates"]["placement"] == budget - 1
    assert exercised is True and damaged["hooks_exercised"] is False
    control = ForgeRun(CONTROL_IDEA, "gaussian1d_smoke_v2", tmp_path / "control")
    control.step()
    off = control.run.receipt({}, save_state=False)
    assert set(off["evidence"]["guards"]["optimizer_updates"]) == {"generator", "discriminator", "prior"}
    assert set(off["cost"]["optimizer_updates"]) == {"generator", "discriminator", "prior"}


# ------------------------------------------------------------------ clean vector generator (4957764107)
@pytest.mark.parametrize("layer", [nn.Dropout(.1), nn.BatchNorm1d(32)])
def test_placement_refuses_generators_whose_training_and_serving_forwards_differ(layer):
    G = nn.Sequential(nn.Linear(4, 32), layer, nn.LeakyReLU(.2), nn.Linear(32, 2))
    with pytest.raises(ValueError, match="placement"):
        _host(G)


def test_placement_refuses_non_vector_rows_before_any_update():
    G = nn.Sequential(nn.Linear(4, 4), nn.Unflatten(1, (1, 2, 2)))
    D = nn.Sequential(nn.Flatten(), nn.Linear(4, 32), nn.LeakyReLU(.2), nn.Linear(32, 1))
    trainer = _host(G, D)
    before = digest(trainer.state_dict()["models"])
    real = torch.randn(32, 1, 2, 2, generator=torch.Generator().manual_seed(0))
    with pytest.raises(ValueError, match="placement"):
        trainer.step(real, generator_real=real.clone())
    assert trainer.completed_steps == 0 and trainer._placement.memory is None
    assert digest(trainer.state_dict()["models"]) == before


# ------------------------------------------------------------------ evaluation RNG (4957764120)
def test_sampling_refuses_the_placement_stream_and_leaves_it_untouched():
    stream = torch.Generator().manual_seed(5)
    trainer = _host(placement_generator=stream)
    _step(trainer, 0)
    before = stream.get_state().clone()
    with pytest.raises(ValueError, match="separate from training"):
        trainer.sample(8, generator=stream)
    assert torch.equal(stream.get_state(), before)


# ------------------------------------------------------------------ reused real batch (4957764124)
def test_a_reused_real_batch_is_ingested_once():
    x = update_batches("particle2d", 0)[0]
    reference = _fit()
    reference.step(x)
    for generator_real in (x, lambda: x, x.detach()):
        trainer = _fit()
        trainer.step(x, generator_real=generator_real)
        assert int(trainer._placement.moments[0]) == len(x)
        assert digest(trainer.state_dict()["placement"]) == digest(reference.state_dict()["placement"])
    distinct = _fit()
    distinct.step(x, generator_real=x.clone())  # another batch with equal values still counts
    assert int(distinct._placement.moments[0]) == 2 * len(x)


# ------------------------------------------------------------------ Forge preflight (4957764127)
def test_preflight_blocks_placement_on_a_candidate_component_path():
    from experiments.forge.api import task_formulation_context
    from experiments.forge.planning import load_idea
    task = json.loads((ROOT / "configs/forge/tasks/gaussian1d_smoke_v2.json").read_text())
    protocol = json.loads((ROOT / "configs/forge/protocols/screening.json").read_text())
    idea = load_idea(ROOT, IDEA)
    assert "execution_path" not in task["execution"]
    task_formulation_context(idea, task, protocol, root=ROOT)  # the audited public-trainer path
    with pytest.raises(ValueError, match="placement"):
        task_formulation_context({**idea, "execution_path": "public_components"}, task, protocol, root=ROOT)

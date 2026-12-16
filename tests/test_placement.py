import math

import pytest
import torch

from benchmarks.locked_shared.mlp import SimpleMLPDiscriminator, SimpleMLPGenerator
from particlegan import GANTrainer, get_recipe
from particlegan.init import deterministic_orthogonal_


def _trainer(kind, **overrides):
    mog = kind == "mog"
    opts = dict(num_particles=64, z_dim=2 if mog else 4, batch_size=32)
    if mog:
        opts.update(prior_kind="mog", sigma_rel=0, standardize=False)
    recipe = get_recipe("t4_nash_v3_placement", **opts, **overrides)
    out = 1 if mog else 2
    G, D = SimpleMLPGenerator(opts["z_dim"], 32, 2, out), SimpleMLPDiscriminator(out, 32, 2)
    deterministic_orthogonal_(G, seed=0)
    prior = recipe.make_prior(generator=torch.Generator().manual_seed(0), init_std=.5,
                              **({"sigma": .025} if mog else {}))
    deterministic_orthogonal_(prior, seed=2)
    return GANTrainer(recipe, G, D, prior=prior, seed=0), out


def _data(g, out):
    if out == 1:
        return 2 + .5 * torch.randn(32, 1, generator=g)
    angle = torch.randint(8, (32,), generator=g).float() * math.pi / 4
    return torch.stack([3 * angle.cos(), 3 * angle.sin()], 1) + .07 * torch.randn(32, 2, generator=g)


@pytest.mark.parametrize("kind", ["ring", "mog"])
@pytest.mark.parametrize("placement_lr", [0.0, 1e-2])
def test_placement_exact_continuation(kind, placement_lr):
    trainer, out = _trainer(kind, placement_lr=placement_lr, placement_fit_steps=2)
    g = torch.Generator().manual_seed(0)
    for _ in range(4):
        trainer.step(_data(g, out), generator_real=_data(g, out))
    checkpoint, data_state = trainer.state_dict(), g.get_state()
    first = [trainer.step(_data(g, out), generator_real=_data(g, out))["placement"] for _ in range(3)]
    resumed, _ = _trainer(kind, placement_lr=placement_lr, placement_fit_steps=2)
    resumed.load_state_dict(checkpoint)
    g.set_state(data_state)
    second = [resumed.step(_data(g, out), generator_real=_data(g, out))["placement"] for _ in range(3)]
    assert all(torch.equal(a, b) for a, b in zip(first, second))
    assert torch.equal(trainer.sample(64, generator=torch.Generator().manual_seed(1), fixed_first_n=True),
                       resumed.sample(64, generator=torch.Generator().manual_seed(1), fixed_first_n=True))
    for key in ("placement", "placement_optimizer"):
        if key in checkpoint:
            broken = {k: v for k, v in checkpoint.items() if k != key}
            with pytest.raises(ValueError):
                resumed.load_state_dict(broken)


def test_placement_off_is_zero_footprint():
    assert get_recipe("t4_nash_v3").to_dict() == get_recipe(
        "t4_nash_v3", placement_weight=0.0, placement_lr=0.0, placement_fit_steps=1).to_dict()
    trainer, out = _trainer("ring", placement_weight=0.0)
    assert trainer._placement is None and trainer._placement_opt is None
    assert "placement" not in trainer.state_dict()
    g = torch.Generator().manual_seed(0)
    assert "placement" not in trainer.step(_data(g, out), generator_real=_data(g, out))


def test_placement_target_reaches_seen_midpoint_quantiles_in_one_dimension():
    from particlegan.placement import PlacementTable

    table = PlacementTable(rows=0, memory=4096, directions=1, bins=4096, inner_steps=1, sliced_step=1.0,
                           radial_step=1.0, anchors=4, radial_scale=2.0, shifts=1, shift_rows=16384,
                           generator=torch.Generator().manual_seed(0))
    data = torch.linspace(-1, 1, 2001, dtype=torch.float64)[:, None]
    target = table.update([data], torch.zeros(8, 1))
    expected = torch.quantile(data[:, 0], (torch.arange(8, dtype=torch.float64) + .5) / 8)
    assert torch.allclose(target[:, 0].sort().values, expected.to(target.dtype), atol=2e-3)

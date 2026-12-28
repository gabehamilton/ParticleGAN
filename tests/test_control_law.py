"""Control-law formula lock, trainer continuation, and none bit-identity."""
from copy import deepcopy
import dataclasses

import pytest
import torch
from torch import nn

from particlegan import GANTrainer, get_recipe, init
from particlegan.control_law import LAWS, initial_packet, update_command


def _trainer(law, steps=4):
    recipe = get_recipe("bcap_adam", num_particles=8, z_dim=2, batch_size=4,
                        total_steps=steps, control_law=law, prior_kind="mog", sigma_rel=0.1)
    generator = nn.Sequential(nn.Linear(2, 4), nn.LeakyReLU(0.2), nn.Linear(4, 1))
    critic = nn.Sequential(nn.Linear(1, 4), nn.LeakyReLU(0.2), nn.Linear(4, 1))
    init.deterministic_orthogonal_(generator, seed=0)
    init.deterministic_orthogonal_(critic, seed=1)
    prior = recipe.make_prior(device="cpu", sigma=0.1)
    init.deterministic_orthogonal_(prior, seed=2)
    return GANTrainer(recipe, generator, critic, prior=prior, seed=0)


def _equal(left, right):
    if isinstance(left, torch.Tensor):
        assert torch.equal(left, right)
    elif isinstance(left, dict):
        assert left.keys() == right.keys()
        for key in left:
            _equal(left[key], right[key])
    elif isinstance(left, (list, tuple)):
        assert len(left) == len(right)
        for item, other in zip(left, right):
            _equal(item, other)
    else:
        assert left == right


def test_pid_first_step_matches_declared_gains():
    packet, scale = update_command("pid", initial_packet(), 1.0, saturated=False, d_norm=0.2, g_norm=0.2)
    measured = 1.0 / (1.0 + 1e-8) ** 0.5
    command = 0.5 * measured + 0.05 * measured
    assert scale == pytest.approx(1.0 - command)
    assert packet["d_scale"] == pytest.approx(1.0 + command)
    assert packet["integral"] == pytest.approx(measured)
    assert packet["deriv"] == 0.0


def test_reset_clears_integral_on_sign_change():
    packet = initial_packet()
    packet, _ = update_command("reset_integral", packet, 1.0, saturated=False, d_norm=1.0, g_norm=1.0)
    assert packet["integral"] > 0
    packet, _ = update_command("reset_integral", packet, -1.0, saturated=False, d_norm=1.0, g_norm=1.0)
    assert packet["integral"] == 0.0


def test_unknown_law_and_composition_fail_closed():
    with pytest.raises(ValueError, match="control_law"):
        get_recipe("bcap_adam", control_law="lqr")
    with pytest.raises(ValueError, match="control_law"):
        get_recipe("bcap_adam", control_law="pid", generator_gradient_response="coherent_G_mean_v1")
    with pytest.raises(ValueError, match="control_law"):
        get_recipe("e22", control_law="pid", num_particles=8, z_dim=2, batch_size=4)


def test_none_matches_omitted_field_and_omits_checkpoint_history():
    torch.manual_seed(0)
    explicit = _trainer("none")
    recipe = get_recipe("bcap_adam", num_particles=8, z_dim=2, batch_size=4, total_steps=4,
                        prior_kind="mog", sigma_rel=0.1)
    assert recipe.control_law == "none"
    assert "control_law" not in recipe.to_dict()
    generator = nn.Sequential(nn.Linear(2, 4), nn.LeakyReLU(0.2), nn.Linear(4, 1))
    critic = nn.Sequential(nn.Linear(1, 4), nn.LeakyReLU(0.2), nn.Linear(4, 1))
    init.deterministic_orthogonal_(generator, seed=0)
    init.deterministic_orthogonal_(critic, seed=1)
    prior = recipe.make_prior(device="cpu", sigma=0.1)
    init.deterministic_orthogonal_(prior, seed=2)
    omitted = GANTrainer(recipe, generator, critic, prior=prior, seed=0)
    real = torch.linspace(-1, 1, 4).reshape(4, 1)
    for trainer in (explicit, omitted):
        trainer.step(real)
        trainer.step(-real)
    saved = explicit.state_dict()
    assert "control_law" not in saved
    _equal(saved, omitted.state_dict())


@pytest.mark.parametrize("law", [law for law in LAWS if law != "none"])
def test_enabled_law_continues_exactly_and_rejects_missing_history(law, tmp_path):
    trainer = _trainer(law)
    real = torch.linspace(-0.5, 0.5, 4).reshape(4, 1)
    assert trainer.state_dict()["control_law"]["packet"]["count"] == 0
    trainer.step(real)
    trainer.step(real.flip(0))
    saved = trainer.state_dict()
    torch.save(saved, tmp_path / "trainer.pt")
    saved = torch.load(tmp_path / "trainer.pt", map_location="cpu", weights_only=True)
    preserved = deepcopy(saved)
    trainer.step(real + 0.25)
    expected = trainer.state_dict()
    restored = _trainer(law)
    restored.step(real + 3)
    restored.load_state_dict(saved)
    _equal(saved, restored.state_dict())
    restored.step(real + 0.25)
    _equal(expected, restored.state_dict())
    _equal(saved, preserved)
    missing = deepcopy(saved)
    del missing["control_law"]
    with pytest.raises(ValueError, match="control law history"):
        restored.load_state_dict(missing)
    _equal(expected, restored.state_dict())


def test_caller_owned_toys_and_negative_rms_history_are_refused():
    from benchmarks.toy_audit import api_contract
    from particlegan.control_law import ControlLaw

    law = ControlLaw("lead")
    state = law.state_dict()
    state["packet"]["rms2"] = -1.0
    with pytest.raises(ValueError, match="RMS history"):
        law.load_state_dict(state)
    case = api_contract.discover()["api-model-ae-reconstruction"]
    with pytest.raises(api_contract.UnsupportedRecipeOverrides, match="only inside GANTrainer"):
        api_contract.build(case, recipe=dataclasses.replace(api_contract.build(case).recipe, control_law="pid"))

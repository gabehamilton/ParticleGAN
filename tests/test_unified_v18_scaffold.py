"""Scaffold, invariant, Forge-wiring, and fresh-process continuation tests for ``unified_v18``."""
from __future__ import annotations

import ast
import copy
from dataclasses import asdict, fields
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import torch
from torch import nn
import torch.autograd.forward_ad as fwAD

import particlegan as pg
from experiments.forge import adapters, clockfree, planning, techniques, views
from lib.toy_models import SimpleMLPDiscriminator, SimpleMLPGenerator
from particlegan import (
    DEFAULT_RECIPE,
    GANTrainer,
    MoGParticlePrior,
    Recipe,
    UnifiedV18CondFiberBank,
    UnifiedV18StepRecord,
    get_recipe,
    get_recipe_fields,
    init,
)
from particlegan._unified_v18.critic import _compute_critic_spatial_cap, _etc_splitmix_randn

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_trainer(
    recipe_name: str,
    *,
    seed: int = 0,
    z_dim: int = 2,
    num_particles: int = 32,
    total_steps: int = 100,
) -> GANTrainer:
    gen = SimpleMLPGenerator(z_dim=z_dim, hidden_dim=32, n_hidden=2, out_dim=2)
    disc = SimpleMLPDiscriminator(in_dim=2, hidden_dim=32, n_hidden=2, fourier=2)
    prior = MoGParticlePrior(num_particles=num_particles, z_dim=z_dim, sigma=0.05)
    init.deterministic_orthogonal_(gen, seed=seed)
    init.deterministic_orthogonal_(disc, seed=seed + 1)
    init.deterministic_orthogonal_(prior, seed=seed + 2)
    recipe = get_recipe(recipe_name).replace(
        z_dim=z_dim,
        num_particles=num_particles,
        prior_kind="mog",
        total_steps=total_steps,
    )
    return GANTrainer(recipe, gen, disc, prior=prior, seed=seed)


def _assert_state_equal(a: dict, b: dict, path: str = "") -> None:
    assert set(a.keys()) == set(b.keys()), f"key mismatch at {path}: {set(a)} != {set(b)}"
    for key in a:
        va, vb = a[key], b[key]
        sub = f"{path}.{key}" if path else str(key)
        if isinstance(va, torch.Tensor):
            assert isinstance(vb, torch.Tensor), f"type mismatch at {sub}"
            assert va.dtype == vb.dtype and va.shape == vb.shape, f"meta mismatch at {sub}"
            assert torch.equal(va, vb), f"tensor mismatch at {sub}: max_diff={(va - vb).abs().max().item()}"
        elif isinstance(va, dict):
            assert isinstance(vb, dict), f"type mismatch at {sub}"
            _assert_state_equal(va, vb, sub)
        elif isinstance(va, list):
            assert isinstance(vb, list) and len(va) == len(vb), f"list mismatch at {sub}"
            for i, (xa, xb) in enumerate(zip(va, vb)):
                if isinstance(xa, torch.Tensor):
                    assert torch.equal(xa, xb), f"list tensor mismatch at {sub}[{i}]"
                elif isinstance(xa, dict):
                    _assert_state_equal(xa, xb, f"{sub}[{i}]")
                else:
                    assert xa == xb, f"list item mismatch at {sub}[{i}]: {xa!r} != {xb!r}"
        else:
            assert va == vb, f"value mismatch at {sub}: {va!r} != {vb!r}"


def test_unified_v18_preset_idea_and_exports():
    assert DEFAULT_RECIPE == "unified_v20"
    assert len(fields(Recipe)) == 196
    assert get_recipe_fields("unified_v18") == asdict(get_recipe("unified_v18"))

    idea = json.loads((REPO_ROOT / "configs/forge/ideas/unified-v18.json").read_text())
    assert idea["schema_version"] == 3
    assert idea["id"] == "unified-v18"
    assert idea["parent"] == "unified-v17"
    assert idea["trainer_family"] == "unified"

    actual = json.loads(json.dumps(asdict(get_recipe("unified_v18"))))
    for field, value in idea["recipe_overrides"].items():
        if field != "name":
            assert actual[field] == value, f"recipe field mismatch on {field}"

    assert actual["optimizer_family"] == "unified_v18_equil"
    assert actual["critic_formulation"] == "unified_v18"
    assert actual["prior_regularizer"] == "unified_v18"
    assert actual["rhbi_self_coupling"] == "feydy_atomic_v18"

    for export_name in (
        "UnifiedV18CondFiberBank",
        "UnifiedV18CouplingLoss",
        "UnifiedV18CriticAdam",
        "UnifiedV18CriticPenalty",
        "UnifiedV18GANLoss",
        "UnifiedV18Optimizer",
        "UnifiedV18PriorRegularizer",
        "UnifiedV18StepRecord",
        "bind_unified_v18_record",
        "record_unified_v18_generator_probe",
    ):
        assert hasattr(pg, export_name), f"missing top-level export {export_name}"


def test_unified_v18_drops_caller_ema_critic():
    gen = SimpleMLPGenerator(z_dim=2, hidden_dim=16, n_hidden=1, out_dim=2)
    disc = SimpleMLPDiscriminator(in_dim=2, hidden_dim=16, n_hidden=1, fourier=2)
    prior = MoGParticlePrior(num_particles=16, z_dim=2, sigma=0.05)

    for opt_family in ("unified_v18_equil", "formulation", "adam"):
        recipe = get_recipe("unified_v18").replace(
            z_dim=2,
            num_particles=16,
            optimizer_family=opt_family,
            optimizer_smoothing=(0.0 if opt_family in ("formulation", "adam") else 0.0061),
            constraint_geometry_mode=("none" if opt_family in ("formulation", "adam") else "direction_blend"),
        )
        _, opt_d = recipe.make_optimizers(gen, disc, prior, ema_critic=copy.deepcopy(disc))
        assert opt_d.ema_critic is None, f"ema_critic was retained for optimizer_family={opt_family}"
        assert "ema" not in opt_d.state_dict()
        assert isinstance(opt_d.record.cond_fiber_bank, UnifiedV18CondFiberBank)


def test_unified_v18_schema_rejects_v17_and_tampered_packets():
    t17 = _make_trainer("unified_v17", seed=0)
    t18 = _make_trainer("unified_v18", seed=0)
    # Cross-version checkpoint must be rejected (strict schema isolation)
    try:
        t18.opt_d.record.load_state_dict(t17.opt_d.record.state_dict())
    except ValueError:
        pass
    else:
        raise AssertionError("unified_v18 observer record must reject unified_v17 packet")

    # UnifiedV18StepRecord rejects missing/invalid etc_phase and wrong formulation tag
    rec = UnifiedV18StepRecord()
    valid = rec.state_dict()
    assert valid["formulation"] == "unified_v18"
    assert "etc_phase" in valid["unified_v18"]

    bad_form = copy.deepcopy(valid)
    bad_form["formulation"] = "unified_v17"
    try:
        rec.load_state_dict(bad_form)
    except ValueError:
        pass
    else:
        raise AssertionError("UnifiedV18StepRecord must reject non-unified_v18 formulation")

    for bad_phase in (-0.1, 1.0, float("nan"), float("inf"), True):
        tampered = copy.deepcopy(valid)
        tampered["unified_v18"]["etc_phase"] = bad_phase
        try:
            rec.load_state_dict(tampered)
        except ValueError:
            pass
        else:
            raise AssertionError(f"UnifiedV18StepRecord must reject etc_phase={bad_phase!r}")

    for bad_rt in (-1.1, 1.1, float("nan"), float("inf"), True):
        tampered = copy.deepcopy(valid)
        tampered["unified_v18"]["ema_rt"] = bad_rt
        try:
            rec.load_state_dict(tampered)
        except ValueError:
            pass
        else:
            raise AssertionError(f"UnifiedV18StepRecord must reject ema_rt={bad_rt!r}")

    for bad_pm in (-0.1, 1.1, float("nan"), float("inf"), True):
        tampered = copy.deepcopy(valid)
        tampered["unified_v18"]["p_mem"] = bad_pm
        try:
            rec.load_state_dict(tampered)
        except ValueError:
            pass
        else:
            raise AssertionError(f"UnifiedV18StepRecord must reject p_mem={bad_pm!r}")


def test_unified_v18_etc_invariants_and_hygiene():
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)

    # 1. SplitMix64 Box-Muller determinism & zero global RNG pollution
    cpu_before = torch.get_rng_state()
    py_before = random.getstate()
    z1 = _etc_splitmix_randn((32, 32), 0.3712, 0, torch.device("cpu"))
    z2 = _etc_splitmix_randn((32, 32), 0.3712, 0, torch.device("cpu"))
    z3 = _etc_splitmix_randn((32, 32), 0.3712, 1, torch.device("cpu"))
    assert torch.equal(z1, z2)
    assert not torch.equal(z1, z3)
    assert torch.equal(cpu_before, torch.get_rng_state())
    assert py_before == random.getstate()

    # 2. 2D-vs-4D reshape parity, duplicate-atom guard, clustered guard, fwAD dual guard, & clean capture hygiene
    disc_4d = nn.Sequential(nn.Flatten(), nn.Linear(3 * 8 * 8, 1))
    disc_2d = copy.deepcopy(disc_4d)
    gen_dummy = nn.Linear(4, 3 * 8 * 8)
    prior_dummy = MoGParticlePrior(num_particles=16, z_dim=4, sigma=0.05)
    recipe = get_recipe("unified_v18").replace(
        z_dim=4, num_particles=16, prior_kind="mog", training_precision="float32", total_steps=50
    )
    _, opt_d4 = recipe.make_optimizers(gen_dummy, disc_4d, prior_dummy)
    _, opt_d2 = recipe.make_optimizers(gen_dummy, disc_2d, prior_dummy)
    rec4, rec2 = opt_d4.record, opt_d2.record
    rec4.ema_push_res = 0.10
    rec2.ema_push_res = 0.10

    g = torch.Generator().manual_seed(77)
    x4 = torch.randn(16, 3, 8, 8, generator=g)
    x2 = x4.reshape(16, -1).clone()

    # Semantic control: p_mem == 0.0 (non-overfitting) keeps ETC completely inactive (0 cdist overhead)
    rec4.p_mem = 0.0
    rec2.p_mem = 0.0
    rec4.prepare_step_etc(x4)
    rec2.prepare_step_etc(x2)
    assert (not rec4._etc_active) and (not rec2._etc_active)
    rec4.p_mem = 1.0
    rec2.p_mem = 1.0

    # Global RNG check across prepare_step_etc + forward
    cpu_before = torch.get_rng_state()
    py_before = random.getstate()
    rec4.prepare_step_etc(x4)
    rec2.prepare_step_etc(x2)
    assert rec4._etc_active and rec2._etc_active
    assert float(rec4._etc_eff_rho.item()) > 0.50
    assert torch.allclose(rec4._etc_eff_rho, rec2._etc_eff_rho, atol=1e-6, rtol=1e-6)

    seen_4: list[torch.Tensor] = []
    seen_2: list[torch.Tensor] = []
    h4 = disc_4d[0].register_forward_pre_hook(lambda _m, inp: seen_4.append(inp[0].detach().clone()))
    h2 = disc_2d[0].register_forward_pre_hook(lambda _m, inp: seen_2.append(inp[0].detach().clone()))
    try:
        out4 = disc_4d(x4)
        out2 = disc_2d(x2)
        assert torch.allclose(seen_4[0].reshape(16, -1), seen_2[0], atol=1e-6, rtol=1e-6)
        assert torch.allclose(out4, out2, atol=1e-5, rtol=1e-5)
        # Perturbation is nonzero on high-r_nn continuous data
        assert float((seen_4[0] - x4).abs().max().item()) > 1e-3
        # Law 2 fwAD live capture pairs D(x_tilde) with its exact perturbed endpoint x_tilde,
        # while Law 3 t1c OT capture receives clean raw_x (zero tangent noise leak into OT coupling!).
        assert rec4._live_captures and torch.equal(rec4._live_captures[-1][3], seen_4[0])
        t1c_entry = next(iter(rec4._capture_ring.values()))
        assert torch.equal(t1c_entry[0].detach(), x4)

        # fwAD dual-tensor guard: dual forward MUST NOT be perturbed by ETC
        with fwAD.dual_level():
            tangent = torch.randn(x4.shape, generator=g)
            x_dual = fwAD.make_dual(x4, tangent)
            _ = disc_4d(x_dual)
            p_seen, t_seen = fwAD.unpack_dual(seen_4[-1])
            assert torch.equal(p_seen, x4)
            assert t_seen is None or torch.equal(t_seen, tangent)
    finally:
        h4.remove()
        h2.remove()
        rec4.clear_step_etc()
        rec2.clear_step_etc()
    assert torch.equal(cpu_before, torch.get_rng_state())
    assert py_before == random.getstate()

    # O(d) orthogonal rotation equivariance on flat dim <= 8192: Q @ delta(x) == delta(Q @ x)
    q_mat, _ = torch.linalg.qr(torch.randn(16, 16, generator=torch.Generator().manual_seed(11)))
    x_rot_base = torch.randn(12, 16, generator=torch.Generator().manual_seed(12))
    x_rot_q = x_rot_base @ q_mat.T
    d_lin_a = nn.Linear(16, 1)
    d_lin_b = copy.deepcopy(d_lin_a)
    _, opt_ra = recipe.make_optimizers(nn.Linear(4, 16), d_lin_a, prior_dummy)
    _, opt_rb = recipe.make_optimizers(nn.Linear(4, 16), d_lin_b, prior_dummy)
    opt_ra.record.ema_push_res = 0.10
    opt_rb.record.ema_push_res = 0.10
    opt_ra.record.p_mem = 1.0
    opt_rb.record.p_mem = 1.0
    opt_ra.record.prepare_step_etc(x_rot_base)
    opt_rb.record.prepare_step_etc(x_rot_q)
    seen_a: list[torch.Tensor] = []
    seen_b: list[torch.Tensor] = []
    ha = d_lin_a.register_forward_pre_hook(lambda _m, inp: seen_a.append(inp[0].detach().clone()))
    hb = d_lin_b.register_forward_pre_hook(lambda _m, inp: seen_b.append(inp[0].detach().clone()))
    try:
        _ = d_lin_a(x_rot_base)
        _ = d_lin_b(x_rot_q)
        delta_a = seen_a[0] - x_rot_base
        delta_b = seen_b[0] - x_rot_q
        assert float(delta_a.abs().max().item()) > 1e-3
        assert torch.allclose(delta_a @ q_mat.T, delta_b, atol=1e-5, rtol=1e-5)
    finally:
        ha.remove()
        hb.remove()
        opt_ra.record.clear_step_etc()
        opt_rb.record.clear_step_etc()

    # Duplicate-atom guard (discrete codebook / ByteGAN): dup_frac > 0.05 -> eff_rho == 0.0
    atoms = torch.randn(4, 3, 8, 8, generator=torch.Generator().manual_seed(9))
    x_dup = atoms[torch.arange(16) % 4]
    rec4.prepare_step_etc(x_dup)
    assert float(rec4._etc_eff_rho.item()) == 0.0
    rec4.clear_step_etc()

    # Law 2.3 Stage-2 Resolution-Invariant Per-Coordinate Scale-Covariant R1 floor invariants:
    # (a) narrow/MLP critic (_critic_spatial_cap == 0.0) -> identically 0.0 even at p_mem == 1.0;
    # (b) Stage-1 p_mem <= 0.25 -> identically 0.0; (c) collapsed |ema_margin| <= 0.30 -> identically 0.0;
    # (d) img_floor == 0.0 negative control -> identically 0.0;
    # (e) wide spatial critic (_critic_spatial_cap == 1.0) at p_mem == 1.0 -> exact scale invariance
    #     (x -> 10*x with D_s(10*x)=D(x)), translation invariance (x -> x+5), and resolution invariance (32^2 vs 64^2).
    pen_v18 = recipe.make_critic_penalty(opt_d4)
    reg_v18 = pen_v18.regularizer
    s_base = torch.tensor(0.25, dtype=torch.float32)
    var_x4 = x4.detach().float().reshape(16, -1).var(dim=0, unbiased=False).mean()
    var_shift = (x4 + 5.0).detach().float().reshape(16, -1).var(dim=0, unbiased=False).mean()
    var_scaled = (x4 * 10.0).detach().float().reshape(16, -1).var(dim=0, unbiased=False).mean()
    assert float(rec4._critic_spatial_cap) == 0.0
    rec4.ema_push_res = 0.10
    rec4.ema_margin = 1.0
    rec4.margin_initialized = True
    rec4.grad_sq_initialized = False
    rec4.p_mem = 1.0
    lam_narrow = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_x4)
    assert math.isclose(float(lam_narrow.item()), 0.005, rel_tol=1e-5, abs_tol=1e-6)
    rec4._critic_spatial_cap = 1.0
    rec4.grad_sq_initialized = False
    rec4.p_mem = 0.20
    lam_stage1 = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_x4)
    assert math.isclose(float(lam_stage1.item()), 0.005, rel_tol=1e-5, abs_tol=1e-6)
    rec4.grad_sq_initialized = False
    rec4.p_mem = 1.0
    rec4.ema_margin = 0.20
    lam_low_margin = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_x4)
    assert math.isclose(float(lam_low_margin.item()), 0.005, rel_tol=1e-5, abs_tol=1e-6)
    rec4.ema_margin = 1.0
    rec4.grad_sq_initialized = False
    lam_flat = reg_v18._compute_zero_jensen_hill_lambda(torch.tensor(1e-4, dtype=torch.float32), img_floor=0.005, coord_var=var_x4)
    assert math.isclose(float(lam_flat.item()), 0.005, rel_tol=1e-5, abs_tol=1e-6)
    lam_neg = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.0, coord_var=var_x4)
    assert float(lam_neg.item()) == 0.0
    rec4.grad_sq_initialized = False
    lam_act = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_x4)
    rec4.grad_sq_initialized = False
    lam_shift = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_shift)
    rec4.grad_sq_initialized = False
    lam_scaled = reg_v18._compute_zero_jensen_hill_lambda(s_base * 0.01, img_floor=0.005, coord_var=var_scaled)
    assert 0.05 < float(lam_act.item()) < 1.0
    assert math.isclose(float(lam_act.item()), float(lam_shift.item()), rel_tol=1e-5, abs_tol=1e-6)
    # Exact scale invariance of the covariant term: (lam_cov(s*x) * ||grad(s*x)||^2) == (lam_cov(x) * ||grad(x)||^2)
    e_base = (float(lam_act.item()) - 0.005) * float(s_base.item())
    e_scaled = (float(lam_scaled.item()) - 0.005) * float((s_base * 0.01).item())
    assert math.isclose(e_base, e_scaled, rel_tol=1e-4, abs_tol=1e-6)
    # Resolution invariance: 32x32 vs 64x64 at identical per-coordinate variance produce identical cov_floor (no O(C*H*W) blowup)
    g_res = torch.Generator().manual_seed(88)
    x32 = torch.randn(8, 3, 32, 32, generator=g_res)
    x64 = torch.randn(8, 3, 64, 64, generator=g_res)
    x32 = (x32 - x32.mean(dim=0, keepdim=True)) / x32.reshape(8, -1).var(dim=0, unbiased=False).mean().sqrt()
    x64 = (x64 - x64.mean(dim=0, keepdim=True)) / x64.reshape(8, -1).var(dim=0, unbiased=False).mean().sqrt()
    var_32 = x32.reshape(8, -1).var(dim=0, unbiased=False).mean()
    var_64 = x64.reshape(8, -1).var(dim=0, unbiased=False).mean()
    rec4.grad_sq_initialized = False
    lam_32 = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_32)
    rec4.grad_sq_initialized = False
    lam_64 = reg_v18._compute_zero_jensen_hill_lambda(s_base, img_floor=0.005, coord_var=var_64)
    assert math.isclose(float(lam_32.item()), float(lam_64.item()), rel_tol=1e-5, abs_tol=1e-6)
    rec4._critic_spatial_cap = 0.0

    # Symmetric ADA p_mem unwind (no 80k-step one-way latch) & collapsed-margin relaxation controls:
    rec_ada = UnifiedV18StepRecord()
    rec_ada.ema_push_res = 0.10
    rec_ada.ema_margin = 0.90
    rec_ada.margin_initialized = True
    rec_ada.ema_rt = 0.0
    rec_ada.p_mem = 1.0
    r_zero_rt = torch.tensor([[1.0], [1.0], [-0.1], [-0.1]], dtype=torch.float32)
    f_zero_rt = torch.tensor([[-1.0], [-1.0], [0.1], [0.1]], dtype=torch.float32)
    for _ in range(400):
        rec_ada.observe_margin_and_scale(r_zero_rt, f_zero_rt)
    assert rec_ada.p_mem < 0.05, f"expected p_mem to unwind cleanly within 400 steps, got {rec_ada.p_mem}"

    rec_flat = UnifiedV18StepRecord()
    rec_flat.ema_push_res = 0.10
    rec_flat.ema_margin = 0.05
    rec_flat.margin_initialized = True
    rec_flat.ema_rt = 1.0
    rec_flat.p_mem = 1.0
    r_flat_m = torch.full((4, 1), 0.025, dtype=torch.float32)
    f_flat_m = torch.full((4, 1), -0.025, dtype=torch.float32)
    for _ in range(300):
        rec_flat.observe_margin_and_scale(r_flat_m, f_flat_m)
    assert rec_flat.p_mem < 0.10, f"expected collapsed-margin relaxation of p_mem, got {rec_flat.p_mem}"

    # Midpoint-centered shift-invariance of r_t & p_mem (ConvNeXt 55k blind-spot fix):
    # Asymmetric offset (D_real=+0.144+-0.834, D_fake=-1.471+-0.602, mid=-0.6635) yields identical ema_rt & p_mem
    # across arbitrary constant shifts D -> D + c, engages p_mem cleanly on genuine memorization, and stays 0.0 on
    # shifted equal-distribution logits.
    g_mem = torch.Generator().manual_seed(202612)
    r_asym = 0.144 + 0.834 * torch.randn((256, 1), generator=g_mem)
    f_asym = -1.471 + 0.602 * torch.randn((256, 1), generator=g_mem)
    rec_base = UnifiedV18StepRecord()
    rec_shift = UnifiedV18StepRecord()
    for rec_m in (rec_base, rec_shift):
        rec_m.ema_push_res = 0.10
        rec_m.ema_margin = 1.615
        rec_m.margin_initialized = True
    for _ in range(600):
        rec_base.observe_margin_and_scale(r_asym, f_asym)
        rec_shift.observe_margin_and_scale(r_asym + 12.5, f_asym + 12.5)
    assert math.isclose(rec_base.ema_rt, rec_shift.ema_rt, rel_tol=1e-5, abs_tol=1e-5)
    assert math.isclose(rec_base.p_mem, rec_shift.p_mem, rel_tol=1e-5, abs_tol=1e-5)
    assert rec_base.ema_rt > 0.70, f"expected shift-invariant midpoint r_t > 0.70, got {rec_base.ema_rt}"
    assert rec_base.p_mem > 0.25, f"expected p_mem engagement on memorized shifted critic, got {rec_base.p_mem}"

    # Healthy early non-memorizing critic (Tiny/Pure Transformer 2.5k-12.5k: margin ~0.40, ema_rt ~0.68): p_mem stays 0.0.
    rec_early = UnifiedV18StepRecord()
    rec_early.ema_push_res = 0.10
    rec_early.ema_margin = 0.40
    rec_early.margin_initialized = True
    r_early = 0.20 + 0.20 * torch.randn((256, 1), generator=g_mem)
    f_early = -0.20 + 0.20 * torch.randn((256, 1), generator=g_mem)
    for _ in range(300):
        rec_early.observe_margin_and_scale(r_early, f_early)
    assert rec_early.p_mem == 0.0, f"healthy early modest-margin critic falsely engaged p_mem={rec_early.p_mem}"

    # Negative control: shifted equal-distribution logits (zero separation) keep p_mem == 0.0.
    rec_eq_shift = UnifiedV18StepRecord()
    rec_eq_shift.ema_push_res = 0.10
    rec_eq_shift.ema_margin = 0.80
    rec_eq_shift.margin_initialized = True
    z_same = -2.0 + torch.randn((256, 1), generator=g_mem)
    for _ in range(100):
        rec_eq_shift.observe_margin_and_scale(z_same, z_same.flip(0))
    assert abs(rec_eq_shift.ema_rt) < 1e-6 and rec_eq_shift.p_mem == 0.0

    # Depthwise ConvNeXt spatial capacity detection: wide depthwise 7x7 + 1x1 -> 1.0, narrow -> 0.0
    convnext_wide = nn.Sequential(
        nn.Conv2d(3, 128, 4, stride=2, padding=1),
        nn.Conv2d(128, 128, 7, padding=3, groups=128),
        nn.Conv2d(128, 512, 1),
        nn.Conv2d(512, 128, 1),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(128, 1),
    )
    convnext_narrow = nn.Sequential(
        nn.Conv2d(3, 48, 4, stride=2, padding=1),
        nn.Conv2d(48, 48, 7, padding=3, groups=48),
        nn.Conv2d(48, 192, 1),
        nn.Conv2d(192, 48, 1),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(48, 1),
    )
    assert math.isclose(_compute_critic_spatial_cap(convnext_wide), 1.0, abs_tol=1e-6)
    assert math.isclose(_compute_critic_spatial_cap(convnext_narrow), 0.0, abs_tol=1e-6)

    # Law 4.1 Stage-2 gain-preserving spatial critic capacity control (ZERO shrink-to-zero WD):
    # (a) non-spatial MLPs, narrow critics (max_spatial_m <= 48), and p_mem <= 0.28 stay untouched;
    # (b) wide spatial critics (max_spatial_m >= 128) at p_mem == 1.0 shift spatial Conv2d m_g exponent
    #     while preserving unit-gain weight norms (zero norm collapse) and 0 B/param opt_d state.
    wide_d = nn.Sequential(
        nn.Conv2d(3, 64, 3, padding=1),
        nn.SiLU(),
        nn.Conv2d(64, 128, 3, stride=2, padding=1),
        nn.SiLU(),
        nn.Conv2d(128, 128, 3, stride=2, padding=1),
        nn.SiLU(),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(128, 1),
    )
    narrow_d = nn.Sequential(
        nn.Conv2d(3, 24, 3, padding=1),
        nn.SiLU(),
        nn.Conv2d(24, 48, 3, stride=2, padding=1),
        nn.SiLU(),
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(48, 1),
    )
    init.deterministic_orthogonal_(wide_d, seed=3)
    init.deterministic_orthogonal_(narrow_d, seed=4)
    for is_wide, mod_proto in ((True, wide_d), (False, narrow_d)):
        mod_dom = copy.deepcopy(mod_proto)
        mod_off = copy.deepcopy(mod_proto)
        mod_pm0 = copy.deepcopy(mod_proto)
        _, opt_dom = recipe.make_optimizers(gen_dummy, mod_dom, prior_dummy)
        _, opt_off = recipe.make_optimizers(gen_dummy, mod_off, prior_dummy)
        _, opt_pm0 = recipe.make_optimizers(gen_dummy, mod_pm0, prior_dummy)
        for opt_c, mod_c, em, pm in (
            (opt_dom, mod_dom, 0.50, 1.0),
            (opt_off, mod_off, -0.10, 1.0),
            (opt_pm0, mod_pm0, 0.50, 0.0),
        ):
            opt_c.record.ema_push_res = 0.10
            opt_c.record.ema_margin = em
            opt_c.record.margin_initialized = True
            opt_c.record.p_mem = pm
            opt_c.zero_grad()
            mod_c(x4).square().mean().backward()
            opt_c.step()
        # Zero tensor state on every multi-element weight (Conv2d & Linear weights -> 0 B/param)
        for p_c, st in opt_dom.state.items():
            if isinstance(p_c, torch.Tensor) and p_c.numel() > 1 and isinstance(st, dict):
                tb = sum(v.numel() * v.element_size() for v in st.values() if isinstance(v, torch.Tensor))
                assert tb == 0, f"multi-element critic weight allocated {tb} tensor state bytes"
        # Non-overfitting (p_mem == 0) is strictly identical to off-gate (zero unrequested perturbation)
        for p_pm0, p_off in zip(mod_pm0.parameters(), mod_off.parameters()):
            assert torch.equal(p_pm0, p_off)
        # Wide spatial critic shifts spatial Conv2d step ratio without collapsing readout/conv norm; narrow stays untouched
        conv_dom = mod_dom[2].weight.detach()
        conv_off = mod_off[2].weight.detach()
        head_dom = mod_dom[-1].weight.detach()
        head_off = mod_off[-1].weight.detach()
        if is_wide:
            assert not torch.equal(conv_dom, conv_off), "wide spatial Conv2d m_g shift must activate at p_mem=1.0"
            assert float(conv_dom.norm().item()) >= 0.95 * float(mod_proto[2].weight.detach().norm().item())
            assert torch.equal(head_dom, head_off), "zero shrink-to-zero WD on readout head"
        else:
            assert torch.equal(conv_dom, conv_off)
            assert torch.equal(head_dom, head_off)


def test_unified_v18_step_determinism_and_fresh_process_continuation():
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)

    t18_a = _make_trainer("unified_v18", seed=0)
    t18_b = _make_trainer("unified_v18", seed=0)

    gen_rng = torch.Generator().manual_seed(12345)
    batches = [torch.randn(32, 2, generator=gen_rng) for _ in range(6)]

    for step_idx in range(3):
        out_a = t18_a.step(batches[step_idx], collect_stats=True)
        out_b = t18_b.step(batches[step_idx], collect_stats=True)
        assert set(out_a.keys()) == set(out_b.keys())
        for key in out_a:
            if key == "penalty_stats":
                continue
            va, vb = out_a[key], out_b[key]
            if isinstance(va, torch.Tensor):
                assert torch.equal(va, vb), f"step {step_idx + 1} mismatch on {key}"
            else:
                assert va == vb, f"step {step_idx + 1} mismatch on {key}"

    # Fresh-process subprocess continuation across active ETC + Law 4.1 dominance boundary on wide spatial Conv2d critic
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        ckpt_path = tmp / "ckpt.pt"
        ref_path = tmp / "ref.pt"
        res_path = tmp / "res.pt"
        batches_path = tmp / "batches.pt"

        # 8 batches of high-r_nn 16x16x3 images so ETC is active once ema_push_res < 0.35
        bg = torch.Generator().manual_seed(2026)
        img_batches = [torch.randn(8, 3, 8, 8, generator=bg) for _ in range(8)]
        torch.save(img_batches, batches_path)

        driver = f"""
import sys, torch
from torch import nn
from pathlib import Path
from particlegan import GANTrainer, MoGParticlePrior, get_recipe, init

torch.use_deterministic_algorithms(True)
torch.set_num_threads(1)

def make_spatial_trainer(seed=0):
    gen = nn.Sequential(nn.Linear(4, 16), nn.Unflatten(1, (1, 4, 4)), nn.ConvTranspose2d(1, 3, 4, stride=2, padding=1))
    disc = nn.Sequential(
        nn.Conv2d(3, 64, 3, padding=1), nn.SiLU(),
        nn.Conv2d(64, 128, 3, stride=2, padding=1), nn.SiLU(),
        nn.Conv2d(128, 128, 3, stride=2, padding=1), nn.SiLU(),
        nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(128, 1),
    )
    prior = MoGParticlePrior(num_particles=16, z_dim=4, sigma=0.05)
    init.deterministic_orthogonal_(gen, seed=seed)
    init.deterministic_orthogonal_(disc, seed=seed + 1)
    init.deterministic_orthogonal_(prior, seed=seed + 2)
    recipe = get_recipe("unified_v18").replace(
        z_dim=4, num_particles=16, prior_kind="mog", training_precision="float32", total_steps=50
    )
    return GANTrainer(recipe, gen, disc, prior=prior, seed=seed)

mode = sys.argv[1]
batches = torch.load({str(batches_path)!r}, weights_only=True)
if mode == "ref":
    tr = make_spatial_trainer(seed=0)
    # Seed record into active ETC + Law 4.1 dominance boundary on step 4 -> step 5 transition
    for i in range(4):
        tr.step(batches[i])
    tr.opt_d.record.ema_push_res = 0.12
    tr.opt_d.record.ema_margin = 0.45
    tr.opt_d.record.margin_initialized = True
    tr.opt_d.record.ema_rt = 0.42
    tr.opt_d.record.p_mem = 0.75
    torch.save(tr.state_dict(), {str(ckpt_path)!r})
    for i in range(4, 8):
        tr.step(batches[i])
    assert tr.opt_d.record.etc_phase > 0.0
    assert tr.opt_d.record.p_mem > 0.0
    torch.save({{"G": tr.G.state_dict(), "D": tr.D.state_dict(), "prior": tr.prior.state_dict(),
                 "opt_g": tr.opt_g.state_dict(), "opt_d": tr.opt_d.state_dict()}}, {str(ref_path)!r})
else:
    tr = make_spatial_trainer(seed=99)
    tr.load_state_dict(torch.load({str(ckpt_path)!r}, weights_only=False))
    for i in range(4, 8):
        tr.step(batches[i])
    torch.save({{"G": tr.G.state_dict(), "D": tr.D.state_dict(), "prior": tr.prior.state_dict(),
                 "opt_g": tr.opt_g.state_dict(), "opt_d": tr.opt_d.state_dict()}}, {str(res_path)!r})
"""
        p1 = subprocess.run([sys.executable, "-c", driver, "ref"], cwd=str(REPO_ROOT), capture_output=True, text=True)
        assert p1.returncode == 0, f"ref subprocess failed:\n{p1.stdout}\n{p1.stderr}"
        p2 = subprocess.run([sys.executable, "-c", driver, "resume"], cwd=str(REPO_ROOT), capture_output=True, text=True)
        assert p2.returncode == 0, f"resume subprocess failed:\n{p2.stdout}\n{p2.stderr}"

        ref_state = torch.load(ref_path, weights_only=False)
        res_state = torch.load(res_path, weights_only=False)
        for key in ("G", "D", "prior", "opt_g", "opt_d"):
            _assert_state_equal(ref_state[key], res_state[key], key)


def test_unified_v18_no_forbidden_primitives_and_forge_wiring():
    forbidden_attrs = {"svd", "svdvals", "eigh", "eigvalsh", "pinv"}
    v18_dir = REPO_ROOT / "particlegan/_unified_v18"
    py_files = sorted(v18_dir.glob("*.py"))
    assert {p.name for p in py_files} >= {
        "__init__.py",
        "atomic.py",
        "bank.py",
        "charts.py",
        "critic.py",
        "fibers.py",
        "loss.py",
        "obs_metric.py",
        "optimizer.py",
        "penalty.py",
        "prior.py",
    }
    for path in py_files:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in forbidden_attrs, f"forbidden {node.func.attr} in {path.name}:{node.lineno}"
                if node.func.attr == "grad" and isinstance(node.func.value, ast.Attribute):
                    assert node.func.value.attr != "autograd", f"forbidden autograd.grad in {path.name}:{node.lineno}"

    idea = planning.load_idea(REPO_ROOT, "unified-v18")
    recipe = get_recipe("unified_v18")
    sig = techniques.technique_signature(recipe)
    assert sig["mechanisms"]["unified_v18_equil_optimizer"] is True
    assert sig["mechanisms"]["unified_v18_pullback"] is True

    audit = clockfree.source_audit(asdict(recipe), {})
    for name in (
        "atomic.py",
        "bank.py",
        "charts.py",
        "critic.py",
        "fibers.py",
        "loss.py",
        "obs_metric.py",
        "optimizer.py",
        "penalty.py",
        "prior.py",
    ):
        assert f"particlegan/_unified_v18/{name}" in audit["source_sha256"]

    tasks = views.load_tasks(REPO_ROOT)
    for tid in (
        "cap_finite_sample_critic_memorization",
        "cap_curved_normal_dissipation",
        "cap_temporal_shock_and_cold_wakeup",
        "cap_pure_adversarial_rotation",
        "fl_law1_highd_rank_d32_v2",
        "fl_law2_deriv_smooth_vit",
    ):
        assert adapters.adapter_preflight(tasks[tid], idea, root=REPO_ROOT) == [], f"preflight blocked on {tid}"

    proc = subprocess.run(
        [sys.executable, "-m", "experiments.forge", "validate"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"forge validate failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"


def test_unified_v18_gen_func_gain_recovery_escapes_floor_and_preserves_stiff_guards():
    """Generator ema_func_gain tracks smooth ~0.05 nets without stiff_gate self-lock while guarding severe overshoot."""
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)

    eye4 = torch.eye(4, dtype=torch.float32)
    x_p = torch.ones((4, 4), dtype=torch.float32)

    def _run_probe_steps(
        *,
        lr_g: float,
        steps: int,
        init_fg: float = 0.05,
        s_therm: float = 1.0,
        ema_push_res: float = 0.10,
        ema_margin: float = 0.80,
        init_flip_cos: float = 0.0,
        noisy_grad: bool = False,
    ) -> tuple[float, float, float, float, bool]:
        g_lin = nn.Linear(4, 4, bias=False)
        d_dummy = nn.Linear(4, 1, bias=False)
        prior = MoGParticlePrior(num_particles=16, z_dim=4, sigma=0.05)
        recipe = get_recipe("unified_v18").replace(
            lr=lr_g,
            z_dim=4,
            num_particles=16,
            prior_kind="mog",
            optimizer_smoothing=0.0,
            constraint_geometry_mode="none",
            training_precision="float32",
            total_steps=100,
        )
        opt_g, opt_d = recipe.make_optimizers(g_lin, d_dummy, prior)
        rec = opt_d.record
        rec.ema_data_scale = 2.0  # coord_scale = 2.0 / sqrt(4) = 1.0
        rec.ema_push_res = ema_push_res
        rec.ema_margin = ema_margin
        rec.margin_initialized = True
        rec._thermal_scale = s_therm
        opt_g._ema_func_gain = init_fg
        opt_g._ema_flip_cos = init_flip_cos
        g_rng = torch.Generator().manual_seed(31415)
        last_delta_rel = 0.0
        for _ in range(steps):
            with torch.no_grad():
                g_lin.weight.copy_(0.5 * eye4)
                y_pre = g_lin(x_p).float()
            rec._g_probe_cache = (g_lin, (x_p,), {}, y_pre)
            if noisy_grad:
                # Independent orthogonal-like stochastic batches with small positive drift (raw_coh ~ 0.35):
                g_lin.weight.grad = 0.05 * eye4 + torch.randn((4, 4), generator=g_rng)
            else:
                g_lin.weight.grad = eye4.clone()
            opt_g.step()
            with torch.no_grad():
                y_post = g_lin(x_p).float()
                last_delta_rel = float((y_post - y_pre).square().mean().sqrt().item())
        has_m = "m_unit" in opt_g.state[g_lin.weight]
        return (
            float(opt_g._ema_func_gain),
            float(opt_g.current_stiff_gate()),
            float(rec._g_func_gain),
            last_delta_rel,
            has_m,
        )

    # 1. High-headroom regime (Zero-Norm DCGAN 25k: free_ratio = 0.80) escapes deep stiff floor (0.01 -> >0.45):
    fg_hi, sg_hi, pub_hi, _, _ = _run_probe_steps(lr_g=0.061 / 0.80, steps=120, init_fg=0.01)
    assert fg_hi > 0.45, f"expected recovery from 0.01 stiff floor on 0.80 headroom, got {fg_hi}"
    assert sg_hi == 0.0 and math.isclose(pub_hi, fg_hi, rel_tol=1e-5)

    # 2. Moderate-headroom regime (BN-DCGAN 35k: free_ratio = 0.083) escapes deep stiff floor cleanly:
    fg_bn, sg_bn, pub_bn, _, _ = _run_probe_steps(lr_g=0.061 / 0.083, steps=120, init_fg=0.01)
    assert fg_bn > 0.060, f"expected BN-DCGAN recovery cleanly above 0.060, got {fg_bn}"
    assert sg_bn == 0.0 and pub_bn < 0.10, f"expected balanced rec._g_func_gain, got sg={sg_bn}, pub={pub_bn}"

    # 3. Zero-Norm Tiny Transformer regime (natural trust gain ~0.023..0.050, G_flip > 0, noisy grads):
    #    No stiff_gate cliff or coh_eff self-lock -> stays on fast path (0 m_unit) and uses full delta_g_max budget.
    fg_zn, sg_zn, pub_zn, drel_zn, has_m_zn = _run_probe_steps(
        lr_g=0.061 / 0.0229, steps=20, init_fg=0.0229, init_flip_cos=0.110, noisy_grad=True
    )
    assert sg_zn == 0.0 and (not has_m_zn), f"Zero-Norm ~0.023 net must not fire stiff_gate: sg={sg_zn}, has_m={has_m_zn}"
    assert 0.016 < fg_zn < 0.045 and math.isclose(pub_zn, fg_zn, rel_tol=1e-5)
    assert drel_zn > 0.045, f"expected full trust-band step (~0.061), got under-stepped delta_rel={drel_zn}"

    # 4. Severe floor-overshoot regime (ultra-stiff ConvNeXt / 16L MLP: free_ratio = 0.008 << 0.015):
    #    ema_fg drops to <= 0.010, engaging stiff_gate == 1.0 (momentum + coh) while compensating pre_gain so step stays active.
    fg_stiff, sg_stiff, pub_stiff, drel_stiff, has_m_stiff = _run_probe_steps(
        lr_g=0.061 / 0.008, steps=35, init_fg=0.0496, noisy_grad=True
    )
    assert fg_stiff <= 0.010 and sg_stiff == 1.0 and has_m_stiff, (
        f"severe stiff net (free_ratio=0.008) must engage stiff_gate: fg={fg_stiff}, sg={sg_stiff}, has_m={has_m_stiff}"
    )
    assert math.isclose(pub_stiff, 1.0, rel_tol=1e-5)
    assert drel_stiff > 0.030, f"stiff-mode pre_gain compensation should keep step active, got delta_rel={drel_stiff}"

    # 5. Guards: cooled thermal (s_therm < 0.5, both un-stiff & stiff overshoot), period-2 flip, and deep-Nash eq block recovery
    fg_cool, _, _, _, _ = _run_probe_steps(lr_g=0.061 / 0.80, steps=10, init_fg=0.05, s_therm=0.10)
    fg_cool_stiff, _, _, _, _ = _run_probe_steps(lr_g=0.061 / 0.03, steps=10, init_fg=0.01, s_therm=0.10)
    fg_flip, _, _, _, _ = _run_probe_steps(lr_g=0.061 / 0.80, steps=1, init_fg=0.05, init_flip_cos=-0.60)
    fg_eq, _, _, _, _ = _run_probe_steps(lr_g=0.061 / 0.80, steps=10, init_fg=0.05, ema_push_res=0.01, ema_margin=0.001)
    assert fg_cool <= 0.05 and fg_cool_stiff <= 0.01 and fg_flip <= 0.05 and fg_eq <= 0.05

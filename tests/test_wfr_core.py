"""Unit tests & mathematical invariants for the minimal WFR-Core family (<=3,000 LOC)."""

from __future__ import annotations

import ast
from copy import deepcopy
from dataclasses import fields
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import tokenize

import pytest
import torch
from torch import nn

from benchmarks.toy_audit.api_aligned_laws_123 import _penalty_grad_cos_ror_probe
from benchmarks.toy_audit.api_four_laws_123 import ResNetGroupNormViTCritic
from experiments.forge.clockfree import source_audit
from experiments.forge.contracts import validate_idea
from experiments.forge.family_documentation import validate_documentation
from experiments.forge.planning import task_preflight
from experiments.forge.views import load_tasks
from particlegan import (
    DEFAULT_RECIPE,
    Recipe,
    WFRCoreCriticPenalty,
    WFRCoreGANLoss,
    WFRCoreOptimizer,
    WFRCoreState,
    WFRCoreTransport,
    get_recipe,
    get_recipe_fields,
    init,
)
from particlegan._wfr_core import (
    SCHEMA_VERSION,
    attach_wfr_critic_hook,
    co_observed_sq_dist,
    extract_masked_observation,
    fit_cholesky_whitener,
    fp32_quintic_polar_2d,
)
from particlegan._wfr_core.core_math import apply_whitener
from particlegan._wfr_core.potential import _data_eff_var, _data_iso_var
from particlegan._wfr_core.transport import _det_spatial_pool4, _extract_critic_dirs, _fit_local_pt_frame

ROOT = Path(__file__).resolve().parents[1]
WFR_DIR = ROOT / "particlegan" / "_wfr_core"
ALLOWED_DAG = {
    "core_math": set(),
    "state": {"core_math"},
    "potential": {"core_math", "state"},
    "transport": {"core_math", "state"},
    "optimizer": {"core_math", "state"},
    "loss": {"core_math", "state", "transport"},
    "__init__": {"core_math", "state", "potential", "transport", "optimizer", "loss"},
}
FORBIDDEN_OPS = frozenset({"svd", "svdvals", "eigh", "eigvalsh", "pinv", "compile"})
FORBIDDEN_IMPORTS = frozenset({
    "_axiom", "_axiom_v7", "_unified_v4", "_unified_v11", "_unified_v15", "_minimal",
    "_bispf", "_empf", "_rhbi", "_t1_prior", "_t1_coupling", "_t2_critic", "_t4_arch",
    "axiom", "axiom_v7", "unified", "unified_v4", "unified_v11", "minimal",
})
FORBIDDEN_IDS = ("log2_damp", "eval_probe_forward", "PrototypeAtlas", "CondFiberBank")


def _function_complexity(fn: ast.AST) -> tuple[int, int]:
    c901 = bool_cc = 1
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)):
            c901 += 1
            bool_cc += 1
        elif isinstance(node, ast.IfExp):
            bool_cc += 1
        elif isinstance(node, ast.comprehension):
            c901 += 1 + len(node.ifs)
            bool_cc += 1 + len(node.ifs)
        elif isinstance(node, ast.BoolOp):
            bool_cc += len(node.values) - 1
        stack.extend(ast.iter_child_nodes(node))
    return c901, bool_cc


def _audit_ast_node(path: Path, node: ast.AST) -> None:
    if isinstance(node, ast.ImportFrom) and node.level == 1 and path.parent == WFR_DIR:
        mod = (node.module or "").split(".")[0]
        assert mod in ALLOWED_DAG[path.stem], f"DAG violation: {path.name} imports .{mod}"
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
        for name in names:
            assert all(part not in FORBIDDEN_IMPORTS for part in name.split(".")), f"{path.name} imports {name}"
    if isinstance(node, ast.Attribute):
        assert node.attr not in FORBIDDEN_OPS, f"{path.name} references forbidden op .{node.attr}"
    if isinstance(node, ast.Call):
        fn = node.func
        fn_name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if fn_name == "bincount":
            assert len(node.args) < 2 and not any(k.arg == "weights" for k in node.keywords)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        c901, bool_cc = _function_complexity(node)
        assert c901 <= 10, f"{path.name}:{node.name} C901={c901} > 10"
        assert bool_cc <= 15, f"{path.name}:{node.name} BoolCC={bool_cc} > 15"


def test_wfr_core_loc_budget_dag_and_static_hygiene():
    files = sorted(WFR_DIR.glob("*.py"))
    assert {f.stem for f in files} == set(ALLOWED_DAG)
    total_loc = 0
    for path in (*files, ROOT / "particlegan" / "wfr_core.py"):
        src = path.read_text(encoding="utf-8")
        lines = src.splitlines()
        if path.parent == WFR_DIR:
            total_loc += len(lines)
        for lineno, line in enumerate(lines, start=1):
            assert len(line) <= 120, f"{path.name}:{lineno} exceeds 120 chars ({len(line)})"
        for bad_id in FORBIDDEN_IDS:
            assert bad_id not in src, f"{path.name} contains forbidden identifier {bad_id}"
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            assert not (tok.type == tokenize.OP and tok.string == ";"), f"{path.name}:{tok.start[0]} has semicolon"
        for node in ast.walk(ast.parse(src, filename=str(path))):
            _audit_ast_node(path, node)
    assert total_loc <= 3000, f"particlegan/_wfr_core total LOC {total_loc} > 3000"


def test_wfr_core_recipe_forge_contracts_and_clockfree():
    assert len(fields(Recipe)) == 194
    assert DEFAULT_RECIPE == "unified_v20"
    recipe = get_recipe("wfr_core")
    assert recipe.critic_formulation == "wfr_core"
    assert recipe.optimizer_family == "wfr_core"
    assert recipe.loss == "relativistic"
    assert recipe.masked_mixture_weight == 0.0
    assert recipe.masked_transport_weight == 0.0
    audit = source_audit(get_recipe_fields("wfr_core"), None)
    assert audit["unexplained_clock_dependencies"] == []
    idea = json.loads((ROOT / "configs/forge/ideas/wfr-core.json").read_text())
    validate_idea(idea)
    doc = json.loads((ROOT / "configs/forge/family-documentation/wfr_core.json").read_text())
    validate_documentation(ROOT, doc, "wfr_core")
    tasks = load_tasks(ROOT)
    proto = json.loads((ROOT / "configs/forge/protocols/screening.json").read_text())
    scoped_component_diagnostics = {
        "cap_pareto_conflict",
        "cpu_update_overhead",
        "mixed_derivative_r1r2",
    }
    for tid, task in tasks.items():
        blockers = task_preflight(task, idea, proto, root=ROOT, tasks=tasks)
        if tid in scoped_component_diagnostics:
            assert blockers, f"{tid} should report formulation/component scope blocker for wfr_core"
        else:
            assert blockers == [], f"{tid} blocked: {blockers}"


# ---------------------------------------------------------------------------
# Law-4 Optimizer Invariants (reports/me-adam-bn-2026-11-28.md §4.1 & §6.4)
# ---------------------------------------------------------------------------

def test_law4_inv1_minibatch_chatter_resistance():
    """High-variance SNR=0.05 noisy quadratic converges cleanly without collapse."""
    g = torch.Generator().manual_seed(0)
    x = nn.Parameter(torch.tensor([3.0, -3.0]))
    opt = WFRCoreOptimizer([x], lr=5e-2, betas=(0.5, 0.999))
    init_dist = float(x.detach().norm())
    for _ in range(400):
        opt.zero_grad()
        noise = 4.0 * torch.randn(2, generator=g)
        x.grad = x.detach() + noise
        opt.step()
    assert float(x.detach().norm()) < 0.35 * init_dist


def test_law4_inv2_1d_bn_step_cap_and_conv1x1_parity():
    """1D/BN params satisfy rms(delta_1d) <= 2.5 * rms(delta_conv) across widths & depths."""
    for depth in (5, 16):
        layers = []
        for idx in range(depth):
            c_in = 3 if idx == 0 else (256 if idx == depth - 1 else 128)
            c_out = 512 if idx == depth - 1 else 128
            k = 4 if idx == depth - 1 else 3
            layers.append(nn.Conv2d(c_in, c_out, k, padding=1, bias=False))
            layers.append(nn.BatchNorm2d(c_out))
        net = nn.Sequential(*layers)
        opt = WFRCoreOptimizer(net.parameters(), lr=3e-4, betas=(0.5, 0.999))
        opt.bind_module_layouts((net,))
        gen = torch.Generator().manual_seed(depth)
        before = [p.detach().clone() for p in net.parameters()]
        for p in net.parameters():
            p.grad = torch.randn(p.shape, generator=gen)
        opt.step()
        wide_conv = layers[-2].weight
        bn_gamma = layers[-1].weight
        idx_conv = next(i for i, p in enumerate(net.parameters()) if p is wide_conv)
        idx_bn = next(i for i, p in enumerate(net.parameters()) if p is bn_gamma)
        rms_conv = float((wide_conv.detach() - before[idx_conv]).square().mean().sqrt())
        rms_bn = float((bn_gamma.detach() - before[idx_bn]).square().mean().sqrt())
        assert rms_bn <= 2.5 * rms_conv, f"depth={depth}: rms_bn/rms_conv={rms_bn / rms_conv:.3f} > 2.5"
    # Exact Linear == Conv1x1 width parity.
    lin = nn.Linear(64, 128, bias=False)
    conv1 = nn.Conv2d(64, 128, 1, bias=False)
    with torch.no_grad():
        conv1.weight.copy_(lin.weight.reshape(128, 64, 1, 1))
    opt_l = WFRCoreOptimizer(lin.parameters(), lr=3e-4, betas=(0.5, 0.999))
    opt_c = WFRCoreOptimizer(conv1.parameters(), lr=3e-4, betas=(0.5, 0.999))
    opt_c.bind_module_layouts((conv1,))
    g0 = torch.randn(128, 64, generator=torch.Generator().manual_seed(7))
    lin.weight.grad = g0.clone()
    conv1.weight.grad = g0.reshape(128, 64, 1, 1).clone()
    opt_l.step()
    opt_c.step()
    assert torch.allclose(lin.weight, conv1.weight.reshape(128, 64), atol=1e-7)


def test_law4_inv3_snr_braking_scale_invariance_spike_immunity_and_memory():
    """Verify >=4x step drop on 10x grad drop, 36-decade scale invariance, 1e4x spike immunity & 4B/8B state."""
    # Cross-step SNR braking.
    p = nn.Parameter(torch.zeros(64))
    opt = WFRCoreOptimizer([p], lr=1e-2, betas=(0.0, 0.999))
    base_g = torch.ones(64)
    for _ in range(100):
        p.grad = base_g.clone()
        prev = p.detach().clone()
        opt.step()
    step_hi = float((p.detach() - prev).norm())
    p.grad = 0.1 * base_g
    prev = p.detach().clone()
    opt.step()
    step_lo = float((p.detach() - prev).norm())
    assert step_hi / max(step_lo, 1e-12) >= 4.0, f"SNR braking ratio={step_hi / step_lo:.2f} < 4.0"
    # 4.0 B/param when beta1==0 (no m_unit allocated!).
    assert "m_unit" not in opt.state[p]
    assert sum(v.nbytes for v in opt.state[p].values() if isinstance(v, torch.Tensor) and v.ndim > 0) == 4 * p.numel()
    # 36-decade scale invariance (1e-18 vs 1e+18).
    p_lo, p_hi = nn.Parameter(torch.ones(16, 16)), nn.Parameter(torch.ones(16, 16))
    o_lo, o_hi = WFRCoreOptimizer([p_lo], lr=1e-3), WFRCoreOptimizer([p_hi], lr=1e-3)
    gen = torch.Generator().manual_seed(3)
    for _ in range(8):
        g_raw = torch.randn(16, 16, generator=gen)
        p_lo.grad = g_raw * 1e-18
        p_hi.grad = g_raw * 1e18
        o_lo.step()
        o_hi.step()
    assert torch.allclose(p_lo, p_hi, rtol=1e-5, atol=1e-6)
    # 1e4x 1-step spike immunity + immediate recovery on next step.
    ps = nn.Parameter(torch.zeros(32))
    os_ = WFRCoreOptimizer([ps], lr=1e-2, betas=(0.0, 0.999))
    for _ in range(20):
        ps.grad = torch.ones(32)
        prev = ps.detach().clone()
        os_.step()
    norm_steady = float((ps.detach() - prev).norm())
    ps.grad = 1e4 * torch.ones(32)
    prev = ps.detach().clone()
    os_.step()
    norm_spike = float((ps.detach() - prev).norm())
    assert norm_spike <= 4.5 * norm_steady
    ps.grad = torch.ones(32)
    prev = ps.detach().clone()
    os_.step()
    norm_recover = float((ps.detach() - prev).norm())
    assert norm_recover >= 0.85 * norm_steady
    # Cold-coordinate wakeup cap (homogeneous 0.05*v_mean floor).
    pw = nn.Parameter(torch.zeros(64))
    ow = WFRCoreOptimizer([pw], lr=1e-2, betas=(0.0, 0.999))
    g1 = torch.ones(64)
    g1[0] = 0.0
    pw.grad = g1
    ow.step()
    pw.grad = torch.ones(64)
    prev = pw.detach().clone()
    ow.step()
    delta_w = (pw.detach() - prev).abs()
    assert float(delta_w[0] / delta_w[1:].mean()) <= 5.0


def test_law4_depth_gated_quintic_polar_and_pareto_nonascent():
    """Verify optional L>=8 Quintic Polar (optimizer_smoothing>0) and 2-loss zero-pinv Pareto non-ascent."""
    m = torch.randn(16, 16, generator=torch.Generator().manual_seed(11))
    m_pol = fp32_quintic_polar_2d(m, rel_smooth=0.05)
    assert math.isclose(float(m_pol.norm()), float(m.norm()), rel_tol=1e-4)
    # Depth-gated L>=8 activation via smoothing > 0.
    deep = nn.Sequential(*[nn.Linear(16, 16, bias=False) for _ in range(8)])
    deep_off = deepcopy(deep)
    o_on = WFRCoreOptimizer(deep.parameters(), lr=1e-2, smoothing=0.05)
    o_off = WFRCoreOptimizer(deep_off.parameters(), lr=1e-2, smoothing=0.0)
    gen = torch.Generator().manual_seed(2)
    for p1, p2 in zip(deep.parameters(), deep_off.parameters()):
        g = torch.randn(p1.shape, generator=gen)
        g = g @ torch.diag(torch.linspace(1.0, 20.0, 16))
        p1.grad, p2.grad = g.clone(), g.clone()
    o_on.step()
    o_off.step()
    assert not torch.allclose(deep[0].weight, deep_off[0].weight)
    # 2-constraint non-ascent projection.
    w = nn.Parameter(torch.tensor([1.0, 1.0, 1.0]))
    opt = WFRCoreOptimizer([w], lr=0.1, betas=(0.0, 0.999), direction_blend=True)
    l1 = (w * torch.tensor([1.0, 0.0, 0.0])).sum()
    l2 = (w * torch.tensor([0.0, 1.0, 0.0])).sum()
    l_aux = (w * torch.tensor([-2.0, -2.0, 1.0])).sum()
    opt.bind_protected_losses((l1, l2))
    (l1 + l2 + l_aux).backward()
    before = w.detach().clone()
    opt.step()
    disp = w.detach() - before
    assert float(disp[0]) <= 1e-6 and float(disp[1]) <= 1e-6


# ---------------------------------------------------------------------------
# Law-2 Potential Invariants (ViT cos_ror >= 0.99, alpha^0 invariance, 0 eval hooks)
# ---------------------------------------------------------------------------

def test_law2_vit_cos_ror_scale_invariance_and_zero_eval_hooks():
    """Verify cos_ror >= 0.99 on ResNetGroupNormViTCritic, alpha^0 invariance & zero eval-mode mutation."""
    disc = init.deterministic_orthogonal_(ResNetGroupNormViTCritic(in_ch=3, base_ch=16, vit_dim=32, vit_heads=4), seed=0)
    opt_d = WFRCoreOptimizer(disc.parameters(), lr=3e-4, critic=disc, record=WFRCoreState())
    attach_wfr_critic_hook(disc, opt_d.record)
    pen = WFRCoreCriticPenalty(opt_d, coeff=1.0, collect_stats=True)
    gen = torch.Generator().manual_seed(0)
    xr = torch.randn(8, 3, 16, 16, generator=gen)
    xf = torch.randn(8, 3, 16, 16, generator=gen)
    cos_ror = _penalty_grad_cos_ror_probe(disc, pen, xr, xf, seed=0)
    assert cos_ror >= 0.99, f"ResNetGroupNormViTCritic cos_ror={cos_ror:.4f} < 0.99"
    # Mismatched real-vs-fake scale & rank (20x+ s_eff ratio) must still share one real s_eff_sq -> cos_ror >= 0.99.
    xr_lowrank = torch.randn(8, 3, 1, 1, generator=gen).expand(8, 3, 16, 16).clone() * 4.0
    xf_iso = torch.randn(8, 3, 16, 16, generator=gen) * 0.2
    cos_mismatch = _penalty_grad_cos_ror_probe(disc, pen, xr_lowrank, xf_iso, seed=1)
    assert cos_mismatch >= 0.99, f"Mismatched-variance ViT cos_ror={cos_mismatch:.4f} < 0.99"
    # Zero eval-mode hook mutation & identical output to unhooked clone.
    disc_ref = deepcopy(disc)
    disc.eval()
    disc_ref.eval()
    st_before = deepcopy(opt_d.record.state_dict())
    with torch.no_grad():
        out_hooked = disc(xr)
        out_plain = disc_ref(xr)
    assert torch.equal(out_hooked, out_plain)
    xr_leaf = xr.detach().clone().requires_grad_(True)
    _ = disc(xr_leaf).sum()
    assert opt_d.record.state_dict() == st_before
    # Exact alpha^0 scale invariance across 12 decades (1e-6 to 1e+6) on MLP (fwAD).
    mlp_base = init.deterministic_orthogonal_(
        nn.Sequential(nn.Linear(4, 32), nn.SiLU(), nn.Linear(32, 1)), seed=1
    )
    vals = []
    for alpha in (1e-6, 1.0, 1e6):
        m = deepcopy(mlp_base)
        with torch.no_grad():
            m[0].weight.div_(alpha)
        p_k = WFRCoreCriticPenalty(WFRCoreOptimizer(m.parameters(), critic=m, record=WFRCoreState()), coeff=1.0)
        x0 = torch.randn(16, 4, generator=torch.Generator().manual_seed(5)) * alpha
        y0 = torch.randn(16, 4, generator=torch.Generator().manual_seed(6)) * alpha
        vals.append(float(p_k(m, x0, y0).detach()))
    assert math.isclose(vals[0], vals[1], rel_tol=1e-4) and math.isclose(vals[1], vals[2], rel_tol=1e-4)
    # Frobenius normal-bundle scale reduces O(r/D) sparse dilution to O(sqrt(r/D)) while staying exact on isotropic data.
    x_sparse = torch.zeros(32, 64)
    x_sparse[:, 0] = torch.randn(32, generator=torch.Generator().manual_seed(9))
    s_iso_sq = _data_iso_var(x_sparse)
    s_eff_sq = _data_eff_var(x_sparse, s_iso_sq)
    s_frob_sq = torch.sqrt(s_iso_sq.double() * s_eff_sq.double()).float()
    assert float(s_frob_sq / s_iso_sq) > 5.0, f"expected sqrt(D) boost on rank-1 batch, got {float(s_frob_sq / s_iso_sq)}"


# ---------------------------------------------------------------------------
# Law-1 & Law-3 Transport Invariants
# ---------------------------------------------------------------------------

def test_law1_law3_transport_invariants():
    """Verify non-spatial d>64 zero gate, 4D spatial pool, masked energy, PT-Resid cond, BiGAN & 2D-simplex chart."""
    tr = WFRCoreTransport(weight=0.35, chart_weight=0.25)
    gen = torch.Generator().manual_seed(0)
    # 1. Strictly 0.0 on non-spatial d > 64 and high-channel 4D (C*16 > 64); finite > 0.0 on 4D RGB images.
    vec_r = torch.randn(8, 128, generator=gen)
    vec_f = torch.randn(8, 128, generator=gen, requires_grad=True)
    assert float(tr.vector_transport(vec_f, vec_r, None)) == 0.0
    hi_ch_r = torch.randn(8, 8, 16, 16, generator=gen)
    hi_ch_f = torch.randn(8, 8, 16, 16, generator=gen, requires_grad=True)
    assert float(tr.vector_transport(hi_ch_f, hi_ch_r, None)) == 0.0
    img_r = torch.randn(8, 3, 32, 32, generator=gen)
    img_f = torch.randn(8, 3, 32, 32, generator=gen, requires_grad=True)
    loss_img = tr.vector_transport(img_f, img_r, None)
    assert torch.isfinite(loss_img) and float(loss_img.detach()) > 0.0
    loss_img.backward()
    assert img_f.grad is not None and torch.isfinite(img_f.grad).all() and float(img_f.grad.norm()) > 0.0
    # 2. Cholesky whitening handles 10:1 anisotropy & d=64 subspace cleanly.
    xr_64 = torch.randn(128, 64, generator=gen) * 0.05
    xr_64[:, :2] *= 30.0
    mu, inv_l = fit_cholesky_whitener(xr_64)
    assert torch.isfinite(mu).all() and torch.isfinite(inv_l).all()
    xf_64 = torch.randn(64, 64, generator=gen, requires_grad=True)
    loss_64 = tr.vector_transport(xf_64, xr_64, None)
    assert torch.isfinite(loss_64) and float(loss_64.detach()) > 0.0
    loss_64.backward()
    assert xf_64.grad is not None and torch.isfinite(xf_64.grad).all()
    # 3. Disjoint-pair-safe co_observed_sq_dist (zero NaNs!) & unbiased masked energy (penalizes 0.75*Y shrinkage).
    xa = torch.tensor([[1.0, 2.0, 0.0, 0.0], [0.0, 0.0, 3.0, 4.0]], requires_grad=True)
    ma = torch.tensor([[1.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 1.0]])
    sq, valid = co_observed_sq_dist(xa, ma, xa, ma)
    assert torch.isfinite(sq).all() and not bool(valid[0, 1]) and bool(valid[0, 0])
    # Extract concatenated (x*m, m) predicate.
    xr4 = torch.randn(128, 4, generator=gen) + 2.0
    masks = torch.tensor([[1, 1, 1, 0], [1, 1, 0, 1], [1, 0, 1, 1], [0, 1, 1, 1]], dtype=torch.float32)
    mr = masks[torch.arange(128) % 4]
    mf = masks[(torch.arange(128) + 1) % 4]
    xo, mo = extract_masked_observation(torch.cat((xr4 * mr, mr), dim=1))
    assert xo is not None and mo is not None
    e_true = float(tr.masked_transport(xr4 * mf, mf, xr4 * mr, mr))
    s_param = torch.tensor(0.75, requires_grad=True)
    e_shrunk_t = tr.masked_transport((s_param * xr4) * mf, mf, xr4 * mr, mr)
    e_shrunk_t.backward()
    e_shrunk = float(e_shrunk_t.detach())
    assert e_true <= 0.005 and e_shrunk > e_true + 0.02, f"shrunk={e_shrunk:.4f} vs true={e_true:.4f}"
    assert s_param.grad is not None and float(s_param.grad) < 0.0, "gradient must push 0.75*Y upward toward 1.0*Y"
    # 4. Conditional discrete & continuous + BiGAN joint + sparse chart.
    c_disc = torch.arange(32) % 4
    c_cont = torch.randn(32, 3, generator=gen)
    xf2 = torch.randn(32, 4, generator=gen, requires_grad=True)
    xr2 = torch.randn(32, 4, generator=gen)
    assert torch.isfinite(tr.conditional_transport(xf2, xr2, c_disc, c_disc, is_discrete=True))
    assert torch.isfinite(tr.conditional_transport(xf2, xr2, c_cont, c_cont, is_discrete=False))
    jf = torch.randn(32, 6, generator=gen, requires_grad=True)
    jr = torch.randn(32, 6, generator=gen, requires_grad=True)
    jb = tr.joint_bigan_transport(jf, jr, None)
    jb.backward()
    assert jf.grad is not None and jr.grad is not None and torch.isfinite(jb)
    # Sparse chart smoothness.
    zt = nn.Parameter(torch.randn(16, 2, generator=gen))
    g_net = nn.Linear(2, 2)
    d_net = nn.Linear(2, 1)
    ch = tr.sparse_chart_loss(zt, g_net, d_net, torch.randn(32, 2, generator=gen), torch.tensor(0.0))
    ch.backward()
    assert torch.isfinite(ch) and zt.grad is not None


# ---------------------------------------------------------------------------
# Milestone 2.1 Semantic Controls (BiGAN grad, sparse prior, covariant SW2)
# ---------------------------------------------------------------------------

def test_semantic_control_bigan_joint_g_loss_un_detached_encoder_grad():
    """WFRCoreGANLoss(weight=0.0).joint_g_loss must backprop non-zero grad into real_logits / E(x)."""
    gen = torch.Generator().manual_seed(0)
    g_net = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(2, 16), nn.SiLU(), nn.Linear(16, 2)), seed=1)
    e_net = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(2, 16), nn.SiLU(), nn.Linear(16, 2)), seed=2)
    d_net = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(4, 16), nn.SiLU(), nn.Linear(16, 1)), seed=3)
    loss_fn = WFRCoreGANLoss("relativistic", weight=0.0)
    x_real = torch.randn(32, 2, generator=gen)
    z_fake = torch.randn(32, 2, generator=gen)
    # 1. joint_g_loss (BiGAN): BOTH G and E must receive finite non-zero adversarial gradients.
    d_fake = d_net(torch.cat((g_net(z_fake), z_fake), dim=1))
    d_real = d_net(torch.cat((x_real, e_net(x_real)), dim=1))
    loss_j = loss_fn.joint_g_loss(d_fake, d_real)
    loss_j.backward()
    g_norm = sum(float(p.grad.norm()) for p in g_net.parameters() if p.grad is not None)
    e_norm = sum(float(p.grad.norm()) for p in e_net.parameters() if p.grad is not None)
    assert torch.isfinite(loss_j) and g_norm > 1e-4 and e_norm > 1e-4
    # 2. Scalar g_loss must still detach real_logits (zero grad into E).
    g_net.zero_grad(set_to_none=True)
    e_net.zero_grad(set_to_none=True)
    d_fake2 = d_net(torch.cat((g_net(z_fake), z_fake), dim=1))
    d_real2 = d_net(torch.cat((x_real, e_net(x_real)), dim=1))
    loss_fn.g_loss(d_fake2, d_real2).backward()
    assert all(p.grad is None for p in e_net.parameters())


def test_semantic_control_sparse_prior_row_locality_and_bp_step_invariance():
    """Sparse sampled prior leaves unsampled z & v_unit bit-identical and avoids sqrt(P/B) inflation."""
    gen = torch.Generator().manual_seed(7)
    z0 = torch.randn(16, 4, generator=gen)
    p = nn.Parameter(z0.clone())
    opt = WFRCoreOptimizer([{"params": [p], "role": "prior", "lr": 0.04, "betas": (0.0, 0.999)}])
    sampled = torch.tensor([0, 3], dtype=torch.long)
    unsampled = torch.tensor([i for i in range(16) if i not in (0, 3)], dtype=torch.long)
    opt.set_sampled_rows(p, sampled)
    p.grad = torch.ones_like(p)
    opt.step()
    assert torch.equal(p.detach().index_select(0, unsampled), z0.index_select(0, unsampled))
    v_unit = opt.state[p]["v_unit"]
    assert torch.equal(v_unit.index_select(0, unsampled), torch.zeros_like(v_unit.index_select(0, unsampled)))
    assert float((p.detach()[0] - z0[0]).norm()) > 0.01
    # Schema-1 checkpoint round-trip preserves exact sparse next step.
    p_copy = nn.Parameter(p.detach().clone())
    opt_copy = WFRCoreOptimizer([{"params": [p_copy], "role": "prior", "lr": 0.04, "betas": (0.0, 0.999)}])
    opt_copy.load_state_dict(deepcopy(opt.state_dict()))
    next_rows = torch.tensor([1, 3], dtype=torch.long)
    g_next = torch.randn(16, 4, generator=gen)
    for par, o in ((p, opt), (p_copy, opt_copy)):
        o.set_sampled_rows(par, next_rows)
        par.grad = g_next.clone()
        o.step()
    assert torch.equal(p.detach(), p_copy.detach())
    # B/P = 1/16 cyclic sampling matches B/P = 1 full-table step size (no sqrt(16)=4x inflation).
    p_full = nn.Parameter(torch.zeros(16, 4))
    p_sparse = nn.Parameter(torch.zeros(16, 4))
    o_full = WFRCoreOptimizer([{"params": [p_full], "role": "prior", "lr": 0.04, "betas": (0.0, 0.999)}])
    o_sparse = WFRCoreOptimizer([{"params": [p_sparse], "role": "prior", "lr": 0.04, "betas": (0.0, 0.999)}])
    all_rows = torch.arange(16, dtype=torch.long)
    for _ in range(10):
        prev_f = p_full.detach()[0].clone()
        o_full.set_sampled_rows(p_full, all_rows)
        p_full.grad = torch.ones_like(p_full)
        o_full.step()
    d_full = float((p_full.detach()[0] - prev_f).norm())
    d_sparse = 0.0
    for step_idx in range(160):
        row_id = step_idx % 16
        prev_s = p_sparse.detach()[0].clone()
        o_sparse.set_sampled_rows(p_sparse, torch.tensor([row_id], dtype=torch.long))
        p_sparse.grad = torch.ones_like(p_sparse)
        o_sparse.step()
        if step_idx == 144:  # 10th visit of row 0
            d_sparse = float((p_sparse.detach()[0] - prev_s).norm())
    assert math.isclose(d_sparse, d_full, rel_tol=0.05), f"sparse={d_sparse:.5f} vs full={d_full:.5f}"


def test_semantic_control_covariant_critic_dirs_affine_invariance():
    """_extract_critic_dirs uses covariant L^T grad_x D (not L^-T) under 20:1 coordinate anisotropy."""
    gen = torch.Generator().manual_seed(11)
    scale = torch.tensor([10.0, 10.0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5])
    x_base = torch.randn(128, 8, generator=gen)
    x_aniso = (x_base * scale).detach()
    w_base = torch.tensor([1.0, -0.5, 0.2, 0.1, -0.1, 0.05, -0.05, 0.1])
    w_aniso = w_base / scale
    mu_b, inv_b = fit_cholesky_whitener(x_base)
    mu_a, inv_a = fit_cholesky_whitener(x_aniso)
    xb_in = x_base.detach().clone().requires_grad_(True)
    xa_in = x_aniso.detach().clone().requires_grad_(True)
    dirs_b = _extract_critic_dirs(xb_in, xb_in @ w_base, inv_b)
    dirs_a = _extract_critic_dirs(xa_in, xa_in @ w_aniso, inv_a)
    assert dirs_b is not None and dirs_a is not None
    # Exact covariant inner-product invariance: u_a @ g_u_a matches u_b @ g_u_b (cos >= 0.9999).
    proj_b = apply_whitener(x_base, mu_b, inv_b) @ dirs_b[0]
    proj_a = apply_whitener(x_aniso, mu_a, inv_a) @ dirs_a[0]
    cos = float(torch.dot(proj_b, proj_a) / (proj_b.norm() * proj_a.norm()))
    assert cos >= 0.9999, f"covariant projection cosine {cos:.6f} < 0.9999"
    # Intrinsic/nuisance weight ratio must stay invariant (catches 400x L^-1 inversion bug).
    ratio_b = float(dirs_b[0, :2].norm() / dirs_b[0, 2:].norm())
    ratio_a = float(dirs_a[0, :2].norm() / dirs_a[0, 2:].norm())
    assert math.isclose(ratio_a, ratio_b, rel_tol=0.05), f"aniso ratio={ratio_a:.3f} vs base={ratio_b:.3f}"


# ---------------------------------------------------------------------------
# Milestone 2.2 Semantic Controls (Schema-2, PT-Resid, _needs_polar, CUDA 4D)
# ---------------------------------------------------------------------------

def test_m22_schema2_fail_closed_and_fresh_process_continuation(tmp_path):
    """Reject Schema-1 checkpoints fail-closed and prove bit-exact fresh-process Schema-2 continuation."""
    assert SCHEMA_VERSION == 2
    rec = WFRCoreState()
    rec.push_reservoir(torch.randn(16, 4), cond=torch.randn(16, 2))
    w = nn.Parameter(torch.randn(8, 8))
    opt = WFRCoreOptimizer([w], lr=1e-3, smoothing=0.05, record=rec)
    w.grad = torch.randn(8, 8)
    opt.step()
    sd_opt = opt.state_dict()
    sd_rec = rec.state_dict()
    assert sd_opt["wfr_core"]["schema"] == 2 and sd_rec["schema"] == 2
    # Schema-1 rejection must fail closed without mutating live state.
    bad_opt = deepcopy(sd_opt)
    bad_opt["wfr_core"]["schema"] = 1
    bad_rec = deepcopy(sd_rec)
    bad_rec["schema"] = 1
    w_snap = opt.state[w]["v_unit"].clone()
    with pytest.raises(ValueError):
        opt.load_state_dict(bad_opt)
    with pytest.raises(ValueError):
        rec.load_state_dict(bad_rec)
    assert torch.equal(opt.state[w]["v_unit"], w_snap) and rec.res_count == 16
    # Fresh-process exact continuation across FIFO reservoir (res_x+res_c) & L>=8 Quintic Polar boundary.
    ckpt, out_ref, out_res = tmp_path / "m22.pt", tmp_path / "ref.pt", tmp_path / "res.pt"
    script = f"""
import sys, torch
from torch import nn
from particlegan import WFRCoreGANLoss, WFRCoreOptimizer, WFRCoreState, get_recipe, init
from particlegan._wfr_core import attach_wfr_critic_hook, wfr_g_step_context

mode = sys.argv[1]
torch.manual_seed(0)
r = get_recipe("wfr_core")
assert r.optimizer_smoothing == 0.05
class CondD(nn.Module):
    def __init__(self):
        super().__init__()
        layers = [nn.Linear(4, 16), nn.SiLU()]
        for _ in range(7):
            layers.extend((nn.Linear(16, 16), nn.SiLU()))
        layers.append(nn.Linear(16, 1))
        self.net = nn.Sequential(*layers)
    def forward(self, x, c):
        return self.net(torch.cat((x, c), 1))
g = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(4, 16), nn.SiLU(), nn.Linear(16, 2)), seed=1)
d = init.deterministic_orthogonal_(CondD(), seed=2)
rec = WFRCoreState()
opt_d = WFRCoreOptimizer(d.parameters(), lr=8e-4, betas=(0.0, 0.999), smoothing=0.05, critic=d, record=rec)
opt_g = WFRCoreOptimizer(g.parameters(), lr=8e-4, betas=(0.5, 0.999), smoothing=0.05)
attach_wfr_critic_hook(d, rec)
loss_fn = WFRCoreGANLoss("relativistic", record=rec)
gen = torch.Generator().manual_seed(42)
batches = [(torch.randn(64, 2, generator=gen), torch.randn(64, 2, generator=gen), torch.randn(64, 2, generator=gen))
           for _ in range(12)]
def run_step(xr, c, z):
    xf = g(torch.cat((z, c), 1))
    opt_d.zero_grad(set_to_none=True)
    ld = loss_fn.d_loss(d(xr, c), d(xf.detach(), c))
    ld.backward()
    opt_d.step()
    opt_g.zero_grad(set_to_none=True)
    with wfr_g_step_context(d):
        lg = loss_fn.g_loss(d(xf, c), d(xr, c))
    lg.backward()
    opt_g.step()
if mode == "full":
    for b in batches:
        run_step(*b)
    torch.save({{"g": g.state_dict(), "d": d.state_dict(), "rec": rec.state_dict()}}, {str(out_ref)!r})
elif mode == "save":
    for b in batches[:9]:  # 9*64 = 576 > RESERVOIR_CAP=512
        run_step(*b)
    torch.save({{"g": g.state_dict(), "d": d.state_dict(), "od": opt_d.state_dict(), "og": opt_g.state_dict()}}, {str(ckpt)!r})
elif mode == "resume":
    st = torch.load({str(ckpt)!r}, weights_only=False)
    g.load_state_dict(st["g"]); d.load_state_dict(st["d"])
    opt_d.load_state_dict(st["od"]); opt_g.load_state_dict(st["og"])
    for b in batches[9:]:
        run_step(*b)
    torch.save({{"g": g.state_dict(), "d": d.state_dict(), "rec": rec.state_dict()}}, {str(out_res)!r})
"""
    for mode in ("full", "save", "resume"):
        subprocess.run([sys.executable, "-c", script, mode], check=True, cwd=str(ROOT))
    ref, res = torch.load(out_ref, weights_only=False), torch.load(out_res, weights_only=False)
    assert ref["rec"]["schema"] == 2 and ref["rec"]["res_count"] == 512
    assert ref["rec"]["res_c"] is not None and torch.equal(ref["rec"]["res_c"], res["rec"]["res_c"])
    assert torch.equal(ref["rec"]["res_x"], res["rec"]["res_x"])
    for k in ref["g"]:
        assert torch.equal(ref["g"][k], res["g"][k]), f"G mismatch on {k}"
    for k in ref["d"]:
        assert torch.equal(ref["d"][k], res["d"][k]), f"D mismatch on {k}"


def test_m22_pt_resid_zero_drift_inflation_and_degenerate_context():
    """PT-Resid eliminates O(h^2||A||^2) linear drift variance inflation and handles constant context safely."""
    gen = torch.Generator().manual_seed(17)
    n, sigma = 256, 0.05
    c = torch.randn(n, 2, generator=gen)
    slope = torch.tensor([[10.0, -6.0], [8.0, 12.0]])
    eps = torch.randn(n, 2, generator=gen) * sigma
    y = c @ slope + eps
    mu_c, inv_c = fit_cholesky_whitener(c)
    uc = apply_whitener(c, mu_c, inv_c)
    mu_q, inv_l = _fit_local_pt_frame(uc[:64], uc, y)
    mean_err = float((mu_q - c[:64] @ slope).norm(dim=1).mean())
    assert mean_err < 0.05, f"PT-Resid local mean drifted: {mean_err:.4f}"
    # Whitened true fiber residual must have unit-order std (not 1/200x crushed by slope=10 drift!).
    z_res = torch.bmm((y[:64] - mu_q).unsqueeze(1), inv_l.transpose(1, 2)).squeeze(1)
    assert 0.5 <= float(z_res.std()) <= 1.8, f"PT-Resid residual std={float(z_res.std()):.4f}"
    # Shrunk fake residual receives positive loss and upward gradient toward sigma=1.0.
    tr = WFRCoreTransport(weight=0.35)
    scale = torch.tensor(0.4, requires_grad=True)
    y_fake = c[:64] @ slope + scale * (torch.randn(64, 2, generator=gen) * sigma)
    loss_pt = tr.conditional_transport(y_fake, y, c[:64], c, is_discrete=False)
    loss_pt.backward()
    assert torch.isfinite(loss_pt) and scale.grad is not None and float(scale.grad) < 0.0
    # Degenerate constant context never raises LinAlgError and yields finite grads.
    c_const = torch.zeros(32, 3)
    xf_deg = torch.randn(32, 4, generator=gen, requires_grad=True)
    xr_deg = torch.randn(32, 4, generator=gen)
    loss_deg = tr.conditional_transport(xf_deg, xr_deg, c_const, c_const, is_discrete=False)
    loss_deg.backward()
    assert torch.isfinite(loss_deg) and xf_deg.grad is not None and torch.isfinite(xf_deg.grad).all()


def test_m22_needs_polar_per_param_fast_path_split():
    """On L>=8 mixed conv/BN/linear models with smoothing=0.05, only 2D & 1x1 convs exit _foreach fast path."""
    net = nn.Sequential(
        nn.Conv2d(3, 16, 3, padding=1), nn.BatchNorm2d(16), nn.SiLU(),
        nn.Conv2d(16, 16, 1), nn.BatchNorm2d(16), nn.SiLU(),
        nn.Conv2d(16, 16, 3, padding=1), nn.Conv2d(16, 16, 3, padding=1),
        nn.Conv2d(16, 16, 3, padding=1), nn.Conv2d(16, 16, 3, padding=1),
        nn.Conv2d(16, 16, 3, padding=1), nn.AdaptiveAvgPool2d(1), nn.Flatten(),
        nn.Linear(16, 16), nn.SiLU(), nn.Linear(16, 1),
    )
    opt = WFRCoreOptimizer(net.parameters(), lr=8e-4, smoothing=0.05)
    assert opt._layer_depth >= 8
    for p in net.parameters():
        p.grad = torch.ones_like(p)
    opt.step()  # initialize v_unit states
    for p in net.parameters():
        p.grad = torch.ones_like(p)
    assert opt._needs_polar(net[3].weight, "network") is True   # 1x1 Conv2d (16x16)
    assert opt._needs_polar(net[13].weight, "network") is True  # Linear (16x16)
    assert opt._needs_polar(net[0].weight, "network") is False  # 3x3 Conv2d
    assert opt._needs_polar(net[1].weight, "network") is False  # BatchNorm2d gamma
    assert opt._needs_polar(net[15].weight, "network") is False  # Linear (1x16, min < 4)
    _, active = opt._gather_active()
    fast, slow = opt._split_fast_slow(active)
    fast_ids, slow_ids = {id(it[1]) for it in fast}, {id(it[1]) for it in slow}
    assert id(net[3].weight) in slow_ids and id(net[13].weight) in slow_ids
    assert id(net[0].weight) in fast_ids and id(net[1].weight) in fast_ids and id(net[15].weight) in fast_ids


def test_m22_deterministic_4d_spatial_pool_and_2d_simplex_chart():
    """Verify deterministic cascaded native-dtype 4x4 pooling (CUDA if available) & 2D-simplex chart loss."""
    dev = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    prev_det = torch.are_deterministic_algorithms_enabled()
    try:
        torch.use_deterministic_algorithms(True, warn_only=False)
        tr = WFRCoreTransport(weight=0.35, chart_weight=0.25)
        for sh, dt in (((8, 3, 32, 32), torch.float32), ((4, 3, 256, 256), torch.bfloat16), ((4, 3, 13, 17), torch.float32)):
            gen = torch.Generator(device=dev).manual_seed(0)
            xr = torch.randn(sh, device=dev, dtype=dt, generator=gen)
            xf = torch.randn(sh, device=dev, dtype=dt, generator=gen).requires_grad_(True)
            pooled = _det_spatial_pool4(xf)
            assert pooled.shape == (sh[0], sh[1] * 16) and pooled.dtype == torch.float32
            loss = tr.vector_transport(xf, xr, None)
            loss.backward()
            assert torch.isfinite(loss) and float(loss.detach()) > 0.0
            assert xf.grad is not None and torch.isfinite(xf.grad).all() and float(xf.grad.norm()) > 0.0
        # 2D-simplex triangle barycenter chart smoothness on a 3D saddle.
        zt = nn.Parameter(torch.randn(16, 2, device=dev, generator=torch.Generator(device=dev).manual_seed(3)))
        g_sad = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(2, 16), nn.SiLU(), nn.Linear(16, 3)), seed=1).to(dev)
        d_sad = init.deterministic_orthogonal_(nn.Sequential(nn.Linear(3, 16), nn.SiLU(), nn.Linear(16, 1)), seed=2).to(dev)
        uv = torch.randn(64, 2, device=dev, generator=torch.Generator(device=dev).manual_seed(4))
        xr_sad = torch.stack((uv[:, 0], uv[:, 1], uv[:, 0].square() - uv[:, 1].square()), dim=1)
        ch = tr.sparse_chart_loss(zt, g_sad, d_sad, xr_sad, torch.tensor(0.0, device=dev))
        ch.backward()
        assert torch.isfinite(ch) and zt.grad is not None and float(zt.grad.norm()) > 0.0
    finally:
        torch.use_deterministic_algorithms(prev_det)

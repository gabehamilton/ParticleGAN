"""End-to-end hygiene, Forge governance, schema-3 continuation & CUDA gates for Axiom v7."""

from __future__ import annotations

import ast
from copy import deepcopy
import dataclasses
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tokenize

import pytest
import torch
from torch import nn

import particlegan as pg
from particlegan._axiom_v7.atlas import PrototypeAtlasV7
from particlegan._axiom_v7.fiber import AxiomV7CondFiberBank, conditional_fiber_loss
from particlegan._axiom_v7.loss import AxiomV7GANLoss
from particlegan._axiom_v7.optimizer import AxiomV7Optimizer
from particlegan._axiom_v7.prior import AxiomV7PriorRegularizer
from particlegan._axiom_v7.state import (
    AxiomV7StepRecord,
    SCHEMA_VERSION,
    _attach_axiom_v7_critic_hook,
)
from particlegan.optim.constraint_geometry import constraint_geometry_backward

REPO_ROOT = Path(__file__).resolve().parents[1]
AXIOM_V7_DIR = REPO_ROOT / "particlegan" / "_axiom_v7"
AXIOM_V7_FILES = (
    AXIOM_V7_DIR / "math_ops.py",
    AXIOM_V7_DIR / "state.py",
    AXIOM_V7_DIR / "atlas.py",
    AXIOM_V7_DIR / "fiber.py",
    AXIOM_V7_DIR / "critic.py",
    AXIOM_V7_DIR / "optimizer.py",
    AXIOM_V7_DIR / "prior.py",
    AXIOM_V7_DIR / "transport.py",
    AXIOM_V7_DIR / "loss.py",
    AXIOM_V7_DIR / "__init__.py",
    REPO_ROOT / "particlegan" / "axiom_v7.py",
)

ALLOWED_DAG_IMPORTS: dict[str, frozenset[str]] = {
    "math_ops": frozenset(),
    "state": frozenset({"math_ops"}),
    "atlas": frozenset({"math_ops", "state"}),
    "fiber": frozenset({"math_ops", "state"}),
    "critic": frozenset({"math_ops", "state"}),
    "optimizer": frozenset({"math_ops", "state"}),
    "prior": frozenset({"math_ops", "state", "atlas"}),
    "transport": frozenset({"math_ops", "state", "atlas", "fiber"}),
    "loss": frozenset({"math_ops", "state", "transport"}),
}

FORBIDDEN_IMPORT_FRAGMENTS = (
    "_axiom",  # Axiom v7 must NOT import from legacy Axiom v6 (_axiom)!
    "_unified",
    "_t1_",
    "_t2_",
    "_t3_",
    "_t4_",
    "_rhbi",
    "_empf",
    "_cond_fiber",
    "_minimal",
    "_bispf",
    "_nash_v3",
    "_r4_ablation",
    "_law4_energy",
    "bispf",
    "rhbi",
    "empf",
    "k3p",
    "ka2",
    "grad_regularizers",
    "unified",
    "minimal",
    "cond_fiber",
    "t1_coupling",
    "t2_critic",
    "t3_dynamics",
    "t4_arch",
    "t4_nash",
    "nash_v3",
)

FORBIDDEN_LINALG_CALLS = frozenset({"eigh", "eigvalsh", "svd", "svdvals", "pinv", "compile"})
FORBIDDEN_IDENTIFIERS = ("_bn_net_ids", "_EYE_CACHE", "_spatial_cluster_ratio")


class _VecG(nn.Module):
    def __init__(self, z_dim: int = 2, out_dim: int = 2, hidden: int = 24):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(z_dim, hidden),
            nn.SiLU(),
            nn.Linear(hidden, hidden),
            nn.SiLU(),
            nn.Linear(hidden, out_dim),
        )

    def forward(self, z: torch.Tensor) -> torch.Tensor:
        return self.net(z)


class _VecD(nn.Module):
    def __init__(self, in_dim: int = 2, hidden: int = 24):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.SiLU(),
            nn.Linear(hidden, hidden),
            nn.SiLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class _CondD(nn.Module):
    def __init__(self, x_dim: int = 2, c_dim: int = 2, hidden: int = 24):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(x_dim + c_dim + 1, hidden),
            nn.SiLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, x: torch.Tensor, *, xt: torch.Tensor, t: torch.Tensor) -> torch.Tensor:
        return self.net(torch.cat((x, xt, t.float().reshape(-1, 1)), dim=-1)).squeeze(-1)


class _MaskD(nn.Module):
    def __init__(self, dim: int = 4, hidden: int = 24):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(2 * dim, hidden), nn.SiLU(), nn.Linear(hidden, 1))

    def forward(self, x_obs: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return self.net(torch.cat((x_obs, mask), dim=-1)).squeeze(-1)


def _init_deterministic(*modules: nn.Module, seed: int = 0) -> None:
    for idx, mod in enumerate(modules):
        pg.init.deterministic_orthogonal_(mod, seed=seed + idx * 17)


def _function_complexity(fn: ast.AST) -> tuple[int, int]:
    c901, bool_cc = 1, 1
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
        elif isinstance(node, ast.Match):
            cases = max(0, len(node.cases) - 1)
            c901 += cases
            bool_cc += cases
        stack.extend(ast.iter_child_nodes(node))
    return c901, bool_cc


# ---------------------------------------------------------------------------
# 1. Static Hygiene, 3-Layer Acyclic DAG, Zero Legacy Imports & Immutability
# ---------------------------------------------------------------------------


def test_axiom_v7_static_hygiene_dag_and_complexity() -> None:
    for path in AXIOM_V7_FILES:
        assert path.exists(), f"missing Axiom v7 module: {path}"
        src = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(src.splitlines(), start=1):
            assert len(line) <= 120, f"{path.name}:{lineno} exceeds 120 chars ({len(line)})"
        for bad_id in FORBIDDEN_IDENTIFIERS:
            assert bad_id not in src, f"{path.name} contains forbidden identifier {bad_id}"
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.OP and tok.string == ";":
                raise AssertionError(f"{path.name}:{tok.start[0]} has semicolon-packed statements")
        tree = ast.parse(src, filename=str(path))
        stem = path.stem
        for top in tree.body:
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if top.name.startswith("_") and not top.name.startswith("__") and len(top.name.lstrip("_")) <= 2:
                    raise AssertionError(f"{path.name}:{top.lineno} cryptic short function {top.name}")
            elif isinstance(top, ast.Assign) and isinstance(top.value, (ast.Name, ast.Attribute, ast.Lambda)):
                for tgt in top.targets:
                    if (
                        isinstance(tgt, ast.Name)
                        and tgt.id.startswith("_")
                        and not tgt.id.startswith("__")
                        and tgt.id == tgt.id.lower()
                        and len(tgt.id.lstrip("_")) <= 2
                    ):
                        raise AssertionError(f"{path.name}:{top.lineno} cryptic short alias {tgt.id}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in FORBIDDEN_IMPORT_FRAGMENTS:
                        assert bad != alias.name and f".{bad}" not in alias.name, f"{path.name} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                parts = [p for p in mod.split(".") if p]
                for bad in FORBIDDEN_IMPORT_FRAGMENTS:
                    if bad == "_axiom" and parts == ["_axiom_v7"]:
                        continue
                    assert bad not in parts, f"{path.name} imports forbidden module {mod}"
                if path.parent == AXIOM_V7_DIR and stem in ALLOWED_DAG_IMPORTS and node.level == 1:
                    first = parts[0] if parts else ""
                    assert first in ALLOWED_DAG_IMPORTS[stem], f"DAG violation in {path.name}: .{first}"
            elif isinstance(node, ast.Call):
                fn = node.func
                fn_name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
                if fn_name == "bincount" and (
                    len(node.args) >= 2 or any(kw.arg == "weights" for kw in node.keywords)
                ):
                    raise AssertionError(f"{path.name}:{node.lineno} weighted bincount crashes deterministic CUDA")
            elif isinstance(node, ast.Attribute):
                assert node.attr not in FORBIDDEN_LINALG_CALLS, f"{path.name} references forbidden .{node.attr}"
                if node.attr == "grad" and isinstance(node.value, ast.Attribute) and node.value.attr == "autograd":
                    raise AssertionError(f"{path.name} calls forbidden torch.autograd.grad")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                c901, bool_cc = _function_complexity(node)
                assert c901 <= 10, f"{path.name}:{node.name} C901={c901} > 10"
                assert bool_cc <= 15, f"{path.name}:{node.name} BoolCC={bool_cc} > 15"


def test_recipe_179_fields_torch_free_and_axiom_v6_untouched() -> None:
    assert len(dataclasses.fields(pg.Recipe)) == 196
    assert pg.DEFAULT_RECIPE == "unified_v20"
    diff = subprocess.run(
        ["git", "diff", "--", "particlegan/_axiom/", "particlegan/axiom.py", "configs/forge/ideas/axiom-v6.json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert diff.stdout == "", f"archived axiom-v6 files were modified:\n{diff.stdout[:400]}"

    script = (
        "import importlib.util, sys\n"
        "class _Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'torch' or name.startswith('torch.'):\n"
        "            raise AssertionError('recipes.py imported torch')\n"
        "sys.meta_path.insert(0, _Block())\n"
        "spec = importlib.util.spec_from_file_location('r_v7', sys.argv[1])\n"
        "mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)\n"
        "f = mod.get_recipe_fields('axiom_v7')\n"
        "assert f['critic_formulation'] == 'axiom_v7' and f['optimizer_family'] == 'axiom_v7'\n"
        "assert f['prior_regularizer'] == 'axiom_v7' and f['betas'] == (0.0, 0.999)\n"
        "assert f['lr'] == 0.016 and f['d_lr_mult'] == 1.25 and f['prior_lr_mult'] == 2.5\n"
    )
    subprocess.run([sys.executable, "-I", "-c", script, str(REPO_ROOT / "particlegan/recipes.py")], check=True)


# ---------------------------------------------------------------------------
# 2. Forge Governance, Clock-Free Audit & Technique Signature
# ---------------------------------------------------------------------------


def test_forge_governance_clockfree_and_techniques() -> None:
    from experiments.forge.clockfree import source_audit
    from experiments.forge.contracts import validate_idea
    from experiments.forge.preflight import task_preflight
    from experiments.forge.techniques import technique_signature
    from experiments.forge.views import load_tasks

    rec_v7 = pg.get_recipe("axiom_v7", total_steps=1000)
    audit = source_audit(rec_v7.to_dict(), {})
    assert not audit["unexplained_clock_dependencies"], f"clock deps: {audit['unexplained_clock_dependencies']}"
    for mod in ("math_ops", "state", "atlas", "fiber", "prior", "critic", "transport", "optimizer", "loss"):
        assert f"particlegan/_axiom_v7/{mod}.py" in audit["source_sha256"]

    idea = json.loads((REPO_ROOT / "configs/forge/ideas/axiom-v7.json").read_text(encoding="utf-8"))
    assert idea["schema_version"] == 3 and idea["parent"] == "axiom-v6"
    validate_idea(idea)
    ov = idea["recipe_overrides"]
    assert ov["masked_mixture_weight"] == 0.0 and ov["masked_transport_weight"] == 0.0
    assert ov["imputer_component_weight"] == 0.0

    tasks = load_tasks(REPO_ROOT)
    for tid in (
        "bytegan_hypercube8",
        "bytegan_bigan_dictionary",
        "clockfree_audit_measurement_v1",
        "dcgan_performance_r256",
        "grid100_res16_tanh",
        "fl_law1_aniso_unequal_modes",
        "fl_law1_highd_rank_d32_v2",
        "fl_law2_groupnorm_and_vit_sprites_v2",
        "fl_law3_highd_orphan_d32_v2",
        "fl_law42_deep_resbn_and_conv1x1_v2",
        "fl_law5a_masked_obs_recovery",
        "fl_law5b_intrinsic_subspace_d64",
        "model_misgan_four_mode",
        "ring16_bigan_continuous",
    ):
        errs = task_preflight(tasks[tid], idea, {}, root=REPO_ROOT, tasks=tasks)
        assert errs == [], f"preflight failed for axiom-v7/{tid}: {errs}"

    sig_v7 = technique_signature(pg.get_recipe("axiom_v7"))
    sig_v6 = technique_signature(pg.get_recipe("axiom"))
    mechs = sig_v7["mechanisms"]
    assert mechs.get("axiom_v7_optimizer") and mechs.get("axiom_v7_critic") and mechs.get("axiom_v7_pullback")
    assert "t1c_transport" not in mechs
    assert sig_v7["mechanisms"] != sig_v6["mechanisms"]


# ---------------------------------------------------------------------------
# 3. Fail-Closed Schema-3 Validation & Fresh-Process Exact Continuation
# ---------------------------------------------------------------------------


def test_schema3_fail_closed_validation() -> None:
    rec = AxiomV7StepRecord()
    sd_rec = rec.state_dict()
    assert sd_rec["schema"] == SCHEMA_VERSION == 3 and sd_rec["formulation"] == "axiom_v7"
    for bad_schema in (1, 2, 999):
        bad = deepcopy(sd_rec)
        bad["schema"] = bad_schema
        with pytest.raises(ValueError):
            AxiomV7StepRecord().load_state_dict(bad)
    bad_form = deepcopy(sd_rec)
    bad_form["formulation"] = "axiom"
    with pytest.raises(ValueError):
        AxiomV7StepRecord().load_state_dict(bad_form)

    lin = nn.Linear(8, 4)
    opt = AxiomV7Optimizer(lin.parameters(), lr=0.016, betas=(0.0, 0.999))
    lin(torch.randn(8, 8)).square().mean().backward()
    opt.step()
    sd_opt = opt.state_dict()
    for bad_schema in (1, 2, 999):
        bad = deepcopy(sd_opt)
        bad["axiom_v7"]["schema"] = bad_schema
        with pytest.raises(ValueError):
            AxiomV7Optimizer(nn.Linear(8, 4).parameters(), lr=0.016, betas=(0.0, 0.999)).load_state_dict(bad)
    # m_unit forbidden when beta1 == 0.0
    bad_m = deepcopy(sd_opt)
    first_k = next(iter(bad_m["state"]))
    bad_m["state"][first_k]["m_unit"] = torch.zeros_like(bad_m["state"][first_k]["v_unit"])
    with pytest.raises(ValueError):
        AxiomV7Optimizer(nn.Linear(8, 4).parameters(), lr=0.016, betas=(0.0, 0.999)).load_state_dict(bad_m)
    # Corrupt ns_u length rejected
    bad_ns = deepcopy(sd_opt)
    bad_ns["state"][first_k]["ns_u"] = torch.ones(999)
    with pytest.raises(ValueError):
        AxiomV7Optimizer(nn.Linear(8, 4).parameters(), lr=0.016, betas=(0.0, 0.999)).load_state_dict(bad_ns)

    # Prior regularizer, atlas, and fiber bank reject schema != 3.
    reg = AxiomV7PriorRegularizer(max_prototypes=8)
    for bad_schema in (1, 2, 999):
        bad_r = deepcopy(reg.state_dict())
        bad_r["schema"] = bad_schema
        with pytest.raises(ValueError):
            AxiomV7PriorRegularizer(max_prototypes=8).load_state_dict(bad_r)
    atlas = PrototypeAtlasV7(max_prototypes=8)
    bad_a = deepcopy(atlas.state_dict())
    bad_a["schema"] = 2
    with pytest.raises(ValueError):
        PrototypeAtlasV7(max_prototypes=8).load_state_dict(bad_a)
    bank = AxiomV7CondFiberBank()
    bad_b = deepcopy(bank.to_packet())
    bad_b["schema"] = 2
    with pytest.raises(ValueError):
        AxiomV7CondFiberBank().load_packet(bad_b)


def test_fresh_process_exact_continuation_all_6_boundaries(tmp_path: Path) -> None:
    """Fresh-process torch.equal continuation across all 6 Axiom v7 mechanism boundaries."""
    # Boundary 1 & 3: MoG pullback trainer across scale shock (1x -> 50x) + atlas merge/split/drift cache.
    ckpt_mog = tmp_path / "mog_boundary.pt"
    run_script = (
        "import sys, torch\n"
        "from torch import nn\n"
        "import particlegan as pg\n"
        "mode, ckpt_path = sys.argv[1], sys.argv[2]\n"
        "def make_trainer():\n"
        "    rec = pg.get_recipe('axiom_v7', prior_kind='mog', sigma_rel=0.05, num_particles=32, z_dim=2, batch_size=32, total_steps=50)\n"
        "    g = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 2))\n"
        "    d = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 1))\n"
        "    p = rec.make_prior()\n"
        "    for i, m in enumerate((g, d, p)): pg.init.deterministic_orthogonal_(m, seed=i * 11)\n"
        "    return pg.GANTrainer(rec, g, d, prior=p, max_steps=50, seed=0)\n"
        "rng = torch.Generator().manual_seed(77)\n"
        "centers = torch.tensor([[-2.0, -2.0], [-2.0, 2.0], [2.0, -2.0], [2.0, 2.0]])\n"
        "batches = [(50.0 if t >= 3 else 1.0) * (centers[torch.randint(0, 4, (32,), generator=rng)] + 0.1 * torch.randn((32, 2), generator=rng)) for t in range(6)]\n"
        "if mode == 'ref':\n"
        "    tr = make_trainer()\n"
        "    for b in batches: tr.step(b)\n"
        "    torch.save({'G': tr.G.state_dict(), 'D': tr.D.state_dict(), 'z': tr.prior.z.detach()}, ckpt_path)\n"
        "elif mode == 'save':\n"
        "    tr = make_trainer()\n"
        "    for b in batches[:3]: tr.step(b)\n"
        "    torch.save(tr.state_dict(), ckpt_path)\n"
        "elif mode == 'resume':\n"
        "    tr = make_trainer()\n"
        "    tr.load_state_dict(torch.load(ckpt_path, weights_only=False))\n"
        "    for b in batches[3:]: tr.step(b)\n"
        "    torch.save({'G': tr.G.state_dict(), 'D': tr.D.state_dict(), 'z': tr.prior.z.detach()}, ckpt_path + '.out')\n"
    )
    ref_path = tmp_path / "ref.pt"
    subprocess.run([sys.executable, "-c", run_script, "ref", str(ref_path)], cwd=str(REPO_ROOT), check=True)
    subprocess.run([sys.executable, "-c", run_script, "save", str(ckpt_mog)], cwd=str(REPO_ROOT), check=True)
    subprocess.run([sys.executable, "-c", run_script, "resume", str(ckpt_mog)], cwd=str(REPO_ROOT), check=True)
    ref_out = torch.load(ref_path, weights_only=False)
    res_out = torch.load(str(ckpt_mog) + ".out", weights_only=False)
    assert torch.equal(ref_out["z"], res_out["z"]), "Prior z diverged across scale-shock/atlas boundary"
    for k in ref_out["G"]:
        assert torch.equal(ref_out["G"][k], res_out["G"][k]), f"G.{k} diverged"
    for k in ref_out["D"]:
        assert torch.equal(ref_out["D"][k], res_out["D"][k]), f"D.{k} diverged"

    # Boundary 2: Spectral NS activation (rank-1 matrix with ns_u cached power vector).
    torch.manual_seed(61)
    u, v = torch.randn(16, 1), torch.randn(1, 16)
    l_ref = nn.Linear(16, 16, bias=False)
    with torch.no_grad():
        l_ref.weight.copy_(u @ v + 1e-4 * torch.randn(16, 16))
    l_res = deepcopy(l_ref)
    o_ref = AxiomV7Optimizer(l_ref.parameters(), lr=0.03, betas=(0.0, 0.999))
    o_res = AxiomV7Optimizer(l_res.parameters(), lr=0.03, betas=(0.0, 0.999))
    grads = [torch.randn(16, 16) for _ in range(4)]
    for t in range(4):
        l_ref.weight.grad = grads[t].clone()
        o_ref.step()
    for t in range(2):
        l_res.weight.grad = grads[t].clone()
        o_res.step()
    assert "ns_u" in o_res.state[l_res.weight]
    sd_m, sd_o = deepcopy(l_res.state_dict()), deepcopy(o_res.state_dict())
    l_fresh = nn.Linear(16, 16, bias=False)
    l_fresh.load_state_dict(sd_m)
    o_fresh = AxiomV7Optimizer(l_fresh.parameters(), lr=0.03, betas=(0.0, 0.999))
    o_fresh.load_state_dict(sd_o)
    for t in range(2, 4):
        l_fresh.weight.grad = grads[t].clone()
        o_fresh.step()
    assert torch.equal(l_ref.weight.detach(), l_fresh.weight.detach()), "Spectral NS ns_u resume diverged"

    # Boundary 4: Conditional Fiber Bank (DDGAN) exact continuation.
    torch.manual_seed(67)
    rec_r, rec_s = AxiomV7StepRecord(), AxiomV7StepRecord()
    xs = [torch.randn(32, 2) for _ in range(4)]
    ys = [torch.randn(32, 2) for _ in range(4)]
    cs = [torch.randn(32, 2) for _ in range(4)]
    ds = [torch.randint(0, 2, (32, 1)) for _ in range(4)]
    for t in range(4):
        out_r = conditional_fiber_loss(xs[t].clone().requires_grad_(True), ys[t], cs[t], cond_disc=ds[t], record=rec_r)
    for t in range(2):
        conditional_fiber_loss(xs[t].clone().requires_grad_(True), ys[t], cs[t], cond_disc=ds[t], record=rec_s)
    rec_f = AxiomV7StepRecord()
    rec_f.load_state_dict(deepcopy(rec_s.state_dict()))
    for t in range(2, 4):
        out_f = conditional_fiber_loss(xs[t].clone().requires_grad_(True), ys[t], cs[t], cond_disc=ds[t], record=rec_f)
    assert torch.equal(out_r.detach(), out_f.detach()), "Conditional fiber bank resume diverged"

    # Boundary 5: Law 3.1 independent-mask co-observed transport exact continuation.
    torch.manual_seed(71)
    d_r, d_s = _MaskD(4, 16), _MaskD(4, 16)
    d_s.load_state_dict(d_r.state_dict())
    rr, rs = AxiomV7StepRecord(), AxiomV7StepRecord()
    _attach_axiom_v7_critic_hook(d_r, rr)
    _attach_axiom_v7_critic_hook(d_s, rs)
    lr_fn, ls_fn = AxiomV7GANLoss(record=rr), AxiomV7GANLoss(record=rs)
    masks_pool = torch.tensor([[1.0, 1.0, 1.0, 0.0], [1.0, 1.0, 0.0, 1.0], [1.0, 0.0, 1.0, 1.0], [0.0, 1.0, 1.0, 1.0]])
    m_batches = [(torch.randn(32, 4), torch.randn(32, 4), masks_pool[torch.randint(0, 4, (32,))]) for _ in range(4)]
    for xf, yr, m in m_batches:
        out_mr = lr_fn.g_loss(d_r(xf.clone().requires_grad_(True) * m, m), d_r(yr * m, m))
    for xf, yr, m in m_batches[:2]:
        ls_fn.g_loss(d_s(xf.clone().requires_grad_(True) * m, m), d_s(yr * m, m))
    d_f = deepcopy(d_s)
    rf = AxiomV7StepRecord()
    rf.load_state_dict(deepcopy(rs.state_dict()))
    _attach_axiom_v7_critic_hook(d_f, rf)
    lf_fn = AxiomV7GANLoss(record=rf)
    for xf, yr, m in m_batches[2:]:
        out_mf = lf_fn.g_loss(d_f(xf.clone().requires_grad_(True) * m, m), d_f(yr * m, m))
    assert torch.equal(out_mr.detach(), out_mf.detach()), "Masked transport resume diverged"

    # Boundary 6: BF16/FP16 FP32-state preservation + pending 2-loss direction_blend resume.
    for dt in (torch.bfloat16, torch.float16):
        torch.manual_seed(73)
        m_ref = nn.Linear(8, 4).to(dt)
        m_res = deepcopy(m_ref)
        o_ref = AxiomV7Optimizer(m_ref.parameters(), lr=0.016, betas=(0.0, 0.999))
        o_res = AxiomV7Optimizer(m_res.parameters(), lr=0.016, betas=(0.0, 0.999))
        inp = [torch.randn(8, 8).to(dt) for _ in range(4)]
        for t in range(4):
            o_ref.zero_grad()
            m_ref(inp[t]).float().square().mean().backward()
            o_ref.step()
        for t in range(2):
            o_res.zero_grad()
            m_res(inp[t]).float().square().mean().backward()
            o_res.step()
        m_fr = nn.Linear(8, 4).to(dt)
        m_fr.load_state_dict(deepcopy(m_res.state_dict()))
        o_fr = AxiomV7Optimizer(m_fr.parameters(), lr=0.016, betas=(0.0, 0.999))
        o_fr.load_state_dict(deepcopy(o_res.state_dict()))
        for st in o_fr.state.values():
            for val in st.values():
                if isinstance(val, torch.Tensor):
                    assert val.dtype == torch.float32
        for t in range(2, 4):
            o_fr.zero_grad()
            m_fr(inp[t]).float().square().mean().backward()
            o_fr.step()
        for pa, pb in zip(m_ref.parameters(), m_fr.parameters()):
            assert torch.equal(pa.detach(), pb.detach()), f"Low-precision {dt} resume diverged"

    torch.manual_seed(79)
    g_ref = _VecG(2, 2, 16)
    g_res = deepcopy(g_ref)
    og_ref = AxiomV7Optimizer(g_ref.parameters(), lr=0.016, betas=(0.0, 0.999), direction_blend=True)
    og_res = AxiomV7Optimizer(g_res.parameters(), lr=0.016, betas=(0.0, 0.999), direction_blend=True)
    z = torch.randn(16, 2)
    for mod, opt in ((g_ref, og_ref), (g_res, og_res)):
        out = mod(z)
        l0, l1 = (out - 1.0).square().mean(), (out + 1.0).square().mean()
        opt.zero_grad()
        constraint_geometry_backward(l0 + l1, opt, (l0, l1))
    g_fr = deepcopy(g_res)
    for pf, pr in zip(g_fr.parameters(), g_res.parameters()):
        pf.grad = pr.grad.detach().clone()
    og_fr = AxiomV7Optimizer(g_fr.parameters(), lr=0.016, betas=(0.0, 0.999), direction_blend=True)
    og_fr.load_state_dict(deepcopy(og_res.state_dict()))
    og_ref.step()
    og_fr.step()
    for pa, pb in zip(g_ref.parameters(), g_fr.parameters()):
        assert torch.equal(pa.detach(), pb.detach()), "Pending direction_blend resume diverged"


def test_clockfree_horizon_invariance_v7() -> None:
    def _run(total_steps: int):
        rec = pg.get_recipe(
            "axiom_v7", prior_kind="mog", sigma_rel=0.05, num_particles=32, z_dim=2, batch_size=32, total_steps=total_steps
        )
        g, d = _VecG(2, 2, 24), _VecD(2, 24)
        p = rec.make_prior()
        _init_deterministic(g, d, p, seed=0)
        tr = pg.GANTrainer(rec, g, d, prior=p, max_steps=total_steps, seed=0)
        rng = torch.Generator().manual_seed(999)
        centers = torch.tensor([[-2.0, -2.0], [-2.0, 2.0], [2.0, -2.0], [2.0, 2.0]])
        last = None
        for _ in range(5):
            b = centers[torch.randint(0, 4, (32,), generator=rng)] + 0.1 * torch.randn((32, 2), generator=rng)
            last = tr.step(b)
        return tr, last

    t_short, l_short = _run(100)
    t_long, l_long = _run(5000)
    assert float(l_short["loss_d"]) == float(l_long["loss_d"])
    assert float(l_short["loss_g"]) == float(l_long["loss_g"])
    assert torch.equal(t_short.prior.z, t_long.prior.z)
    for k in t_short.G.state_dict():
        assert torch.equal(t_short.G.state_dict()[k], t_long.G.state_dict()[k])


# ---------------------------------------------------------------------------
# 4. Targeted CUDA Verification Suite (RTX A6000)
# ---------------------------------------------------------------------------


@pytest.mark.cuda
def test_cuda_fiber_zero_cpu_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA required")
    dev = torch.device("cuda:0")
    cpu_calls = []
    orig_cpu = torch.Tensor.cpu

    def spy_cpu(self, *args, **kwargs):
        if self.device.type == "cuda":
            cpu_calls.append(self.shape)
        return orig_cpu(self, *args, **kwargs)

    torch.manual_seed(101)
    rec = AxiomV7StepRecord()
    x_f = torch.randn(32, 4, device=dev, requires_grad=True)
    y_r = torch.randn(32, 4, device=dev)
    c = torch.randn(32, 4, device=dev)
    cd = torch.randint(0, 3, (32, 1), device=dev)
    monkeypatch.setattr(torch.Tensor, "cpu", spy_cpu)
    loss = conditional_fiber_loss(x_f, y_r, c, cond_disc=cd, record=rec)
    loss.backward()
    assert not cpu_calls, f"CUDA fiber.py performed .cpu() transfers: {cpu_calls}"
    assert isinstance(rec._cond_bank_obj, AxiomV7CondFiberBank)


@pytest.mark.cuda
def test_cuda_bn_dcgan_4b_me_rms_and_linear_conv1x1_parity() -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA required")
    dev = torch.device("cuda:0")
    torch.manual_seed(103)
    net = nn.Sequential(nn.Conv2d(3, 16, 3, padding=1), nn.BatchNorm2d(16), nn.SiLU(), nn.Conv2d(16, 1, 1)).to(dev)
    opt = AxiomV7Optimizer(net.parameters(), lr=0.016, betas=(0.0, 0.999))
    opt.bind_module_layouts((net,))
    for _ in range(8):
        opt.zero_grad()
        (net(torch.randn(16, 3, 16, 16, device=dev)) - 0.5).square().mean().backward()
        opt.step()
    assert opt.log2_damp == 0.0
    assert opt.trust_scale <= 2.0
    for st in opt.state.values():
        assert "m_unit" not in st and st["v_unit"].dtype == torch.float32

    # 2D Linear == 4D Conv1x1 coord_scale & penalty parity on CUDA at dim=320.
    from particlegan._axiom_v7.critic import coord_scale as cs_fn

    xr = torch.randn(16, 320, device=dev)
    assert torch.allclose(
        cs_fn(xr, xr, AxiomV7StepRecord()),
        cs_fn(xr.view(16, 320, 1, 1), xr.view(16, 320, 1, 1), AxiomV7StepRecord()),
        rtol=1e-5,
        atol=1e-5,
    )


@pytest.mark.cuda
def test_cuda_ellipse_spd_masked_and_bigan() -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA required")
    import math
    from particlegan._axiom_v7.atlas import cov_shrink_mp
    from particlegan._axiom_v7.math_ops import co_observed_sq_dist
    from particlegan._axiom_v7.state import set_active_prior_rows
    from particlegan._axiom_v7.transport import AxiomV7TransportLoss

    dev = torch.device("cuda:0")
    torch.manual_seed(202)
    # 1. 10:1 ellipse aspect preservation + D=32 SPD rank on CUDA
    cov_2d = torch.tensor([[[100.0, 0.0], [0.0, 1.0]]], device=dev)
    eigs_2d = torch.linalg.eigvalsh(cov_shrink_mp(cov_2d, torch.tensor([16.0], device=dev))[0])
    assert float((eigs_2d[-1] / eigs_2d[0]).sqrt()) >= 9.0
    s32 = torch.randn(16, 32, device=dev)
    eigs_32 = torch.linalg.eigvalsh(cov_shrink_mp(((s32.T @ s32) / 16.0).unsqueeze(0), torch.tensor([16.0], device=dev))[0])
    assert float(eigs_32.min()) > 1e-4

    # 2. Independent-mask M1 _|_ M2 zero shrinkage bias on CUDA
    masks_pool = torch.tensor(
        [[1.0, 1.0, 1.0, 0.0], [1.0, 1.0, 0.0, 1.0], [1.0, 0.0, 1.0, 1.0], [0.0, 1.0, 1.0, 1.0]], device=dev
    )
    target = torch.tensor([2.0, -2.0, 1.5, -1.5], device=dev)
    x_p = nn.Parameter(torch.zeros(4, device=dev))
    opt_u = torch.optim.SGD([x_p], lr=0.15)
    for _ in range(100):
        m1 = masks_pool[torch.randint(0, 4, (64,), device=dev)]
        m2 = masks_pool[torch.randint(0, 4, (64,), device=dev)]
        y = target.unsqueeze(0).expand(64, 4) + 0.05 * torch.randn(64, 4, device=dev)
        sq, scale, valid = co_observed_sq_dist(x_p.unsqueeze(0).expand(64, 4) * m1, m1, y * m2, m2)
        opt_u.zero_grad()
        (sq * (scale * scale))[valid].mean().backward()
        opt_u.step()
    assert float((x_p.detach() - target).norm() / target.norm()) < 0.06

    # 3. Continuous BiGAN recon_rmse drop on CUDA
    n_modes = 8
    angles = torch.linspace(0.0, 2.0 * math.pi, n_modes + 1, device=dev)[:-1]
    centers = 2.0 * torch.stack((angles.cos(), angles.sin()), dim=-1)
    prior = pg.MoGParticlePrior(num_particles=64, z_dim=2, sigma=0.12, standardize=False, device=dev, learnable=True)
    with torch.no_grad():
        prior.z.copy_(centers[torch.arange(64, device=dev) % n_modes])
    enc = nn.Sequential(nn.Linear(2, 64), nn.SiLU(), nn.Linear(64, 2)).to(dev)
    opt_e = torch.optim.Adam(enc.parameters(), lr=0.015)
    tr, rec = AxiomV7TransportLoss(), AxiomV7StepRecord()
    with torch.no_grad():
        x_ev = centers[torch.arange(256, device=dev) % n_modes] + 0.12 * torch.randn(256, 2, device=dev)
        rmse_init = float((enc(x_ev) - x_ev).square().mean().sqrt())
    for _ in range(80):
        zf, rows = prior.sample(128)
        xr = centers[torch.randint(0, n_modes, (128,), device=dev)] + 0.12 * torch.randn(128, 2, device=dev)
        zr = enc(xr)
        set_active_prior_rows(prior.z, rows)
        rec._active_prior_table, rec._active_batch_rows = prior.z, rows.detach()
        loss = tr.joint_relativistic_loss(
            torch.cat((zf, zf), -1),
            torch.cat((xr, zr), -1),
            torch.zeros(128, device=dev, requires_grad=True),
            torch.zeros(128, device=dev, requires_grad=True),
            record=rec,
        )
        opt_e.zero_grad()
        loss.backward()
        opt_e.step()
    with torch.no_grad():
        rmse_final = float((enc(x_ev) - x_ev).square().mean().sqrt())
    assert rmse_final < 0.10 * rmse_init and rmse_final < 0.15


@pytest.mark.cuda
def test_cuda_grid100_host_syncs_at_most_4_per_step() -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA required")
    from scripts.axiom_four_laws_benchmark import (
        SimpleMLPDiscriminator,
        SimpleMLPGenerator,
        _count_host_syncs,
        sample_100gaussians,
    )

    dev = torch.device("cuda:0")
    rec = pg.get_recipe("axiom_v7", num_particles=1024, z_dim=2, prior_kind="mog", batch_size=256)
    gen = SimpleMLPGenerator(2, 128, n_hidden=3, out_dim=2).to(dev)
    crit = SimpleMLPDiscriminator(2, 128, n_hidden=3).to(dev)
    prior = pg.MoGParticlePrior(num_particles=1024, z_dim=2, sigma=0.025, device=dev)
    for mod in (gen, crit, prior):
        pg.init.deterministic_orthogonal_(mod, seed=0)
    trainer = pg.GANTrainer(rec, gen, crit, prior=prior, seed=0)
    rng = torch.Generator(device=dev).manual_seed(0)
    batches = [sample_100gaussians(256, dev, generator=rng) for _ in range(25)]
    for batch in batches[:10]:
        trainer.step(batch)
    with _count_host_syncs(dev) as sc:
        for batch in batches[10:25]:
            trainer.step(batch)
    syncs_per_step = sum(sc.values()) / 15.0
    assert syncs_per_step <= 4.0, f"grid100 CUDA syncs/step={syncs_per_step:.2f} exceeded <= 4.0 budget ({sc})"


@pytest.mark.cuda
def test_cuda_deterministic_all_regimes_v7() -> None:
    if not torch.cuda.is_available():
        pytest.skip("CUDA required")
    script = (
        "import torch\n"
        "from torch import nn\n"
        "import particlegan as pg\n"
        "torch.use_deterministic_algorithms(True)\n"
        "dev = torch.device('cuda:0')\n"
        "def run_case(rec, g, d, prior, batches):\n"
        "    for i, m in enumerate((g, d, prior)):\n"
        "        pg.init.deterministic_orthogonal_(m, seed=i * 11)\n"
        "    tr = pg.GANTrainer(rec, g.to(dev), d.to(dev), prior=prior.to(dev), max_steps=50, seed=0)\n"
        "    for b in batches:\n"
        "        out = tr.step(b.to(dev))\n"
        "        assert torch.isfinite(out['loss_d']) and torch.isfinite(out['loss_g'])\n"
        "rng = torch.Generator().manual_seed(0)\n"
        "centers = torch.tensor([[-2.0, -2.0], [-2.0, 2.0], [2.0, -2.0], [2.0, 2.0]])\n"
        "mog_batches = [centers[torch.randint(0, 4, (32,), generator=rng)] + 0.1 * torch.randn((32, 2), generator=rng) for _ in range(4)]\n"
        "rec_mog = pg.get_recipe('axiom_v7', prior_kind='mog', sigma_rel=0.05, num_particles=32, z_dim=2, batch_size=32, total_steps=50)\n"
        "g1 = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 2))\n"
        "d1 = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 1))\n"
        "run_case(rec_mog, g1, d1, rec_mog.make_prior(), mog_batches)\n"
        "atoms = torch.eye(4)\n"
        "atom_batches = [atoms[torch.randint(0, 4, (32,), generator=rng)] for _ in range(4)]\n"
        "rec_at = pg.get_recipe('axiom_v7', num_particles=8, z_dim=2, batch_size=32, total_steps=50)\n"
        "g2 = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 4))\n"
        "d2 = nn.Sequential(nn.Linear(4, 24), nn.SiLU(), nn.Linear(24, 1))\n"
        "run_case(rec_at, g2, d2, pg.ParticlePrior(8, 2, learnable=True), atom_batches)\n"
        "ang = [torch.rand((32,), generator=rng) * 3.14159 for _ in range(3)]\n"
        "arc_batches = [torch.stack((torch.cos(a), torch.sin(a)), dim=-1) for a in ang]\n"
        "rec_arc = pg.get_recipe('axiom_v7', num_particles=16, z_dim=2, batch_size=32, total_steps=50)\n"
        "g3 = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 2))\n"
        "d3 = nn.Sequential(nn.Linear(2, 24), nn.SiLU(), nn.Linear(24, 1))\n"
        "run_case(rec_arc, g3, d3, pg.ParticlePrior(16, 2, learnable=True), arc_batches)\n"
        "rec_cv = pg.get_recipe('axiom_v7', num_particles=16, z_dim=8, batch_size=8, total_steps=50)\n"
        "g4 = nn.Sequential(nn.Linear(8, 8 * 4 * 4), nn.Unflatten(1, (8, 4, 4)), nn.ConvTranspose2d(8, 8, 4, 2, 1), nn.BatchNorm2d(8), nn.ReLU(), nn.ConvTranspose2d(8, 1, 4, 2, 1), nn.Tanh())\n"
        "d4 = nn.Sequential(nn.Conv2d(1, 8, 4, 2, 1), nn.BatchNorm2d(8), nn.LeakyReLU(0.2), nn.Conv2d(8, 8, 4, 2, 1), nn.BatchNorm2d(8), nn.LeakyReLU(0.2), nn.Flatten(), nn.Linear(8 * 4 * 4, 1))\n"
        "img_batches = [torch.randn((8, 1, 16, 16), generator=rng).clamp(-1.0, 1.0) for _ in range(3)]\n"
        "run_case(rec_cv, g4, d4, pg.ParticlePrior(16, 8, learnable=True), img_batches)\n"
    )
    env = dict(os.environ)
    env["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"deterministic CUDA check failed:\n{proc.stderr}\n{proc.stdout}"

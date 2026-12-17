"""Proxy host `api-line1d-proxy-exact` (policy v4, D5): the H1 host shape on a different 1-D law.

Binding: OWNER-DECISIONS-placement-2026-12-16 D5 (new scored proxy identity, gating, frozen before any candidate runs,
law differs from H1, H1 references and witness unread), DECISION section 4.2, v4/SPEC-B.md section 3.

Host (task-owned, identical to the H1 card's `host` block): master lib.toy_models.SimpleMLPGenerator(4, 96, 3, 1) and
SimpleMLPDiscriminator(1, 96, 3, fourier 3), recipe.make_prior(init_std .5, 256 rows, z_dim 4), the ring-branch
initialisation order, GANTrainer(serial_backward, foreach/fused off), batch 128, 1200 updates, 24 checks, terminal 5,
seed 0, data streams seed (critic) and seed+101 (generator). Only the law (proxy_law.DECLARED) and the scorer
(proxy_law.score_table) differ. The construction mirrors h1_host.Line3Fixture line for line; the served-law pins,
served table, membership check and exact run loop are h1_host's own functions (one implementation).

Refusals: no card -> no training (construction_only builds without one and refuses step()); the card must be the
frozen ADMITTED proxy card (gap_v3.card_state) with exactly the proxy_law gates; the recipe is named explicitly.
Only test subclasses may bind another law/scorer; run/run_proxy.py refuses any fixture class but ProxyFixture.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import sys
from pathlib import Path

import numpy as np
import torch

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import common  # noqa: E402
import gap_v3  # noqa: E402
import h1_host  # noqa: E402  (ensures the declared checkout is on sys.path; pins, table, membership, run loop)
import proxy_law  # noqa: E402
import served_pins  # noqa: E402

from benchmarks.toy_audit import api_contract as contract  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture, _view  # noqa: E402
from benchmarks.toy_audit.reproducibility import DEFAULT_SEED, construction_rng  # noqa: E402
from lib.toy_models import SimpleMLPDiscriminator, SimpleMLPGenerator  # noqa: E402
from particlegan import GANTrainer, Recipe, get_recipe, init  # noqa: E402

SCHEMA = "v4-proxy-host-v1"
ROWS = common.ROWS
HOST = deepcopy(h1_host.HOST)          # == the H1 card host.architecture block (tests assert it)
CASE_RESOURCES = dict(batch_size=128, default_steps=1200, eval_samples=4096, evaluation_observations=common.CHECKS,
                      particles=ROWS, protocol_seed=common.SEED, terminal_observations=common.TERMINAL, z_dim=4)
SAMPLING = h1_host.SAMPLING            # same pure-atom served law and exact table read as H1
GATES = proxy_law.GATE_METRICS
CDF_GRID = np.linspace(-2.6, 4.2, 341)


class ProxyRefusedError(ValueError):
    """The proxy host refuses to build, train or observe (missing/invalid frozen card, construction-only training)."""


def law_block(law=proxy_law.DECLARED):
    d = law.to_dict()
    d.update(formula=(f"{law.masses[0]:.2f} N({law.means[0]:.2f}, {law.sds[0]:.2f}^2) + "
                      f"{law.masses[1]:.2f} N({law.means[1]:.2f}, {law.sds[1]:.2f}^2)"),
             mass_reference=f"allocation a_k/{law.rows} = {list(law.alloc)} (never the raw masses)",
             sampler=("proxy_law.ProxyLaw.sample(n, generator): u = rand(n), g = randn(n) (float64, this order); "
                      "component 0 iff u < masses[0]; x = mu_k + sd_k g; float32 (n, 1)"))
    return d


def proxy_case(law=proxy_law.DECLARED):
    """The proxy case dict (kind line1d_proxy). Resources equal the H1 card's host.case block."""
    law_d = law_block(law)
    return dict(
        id=common.ID_PROXY, kind="line1d_proxy",
        title="Line1d proxy (exact atoms): gating 1-D zero-sigma table identity",
        goal=("Place 256 equal-weight atoms on the 1-D law " + law_d["formula"] + ": cell masses at the "
              f"{law.alloc[0]}/{law.alloc[1]} allocation, each component's location and width (exact W1, log sd), "
              "no mass outside the two cores, and the whole-law CDF."),
        **CASE_RESOURCES, default_recipe=None,
        recipe_rule="named explicitly with --recipe; the resolved recipe is executed exactly",
        profile={"init_std": 0.5}, law=law_d, law_sha256=common.json_sha256(law_d), host=deepcopy(HOST),
        sampling=SAMPLING,
        thresholds={"source": "frozen admitted proxy card (v4 step C), passed as ProxyFixture(card=...)",
                    "gates": [[m, "<="] for m in GATES],
                    "scoring": "exact on the 256-row served table; weights 1/256"},
        initialization="Public deterministic_orthogonal_ for G, D and the prior locations (ring8 host order).",
        checkpoint_capabilities=dict(state_export="complete", resume=False, exact_continuation=False),
        checkpoint_note="state_dict/load_state_dict are inherited from VectorFixture; continuation is unverified.",
        scope=("Gating proxy 1-D pure-atom identity of the v4 next selection (D5); its law differs from H1 in every "
               "parameter family. Never a Forge holdout and never the H1 confirmation."),
        role="gating selection identity (proxy 1-D table)",
        label_on_pass="exact sustained PASS at seed 0", label_on_fail="exact FAIL at seed 0",
        provider="proxy_host", comparison_version=h1_host.COMPARISON_VERSION)


def score_proxy_table(table, table_sha256):
    """Exact proxy metrics through the provenance guard (proxy_law.score_table)."""
    return dict(proxy_law.score_table(common.ID_PROXY, table, table_sha256))


def validate_card(card):
    """A frozen ADMITTED proxy card with exactly the proxy gates; raises ProxyRefusedError."""
    if not isinstance(card, dict) or card.get("id") != common.ID_PROXY:
        raise ProxyRefusedError(f"card id {(card or {}).get('id')!r} is not {common.ID_PROXY}")
    if card.get("cohort") != "atoms" or card.get("rows") != ROWS or card.get("dim") != 1:
        raise ProxyRefusedError("proxy card must declare cohort atoms, rows 256, dim 1")
    state, why = gap_v3.card_state(card)
    if state != "ADMITTED":
        raise ProxyRefusedError(f"proxy card is {state}: {why}")
    if card.get("structural") not in ([], None):
        raise ProxyRefusedError("the proxy declares no structural gates")
    metrics = [g.get("metric") for g in card["gates"]]
    if sorted(metrics) != sorted(GATES) or any(g.get("op") != "<=" for g in card["gates"]):
        raise ProxyRefusedError(f"proxy gates {metrics} != {list(GATES)} (all '<=')")
    ev, host = card.get("evaluator") or {}, card.get("host") or {}
    code = [(ev.get("file"), ev.get("file_sha256")), (host.get("module"), host.get("module_sha256")),
            (host.get("runner"), host.get("runner_sha256")), *(card.get("witness_code_sha256") or {}).items()]
    for rel, sha in code:      # review fix: the code behind the frozen thresholds is the code that runs
        if not rel or not sha or not (common.O / rel).is_file() or common.sha256_file(common.O / rel) != sha:
            raise ProxyRefusedError(f"proxy card code binding: {rel!r} is missing or its sha256 is not {str(sha)[:16]}")
    return card


def flatten_metrics(raw):
    """Scalar metrics for contract.validate_observation (gate metrics first; per-component lists as name_k)."""
    out = {}
    for name in (*GATES, *sorted(set(raw) - set(GATES))):
        value = raw.get(name)
        if isinstance(value, (bool, np.bool_)):
            out[name] = bool(value)
        elif isinstance(value, (int, float, np.integer, np.floating)):
            out[name] = float(value) if isinstance(value, (float, np.floating)) else int(value)
        elif isinstance(value, (list, tuple)):
            for k, part in enumerate(value):
                if isinstance(part, (int, float, np.integer, np.floating)) and not isinstance(part, bool):
                    out[f"{name}_{k}"] = float(part)
    return out


def _ecdf_path(table):
    return h1_host._ecdf_path(table)


class ProxyFixture(VectorFixture):
    """Proxy host: the H1 host construction (master ring8 host, out_dim 1, critic input 1) on proxy_law.DECLARED."""
    law = proxy_law.DECLARED
    exact_scorer = staticmethod(score_proxy_table)

    def __init__(self, case, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None,
                 recipe_overrides=None, recipe=None, card=None, construction_only=False):
        if case.get("kind") != "line1d_proxy" or case.get("id") != common.ID_PROXY:
            raise ValueError("ProxyFixture hosts only the api-line1d-proxy-exact case")
        law_d = law_block(self.law)
        if case["host"] != HOST or case["law"] != law_d or case["law_sha256"] != common.json_sha256(law_d):
            raise ValueError("proxy case host/law differs from the declared task identity")
        if type(construction_only) is not bool:
            raise ValueError("construction_only must be a boolean")
        if card is None and not construction_only:
            raise ProxyRefusedError("the proxy host refuses to build without a frozen admitted card "
                                    "(construction_only=True builds without one and cannot train)")
        self.card = None if card is None else deepcopy(validate_card(card))
        self.card_sha256 = None if card is None else common.json_sha256(card)
        self.construction_only = construction_only
        self.metadata = deepcopy(case)
        self.case_id = case["id"]
        self.device = torch.device(device)
        self.seed = seed
        self.completed_steps = 0
        self.execution_steps = case["default_steps"] if max_steps is None else max_steps
        if type(self.execution_steps) is not int or not 1 <= self.execution_steps <= case["default_steps"]:
            raise ValueError("max_steps must be a positive prefix of the declared full budget")
        if type(seed) is not int or seed < 0:
            raise ValueError("seed must be a nonnegative integer")
        if recipe_name == "auto":
            raise ValueError("the proxy recipe is named explicitly; 'auto' is not accepted")
        if recipe_overrides:
            raise contract.UnsupportedRecipeOverrides("the proxy executes the named recipe exactly; no overrides")
        options = dict(num_particles=case["particles"], z_dim=case["z_dim"], batch_size=case["batch_size"])
        if recipe is not None:
            if not isinstance(recipe, Recipe):
                raise ValueError("recipe must be a complete particlegan.Recipe")
            if any(getattr(recipe, field) != value for field, value in options.items()):
                raise ValueError("supplied Recipe resources differ from the declared task")
            if recipe.prior_kind != "particles":
                raise ValueError("supplied Recipe initial prior law differs from the declared task")
            self.recipe = recipe
        else:
            if not isinstance(recipe_name, str) or not recipe_name:
                raise ValueError("recipe_name or a complete Recipe is required")
            if get_recipe(recipe_name).continuous_policy is None:
                options["total_steps"] = case["default_steps"]
            self.recipe = get_recipe(recipe_name, **options)
        self.recipe_overrides = {}
        host_g, host_d = case["host"]["G"], case["host"]["D"]
        if self.recipe.z_dim != host_g["z_dim"]:
            raise ValueError("recipe z_dim differs from the declared host")
        self.data_rng = torch.Generator(device="cpu").manual_seed(seed)
        self.generator_data_rng = torch.Generator(device="cpu").manual_seed(seed + 101)
        self.batch_sequence_sha256 = hashlib.sha256(b"toy-batches-v2").hexdigest()
        cuda = ([self.device.index if self.device.index is not None else torch.cuda.current_device()]
                if self.device.type == "cuda" else [])
        with torch.random.fork_rng(devices=cuda):
            torch.default_generator.manual_seed(seed)
            if cuda:
                with torch.cuda.device(cuda[0]):
                    torch.cuda.manual_seed(seed)
            with torch.device(self.device):
                prior = self.recipe.make_prior(generator=torch.Generator(device=self.device).manual_seed(seed),
                                               init_std=case["profile"]["init_std"],
                                               **case.get("prior_options", {}))
                generator = SimpleMLPGenerator(self.recipe.z_dim, host_g["hidden_dim"], host_g["n_hidden"],
                                               host_g["out_dim"])
                critic = SimpleMLPDiscriminator(host_d["in_dim"], host_d["hidden_dim"], host_d["n_hidden"],
                                                host_d["fourier"])
                init.deterministic_orthogonal_(generator, seed=seed)
                init.deterministic_orthogonal_(prior, seed=seed + 2)
                init.deterministic_orthogonal_(critic, seed=seed + 1)
        self.trainer = GANTrainer(self.recipe, generator, critic, prior=prior, seed=seed,
                                  max_steps=self.execution_steps, serial_backward=True,
                                  optimizer_options={"foreach": False, "fused": False})
        self.phase_receipts = {}

    def step(self):
        if self.construction_only or self.card is None:
            raise ProxyRefusedError("construction-only proxy fixture: training needs the frozen admitted card")
        if self.completed_steps >= self.execution_steps:
            raise RuntimeError("declared execution prefix is complete")
        batch = self.recipe.batch_size
        real = self.law.sample(batch, self.data_rng)
        real_g = self.law.sample(batch, self.generator_data_rng)   # both batches drawn once (master order)
        real, real_g = real.to(self.device), real_g.to(self.device)
        from experiments.forge.state import state_digest
        digest = state_digest({"critic": real, "generator": real_g})
        self.batch_sequence_sha256 = hashlib.sha256(
            bytes.fromhex(self.batch_sequence_sha256) + bytes.fromhex(digest)).hexdigest()
        with torch.autograd.set_multithreading_enabled(False):
            statistics = self.trainer.step(real, generator_real=real_g)
        self.completed_steps += 1
        return statistics

    @torch.no_grad()
    def observe(self, n=1024, seed=713):
        if type(n) is not int or n <= 0 or type(seed) is not int or seed < 0:
            raise ValueError("held-out count and seed must be positive/nonnegative integers")
        if self.card is None:
            raise ProxyRefusedError("observe needs the frozen admitted card's thresholds")
        pins = h1_host.served_law_pins(self.trainer, ROWS)
        samples = self.trainer.sample(n, generator=torch.Generator(device=self.device).manual_seed(seed),
                                      output_noise=False).detach().cpu()
        table = h1_host.served_table(self.trainer, ROWS)
        if table.shape != (ROWS, 1):
            raise h1_host.H1PinError(f"served table shape {table.shape} != ({ROWS}, 1)")
        table_sha = common.table_sha256(table)
        base = {"identity": common.ID_PROXY, "table": table, "table_sha256": table_sha,
                "served_source": pins["served_source"], "pins": pins, "card_sha256": self.card_sha256}
        if not np.isfinite(table).all():   # amendment B-0 (as H1): record, never score; exact_loop stops the run
            exact = dict(base, nonfinite=True, nonfinite_entries=int((~np.isfinite(table)).sum()),
                         membership_max_dev=None, membership_max_ratio=None,
                         membership_reason=served_pins.NONFINITE_MEMBERSHIP_REASON, joint_gate_cross_check=None)
            return dict(metrics={}, passed=False, failed_bounds=["non-finite served table (exact validity FAIL)"],
                        views=[], exact=exact)
        max_dev, max_ratio = h1_host.membership_stats(samples.numpy(), table)
        raw = self.exact_scorer(table, table_sha)
        jg = gap_v3.joint_gate(self.card, raw)
        target = self.law.sample(n, torch.Generator(device="cpu").manual_seed(seed + h1_host.TARGET_SEED_OFFSET))
        whole = _view("Whole proxy law (1-D; y is a display offset)", target.reshape(n, 1), samples, self.metadata)
        whole.update(aspect="auto", ylim=[-1.0, 1.0])
        cdf = dict(kind="line", title="Exact served table ECDF vs allocation-weighted law CDF",
                   target=np.column_stack([CDF_GRID, self.law.alloc_cdf(CDF_GRID)]), samples=_ecdf_path(table),
                   xlabel="x", ylabel="CDF", aspect="auto",
                   caption="256 served atoms (fixed_first_n, weights 1/256) against the allocation-weighted law CDF.")
        cells = np.asarray(raw.get("cell_masses") or [np.nan, np.nan], dtype=np.float64).reshape(-1)
        bars = dict(kind="bar", title=f"Cell masses: exact table vs {self.law.alloc[0]}/{self.law.alloc[1]} allocation",
                    target=np.asarray(self.law.alloc, dtype=np.float64) / ROWS,
                    samples=cells if cells.shape == (2,) else np.full(2, np.nan),
                    xlabel="cell c0, c1", ylabel="probability mass",
                    caption="Mass is scored against the finite allocation, not the raw masses.")
        exact = dict(base, membership_max_dev=max_dev, membership_max_ratio=max_ratio, nonfinite=False,
                     joint_gate_cross_check={"gap_v3_passed": bool(jg["passed"]), "agrees": True})
        return dict(metrics=flatten_metrics(raw), passed=bool(jg["passed"]), failed_bounds=list(jg["failed"]),
                    views=[whole, cdf, bars], exact=exact)


def build_proxy(case=None, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None, recipe=None,
                card=None, construction_only=False, fixture_class=ProxyFixture):
    """Construct under the same construction-RNG context and post-checks as api_contract.build (h1_host.build_line3)."""
    case = proxy_case(fixture_class.law) if case is None else case
    if recipe is not None:
        contract.validate_caller_objectives(recipe, provider="proxy_host", kind="line1d_proxy")
    with construction_rng(seed, device):
        fixture = fixture_class(case, device=device, seed=seed, recipe_name=recipe_name, max_steps=max_steps,
                                recipe=recipe, card=card, construction_only=construction_only)
    if not isinstance(fixture.recipe, Recipe):
        raise TypeError(f"{case['id']}: recipe must be the public particlegan.Recipe")
    contract.validate_caller_objectives(fixture.recipe, provider="proxy_host", kind="line1d_proxy")
    if not fixture.api_components or any(not isinstance(name, str) or not name for name in fixture.api_components):
        raise ValueError(f"{case['id']}: public API components must be identified")
    for name in ("step", "observe", "state_dict"):
        if not callable(getattr(fixture, name, None)):
            raise TypeError(f"{case['id']}: missing executable {name}")
    return fixture

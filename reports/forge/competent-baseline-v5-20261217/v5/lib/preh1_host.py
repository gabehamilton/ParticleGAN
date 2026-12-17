"""Pre-H1 host `api-line1d-preh1-exact` (v5 stage P): the H1 host on the pre-registered law.

Binding: placement/preh1/DESIGN.md sections 3.5 and 4. Host (task-owned, equal to the H1 card's `host` block):
master lib.toy_models.SimpleMLPGenerator(4, 96, 3, 1) and SimpleMLPDiscriminator(1, 96, 3, fourier 3),
recipe.make_prior(init_std .5, 256 rows, z_dim 4), the ring-branch initialisation order, GANTrainer(serial_backward,
foreach/fused off), batch 128, 1200 updates, 24 checks, terminal 5, seed 0, data streams seed (critic) and seed+101
(generator). Only the law (preh1_law.DECLARED), its sampler binding (line3_law.sample_line3(..., law=cls.law), the law
always passed explicitly) and the scorer (preh1_law.score_table) differ from h1_host.Line3Fixture. The pins, served
table, membership check and exact run loop are h1_host's own functions. Construction parity with Line3Fixture itself
(not a mirror) is tested in tests/test_preh1_host.py (critique I6).

Refusals: no card -> no training (construction_only builds without one and refuses step()); the card must be the
frozen ADMITTED pre-H1 card with exactly H1's six gates and intact code and draw bindings; the recipe is named
explicitly. Only test subclasses may bind another law/scorer; run/run_preh1.py refuses any other fixture class for
real runs and the scorer marks such cells INVALID.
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
import line3_law  # noqa: E402
import preh1_law  # noqa: E402
import served_pins  # noqa: E402

from benchmarks.toy_audit import api_contract as contract  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture, _view  # noqa: E402
from benchmarks.toy_audit.reproducibility import DEFAULT_SEED, construction_rng  # noqa: E402
from lib.toy_models import SimpleMLPDiscriminator, SimpleMLPGenerator  # noqa: E402
from particlegan import GANTrainer, Recipe, get_recipe, init  # noqa: E402

SCHEMA = "v5-preh1-host-v1"
KIND = "line1d_preh1"
ROWS = common.ROWS
HOST = deepcopy(h1_host.HOST)          # == the H1 card host.architecture block (declare_preh1 and tests assert it)
CASE_RESOURCES = dict(batch_size=128, default_steps=1200, eval_samples=4096, evaluation_observations=common.CHECKS,
                      particles=ROWS, protocol_seed=common.SEED, terminal_observations=common.TERMINAL, z_dim=4)
SAMPLING = h1_host.SAMPLING            # same pure-atom served law and exact table read as H1
GATES = dict(h1_host.H1_GATES)         # metric -> (raw op, class); == preh1_law.GATES
CDF_GRID = np.linspace(-3.6, 3.6, 361)
if GATES != preh1_law.GATES:
    raise ImportError("preh1_law.GATES differs from h1_host.H1_GATES")


class PreH1RefusedError(ValueError):
    """The pre-H1 host refuses to build, train or observe (missing/invalid frozen card, construction-only training)."""


def preh1_case(law=None):
    """The pre-H1 case dict (kind line1d_preh1). Resources equal the H1 card's host.case block."""
    law = preh1_law.DECLARED if law is None else law
    law_d = preh1_law.law_block(law)
    return dict(
        id=common.ID_PREH1, kind=KIND,
        title="Line1d pre-H1 (exact atoms): pre-registered gating 1-D zero-sigma table identity",
        goal=("Place 256 equal-weight atoms on the 1-D law " + law_d["formula"] + ": cell masses at the "
              f"{'/'.join(map(str, law.alloc))} allocation, each component's shape (exact W1 and KS), no mass "
              "outside the three cores, and the whole-law CDF."),
        **CASE_RESOURCES, default_recipe=None,
        recipe_rule="named explicitly with --recipe; the resolved recipe is executed exactly",
        profile={"init_std": 0.5}, law=law_d, law_sha256=common.json_sha256(law_d), host=deepcopy(HOST),
        sampling=SAMPLING,
        thresholds={"source": "frozen admitted pre-H1 card (v5 stage P), passed as PreH1Fixture(card=...)",
                    "gates": [[m, op] for m, (op, _) in GATES.items()],
                    "scoring": "exact on the 256-row served table; weights 1/256"},
        initialization="Public deterministic_orthogonal_ for G, D and the prior locations (ring8 host order).",
        checkpoint_capabilities=dict(state_export="complete", resume=False, exact_continuation=False),
        checkpoint_note="state_dict/load_state_dict are inherited from VectorFixture; continuation is unverified.",
        scope=("v5 pre-registered pre-H1 gating 1-D pure-atom identity; never a Forge holdout and never the H1 "
               "confirmation."),
        role="gating selection identity (pre-registered pre-H1 1-D table)",
        label_on_pass="exact sustained PASS at seed 0 (pre-H1)", label_on_fail="exact FAIL at seed 0 (pre-H1)",
        provider="preh1_host", comparison_version=h1_host.COMPARISON_VERSION)


def score_preh1_table(table, table_sha256):
    """Exact pre-H1 metrics through the provenance guard (preh1_law.score_table)."""
    return dict(preh1_law.score_table(common.ID_PREH1, table, table_sha256))


def _sha_ok(rel, sha):
    return bool(rel) and bool(sha) and (common.O / rel).is_file() and common.sha256_file(common.O / rel) == sha


def validate_card(card, law=None):
    """A frozen ADMITTED pre-H1 card: H1's six gates (ops, classes, badness), intact code shas (evaluator, guard, host,
    runner, witness code), draw shas (result file, rule receipt) and declared_law_check equal to ``law`` (default
    preh1_law.DECLARED; a test fixture class passes its synthetic law). Raises PreH1RefusedError."""
    law = preh1_law.DECLARED if law is None else law
    if not isinstance(card, dict) or card.get("id") != common.ID_PREH1:
        raise PreH1RefusedError(f"card id {(card or {}).get('id')!r} is not {common.ID_PREH1}")
    if card.get("cohort") != "atoms" or card.get("rows") != ROWS or card.get("dim") != 1:
        raise PreH1RefusedError("pre-H1 card must declare cohort atoms, rows 256, dim 1")
    state, why = gap_v3.card_state(card)
    if state != "ADMITTED":
        raise PreH1RefusedError(f"pre-H1 card is {state}: {why}")
    if card.get("structural") not in ([], None):
        raise PreH1RefusedError("pre-H1 declares no structural gates")
    gates = [(g.get("metric"), g.get("op"), g.get("class"), g.get("badness")) for g in card["gates"]]
    want = [(m, op, cls, "1-x" if op == ">=" else "x") for m, (op, cls) in GATES.items()]
    if sorted(gates) != sorted(want):
        raise PreH1RefusedError(f"pre-H1 gates {gates} != H1's {want}")
    ev, host, draw = card.get("evaluator") or {}, card.get("host") or {}, card.get("draw") or {}
    code = [(ev.get("file"), ev.get("file_sha256")), (ev.get("guard_file"), ev.get("guard_sha256")),
            (host.get("module"), host.get("module_sha256")), (host.get("runner"), host.get("runner_sha256")),
            *(card.get("witness_code_sha256") or {}).items()]
    for rel, sha in code:      # the code behind the frozen thresholds is the code that runs
        if not _sha_ok(rel, sha):
            raise PreH1RefusedError(f"pre-H1 card code binding: {rel!r} is missing or its sha256 is not {str(sha)[:16]}")
    for rel, sha in ((draw.get("result_file"), draw.get("result_file_sha256")),
                     (draw.get("rule_receipt"), draw.get("rule_receipt_sha256"))):
        if not _sha_ok(rel, sha):
            raise PreH1RefusedError(f"pre-H1 card draw binding: {rel!r} is missing or its sha256 is not {str(sha)[:16]}")
    if (card.get("declared_law_check") or {}).get("preh1_law.DECLARED.sha256") != law.sha256():
        raise PreH1RefusedError("pre-H1 card declared_law_check != the fixture law's sha256")
    return card


def freeze_chain(preh1_dir=None):
    """(step-C manifest, its sha, step-B sha) of the pre-H1 freeze chain: the bound step-C manifest (``preh1_dir``,
    default common.PREH1_DIR) records the bound step-B manifest's sha; every step-B ``files`` and ``bound_code`` sha
    and every step-C ``files`` sha still holds. Raises common.ManifestError naming the first break."""
    preh1_dir = Path(preh1_dir or common.PREH1_DIR)
    c, c_sha = common.bound_manifest(preh1_dir, common.PREH1_MANIFEST_SCHEMA)
    b, b_sha = common.bound_manifest(preh1_dir / "step-B", common.PREH1_MANIFEST_SCHEMA)
    if c.get("step") != "C" or b.get("step") != "B":
        raise common.ManifestError(f"pre-H1 chain: steps {c.get('step')!r}/{b.get('step')!r} != 'C'/'B'")
    if c.get("step_b_manifest_sha256") != b_sha:
        raise common.ManifestError("pre-H1 chain: step C does not record the bound step-B manifest")
    for what, entries in (("step-B file", b["files"]), ("bound code", b.get("bound_code") or {}),
                          ("step-C file", c["files"])):
        for key, sha in entries.items():
            if not (common.O / key).is_file() or common.sha256_file(common.O / key) != sha:
                raise common.ManifestError(f"pre-H1 chain: {what} {key} changed after the freeze (or missing)")
    return c, c_sha, b_sha


def joint_gate(metrics, card):
    """Host joint gate (h1_host.joint_gate's rule on the pre-H1 card): validity (valid, rows 256, sum_w 1) and every
    gate on its badness scale against the frozen tau. Returns (passed, failed). gap_v3.joint_gate cross-checks it."""
    failed = []
    rows, sum_w = metrics.get("rows"), metrics.get("sum_w")
    if (metrics.get("valid") is not True or rows != ROWS
            or not isinstance(sum_w, (int, float, np.integer, np.floating)) or not abs(float(sum_w) - 1.0) <= 1e-12):
        failed.append("validity: rows==256, sum_w==1, finite")
    taus = gap_v3.frozen(card)
    for gate in card["gates"]:
        metric, badness = gate["metric"], gate.get("badness", "x")
        value = metrics.get(metric)
        ok = isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool)
        x = float(value) if ok else float("nan")
        b = (1.0 - x) if badness == "1-x" else x
        op = "<=" if badness == "1-x" else gate["op"]
        tau = float(taus[gap_v3.gate_key(gate)]["tau"])
        if not (np.isfinite(b) and (b <= tau if op == "<=" else b >= tau)):
            failed.append(("1-" + metric if badness == "1-x" else metric) + f" {op} {tau!r}")
    return not failed, failed


def flatten_metrics(raw):
    return h1_host.flatten_metrics(raw)


class PreH1Fixture(VectorFixture):
    """Pre-H1 host: h1_host.Line3Fixture's construction (master ring8 host, out_dim 1, critic input 1) on
    preh1_law.DECLARED."""
    law = preh1_law.DECLARED
    exact_scorer = staticmethod(score_preh1_table)

    @classmethod
    def sample(cls, n, generator):
        """The task's data sampler: line3_law.sample_line3(n, generator, law=cls.law) (law passed explicitly)."""
        return line3_law.sample_line3(n, generator, law=cls.law)

    def __init__(self, case, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None,
                 recipe_overrides=None, recipe=None, card=None, construction_only=False):
        if case.get("kind") != KIND or case.get("id") != common.ID_PREH1:
            raise ValueError("PreH1Fixture hosts only the api-line1d-preh1-exact case")
        law_d = preh1_law.law_block(self.law)
        if case["host"] != HOST or case["law"] != law_d or case["law_sha256"] != common.json_sha256(law_d):
            raise ValueError("pre-H1 case host/law differs from the declared task identity")
        if type(construction_only) is not bool:
            raise ValueError("construction_only must be a boolean")
        if card is None and not construction_only:
            raise PreH1RefusedError("the pre-H1 host refuses to build without a frozen admitted card "
                                    "(construction_only=True builds without one and cannot train)")
        self.card = None if card is None else deepcopy(validate_card(card, self.law))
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
            raise ValueError("the pre-H1 recipe is named explicitly; 'auto' is not accepted")
        if recipe_overrides:
            raise contract.UnsupportedRecipeOverrides("pre-H1 executes the named recipe exactly; no overrides")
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
            raise PreH1RefusedError("construction-only pre-H1 fixture: training needs the frozen admitted card")
        if self.completed_steps >= self.execution_steps:
            raise RuntimeError("declared execution prefix is complete")
        batch = self.recipe.batch_size
        real = self.sample(batch, self.data_rng)
        real_g = self.sample(batch, self.generator_data_rng)   # both batches drawn once (master order)
        for name, value in (("real", real), ("real_g", real_g)):
            if not isinstance(value, torch.Tensor) or value.shape != (batch, 1) or value.dtype != torch.float32:
                raise TypeError(f"the pre-H1 sampler must return a float32 ({batch}, 1) tensor for {name}")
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
            raise PreH1RefusedError("observe needs the frozen admitted card's thresholds")
        pins = h1_host.served_law_pins(self.trainer, ROWS)
        samples = self.trainer.sample(n, generator=torch.Generator(device=self.device).manual_seed(seed),
                                      output_noise=False).detach().cpu()
        table = h1_host.served_table(self.trainer, ROWS)
        if table.shape != (ROWS, 1):
            raise h1_host.H1PinError(f"served table shape {table.shape} != ({ROWS}, 1)")
        table_sha = common.table_sha256(table)
        base = {"identity": common.ID_PREH1, "table": table, "table_sha256": table_sha,
                "served_source": pins["served_source"], "pins": pins, "card_sha256": self.card_sha256}
        if not np.isfinite(table).all():   # amendment B-0 (as H1): record, never score; exact_loop stops the run
            exact = dict(base, nonfinite=True, nonfinite_entries=int((~np.isfinite(table)).sum()),
                         membership_max_dev=None, membership_max_ratio=None,
                         membership_reason=served_pins.NONFINITE_MEMBERSHIP_REASON, joint_gate_cross_check=None)
            return dict(metrics={}, passed=False, failed_bounds=["non-finite served table (exact validity FAIL)"],
                        views=[], exact=exact)
        max_dev, max_ratio = h1_host.membership_stats(samples.numpy(), table)
        raw = self.exact_scorer(table, table_sha)
        passed, failed = joint_gate(raw, self.card)
        cross = h1_host.gap_v3_cross_check(raw, self.card, passed)
        target = self.sample(n, torch.Generator(device="cpu").manual_seed(seed + h1_host.TARGET_SEED_OFFSET))
        target = torch.as_tensor(target).detach().cpu().reshape(n, 1).to(torch.float32)
        whole = _view("Whole pre-H1 law (1-D; y is a display offset)", target, samples, self.metadata)
        whole.update(aspect="auto", ylim=[-1.0, 1.0])
        cdf = dict(kind="line", title="Exact served table ECDF vs allocation-weighted law CDF",
                   target=np.column_stack([CDF_GRID, line3_law.mixture_cdf(CDF_GRID, law=self.law)]),
                   samples=h1_host._ecdf_path(table), xlabel="x", ylabel="CDF", aspect="auto",
                   caption="256 served atoms (fixed_first_n, weights 1/256) against the allocation-weighted law CDF.")
        K = self.law.K
        cells = np.asarray(raw.get("cell_masses") or [np.nan] * K, dtype=np.float64).reshape(-1)
        bars = dict(kind="bar", title=f"Cell masses: exact table vs {'/'.join(map(str, self.law.alloc))} allocation",
                    target=np.asarray(self.law.alloc, dtype=np.float64) / ROWS,
                    samples=cells if cells.shape == (K,) else np.full(K, np.nan),
                    xlabel="cell c0, c1, c2", ylabel="probability mass",
                    caption="Mass is scored against the finite allocation, not the raw masses.")
        exact = dict(base, membership_max_dev=max_dev, membership_max_ratio=max_ratio, nonfinite=False,
                     joint_gate_cross_check=cross)
        return dict(metrics=flatten_metrics(raw), passed=bool(passed), failed_bounds=list(failed),
                    views=[whole, cdf, bars], exact=exact)


def build_preh1(case=None, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None, recipe=None,
                card=None, construction_only=False, fixture_class=PreH1Fixture):
    """Construct under the same construction-RNG context and post-checks as api_contract.build (h1_host.build_line3)."""
    case = preh1_case(fixture_class.law) if case is None else case
    if recipe is not None:
        contract.validate_caller_objectives(recipe, provider="preh1_host", kind=KIND)
    with construction_rng(seed, device):
        fixture = fixture_class(case, device=device, seed=seed, recipe_name=recipe_name, max_steps=max_steps,
                                recipe=recipe, card=card, construction_only=construction_only)
    if not isinstance(fixture.recipe, Recipe):
        raise TypeError(f"{case['id']}: recipe must be the public particlegan.Recipe")
    contract.validate_caller_objectives(fixture.recipe, provider="preh1_host", kind=KIND)
    if not fixture.api_components or any(not isinstance(name, str) or not name for name in fixture.api_components):
        raise ValueError(f"{case['id']}: public API components must be identified")
    for name in ("step", "observe", "state_dict"):
        if not callable(getattr(fixture, name, None)):
            raise TypeError(f"{case['id']}: missing executable {name}")
    return fixture

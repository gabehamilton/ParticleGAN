"""Run master ring8 acquire/hold through the output-only exact tap (policy v3, step A; SPEC-A section 4.2).

Binding decisions: D7 (api-ring8-acquire-exact gating, api-ring8-hold-exact stability only; output-only tap; the
recipe is named explicitly: no "auto"; BLOCKED, never a sampled fallback), D4 (exact sustained PASS is computed
later by score_cells from the recorded tables; this runner computes no verdict for the identity), ruling 3.

    run_exact_vector.py --identity api-ring8-acquire-exact|api-ring8-hold-exact --recipe NAME --out DIR
                        [--card ACQUIRE_EXACT_CARD (hold only, required)] [--steps N (prefix, controls only)]
                        [--no-tap (acquire control only)] [--log NAME]

Writes DIR/host (master run_case output, unchanged), DIR/exact-tap.json + DIR/exact-tables.npz (tap), DIR/cell.json
(status COMPLETE/INCOMPLETE/BLOCKED/ERROR/PREREQ_FAIL/DIVERGED; INCOMPLETE marks a declared --steps prefix) and,
for hold, DIR/hold-prerequisite.json. A TapPinError at any check -> BLOCKED with the reason; any other exception ->
ERROR; no retry, no fallback.

Amendment B-1: a BLOCKED cell.json also records ``blocked_failures`` and ``blocked_pin_classes`` ([[class, message],
...], served_pins.classify_pin_failures: "config" = declared served-law configuration, "runtime" = everything else).
The status stays BLOCKED; score_cells decides eligibility (INELIGIBLE needs config-only failures implied by the
master recipe declaration).
Fixer (B-1) extension, awaiting main-session ratification (master build refusal of a declared configuration): master
GANTrainer refuses to construct a recipe whose row_policy is not 'independent' (e22_routed), before any fixture
exists, so no tap pin can be read and the run used to end ERROR (competence undetermined forever). The runner maps
that refusal, and only it, to BLOCKED (``build_refusal_evidence``): the receipt is ERROR with zero updates, no
observation and no resolved recipe; its head is EXACTLY a declared refusal (served_pins.BUILD_REFUSALS); the tap
never attached; and the master declaration ``get_recipe(NAME)`` implies the refused category. The tap records it
(``ExactTap.set_build_refusal``: blocked_source "master_build_refusal"), cell.json carries the same
blocked_failures / blocked_pin_classes with blocked_failures_source "master build refusal", and the reason reads
"master build refusal: <failure>". Any other build exception stays ERROR. AGENTS.md: a host that lacks the recipe's
mechanism reports BLOCKED; the mechanism is never dropped and no substitute recipe runs.

Amendment B-0 (DIVERGED, a numerical FAIL): if the receipt is ERROR and the tap's LAST check is a recorded
non-finite served table at update S with verified pins (the host refused the non-finite points, or the tap stopped
the run), with completed_updates == S and every earlier check matching the receipt's observations, the cell is
DIVERGED with reason "non-finite served table at update S (exact validity FAIL); host refused non-finite points:
<head>". Before or after the hold prerequisite alike. A pin failure stays BLOCKED; any other ERROR stays ERROR.
Fixer (B-0): the receipt head must be the stop the tap recorded (served_pins.stop_marker_failures, the scorer's rule:
master's non-finite refusal for stopped_by "host", ServedOutputDiverged for "tap", the recorded step() exception for
"step"); otherwise the cell stays ERROR. In-update stop (stopped_by "step"): the host's step() raised inside update
S+1 and the tap's post-failure read at completed update S is non-finite with verified pins -> DIVERGED with reason
"non-finite served table at update S (exact validity FAIL); the run stopped inside update S+1: <head>"; S need not be
a protocol check and every protocol check <= S must be recorded. A non-finite hold-prerequisite read (inside step())
takes this path too.

Hold prerequisite (SPEC-A 4.2): master ``VectorFixture.step`` (benchmarks/toy_audit/api_vectors.py:1127-1134) calls
``self.observe(n=4096, seed=92431 + 1200)`` at completed update 1200 and raises unless the ORIGINAL sampled gates
pass. ``self.observe`` is an instance attribute lookup, so the tap's instance wrapper receives that call while its
instance ``step`` wrapper marks "inside step()". ``HoldPrerequisite.handle`` runs the original ``observe`` unchanged
(same arguments and ambient RNG context as master, so the training path is the master hold path), then, inside
``isolated_evaluation``, reads the exact served table through the tap and returns the master-shaped result whose
``metrics/passed/failed_bounds`` are the exact ACQUISITION joint gate (validity + structural + every gate) of the
frozen acquire-exact card passed with --card. Master's own code then records it in ``phase_receipts`` and, if it
failed, raises -> cell status PREREQ_FAIL (non-gating, displayed). The full prerequisite (master read + exact read)
must leave ``state_digest(fixture.state_dict())`` unchanged (it covers the global CPU RNG via the trainer
checkpoint), else ERROR. No master class, function or registry is modified.
Test-only: ``--test-force-prereq-step S`` (hidden; requires the hold identity and --steps <= 100) emulates the
master prerequisite lines verbatim at completed update S, because 1200 is unreachable in a step-A prefix. The real
prerequisite step stays 1200.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import traceback
import types
from copy import deepcopy
from pathlib import Path

sys.dont_write_bytecode = True     # never write bytecode into the read-only master tree (fixer finding R4-1)
_V3 = Path(__file__).resolve().parents[1]
for _p in (_V3, _V3 / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from lib import common  # noqa: E402
import gap_v3  # noqa: E402  (flat: the one card contract and D5 admission rule; fixer findings R2H-2, R5-1, R5-4)
from lib import served_pins  # noqa: E402  (amendment B-0: the DIVERGED rule re-checks the recorded pins)
from lib.tap import ExactTap, JsonLog, TapInterferenceError, TapPinError, jsonable, log_path  # noqa: E402

common.ensure_master_on_path()

import numpy as np  # noqa: E402
import torch  # noqa: E402

IDENTITIES = (common.ID_R8A, common.ID_R8H)
MASTER_PREREQ_STEP = 1200          # api_vectors.VectorFixture.step: prerequisite_steps = (1200,) for phase "hold"
MASTER_PREREQ_SEED_BASE = 92431    # api_vectors.VectorFixture.step: observe(n=4096, seed=92431 + completed_steps)
MASTER_PREREQ_N = 4096
FORCE_MAX_STEPS = 100
CELL_SCHEMA = "competent_baseline_v3_cell_v1"
VALIDITY_RULES = ("rows==256", "sum_w==1", "finite")


# ---- card (SPEC-A section 1 format, gap_v3 thresholds_block) ---------------------------------------------------
def card_thresholds(card):
    """Frozen thresholds of a gap_v3 card: {gate key '<metric><op>': {'tau', 'zero', ...}} with tau on the gate's
    badness scale (SPEC-A 1, 5.1). The only accepted layout is gap_v3.thresholds_block (fixer finding R2H-2): the
    step-A ad-hoc layouts ({metric: tau}, lists) are refused, so the runner and score_cells read the same numbers."""
    return gap_v3.frozen(card)


def validate_card(card, identity=common.ID_R8A):
    """Identity checks, then gap_v3.check_card (exact branch), the D5 admission rule (gap_v3.require_admitted: a
    NOT ADMITTED or flagless card is refused before anything runs; fixer finding R5-1) and gap_v3.frozen. Raises
    ValueError (gap_v3.CardError is a ValueError). Returns the frozen thresholds."""
    if not isinstance(card, dict) or card.get("id") != identity:
        raise ValueError(f"card id {card.get('id') if isinstance(card, dict) else None!r} != {identity!r}")
    if card.get("cohort") != "atoms" or card.get("rows") != common.ROWS or card.get("dim") != 2:
        raise ValueError("acquire-exact card must declare cohort 'atoms', rows 256, dim 2")
    gates = card.get("gates")
    if not isinstance(gates, list) or not gates:
        raise ValueError("card declares no gates")
    for rule in card.get("validity", []):
        if rule not in VALIDITY_RULES:
            raise ValueError(f"unknown validity rule {rule!r}")
    gap_v3.check_card(card, "exact")
    gap_v3.require_admitted(card)
    return gap_v3.frozen(card)


def _finite_number(value):
    return (isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_))
            and math.isfinite(float(value)))


def joint_gate(card, metrics):
    """Raw exact joint gate, computed by gap_v3.joint_gate (validity + structural + every gate at its frozen tau on
    the badness scale; fixer finding R2H-4: no second implementation). Readable failed bounds and per-gate values
    (keyed by gate key, so two gates on one metric stay distinct) are added for the hold-prerequisite record."""
    thresholds = validate_card(card, card["id"])
    raw = gap_v3.joint_gate(card, metrics, thresholds)
    structural = {s["label"]: s for s in gap_v3.structural_entries(card)}
    labels, values = {}, {}
    for gate in card["gates"]:
        key, op = gap_v3.gate_key(gate), gap_v3.eff_op(gate)
        tau = float(thresholds[key]["tau"])
        x = metrics.get(gate["metric"])
        name = ("1-" + gate["metric"]) if gate.get("badness", "x") == "1-x" else gate["metric"]
        labels[key] = f"{name} {op} {tau}"
        values[key] = ({"value": float(x), "badness": gap_v3.badness(gate, x), "op": op, "tau": tau}
                       if _finite_number(x) else None)
    failed = []
    for item in raw["failed"]:
        if item == "validity":
            failed.append(f"validity: {', '.join(map(str, card.get('validity') or []))} "
                          f"(valid={metrics.get('valid')}, rows={metrics.get('rows')}, sum_w={metrics.get('sum_w')})")
        elif item in structural:
            failed.append(f"structural: {item} (value {metrics.get(structural[item]['metric'])})")
        else:
            failed.append(labels.get(item, item))
    return {"passed": raw["passed"], "failed_bounds": failed, "gates": values,
            "gap_v3": {"passed": raw["passed"], "failed": raw["failed"]}}


def load_evaluator():
    """B1's provenance-guarded scorer (SPEC-A 2.4); None with a reason if it is not importable."""
    try:
        from lib import exact_eval
    except Exception as error:  # noqa: BLE001 - parallel builder; reported, never silently replaced
        return None, f"lib/exact_eval.py unavailable: {type(error).__name__}: {error}"
    score_table = getattr(exact_eval, "score_table", None)
    if not callable(score_table):
        return None, "lib/exact_eval.py has no score_table"
    return score_table, None


# ---- hold prerequisite -------------------------------------------------------------------------------------------
class HoldPrerequisite:
    """Fixture-instance wrapper: the hold prerequisite becomes the exact acquisition joint gate on the tap table."""

    def __init__(self, tap, card, card_path, *, evaluator, out_dir, force_step=None, log=None):
        validate_card(card, common.ID_R8A)
        self.tap, self.card, self.evaluator, self.log = tap, card, evaluator, log
        self.card_path = str(card_path)
        self.card_file_sha256 = common.sha256_file(card_path)
        self.force_step = force_step
        self.step_at = MASTER_PREREQ_STEP if force_step is None else int(force_step)
        self.out_dir = Path(out_dir)
        self.record = None
        self.error = None

    def attach(self, fixture):
        if fixture.metadata.get("kind") != "ring" or fixture.metadata.get("phase") != "hold":
            raise RuntimeError("HoldPrerequisite applies only to master api-ring8-hold")
        if "step" not in vars(fixture) or "observe" not in vars(fixture):
            raise RuntimeError("attach the ExactTap first")
        self.tap.in_step_observe = self.handle
        if self.force_step is not None:
            inner = fixture.step  # the tap's instance wrapper
            prerequisite = self

            def step(self_fixture):
                if self_fixture.completed_steps == prerequisite.force_step:
                    # Master runs the prerequisite inside VectorFixture.step: same in-step routing and stop hook.
                    with prerequisite.tap.step_region(self_fixture):
                        prerequisite.emulate_master_prerequisite(self_fixture)
                return inner()

            fixture.step = types.MethodType(step, fixture)
        return fixture

    @staticmethod
    def emulate_master_prerequisite(fixture):
        """Test-only: the master prerequisite lines (api_vectors.py:1131-1134) verbatim, at a forced update."""
        result = fixture.observe(n=MASTER_PREREQ_N, seed=MASTER_PREREQ_SEED_BASE + fixture.completed_steps)
        fixture.phase_receipts[str(fixture.completed_steps)] = {
            key: deepcopy(result[key]) for key in ("metrics", "passed", "failed_bounds")}
        if not result["passed"]:
            raise RuntimeError(f"scientific prerequisite failed at update{fixture.completed_steps}: {result['failed_bounds']}")

    def handle(self, fixture, original_observe, n, seed):
        from experiments.forge.state import state_digest
        step = int(fixture.completed_steps)
        try:
            if self.record is not None:
                raise RuntimeError(f"hold prerequisite already evaluated at update {self.record['step']}")
            if step != self.step_at or n != MASTER_PREREQ_N or seed != MASTER_PREREQ_SEED_BASE + step:
                raise RuntimeError(f"unexpected observe(n={n}, seed={seed}) inside step() at update {step} "
                                   f"(declared prerequisite: update {self.step_at}, n={MASTER_PREREQ_N}, "
                                   f"seed={MASTER_PREREQ_SEED_BASE}+update)")
            d_pre = state_digest(fixture.state_dict())
            sampled = original_observe(n=n, seed=seed)  # master's read, unchanged (not deciding)
            draws = sampled["views"][0]["samples"]
            draws = draws.detach().cpu().numpy() if isinstance(draws, torch.Tensor) else np.asarray(draws)
            read = self.tap.exact_read(fixture, draws)
            if read["nonfinite"]:  # master refuses first; if not, the tap's step-stop read records the divergence
                raise RuntimeError(f"non-finite served table at the hold prerequisite (update {step})")
            d_post = state_digest(fixture.state_dict())
            if d_post != d_pre:
                raise TapInterferenceError(f"hold prerequisite reads changed fixture state at update {step}")
            metrics = self.evaluator(common.ID_R8A, read["table"], read["table_sha256"])
            if not isinstance(metrics, dict):
                raise TypeError("exact evaluator returned no metrics dict")
            gate = joint_gate(self.card, metrics)
        except TapPinError as error:
            self.tap.set_blocked(error)   # amendment B-1: reason, pins, failure messages and their classes
            self.tap._write()
            self._log("hold_prereq_blocked", step=step, reason=error.reason)
            raise
        except Exception as error:
            self.error = f"{type(error).__name__}: {error}"
            self._write_record({"step": step, "error": self.error})
            self._log("hold_prereq_error", step=step, error=self.error)
            raise
        tables = self.out_dir / "hold-prerequisite-table.npz"
        with open(tables, "wb") as handle:
            np.savez(handle, **{f"prereq{step}": read["table"]})
        self.record = {
            "step": step, "forced_test_step": self.force_step is not None, "law": "exact acquisition joint gate",
            "identity_scored": common.ID_R8A, "card": {"path": self.card_path, "file_sha256": self.card_file_sha256,
                                                       "json_sha256": common.json_sha256(self.card)},
            "table_sha256": read["table_sha256"], "table_file": tables.name, "table_file_sha256": common.sha256_file(tables),
            "pins": read["pins"], "served_source": read["served_source"],
            "membership_max_dev": read["membership"]["max_dev"], "membership_draws": read["membership"]["draws"],
            "state_digest_before": d_pre, "state_digest_after": d_post, "state_unchanged": d_pre == d_post,
            "exact_metrics": metrics, "passed": gate["passed"], "failed_bounds": gate["failed_bounds"],
            "gates": gate["gates"],
            "master_sampled_prerequisite_not_deciding": {
                "observe": {"n": n, "seed": seed}, "passed": bool(sampled["passed"]),
                "failed_bounds": list(sampled["failed_bounds"])},
        }
        self._write_record(self.record)
        self._log("hold_prereq", step=step, passed=gate["passed"], failed_bounds=gate["failed_bounds"],
                  table_sha256=read["table_sha256"])
        result = dict(sampled)
        result["metrics"] = {key: (int(value) if isinstance(value, (bool, np.bool_)) else float(value))
                             for key, value in metrics.items()
                             if isinstance(value, (int, float, bool, np.integer, np.floating, np.bool_))}
        result["passed"] = bool(gate["passed"])
        result["failed_bounds"] = [f"exact acquisition gate: {text}" for text in gate["failed_bounds"]]
        return result

    def _write_record(self, record):
        common.write_json(self.out_dir / "hold-prerequisite.json", jsonable(record))

    def _log(self, event, **fields):
        if self.log:
            self.log.event(event, **fields)


# ---- runner ------------------------------------------------------------------------------------------------------
def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--identity", required=True, choices=IDENTITIES)
    parser.add_argument("--recipe", required=True, help="explicit recipe name (no 'auto'; D7)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--card", type=Path, help="frozen api-ring8-acquire-exact card (required for the hold identity)")
    parser.add_argument("--steps", type=int, help="declared prefix (controls only); the cell is then INCOMPLETE")
    parser.add_argument("--no-tap", action="store_true", help="control only (acquire): run the master host untapped")
    parser.add_argument("--log", help="log name under v3/logs/ (default derived from identity/recipe/out)")
    parser.add_argument("--test-force-prereq-step", type=int, default=None, help=argparse.SUPPRESS)
    return parser


def guard_recipe(parser, name):
    """D7: the recipe is named explicitly; 'auto' and unknown names are refused before anything runs."""
    if not name.strip() or name.strip().lower() == "auto":
        parser.error("--recipe must name a recipe explicitly (no 'auto'; D7)")
    from particlegan import get_recipe
    try:
        get_recipe(name)
    except Exception as error:  # noqa: BLE001
        parser.error(f"--recipe {name!r} is not a public recipe: {type(error).__name__}: {error}")


MEDIA_HINT = ('--with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" (master [experiments] extra; '
              "run_case renders goal.gif and marks the run ERROR without them)")


def guard_media(parser):
    """Fail fast: master run_case renders goal.gif after the last update; without matplotlib/Pillow it ends ERROR."""
    try:
        import matplotlib  # noqa: F401
        import PIL  # noqa: F401
    except ImportError as error:
        parser.error(f"environment lacks {error.name}; add {MEDIA_HINT}")


def guard_out(parser, out, prefix):
    """No overwrite of evidence; prefix (control) outputs never under a real identity directory."""
    out = Path(out).resolve()
    runs = (common.V3 / "runs").resolve()
    if prefix and out.is_relative_to(runs) and out.relative_to(runs).parts[:1] and \
            out.relative_to(runs).parts[0] in (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1):
        parser.error("prefix outputs must not be written under a real identity directory (use runs/_stepA_prefix/)")
    if out.exists() and any(out.iterdir()):
        parser.error(f"output directory {out} exists and is not empty (no overwrite of evidence)")


def _validate_args(parser, args, case):
    guard_recipe(parser, args.recipe)
    if args.steps is not None and not 1 <= args.steps <= case["default_steps"]:
        parser.error(f"--steps must be in [1, {case['default_steps']}]")
    if args.identity == common.ID_R8H:
        if args.no_tap:
            parser.error("--no-tap is an acquire control; the hold identity needs the tap for its prerequisite")
        if args.card is None:
            parser.error("--card (frozen api-ring8-acquire-exact card) is required for the hold identity")
    elif args.card is not None or args.test_force_prereq_step is not None:
        parser.error("--card/--test-force-prereq-step apply only to the hold identity")
    if args.test_force_prereq_step is not None:
        if args.steps is None or args.steps > FORCE_MAX_STEPS:
            parser.error(f"--test-force-prereq-step is test-only: requires --steps <= {FORCE_MAX_STEPS}")
        if not 0 <= args.test_force_prereq_step < args.steps:
            parser.error("--test-force-prereq-step must be in [0, steps)")
    prefix = args.steps is not None and args.steps < case["default_steps"]
    guard_out(parser, args.out, prefix)
    return prefix


def _default_log_name(args, prefix):
    name = f"run_exact_vector__{args.identity}__{args.recipe}"
    return name + (f"__prefix{args.steps}__{args.out.name}" if prefix else "")


def run(argv=None, *, evaluator=None, tap_class=ExactTap):
    """Execute one cell; returns the cell dict (also written to DIR/cell.json). Test hooks: evaluator, tap_class."""
    parser = build_parser()
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit.api_run import run_case
    case = contract.discover()[common.MASTER_CASE[args.identity]]
    prefix = _validate_args(parser, args, case)
    card = None
    if args.identity == common.ID_R8H:  # refuse before anything is created or trained
        try:
            card = json.loads(args.card.read_text())
            validate_card(card, common.ID_R8A)
        except (OSError, ValueError, AttributeError, KeyError, IndexError, TypeError) as error:
            parser.error(f"--card: {type(error).__name__}: {error}")
        if evaluator is None:
            evaluator, missing = load_evaluator()
            if evaluator is None:
                parser.error(f"exact acquisition evaluator unavailable for the hold prerequisite: {missing}")
    guard_media(parser)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    log = JsonLog(log_path(args.log or _default_log_name(args, prefix)))
    started = time.time()
    cell = {"schema": CELL_SCHEMA, "identity": args.identity, "cohort": "atoms",
            "master_case": common.MASTER_CASE[args.identity], "recipe_requested": args.recipe, "recipe": None,
            "recipe_sha256": None, "seed": common.SEED, "steps": args.steps or case["default_steps"],
            "default_steps": case["default_steps"], "prefix": prefix, "status": None, "reason": None,
            "execution_status": None, "completed_updates": 0, "observation_steps": [], "tap": None,
            "hold_prerequisite": None, "card": None, "host": None, "diverged": None, "scored": False,
            "verdicts": "none (cells carry no verdict; score_cells computes them from the tables)",
            "runner": {"source_sha256": common.sha256_file(__file__), "argv": list(argv if argv is not None else sys.argv[1:]),
                       "tap_source_sha256": common.sha256_file(_V3 / "lib/tap.py"),
                       "common_sha256": common.sha256_file(_V3 / "lib/common.py")},
            "master_commit": common.MASTER_COMMIT, "log": str(log.path), "started": started}
    log.event("cell_start", identity=args.identity, recipe=args.recipe, out=str(out), steps=cell["steps"], prefix=prefix)
    tap = prereq = None
    try:
        if case.get("protocol_seed", common.SEED) != common.SEED:
            raise RuntimeError("master case protocol seed differs from the declared seed 0")
        if not args.no_tap:
            tap = tap_class(rows=common.ROWS, dim=2, out_dir=out, log=log, identity=args.identity)
        audit = None if tap is None else tap.attach
        if args.identity == common.ID_R8H:
            prereq = HoldPrerequisite(tap, card, args.card, evaluator=evaluator, out_dir=out,
                                      force_step=args.test_force_prereq_step, log=log)
            cell["card"] = {"path": str(args.card), "file_sha256": prereq.card_file_sha256,
                            "json_sha256": common.json_sha256(card)}

            def audit(fixture):
                tap.attach(fixture)
                prereq.attach(fixture)
        receipt = run_case(case, out / "host", device="cpu", recipe_name=args.recipe, steps=args.steps,
                           seed=common.SEED, audit_fixture=audit)
    except Exception as error:  # noqa: BLE001 - outside run_case: setup failure
        cell.update(status="ERROR", reason=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(limit=6))
        return _finish(out, cell, log, tap, prereq, started)
    if tap is not None:
        refusal = build_refusal_evidence(receipt, tap, args.recipe)
        if refusal is not None:     # fixer (B-1): master refused to build the host for a declared configuration
            tap.set_build_refusal(*refusal)
        tap.close()
    receipt_path = out / "host" / "receipt.json"
    cell["execution_status"] = receipt["status"]
    cell["completed_updates"] = receipt.get("completed_updates", 0)
    cell["observation_steps"] = [o["step"] for o in receipt.get("observations", [])]
    cell["recipe"] = receipt.get("recipe")
    cell["recipe_sha256"] = None if cell["recipe"] is None else common.json_sha256(cell["recipe"])
    reproducibility = receipt.get("reproducibility", {})
    cell["host"] = {"receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(receipt_path),
                    "status": receipt["status"], "source_commit": receipt.get("source", {}).get("commit"),
                    "source_unchanged": receipt.get("source_unchanged"),
                    "initial_state_sha256": reproducibility.get("initial_state_sha256"),
                    "batch_sequence_sha256": reproducibility.get("batch_sequence_sha256"),
                    "default_protocol_complete": receipt.get("default_protocol_complete"),
                    "failed_bounds_head": receipt.get("failed_bounds", [])[:1],
                    "artifacts": {k: v.get("sha256") for k, v in receipt.get("artifacts", {}).items()},
                    "note": "host receipt verdict uses the ORIGINAL sampled gates and is not this identity's result"}
    if tap is not None:
        cell["tap"] = {"exact_tap_json": "exact-tap.json", "exact_tap_json_sha256": common.sha256_file(tap.records_path),
                       "exact_tables_npz": tap.tables_path.name if tap.tables else None,
                       "exact_tables_npz_sha256": common.sha256_file(tap.tables_path) if tap.tables else None,
                       "checks": [c["step"] for c in tap.checks], "status": tap.status(),
                       "tap_source_sha256": tap.tap_source_sha256}
    diverged = _diverged(receipt, tap)
    if diverged is not None:
        cell["diverged"] = diverged
    if prereq is not None and prereq.record is not None:
        path = out / "hold-prerequisite.json"
        cell["hold_prerequisite"] = {"file": path.name, "sha256": common.sha256_file(path), "step": prereq.record["step"],
                                     "forced_test_step": prereq.record["forced_test_step"],
                                     "passed": prereq.record["passed"], "table_sha256": prereq.record["table_sha256"]}
    status, reason = _status(receipt, tap, prereq, prefix, args, case)
    cell.update(status=status, reason=reason)
    if status == "BLOCKED":
        cell.update(blocked_pin_evidence(receipt, tap))
    return _finish(out, cell, log, tap, prereq, started)


def blocked_pin_evidence(receipt, tap):
    """Amendment B-1: the BLOCK's failure messages and their served_pins classes for cell.json. A tap BLOCK records the
    tap's own list; a host BLOCKED receipt (no tap pin) is classified from its head (unrecognised -> runtime). The
    runner decides nothing from the classes (the cell stays BLOCKED, D7); score_cells re-derives eligibility."""
    if tap is not None and tap.blocked:
        failures = list(tap.blocked_failures or [tap.blocked])
        source = ("master build refusal" if getattr(tap, "blocked_source", None) == served_pins.BUILD_REFUSAL_SOURCE
                  else "exact tap")
    else:
        failures = [(receipt.get("failed_bounds") or [""])[0]]
        source = "host receipt head"
    return {"blocked_failures": failures, "blocked_failures_source": source,
            "blocked_pin_classes": [list(c) for c in served_pins.classify_pin_failures(failures)]}


def build_refusal_evidence(receipt, tap, recipe_name):
    """Fixer (B-1) extension: (failures, head, declaration) when master refused to BUILD the host for a declared
    served-law configuration, else None. Needs an ERROR receipt with zero updates, no observation and no resolved
    recipe (the fixture never existed), a tap that never attached and recorded nothing, a receipt head that IS a
    declared refusal (served_pins.BUILD_REFUSALS, exact equality) and a master declaration of ``recipe_name`` that
    implies the refused category (served_pins.build_refusal_failures; the scorer applies the same rule)."""
    if tap is None or getattr(tap, "fixture", None) is not None or tap.checks or tap.error or tap.blocked:
        return None
    if receipt.get("status") != "ERROR" or receipt.get("completed_updates") != 0 or receipt.get("observations") \
            or receipt.get("recipe") is not None:
        return None
    head = (receipt.get("failed_bounds") or [""])[0]
    if served_pins.build_refusal_category(head) is None:
        return None
    from particlegan import get_recipe
    declaration = served_pins.declaration_of(get_recipe(recipe_name))
    failures = served_pins.build_refusal_failures(head, declaration)
    return (failures, head, declaration) if failures else None


def _diverged(receipt, tap):
    """Amendment B-0: the DIVERGED evidence, or None. Needs an ERROR receipt stopped at update S, a tap whose LAST
    record is the recorded non-finite table at S with verified pins (no tap error; the record obeys
    served_pins.nonfinite_check_failures), earlier checks == the receipt's observations (the failing observation is
    never recorded by the host) and a receipt head that IS the recorded stop (served_pins.stop_marker_failures, the
    same rule score_cells applies; fixer finding: a non-refusal head stays ERROR)."""
    if tap is None or tap.diverged is None or tap.error or tap.blocked or not tap.checks:
        return None
    last = tap.checks[-1]
    step = last.get("step")
    if last.get("nonfinite") is not True or step != tap.diverged:
        return None
    if served_pins.nonfinite_check_failures(served_pins.TAP_SCHEMA, last, tap.rows):
        return None
    if receipt.get("status") != "ERROR" or receipt.get("completed_updates") != step:
        return None
    observed = [o["step"] for o in receipt.get("observations", [])]
    if [c["step"] for c in tap.checks[:-1]] != observed:
        return None
    head = (receipt.get("failed_bounds") or [""])[0]
    if served_pins.stop_marker_failures(last.get("stopped_by"), head, last.get("host_error")):
        return None
    return {"step": step, "stopped_by": last.get("stopped_by"), "table_key": last.get("table_key"),
            "table_sha256": last.get("table_sha256"), "served_source": last.get("served_source"),
            "nonfinite_entries": last.get("nonfinite_entries"), "pins_verified": True, "host_error_head": head,
            "protocol_check": last.get("stopped_by") != served_pins.STEP_STOP,
            "stopped_in_update": last.get("stopped_in_update"), "fail_kind": served_pins.DIVERGED_FAIL_KIND}


def diverged_reason(step, stopped_by, head):
    how = {"host": "host refused non-finite points", "tap": "the exact tap stopped the run",
           served_pins.STEP_STOP: f"the run stopped inside update {step + 1}"}[stopped_by]
    return f"non-finite served table at update {step} (exact validity FAIL); {how}: {head}"


def _status(receipt, tap, prereq, prefix, args, case):
    head = (receipt.get("failed_bounds") or [""])[0]
    if tap is not None and tap.blocked:
        if getattr(tap, "blocked_source", None) == served_pins.BUILD_REFUSAL_SOURCE:
            return "BLOCKED", f"master build refusal: {tap.blocked}"
        return "BLOCKED", f"tap pin: {tap.blocked}"
    if receipt["status"] == "BLOCKED":
        return "BLOCKED", head
    diverged = _diverged(receipt, tap)
    if diverged is not None:  # B-0: a numerical FAIL, before or after the hold prerequisite alike
        return "DIVERGED", diverged_reason(diverged["step"], diverged["stopped_by"], head)
    if prereq is not None and prereq.record is not None and prereq.record["passed"] is False:
        if receipt["status"] == "ERROR" and "scientific prerequisite failed" in head:
            return "PREREQ_FAIL", ("exact acquisition joint gate failed at update "
                                   f"{prereq.record['step']}: {prereq.record['failed_bounds']}")
        return "ERROR", f"prerequisite failed but the host did not stop: {head}"
    if receipt["status"] != "COMPLETE":
        reason = (prereq.error if prereq is not None and prereq.error else
                  tap.error if tap is not None and tap.error else head)
        return ("INCOMPLETE" if receipt["status"] == "INCOMPLETE" else "ERROR"), reason
    observed = [o["step"] for o in receipt["observations"]]
    if tap is not None and [c["step"] for c in tap.checks] != observed:
        return "ERROR", f"tap checks {[c['step'] for c in tap.checks]} != receipt observations {observed}"
    if args.identity == common.ID_R8H and receipt["completed_updates"] > (prereq.step_at if prereq else 0) and (
            prereq is None or prereq.record is None):
        return "ERROR", "hold prerequisite was due but never evaluated"
    if prefix:
        return "INCOMPLETE", f"declared prefix control: {receipt['completed_updates']}/{case['default_steps']} updates (never scored)"
    return "COMPLETE", None


def _finish(out, cell, log, tap, prereq, started):
    cell["finished"] = time.time()
    cell["elapsed_seconds"] = round(cell["finished"] - started, 3)
    common.write_json(out / "cell.json", jsonable(cell))
    log.event("cell_done", status=cell["status"], reason=cell["reason"], completed_updates=cell["completed_updates"],
              checks=len(tap.checks) if tap is not None else None, cell=str(out / "cell.json"))
    print(json.dumps({"cell": str(out / "cell.json"), "status": cell["status"], "reason": cell["reason"]}), flush=True)
    return cell


def main(argv=None):
    cell = run(argv)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Cell runner for the pre-registered pre-H2 identity `api-line1d-preh2-exact` (v6; placement/preh2/DESIGN.md s.4).

Runs ONE explicitly named recipe at seed 0, full budget, on the pre-H2 host (lib/preh2_host.py) through
h1_host.exact_run (the H1 loop, unchanged) and writes <out>/cell.json and <out>/checkpoints/check_<update>.pt.

    ${=PYC} run/run_preh2.py --card preh2/api-line1d-preh2-exact.json --candidates-dir <v6 step-B dir> \\
        --recipe NAME --out DIR
    tail -f v6/logs/run_preh2__NAME.log            # one JSON line per event

Refuses before anything is created (exit 2, no ledger line) when: --candidates-dir is missing or is not a v6 step-B
frozen candidate set (preh2_host.verify_v6_step_b: schema competent-baseline-v6-manifest-v1, sidecar, census, the
current pre-H2 freeze receipt); the card bytes are not the entry of the bound pre-H2 step-C manifest; the card is not
ADMITTED or its gates, code, draw or barrier bindings differ (preh2_host.validate_card); the P4 freeze receipt does
not verify; the recipe is 'auto', unknown, outside the v6 frozen set or NOT ELIGIBLE (the receipt's eligible field:
the v5 frozen set or r4) or outside the card's observation_plan field (the PRE2 field, owner decision 5); its census
sha differs from the v5 census (v5 candidates) or the receipt's r4 sha, or the in-process resolved recipe differs from
it; for r4, the in-process host-resolved recipe sha differs from the receipt's host_resolved_recipe_sha256; the
checkout is not the receipt's r4 commit; the recipe already has a ledger line and the rerun rule refuses (rerun_refusal:
an unused owner decision file, at most MAX_RERUNS reruns, every earlier cell of the recipe ERROR or INCOMPLETE); a
prefix is requested on the real fixture; the output dir is not empty; matplotlib/Pillow are missing; the pre-H2 freeze
chain is broken (checked last, immediately before the ledger line).

Ledger: one hash-chained, fsynced, flock-serialized line in v6/logs/preh2-observations.jsonl BEFORE construction (an
aborted run still counts). The first line per recipe counts; a later line counts only as a labelled rerun (critique
I6). Paths in the ledger and the cell are O-relative. It never reads or writes confirmation/ and does not import
run_h1. Every log event carries host_class and synthetic. DIVERGED (amendment B-0) is a numerical FAIL.

Exit codes: 0 a cell was written (PASS, FAIL, DIVERGED, BLOCKED or INCOMPLETE), 1 ERROR, 2 refused before anything was
created. The runner has no wall-clock budget and never writes TIMEOUT: a run killed by its caller leaves a ledger line
without a cell, which counts as INCOMPLETE. INVALID is never an exit code; the scorer assigns it (cell_provenance).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
import common  # noqa: E402  (v7: the bound v7 common; the importer (holdout_v7.bind / floor_v7.bind_v6) sets sys.path)
if Path(common.__file__).resolve() != (Path(__file__).resolve().parents[2] / "lib" / "common.py").resolve():
    raise ImportError(f"v7 run_preh2 copy: common is {common.__file__}, not O/v7/lib/common.py")
V6 = common.V6   # v7: the bound common's root (O/v7)
import preh2_chain as C  # noqa: E402

common.ensure_master_on_path()

CELL_SCHEMA = "v6-preh2-cell-v1"
MANIFEST_DIR = common.PREH2_DIR                       # pre-H2 step-C manifest (frozen card)
RECEIPT = common.PREH2_DIR / "FREEZE-RECEIPT.json"
FIELD = None    # v7: callable(candidates_dir) -> {names, census, candidates_sha256, manifest_sha256, commit[,
#                 observation_field, r4_binding]}: the FC field replaces the v6 step-B set and eligibility; None refuses
BOUND_SOURCES = ("run/run_preh2.py", "lib/common.py", "lib/h1_host.py", "lib/preh2_host.py", "lib/preh2_law.py",
                 "lib/line3_law.py", "lib/exact_eval.py", "lib/gap_v3.py", "lib/served_pins.py")
HOST_CLASS = "preh2_host.PreH2Fixture"
RERUNNABLE = ("ERROR", "INCOMPLETE")     # cell statuses after which an owner may allow one more run of the recipe
MAX_RERUNS = 2


class PreH2RunRefused(ValueError):
    """A pre-H2 run refused before anything was created (never a numerical result)."""


def _utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _field(candidates_dir):
    """v7: the field commitment (FC candidates + r4, census at the FC commit) replaces the v6 eligibility."""
    if FIELD is None:
        raise PreH2RunRefused("no v7 field commitment bound (FIELD is None)")
    return FIELD(candidates_dir)


def _plan(field, card):
    """v7: (observation field, r4 binding) from FIELD when it names them, else the card's (v6 rule)."""
    return (field["observation_field"] if "observation_field" in field else card["observation_plan"]["field"],
            field["r4_binding"] if "r4_binding" in field else card["r4_binding"])


def _rel(p):
    return os.path.relpath(Path(p).resolve(), common.O)


def media_dependencies():
    """api_run.render_gif needs matplotlib and Pillow; a missing one is a preflight refusal."""
    import importlib.util
    missing = [name for name in ("matplotlib", "PIL") if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError(f"GIF dependencies missing ({', '.join(missing)})")


def diverged_evidence(out, receipt):
    """Amendment B-0 (verbatim from v5 run_preh1): (step S, reason) if the attempt diverged, else None."""
    import numpy as np
    import served_pins
    out = Path(out)
    head = (receipt.get("failed_bounds") or [""])[0]
    if receipt.get("status") != "ERROR":
        return None
    try:
        doc = json.loads((out / "exact-tap.json").read_text())
        records = doc["records"]
        last = records[-1]
        step = last["step"]
        with np.load(out / "exact-tables.npz", allow_pickle=False) as tables:
            table = np.asarray(tables[last.get("table_key") or f"step{step}"])
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None
    if served_pins.tap_document_failures(doc, common.ROWS, diverged=True):
        return None
    if served_pins.stop_marker_failures(last.get("stopped_by"), head, last.get("host_error")):
        return None
    if receipt.get("completed_updates") != step or doc.get("diverged_step") != step:
        return None
    if [r["step"] for r in records[:-1]] != [o["step"] for o in receipt.get("observations", [])]:
        return None
    if common.table_sha256(table) != last.get("table_sha256") or bool(np.isfinite(table).all()):
        return None
    how = (f"the run stopped inside update {step + 1}" if last.get("stopped_by") == served_pins.STEP_STOP else
           "the H1 host stopped the run")
    return step, f"non-finite served table at update {step} (exact validity FAIL); {how}: {head}"


def load_card(card_path, manifest_dir=MANIFEST_DIR, law=None):
    """(card, file sha, manifest sha): the frozen ADMITTED pre-H2 card whose bytes the bound step-C manifest records."""
    import preh2_host
    card_path = Path(card_path)
    file_sha, man_sha = common.require_bound_file(card_path, manifest_dir, common.PREH2_MANIFEST_SCHEMA)
    man, _ = common.bound_manifest(manifest_dir, common.PREH2_MANIFEST_SCHEMA)
    if man.get("step") != "C":
        raise common.ManifestError(f"{manifest_dir}: the pre-H2 card manifest is step {man.get('step')!r}, not 'C'")
    card = json.loads(card_path.read_text())
    preh2_host.validate_card(card, law)
    return card, file_sha, man_sha


def eligible_names(card):
    """The receipt's eligible field (copied into the card): the bound v5 frozen set (sha-checked) and the r4 preset."""
    e = card["eligibility"]
    path = common.O / e["v5_candidates"]["path"]
    if common.sha256_file(path) != e["v5_candidates"]["sha256"]:
        raise PreH2RunRefused("the v5 frozen candidate set is not the one the receipt binds")
    doc = json.loads(path.read_text())
    census = {r["name"]: r["recipe_dict_sha256"] for r in doc["census"]}
    census[e["r4_preset"]] = card["r4_binding"]["recipe_dict_sha256"]
    return census


def resolved_sha(name):
    from particlegan import get_recipe
    return common.json_sha256(json.loads(json.dumps(get_recipe(name).to_dict())))


def host_resolved_sha(name, case):
    """The recipe as the pre-H2 host resolves it (preh2_host.PreH2Fixture options), hashed like preh2_draw.RESOLVE's
    host_sha (the receipt's r4 host_resolved_recipe_sha256)."""
    from particlegan import get_recipe
    opts = dict(num_particles=case["particles"], z_dim=case["z_dim"], batch_size=case["batch_size"])
    if get_recipe(name).continuous_policy is None:
        opts["total_steps"] = case["default_steps"]
    return common.json_sha256(json.loads(json.dumps(get_recipe(name, **opts).to_dict())))


def prior_lines(ledger, recipe):
    return [e for e in C.entries(ledger) if e.get("recipe") == recipe]


def line_status(entry):
    """The status of the cell a ledger line points to: INCOMPLETE when it has no cell (aborted or killed), else the
    cell's status (COMPLETE, DIVERGED, BLOCKED, ERROR, INCOMPLETE); UNREADABLE when cell.json does not parse."""
    cell = common.O / entry["out"] / "cell.json"
    if not cell.is_file():
        return "INCOMPLETE"
    try:
        return json.loads(cell.read_text()).get("status") or "UNREADABLE"
    except (ValueError, AttributeError):
        return "UNREADABLE"


def rerun_refusal(prior, decision, decision_sha256):
    """None when one more run of a recipe may start after its ``prior`` ledger lines (critique I6), else the reason.
    Needs an owner decision file (O-relative) matching its sha and not used by an earlier line, at most MAX_RERUNS
    reruns, and EVERY earlier cell of the recipe ERROR or INCOMPLETE (no cell counts as INCOMPLETE). COMPLETE
    (PASS/FAIL), DIVERGED, BLOCKED (a deterministic pin failure on the frozen host) and anything else are never rerun."""
    if not decision or not decision_sha256:
        return ("the recipe already has a ledger line: a rerun needs --rerun-decision and --rerun-decision-sha256 "
                "(owner) after ERROR or INCOMPLETE")
    if len(prior) > MAX_RERUNS:
        return f"the recipe has {len(prior)} ledger lines: at most {MAX_RERUNS} reruns"
    path = common.O / decision
    if not path.is_file() or common.sha256_file(path) != decision_sha256:
        return "the rerun decision file does not match its sha256"
    if any((e.get("rerun_decision") or {}).get("sha256") == decision_sha256 for e in prior):
        return "the rerun decision was already used by an earlier ledger line of the recipe"
    for e in prior:
        status = line_status(e)
        if status not in RERUNNABLE:
            return f"an earlier cell of the recipe is {status}: only ERROR or INCOMPLETE may be rerun"
    return None


def run(card_path, out, recipe_name, *, candidates_dir, steps=None, log_name=None, manifest_dir=MANIFEST_DIR,
        receipt=RECEIPT, ledger=None, fixture_class=None, rerun_decision=None, rerun_decision_sha256=None):
    """One pre-H2 cell. ``steps``, ``fixture_class``, ``manifest_dir``, ``receipt`` and ``ledger`` exist for synthetic
    plumbing tests only: the CLI never sets them, a prefix is refused on the real fixture, a synthetic run may not
    write the real ledger, and the scorer marks any cell whose host_class is not preh2_host.PreH2Fixture INVALID."""
    import torch
    torch.set_num_threads(1)
    import h1_host
    import preh2_host
    import receipt_preh2
    fixture_class = fixture_class or preh2_host.PreH2Fixture
    real = fixture_class is preh2_host.PreH2Fixture
    ledger = Path(ledger or common.PREH2_LEDGER)
    if candidates_dir is None:
        raise PreH2RunRefused("no v6 step-B frozen candidate set: pre-H2 runs nothing before v6 step B "
                              "(--candidates-dir is required)")
    if real and (type(preh2_host.PreH2Fixture.__dict__.get("exact_scorer")) is not staticmethod
                 or preh2_host.PreH2Fixture.exact_scorer is not preh2_host.score_preh2_table):
        raise PreH2RunRefused("PreH2Fixture.exact_scorer is not the provenance-guarded pre-H2 scorer")
    if not real and ledger.resolve() == common.PREH2_LEDGER.resolve():
        raise PreH2RunRefused("a synthetic fixture never writes the real pre-H2 observation ledger")
    if real and ledger.resolve() != common.PREH2_LEDGER.resolve():
        raise PreH2RunRefused("the real pre-H2 fixture records every run in the real observation ledger")
    if recipe_name in (None, "", "auto"):
        raise PreH2RunRefused("the pre-H2 recipe is named explicitly ('auto' refused)")
    from particlegan import get_recipe
    get_recipe(recipe_name)
    step_b = _field(candidates_dir)
    card, card_sha, man_sha = load_card(card_path, manifest_dir, fixture_class.law)
    bad = receipt_preh2.verify(receipt, Path(manifest_dir))
    if bad:
        raise PreH2RunRefused(f"the pre-H2 freeze receipt does not verify: {bad}")
    if recipe_name not in step_b["names"]:
        raise PreH2RunRefused(f"recipe {recipe_name!r} is not in the v7 field commitment (FC candidates + r4)")
    plan_field, r4 = _plan(step_b, card)
    if recipe_name not in plan_field:
        raise PreH2RunRefused(f"recipe {recipe_name!r} is outside the observation field (NOT_RUN by design)")
    if not step_b["census"][recipe_name] == resolved_sha(recipe_name):
        raise PreH2RunRefused(f"recipe {recipe_name!r} resolves differently from the FC census sha")
    case = preh2_host.preh2_case(fixture_class.law)
    if recipe_name == r4["preset"] and host_resolved_sha(recipe_name, case) != r4.get("host_resolved_recipe_sha256"):
        raise PreH2RunRefused("r4 resolves on the host differently from the receipt's host_resolved_recipe_sha256")
    if common.MASTER_COMMIT_FULL != r4["commit"]:
        raise PreH2RunRefused(f"the checkout {common.MASTER_COMMIT_FULL} is not the receipt's r4 commit")
    prior = prior_lines(ledger, recipe_name)
    if prior:
        why = rerun_refusal(prior, rerun_decision, rerun_decision_sha256)
        if why:
            raise PreH2RunRefused(why)
    media_dependencies()
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} exists and is not empty (no overwrite of evidence)")
    steps = case["default_steps"] if steps is None else int(steps)
    if not 1 <= steps <= case["default_steps"]:
        raise ValueError(f"steps must be in [1, {case['default_steps']}]")
    prefix = steps < case["default_steps"]
    if prefix and real:
        raise PreH2RunRefused("a prefix is never run on the real pre-H2 fixture (synthetic test fixtures only)")
    try:      # the code and files behind the frozen card still hold (every step-B and step-C sha)
        _, chain_c_sha, step_b_sha = preh2_host.freeze_chain(manifest_dir)
    except common.ManifestError as error:
        raise PreH2RunRefused(f"pre-H2 freeze chain broken: {error}") from error
    if chain_c_sha != man_sha:
        raise PreH2RunRefused("the card's step-C manifest is not the freeze chain's")
    started = time.time()
    host_class = f"{fixture_class.__module__}.{fixture_class.__qualname__}"
    entry, line_sha = C.append_jsonl(ledger, {
        "utc": _utc(), "event": "run_start", "identity": common.ID_PREH2, "recipe": recipe_name, "out": _rel(out),
        "card_sha256": card_sha, "manifest_sha256": man_sha, "step_b_manifest_sha256": step_b_sha,
        "receipt_sha256": common.sha256_file(receipt), "candidates_sha256": step_b["candidates_sha256"],
        "candidates_manifest_sha256": step_b["manifest_sha256"], "pid": os.getpid(), "host_class": host_class,
        "steps": steps, "rerun_of": None if not prior else C._sha(C.canonical(prior[0])),
        "rerun_decision": None if not prior else dict(path=rerun_decision, sha256=rerun_decision_sha256)})
    jsonl = h1_host.JsonlLog(common.V6 / "logs" / f"{log_name or f'run_preh2__{recipe_name}'}.log")
    marks = {"host_class": host_class, "synthetic": not real}

    def log(event):
        jsonl({**event, **marks})
    log({"event": "cell_start", "identity": common.ID_PREH2, "recipe": recipe_name, "out": _rel(out), "steps": steps,
         "prefix": prefix, "checkout": common.MASTER_COMMIT_FULL, "ledger": _rel(ledger)})
    out.mkdir(parents=True, exist_ok=True)
    holder, checkpoints = {}, {}

    def build():
        holder["fixture"] = preh2_host.build_preh2(case, device="cpu", seed=case["protocol_seed"],
                                                   recipe_name=recipe_name, card=card, fixture_class=fixture_class)
        return holder["fixture"]

    def on_check(step, record):     # critique I7: every behaviour-changing state and consumed stream, every check
        path = out / "checkpoints" / f"check_{step}.pt"
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(holder["fixture"].state_dict(), path)
        checkpoints[_rel(path)] = common.sha256_file(path)

    header = {"card_sha256": card_sha, "card_json_sha256": common.json_sha256(card), "manifest_sha256": man_sha,
              "law_sha256": case["law_sha256"], "sampling_law": case["sampling"], "host_class": HOST_CLASS}
    receipt_run = h1_host.exact_run(case, out / "host", build=build, steps=steps, seed=case["protocol_seed"],
                                    device="cpu", log=log, exact_dir=out, exact_header=header,
                                    v3_paths=BOUND_SOURCES, on_check=on_check)
    cell = write_cell(out, case, receipt_run, recipe_name, card_path, card_sha, card, man_sha, prefix, started,
                      fixture_class, entry, line_sha, step_b, step_b_sha, receipt, checkpoints)
    log({"event": "cell_done", "status": cell["status"], "verdict": cell["verdict"],
         "completed_updates": cell["completed_updates"], "cell": _rel(out / "cell.json")})
    return cell


def write_cell(out, case, receipt, recipe_name, card_path, card_sha, card, man_sha, prefix, started, fixture_class,
               ledger_entry, ledger_line_sha256, step_b, step_b_sha, freeze_receipt, checkpoints):
    out = Path(out)
    status = receipt["status"]
    diverged = diverged_evidence(out, receipt)
    if status != "COMPLETE" and diverged is not None:
        status = "DIVERGED"
    elif status == "COMPLETE" and prefix:
        status = "INCOMPLETE"
    verdict = receipt["verdict"] if status == "COMPLETE" else "FAIL" if status == "DIVERGED" else status
    tap = {name: common.sha256_file(out / name) for name in ("exact-tap.json", "exact-tables.npz")
           if (out / name).exists()}
    draw = card.get("draw") or {}
    cell = {"schema": CELL_SCHEMA, "identity": common.ID_PREH2, "cohort": "atoms", "status": status,
            "verdict": verdict, "execution_status": receipt["status"], "prefix": prefix,
            "diverged_step": diverged[0] if diverged else None, "fail_kind": "diverged_nonfinite" if diverged else None,
            "reason": diverged[1] if diverged else (None if status == "COMPLETE" else
                                                    (receipt.get("failed_bounds") or [None])[0]),
            "seed": case["protocol_seed"], "steps": receipt["protocol"]["updates"],
            "default_steps": case["default_steps"], "completed_updates": receipt.get("completed_updates"),
            "observation_steps": [o["step"] for o in receipt.get("observations", [])],
            "failed_bounds": receipt.get("failed_bounds", [])[:10],
            "receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(out / "host" / "receipt.json"),
            "tap_files_sha256": tap, "recipe_requested": recipe_name, "recipe_name": recipe_name, "out": _rel(out),
            "resolved_recipe": receipt.get("recipe"),
            "resolved_recipe_sha256": common.json_sha256(receipt["recipe"]) if receipt.get("recipe") else None,
            "census_sha256": step_b["census"].get(recipe_name),
            "card": {"path": _rel(card_path), "file_sha256": card_sha, "json_sha256": common.json_sha256(card)},
            "manifest_sha256": man_sha, "step_b_manifest_sha256": step_b_sha,
            "candidates_sha256": step_b["candidates_sha256"],
            "candidates_manifest_sha256": step_b["manifest_sha256"],
            "freeze_receipt_sha256": common.sha256_file(freeze_receipt),
            "law_sha256": case["law_sha256"], "law_object_sha256": fixture_class.law.sha256(),
            "draw": {"result_file_sha256": draw.get("result_file_sha256"), "result_sha256": draw.get("result_sha256"),
                     "rule_receipt_sha256": draw.get("rule_receipt_sha256")},
            "r4_commit": (card.get("r4_binding") or {}).get("commit"),
            "host_class": f"{fixture_class.__module__}.{fixture_class.__qualname__}",
            "runner": {"source_sha256": common.sha256_file(__file__),
                       "common_sha256": common.sha256_file(common.V6 / "lib" / "common.py")},
            "ledger_entry": ledger_entry, "ledger_line_sha256": ledger_line_sha256,
            "checkpoints": dict(checkpoints), "checkpoint_rule": "fixture.state_dict() at every check (critique I7)",
            "master_commit": common.MASTER_COMMIT, "checkout_commit": common.MASTER_COMMIT_FULL,
            "scored": False, "started": started, "finished": time.time()}
    if receipt["status"] == "BLOCKED" or status == "BLOCKED":
        cell.update(blocked_failures=receipt.get("blocked_failures"),
                    blocked_pin_classes=receipt.get("blocked_pin_classes"))
    common.write_json(out / "cell.json", cell)
    return cell


def cell_provenance(cell, card, *, cell_dir, ledger=None, step_b_utc, step_b_manifest_sha256, preh2_dir=None,
                    receipt=None):
    """('VALID', '') or ('INVALID', reason) for the v6 scorer (DESIGN s.4) of the cell read from ``cell_dir``. A pre-H2
    cell counts only if: its host class is preh2_host.PreH2Fixture; its runner sha equals the card's; its card is the
    frozen card; the freeze chain holds and is the cell's; the freeze receipt verifies and is the cell's; its candidates
    manifest is the v6 step-B manifest; its checkout is the r4 commit; its ledger line is in the intact hash-chained
    ledger and is dated after v6 step B; the cell's recipe and output dir are its ledger line's (and ``cell_dir``); the
    recipe is eligible and in the card's PRE2 field; its census sha is the eligible field's; for r4 its resolved
    recipe sha is the receipt's host-resolved sha; the line is the FIRST of its recipe, or a rerun the rerun rule
    (rerun_refusal) allowed. Anything else is INVALID, never FAIL."""
    import preh2_host
    import receipt_preh2
    receipt = Path(receipt or (Path(preh2_dir or common.PREH2_DIR) / "FREEZE-RECEIPT.json"))
    if cell.get("host_class") != HOST_CLASS:
        return "INVALID", f"host_class {cell.get('host_class')!r} is not {HOST_CLASS}"
    if (cell.get("runner") or {}).get("source_sha256") != common.sha256_file(__file__):
        return "INVALID", "runner sha256 is not this v7 copy's (v6 run_preh2.py + run_preh2.py.v7.diff)"
    if (cell.get("card") or {}).get("json_sha256") != common.json_sha256(card):
        return "INVALID", "cell card is not the frozen card"
    try:
        _, c_sha, b_sha = preh2_host.freeze_chain(preh2_dir)
    except common.ManifestError as error:
        return "INVALID", f"pre-H2 freeze chain broken: {error}"
    if (cell.get("manifest_sha256"), cell.get("step_b_manifest_sha256")) != (c_sha, b_sha):
        return "INVALID", "cell manifests are not the pre-H2 freeze chain's"
    if not receipt.is_file() or cell.get("freeze_receipt_sha256") != common.sha256_file(receipt) or \
            receipt_preh2.verify(receipt, preh2_dir):
        return "INVALID", "the pre-H2 freeze receipt does not verify or is not the cell's"
    if cell.get("candidates_manifest_sha256") != step_b_manifest_sha256:
        return "INVALID", "the cell's candidates manifest is not the v7 field commitment"
    try:
        field = _field(None)
        plan_field, r4 = _plan(field, card)
    except (PreH2RunRefused, KeyError, TypeError) as error:
        return "INVALID", f"v7 field: {error}"
    if cell.get("checkout_commit") != r4.get("commit"):
        return "INVALID", "the cell did not run on the receipt's r4 commit"
    try:
        lines = C.entries(ledger or common.PREH2_LEDGER)
    except C.ChainError as error:
        return "INVALID", f"the pre-H2 ledger chain is broken: {error}"
    entry = cell.get("ledger_entry") or {}
    if entry not in lines:
        return "INVALID", "no matching line in the pre-H2 observation ledger"
    if not datetime.fromisoformat(entry["utc"]) > datetime.fromisoformat(step_b_utc):
        return "INVALID", "ledger line is not later than v6 step B"
    recipe = entry.get("recipe")
    if cell.get("recipe_name") != recipe or cell.get("recipe_requested") != recipe:
        return "INVALID", "the cell's recipe is not its ledger line's"
    if not entry.get("out") or cell.get("out") != entry["out"] or _rel(cell_dir) != entry["out"]:
        return "INVALID", "the cell is not in its ledger line's output dir"
    eligible = field["census"]
    if recipe not in eligible:
        return "INVALID", "recipe not in the v7 field commitment"
    if recipe not in plan_field:
        return "INVALID", "recipe outside the observation field"
    if cell.get("census_sha256") != eligible[recipe]:
        return "INVALID", "the cell's census sha is not the FC's"
    if recipe == r4.get("preset") and cell.get("resolved_recipe_sha256") != r4.get("host_resolved_recipe_sha256"):
        return "INVALID", "r4 resolved recipe sha is not the receipt's host_resolved_recipe_sha256"
    same = [e for e in lines if e.get("recipe") == recipe]
    k = same.index(entry)
    if k:
        decision = entry.get("rerun_decision") or {}
        why = rerun_refusal(same[:k], decision.get("path"), decision.get("sha256"))
        if why or entry.get("rerun_of") != C._sha(C.canonical(same[0])):
            return "INVALID", f"not the first ledger line of its recipe and not an allowed rerun: {why or 'rerun_of'}"
    return "VALID", ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", required=True, type=Path, help="frozen admitted api-line1d-preh2-exact card")
    parser.add_argument("--candidates-dir", required=True, type=Path, help="the v6 step-B frozen candidate set")
    parser.add_argument("--recipe", required=True, help="an eligible recipe of the v6 frozen candidate set")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--log", default=None, help="log name under v6/logs/ (default run_preh2__<recipe>)")
    parser.add_argument("--rerun-decision", default=None, help="O-relative owner decision file (reruns only)")
    parser.add_argument("--rerun-decision-sha256", default=None)
    args = parser.parse_args(argv)
    try:
        cell = run(args.card, args.out, args.recipe, candidates_dir=args.candidates_dir, log_name=args.log,
                   rerun_decision=args.rerun_decision, rerun_decision_sha256=args.rerun_decision_sha256)
    except (PreH2RunRefused, common.ManifestError, FileExistsError) as error:
        print(json.dumps({"refused": f"{type(error).__name__}: {error}"}), flush=True)
        return 2
    print(json.dumps({"cell": _rel(args.out / "cell.json"), "status": cell["status"], "verdict": cell["verdict"]}),
          flush=True)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

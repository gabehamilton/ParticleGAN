"""Run-once H1 confirmation runner for `api-line3-shapes-exact` (policy v4; executed only after a SELECTED record).

v5 (SPEC-v5 section 10; this file is the v4 runner with a diff limited to lines naming the lock, verify_selection, V4_,
V5 or v5, so a few v4 lines stay verbatim and are overridden below them by v5 lines):
  * v5 lock chain v5 -> v4 -> v3 with explicit archive paths: LOCK_DIR = O/v5/confirmation, V4_LOCK =
    O/v4/confirmation/H1-RUN-LOCK.json, V3_LOCK = O/v3/confirmation/H1-RUN-LOCK.json (common.V4/V3 alias the v5 root);
  * v5 verify_selection = score_cells.verify_selection_v5: v5 records schema, rank_v5, the v5 and pre-H1 chains, the
    pre-H1 receipt and ledger, the bound v5 policy commit, labels equal to candidates.json; the v5 lock records the
    selected labels in its inputs (v5 gap 1);
  * v5 PASS wording: PASS_WORDING_V5 followed by the selected candidate's labels (cell v5_wording). Not executed by the
    v5 build.

v4 (SPEC-B section 6, BUILD-BRIEF gap 5): the lock is taken only after a verified SELECTED selection record:
records.json (schema competent_baseline_v4_records) must bind the CURRENT step-C manifest (sha), report anchors and
carried cells VALID, carry status SELECTED with ``selected`` equal to --recipe, and its selection must re-derive
(rank_v4.select over the recorded frozen field, and a full re-score from the cell evidence by score_cells.score_all
must give the same selection digest). The H1 card must be the one the step-C manifest binds. The lock, the inputs and
the cell record {records_sha256, selection_json_sha256, manifest_sha256, selected}. The v4 lock lives in
`O/v4/confirmation/`; an existing v3 lock (`O/v3/confirmation/H1-RUN-LOCK.json`) also refuses (H1 stays run-once
across policies). The checkout is the declared, verified one (common.ensure_master_on_path).

Binding decisions: D1 (H1 is the sole competent-baseline confirmation law, run once at seed 0 with the frozen
selection; an exact FAIL reads "not confirmed at seed 0"), D3 (H1 host), D4 (exact sustained PASS over the last 5 of
24 checks), D7 (recipe named explicitly; served-law pins or BLOCKED), D-opus 1.4 step 5 retry rule (a run that ERRORs
before it produces any check metric may be retried once with identical inputs; any run that produced a metric is
final). Spec: v3/SPEC-A.md section 4.3.

DO NOT EXECUTE IN STEP A. Usage (step E only; the GIF needs matplotlib and Pillow in the environment):
    PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy --with matplotlib --with pillow \
        python run/run_h1.py --card PATH (--recipe NAME | --recipe-json PATH) --out DIR

Run-once lock: `O/v4/confirmation/H1-RUN-LOCK.json`. The CLI has no lock-directory override; `run(lock_dir=...)` exists
only so tests can exercise the lock with a temporary directory. Order: lock inspection (refuse) -> card, recipe,
declared-law and output preflight (nothing written) -> lock write -> construction -> first update.
Logs: one JSON line per event in `O/v4/logs/h1-confirmation.log` (`tail -f`).

Amendment B-0: an attempt the host stopped on a non-finite served table at update S (pins verified, check recorded,
receipt ERROR at S with ServedOutputDiverged) is written as status DIVERGED, verdict FAIL, label "not confirmed at
seed 0 (diverged)". The lock records it as a completed attempt (metric_produced true): never retried.
Fixer (B-0): the same holds for an in-update stop (h1_host.exact_loop records the post-failure non-finite table at
completed update S, stopped_by "step", table key stop{S}; the receipt head must be exactly that step() exception,
served_pins.stop_marker_failures).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True        # never write bytecode into the read-only master tree (fixer finding R4-1)
V3 = Path(__file__).resolve().parents[1]
if str(V3 / "lib") not in sys.path:
    sys.path.insert(0, str(V3 / "lib"))
import common  # noqa: E402

common.ensure_master_on_path()

LOCK_NAME = "H1-RUN-LOCK.json"
RETRY_CLAIM_NAME = "H1-RUN-LOCK.retry-claim"
LOCK_DIR = common.V5 / "confirmation"                          # v5 lock (the run-once lock of this policy)
V4_LOCK = common.V4_ARCHIVE / "confirmation" / LOCK_NAME     # v5: an existing v4 lock also refuses
V3_LOCK = common.V3_ARCHIVE / "confirmation" / LOCK_NAME     # H1 is run-once across policies: a v3 attempt refuses
LOCK_SCHEMA = "v5-h1-run-lock-v1"
MAX_ATTEMPTS = 2                      # the first attempt plus exactly one retry
LOG_PATH = common.V4 / "logs" / "h1-confirmation.log"
RECORDS = common.V4 / "selection" / "records.json"
DECL = common.V4 / "declarations"
RECORDS_SCHEMA = "competent_baseline_v4_records"
MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"
RECORDS_SCHEMA = "competent_baseline_v5_records"           # v5 (overrides the v4 value above)
MANIFEST_SCHEMA = common.MANIFEST_SCHEMA_V5                 # v5 (overrides the v4 value above)
PASS_WORDING_V5 = ("competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration "
                   "provisional, optimizer budget unequal")  # v5: followed by the selected candidate's labels
RETRY_RULE = ("D-opus 1.4 step 5: a run that ERRORs before it produces any check metric may be retried once with "
              "identical inputs; any run that produced a metric is final")


class LockRefused(RuntimeError):
    """The run-once lock forbids another H1 attempt."""


def _utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------------------------------------- lock

def lock_path(lock_dir=LOCK_DIR):
    return Path(lock_dir) / LOCK_NAME


def read_lock(lock_dir=LOCK_DIR):
    path = lock_path(lock_dir)
    if not path.exists():
        return None
    try:
        lock = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise LockRefused(f"unreadable H1 run lock {path}: {error}") from error
    return lock


def lock_decision(lock):
    """{"action": "first"|"retry", "attempt": n, ...}; raises LockRefused otherwise."""
    if lock is None:
        return {"action": "first", "attempt": 1}
    if (not isinstance(lock, dict) or lock.get("schema") != LOCK_SCHEMA or lock.get("identity") != common.ID_H1
            or not isinstance(lock.get("attempts"), list) or not lock["attempts"]):
        raise LockRefused("malformed H1 run lock; refusing (owner adjudication required)")
    attempts = lock["attempts"]
    last = attempts[-1]
    if len(attempts) >= MAX_ATTEMPTS:
        raise LockRefused(f"H1 already attempted {len(attempts)} times (last status {last.get('status')}); "
                          "the single retry is used")
    if last.get("status") == "ERROR" and last.get("checks_recorded") == 0 and last.get("metric_produced") is False:
        return {"action": "retry", "attempt": len(attempts) + 1, "retry_of": last.get("attempt"),
                "inputs": last.get("inputs")}
    raise LockRefused(f"H1 attempt {last.get('attempt')} has status {last.get('status')!r} with "
                      f"{last.get('checks_recorded')} check metric(s); the run is final (run-once). "
                      "A RUNNING attempt is either live or crashed without a terminal record; owner adjudication "
                      "is required.")


def _attempt_record(number, inputs, out, decision):
    return {"attempt": number, "status": "RUNNING", "started_utc": _utc(), "ended_utc": None, "pid": os.getpid(),
            "out": str(Path(out).resolve()), "inputs": inputs, "checks_recorded": 0, "metric_produced": False,
            "last_step": None, "retry_of": decision.get("retry_of"), "receipt_sha256": None, "cell_sha256": None,
            "failed_bounds_head": None, "diverged_step": None}


def acquire_lock(lock_dir, decision, inputs, out):
    """Write the lock (exclusive create) or append the retry attempt (exclusive retry claim). Returns attempt no."""
    lock_dir = Path(lock_dir)
    lock_dir.mkdir(parents=True, exist_ok=True)
    path = lock_path(lock_dir)
    if decision["action"] == "first":
        document = {"schema": LOCK_SCHEMA, "identity": common.ID_H1, "rule": RETRY_RULE, "created_utc": _utc(),
                    "attempts": [_attempt_record(1, inputs, out, decision)]}
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError as error:
            raise LockRefused("H1 run lock appeared concurrently; refusing") from error
        with os.fdopen(descriptor, "w") as handle:
            handle.write(json.dumps(document, indent=1, sort_keys=True, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return 1
    if decision["action"] != "retry":
        raise LockRefused(f"unknown lock action {decision['action']!r}")
    if decision.get("inputs") != inputs:
        raise LockRefused("a retry must use identical inputs (case, card, recipe, seed, device, declared law, "
                          "v3 and master source bytes)")
    try:
        descriptor = os.open(lock_dir / RETRY_CLAIM_NAME, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError as error:
        raise LockRefused("the H1 retry has already been claimed") from error
    with os.fdopen(descriptor, "w") as handle:
        handle.write(json.dumps({"claimed_utc": _utc(), "pid": os.getpid(), "attempt": decision["attempt"]}) + "\n")
    lock = read_lock(lock_dir)
    again = lock_decision(lock)
    if again.get("action") != "retry" or again.get("attempt") != decision["attempt"]:
        raise LockRefused("H1 run lock changed during the retry claim")
    lock["attempts"].append(_attempt_record(decision["attempt"], inputs, out, decision))
    common.write_json(path, lock)
    return decision["attempt"]


def update_attempt(lock_dir, attempt, **fields):
    lock = read_lock(lock_dir)
    if lock is None:
        raise LockRefused("H1 run lock vanished during the attempt")
    for record in lock["attempts"]:
        if record.get("attempt") == attempt:
            record.update(fields)
            break
    else:
        raise LockRefused(f"attempt {attempt} missing from the H1 run lock")
    common.write_json(lock_path(lock_dir), lock)
    return lock


# -------------------------------------------------------------------------------------------------- run

# v3 sources whose bytes are bound into the run-once retry identity (fixer finding R2H-5) and into the receipt's
# v3_source (h1_host.v3_source_identity always adds lib/common.py and lib/h1_host.py).
V3_BOUND_SOURCES = ("run/run_h1.py", "lib/common.py", "lib/h1_host.py", "lib/exact_eval.py", "lib/line3_law.py",
                    "lib/gap_v3.py", "lib/served_pins.py", "lib/rank_v3.py", "lib/rank_v4.py", "lib/score_cells.py")
V3_BOUND_SOURCES = tuple("lib/rank_v5.py" if s == "lib/rank_v4.py" else s for s in V3_BOUND_SOURCES)  # v5: rank_v5


def v3_source_sha256():
    """{relative path: sha256} of the bound v3 sources; a missing file is recorded as None (and differs)."""
    return {rel: (common.sha256_file(V3 / rel) if (V3 / rel).is_file() else None) for rel in V3_BOUND_SOURCES}


# master 0.18.1 source trees the H1 run executes (fixer finding R2H-5): the commit alone does not bind uncommitted
# bytes in the worktree, so the retry identity also binds the bytes of every .py file under these directories.
MASTER_BOUND_DIRS = ("particlegan", "benchmarks/toy_audit", "experiments/forge")


def master_source_sha256(root=None):
    """sha256 over the sorted 'relative-path sha256' lines of every *.py file under MASTER_BOUND_DIRS (read only);
    v4: common.source_sha256, the digest the policy declares and ensure_master_on_path verified."""
    try:
        return common.source_sha256(Path(root or common.MASTER))
    except common.CheckoutError as error:
        raise FileNotFoundError(str(error)) from None


class SelectionRefused(ValueError):
    """Gap 5: no verified SELECTED record for this recipe; the run-once lock is not taken."""


def verify_selection(recipe_name, records_path=RECORDS, manifest_dir=DECL, rescore=None):
    """Gap 5 (SPEC-B 6.1). Returns {records_sha256, selection_json_sha256, manifest_sha256, selected} or raises
    SelectionRefused. ``rescore`` is a zero-argument callable returning a fresh records dict scored from the cell
    evidence (the CLI passes score_cells.score_all with out_path None); its selection digest must equal the recorded
    one. Tests inject a stub; None skips only the re-score (the recorded selection is still re-derived)."""
    import rank_v4
    import score_cells
    records_path = Path(records_path)
    try:
        raw = records_path.read_bytes()
        records = json.loads(raw)
    except (OSError, ValueError) as error:
        raise SelectionRefused(f"selection records unreadable at {records_path}: {error}") from None
    if not isinstance(records, dict) or records.get("schema") != RECORDS_SCHEMA:
        raise SelectionRefused(f"{records_path}: schema is not {RECORDS_SCHEMA}")
    try:      # review fix: step C binds step B; step-B files and the bound harness code are unchanged
        manifest, manifest_sha, _ = common.freeze_chain(manifest_dir)
    except common.ManifestError as error:
        raise SelectionRefused(f"no bound step-C manifest or freeze chain broken: {error}") from None
    rm = records.get("manifest") or {}
    if rm.get("status") != "BOUND" or rm.get("sha256") != manifest_sha:
        raise SelectionRefused(f"records were scored against manifest {str(rm.get('sha256'))[:16]} "
                               f"({rm.get('status')}), not the current step-C manifest {manifest_sha[:16]}")
    for part in ("anchors", "carried"):
        if (records.get(part) or {}).get("status") != "VALID":
            raise SelectionRefused(f"records {part} status {(records.get(part) or {}).get('status')!r} != 'VALID'")
    if records.get("master_commit") != common.MASTER_COMMIT:
        raise SelectionRefused(f"records scored on {records.get('master_commit')!r}, not the declared checkout "
                               f"{common.MASTER_COMMIT!r}")
    sel = records.get("selection") or {}
    if sel.get("status") != "SELECTED" or sel.get("selected") != recipe_name:
        raise SelectionRefused(f"selection {sel.get('status')!r} selected {sel.get('selected')!r}; H1 runs only the "
                               f"SELECTED candidate (requested {recipe_name!r})")
    digest = score_cells.selection_digest(sel)
    if records.get("selection_digest") != digest:
        raise SelectionRefused("records selection_digest does not match its selection")
    field = {n: c for n, c in (records.get("candidates") or {}).items() if c.get("frozen") is True}
    try:
        again = rank_v4.select(field, default_recipe=records.get("default_recipe")
                               or common.DEFAULT_RECIPE_EXPECTED)
    except Exception as error:  # noqa: BLE001
        raise SelectionRefused(f"selection does not re-derive from the recorded field: {error}") from None
    if score_cells.selection_digest(again) != digest:
        raise SelectionRefused("rank_v4.select over the recorded frozen field gives a different selection")
    if rescore is not None:
        fresh = rescore()
        if (fresh or {}).get("selection_digest") != digest:
            raise SelectionRefused(f"a fresh re-score of the cell evidence gives selection "
                                   f"{((fresh or {}).get('selection') or {}).get('status')!r} digest "
                                   f"{str((fresh or {}).get('selection_digest'))[:16]}, not the recorded {digest[:16]}")
    return {"records_sha256": common.sha256_bytes(raw), "selection_json_sha256": digest,
            "manifest_sha256": manifest_sha, "selected": recipe_name}


# v5: the v4 verify_selection above (rank_v4, v4 records) is replaced, with its refusal class, by the v5 one.
from score_cells import SelectionRefused, verify_selection_v5 as verify_selection  # noqa: E402,F811


def default_rescore():
    """score_cells.score_all over the default paths, nothing written (the CLI's gap-5 re-score)."""
    import score_cells
    return lambda: score_cells.score_all(out_path=None)


def _load_card(card_path):
    """Frozen ADMITTED card only (fixer finding R2H-1): gap_v3 is required (no ImportError fallback) and its
    card_state decides admission, so a card with thresholds.admitted False or no admission flag never takes the
    lock."""
    import h1_host
    import gap_v3
    card = json.loads(Path(card_path).read_text())
    h1_host.validate_card(card)
    gap_v3.check_card(card, "exact")
    state, why = gap_v3.card_state(card)
    if state != "ADMITTED":
        raise ValueError(f"H1 card is {state}: {why}; the run-once lock is not taken")
    frozen = gap_v3.frozen(card)
    ours = h1_host._taus(card)
    theirs = {key[:-2]: float(value["tau"]) for key, value in frozen.items()
              if isinstance(value, dict) and key[:-2] in h1_host.H1_GATES}
    if theirs != ours:
        raise ValueError(f"card thresholds parse differently under gap_v3 ({theirs}) and the H1 host ({ours})")
    return card, {"gap_v3_check_card": "ok", "gap_v3_card_state": state, "taus": ours}


def _resolve_recipe(recipe_name, recipe_json):
    from benchmarks.toy_audit import api_run
    from particlegan import Recipe, get_recipe
    if (recipe_name is None) == (recipe_json is None):
        raise ValueError("exactly one of --recipe NAME or --recipe-json PATH is required")
    if recipe_json is not None:
        fields = json.loads(Path(recipe_json).read_text())
        recipe = Recipe.from_dict(fields)
        if api_run.json_value(recipe.to_dict()) != fields:
            raise ValueError("--recipe-json does not round-trip exactly through Recipe.from_dict/to_dict")
        return None, recipe, common.json_sha256(fields)
    if recipe_name == "auto" or not isinstance(recipe_name, str) or not recipe_name:
        raise ValueError("the H1 recipe is named explicitly (D7)")
    get_recipe(recipe_name)
    return recipe_name, None, None


def media_dependencies():
    """api_run.render_gif needs matplotlib and Pillow. A missing one would end the run ERROR *after* check metrics
    exist (final under the retry rule), so it is a preflight refusal instead."""
    import importlib.util
    missing = [name for name in ("matplotlib", "PIL") if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError(f"GIF dependencies missing ({', '.join(missing)}); run with "
                           "`uv run ... --with matplotlib --with pillow` before taking the H1 lock")


def run(card_path, out, *, recipe_name=None, recipe_json=None, lock_dir=LOCK_DIR, log_path=LOG_PATH,
        records_path=RECORDS, manifest_dir=DECL, rescore=None, v3_lock=V3_LOCK, v4_lock=V4_LOCK):
    """The single H1 attempt. Returns the cell dict; raises LockRefused / ValueError before any lock write.
    v4 order: lock inspection (v4 lock, then the v3 lock) -> card admission -> recipe (named, never a JSON recipe)
    -> card bound by the step-C manifest -> verified SELECTED record for this recipe -> media / output preflight ->
    lock write -> construction -> first update."""
    import torch
    torch.set_num_threads(1)
    lock_dir = Path(lock_dir)
    decision = lock_decision(read_lock(lock_dir))                 # 1. refuse before anything else
    if v3_lock is not None and Path(v3_lock).exists():
        raise LockRefused(f"a v3 H1 lock exists at {v3_lock}: H1 is run-once across policies (owner adjudication)")
    if v4_lock is not None and Path(v4_lock).exists():
        raise LockRefused(f"a v4 H1 lock exists at {v4_lock}: H1 is run-once across policies (owner adjudication)")
    import h1_host
    import line3_law  # noqa: F401  (bound into v3_source before the run)
    import exact_eval  # noqa: F401
    if type(h1_host.Line3Fixture.__dict__.get("exact_scorer")) is not staticmethod or \
            h1_host.Line3Fixture.exact_scorer is not h1_host.score_line3_table:
        raise ValueError("Line3Fixture.exact_scorer is not the provenance-guarded H1 scorer")
    card, card_cross = _load_card(card_path)                       # 2. preflight (nothing written)
    if recipe_json is not None:
        raise ValueError("v4: H1 runs the SELECTED preset by name (--recipe); a JSON recipe is not a selection")
    name, recipe, recipe_json_sha = _resolve_recipe(recipe_name, recipe_json)
    try:
        card_sha, _ = common.require_bound_file(card_path, manifest_dir, MANIFEST_SCHEMA)
    except common.ManifestError as error:
        raise ValueError(f"H1 card not bound by the step-C manifest (gap 2): {error}") from None
    selection = verify_selection(name, records_path, manifest_dir, rescore)   # gap 5: before the lock
    declared_sha = h1_host.check_declared_law()
    media_dependencies()
    out = Path(out)
    if out.exists():
        raise FileExistsError(f"{out} exists; an H1 attempt needs a fresh output directory")
    case = h1_host.line3_case()
    inputs = {"identity": common.ID_H1, "case_sha256": common.json_sha256(case), "law_sha256": case["law_sha256"],
              "declared_law_sha256": declared_sha, "card_sha256": common.sha256_file(card_path),
              "card_json_sha256": common.json_sha256(card), "recipe_name": name,
              "recipe_json_sha256": recipe_json_sha, "seed": case["protocol_seed"], "device": "cpu",
              "steps": case["default_steps"], "master_commit": common.MASTER_COMMIT,
              "v3_source_sha256": v3_source_sha256(), "master_source_sha256": master_source_sha256(),
              "master_commit_full": common.MASTER_COMMIT_FULL, "selection": selection,
              "card_manifest_sha256": selection["manifest_sha256"], "card_bound_sha256": card_sha}
    log = h1_host.JsonlLog(log_path)
    attempt = acquire_lock(lock_dir, decision, inputs, out)        # 3. lock before construction / first update
    log({"event": "lock", "attempt": attempt, "action": decision["action"], "lock": str(lock_path(lock_dir)),
         "inputs": inputs})
    checks = {"count": 0, "last": None}

    def on_check(step, record):
        checks["count"] += 1
        checks["last"] = step
        update_attempt(lock_dir, attempt, checks_recorded=checks["count"], metric_produced=True, last_step=step)

    status, receipt, cell = "ERROR", None, None
    try:
        out.mkdir(parents=True, exist_ok=False)
        header = {"card_sha256": inputs["card_sha256"], "card_cross_check": card_cross,
                  "declared_law_sha256": declared_sha, "attempt": attempt,
                  "sampling_law": case["sampling"]}
        receipt = h1_host.exact_run(
            case, out / "host", build=lambda: h1_host.build_line3(case, device="cpu", seed=case["protocol_seed"],
                                                                 recipe_name=name, recipe=recipe, card=card),
            steps=case["default_steps"], seed=case["protocol_seed"], device="cpu", blocked_errors=(),
            on_check=on_check, log=log, exact_dir=out, exact_header=header,
            v3_paths=V3_BOUND_SOURCES)
        status = receipt["status"]
        cell = write_cell(out, case, receipt, inputs, attempt, lock_dir)
        status = cell["status"]
        return cell
    finally:
        observed = max(len(receipt["observations"]) if receipt is not None else 0, checks["count"])
        diverged_step = (cell or {}).get("diverged_step") if status == "DIVERGED" else None
        update_attempt(lock_dir, attempt, status=status, ended_utc=_utc(), checks_recorded=observed,
                       metric_produced=observed > 0 or status == "DIVERGED", diverged_step=diverged_step,
                       receipt_sha256=(common.sha256_file(out / "host" / "receipt.json")
                                       if (out / "host" / "receipt.json").exists() else None),
                       cell_sha256=common.sha256_file(out / "cell.json") if (out / "cell.json").exists() else None,
                       failed_bounds_head=(receipt or {}).get("failed_bounds", [None])[:3])
        log({"event": "attempt_end", "attempt": attempt, "status": status, "checks_recorded": observed})


def diverged_evidence(out, receipt):
    """Amendment B-0: (step S, reason) if the attempt diverged, else None. Needs an ERROR receipt stopped at S by
    ServedOutputDiverged and an exact document whose LAST record is the non-finite table at S (pins verified,
    membership null, table sha and non-finiteness re-checked from exact-tables.npz) with earlier records == the
    receipt's observations."""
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


def write_cell(out, case, receipt, inputs, attempt, lock_dir):
    out = Path(out)
    tap = {name: common.sha256_file(out / name) for name in ("exact-tap.json", "exact-tables.npz")
           if (out / name).exists()}
    status = receipt["status"]
    label = None
    diverged = diverged_evidence(out, receipt)
    if status == "COMPLETE":
        label = case["label_on_pass"] if receipt["verdict"] == "PASS" else case["label_on_fail"]
    elif diverged is not None:
        status, label = "DIVERGED", f"{case['label_on_fail']} (diverged)"
    sources = sorted({obs.get("exact", {}).get("served_source") for obs in receipt["observations"]} - {None})
    verdict = receipt["verdict"] if status == "COMPLETE" else "FAIL" if status == "DIVERGED" else status
    cell = {"schema": "v4-h1-cell-v1", "identity": common.ID_H1, "cohort": "atoms", "status": status,
            "verdict": verdict, "label": label,
            "diverged_step": diverged[0] if diverged else None, "reason": diverged[1] if diverged else None,
            "fail_kind": "diverged_nonfinite" if diverged else None,
            "sustained_metric_passed": receipt.get("sustained_metric_passed"),
            "default_protocol_complete": receipt.get("default_protocol_complete"),
            "completed_updates": receipt.get("completed_updates"),
            "failed_bounds": receipt.get("failed_bounds", [])[:10] if status == "COMPLETE" else
            receipt.get("failed_bounds", [])[:3],
            "receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(out / "host" / "receipt.json"),
            "recipe_name": inputs["recipe_name"], "recipe_json_sha256": inputs["recipe_json_sha256"],
            "resolved_recipe": receipt.get("recipe"),
            "resolved_recipe_sha256": common.json_sha256(receipt["recipe"]) if receipt.get("recipe") else None,
            "observed_served_sources": sources, "sampling_law": case["sampling"], "tap_files_sha256": tap,
            "inputs": inputs, "attempt": attempt, "lock": str(lock_path(lock_dir)),
            "seed": case["protocol_seed"], "default_steps": case["default_steps"],
            "runner": {"source_sha256": common.sha256_file(Path(__file__))},
            "master_commit": common.MASTER_COMMIT, "scope": case["scope"]}
    cell["schema"] = "v5-h1-cell-v1"  # v5
    labels_v5 = json.dumps((inputs.get("selection") or {}).get("selected_labels"), sort_keys=True)  # v5
    cell["v5_wording"] = (f"{PASS_WORDING_V5}; labels: {labels_v5}"  # v5
                          if status == "COMPLETE" and receipt["verdict"] == "PASS" else None)  # v5
    cell["v5_scope"] = ("card master blocks are the v4 / pre-H1 declarations (38ce16c39); executed commit "  # v5
                        f"{common.MASTER_COMMIT_FULL}")  # v5
    if status == "BLOCKED":   # amendment B-1 (symmetry with the ring8 runner; H1 is never a selection identity)
        cell.update(blocked_failures=receipt.get("blocked_failures"),
                    blocked_pin_classes=receipt.get("blocked_pin_classes"))
    common.write_json(out / "cell.json", cell)
    return cell


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", type=Path, default=DECL / f"{common.ID_H1}.json",
                        help="frozen admitted api-line3-shapes-exact card (bound by the step-C manifest)")
    parser.add_argument("--recipe", required=True, help="the SELECTED preset name (explicit; 'auto' refused)")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        cell = run(args.card, args.out, recipe_name=args.recipe, rescore=default_rescore())
    except (LockRefused, SelectionRefused) as error:
        print(json.dumps({"event": "refused", "reason": str(error)}), flush=True)
        return 3
    print(json.dumps({"event": "done", "status": cell["status"], "verdict": cell["verdict"], "label": cell["label"]}),
          flush=True)
    return 0 if cell["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Cell runner for the pre-registered pre-H1 identity `api-line1d-preh1-exact` (v5; placement/preh1/DESIGN.md s.4).

Runs ONE explicitly named recipe at seed 0, full budget, on the pre-H1 host (lib/preh1_host.py) through
h1_host.exact_run (the H1 loop, unchanged) and writes <out>/cell.json.

    python -B run/run_preh1.py --card preh1/api-line1d-preh1-exact.json --recipe NAME --out DIR
    tail -f v5/logs/run_preh1__NAME.log            # one JSON line per event

Refuses before anything is created when: the card bytes are not the entry of the bound pre-H1 step-C manifest
(preh1/manifest.json, schema competent-baseline-v5-preh1-manifest-v1); the card is not ADMITTED or its gates, code or
draw bindings differ (preh1_host.validate_card); the recipe is 'auto', unknown or not in the bound v5 frozen candidate
set (declarations/step-B/candidates.json under the v5 step-B manifest; before v5 step B this refuses every recipe);
a prefix (--steps) is requested on the real fixture; the output dir is not empty; matplotlib/Pillow are missing; the
pre-H1 freeze chain is broken (preh1_host.freeze_chain: every step-B file and bound_code sha, e.g. common.py,
h1_host.py, gap_v3.py, served_pins.py, capacity.py, preh1_draw/preh1_redraw, and every step-C file sha; checked last,
immediately before the ledger line).

Ledger: one line is appended to logs/preh1-observations.jsonl BEFORE construction (an aborted run still counts as an
observation of the identity). It never reads or writes confirmation/ and does not import run_h1: media_dependencies and
diverged_evidence are verbatim copies of v4/run/run_h1.py's, so later H1-runner edits cannot change this runner.
Every log event carries host_class and synthetic (true for any test fixture class), so synthetic plumbing lines are
never read as observations of the declared law. DIVERGED (amendment B-0) is a numerical FAIL. Exit 1 only for ERROR.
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
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

common.ensure_master_on_path()

CELL_SCHEMA = "v5-preh1-cell-v1"
MANIFEST_DIR = common.PREH1_DIR                       # pre-H1 step-C manifest (frozen card)
CANDIDATES_DIR = common.STEP_B_DIR                    # v5 step-B manifest (frozen candidate set)
BOUND_SOURCES = ("run/run_preh1.py", "lib/common.py", "lib/h1_host.py", "lib/preh1_host.py", "lib/preh1_law.py",
                 "lib/line3_law.py", "lib/exact_eval.py", "lib/gap_v3.py", "lib/served_pins.py")
HOST_CLASS = "preh1_host.PreH1Fixture"


class PreH1RunRefused(ValueError):
    """A pre-H1 run refused before anything was created (never a numerical result)."""


def _utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def media_dependencies():
    """api_run.render_gif needs matplotlib and Pillow. A missing one would end the run ERROR *after* check metrics
    exist (final under the retry rule), so it is a preflight refusal instead."""
    import importlib.util
    missing = [name for name in ("matplotlib", "PIL") if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError(f"GIF dependencies missing ({', '.join(missing)}); run with "
                           "`uv run ... --with matplotlib --with pillow` before taking the H1 lock")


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


def load_card(card_path, manifest_dir=MANIFEST_DIR, law=None):
    """(card, file sha, manifest sha): the frozen ADMITTED pre-H1 card whose bytes the bound step-C manifest records
    (``law``: the fixture's law for validate_card; default the declared law)."""
    import preh1_host
    card_path = Path(card_path)
    file_sha, man_sha = common.require_bound_file(card_path, manifest_dir, common.PREH1_MANIFEST_SCHEMA)
    man, _ = common.bound_manifest(manifest_dir, common.PREH1_MANIFEST_SCHEMA)
    if man.get("step") != "C":
        raise common.ManifestError(f"{manifest_dir}: the pre-H1 card manifest is step {man.get('step')!r}, not 'C'")
    card = json.loads(card_path.read_text())
    preh1_host.validate_card(card, law)
    return card, file_sha, man_sha


def frozen_candidates(candidates_dir=CANDIDATES_DIR):
    """(names, file sha, manifest sha) of the bound v5 frozen candidate set; raises ManifestError before v5 step B."""
    path = Path(candidates_dir) / "candidates.json"
    sha, man_sha = common.require_bound_file(path, candidates_dir, common.MANIFEST_SCHEMA)
    names = json.loads(path.read_text()).get("candidates")
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        raise common.ManifestError(f"{path}: no candidate list")
    return names, sha, man_sha


def append_ledger(ledger, entry):
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger, "a") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return entry


def run(card_path, out, recipe_name, *, steps=None, log_name=None, manifest_dir=MANIFEST_DIR,
        candidates_dir=CANDIDATES_DIR, ledger=None, fixture_class=None):
    """One pre-H1 cell. ``steps``, ``fixture_class``, ``manifest_dir``, ``candidates_dir`` and ``ledger`` exist for
    synthetic plumbing tests only: the CLI never sets them, a prefix is refused on the real fixture, a synthetic run
    may not write the real ledger, and the scorer marks any cell whose host_class is not preh1_host.PreH1Fixture
    INVALID."""
    import torch
    torch.set_num_threads(1)
    import h1_host
    import preh1_host
    fixture_class = fixture_class or preh1_host.PreH1Fixture
    real = fixture_class is preh1_host.PreH1Fixture
    ledger = Path(ledger or common.PREH1_LEDGER)
    if real and (type(preh1_host.PreH1Fixture.__dict__.get("exact_scorer")) is not staticmethod
                 or preh1_host.PreH1Fixture.exact_scorer is not preh1_host.score_preh1_table):
        raise PreH1RunRefused("PreH1Fixture.exact_scorer is not the provenance-guarded pre-H1 scorer")
    if not real and ledger.resolve() == common.PREH1_LEDGER.resolve():
        raise PreH1RunRefused("a synthetic fixture never writes the real pre-H1 observation ledger")
    if real and ledger.resolve() != common.PREH1_LEDGER.resolve():
        raise PreH1RunRefused("the real pre-H1 fixture records every run in the real observation ledger")
    if recipe_name in (None, "", "auto"):
        raise PreH1RunRefused("the pre-H1 recipe is named explicitly ('auto' refused)")
    from particlegan import get_recipe
    get_recipe(recipe_name)
    card, card_sha, man_sha = load_card(card_path, manifest_dir, fixture_class.law)
    names, cand_sha, cand_man_sha = frozen_candidates(candidates_dir)
    if recipe_name not in names:
        raise PreH1RunRefused(f"recipe {recipe_name!r} is not in the bound v5 frozen candidate set")
    media_dependencies()
    case = preh1_host.preh1_case(fixture_class.law)
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} exists and is not empty (no overwrite of evidence)")
    steps = case["default_steps"] if steps is None else int(steps)
    if not 1 <= steps <= case["default_steps"]:
        raise ValueError(f"steps must be in [1, {case['default_steps']}]")
    prefix = steps < case["default_steps"]
    if prefix and real:
        raise PreH1RunRefused("a prefix is never run on the real pre-H1 fixture (synthetic test fixtures only)")
    try:      # the code and files behind the frozen card still hold (review: re-hash the whole chain, not the card's)
        _, chain_c_sha, step_b_sha = preh1_host.freeze_chain(manifest_dir)
    except common.ManifestError as error:
        raise PreH1RunRefused(f"pre-H1 freeze chain broken: {error}") from error
    if chain_c_sha != man_sha:
        raise PreH1RunRefused("the card's step-C manifest is not the freeze chain's")
    started = time.time()
    host_class = f"{fixture_class.__module__}.{fixture_class.__qualname__}"
    entry = append_ledger(ledger, {
        "utc": _utc(), "event": "run_start", "identity": common.ID_PREH1, "recipe": recipe_name,
        "out": str(out.resolve()), "card_sha256": card_sha, "manifest_sha256": man_sha,
        "step_b_manifest_sha256": step_b_sha, "candidates_sha256": cand_sha,
        "candidates_manifest_sha256": cand_man_sha, "pid": os.getpid(), "host_class": host_class, "steps": steps})
    jsonl = h1_host.JsonlLog(common.V5 / "logs" / f"{log_name or f'run_preh1__{recipe_name}'}.log")
    marks = {"host_class": host_class, "synthetic": not real}

    def log(event):           # every line, including exact_run's own events, says whether the host is synthetic
        jsonl({**event, **marks})
    log({"event": "cell_start", "identity": common.ID_PREH1, "recipe": recipe_name, "out": str(out), "steps": steps,
         "prefix": prefix, "checkout": common.MASTER_COMMIT_FULL, "ledger": str(ledger)})
    out.mkdir(parents=True, exist_ok=True)
    header = {"card_sha256": card_sha, "card_json_sha256": common.json_sha256(card), "manifest_sha256": man_sha,
              "law_sha256": case["law_sha256"], "sampling_law": case["sampling"], "host_class": HOST_CLASS}
    receipt = h1_host.exact_run(
        case, out / "host", build=lambda: preh1_host.build_preh1(case, device="cpu", seed=case["protocol_seed"],
                                                                 recipe_name=recipe_name, card=card,
                                                                 fixture_class=fixture_class),
        steps=steps, seed=case["protocol_seed"], device="cpu", log=log, exact_dir=out, exact_header=header,
        v3_paths=BOUND_SOURCES)
    cell = write_cell(out, case, receipt, recipe_name, card_path, card_sha, card, man_sha, prefix, started,
                      fixture_class, entry, cand_sha, step_b_sha)
    log({"event": "cell_done", "status": cell["status"], "verdict": cell["verdict"],
         "completed_updates": cell["completed_updates"], "cell": str(out / "cell.json")})
    return cell


def write_cell(out, case, receipt, recipe_name, card_path, card_sha, card, man_sha, prefix, started, fixture_class,
               ledger_entry, candidates_sha, step_b_sha):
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
    cell = {"schema": CELL_SCHEMA, "identity": common.ID_PREH1, "cohort": "atoms", "status": status,
            "verdict": verdict, "execution_status": receipt["status"], "prefix": prefix,
            "diverged_step": diverged[0] if diverged else None, "fail_kind": "diverged_nonfinite" if diverged else None,
            "reason": diverged[1] if diverged else (None if status == "COMPLETE" else
                                                    (receipt.get("failed_bounds") or [None])[0]),
            "seed": case["protocol_seed"], "steps": receipt["protocol"]["updates"],
            "default_steps": case["default_steps"], "completed_updates": receipt.get("completed_updates"),
            "observation_steps": [o["step"] for o in receipt.get("observations", [])],
            "failed_bounds": receipt.get("failed_bounds", [])[:10],
            "receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(out / "host" / "receipt.json"),
            "tap_files_sha256": tap, "recipe_requested": recipe_name, "recipe_name": recipe_name,
            "resolved_recipe": receipt.get("recipe"),
            "resolved_recipe_sha256": common.json_sha256(receipt["recipe"]) if receipt.get("recipe") else None,
            "card": {"path": str(Path(card_path).resolve()), "file_sha256": card_sha,
                     "json_sha256": common.json_sha256(card)},
            "manifest_sha256": man_sha, "step_b_manifest_sha256": step_b_sha, "candidates_sha256": candidates_sha,
            "law_sha256": case["law_sha256"],
            "law_object_sha256": fixture_class.law.sha256(),
            "draw": {"result_file_sha256": draw.get("result_file_sha256"), "result_sha256": draw.get("result_sha256"),
                     "rule_receipt_sha256": draw.get("rule_receipt_sha256")},
            "host_class": f"{fixture_class.__module__}.{fixture_class.__qualname__}",
            "runner": {"source_sha256": common.sha256_file(__file__),
                       "common_sha256": common.sha256_file(common.V5 / "lib" / "common.py")},
            "ledger_entry": ledger_entry,
            "master_commit": common.MASTER_COMMIT, "checkout_commit": common.MASTER_COMMIT_FULL,
            "scored": False, "started": started, "finished": time.time()}
    if receipt["status"] == "BLOCKED" or status == "BLOCKED":
        cell.update(blocked_failures=receipt.get("blocked_failures"),
                    blocked_pin_classes=receipt.get("blocked_pin_classes"))
    common.write_json(out / "cell.json", cell)
    return cell


def cell_provenance(cell, card, *, ledger=None, step_b_utc, preh1_dir=None):
    """('VALID', '') or ('INVALID', reason) for the v5 scorer (DESIGN s.4): a pre-H1 cell counts only if its host
    class is preh1_host.PreH1Fixture, its runner sha equals the card's, its card json sha is the frozen card's, the
    pre-H1 freeze chain (``preh1_dir``, default common.PREH1_DIR) still holds and is the one the cell recorded, and
    its ledger line exists in the ledger and is dated after v5 step B (``step_b_utc``, ISO 8601). Anything else is
    INVALID, never FAIL."""
    import preh1_host
    if cell.get("host_class") != HOST_CLASS:
        return "INVALID", f"host_class {cell.get('host_class')!r} is not {HOST_CLASS}"
    if (cell.get("runner") or {}).get("source_sha256") != (card.get("host") or {}).get("runner_sha256"):
        return "INVALID", "runner sha256 differs from the card's"
    if (cell.get("card") or {}).get("json_sha256") != common.json_sha256(card):
        return "INVALID", "cell card is not the frozen card"
    try:
        _, c_sha, b_sha = preh1_host.freeze_chain(preh1_dir)
    except common.ManifestError as error:
        return "INVALID", f"pre-H1 freeze chain broken: {error}"
    if (cell.get("manifest_sha256"), cell.get("step_b_manifest_sha256")) != (c_sha, b_sha):
        return "INVALID", "cell manifests are not the pre-H1 freeze chain's"
    entry = cell.get("ledger_entry") or {}
    lines = []
    path = Path(ledger or common.PREH1_LEDGER)
    if path.is_file():
        lines = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if entry not in lines:
        return "INVALID", "no matching line in the pre-H1 observation ledger"
    if not datetime.fromisoformat(entry["utc"]) > datetime.fromisoformat(step_b_utc):
        return "INVALID", "ledger line is not later than v5 step B"
    return "VALID", ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", required=True, type=Path, help="frozen admitted api-line1d-preh1-exact card")
    parser.add_argument("--recipe", required=True, help="registered recipe of the bound v5 frozen candidate set")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--log", default=None, help="log name under v5/logs/ (default run_preh1__<recipe>)")
    args = parser.parse_args(argv)
    cell = run(args.card, args.out, args.recipe, log_name=args.log)
    print(json.dumps({"cell": str(args.out / "cell.json"), "status": cell["status"], "verdict": cell["verdict"]}),
          flush=True)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""ledger_v7 (SPEC-v7 §4 'Single use', §7 'Rerun', §8): one hash-chained run-once ledger per law, and the H lock.

Ledger (v6 ``preh2_chain`` JSONL: each line binds the previous line's sha256). Events:
  OPEN  {kind, law_sha256, allowed}   once, first line; allowed = recipes declared for this law (pre-H: surviving
                                      candidates + r4; H: [selected, r4])
  START {recipes, out}                pre-H: one recipe per line, one start each; H: ONE line listing selected + r4
                                      (out: {recipe: out dir})
  RERUN {recipe, decision, decision_sha256, decision_gen_time_unix, prior_status}   only after ERROR/INCOMPLETE with
                                      no terminal number (no cell.json + a runner run_start line = INCOMPLETE, E12
                                      replaced by E16); the decision is a TSA-stamped owner file, token before the
                                      attempt it permits
  CLOSE {reason}                      SELECTED | PHASE_DONE | H_NOT_RUN | BLOCKED
Retirement: the first START (an observation) or any CLOSE retires the law for every later recipe: it can never be
re-opened, extended or drawn again, and a law sha listed in R0 ``spent_laws`` or in any other v7 ledger cannot be
opened. ``H_NOT_RUN`` is a CLOSE that may be the first line (the owner declines before the draw) and blocks the draw.

H lock (control v): ``v7/confirmation/H-RUN-LOCK.json``, created O_EXCL once, listing the selected candidate and r4
together. Its chain binds the v6.1 H1 lock (must exist with its pinned bytes; H1 itself is spent) and refuses if any
v7 lock exists or any other H1-RUN-LOCK* exists in v3-v6 confirmation dirs (ERRATA-v7 E1). selection.json must be the
selection bound (digest) by the timestamped SELECTION-RECEIPT. It needs an owner approval file whose sha256 is given,
whose ``.sha256`` sidecar binds it and its ``.tsr``, whose token verifies, and which names ``APPROVE H``, the recipe and
the ``selection.json`` sha256 as whole tokens. The H draw checks the same approval before any beacon fetch.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import commit_v7 as CM
import v7_layout as L

C, TSA = L.C, L.TSA
Refused = L.Refused
RERUN_FROM = ("ERROR", "INCOMPLETE")
CLOSE_REASONS = ("SELECTED", "PHASE_DONE", "H_NOT_RUN", "BLOCKED")
APPROVE_H = "APPROVE H"
RERUN_TOKEN = "RERUN"
LOCK_NAME = "H-RUN-LOCK.json"
LOCK_SCHEMA = "v7-h-run-lock-v1"
V61_H1_LOCK = L.V61 / "confirmation" / "H1-RUN-LOCK.json"
V61_H1_LOCK_SHA256 = "901e3071d3d74372ffd0a23a870687e3059749ecb5d1046761797b9a5614074a"
OTHER_H1_LOCK_DIRS = tuple(L.O / d / "confirmation" for d in ("v6", "v5", "v4", "v3"))


def state(path):
    try:
        rows = C.entries(path)
    except C.ChainError as e:
        raise Refused(f"ledger chain broken: {e}") from None
    st = dict(opened=False, law_sha256=None, kind=None, allowed=[], starts=[], reruns=[], closed=None, lines=len(rows))
    for r in rows:
        ev = r.get("event")
        if ev == "OPEN":
            st.update(opened=True, law_sha256=r["law_sha256"], kind=r["kind"], allowed=r["allowed"])
        elif ev == "START":
            st["starts"].append(r)
        elif ev == "RERUN":
            st["reruns"].append(r)
        elif ev == "CLOSE":
            st["closed"], st["close"] = r["reason"], r
            if r.get("law_sha256") and not st["law_sha256"]:
                st["law_sha256"] = r["law_sha256"]
    st["retired"] = bool(st["starts"] or st["closed"])
    return st


def laws_in(ledgers):
    """Every law sha recorded in the given ledgers (opened, started or closed): a law appears in one ledger only."""
    return {state(p)["law_sha256"] for p in ledgers if Path(p).exists() and state(p)["law_sha256"]}


def _single_use(path, law_sha256, other_ledgers, spent):
    if law_sha256 in set(spent):
        raise Refused(f"law {law_sha256[:12]} is in R0 spent_laws")
    if law_sha256 in laws_in([p for p in other_ledgers if Path(p) != Path(path)]):
        raise Refused(f"law {law_sha256[:12]} appears in another v7 ledger (single use)")


def require_drawable(path):
    """A law may be drawn only into an empty ledger (no re-draw; H_NOT_RUN blocks the H draw)."""
    s = state(path)
    if s["closed"]:
        raise Refused(f"{Path(path).name}: closed ({s['closed']}); no draw")
    if s["lines"]:
        raise Refused(f"{Path(path).name}: a law already exists for this ledger (no re-draw)")


def open_law(path, kind, law_sha256, allowed, *, other_ledgers=(), spent=()):
    s = state(path)
    if s["lines"]:
        raise Refused(f"{Path(path).name}: already opened or closed; a law is opened once")
    if not CM._hex(law_sha256):
        raise Refused("a law is opened by its hex sha256")
    _single_use(path, law_sha256, other_ledgers, spent)
    if kind == "H" and len(allowed) != 2:
        raise Refused("H allows exactly [selected candidate, r4]")
    if len(set(allowed)) != len(allowed) or not allowed:
        raise Refused("allowed recipes must be a non-empty unique list")
    return C.append_jsonl(path, dict(event="OPEN", kind=kind, law_sha256=law_sha256, allowed=list(allowed),
                                     utc=L.utc()))[0]


def start(path, recipes, *, out, other_ledgers=(), spent=()):
    """Record an observation start before the runner (or its command builder) touches the law. Control (vi): a retired
    law refuses any recipe that is not declared; a declared recipe starts once; the law must still be single-use."""
    s = state(path)
    recipes = list(recipes)
    if not s["opened"]:
        raise Refused(f"{Path(path).name}: law not opened")
    _single_use(path, s["law_sha256"], other_ledgers, spent)
    if s["closed"]:
        raise Refused(f"{Path(path).name}: closed ({s['closed']}); the law is retired")
    if isinstance(out, dict) and sorted(out) != sorted(recipes):
        raise Refused("a START's out map must name exactly its recipes")
    extra = [r for r in recipes if r not in s["allowed"]]
    if extra:
        raise Refused(f"law retired for {extra}: only the declared recipes {s['allowed']} may observe it")
    done = {r for x in s["starts"] for r in x["recipes"]}
    if s["kind"] == "H":
        if s["starts"] or sorted(recipes) != sorted(s["allowed"]):
            raise Refused("H: one start listing the selected candidate and r4 together, once")
    elif len(recipes) != 1 or recipes[0] in done:
        raise Refused(f"pre-H: one start per recipe; {recipes} already started or not a single recipe")
    return C.append_jsonl(path, dict(event="START", recipes=recipes, out=out, utc=L.utc()))[0]


_missing_tokens = CM._missing_tokens
owner_file = CM.owner_file


def start_out(start_line, recipe):
    """The out dir a START line declares for ``recipe`` (H: per-recipe map)."""
    o = start_line.get("out")
    return o.get(recipe) if isinstance(o, dict) else o


def attempt_outs(st, recipe):
    """Fix pass 4 item 4: the recipe's attempts from the law ledger: its START out, then each RERUN out, in order."""
    outs = [start_out(x, recipe) for x in st["starts"] if recipe in x["recipes"]]
    return outs + [x["out"] for x in st["reruns"] if x["recipe"] == recipe]


def launched(cell_dir, run_ledgers):
    """True if any of ``run_ledgers`` (a path or a list: the runner's ledger, the queue's ledger) has a ``run_start``
    line for ``cell_dir`` (fix pass 6 item 1: the queue appends one immediately before each subprocess)."""
    if run_ledgers is None or isinstance(run_ledgers, (str, Path)):
        run_ledgers = [run_ledgers] if run_ledgers else []
    d = Path(cell_dir)
    if d.name == "cell.json":
        d = d.parent
    for rl in run_ledgers:
        try:
            lines = C.entries(rl) if Path(rl).is_file() else []
        except C.ChainError as e:
            raise Refused(f"run ledger chain broken: {e}") from None
        if any(x.get("event") == "run_start" and d.resolve() in
               {(L.O / str(x.get("out"))).resolve(), Path(str(x.get("out_abs") or "/nonexistent")).resolve()}
               for x in lines):
            return True
    return False


def prior_cell(cell_dir, run_ledger=None):
    """(status, terminal_written) of a prior attempt: from its cell.json (v7 cell contract: ``status``;
    ``terminal_passes`` / ``terminal_checks`` absent or null until a terminal number is written). No cell.json but a
    ``run_start`` line for that out dir in the runner's run ledger = INCOMPLETE with no terminal number (the runner
    started and never wrote a cell: v6 rerun_refusal's rule; ERRATA-v7 E16)."""
    d = Path(cell_dir)
    if d.name == "cell.json":
        d = d.parent
    p = d / "cell.json"
    if p.is_file():
        c = json.loads(p.read_text())
        return c.get("status"), c.get("terminal_passes") is not None or bool(c.get("terminal_checks"))
    if launched(d, run_ledger):
        return "INCOMPLETE", False
    raise Refused(f"{d.name}: no cell.json and no runner run_start line (nothing to rerun from)")


def rerun(path, recipe, *, prior_dir, decision, decision_sha256, out, run_ledger=None, cafile=L.TSA_CA, now=None):
    """SPEC §7 (fix pass 4): a rerun needs a TSA-stamped owner decision file (sha bound; sidecar + token; token
    strictly before this attempt; naming RERUN, the recipe and the law sha as whole tokens) and only after
    ERROR/INCOMPLETE with no terminal number written (prior_cell: cell.json, or a run_start line without a cell).
    Consistency of the consumed prefix is checked at scoring (score_cells_v7.rerun_problems)."""
    s = state(path)
    if s["closed"]:
        raise Refused("law closed; no rerun")
    if recipe not in {r for x in s["starts"] for r in x["recipes"]}:
        raise Refused(f"{recipe} never started; a rerun needs a prior start")
    prior_status, terminal_written = prior_cell(prior_dir, run_ledger)
    if prior_status not in RERUN_FROM or terminal_written:
        raise Refused(f"rerun only after {RERUN_FROM} with no terminal number written (got {prior_status}, "
                      f"terminal_written={terminal_written})")
    snap = owner_file(decision, decision_sha256, (RERUN_TOKEN, recipe, s["law_sha256"]), cafile=cafile,
                      before=time.time() if now is None else now)
    if any(r["decision_sha256"] == decision_sha256 for r in s["reruns"]):
        raise Refused("this owner decision was already used for a rerun")
    return C.append_jsonl(path, dict(event="RERUN", recipe=recipe, prior_status=prior_status, decision=snap["name"],
                                     decision_sha256=decision_sha256, decision_tsr_sha256=snap["tsr_sha256"],
                                     decision_gen_time_unix=snap["gen_time_unix"], out=out, utc=L.utc()))[0]


def close(path, reason, *, law_sha256=None, decision=None):
    """CLOSE retires the law. H_NOT_RUN (E21) needs the owner decision snapshot (path, sha256, tsr_sha256,
    gen_time_unix; recorded and re-verified by records_v7.ledger_facts), is decided before any H draw (no law) and is
    refused after an H START."""
    if reason not in CLOSE_REASONS:
        raise Refused(f"close reason {reason!r} not in {CLOSE_REASONS}")
    s = state(path)
    if s["closed"]:
        raise Refused(f"already closed ({s['closed']})")
    if reason != "H_NOT_RUN" and not s["opened"]:
        raise Refused("only H_NOT_RUN may close an unopened ledger")
    if reason == "H_NOT_RUN" and s["starts"]:
        raise Refused("H_NOT_RUN after an H START")
    if reason == "H_NOT_RUN" and not all((decision or {}).get(k) for k in ("path", "sha256", "tsr_sha256")):
        raise Refused("H_NOT_RUN needs the owner decision snapshot (path, sha256, tsr_sha256)")
    law = s["law_sha256"] or law_sha256
    if law_sha256 and s["law_sha256"] and law_sha256 != s["law_sha256"]:
        raise Refused("CLOSE names a different law than the ledger")
    row = dict(event="CLOSE", reason=reason, law_sha256=law, utc=L.utc())
    if decision:
        row["decision"] = {k: decision.get(k) for k in ("path", "sha256", "tsr_sha256", "gen_time_unix")}
    return C.append_jsonl(path, row)[0]


# ---------------------------------------------------------------- H lock
def lock_problems(lock_dir, *, v61_lock=V61_H1_LOCK, v61_sha=V61_H1_LOCK_SHA256, other_dirs=OTHER_H1_LOCK_DIRS):
    out = []
    if not Path(v61_lock).is_file() or L.sha256_file(v61_lock) != v61_sha:
        out.append("the v6.1 H1 lock is missing or not its pinned bytes (chain predecessor)")
    if Path(lock_dir).is_dir() and any(Path(lock_dir).glob("H-RUN-LOCK*")):
        out.append("a v7 H lock exists (H runs once)")
    for d in other_dirs:
        if Path(d).is_dir() and any(Path(d).glob("H1-RUN-LOCK*")):
            out.append(f"an H1 lock exists in {Path(d).parent.name}/confirmation (outside the recorded v6.1 chain)")
    return out


def check_selection_json(selection_json, selection_receipt, *, cafile=L.TSA_CA):
    """selection.json must be the selection the timestamped SELECTION-RECEIPT binds (digest), with SELECTED_PRE_H."""
    if selection_json is None or not Path(selection_json).is_file():
        raise Refused("selection.json missing")
    rdoc, _ = L.read_receipt(selection_receipt, CM.SCHEMA_SEL)
    CM.token_time(selection_receipt, cafile=cafile, schema=CM.SCHEMA_SEL)
    sel = json.loads(Path(selection_json).read_text())
    if L.json_sha256(sel) != rdoc["selection_digest"]:
        raise Refused("selection.json is not the selection bound by the timestamped selection receipt")
    if sel.get("status") != "SELECTED_PRE_H" or rdoc["selection"]["status"] != "SELECTED_PRE_H":
        raise Refused(f"selection status {sel.get('status')}: no H")
    return sel


def acquire_h_lock(lock_dir, *, selected, r4, selection_json, selection_receipt, approval, approval_sha256,
                   cafile=L.TSA_CA, before=None, v61_lock=V61_H1_LOCK, v61_sha=V61_H1_LOCK_SHA256, other_dirs=OTHER_H1_LOCK_DIRS):
    bad = lock_problems(lock_dir, v61_lock=v61_lock, v61_sha=v61_sha, other_dirs=other_dirs)
    if bad:
        raise Refused("; ".join(bad))
    sel = check_selection_json(selection_json, selection_receipt, cafile=cafile)
    if sel.get("selected") != selected:
        raise Refused(f"selection.json does not select {selected}")
    sel_sha = L.sha256_file(selection_json)
    appr = owner_file(approval, approval_sha256, (APPROVE_H, selected, sel_sha), cafile=cafile, before=before)
    doc = dict(schema=LOCK_SCHEMA, recipes=[selected, r4], created_utc=L.utc(), pid=os.getpid(),
               chain=dict(v61_h1_lock_sha256=v61_sha, selection_json_sha256=sel_sha, owner_approval=appr),
               rule="H runs once: one lock listing the selected candidate and r4 together; no retry without a new "
                    "owner decision and rule version")
    lock_dir = Path(lock_dir)
    try:     # E28: temp file + fsync + os.link (exclusive): a kill never leaves an empty or torn lock
        L.atomic_write(lock_dir / LOCK_NAME, L.canonical(doc) + "\n", exclusive=True)
    except FileExistsError:
        raise Refused("a v7 H lock exists (H runs once)") from None
    os.chmod(lock_dir / LOCK_NAME, 0o444)
    return doc


class TornLock(Refused):
    """An H lock file that cannot be parsed (only a pre-E28 writer could leave one)."""


def resume_h_lock(lock_dir, *, selected, r4, selection_json, approval_sha256):
    """Fix pass 6 item 1: an H lock written by a queue that died before the H START is resumed (no second lock) only
    if it is this run's lock: the same recipes, selection.json sha and owner approval sha."""
    p = Path(lock_dir) / LOCK_NAME
    try:
        doc = json.loads(p.read_text())
    except (OSError, ValueError) as e:
        raise TornLock(f"H lock unreadable: {e}") from None
    ch = doc.get("chain") or {}
    if doc.get("schema") != LOCK_SCHEMA or doc.get("recipes") != [selected, r4] or \
            ch.get("selection_json_sha256") != L.sha256_file(selection_json) or \
            (ch.get("owner_approval") or {}).get("sha256") != approval_sha256:
        raise Refused("an H lock exists for another selection/approval (H runs once)")
    return doc

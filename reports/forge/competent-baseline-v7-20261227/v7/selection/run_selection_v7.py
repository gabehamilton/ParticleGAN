"""run_selection_v7 (PREREG-PLAN-v7 Q1, Q2, H): the queue for the anchors, floor, preH and H phases.

* Gates are checked before a phase starts and read no verdict: receipts, tokens, draw gates, commitment gates, ledgers,
  locks. The only verdict-derived inputs are the floor commit's survivors (pre-H) and the selection receipt (H), each
  written by the scorer and timestamped before the phase.
* Every gate re-checks R0's inputs, TSA trust anchor and environment (before any token), the manifest, R0 -> FC
  chain, the r4 pin, the R0 -> FC scope base, the stamped entry/stop rule, bound code (== manifest == R0 except R0's
  post-R0 allowlist), RECIPE.json/PREDICTIONS.json hashes and the census at the FC commit; holdout gates verify the
  accepted draw (verify_draw, the recorded attestation snapshot, reverify_draw) and the commitment gate per recipe.
* Only a named failure of the holdout object itself (verify_draw / reverify_draw, a bad card or freeze
  receipt: ``HoldoutFailure``) after an ACCEPTED draw writes ``v7/selection/ABANDONED-<kind>.json`` (published
  label; final non-confirmation; ERRATA-v7 E14 narrowed by E20/E26). Every other refusal is retryable.
* Every child's argv is built and validated before any ledger write (fix pass 6 item 1). Then the law is opened, the
  H lock taken (or resumed if it is this run's lock and no START exists), the START written (pre-H: one per recipe;
  H: one line for the selected candidate and r4 together), and a ``run_start`` line appended to
  ``v7/logs/queue-<kind>-runs.jsonl`` immediately before each subprocess (``run_end`` after). A START with no cell
  and no runner run_start (never launched, or the runner refused first) is relaunched under the same START; a
  START with a runner run_start but no cell is INCOMPLETE and needs an owner RERUN. A holdout cell without a START is
  refused. The law must be single-use (R0 spent_laws, other v7 ledgers).
* Children are argv lists (never a shell), stdout to ``v7/logs/selection/<phase>__<identity>__<recipe>.stdout``;
  every gate, start and finish is one JSON line in ``v7/logs/selection-queue.log`` (``tail -f``).
* Barrier (control iv): after each phase every file under v7/logs (incl. runner stdout) is grepped for holdout law
  files and law shas (law ledgers and the itests log excepted).
* Runner commands come from an injected ``job_cmd(phase, identity, recipe, out) -> argv``; ``main`` derives it from
  the phase (anchors/floor: floor; preH/H: holdout) and refuses a mismatched ``--runner``. The library default
  refuses (before any write).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness" / "lib"))
import v7_layout as L  # noqa: E402
import commit_v7 as CM  # noqa: E402
import draw_v7 as D  # noqa: E402
import ledger_v7 as LG  # noqa: E402
import recipe_v7 as RV  # noqa: E402
import stream_v7 as S  # noqa: E402

PHASES = ("anchors", "floor", "preH", "H")
ANCHORS = ((S.ID_R8A, "t4_nash_v3"), (S.ID_R8A, "minimal"), (S.ID_R8A, "unified_v20"), (S.ID_G1D, "t4_nash_v3"),
           (S.ID_G1D, "minimal"), (S.ID_G1D, "unified_v20"), (S.ID_R8A, "t4_nash_v3_placement"),
           (S.ID_G1D, "t4_nash_v3_placement"), (S.ID_PX, "t4_nash_v3_placement"))


_now = time.time


class HoldoutFailure(L.Refused):
    """A named failure of the holdout object itself (E26): verify_draw / reverify_draw, a bad card or
    freeze receipt. Only this writes ABANDONED; every other refusal stays retryable."""


OBJECT_PROBLEMS = ("draw reverify:", "freeze receipt", "card ", "draw law:", "host.case", "stream reference",
                   "the stream reference")


def no_runner(phase, identity, recipe, out):
    raise L.Refused(f"no runner bound for {phase}/{identity} (phase A ships none; BUILD-v7.md O2/O3)")


FLOOR_SCRIPT = Path(__file__).resolve().parents[1] / "harness" / "run" / "floor_v7.py"


interpreter = L.interpreter


def make_floor_job_cmd(python=None, script=FLOOR_SCRIPT, extra=()):
    """job_cmd for the anchors and floor phases: the v7 floor wrapper (BUILD-v7 O2). Holdout phases refuse here (their
    runner is wired by the holdout build)."""
    def job_cmd(phase, identity, recipe, out):
        if phase not in ("anchors", "floor"):
            raise L.Refused(f"floor_job_cmd runs anchors/floor only, not {phase}")
        return [*(python or interpreter()), str(script), "--identity", identity, "--recipe", recipe, "--out",
                str(out), *extra]
    return job_cmd


floor_job_cmd = make_floor_job_cmd()
HOLDOUT_SCRIPT = Path(__file__).resolve().parents[1] / "holdout" / "lib" / "holdout_v7.py"


def make_holdout_job_cmd(python=None, script=HOLDOUT_SCRIPT):
    """job_cmd for the preH and H phases: holdout_v7 run (DESIGN-O3 option B: the binding, then the v7 run_preh2
    copy with FIELD = FC). One holdout per process. Floor phases refuse here."""
    def job_cmd(phase, identity, recipe, out):
        if phase not in ("preH", "H"):
            raise L.Refused(f"holdout_job_cmd runs preH/H only, not {phase}")
        return [*(python or interpreter()), str(script), "run", "--kind", phase, "--recipe", recipe, "--out", str(out)]
    return job_cmd


holdout_job_cmd = make_holdout_job_cmd()


RECORDS_SCRIPT = Path(__file__).resolve().parents[1] / "harness" / "lib" / "records_v7.py"


def real_anchors(w, python=None):
    """The anchors verdict for the floor gate: records_v7.py anchors (verify_anchors_real: v6 fingerprint rule on the
    FC checkout) in a fresh process; unreadable output is INVALID."""
    p = _child([*(python or interpreter()), str(RECORDS_SCRIPT), "anchors", "--v7", str(w.v7), "--worktree",
                str(w.repo)], "anchors check")
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):     # E28 B: a crashed child is no verdict (the floor gate refuses; retryable)
        return dict(status="INVALID", reason=f"anchors check exit {p.returncode} (retryable): {p.stderr.strip()[-300:]}")


def _child(argv, what, timeout=1800):
    """A gate child; one that cannot start or times out is Transient (E28 B: retryable, never a label)."""
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise L.Transient(f"{what} could not run: {type(e).__name__}") from None


def real_holdout_check(w, kind, python=None):
    """The holdout admission check (holdout_v7.py check: freeze receipt verifies, card ADMITTED, card law == draw law,
    host.case == R0 stream contract, stream reference bound) in a fresh process bound to ``kind``; unreadable output
    is BLOCKED."""
    p = _child([*(python or interpreter()), str(HOLDOUT_SCRIPT), "check", "--kind", kind, "--v7", str(w.v7)],
               "holdout check")
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return dict(status="BLOCKED", problems=[f"holdout check exit {p.returncode}: {p.stderr.strip()[-300:]}"])


class World:
    """Paths of one v7 tree (the real one, or a tmp world in itests) and the FC checkout. ``anchors_fn(w)`` returns
    the anchors verdict the floor gate requires (default: real_anchors); ``holdout_check_fn(w, kind)`` the holdout
    admission check (default: real_holdout_check); ``draw_fns()`` the draw functions every holdout gate re-executes
    (default: draw_v7.real_draw_fns, incl. the pinned BLS verifier)."""

    def __init__(self, v7=L.V7, cafile=L.TSA_CA, repo=L.CHECKOUT, resolver=RV.resolve, code_fn=L.bound_code,
                 anchors_fn=real_anchors, holdout_check_fn=real_holdout_check, draw_fns=D.real_draw_fns,
                 inputs_root=L.O):
        v7 = Path(v7)
        self.v7, self.cafile, self.repo, self.resolver, self.code_fn = v7, cafile, Path(repo), resolver, code_fn
        self.anchors_fn, self.holdout_check_fn, self.draw_fns = anchors_fn, holdout_check_fn, draw_fns
        self.inputs_root = Path(inputs_root)
        self.pre2_draw = self.inputs_root / D.PRE2_KEY                # R0 inputs_sha256[PRE2_KEY]
        self.attest_dir = v7 / "owner" / "decisions"                  # TSA-stamped owner decision files (E14)
        self.entry_rule = v7 / "candidates" / "ENTRY-STOP-RULE.json"
        self.r0 = v7 / "rule" / "RULE-RECEIPT.json"
        self.fc = v7 / "commit" / "FIELD-COMMIT.json"
        self.cand_dir = v7 / "candidates"
        self.floor_commit = v7 / "commit" / "FLOOR-COMMIT.json"
        self.selection_receipt = v7 / "selection" / "SELECTION-RECEIPT.json"
        self.selection_json = v7 / "selection" / "selection.json"
        self.manifest = v7 / "declarations" / "manifest.json"
        self.runs, self.logs = v7 / "runs", v7 / "logs"
        self.holdout = {k: v7 / "holdout" / k / "draw" for k in ("preH", "H")}   # draw dir (= common.PREH2_DIR/draw)
        self.ledger = {k: self.logs / f"law-{k}-observations.jsonl" for k in ("preH", "H")}
        self.run_ledger = {k: self.logs / f"holdout-{k}-runs.jsonl" for k in ("preH", "H")}   # the runner's ledger
        self.queue_runs = {k: self.logs / f"queue-{k}-runs.jsonl" for k in ("preH", "H")}    # the queue's launches
        self.queue_runs_floor = self.logs / "queue-floor-runs.jsonl"                         # anchors + floor
        self.abandoned = {k: v7 / "selection" / f"ABANDONED-{k}.json" for k in ("preH", "H")}
        self.lock_dir = v7 / "confirmation"
        self.qlog = L.JLog(self.logs / "selection-queue.log", clean=self.redact)
        # E36 (fix pass 8 G): the holdout admission logs (appended by the bound admit_preh2 copy, before the law
        # opens) record the holdout object by design, like the law ledgers; exempt, never redacted after the fact
        self.not_scanned = {*self.ledger.values(), self.logs / "v7-itests.log",
                            *(self.logs / f"holdout-{k}-admission.log" for k in ("preH", "H"))}

    def lock(self):
        """E28 C: the exclusive queue lock (flock on v7/logs/.queue.lock) around every ledger decision; released
        before each child."""
        import contextlib
        import fcntl

        @contextlib.contextmanager
        def held():
            self.logs.mkdir(parents=True, exist_ok=True)
            with open(self.logs / ".queue.lock", "a") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                yield
        return held()

    def redact(self, v):
        """E28 G: refusal and log text never names a holdout file, directory or law sha (control iv)."""
        if isinstance(v, (list, tuple)):
            return [self.redact(x) for x in v]
        if not isinstance(v, str):
            return v
        for a, b in (("draw-result.json", "draw result"), ("holdout/preH/", "holdout[preH]:"),
                     ("holdout/H/", "holdout[H]:")):
            v = v.replace(a, b)
        try:
            laws = accepted_laws(self)
        except (OSError, ValueError):
            laws = set()
        for x in laws:
            if x:
                v = v.replace(str(x), "<law sha>")
        return v


def _accepted_draw(w, kind, r0doc, r0_sha):
    """The verified accepted draw of ``kind``: verify_draw with R* re-derived by commit_v7.draw_gate on the draw's
    RECORDED attestation snapshot (never a re-scan of the attestation directory), the floor commit the draw recorded
    is the current one, and draw_v7.reverify_draw (BLS re-verified, seed recomputed, draw re-executed, same law)."""
    p = w.holdout[kind] / "draw-result.json"
    doc, _ = L.read_receipt(p)
    if doc.get("status") != "ACCEPTED":
        raise L.Refused(f"{kind} draw {doc.get('status')}: BLOCKED (no re-draw)")
    g = CM.draw_gate(kind, r0=w.r0, fc=w.fc, r_star=(doc.get("gate") or {}).get("r_star", -1), floor=w.floor_commit,
                     sel=w.selection_receipt if kind == "H" else None, attest_dir=w.attest_dir, cafile=w.cafile,
                     recorded=doc.get("gate") or {})
    if kind == "preH" and (doc.get("gate") or {}).get("floor_commit_sha256") != g["floor_commit_sha256"]:
        raise L.Refused("the pre-H draw recorded another floor commit (a re-issued floor commit cannot re-anchor)")
    others = [q for k, q in w.ledger.items() if k != kind]
    preh_path = w.holdout["preH"] / "draw-result.json"
    preh_law = None
    if kind == "H":
        preh_law = (json.loads(preh_path.read_text()).get("result") or {}).get("law_sha256")
    bad = D.verify_draw(doc, kind=kind, r0_sha256=r0_sha, r_star=g["r_star"],
                        spent=set(r0doc["spent_laws"]) | LG.laws_in(others), preh_law=preh_law)
    if bad:
        raise HoldoutFailure(f"{kind} draw result fails verify_draw: {bad}")
    f = w.draw_fns()
    bad = D.reverify_draw(doc, kind=kind, r0doc=r0doc, pre2_draw=w.pre2_draw,
                          preh_draw=preh_path if kind == "H" else None, draw_fn=f["draw_fn"],
                          base_refs_fn=f["base_refs_fn"], mirror=f["mirror"], law_refs_fn=f["law_refs_fn"],
                          bls=f["bls"])
    if bad:
        raise HoldoutFailure(f"{kind} draw result fails reverify_draw: {bad}")
    return doc, g


def _holdout_admitted(w, kind):
    """Item 1 (fix pass 3): before any law is opened, the holdout must be ADMITTED and frozen (holdout_check_fn).
    E26, E74: a card that is NOT_ADMITTED is BLOCKED, never ABANDONED; otherwise only holdout-object problems (card, freeze receipt, draw reverify/law, host.case, stream
    reference) -> HoldoutFailure; a crashed/unreadable check child, a missing file or an environment problem stays
    retryable."""
    h = w.holdout_check_fn(w, kind)
    probs = [str(p) for p in (h.get("problems") or [])]
    w.qlog("holdout_check", phase=kind, status=h.get("status"), problems=len(probs))
    if h.get("status") != "ADMITTED":
        msg = f"{kind} holdout not admitted/frozen: {h.get('status')} {probs}"
        if h.get("status") != "NOT_ADMITTED" and probs and all(p.startswith(OBJECT_PROBLEMS) for p in probs):
            raise HoldoutFailure(msg)
        raise L.Refused(f"{msg} (retryable)")


def _common(w):
    """Every phase: R0's inputs re-hashed, TSA trust anchor and environment (before any token is read); manifest OK
    and binding R0 + FC; R0 -> FC chain; FC r4 == R0's r4 pin; FC scope base == R0 checkout commit; the stamped
    entry/stop rule precedes FC; bound code == manifest == R0 (except R0's post-R0 allowlist); RECIPE.json /
    PREDICTIONS.json re-hashed; census re-resolved at the FC commit."""
    r0doc, r0_sha = L.read_receipt(w.r0, CM.SCHEMA_R0)
    bad = L.inputs_problems(r0doc, root=w.inputs_root, cafile=w.cafile)
    if bad:
        raise L.Refused(f"R0 inputs: {bad}")
    man, _ = L.read_receipt(w.manifest, "v7-manifest-v1")
    if man.get("status") != "OK":
        raise L.Refused("step C manifest is BLOCKED")
    fc, fc_sha = L.read_receipt(w.fc, CM.SCHEMA_FC)
    if man.get("field_commit_sha256") != fc_sha or man.get("rule_receipt_sha256") != r0_sha:
        raise L.Refused("manifest does not bind R0 and FC")
    probs = CM.chain_problems(w.r0, w.fc, cafile=w.cafile)
    if probs:
        raise L.Refused(f"R0 -> FC chain: {probs}")
    if fc["calibration_reference"].get("recipe_dict_sha256") != (r0doc.get("r4_pin") or {}).get("recipe_dict_sha256"):
        raise L.Refused("FC r4 recipe_dict_sha256 is not R0's r4 pin")
    if (fc.get("scope") or {}).get("base_commit") != r0doc.get("checkout_commit"):
        raise L.Refused("FC scope base is not R0's checkout commit")
    sc = CM.scope(w.repo, r0doc["checkout_commit"], fc["checkout"]["commit"])      # E23: recomputed, never trusted
    if sc != fc.get("scope"):
        raise L.Refused(f"FC scope differs from the scope recomputed against R0's commit: {sc['changed'][:8]}")
    probs = CM.entry_rule_problems(w.fc, w.entry_rule, cafile=w.cafile)
    if probs:
        raise L.Refused(f"entry/stop rule: {probs}")
    now = w.code_fn()
    changed = L.code_changes(man.get("bound_code") or {}, now) + \
        L.code_changes(r0doc["code_sha256"], now, allow=r0doc.get("post_r0_allowlist", ()))
    if changed:
        raise L.Refused(f"bound code changed since R0/step C: {sorted(set(changed))}")
    for c in fc["candidates"]:
        d = w.cand_dir / c["name"]
        if not (d / "RECIPE.json").is_file() or L.json_sha256(json.loads((d / "RECIPE.json").read_text())) \
                != c["recipe_dict_sha256"]:
            raise L.Refused(f"{c['name']}: RECIPE.json is not the committed recipe_dict_sha256")
        if not (d / "PREDICTIONS.json").is_file() or L.sha256_file(d / "PREDICTIONS.json") != c["predictions_sha256"]:
            raise L.Refused(f"{c['name']}: PREDICTIONS.json is not the committed predictions_sha256")
    names = [*fc["preference_order"], fc["calibration_reference"]["name"]]
    bad = RV.census_problems(fc, w.resolver(w.repo, fc["checkout"]["commit"], names))
    if bad:
        raise L.Refused(f"census: {bad}")
    return r0doc, r0_sha, fc


def gate(w, phase, *, approval=None, approval_sha256=None):
    """Returns (jobs [(identity, recipe)], context). Raises Refused; reads no verdict."""
    if phase in w.abandoned and w.abandoned[phase].exists():
        with w.lock():                            # E36: every queue-side sidecar update under the queue lock
            L.complete_receipt(w.abandoned[phase])    # E28: a label published (atomic) before a kill: bind it
        raise L.Refused(f"{phase} is ABANDONED (published label; final)")
    r0doc, r0_sha, fc = _common(w)
    r4 = fc["calibration_reference"]["name"]
    committed = {c["name"]: c["recipe_dict_sha256"] for c in [*fc["candidates"], fc["calibration_reference"]]}
    ctx = dict(spent=list(r0doc["spent_laws"]))
    if phase == "anchors":
        return list(ANCHORS), ctx
    if phase == "floor":
        a = w.anchors_fn(w)
        w.qlog("anchors_check", status=a.get("status"), reason=a.get("reason"), count=a.get("count"))
        if a.get("status") != "VALID":
            raise L.Refused(f"floor needs VALID anchors (v6 fingerprint rule on the FC commit): {a.get('reason')}")
        return [(i, n) for n in [*fc["preference_order"], r4] for i in S.FLOOR], ctx
    if phase == "preH":
        probs = CM.chain_problems(w.r0, w.fc, w.floor_commit, cafile=w.cafile)
        if probs:
            raise L.Refused(f"floor commit chain: {probs}")
        floor, _ = L.read_receipt(w.floor_commit, CM.SCHEMA_FLOOR)
        recipes = D.recipes_for("preH", floor, fc)
        if [n for n in fc["preference_order"] if n in floor["survivors"]] != floor["survivors"]:
            raise L.Refused("floor survivors are not in FC preference order")
        d, _ = _accepted_draw(w, "preH", r0doc, r0_sha)
        for n in recipes:
            CM.commitment_gate(w.fc, n, committed.get(n), d["gate"]["r_star"], cafile=w.cafile)
        if d["recipes"] != recipes:
            raise L.Refused(f"the pre-H draw is for {d['recipes']}, not {recipes}")
        _holdout_admitted(w, "preH")
        return [("preH", n) for n in recipes], dict(ctx, law=d["result"]["law_sha256"], allowed=recipes)
    if phase == "H":
        probs = CM.chain_problems(w.r0, w.fc, w.floor_commit, w.selection_receipt,
                                  w.holdout["preH"] / "draw-result.json", cafile=w.cafile)
        if probs:
            raise L.Refused(f"selection chain: {probs}")
        sel, _ = L.read_receipt(w.selection_receipt, CM.SCHEMA_SEL)
        recipes = D.recipes_for("H", sel, fc)
        d, g = _accepted_draw(w, "H", r0doc, r0_sha)
        for n in recipes:
            CM.commitment_gate(w.fc, n, committed.get(n), d["gate"]["r_star"], cafile=w.cafile)
        if d["recipes"] != recipes:
            raise L.Refused(f"the H draw is for {d['recipes']}, not {recipes}")
        if not approval:
            raise L.Refused("H needs an owner approval file naming APPROVE H, the recipe and the selection.json sha256")
        LG.check_selection_json(w.selection_json, w.selection_receipt, cafile=w.cafile)
        LG.owner_file(approval, approval_sha256, (LG.APPROVE_H, recipes[0], L.sha256_file(w.selection_json)),
                      cafile=w.cafile, before=g["t_r_star"], margin=CM.MARGIN)
        _holdout_admitted(w, "H")
        return [("H", n) for n in recipes], dict(ctx, law=d["result"]["law_sha256"], allowed=recipes,
                                                 selected=recipes[0], r4=r4)
    raise L.Refused(f"unknown phase {phase}")


def out_dir(w, phase, identity, recipe):
    return w.runs / phase / identity / recipe


def accepted_laws(w):
    out = set()
    for k in w.holdout:
        p = w.holdout[k] / "draw-result.json"
        if p.is_file():
            d = json.loads(p.read_text())
            if d.get("status") == "ACCEPTED":
                out.add((d.get("result") or {}).get("law_sha256"))
    return out


def barrier_problems(w, laws=()):
    """Control (iv): no file under v7/logs (orchestrator logs, declarations log; not the law ledgers, the admission
    logs or the child stdout files under logs/selection/, which record the holdout objects by design (E36, E44), nor
    the itests log of synthetic worlds) names a holdout law file or a holdout law
    sha. Law shas: the given ones and every accepted draw's; an accepted law that is not hex is itself a breach."""
    laws = {x for x in (*laws, *accepted_laws(w)) if x is not None}
    bad = [f"law sha is not hex: {str(x)[:16]}" for x in laws if not CM._hex(x)]
    pats = ["draw-result.json", "holdout/preH/", "holdout/H/", *sorted(laws)]
    if w.logs.is_dir():
        for p in sorted(w.logs.rglob("*")):
            if p.is_file() and p not in w.not_scanned and not (p.parent == w.logs / "selection" and
                                                                p.suffix == ".stdout"):   # E44: child stdout exempt
                text = p.read_text(errors="replace")
                bad += [f"{L.rel(p, w.logs)}: {x[:16]}" for x in pats if x in text]
    return bad


WITHDRAW = "WITHDRAW"


def run_lead(w, kind):
    return CM.run_lead(w.r0, kind)


def preh_deadline_check(w):
    """E34 as amended by E39: a pre-H START or RERUN line is refused at or after the floor commit's
    selection_deadline_unix - R0 run_lead_seconds.preH (checked once, where the line is written)."""
    dl = L.read_receipt(w.floor_commit, CM.SCHEMA_FLOOR)[0].get("selection_deadline_unix")
    lead = run_lead(w, "preH")
    if type(dl) is not int or _now() >= dl - lead:
        raise L.Refused(f"pre-H run window closed: selection deadline {dl} - run lead {lead} s reached "
                        "(ERRATA-v7 E34)")


def h_deadline_check(w):
    """E34 as amended by E39: the H lock + START, or an H RERUN line, is refused at or after the selection receipt's
    h_run_deadline_unix - R0 run_lead_seconds.H (checked once, where the line is written); no H result by the
    deadline is H_LAPSED (final)."""
    dl = L.read_receipt(w.selection_receipt, CM.SCHEMA_SEL)[0].get("h_run_deadline_unix")
    lead = run_lead(w, "H")
    if type(dl) is not int or _now() >= dl - lead:
        raise L.Refused(f"H run window closed: H run deadline {dl} - run lead {lead} s reached: no H run "
                        "(H_LAPSED once the deadline passes, final; ERRATA-v7 E26, E34)")


def _stamped(w, p, names):
    """E31: a Transient (openssl could not answer) propagates; it is never read as "unstamped"."""
    try:
        LG.owner_file(p, L.sha256_file(p), names, cafile=w.cafile)
        return True
    except L.Transient:
        raise
    except L.Refused:
        return False


def h_decision_files(w, given=None):
    """E21 as corrected by E26 (fix pass 6 item 5): the H decision files that count, plus ``given``. A file in the
    decision directory counts only if it is stamped and verifies: H_NOT_RUN as an owner file naming H_NOT_RUN;
    APPROVE H as an owner file naming APPROVE H, the selected recipe and the CURRENT selection.json sha (a file for
    another sha is superseded and ignored). A stamped owner file naming WITHDRAW and a file's sha withdraws it.
    Exactly one H decision per run (a mistake-proof rule for an honest designer, not an anti-adversary control)."""
    sel_sha = selected = None
    if w.selection_json.is_file():
        sel_sha = L.sha256_file(w.selection_json)
        selected = json.loads(w.selection_json.read_text()).get("selected")
    files = sorted(p for p in w.attest_dir.iterdir() if p.is_file() and p.suffix not in (".sha256", ".tsr")) \
        if w.attest_dir.is_dir() else []
    withdrawn = set()
    for p in files:
        t = p.read_text(errors="replace")
        if not CM._missing_tokens(t, (WITHDRAW,)) and _stamped(w, p, (WITHDRAW,)):
            withdrawn |= {x for x in t.split() if CM._hex(x)}
    out = set()
    for p in files:
        t = p.read_text(errors="replace")
        if not CM._missing_tokens(t, (WITHDRAW,)) or L.sha256_file(p) in withdrawn:
            continue
        if (not CM._missing_tokens(t, ("H_NOT_RUN",)) and _stamped(w, p, ("H_NOT_RUN",))) or \
                (selected and not CM._missing_tokens(t, (LG.APPROVE_H,))
                 and _stamped(w, p, (LG.APPROVE_H, selected, sel_sha))):
            out.add(p.resolve())
    if given:
        if Path(given).is_file() and L.sha256_file(given) in withdrawn:
            raise L.Refused(f"{Path(given).name} is withdrawn by a stamped WITHDRAW file")
        if not Path(given).is_file() or not (_stamped(w, Path(given), ("H_NOT_RUN",)) or (
                selected and _stamped(w, Path(given), (LG.APPROVE_H, selected, sel_sha)))):    # E31
            raise L.Refused(f"{Path(given).name}: the given H decision file is not a stamped owner file that "
                            "verifies (APPROVE H for the current selection.json, or H_NOT_RUN); stamp it first")
        out.add(Path(given).resolve())
    return sorted(out)


def preflight(w, phase, *, approval=None, approval_sha256=None):
    """E20 (fix pass 5 item 2): operator and environment checks OUTSIDE the ABANDONED path (plain, retryable
    refusals): the pinned interpreter and numeric stack (environment, environment_files), R0's inputs and TSA anchor;
    stage order (FC; pre-H: floor commit, the pre-H freeze receipt; H: pre-H ledger opened, selection receipt +
    selection.json, the H freeze receipt); the H approval file exists with exactly the given sha (typo guard) and is
    the only H decision file."""
    r0doc, _ = L.read_receipt(w.r0, CM.SCHEMA_R0)
    bad = L.inputs_problems(r0doc, root=w.inputs_root, cafile=w.cafile)
    if bad:
        raise L.Refused(f"preflight (retryable): R0 inputs / interpreter / environment: {bad}")
    need = [w.fc]
    if phase == "preH":
        need += [w.floor_commit, w.holdout["preH"].parent / "FREEZE-RECEIPT.json"]
    if phase == "H":
        need += [w.floor_commit, w.selection_receipt, w.selection_json, w.holdout["H"].parent / "FREEZE-RECEIPT.json"]
        if not LG.state(w.ledger["preH"])["opened"]:
            need.append(w.ledger["preH"])
    miss = [L.rel(p, w.v7.parent) for p in need if not Path(p).is_file()]
    if phase == "H" and not LG.state(w.ledger["preH"])["opened"]:
        miss.append("pre-H law ledger not opened (stage order: preH before H)")
    if miss:
        raise L.Refused(f"preflight (retryable): stage order / missing {miss}")
    if phase == "H":
        if not approval or not approval_sha256:
            raise L.Refused("H needs an owner approval file naming APPROVE H, the recipe and the selection.json sha256")
        if not Path(approval).is_file() or L.sha256_file(approval) != approval_sha256:
            raise L.Refused("preflight (retryable): the approval file is missing or its sha256 is not the given one")
        hd = h_decision_files(w, approval)
        if len(hd) != 1:
            raise L.Refused(f"preflight: exactly one H decision file (APPROVE H or H_NOT_RUN) per run: "
                            f"{[p.name for p in hd]}")


def _gate(w, phase, **kw):
    """preflight (plain refusal), then gate(); only a HoldoutFailure (a named failure of the holdout object) after an
    ACCEPTED draw of that holdout writes the published ABANDONED label (E14 narrowed by E20/E26; never ABANDONED-preH
    once a selection receipt exists). _common (git scope, census, inputs), a crashed/unreadable check child and a
    Blocked from a child or gate stay retryable."""
    if phase in ("preH", "H"):
        preflight(w, phase, **kw)
    try:
        return gate(w, phase, **kw)
    except HoldoutFailure as e:
        p = w.holdout.get(phase)
        dr = p / "draw-result.json" if p else None
        with w.lock():                            # E36: the label and its sidecar under the queue lock
            if dr is not None and dr.is_file() and json.loads(dr.read_text()).get("status") == "ACCEPTED" and \
                    not w.abandoned[phase].exists() and not (phase == "preH" and w.selection_receipt.exists()):
                L.write_receipt(w.abandoned[phase], dict(
                    schema="v7-abandoned-v1", kind=phase, status="ABANDONED", utc=L.utc(),
                    reason=w.redact(str(e)),
                    label="ABANDONED: the holdout object failed after R*; final non-confirmation (no rerun, "
                          "no re-draw)"))
                w.qlog("abandoned", phase=phase)
        raise


def _check_argv(argv):
    """Fix pass 6 item 1: a child's argv is a non-empty list of strings whose scripts exist, built before any ledger
    write (no START / RERUN / H lock for a command that cannot be launched)."""
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x for x in argv):
        raise L.Refused(f"job_cmd returned no argv list: {str(argv)[:120]}")
    bad = [x for x in argv if x.endswith(".py") and Path(x).is_absolute() and not Path(x).is_file()]
    if bad:
        raise L.Refused(f"job_cmd names missing scripts: {bad}")
    return argv


child_lock, child_live = L.child_lock, L.child_live


def _live_launch(out, run_ledger=None):
    """Kept name (E28 C): a launch of ``out`` is live iff its child holds the child lock (E33)."""
    return child_live(out)


def _queue_lines(run_ledger, out):
    o = str(Path(out).resolve())
    return [x for x in (L.C.entries(run_ledger) if run_ledger and Path(run_ledger).is_file() else [])
            if x.get("out_abs") == o]


def _launch(w, phase, ident, recipe, out, argv, run_ledger):
    """Under the queue lock (E28 C): the out dir is created exclusively (O_EXCL mkdir; an existing EMPTY dir is a
    killed launch before its run_start line), the child lock taken (E33: held by the child from here on) and the
    queue ``run_start`` line appended. Returns the open lock file, handed to the child."""
    import fcntl  # noqa: PLC0415
    try:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).mkdir()
    except FileExistsError:
        if any(Path(out).iterdir()):
            raise L.Refused(f"{phase}/{recipe}: the output dir exists and is not empty (another launch)") from None
    fh = open(child_lock(out), "a")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        raise L.Refused(f"{phase}/{recipe}: a child of this attempt is still running (child lock held)") from None
    if run_ledger:
        L.C.append_jsonl(run_ledger, dict(event="run_start", phase=phase, recipe=recipe, out=L.rel(out, w.v7.parent),
                                          out_abs=str(Path(out).resolve()), argv=argv, pid=os.getpid(), utc=L.utc()))
    return fh


def _run_child(w, phase, ident, recipe, out, argv, run_ledger=None, lock=None):
    """The child, outside the queue lock, holding the child lock (inherited fd; the queue drops its own copy); then
    a chained ``run_end`` line (returncode, cell, child pid and start). E33 G: the child's stdout file is appended."""
    w.qlog("start", phase=phase, identity=ident, recipe=recipe, out=L.rel(out, w.v7.parent))
    so = w.logs / "selection" / f"{phase}__{ident}__{Path(out).name}.stdout"
    so.parent.mkdir(parents=True, exist_ok=True)
    started = L.utc()
    with open(so, "a") as f:
        f.write(f"--- launch {started}\n")
        f.flush()
        try:
            child = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT,        # E48: the runner takes over
                                     pass_fds=(lock.fileno(),) if lock else (),
                                     env=dict(os.environ, **({L.LAUNCH_FD: str(lock.fileno())} if lock else {})))
        finally:
            if lock:
                lock.close()             # the child now holds the launch lock alone
        rc = child.wait()
    if run_ledger:
        with w.lock():                   # one writer at a time on the chained ledger
            cell = (Path(out) / "cell.json").exists()
            L.C.append_jsonl(run_ledger, dict(event="run_end", phase=phase, recipe=recipe, out=L.rel(out, w.v7.parent),
                                              out_abs=str(Path(out).resolve()), returncode=rc, cell=cell, utc=L.utc(),
                                              child_pid=child.pid, child_started=started))
    cell = (Path(out) / "cell.json").exists()
    w.qlog("finish", phase=phase, identity=ident, recipe=recipe, returncode=rc, cell=cell)
    return rc


def _finish(w, phase, ctx, results):
    bad = barrier_problems(w, [ctx.get("law")])
    w.qlog("phase_done", phase=phase, jobs=len(results), barrier="ok" if not bad else "BREACH")
    if bad:
        raise L.Refused(f"barrier: {bad}")
    return results


def run_phase(w, phase, *, job_cmd=no_runner, approval=None, approval_sha256=None):
    """Gate, then every argv built and validated, then one child per job. Holdouts: the law is opened once; a START
    precedes each launch (pre-H per recipe; H one line after the lock, which is resumed if this run's lock exists
    without a START); a queue run_start line immediately precedes each subprocess. A recipe with a START but no
    cell.json: with a runner run_start line it is INCOMPLETE and skipped (``needs_rerun``: only an owner RERUN restarts it,
    ``rerun``); without one (never launched) it is relaunched under the same START.

    E28 C: every ledger decision (re-read state, OPEN, H lock, START, out dir, run_start) is made under the
    exclusive queue lock, released before each child; an overlapping call sees the first call's lines and launches
    nothing twice. E39: the run-lead clock is checked only where a START line is written (a relaunch of an existing
    START is not re-checked; lateness is decided from the cell's time, records_v7.h_times)."""
    jobs, ctx = _gate(w, phase, approval=approval, approval_sha256=approval_sha256)
    w.qlog("gate", phase=phase, status="ok", jobs=len(jobs))
    plan = [(i, r, out_dir(w, phase, i, r), _check_argv(job_cmd(phase, i, r, out_dir(w, phase, i, r))))
            for i, r in jobs]
    w.qlog("plan", phase=phase, jobs=len(plan))
    holdout = phase in ("preH", "H")
    qrl = w.queue_runs.get(phase)
    single = {}
    if holdout:
        others = [p for k, p in w.ledger.items() if k != phase]
        single = dict(other_ledgers=others, spent=ctx["spent"])
        with w.lock():
            started = {r for x in LG.state(w.ledger[phase])["starts"] for r in x["recipes"]}
            for ident, recipe in jobs:
                if (out_dir(w, phase, ident, recipe) / "cell.json").exists() and recipe not in started:
                    raise L.Refused(f"{phase}/{recipe}: a holdout cell exists without a ledger START")
            if not started:                                     # E39: the first START follows: the clock first,
                h_deadline_check(w) if phase == "H" else preh_deadline_check(w)   # before OPEN writes anything
            if not LG.state(w.ledger[phase])["opened"]:
                LG.open_law(w.ledger[phase], phase, ctx["law"], ctx["allowed"], **single)
            if phase == "H" and not started:
                _h_lock(w, ctx, approval, approval_sha256)
                LG.start(w.ledger["H"], ctx["allowed"], out={r: L.rel(out_dir(w, "H", "H", r), w.v7.parent)
                                                            for r in ctx["allowed"]}, **single)
    results = []
    for ident, recipe, out, argv in plan:
        with w.lock():
            if (out / "cell.json").exists():
                w.qlog("skip", phase=phase, identity=ident, recipe=recipe, reason="cell.json exists")
                continue
            if child_live(out):                                                       # E33 D.1: the child's lock
                w.qlog("skip", phase=phase, identity=ident, recipe=recipe, reason="running (child lock held)")
                continue
            if holdout:
                started = {r for x in LG.state(w.ledger[phase])["starts"] for r in x["recipes"]}
                if recipe in started:
                    if LG.launched(out, [w.run_ledger[phase]]):
                        w.qlog("skip", phase=phase, identity=ident, recipe=recipe, reason="needs_rerun: START + "
                               "runner run_start without cell.json, child gone (INCOMPLETE: owner RERUN decision + "
                               "run_selection_v7.py rerun)")
                        continue
                    w.qlog("resume", phase=phase, identity=ident, recipe=recipe, reason="START without a runner "
                           "run_start: never an observation (never launched, or the runner refused before its "
                           "run_start); relaunched under the same START, not counted (E33 D.2)")
                if phase == "preH" and recipe not in started:
                    preh_deadline_check(w)                     # E39: once, where the START line is written
                    LG.start(w.ledger["preH"], [recipe], out=L.rel(out, w.v7.parent), **single)
            else:
                if LG.launched(out, [w.logs / "floor-runs.jsonl"]) or (out.is_dir() and any(out.iterdir())):
                    w.qlog("skip", phase=phase, identity=ident, recipe=recipe, reason="attempt without cell.json: "
                           "floor rerun via floor_v7 --rerun-decision")
                    continue
            lock = _launch(w, phase, ident, recipe, out, argv, qrl or w.queue_runs_floor)
        results.append((ident, recipe, _run_child(w, phase, ident, recipe, out, argv, run_ledger=qrl or
                                                  w.queue_runs_floor, lock=lock)))
    return _finish(w, phase, ctx, results)


def _h_lock(w, ctx, approval, approval_sha256):
    """Take the H lock, or resume this run's lock (same recipes, selection.json, approval) when no START exists. A
    lock that cannot be parsed (only a pre-E28 non-atomic writer could leave one) with no START is replaced."""
    p = w.lock_dir / LG.LOCK_NAME
    if p.exists():
        try:
            LG.resume_h_lock(w.lock_dir, selected=ctx["selected"], r4=ctx["r4"], selection_json=w.selection_json,
                             approval_sha256=approval_sha256)
            w.qlog("h_lock_resume", phase="H")
            return
        except LG.TornLock:
            p.chmod(0o644)
            p.unlink()
            w.qlog("h_lock_torn_replaced", phase="H")
    LG.acquire_h_lock(w.lock_dir, selected=ctx["selected"], r4=ctx["r4"], selection_json=w.selection_json,
                      selection_receipt=w.selection_receipt, approval=approval, approval_sha256=approval_sha256,
                      cafile=w.cafile)


def rerun(w, phase, recipe, *, decision, decision_sha256, job_cmd=no_runner, approval=None, approval_sha256=None):
    """One owner-approved holdout rerun (fix pass 4 item 4). Gate (all phase checks), then ledger_v7.rerun: the
    attempts are the recipe's law-ledger START and RERUN lines (attempt_outs; never counted from cell.json dirs); the
    last one must be ERROR/INCOMPLETE with no terminal number (its cell.json, or no cell.json + a runner run_start
    line = INCOMPLETE); the decision is a TSA-stamped owner file naming RERUN, the recipe and the law. Then
    ``job_cmd`` for ``<recipe>__rerun<k>`` with the decision."""
    if phase not in ("preH", "H"):
        raise L.Refused("queue reruns are for holdout phases (floor reruns: floor_v7 --rerun-decision)")
    jobs, ctx = _gate(w, phase, approval=approval, approval_sha256=approval_sha256)
    ident = phase
    if (ident, recipe) not in jobs:
        raise L.Refused(f"{recipe} is not a {phase} job")
    with w.lock():                         # E28 C: re-read + RERUN line + run_start under the queue lock
        st = LG.state(w.ledger[phase])
        outs = LG.attempt_outs(st, recipe)
        if not outs:
            raise L.Refused(f"{recipe} never started; a rerun needs a prior start")
        mine = [x for x in st["reruns"] if x["recipe"] == recipe]
        last = w.v7.parent / outs[-1]
        if child_live(last):                                   # E33 D.1: never while the last child runs
            raise L.Refused(f"{recipe}: the last attempt's child is still running (child lock held)")
        pending = bool(mine) and outs[-1] == mine[-1]["out"] and not (last / "cell.json").exists() and \
            not LG.launched(last, [w.run_ledger[phase]])
        k = len(outs) - 1 if pending else len(outs)
        out = out_dir(w, phase, ident, f"{recipe}__rerun{k}")
        if pending and (out.resolve() != last.resolve() or mine[-1]["decision_sha256"] != decision_sha256):
            raise L.Refused(f"the last RERUN of {recipe} ({outs[-1]}) was never launched: relaunch it with its own "
                            f"decision {mine[-1]['decision_sha256'][:16]}")
        argv = [*_check_argv(job_cmd(phase, ident, recipe, out)), "--rerun-decision", str(Path(decision).resolve()),
                "--rerun-decision-sha256", decision_sha256]          # built before the RERUN line (item 1)
        if not pending:                    # E39: the clock is checked where the RERUN line is written
            h_deadline_check(w) if phase == "H" else preh_deadline_check(w)
        if pending:
            w.qlog("resume", phase=phase, identity=ident, recipe=recipe, reason="RERUN without run_start: relaunched")
        else:
            LG.rerun(w.ledger[phase], recipe, prior_dir=last, decision=decision, decision_sha256=decision_sha256,
                     out=L.rel(out, w.v7.parent), run_ledger=[w.run_ledger[phase]], cafile=w.cafile)   # E33 D.2
        lock = _launch(w, phase, ident, recipe, out, argv, w.queue_runs[phase])
    return _finish(w, phase, ctx, [(ident, recipe, _run_child(w, phase, ident, recipe, out, argv,
                                                              run_ledger=w.queue_runs[phase], lock=lock))])


def close_h_not_run(w, *, decision, decision_sha256):
    """The owner declines H (H_NOT_RUN; E21): refused once an H draw result exists (decline before the H draw);
    preflight (R0 inputs, pinned TSA anchor, interpreter); the decision is the only H decision file, a TSA-stamped
    owner file naming H_NOT_RUN whose token is at least MARGIN before t(R*2); the CLOSE line records the decision file,
    its sha and its token sha (re-verified by records/rank)."""
    if (w.holdout["H"] / "draw-result.json").exists():
        raise L.Refused("an H draw result exists: H_NOT_RUN must be decided before the H draw")
    sdoc, _ = L.read_receipt(w.selection_receipt, CM.SCHEMA_SEL)       # fix pass 6 item 3
    if (sdoc.get("selection") or {}).get("status") != "SELECTED_PRE_H":
        raise L.Refused(f"H_NOT_RUN needs a SELECTED_PRE_H selection receipt (got "
                        f"{(sdoc.get('selection') or {}).get('status')})")
    r0doc, _ = L.read_receipt(w.r0, CM.SCHEMA_R0)
    bad = L.inputs_problems(r0doc, root=w.inputs_root, cafile=w.cafile)
    if bad:
        raise L.Refused(f"R0 inputs / interpreter / environment: {bad}")
    hd = h_decision_files(w, decision)
    if len(hd) != 1:
        raise L.Refused(f"exactly one H decision file (APPROVE H or H_NOT_RUN) per run: {[p.name for p in hd]}")
    r_star, *_ = CM.r_star_for("H", r0=w.r0, fc=w.fc, floor=w.floor_commit, cafile=w.cafile)
    snap = LG.owner_file(decision, decision_sha256, ("H_NOT_RUN",), cafile=w.cafile, before=L.B.round_time(r_star),
                         margin=CM.MARGIN)
    with w.lock():                         # E28 C: an overlapping close sees the first CLOSE line
        if (w.holdout["H"] / "draw-result.json").exists():
            raise L.Refused("an H draw result exists: H_NOT_RUN must be decided before the H draw")
        LG.close(w.ledger["H"], "H_NOT_RUN", decision=dict(snap, path=L.rel(Path(decision).resolve(), w.v7.parent)))
    w.qlog("close", phase="H", reason="H_NOT_RUN")


def draw(w, kind, *, approval=None, approval_sha256=None, fns=None):   # pragma: no cover  (D1/D2; network)
    """The D1 (pre-H) / D2 (H) draw through draw_v7.draw on this world's bound files; R* from commit_v7.r_star_for.
    R0's inputs, TSA anchor and environment are re-checked first. Pre-arming (ERRATA-v7 E14): the operator may start
    this job before t(R*); it waits on NotYet without writing anything."""
    r0doc, _ = L.read_receipt(w.r0, CM.SCHEMA_R0)
    bad = L.inputs_problems(r0doc, root=w.inputs_root, cafile=w.cafile)
    if bad:
        raise L.Refused(f"R0 inputs: {bad}")
    r_star, *_ = CM.r_star_for(kind, r0=w.r0, fc=w.fc, floor=w.floor_commit, cafile=w.cafile)
    f = fns or w.draw_fns()
    with w.lock():                         # E28 C: one draw at a time (the result is an exclusive create)
        return _draw_locked(w, kind, r_star, f, approval, approval_sha256)


def _draw_locked(w, kind, r_star, f, approval, approval_sha256):   # pragma: no cover
    return D.draw(kind, root=w.holdout[kind], r_star=r_star, rule_receipt=w.r0, fc=w.fc, floor=w.floor_commit,
                  sel=w.selection_receipt if kind == "H" else None, manifest=w.manifest, attest_dir=w.attest_dir,
                  ledger=w.ledger[kind], pre2_draw=w.pre2_draw,
                  preh_draw=w.holdout["preH"] / "draw-result.json" if kind == "H" else None,
                  other_ledgers=[p for k, p in w.ledger.items() if k != kind], draw_fn=f["draw_fn"],
                  base_refs_fn=f["base_refs_fn"], mirror=f["mirror"], beacon_fn=f["beacon_fn"],
                  law_refs_fn=f["law_refs_fn"], bls=f["bls"], approval=approval, approval_sha256=approval_sha256,
                  selection_json=w.selection_json if kind == "H" else None, cafile=w.cafile, log=w.qlog)


RUNNER_FOR = {"anchors": "floor", "floor": "floor", "preH": "holdout", "H": "holdout"}


def runner_for(cmd, kind=None, runner=None):
    """Fix pass 6 item 1: the job_cmd is derived from the phase (anchors/floor: the floor wrapper; preH/H and their
    reruns: holdout_v7 run); a given ``--runner`` that does not match is refused (before any write)."""
    if cmd not in (*PHASES, "rerun"):
        if runner:
            raise L.Refused(f"--runner is not used by {cmd}")
        return no_runner
    need = RUNNER_FOR.get(cmd if cmd in PHASES else kind)
    if need is None:
        raise L.Refused(f"rerun needs preH or H, not {kind}")
    if runner and runner != need:
        raise L.Refused(f"--runner {runner} does not run {cmd} {kind or ''} (needs {need})")
    return {"floor": floor_job_cmd, "holdout": holdout_job_cmd}[need]


def main(argv=None):   # pragma: no cover  (each step needs its own owner approval; phase A runs none)
    """Production drivers (item 8):  <phase> [--runner]  |  draw preH|H  |  rerun preH|H --recipe --decision
    --decision-sha256  |  close-h-not-run --decision --decision-sha256."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=(*PHASES, "draw", "rerun", "close-h-not-run"))
    ap.add_argument("kind", nargs="?", choices=("preH", "H"))
    ap.add_argument("--owner-approval")
    ap.add_argument("--owner-approval-sha256")
    ap.add_argument("--recipe")
    ap.add_argument("--decision")
    ap.add_argument("--decision-sha256")
    ap.add_argument("--runner", choices=("floor", "holdout"), default=None,
                    help="derived from the phase (anchors/floor: floor = the v7 floor wrapper, O2; preH/H: holdout = "
                         "holdout_v7 run, O3); a mismatched value is refused")
    a = ap.parse_args(argv)
    try:
        job = runner_for(a.cmd, a.kind, a.runner)
    except L.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    w = World()
    appr = dict(approval=a.owner_approval, approval_sha256=a.owner_approval_sha256)
    try:
        if a.cmd == "draw":
            res = draw(w, a.kind, **appr)
            print(json.dumps(dict(kind=a.kind, status=res["status"], reason=res.get("reason"))))   # no law (barrier)
        elif a.cmd == "rerun":
            rerun(w, a.kind, a.recipe, decision=a.decision, decision_sha256=a.decision_sha256, job_cmd=job, **appr)
        elif a.cmd == "close-h-not-run":
            close_h_not_run(w, decision=a.decision, decision_sha256=a.decision_sha256)
        else:
            run_phase(w, a.cmd, job_cmd=job, **appr)
    except L.Refused as e:
        msg = w.redact(str(e))
        w.qlog("refused", phase=a.cmd, reason=msg, transient=isinstance(e, L.Transient))
        print(f"REFUSED{' (transient, retry)' if isinstance(e, L.Transient) else ''}: {msg}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

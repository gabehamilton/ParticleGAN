"""Policy v5 selection runs (SPEC-v5 section 7; FREEZE-PLAN-v5 steps 3-5). One phase per command, in this order:

    ${=PYV} selection/run_selection.py --phase anchors    --workers 4   # 9 anchors (runs/_anchors/<id>/<recipe>)
    ${=PYV} selection/run_selection.py --phase preh1-v2   --workers 1   # PRE x t4_nash_v3_placement_v2, first, alone
    ${=PYV} selection/run_selection.py --phase preh1-refs --workers 3   # PRE x the 3 calibration-only references
    ${=PYV} selection/run_selection.py --phase cells      --workers 4   # v2 x R8A, G1D, R8H (R8A card), PX
    tail -f v5/logs/selection-queue.log            # one JSON line per job start/finish
    tail -f v5/logs/selection-attempts.jsonl       # one JSON line per attempt (NO_CELL attempts moved aside)

There is no ``all`` phase (critique I1/I11): anchors run first, and the pre-H1 phases refuse unless the anchors
verify (score_cells.verify_anchors VALID) and the 156 carried cells re-score VALID (read only, about 7 minutes), so the
single-shot pre-H1 identity is never observed on a checkout that does not reproduce v4. preh1-v2 also refuses unless
the ledger is absent or holds only v2 lines (a disclosed NO_CELL retry); preh1-refs and cells refuse unless v2's
pre-H1 cell.json exists, and cells also needs the anchors VALID (review C5; no carried re-score). One retry (review
C6): a pre-H1 phase refuses if a recipe it would run has no cell.json and was already started twice (2 ledger lines
or 2 moved-aside attempts under runs/_failed/<PRE>/<recipe>/, which are kept as evidence). Nothing downstream is
conditioned on any verdict (the runners print and log theirs).

Preconditions (every phase; refuse before queueing):
  * the bound v5 policy declares the checkout at run_proxy_v5.V5_COMMIT (common.bound_policy_checkout), this process
    verified it (common.ensure_master_on_path), and the import root is that worktree: every sys.path entry holding
    particlegan/__init__.py is the worktree, importlib.metadata's particlegan resolves into it, and particlegan was
    imported from it (under the stage-P prefix PYC the editable install is wt-candidate-v4, so this refuses);
  * the v5 freeze chain (common.freeze_chain), the pre-H1 chain and receipt (score_cells.preh1_chain_status), the
    cards the jobs read bound by the v5 step-C manifest, and the frozen set, carried.json, anchors.json and preh1.json
    bound by the step-B manifest.
Children inherit this process's environment (PYV). Recipes are named explicitly; one CPU thread per job.

Gap fix 6 (v4): a job whose cell.json already exists is skipped; a job that ends with no cell.json (NO_CELL) has its
directory moved to runs/_failed/<identity>/<recipe>/attempt-<k> and is appended to logs/selection-attempts.jsonl with
its resolved ``out`` (so a pre-H1 ledger line reconciles with it); a leftover non-empty directory is moved aside the
same way (``moved_leftover``, also with ``out``). Exit 2 if any job ended NO_CELL, 3 on a refusal. Runs no scoring.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402
import run_proxy_v5  # noqa: E402  (imports only common at import time)

RUNS = V5 / "runs"
ANCHOR_RUNS = RUNS / "_anchors"
FAILED = RUNS / "_failed"
LOGQ = V5 / "logs" / "selection-queue.log"
LOGA = V5 / "logs" / "selection-attempts.jsonl"
LOGD = V5 / "logs" / "selection"
DECL = common.DECL_DIR
STEP_B = common.STEP_B_DIR
ACQ_CARD = DECL / f"{common.ID_R8A}.json"
PRE_CARD = common.PREH1_DIR / f"{common.ID_PREH1}.json"
CELL_IDENTITIES = (common.ID_R8A, common.ID_G1D, common.ID_PROXY, common.ID_R8H)     # hold last within a candidate
PHASES = ("anchors", "preh1-v2", "preh1-refs", "cells")
EXIT_NO_CELL, EXIT_REFUSED = 2, 3
MAX_PREH1_STARTS = 2              # the first observation + one NO_CELL retry (review C6)


class Refused(RuntimeError):
    """A phase refused before queueing anything."""


def _jsonl(path, event, **kw):
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw), sort_keys=True)
    with path.open("a") as f:
        f.write(line + "\n")
    return line


def qlog(event, **kw):
    print(_jsonl(LOGQ, event, **kw), flush=True)


def job_cmd(identity, recipe, out, log_name):
    py = [sys.executable, "-B"]
    run = V5 / "run"
    if identity == common.ID_G1D:
        return py + [str(run / "run_g1d_v3.py"), "--recipe", recipe, "--out", str(out), "--log", log_name]
    if identity == common.ID_PROXY:
        return py + [str(run / "run_proxy_v5.py"), "--recipe", recipe, "--out", str(out), "--log", log_name]
    if identity == common.ID_PREH1:
        return py + [str(run / "run_preh1.py"), "--card", str(PRE_CARD), "--recipe", recipe, "--out", str(out),
                     "--log", log_name]
    cmd = py + [str(run / "run_exact_vector.py"), "--identity", identity, "--recipe", recipe, "--out", str(out),
                "--log", log_name]
    if identity == common.ID_R8H:
        cmd += ["--card", str(ACQ_CARD)]
    return cmd


def plan(phase, candidates, carried_keys, anchors, preh1_cells):
    """[(kind, identity, recipe, out dir)] of one phase, in queue order."""
    if phase == "anchors":
        return [("anchor", i, r, ANCHOR_RUNS / i / r) for i, r in anchors]
    if phase == "preh1-v2":
        return [("preh1", common.ID_PREH1, preh1_cells[0], RUNS / common.ID_PREH1 / preh1_cells[0])]
    if phase == "preh1-refs":
        return [("preh1", common.ID_PREH1, r, RUNS / common.ID_PREH1 / r) for r in preh1_cells[1:]]
    if phase == "cells":
        return [("cell", i, r, RUNS / i / r) for r in candidates for i in CELL_IDENTITIES
                if (i, r) not in carried_keys]
    raise Refused(f"unknown phase {phase!r} (phases: {', '.join(PHASES)})")


def move_aside(identity, recipe, out, failed_root=FAILED):
    """Move a directory without cell.json to failed_root/<identity>/<recipe>/attempt-<k> (k = next free)."""
    base = Path(failed_root) / identity / recipe
    base.mkdir(parents=True, exist_ok=True)
    k = 1
    while (base / f"attempt-{k}").exists():
        k += 1
    dest = base / f"attempt-{k}"
    shutil.move(str(out), str(dest))
    return dest


def run_job(kind, identity, recipe, out, *, runner=subprocess.run, failed_root=FAILED, attempts_log=LOGA):
    """One job: SKIPPED_EXISTING (cell.json present), else run; NO_CELL attempts are moved aside. Returns
    (identity, recipe, status, seconds, out). Attempt records carry the resolved out (critique I7)."""
    out = Path(out)
    rout = str(out.resolve())
    if (out / "cell.json").exists():
        return identity, recipe, "SKIPPED_EXISTING", 0.0, str(out)
    if out.exists() and any(out.iterdir()):          # leftover of a crashed attempt: never reused
        dest = move_aside(identity, recipe, out, failed_root)
        _jsonl(attempts_log, "moved_leftover", kind=kind, identity=identity, recipe=recipe, out=rout, to=str(dest))
    log_name = f"selection/{kind}__{identity}__{recipe}"
    cmd = job_cmd(identity, recipe, out, log_name)
    LOGD.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t0 = time.time()
    qlog("start", kind=kind, identity=identity, recipe=recipe, out=str(out))
    stdout = LOGD / f"{kind}__{identity}__{recipe}.stdout"
    with stdout.open("a") as so:
        rc = runner(cmd, stdout=so, stderr=subprocess.STDOUT, env=env, cwd=str(V5)).returncode
    dt = time.time() - t0
    if (out / "cell.json").exists():
        status = json.loads((out / "cell.json").read_text()).get("status")
        _jsonl(attempts_log, "attempt", kind=kind, identity=identity, recipe=recipe, rc=rc, status=status,
               out=rout, seconds=round(dt, 1))
        return identity, recipe, f"{status} (rc={rc})", dt, str(out)
    moved = str(move_aside(identity, recipe, out, failed_root)) if out.exists() else None
    _jsonl(attempts_log, "attempt", kind=kind, identity=identity, recipe=recipe, rc=rc, status="NO_CELL",
           out=rout, moved_to=moved, seconds=round(dt, 1))
    return identity, recipe, f"NO_CELL (rc={rc})", dt, moved


def import_root_problems(worktree):
    """Critique D6: particlegan must come from the declared worktree only (sys.path, distribution, module)."""
    import importlib.metadata as md
    worktree = Path(worktree).resolve()
    bad = [f"sys.path entry {Path(e or '.').resolve()} holds a particlegan package" for e in sys.path
           if (Path(e or ".") / "particlegan" / "__init__.py").is_file() and Path(e or ".").resolve() != worktree]
    try:
        loc = Path(md.distribution("particlegan").locate_file("particlegan/__init__.py")).resolve()
        if not loc.is_relative_to(worktree):
            bad.append(f"importlib.metadata resolves particlegan to {loc}, outside {worktree}")
    except md.PackageNotFoundError:
        bad.append("no installed particlegan distribution")
    import particlegan
    if not Path(particlegan.__file__).resolve().is_relative_to(worktree):
        bad.append(f"particlegan imported from {particlegan.__file__}, outside {worktree}")
    return bad


def preflight(phase, *, policy=None, gates=True):
    """(candidates, carried keys, anchors, candidate-set sha, preh1 cells) after every check; raises Refused.
    Every phase but ``anchors`` runs preh1_order_gate (order, one retry) and anchors_carried_gate (anchors VALID; the
    pre-H1 phases also the full carried re-score). ``gates`` False skips only anchors_carried_gate (tests)."""
    if phase not in PHASES:
        raise Refused(f"unknown phase {phase!r} (phases: {', '.join(PHASES)})")
    try:
        worktree, commit, _ = common.bound_policy_checkout(policy)
    except common.CheckoutError as error:
        raise Refused(f"no bound v5 policy (no stage-P fallback): {error}") from None
    if commit != run_proxy_v5.V5_COMMIT:
        raise Refused(f"the bound v5 policy declares {commit}, not {run_proxy_v5.V5_COMMIT}")
    try:
        common.ensure_master_on_path()
    except common.CheckoutError as error:
        raise Refused(f"declared checkout not verified: {error}") from None
    if common.MASTER_COMMIT_FULL != commit or common.MASTER != Path(worktree).resolve():
        raise Refused(f"this process verified {common.MASTER_COMMIT_FULL} at {common.MASTER}, not the policy's")
    bad = import_root_problems(worktree)
    if bad:
        raise Refused("import root: " + "; ".join(bad))
    import score_cells
    try:
        common.freeze_chain(DECL)
        for card in (ACQ_CARD, DECL / f"{common.ID_G1D}.json", DECL / f"{common.ID_PROXY}.json", PRE_CARD):
            common.require_bound_file(card, DECL, common.MANIFEST_SCHEMA)
    except common.ManifestError as error:
        raise Refused(f"step C not done, freeze chain broken or card unbound: {error}") from None
    pstat = score_cells.preh1_chain_status()
    if pstat["status"] != "VALID":
        raise Refused(f"pre-H1 chain or receipt: {'; '.join(pstat['reasons'])}")
    cset = score_cells.load_frozen_candidates(STEP_B / "candidates.json")
    if cset.get("status") != "BOUND":
        raise Refused(f"frozen candidate set not BOUND: {cset.get('status')} ({cset.get('reason')})")
    try:
        carried, _ = score_cells._step_b_bound(STEP_B / "carried.json", score_cells.CARRIED_SCHEMA)
        anchors, _ = score_cells._step_b_bound(STEP_B / "anchors.json", score_cells.ANCHORS_SCHEMA)
        score_cells._step_b_bound(STEP_B / "preh1.json", score_cells.PREH1_DECL_SCHEMA)
    except score_cells._Reject as error:
        raise Refused(f"step-B declaration not bound: {error.reason}") from None
    pre = list(cset["decl"].get("preh1_cells") or [])
    if len(pre) != 4 or pre[0] != score_cells.V2:
        raise Refused(f"preh1_cells {pre} is not [v2, 3 references]")
    if phase != "anchors":
        preh1_order_gate(phase, pre)
        if gates:
            anchors_carried_gate(carried=phase.startswith("preh1"))
    carried_keys = {(c["identity"], c["candidate"]) for c in carried["cells"]}
    pairs = [(a["identity"], a["candidate"]) for a in anchors["anchors"]]
    return list(cset["candidates"]), carried_keys, pairs, cset["sha256"], pre


def preh1_order_gate(phase, pre, ledger=None, runs=RUNS, failed=FAILED):
    """preh1-v2: the ledger is absent or holds only v2 lines; preh1-refs and cells: v2's pre-H1 cell.json exists.
    One retry (review C6): a pre-H1 phase refuses if a recipe it would run has no cell.json and was already started
    MAX_PREH1_STARTS times (ledger lines, or moved-aside attempt dirs under failed/<PRE>/<recipe>)."""
    ledger = Path(ledger or common.PREH1_LEDGER)
    lines = [json.loads(x) for x in ledger.read_text().splitlines() if x.strip()] if ledger.is_file() else []
    if phase == "preh1-v2" and any(x.get("recipe") != pre[0] for x in lines):
        raise Refused(f"the pre-H1 ledger already holds a line for another recipe; v2 ({pre[0]}) must be first")
    if phase in ("preh1-refs", "cells") and not (Path(runs) / common.ID_PREH1 / pre[0] / "cell.json").is_file():
        raise Refused(f"no pre-H1 cell for {pre[0]} yet: run --phase preh1-v2 first")
    todo = {"preh1-v2": pre[:1], "preh1-refs": pre[1:]}.get(phase, [])
    for r in todo:
        if (Path(runs) / common.ID_PREH1 / r / "cell.json").is_file():
            continue
        base = Path(failed) / common.ID_PREH1 / r
        tries = len(list(base.glob("attempt-*"))) if base.is_dir() else 0
        starts = max(sum(x.get("recipe") == r for x in lines), tries)
        if starts >= MAX_PREH1_STARTS:
            raise Refused(f"pre-H1 {r}: started {starts} times without a cell; the one retry is used (report it; "
                          f"the moved-aside attempts under runs/_failed/{common.ID_PREH1}/{r} are evidence)")


def anchors_carried_gate(carried=True):
    """Critique I1: anchors VALID and (``carried``) the full carried re-score VALID (read only) before any pre-H1
    observation; the cells phase passes carried=False (anchors only, review C5)."""
    import score_cells
    qlog("gate_start", what="anchors + carried re-score (read only)" if carried else "anchors (read only)")
    anchors = score_cells.verify_anchors(commit=common.MASTER_COMMIT_FULL)
    if anchors["status"] != "VALID":
        raise Refused(f"anchors {anchors['status']}: {anchors.get('reason')}")
    if not carried:
        qlog("gate_ok", anchors=anchors["count"], carried=None)
        return
    cards, manifest = score_cells.load_cards()
    _, summ = score_cells.score_carried(cards, score_cells._default_score_table(), bound_code=manifest.get("bound_code"))
    if summ["status"] != "VALID":
        raise Refused(f"carried re-score {summ['status']}: {summ.get('reason') or summ.get('invalid')}")
    qlog("gate_ok", anchors=anchors["count"], carried=summ["cells"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=4, help="concurrent CPU jobs (at most 4)")
    ap.add_argument("--phase", choices=PHASES, required=True)
    a = ap.parse_args(argv)
    if not 1 <= a.workers <= 4:
        raise SystemExit("--workers must be in [1, 4]")
    if a.phase == "preh1-v2" and a.workers != 1:
        raise SystemExit("--phase preh1-v2 runs alone: --workers 1")
    try:
        cands, carried_keys, anchors, cset_sha, pre = preflight(a.phase)
        jobs = plan(a.phase, cands, carried_keys, anchors, pre)
    except Refused as error:
        qlog("refused", phase=a.phase, reason=str(error))
        return EXIT_REFUSED
    qlog("queue", jobs=len(jobs), workers=a.workers, phase=a.phase, candidates=len(cands),
         candidate_set_sha256=cset_sha, checkout=dict(commit=common.MASTER_COMMIT_FULL))
    no_cell = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(run_job, k, i, r, o) for k, i, r, o in jobs]
        for f in as_completed(futs):
            i, r, st, dt, where = f.result()
            qlog("finish", identity=i, recipe=r, status=st, seconds=round(dt, 1), out=where)
            if st.startswith("NO_CELL"):
                no_cell.append(f"{i}/{r}")
    qlog("queue_done", phase=a.phase, jobs=len(jobs), no_cell=no_cell)
    return EXIT_NO_CELL if no_cell else 0


if __name__ == "__main__":
    raise SystemExit(main())

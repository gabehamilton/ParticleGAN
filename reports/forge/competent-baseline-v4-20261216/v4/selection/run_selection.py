"""Policy v4 selection runs (SPEC-B section 4; FREEZE-PLAN step 4): anchors, proxy cells, new placement cells.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT uv run --quiet --no-project --python 3.12 --with torch==2.15.0 \
        --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
        python -B selection/run_selection.py [--workers 4] [--phase anchors|cells|all]
    tail -f v4/logs/selection-queue.log            # one JSON line per job start/finish
    tail -f v4/logs/selection-attempts.jsonl       # one JSON line per attempt (NO_CELL attempts moved aside)

Jobs, in order (anchors first; a later score treats any anchor mismatch as INVALID for the whole selection):
  1. anchors: {ring8 acquire, gaussian1d-v3} x {t4_nash_v3, minimal, unified_v20} re-run on the candidate checkout
     under runs/_anchors/<identity>/<recipe> (compared with the v3 fingerprints in declarations/step-B/anchors.json);
  2. the proxy identity for every frozen candidate (39 cells, runs/api-line1d-proxy-exact/<recipe>);
  3. ring8 acquire, gaussian1d-v3 and ring8 hold for every frozen candidate WITHOUT a carried v3 cell
     (t4_nash_v3_placement only; carried cells are never executed).
Preconditions (refuse before queueing): the declared checkout verifies (common.ensure_master_on_path), the step-C
manifest is bound and records the bound step-B manifest, whose files and the bound harness code are unchanged
(common.freeze_chain), every card the jobs read is the manifest's, and the frozen candidate set and carried.json are
bound by the step-B manifest. Recipes are named explicitly; one CPU thread per job; at most --workers (default 4) at once.

Gap fix 6: a job whose cell.json already exists is skipped (resume), never re-run. A job that ends with no cell.json
(NO_CELL) has its directory moved to runs/_failed/<identity>/<recipe>/attempt-<k> (a later attempt starts in a fresh
directory; a leftover non-empty directory without cell.json is moved aside the same way before the job starts), the
attempt is appended to logs/selection-attempts.jsonl, and the process exits 2 if any job ended NO_CELL. Runs no
scoring: lib/score_cells.py does that after.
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
V4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V4))
from lib import common  # noqa: E402

sys.path.insert(0, str(V4 / "lib"))
import score_cells  # noqa: E402  (load_frozen_candidates and the step-B binding the scorer uses)

RUNS = V4 / "runs"
ANCHOR_RUNS = RUNS / "_anchors"
FAILED = RUNS / "_failed"
LOGQ = V4 / "logs" / "selection-queue.log"
LOGA = V4 / "logs" / "selection-attempts.jsonl"
LOGD = V4 / "logs" / "selection"
DECL = V4 / "declarations"
CANDS = DECL / "step-B" / "candidates.json"
CARRIED = DECL / "step-B" / "carried.json"
ANCHORS = DECL / "step-B" / "anchors.json"
ACQ_CARD = DECL / f"{common.ID_R8A}.json"
PROXY_CARD = DECL / f"{common.ID_PROXY}.json"
MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"
NEW_IDENTITIES = (common.ID_R8A, common.ID_G1D, common.ID_R8H)     # hold last within a candidate
EXIT_NO_CELL = 2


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
    if identity == common.ID_G1D:
        return py + [str(V4 / "run" / "run_g1d_v3.py"), "--recipe", recipe, "--out", str(out), "--log", log_name]
    if identity == common.ID_PROXY:
        return py + [str(V4 / "run" / "run_proxy.py"), "--card", str(PROXY_CARD), "--recipe", recipe, "--out",
                     str(out), "--log", log_name]
    cmd = py + [str(V4 / "run" / "run_exact_vector.py"), "--identity", identity, "--recipe", recipe, "--out",
                str(out), "--log", log_name]
    if identity == common.ID_R8H:
        cmd += ["--card", str(ACQ_CARD)]
    return cmd


def plan(candidates, carried_keys, anchors, phase="all"):
    """[(kind, identity, recipe, out dir)] in queue order (anchors, proxy, new placement cells)."""
    jobs = []
    if phase in ("anchors", "all"):
        jobs += [("anchor", i, r, ANCHOR_RUNS / i / r) for i, r in anchors]
    if phase in ("cells", "all"):
        jobs += [("cell", common.ID_PROXY, r, RUNS / common.ID_PROXY / r) for r in candidates]
        jobs += [("cell", i, r, RUNS / i / r) for r in candidates for i in NEW_IDENTITIES
                 if (i, r) not in carried_keys]
    return jobs


def move_aside(identity, recipe, out, failed_root=FAILED):
    """Move a directory without cell.json to failed_root/<identity>/<recipe>/attempt-<k> (k = next free); returns
    the new path (gap 6: a retry never reuses a failed attempt's directory)."""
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
    (identity, recipe, status, seconds, out)."""
    out = Path(out)
    if (out / "cell.json").exists():
        return identity, recipe, "SKIPPED_EXISTING", 0.0, str(out)
    if out.exists() and any(out.iterdir()):          # leftover of a crashed attempt: never reused
        dest = move_aside(identity, recipe, out, failed_root)
        _jsonl(attempts_log, "moved_leftover", kind=kind, identity=identity, recipe=recipe, to=str(dest))
    log_name = f"selection/{'_anchor__' if kind == 'anchor' else ''}{identity}__{recipe}"
    cmd = job_cmd(identity, recipe, out, log_name)
    LOGD.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t0 = time.time()
    qlog("start", kind=kind, identity=identity, recipe=recipe, out=str(out))
    stdout = LOGD / f"{'_anchor__' if kind == 'anchor' else ''}{identity}__{recipe}.stdout"
    with stdout.open("a") as so:
        rc = runner(cmd, stdout=so, stderr=subprocess.STDOUT, env=env, cwd=str(V4)).returncode
    dt = time.time() - t0
    if (out / "cell.json").exists():
        status = json.loads((out / "cell.json").read_text()).get("status")
        _jsonl(attempts_log, "attempt", kind=kind, identity=identity, recipe=recipe, rc=rc, status=status,
               out=str(out), seconds=round(dt, 1))
        return identity, recipe, f"{status} (rc={rc})", dt, str(out)
    moved = str(move_aside(identity, recipe, out, failed_root)) if out.exists() else None
    _jsonl(attempts_log, "attempt", kind=kind, identity=identity, recipe=recipe, rc=rc, status="NO_CELL",
           out=str(out), moved_to=moved, seconds=round(dt, 1))
    return identity, recipe, f"NO_CELL (rc={rc})", dt, moved


def preflight(phase):
    """(candidates, carried keys, anchors) after every binding check; raises SystemExit naming the failure."""
    try:
        common.ensure_master_on_path()
    except common.CheckoutError as error:
        raise SystemExit(f"declared checkout not verified: {error}")
    try:
        common.freeze_chain(DECL)       # review fix: step C binds step B; step-B files and bound code unchanged
    except common.ManifestError as error:
        raise SystemExit(f"step C not done or freeze chain broken: {error}")
    for card in (ACQ_CARD, PROXY_CARD, DECL / f"{common.ID_G1D}.json"):
        try:
            common.require_bound_file(card, DECL, MANIFEST_SCHEMA)
        except common.ManifestError as error:
            raise SystemExit(f"card not bound by the step-C manifest: {error}")
    cset = score_cells.load_frozen_candidates(CANDS)
    if cset.get("status") != "BOUND":
        raise SystemExit(f"frozen candidate set not BOUND: {cset.get('status')} ({cset.get('reason')})")
    try:
        carried, _ = score_cells._step_b_bound(CARRIED, score_cells.CARRIED_SCHEMA)
        anchors, _ = score_cells._step_b_bound(ANCHORS, score_cells.ANCHORS_SCHEMA)
    except score_cells._Reject as error:
        raise SystemExit(f"step-B declaration not bound: {error.reason}")
    carried_keys = {(c["identity"], c["candidate"]) for c in carried["cells"]}
    pairs = [(a["identity"], a["candidate"]) for a in anchors["anchors"]]
    return list(cset["candidates"]), carried_keys, pairs, cset["sha256"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=4, help="concurrent CPU jobs (at most 4 per track)")
    ap.add_argument("--phase", choices=("anchors", "cells", "all"), default="all")
    a = ap.parse_args(argv)
    if not 1 <= a.workers <= 4:
        raise SystemExit("--workers must be in [1, 4]")
    cands, carried_keys, anchors, cset_sha = preflight(a.phase)
    jobs = plan(cands, carried_keys, anchors, a.phase)
    qlog("queue", jobs=len(jobs), workers=a.workers, phase=a.phase, candidates=len(cands),
         candidate_set_sha256=cset_sha, checkout=common.verified())
    no_cell = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(run_job, k, i, r, o) for k, i, r, o in jobs]
        for f in as_completed(futs):
            i, r, st, dt, where = f.result()
            qlog("finish", identity=i, recipe=r, status=st, seconds=round(dt, 1), out=where)
            if st.startswith("NO_CELL"):
                no_cell.append(f"{i}/{r}")
    qlog("queue_done", jobs=len(jobs), no_cell=no_cell)
    return EXIT_NO_CELL if no_cell else 0


if __name__ == "__main__":
    raise SystemExit(main())

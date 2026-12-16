"""Policy v3, step D: run every candidate x {ring8 acquire, ring8 hold, gaussian1d-v3} on master 0.18.1, seed 0.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy \
        --with matplotlib --with pillow python -B selection/run_selection.py [--workers 8] [--only ID] [--recipes a,b]
    tail -f v3/logs/selection-queue.log            # one JSON line per job start/finish
    tail -f v3/logs/selection/<identity>__<recipe>.stdout

Candidates come only from the frozen declarations/step-B/candidates.json, loaded through
score_cells.load_frozen_candidates (bound by sha256 to the step-B manifest.json and manifest.sha256; anything but BOUND
refuses to queue), recipes are named explicitly, one CPU
thread per job. A job whose cell.json already exists is skipped (resume), never re-run; delete nothing. Requires the
step-C frozen cards (the hold runner reads the frozen acquire card). Runs no scoring: score_cells does that after.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True
V3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V3))
from lib import common  # noqa: E402

sys.path.insert(0, str(V3 / "lib"))
import score_cells  # noqa: E402  (load_frozen_candidates: the same sha-bound loader the scorer uses)

RUNS = V3 / "runs"
LOGQ = V3 / "logs" / "selection-queue.log"
LOGD = V3 / "logs" / "selection"
CANDS = V3 / "declarations" / "step-B" / "candidates.json"
ACQ_CARD = V3 / "declarations" / f"{common.ID_R8A}.json"


def qlog(event, **kw):
    LOGQ.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw), sort_keys=True)
    with LOGQ.open("a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def job_cmd(identity, recipe):
    out = RUNS / identity / recipe
    py = [sys.executable, "-B"]
    if identity == common.ID_G1D:
        return out, py + [str(V3 / "run" / "run_g1d_v3.py"), "--recipe", recipe, "--out", str(out),
                          "--log", f"selection/{identity}__{recipe}"]
    cmd = py + [str(V3 / "run" / "run_exact_vector.py"), "--identity", identity, "--recipe", recipe, "--out", str(out),
                "--log", f"selection/{identity}__{recipe}"]
    if identity == common.ID_R8H:
        cmd += ["--card", str(ACQ_CARD)]
    return out, cmd


def run_job(identity, recipe):
    out, cmd = job_cmd(identity, recipe)
    if (out / "cell.json").exists():
        return identity, recipe, "SKIPPED_EXISTING", 0.0
    LOGD.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t0 = time.time()
    qlog("start", identity=identity, recipe=recipe)
    with (LOGD / f"{identity}__{recipe}.stdout").open("w") as so:
        rc = subprocess.run(cmd, stdout=so, stderr=subprocess.STDOUT, env=env, cwd=str(V3)).returncode
    status = "NO_CELL"
    if (out / "cell.json").exists():
        status = json.loads((out / "cell.json").read_text()).get("status")
    return identity, recipe, f"{status} (rc={rc})", time.time() - t0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--only", choices=[common.ID_R8A, common.ID_R8H, common.ID_G1D])
    ap.add_argument("--recipes", help="comma-separated subset (default: every frozen candidate)")
    a = ap.parse_args(argv)
    if not ACQ_CARD.exists():
        raise SystemExit("step C not done: no frozen acquire card")
    cset = score_cells.load_frozen_candidates(CANDS)
    if cset.get("status") != "BOUND":
        raise SystemExit(f"frozen candidate set not BOUND: {cset.get('status')} ({cset.get('reason')})")
    cands = list(cset["candidates"])
    if a.recipes:
        sub = a.recipes.split(",")
        bad = [r for r in sub if r not in cands]
        if bad:
            raise SystemExit(f"not frozen candidates: {bad}")
        cands = sub
    idents = [a.only] if a.only else [common.ID_R8A, common.ID_G1D, common.ID_R8H]
    jobs = [(i, r) for i in idents for r in cands]          # hold last: the longest jobs queue behind the rest
    qlog("queue", jobs=len(jobs), workers=a.workers, identities=idents, candidates=len(cands),
         candidate_set_sha256=cset["sha256"])
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(run_job, i, r) for i, r in jobs]
        for f in as_completed(futs):
            i, r, st, dt = f.result()
            qlog("finish", identity=i, recipe=r, status=st, seconds=round(dt, 1))
    qlog("queue_done", jobs=len(jobs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

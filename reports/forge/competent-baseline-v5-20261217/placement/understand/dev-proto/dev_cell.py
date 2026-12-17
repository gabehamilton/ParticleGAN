"""DIAGNOSTIC dev wrapper: run the unmodified v3 runners against ANOTHER checkout, outputs only under --out.

usage: dev_cell.py --checkout DIR --task ring8|g1d --recipe NAME --out DIR [--steps N]
Patches (in memory only) common.MASTER / MASTER_COMMIT and the runners' log_path; edits nothing under O/v3.
Cells it writes carry the v3 identity string but live only under the dev tree; they are never fed to selection.
"""
import argparse, subprocess, sys
from pathlib import Path
sys.dont_write_bytecode = True
V3 = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v3")
ap = argparse.ArgumentParser()
ap.add_argument("--checkout", type=Path, required=True)
ap.add_argument("--task", choices=["ring8", "g1d"], required=True)
ap.add_argument("--recipe", required=True)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--steps", type=int)
a = ap.parse_args()
sys.path[:0] = [str(V3), str(V3 / "lib"), str(V3 / "run")]
from lib import common
sha = subprocess.run(["git", "rev-parse", "--short=9", "HEAD"], cwd=a.checkout, capture_output=True, text=True).stdout.strip()
common.MASTER, common.MASTER_COMMIT = a.checkout.resolve(), f"DEV:{sha}"
logs = a.out.parent / "logs"
logs.mkdir(parents=True, exist_ok=True)
argv = ["--recipe", a.recipe, "--out", str(a.out), "--log", f"dev__{a.task}__{a.recipe}"]
if a.steps:
    argv += ["--steps", str(a.steps)]
import run_exact_vector as rev
rev.log_path = lambda name: logs / f"{name}.log"
if a.task == "ring8":
    raise SystemExit(rev.main(["--identity", common.ID_R8A] + argv))
import run_g1d_v3 as g1d
g1d.log_path = rev.log_path
raise SystemExit(g1d.main(argv))

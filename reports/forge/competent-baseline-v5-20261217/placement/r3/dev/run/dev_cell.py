"""ring8 / g1d dev cell (DIAGNOSTIC; selection tasks). Parent only: launches run/vec_child.py as a subprocess (stdout/stderr
-> logs/private/<cell>.log), which runs placement/understand/dev-proto/dev_cell.py UNCHANGED (the v3 runners) with the
write guard, read barrier and read-only telemetry. Step 2: needs <root>/scores/K0.json status PASS. Prints one JSON line
{cell, exit, status, stage, synthetic, cell_json, diagnostic}. Exit 2/3 of the child = INVALID harness; 4 = BLOCKED.

    python -B run/dev_cell.py --task ring8|g1d --arm R3
    python -B run/dev_cell.py --task ring8 --arm R3 --label smoke --root smoke/s1 --steps 100
    tail -f logs/<task>__R3.log
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(devlib.launch("vec"))

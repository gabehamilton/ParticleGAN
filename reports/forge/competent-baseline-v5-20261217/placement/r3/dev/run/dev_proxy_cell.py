"""Proxy dev cell (DIAGNOSTIC; selection task). Parent only: launches run/proxy_child.py as a subprocess (stdout/stderr ->
logs/private/<cell>.log), which runs v4's frozen run_proxy.run with the frozen card and step-C manifest (outputs only
under cells/<cell>/out), the write guard, read barrier and read-only telemetry. Step 1 (R3 and DW). Prints one JSON line.
Exit 2/3 of the child = INVALID harness; 4 = BLOCKED (override refused); other non-zero = ERROR (retry once, --retry).

    python -B run/dev_proxy_cell.py --task proxy --arm R3|DW
    tail -f logs/proxy__R3.log
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(devlib.launch("proxy"))

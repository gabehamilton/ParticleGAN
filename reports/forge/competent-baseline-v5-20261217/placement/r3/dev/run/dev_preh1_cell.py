"""Pre-H1 dev cell (api-line1d-preh1-exact; DIAGNOSTIC; "selection task observed at the v5 readout 2026-12-17").
Parent only: launches run/preh1_child.py (a thin wrapper over the frozen v5 run_preh1 / preh1_host / h1_host code) with
its own dev ledger <root>/logs/preh1-dev-observations.jsonl. The v5 ledger v5/logs/preh1-observations.jsonl must keep
exactly 4 lines and its declared sha256 before and after (else refused / INVALID). Step 2: needs scores/K0.json PASS.

    python -B run/dev_preh1_cell.py --task preh1 --arm R3
    tail -f logs/preh1__R3.log
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(devlib.launch("preh1"))

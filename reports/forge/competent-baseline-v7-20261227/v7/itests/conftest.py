"""v7 phase-A itests (BUILD-v7.md). Interpreter: v6/py.txt + pytest (itests/pt.sh), offline, ``python -B``.

Everything runs in tmp worlds with a local openssl TSA and a fake beacon/draw. No real TSA or drand contact, no draw,
no candidate, no training. Markers: ``slow`` = read-only regeneration of real fixed-budget streams (no model, no
trainer) compared with archived v6 COMPLETE cells.

Session guard: every file under v3, v4, v5, v6, v6.1, policy, placement (size + mtime) and the spent ledgers (sha256),
the current leaderboard pages and superseded/ must be unchanged at the end, and no real v7 output (rule/, commit/,
declarations/*.json, holdout/, runs/, confirmation/, law ledgers, selection records) may exist. Printed as
``v7-itests-guard: ok|CHANGED ...``.
"""
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
V7 = Path(__file__).resolve().parents[1]
for _p in (V7 / "harness" / "lib", V7 / "declarations", V7 / "selection", V7 / "itests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import v7_layout as L  # noqa: E402

EXTRA = (L.O / "leaderboard.md", L.O / "leaderboard.json", *sorted((L.O / "superseded").glob("*")))
REAL_OUTPUTS = (V7 / "rule", V7 / "commit", V7 / "holdout" / "preH", V7 / "holdout" / "H", V7 / "runs", V7 / "confirmation", V7 / "candidates",
                V7 / "declarations" / "manifest.json", V7 / "declarations" / "stream-refs.json",
                V7 / "selection" / "records.json", V7 / "selection" / "selection.json",
                V7 / "logs" / "law-preH-observations.jsonl", V7 / "logs" / "law-H-observations.jsonl",
                V7 / "logs" / "selection-queue.log", V7 / "logs" / "declarations.log", V7 / "preh2", V7 / "selection" / "RESULT-v7.md",
                *[V7 / "logs" / n for n in ("preh1-observations.jsonl", "preh2-observations.jsonl", "holdout-preH-runs.jsonl",
                                             "holdout-H-runs.jsonl", "floor-runs.jsonl", "holdout-preH-admission.log",
                                             "holdout-H-admission.log")], V7 / "holdout" / "logs")
START = L.tree_state(extra=EXTRA)
# item 13 (fix pass 3): the v7 code dirs are stat-guarded too (no edit, no stray file, no __pycache__ during a run),
# and no new top-level entry may appear under v7 (a shell ``eval`` of py.txt once left a file named "=3.8,").
V7_CODE = [V7 / d for d in ("harness", "holdout/lib", "lib", "selection", "declarations", "itests", "owner")]
CODE_START = L.tree_state(roots=V7_CODE)
TOP_START = {p.name for p in V7.iterdir()}
GUARD = {}


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: read-only regeneration of real fixed-budget streams")


def pytest_sessionfinish(session, exitstatus):
    end = L.tree_state(extra=EXTRA)
    ch = L.tree_changes(START, end)
    ch += [f"real v7 output exists: {L.rel(p)}" for p in REAL_OUTPUTS if p.exists()]
    ch += [f"v7 code changed: {k}" for k in L.tree_changes(CODE_START, L.tree_state(roots=V7_CODE))]
    ch += [f"v7 bytecode: {L.rel(p)}" for r in V7_CODE for p in r.rglob("__pycache__")]
    ch += [f"new top-level v7 entry: {n}" for n in sorted({p.name for p in V7.iterdir()} - TOP_START)]
    GUARD["changed"] = ch
    if ch:
        session.exitstatus = 1


def pytest_terminal_summary(terminalreporter):
    ch = GUARD.get("changed")
    terminalreporter.write_line(f"v7-itests-guard: {'ok' if not ch else 'CHANGED ' + ', '.join(ch[:20])}")


@pytest.fixture(scope="session")
def tsa(tmp_path_factory):
    import v7help
    return v7help.LocalTSA(tmp_path_factory.mktemp("tsa"))

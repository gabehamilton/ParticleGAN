"""v5 build tests (itests): no bytecode; the FIXTURE checkout is the read-only v5 execution checkout
wt-candidate-v5 @ db0d8cd53 (clean), configured explicitly BEFORE any v5 module beyond common is imported (critique
I6: under no policy, lib/common.py configures the stage-P checkout wt-candidate-v4 at import).

Every law trained, scored or admitted here is SYNTHETIC (tests/synhelp.py) or an archived v4/v3 cell re-scored read
only. Nothing here runs a candidate cell, an anchor, run_preh1 on the real law, or anything on H1. These tests are
verification only: they are not bound at step B or C (critique I11).
"""
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

V5 = Path(__file__).resolve().parents[1]
O = V5.parent
W = O.parent.parent / "work"
C4 = "38ce16c398dbad0b1f88e8718cdf923e853f45ae"
C5 = "db0d8cd532ef845076cd5a343724a823ad703f6a"
WT4, WT5 = W / "wt-candidate-v4", W / "wt-candidate-v5"

for _p in (V5 / "tests", V5 / "selection", V5 / "declarations", V5 / "preh1", V5 / "controls", V5 / "run",
           V5 / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

FIXTURE = (str(WT5), C5, common.source_sha256(WT5))
common.configure(*FIXTURE)
common.ensure_master_on_path()


def pytest_configure(config):
    config.addinivalue_line("markers", "frozen: needs the v5 step-C manifest (skipped before the freeze)")
    config.addinivalue_line("markers", "slow: re-scores archived cells or starts fresh processes")


def pytest_collection_modifyitems(config, items):
    if (V5 / "declarations" / "manifest.json").exists():
        return
    skip = pytest.mark.skip(reason="v5 step C not done (declarations/manifest.json absent)")
    for item in items:
        if "frozen" in item.keywords:
            item.add_marker(skip)


def _snapshot():
    """sha256 of every json/py/md/sha256/jsonl file of the read-only archives and the stage-P tree, the current
    leaderboard and the superseded copies (the itests must leave all of them byte for byte)."""
    out = {}
    for root in (O / "v3", O / "v4", O / "policy", O / "superseded", V5 / "preh1"):
        for p in sorted(root.rglob("*")) if root.is_dir() else []:
            if p.is_file() and p.suffix in (".json", ".py", ".md", ".sha256", ".jsonl"):
                out[str(p)] = common.sha256_file(p)
    for p in (O / "leaderboard.md", O / "leaderboard.json"):
        out[str(p)] = common.sha256_file(p) if p.exists() else None
    return out


def _git_status(tree):
    import subprocess
    return subprocess.run(["git", "-C", str(tree), "status", "--porcelain", "--ignored=no"], capture_output=True,
                          text=True, check=True).stdout


@pytest.fixture(scope="session", autouse=True)
def archives_unchanged():
    state = lambda: (_snapshot(), (V5 / "confirmation").exists(),  # noqa: E731
                     common.sha256_file(common.PREH1_LEDGER) if common.PREH1_LEDGER.exists() else None)
    before = state()
    yield
    assert state() == before, "an archived v3/v4/policy/stage-P file, the leaderboard, the pre-H1 ledger or the H1 lock changed"
    for tree in (WT4, WT5):
        assert _git_status(tree) == "", f"{tree} is not clean after the itests"

"""Test session hygiene and the fixture checkout.

* Never write bytecode (v4 modules or the read-only checkout the tests import); pt runs also pass `python -B`.
* lib/common.py reads the declared execution checkout only from the frozen policy (O/policy/policy-calibrated-v4.json,
  bound by the step-B manifest; no environment override). The tests never use it: this conftest imports common and
  configures the FIXTURE checkout explicitly (the read-only master 0.18.1 worktree W/wt-master-0181 at 03ab6ad13 with
  its computed source digest) before any test module imports it. Fresh-process tests pass FIXTURE to
  common.configure themselves.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True

V4 = Path(__file__).resolve().parents[1]
W = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work")
FIXTURE_CHECKOUT = W / "wt-master-0181"
FIXTURE_COMMIT = "03ab6ad137bbc519f9ebe3217d55690718a15888"

if str(V4 / "lib") not in sys.path:
    sys.path.insert(0, str(V4 / "lib"))
import common  # noqa: E402

FIXTURE = (str(FIXTURE_CHECKOUT), FIXTURE_COMMIT, common.source_sha256(FIXTURE_CHECKOUT))
common.configure(*FIXTURE)


def pytest_configure(config):
    """Register `slow` (declared 20000-step capacity fits, fresh processes); deselect with -m "not slow"."""
    config.addinivalue_line("markers", "slow: runs a declared 20000-step capacity fit or a fresh process")

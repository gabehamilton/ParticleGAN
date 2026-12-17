"""H1-path parity: the v4 H1-path tests, BYTE COPIES of v4/tests/test_{capacity,exact_eval,gap_v3,h1_host,line3_law,
tables}.py, run unchanged against the v5 modules (critique I5; task: H1 outputs byte-identical).

Placed in v5/h1tests/ so each test's ``Path(__file__).resolve().parents[1]`` is v5: they import v5/lib and
v5/controls and write their logs to v5/logs (never into v4). Fixture checkout and markers are v4's conftest's
(wt-master-0181 @ 03ab6ad13). Two harness additions, both read-only:
  * test_h1_host loads ``V3/run/run_h1.py``; v5 has no run_h1 in stage P (adding one would create a second H1 lock),
    so that one path is redirected to the bound v4/run/run_h1.py (refusal/preflight paths only, as in v4). Its lock
    resolves to common.V4 / "confirmation" = v5/confirmation, which must not exist after the run.
  * every module under test is imported from v5 first; v4/lib is appended (not prepended) so run_h1 cannot shadow
    them, and at session end every module under test must have been loaded from v5.
"""
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True

V5 = Path(__file__).resolve().parents[1]
V4 = V5.parent / "v4"
W = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work")
FIXTURE_CHECKOUT = W / "wt-master-0181"
FIXTURE_COMMIT = "03ab6ad137bbc519f9ebe3217d55690718a15888"
UNDER_TEST = ("common", "exact_eval", "line3_law", "tables", "gap_v3", "h1_host", "served_pins", "capacity")

for _p in (V5 / "lib", V5 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

FIXTURE = (str(FIXTURE_CHECKOUT), FIXTURE_COMMIT, common.source_sha256(FIXTURE_CHECKOUT))
common.configure(*FIXTURE)
common.ensure_master_on_path()
for _m in UNDER_TEST:             # load every module under test from v5 before anything can shadow it
    __import__(_m)
# run_h1 (v4) inserts v4/lib at the FRONT of sys.path unless it is already present; append it at the END so v5 wins
# and only v4-only selection modules (rank_v4, score_cells) can resolve from v4 (reported at session end).
if str(V4 / "lib") not in sys.path:
    sys.path.append(str(V4 / "lib"))

_orig_spec = importlib.util.spec_from_file_location


def _spec(name, location=None, *a, **k):
    if name == "run_h1" and Path(location) == V5 / "run" / "run_h1.py" and not Path(location).exists():
        location = V4 / "run" / "run_h1.py"
    return _orig_spec(name, location, *a, **k)


importlib.util.spec_from_file_location = _spec


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: runs a declared 20000-step capacity fit or a fresh process")


def pytest_sessionfinish(session, exitstatus):
    bad = {m: sys.modules[m].__file__ for m in UNDER_TEST if m in sys.modules
           and not Path(sys.modules[m].__file__).resolve().is_relative_to(V5)}
    missing = [m for m in UNDER_TEST if m not in sys.modules]
    from_v4 = sorted(n for n, m in list(sys.modules.items())
                     if getattr(m, "__file__", None) and Path(m.__file__).resolve().is_relative_to(V4))
    confirmation = (V5 / "confirmation").exists()
    print(f"\nh1-parity: modules from v5: {not bad} {bad or ''}; not loaded: {missing}; "
          f"v5/confirmation exists: {confirmation}; loaded from v4 (read-only): {from_v4}")
    if bad or confirmation:
        session.exitstatus = 1

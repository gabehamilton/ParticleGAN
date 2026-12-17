"""v5 test session: no bytecode; the FIXTURE checkout is the read-only candidate checkout wt-candidate-v4 @ 38ce16c39
(clean), configured explicitly before any test module imports v5 code. lib/common.py would otherwise read the
checkout from the v5 policy or the bound pre-H1 step-B manifest; neither exists while these tests run.

Every law used to train, score against thresholds or admit here is SYNTHETIC (tests/synhelp.py). The declared pre-H1
law is only re-drawn (preh1_draw --check), compared parameter by parameter, sampled for the sampler differential and
passed to guards that refuse before evaluating.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True

V5 = Path(__file__).resolve().parents[1]
W = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work")
FIXTURE_CHECKOUT = W / "wt-candidate-v4"
FIXTURE_COMMIT = "38ce16c398dbad0b1f88e8718cdf923e853f45ae"

for _p in (V5 / "lib", V5 / "run", V5 / "controls", V5 / "preh1"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

FIXTURE = (str(FIXTURE_CHECKOUT), FIXTURE_COMMIT, common.source_sha256(FIXTURE_CHECKOUT))
common.configure(*FIXTURE)
common.ensure_master_on_path()


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: a declared 20000-step capacity fit on a synthetic law")

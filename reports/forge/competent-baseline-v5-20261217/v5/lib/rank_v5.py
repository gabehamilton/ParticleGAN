"""rank_v5: the v5 selection rule (SPEC-v5 section 9) on top of rank_v3 (byte-identical copy, unchanged).

competent = exact sustained PASS on api-ring8-acquire-exact AND robust PASS on api-gaussian1d-acquisition-v3 AND exact
sustained PASS on api-line1d-proxy-exact ("selection task: observed at the v4 readout 2026-12-16") AND exact sustained
PASS on api-line1d-preh1-exact (pre-registered, receipt edf07c7d). The order is rank_v3's, unchanged, with the gating
tuple widened to four identities: any gating numerical FAIL/DIVERGED -> False; else ring8-acquire BLOCKED+INELIGIBLE
-> INELIGIBLE; else any gating cell not COMPLETE (a plan-(b) NOT_RUN pre-H1 cell included) -> None; else all PASS ->
True. Ties: endpoint dominance on complete 4-vectors within cohort groups, smallest max_t v1, DEFAULT_RECIPE, name.
"""
from __future__ import annotations

import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import common  # noqa: E402
import rank_v3  # noqa: E402

POLICY_ID = "competent_baseline_v5"
GATING = (common.ID_R8A, common.ID_G1D, common.ID_PROXY, common.ID_PREH1)
INELIGIBLE = rank_v3.INELIGIBLE
V3_PLACE = "master 0.18.1"
PASS_REASON = "exact sustained PASS (ring8 acquire, proxy, pre-H1) and robust PASS (gaussian1d)"


def checkout_label():
    return (f"the candidate checkout {common.MASTER_COMMIT} (master 0.18.1 presets + t4_nash_v3_placement + "
            "t4_nash_v3_placement_v2)" if common.MASTER_COMMIT else "the declared candidate checkout")


def competent(cells, gating=GATING):
    """(True|False|None|"INELIGIBLE", reason) from {identity: cell record} over ``gating`` (rank_v3 order)."""
    cells = {t: (cells or {}).get(t) or {} for t in gating}
    fails = [t for t, c in cells.items() if c.get("status") == "COMPLETE" and c.get("verdict") == "FAIL"]
    diverged = [f"DIVERGED (non-finite served output) on {t} at update {c.get('diverged_step')}"
                for t, c in cells.items() if c.get("status") == "DIVERGED" and c.get("verdict") == "FAIL"]
    if fails or diverged:
        return False, "; ".join((["FAIL on " + ", ".join(fails)] if fails else []) + diverged)
    r8a = cells[common.ID_R8A]
    if r8a.get("status") == "BLOCKED" and r8a.get("eligibility") == INELIGIBLE:
        rest = [f"{t}: {c.get('status') or 'NOT_RUN'}" for t, c in cells.items()
                if t != common.ID_R8A and c.get("status") != "COMPLETE"]
        return INELIGIBLE, (f"INELIGIBLE: {common.ID_R8A} BLOCKED on a declared served-law configuration "
                            f"({r8a.get('ineligible_short') or 'config-class pin failure'}); outside the pure-atom "
                            "cohort, excluded from the competence determination"
                            + (f"; other gating cells (not counted): {'; '.join(rest)}" if rest else ""))
    other = [f"{t}: {c.get('status') or 'NOT_RUN'}" for t, c in cells.items() if c.get("status") != "COMPLETE"]
    if other:
        return None, "not determined (" + "; ".join(other) + ")"
    if all(c.get("verdict") == "PASS" for c in cells.values()):
        return True, PASS_REASON
    return False, "verdict not PASS"


def _relabel(value):
    if isinstance(value, str):
        return value.replace(V3_PLACE, checkout_label())
    if isinstance(value, dict):
        return {k: _relabel(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_relabel(v) for v in value]
    return value


def select(cands, default_recipe=common.DEFAULT_RECIPE_EXPECTED):
    out = rank_v3.select(cands, default_recipe=default_recipe, gating=GATING)
    for key in ("headline", "h1"):
        if key in out:
            out[key] = _relabel(out[key])
    out["policy_id"] = POLICY_ID
    out["gating"] = list(GATING)
    return out


def pareto_layers(rows):
    return rank_v3.pareto_layers(rows, GATING)

"""rank_v7 (SPEC-v7 §7, §8): dev floor -> pre-H -> H; declared preference order breaks pre-H ties; no margin tie-break.

Inputs are scored cell records ({status, verdict, terminal_passes}); nothing else is read, so margins (recorded by
score_cells_v7) cannot gate, order or select. r4 (calibration) is never passed here.

Order:
 0. integrity -> INVALID: any INVALID cell (any runner, any phase); a COMPLETE PASS cell without 5/5 terminal passes;
    a pre-H cell of a candidate that did not survive the floor; an H cell of a non-selected candidate; H_NOT_RUN after
    an H START. r4's statuses arrive in ``integrity_statuses``: an INVALID r4 cell makes the selection INVALID (the
    stream, host and evaluator are shared, so a broken r4 cell means the shared integrity is broken). This is the one
    exception to "r4 cannot select or reject" (ERRATA-v7 E2); r4's verdicts are never read.
 1. floor per candidate: any FAIL or DIVERGED -> DEV_FLOOR_FAIL (dropped, no holdout touched); all six COMPLETE PASS ->
    survivor; otherwise floor-undetermined. Any floor-undetermined candidate -> UNDETERMINED (owner decision; not
    skipped, because skipping it would let availability pick the candidate). No survivor -> NO_CANDIDATE.
 2. pre-H holdout not ADMITTED (NOT_ADMITTED, NO_LAW, beacon/TSA failure, or no status while a pre-H cell exists) ->
    BLOCKED (no re-draw); a missing status is never read as ADMITTED.
 3. pre-H: walk survivors in FC preference order. PASS (COMPLETE, verdict PASS, 5/5 terminal passes) -> SELECTED
    unless an earlier-preferred survivor is undetermined (-> UNDETERMINED); COMPLETE FAIL or DIVERGED -> next. None
    passes -> PREH_FAIL.
 4. H (selected candidate only): an H cell exists -> it is ranked (H status must be ADMITTED, else BLOCKED): COMPLETE
    PASS 5/5 -> H_CONFIRMED; COMPLETE FAIL or DIVERGED -> H_FAIL; otherwise UNDETERMINED. No H cell: owner declined and
    no H START -> H_NOT_RUN; H holdout refused -> BLOCKED; else (E22) with the selection receipt's H run deadline:
    before it -> H_PENDING, after it -> H_LAPSED (non-confirmation); without one (pre-H stage) SELECTED_PRE_H.
    E26: an H START/RERUN or H cell at or after the H run deadline (``h_late``) -> H_LAPSED (final), never
    H_CONFIRMED/H_FAIL. A published ABANDONED holdout (a named failure of the holdout object after R*) -> ABANDONED,
    its own final non-confirmation (not BLOCKED: no owner decision can lift it).
"""
from __future__ import annotations

TERMINAL = 5
POLICY_ID = "competent_baseline_v7"
CEILING = ("Confirmation evidence on one seed-0 path only: pre-H and H are two post-commitment draws from one family, "
           "host and initialization, not independent trials; not qualification, adoption or default-recipe evidence "
           "without accepted calibration and independent confirmation. Disclosed residual risks (ERRATA-v7 E25): "
           "owner files unauthenticated, arm counts self-reported, FC scope disclosed and gated, pre-stamping of "
           "several FCs or decisions undefended.")
RULE = ("dev floor (weight zero) -> pre-H (5/5 terminal passes; declared preference order; no margin tie-break) -> H "
        "(selected candidate once)")
HEADLINES = {
    "H_CONFIRMED": "{sel} passed pre-H and H (two post-commitment draws from one family, host and initialization; "
                   "not independent trials). " + CEILING,
    "H_FAIL": "{sel} passed pre-H and failed H. No retune; H spent; this does not rank {sel} against r4.",
    "H_NOT_RUN": "SELECTED_PRE_H: {sel} passed pre-H; the owner declined H (H retired). " + CEILING,
    "SELECTED_PRE_H": "SELECTED_PRE_H: {sel} passed pre-H; H not yet run. " + CEILING,
    "H_PENDING": "SELECTED_PRE_H, H_PENDING: {sel} passed pre-H; no H result yet, within the declared H run deadline. "
                 + CEILING,
    "H_LAPSED": "SELECTED_PRE_H, H_LAPSED: {sel} passed pre-H; no H result by the declared H run deadline "
                "(final non-confirmation). " + CEILING,
    "ABANDONED": "ABANDONED ({why}): a holdout object failed after R*; final non-confirmation (no rerun, no re-draw).",
    "PREH_FAIL": "No committed candidate passed pre-H; pre-H spent; a new candidate needs new holdouts.",
    "NO_CANDIDATE": "No committed candidate survived the dev floor; no holdout touched.",
    "UNDETERMINED": "Not determined ({why}); owner decision only, nothing repaired.",
    "BLOCKED": "BLOCKED ({why}); owner decision only, no re-draw.",
    "INVALID": "INVALID ({why}); nothing is published as a selection.",
}


def is_pass(c):
    return bool(c) and c.get("status") == "COMPLETE" and c.get("verdict") == "PASS" \
        and c.get("terminal_passes") == TERMINAL


def is_fail(c):
    return bool(c) and ((c.get("status") == "COMPLETE" and c.get("verdict") == "FAIL") or c.get("status") == "DIVERGED")


def _out(status, sel=None, why="", **kw):
    return dict(policy_id=POLICY_ID, rule=RULE, status=status, selected=sel,
                headline=HEADLINES[status].format(sel=sel, why=why), **kw)


UNANSWERED = "UNANSWERED"          # a cell, holdout check or reference that never answered by the stage deadline
PARSED_FINAL = ("INVALID", "ABANDONED", "H_FAIL", "PREH_FAIL", "H_NOT_RUN", "NO_CANDIDATE", "BLOCKED")


def select(order, floor, preh, h=None, *, unanswered=(), **kw):
    """E37, E60: ``unanswered`` (checks that never answered by the stage deadline, r4's included) turns every outcome
    that is not in PARSED_FINAL into UNDETERMINED with the reason: nothing is selected or confirmed while an integrity
    check has no answer (H_LAPSED too: it publishes the pre-H selection). A BLOCKED caused only by an unanswered holdout
    check is not a parsed answer."""
    s = _select(order, floor, preh, h, **kw)
    mute_check = UNANSWERED in (kw.get("holdout") or {}).values()
    if unanswered and (s["status"] not in PARSED_FINAL or (s["status"] == "BLOCKED" and mute_check)):
        return _out("UNDETERMINED", why=f"no answer by the stage deadline from {sorted(unanswered)} (transient "
                                        "failure; final non-confirmation)", preference_order=list(order))
    return s


def _select(order, floor, preh, h=None, *, floor_ids, holdout=None, h_decision=None, h_started=False,
            integrity_statuses=(), h_pending=None, h_late=False):
    """order: FC preference order; floor: {name: {identity: cell}}; preh/h: {name: cell}; holdout: {preH, H} draw /
    admission status ('ADMITTED' or a refusal label; missing is not ADMITTED); h_started: the H ledger has a START."""
    holdout, h = holdout or {}, {n: c for n, c in (h or {}).items() if c}
    preh = {n: c for n, c in (preh or {}).items() if c}
    cells = [c for n in order for c in (*(floor.get(n) or {}).values(), preh.get(n), h.get(n)) if c]
    invalid = sorted({s for s in [c.get("status") for c in cells] + list(integrity_statuses) if s == "INVALID"})
    if invalid:
        return _out("INVALID", why="an INVALID cell (integrity is shared across runners and phases)",
                    preference_order=list(order))
    odd = [c for c in cells if c.get("status") == "COMPLETE" and c.get("verdict") == "PASS"
           and c.get("terminal_passes") != TERMINAL]
    if odd:
        return _out("INVALID", why="a COMPLETE PASS cell without 5/5 terminal passes (inconsistent score)",
                    preference_order=list(order))
    labels, survivors, und = {}, [], []
    for n in order:
        fc = floor.get(n) or {}
        row = [fc.get(i) for i in floor_ids]
        if any(is_fail(c) for c in row):
            labels[n] = "DEV_FLOOR_FAIL"
        elif all(is_pass(c) for c in row):
            labels[n] = "FLOOR_PASS"
            survivors.append(n)
        else:
            labels[n] = "FLOOR_UNDETERMINED"
            und.append(n)
    base = dict(preference_order=list(order), floor=labels, survivors=survivors)
    if und:
        return _out("UNDETERMINED", why=f"dev floor not determined for {und}", **base)
    if not survivors:
        return _out("NO_CANDIDATE", **base)
    stray = sorted(n for n in preh if n not in survivors)
    if stray:
        return _out("INVALID", why=f"pre-H cell for a candidate that did not survive the floor: {stray}", **base)
    if holdout.get("preH") == "ABANDONED":
        return _out("ABANDONED", why="pre-H holdout", **base)
    if preh and holdout.get("preH") != "ADMITTED":
        return _out("BLOCKED", why=f"pre-H {holdout.get('preH', 'status missing')}", **base)
    if holdout.get("preH") not in (None, "ADMITTED"):
        return _out("BLOCKED", why=f"pre-H {holdout['preH']}", **base)
    passers = [n for n in survivors if is_pass(preh.get(n))]
    base["passers"] = passers
    sel = None
    for n in survivors:
        c = preh.get(n)
        if is_pass(c):
            sel = n
            break
        if not is_fail(c):
            return _out("UNDETERMINED", why=f"pre-H cell of {n} is {(c or {}).get('status', 'NOT_RUN')}", **base)
    if sel is None:
        return _out("PREH_FAIL", **base)
    base["tie_break"] = "declared preference order" if len(passers) > 1 else None
    stray = sorted(n for n in h if n != sel)
    if stray:
        return _out("INVALID", sel, why=f"H cell for a non-selected candidate: {stray}", **base)
    c = h.get(sel)
    if holdout.get("H") == "ABANDONED":
        return _out("ABANDONED", sel, why="H holdout", **base)
    if h_late:
        return _out("H_LAPSED", sel, why="H started or finished at or after the H run deadline", **base)
    if not c:
        if h_decision == "H_NOT_RUN":
            if h_started:
                return _out("INVALID", sel, why="H_NOT_RUN recorded after an H START", **base)
            return _out("H_NOT_RUN", sel, **base)
        if holdout.get("H") not in (None, "ADMITTED", "NOT_DRAWN"):
            return _out("BLOCKED", sel, why=f"H {holdout['H']}", **base)
        if h_pending is not None:
            return _out("H_PENDING" if h_pending else "H_LAPSED", sel, **base)
        return _out("SELECTED_PRE_H", sel, **base)
    if holdout.get("H") != "ADMITTED":
        return _out("BLOCKED", sel, why=f"H {holdout.get('H', 'status missing')}", **base)
    if is_pass(c):
        return _out("H_CONFIRMED", sel, **base)
    if is_fail(c):
        return _out("H_FAIL", sel, **base)
    return _out("UNDETERMINED", sel, why=f"H cell is {c.get('status')}", **base)

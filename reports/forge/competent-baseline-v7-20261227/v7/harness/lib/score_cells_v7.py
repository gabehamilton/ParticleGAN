"""score_cells_v7 (SPEC-v7 §6-8): v7 records from per-attempt cell scores.

A per-cell numerical score (status, verdict, terminal_passes, v1, v1_e, stream facts, per-check shas) comes from an
injected ``scorer(identity, cell_dir)``. Phase A ships no real scorer binding (BUILD-v7.md, open items O2/O3): the dev
floor needs the v6 scorers through v7 wrappers, the holdouts need a v7 host bound to the drawn law. This module adds
only the v7 rules on top:

* stream label vs the fixed-budget reference (stream_v7.label), always: INCOMPLETE / INVALID (kept with its
  ``underlying`` score, never silently demoted) / BLOCKED; a DIVERGED cell keeps DIVERGED (a numerical FAIL) only if
  its consumed prefix matches the reference; BLOCKED/INVALID beat DIVERGED. The host receipt recipe must be the FC
  recipe (name + core sha), else INVALID.
* attempts: one COMPLETE cell is binding; a second COMPLETE cell with a different content hash -> INVALID; a rerun
  must reproduce every check the earlier attempt wrote (consumed prefix) -> else INVALID; holdout attempts beyond the
  ledger's START + approved RERUN lines -> INVALID.
* margin (v1 second element, largest class-aware exceedance, 1 - e) recorded for every pre-H and H cell of every
  runner, in ``margins`` only; rank_v7 never sees it.
* r4 cells go to ``calibration`` (never ranked; integrity shared).
* labels carried verbatim from FC (delta, parent, arm counts, predictions sha) + the floor and r4 labels.
"""
from __future__ import annotations

import math

import rank_v7 as R
import stream_v7 as S
import v7_layout as L

SCHEMA = "competent-baseline-v7-records-v1"
RERUN_FROM = ("ERROR", "INCOMPLETE")        # = ledger_v7.RERUN_FROM (no import: scoring stays ledger-free)
MAX_ATTEMPTS = 3                            # 1 + run_preh2.MAX_RERUNS / floor_v7.MAX_RERUNS
PHASES = ("floor", "preH", "H")
# what a host receipt can claim about its run (E59); any recipe block, named or not, has a core sha
CLAIMS = ("recipe_core_sha256", "initial_models", "completed_updates")
FLOOR_LABEL = "dev floor: selection-contaminated (spent identity; weight zero; never evidence)"
R4_LABEL = ("calibration reference only: cannot select or reject; H_FAIL does not rank a candidate against r4; "
            "r4 is selection-contaminated (v6 statements 1-3)")
MARGIN_NOTE = "recorded only: never a gate, an order or a tie-break; 'smaller e predicts H' is not claimed"


def margin(raw):
    v1, e = raw.get("v1"), raw.get("v1_e")
    ok = isinstance(e, (int, float)) and math.isfinite(e)
    return dict(v1_second=(v1[1] if isinstance(v1, (list, tuple)) and len(v1) > 1 else None),
                max_exceedance=e if ok else None, one_minus_e=(1.0 - e) if ok else None)


def score_cell(raw, ref, *, phase, consumption=(), expect=None):
    """Stream label always runs (a DIVERGED cell on its consumed prefix), except on an ERROR/INCOMPLETE attempt that
    left no terminal number and whose host receipt claims nothing (missing, or the host failed while building the run:
    every CLAIMS fact is absent or 0; E56, E59); BLOCKED and INVALID beat DIVERGED and keep the
    ``underlying`` score. ``expect`` {name, recipe_core_sha256} binds the host receipt's recipe to FC (else INVALID)."""
    st = raw.get("status")
    facts = raw.get("facts") or {}
    rec = dict(identity=raw.get("identity"), recipe=raw.get("recipe"), phase=phase, status=st,
               verdict=raw.get("verdict"), terminal_passes=raw.get("terminal_passes"))
    if st in RERUN_FROM and raw.get("terminal_passes") is None and all(facts.get(k) in (None, 0) for k in CLAIMS):
        lab, probs, expect = S.INCOMPLETE, ["no result and no run identity: nothing to bind"], None      # E56, E59
    elif ref is None:          # no bound stream reference (holdout before its stream-ref receipt): never a number
        lab, probs = S.INVALID, ["no bound stream reference for this identity"]
    else:
        lab, probs = S.label(facts, ref, consumption_problems=consumption, diverged=(st == "DIVERGED"))
    if expect is not None and lab != S.BLOCKED and (facts.get("recipe_core_sha256") != expect["recipe_core_sha256"]
                                                     or facts.get("recipe_name") != expect["name"]):
        lab, probs = S.INVALID, [*probs, "host receipt recipe is not the FC recipe (name / core sha)"]
    rec["stream"] = dict(label=lab, problems=probs)
    under = dict(status=st, verdict=raw.get("verdict"), terminal_passes=raw.get("terminal_passes"))
    if lab == S.BLOCKED:
        rec.update(status="BLOCKED", verdict=None, underlying=under)
    elif lab == S.INVALID:
        rec.update(status="INVALID", verdict=None, underlying=under)
    elif lab == S.INCOMPLETE and st == "COMPLETE":
        rec.update(status="INCOMPLETE", verdict=None, underlying=under)
    if phase == "floor":
        rec["label"] = FLOOR_LABEL
    return rec


def rerun_problems(prior, later):
    """Every check the earlier attempt wrote must be byte-equal (step and sha) in the rerun. A rerun that itself ended
    ERROR/INCOMPLETE is compared on the checks it wrote: killed earlier than its predecessor is no mismatch (E59)."""
    a = {int(c["step"]): c["sha256"] for c in prior.get("checks") or []}
    b = {int(c["step"]): c["sha256"] for c in later.get("checks") or []}
    partial = str(later.get("status")).upper() in RERUN_FROM
    return [f"check {s}: rerun differs from the consumed prefix" for s in sorted(a)
            if b.get(s) != a[s] and not (partial and s not in b)]


def resolve(attempts, ref, *, phase, allowed=None, consumption=(), expect=None):
    """Binding record of one (recipe, identity) from its ordered attempts. Holdout cells need ``allowed`` (ledger
    START + approved RERUN lines); None is not unlimited."""
    if not attempts:
        return dict(status="NOT_RUN", verdict=None, phase=phase)
    probs = []
    if phase != "floor" and type(allowed) is not int:
        probs.append("holdout cell without a ledger allowance")
    elif allowed is not None and len(attempts) > allowed:
        probs.append(f"{len(attempts)} attempts > {allowed} ledger starts/approved reruns")
    if len(attempts) > MAX_ATTEMPTS:
        probs.append(f"{len(attempts)} attempts > 1 + {MAX_ATTEMPTS - 1} reruns")
    for a in attempts[:-1]:    # floor_v7.rerun_check's on-disk rule, re-applied at scoring
        if str(a.get("status")).upper() not in RERUN_FROM or a.get("terminal_passes") is not None:
            probs.append(f"an earlier attempt is {a.get('status')} (terminal {a.get('terminal_passes')}): only "
                         f"{RERUN_FROM} with no terminal number may be rerun")
    if phase != "floor":
        probs += ["holdout COMPLETE attempt without a content hash (cell.json + host receipt)"
                  for a in attempts if a.get("status") == "COMPLETE" and not a.get("content_sha256")]
    for k, y in enumerate(attempts):       # every earlier attempt: an empty one between two hides no mismatch (E59)
        for x in attempts[:k]:
            probs += rerun_problems(x, y)
    done = [a for a in attempts if a.get("status") == "COMPLETE"]
    if len({a.get("content_sha256") for a in done}) > 1:
        probs.append("two COMPLETE cells with different content hashes")
    binding = done[0] if done else attempts[-1]
    rec = score_cell(binding, ref, phase=phase, consumption=consumption, expect=expect)
    rec["attempts"] = len(attempts)
    if probs:
        under = {k: rec.get(k) for k in ("status", "verdict", "terminal_passes")}
        rec.update(status="INVALID", verdict=None, underlying=under, attempt_problems=probs)
    if phase != "floor" and binding.get("status") == "COMPLETE":
        rec["_margin"] = margin(binding)
    return rec


def labels_from_fc(fc):
    out = {}
    for c in fc["candidates"]:
        out[c["name"]] = dict(parent=c["parent"], delta=c["delta"], commit=c["commit"],
                              recipe_dict_sha256=c["recipe_dict_sha256"], predictions_sha256=c["predictions_sha256"],
                              arms=f"{c['arms']} dev arms (field total {fc['arm_counts']['total']}, discarded "
                                   f"{fc['arm_counts']['discarded']}; self-reported, not verifiable); unequal tuning budgets")
    return out


def reselect(fc, records, *, with_h=True):
    """rank_v7.select from bound records (the floor commit and selection receipt recompute through this)."""
    order, cells = fc["preference_order"], records["cells"]
    cal = (records.get("calibration") or {}).get("cells") or {}
    phases = ("floor", "preH", "H") if with_h else ("floor", "preH")
    r4_status = [c.get("status") for p in phases for c in (cal.get(p) or {}).values()]
    return R.select(order, cells.get("floor") or {}, {n: v.get("preH") for n, v in (cells.get("preH") or {}).items()},
                    {n: v.get("H") for n, v in (cells.get("H") or {}).items()} if with_h else {},
                    floor_ids=S.FLOOR, holdout=records.get("holdout"),
                    h_decision=records.get("h_decision") if with_h else None,
                    h_started=bool(records.get("h_started")) if with_h else False, integrity_statuses=r4_status,
                    h_pending=records.get("h_pending") if with_h else None,
                    h_late=bool(records.get("h_late")) if with_h else False,
                    unanswered=records.get("unanswered") or ())


def score_all(*, fc, fc_sha256, refs, attempts, holdout=None, h_decision=None, h_started=False, consumption=None,
              allowed=None, h_pending=None, h_late=False, unanswered=(), floor=None):
    """attempts: {phase: {recipe: {identity: [raw attempt, ...]}}} (floor identities; 'preH'/'H' for holdouts);
    consumption: {recipe: {identity: [problems]}} (step C); allowed: {phase: {recipe: int}} (ledger). An attempt None or
    a reference UNANSWERED did not answer (records_v7.answered; its label is in ``unanswered``).
    floor: the frozen floor cells {recipe: {identity: cell}}, used as they are (records_v7.frozen_floor)."""
    consumption, allowed = consumption or {}, allowed or {}
    order, r4 = fc["preference_order"], fc["calibration_reference"]["name"]
    expect = {c["name"]: dict(name=c["name"], recipe_core_sha256=c["recipe_core_sha256"])
              for c in [*fc["candidates"], fc["calibration_reference"]]}
    blocks, margins = {p: {} for p in PHASES}, {p: {} for p in ("preH", "H")}
    blocks["floor"].update(floor or {})
    for phase in PHASES if floor is None else PHASES[1:]:
        ids = S.FLOOR if phase == "floor" else (phase,)
        for name in [*order, r4]:
            row = {}
            for ident in ids:
                att = ((attempts.get(phase) or {}).get(name) or {}).get(ident) or []
                if not att and phase != "floor":
                    continue
                if None in att or refs[ident] == R.UNANSWERED:       # E60: an unread cell is not scored
                    row[ident] = dict(identity=ident, recipe=name, phase=phase, status=R.UNANSWERED, verdict=None)
                    continue
                rec = resolve(att, refs[ident], phase=phase, allowed=(allowed.get(phase) or {}).get(name),
                              consumption=(consumption.get(name) or {}).get(ident, ()), expect=expect[name])
                m = rec.pop("_margin", None)
                if m is not None:
                    margins[phase][name] = m
                row[ident] = rec
            if row:
                blocks[phase][name] = row
    cand = {p: {n: v for n, v in blocks[p].items() if n != r4} for p in PHASES}
    calibration = {p: blocks[p].get(r4) for p in PHASES if blocks[p].get(r4)}
    out = dict(schema=SCHEMA, field_commit_sha256=fc_sha256, preference_order=order, cells=cand,
               calibration=dict(recipe=r4, label=R4_LABEL, cells=calibration), margins=margins,
               holdout=dict(holdout or {}), h_decision=h_decision, h_started=bool(h_started), h_pending=h_pending,
               h_late=bool(h_late))
    if unanswered:
        out["unanswered"] = sorted(set(unanswered))
    sel = reselect(fc, out)
    labels = dict(candidates=labels_from_fc(fc), r4=R4_LABEL, floor=FLOOR_LABEL, ceiling=R.CEILING,
                  margin=MARGIN_NOTE)
    out.update(selection=sel, selection_digest=L.json_sha256(sel), labels=labels)
    bad = L.absolute_paths(out)
    if bad:
        raise L.Refused(f"absolute paths in records: {bad}")
    return out

"""rank_v3: exceedance, check keys, verdicts, interval order, Pareto layers and the selection rule (policy v3).

Binding: D2 (class-aware exceedance with the canonical-witness zero point), D4 (exact sustained PASS for pure-atom
cohorts; robust_pass raises on atom cohorts; exact5 on a continuous cohort is INVALID; v1 and the binding gate beside
every exact verdict; the continuous robust pass is a competent-baseline rule with no Forge parity), ruling 3 (exact
scoring replaces atom resampling), D7 (ring8 acquire gating, hold stability only, recipe named explicitly).
Spec: v3/SPEC-A.md section 5.2.

Claims read "this seed-0 training path": uncertainty is within-window movement (atoms) or eval-draw resampling
(continuous), never retrain variance.

Amendment B-1: INELIGIBLE (candidate level): a BLOCKED gating pure-atom cell whose pin failure is a declared
served-law configuration (DV12/latent perturbation, routed row control, non-particle prior, output postprocessing) is
outside the cohort: excluded from the competence determination and listed in the scope line, never FAIL and never
undetermined. A runtime pin failure (membership, served state, serve call) stays BLOCKED and leaves competence
undetermined. score_cells decides the cell's ``eligibility``; ``competent`` returns the distinct value "INELIGIBLE";
``select`` and ``pareto_layers`` set such candidates apart.
Fixer (B-1): the INELIGIBLE reason names a non-COMPLETE other gating cell (shown, not counted); ``select`` must be
given the whole frozen field (score_cells.score_all binds declarations/step-B/candidates.json; a frozen candidate
with no cell is undetermined). A master build refusal of a routed-row recipe (extension awaiting ratification) reaches
``competent`` as an ordinary INELIGIBLE acquire cell.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

LIB = Path(__file__).resolve().parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import common  # noqa: E402
from gap_v3 import (CardError, bval, cp_interval, eff_op, frozen, gate_key, joint_gate, passes,  # noqa: E402,F401
                    structural_distance, structural_entries, validity_ok)

POLICY_ID = "competent_baseline_v3"
ROBUST_LCB = .90
PIN = 1e-9                       # |e - 1| below this is last-ulp rounding at x == tau (the raw comparison decides)
PCT = (2.5, 97.5)                # continuous per-check interval (per-comparison marginal; no all-pairs Bonferroni)
BOOT_SCHEME = "replicate b: numpy.random.default_rng([seed, b]).integers(0, N, N); one index vector for all 5 checks"
ROBUST_LABEL = "competent-baseline rule (no Forge parity)"
GATING = (common.ID_R8A, common.ID_G1D)
NO_COMPETENT = "no competent native baseline on master 0.18.1 at seed 0"
UNDETERMINED = "no competent baseline determined on master 0.18.1 at seed 0"
INELIGIBLE = "INELIGIBLE"        # amendment B-1: competent()'s distinct value for a candidate outside the cohort
INELIGIBLE_RULE = ("INELIGIBLE (candidate level): a BLOCKED gating pure-atom cell whose pin failure is a declared "
                   "served-law configuration (DV12/latent perturbation, routed row control, non-particle prior, output "
                   "postprocessing) is outside the cohort: excluded from the competence determination and listed in the "
                   "scope line, never FAIL and never undetermined. A runtime pin failure (membership, served state, "
                   "serve call) stays BLOCKED and leaves competence undetermined.")


class CohortError(ValueError):
    """Wrong cohort for the operation (robust_pass on atoms, order across identities/cohorts)."""


class NotOrderable(ValueError):
    """A cell without an uncertainty set is never ordered."""


# ---------------------------------------------------------------- exceedance
def exceedance(g, th, x):
    """Class-aware exceedance on the badness scale (0 at the zero point w, 1 at tau). Non-finite x -> inf.
    mass: max(0, (x - w)/(tau - w)); scale '<=': ln(max(x,w)/w)/ln(tau/w); scale '>=': ln(min(x,w)/w)/ln(tau/w)."""
    op, tau, w = eff_op(g), float(th["tau"]), float(th["zero"])
    # Degenerate frozen thresholds are card errors, never a silent ZeroDivision or nan (fixer finding R3-3).
    if not (math.isfinite(tau) and math.isfinite(w)) or tau == w:
        raise CardError(f"{gate_key(g)}: degenerate frozen threshold (tau={tau!r}, zero={w!r}); need finite tau != zero")
    if g["class"] != "mass" and (w <= 0 or tau <= 0):
        raise CardError(f"{gate_key(g)}: scale gate needs tau > 0 and zero > 0 (tau={tau!r}, zero={w!r})")
    b = bval(g, x)
    if not math.isfinite(b):
        return math.inf
    ok = passes(op, b, tau)
    if g["class"] == "mass":
        e = max(0.0, (b - w) / (tau - w))
    elif op == "<=":
        e = math.log(max(b, w) / w) / math.log(tau / w)
    else:
        e = math.inf if b <= 0 else math.log(min(b, w) / w) / math.log(tau / w)
    if ok and 1.0 < e <= 1.0 + PIN:
        e = 1.0
    elif not ok and 1.0 - PIN <= e <= 1.0:
        e = math.nextafter(1.0, math.inf)
    return e


def key_tuple(k):
    """Normalize a stored key (list, possibly with 'inf' strings) to a tuple of floats."""
    return tuple(float(v) for v in k)


def check_key(card, metrics, thresholds=None):
    """Per-check key k_t = (0, max_g e) if valid and structural ok, else (1, |modes-target|, max_g e).
    Semantic control: raises RuntimeError unless (k[0] == 0 and max e <= 1) iff the raw joint gate passes."""
    th = frozen(card) if thresholds is None else thresholds
    valid = validity_ok(card, metrics)
    s_ok, dm = structural_distance(card, metrics)
    es = {}
    for g in card["gates"]:
        es[gate_key(g)] = exceedance(g, th[gate_key(g)], metrics.get(g["metric"]))
    max_e = max(es.values()) if es else 0.0
    arg = max(es, key=es.get) if es else None          # first gate in card order on ties
    key = (0.0, max_e) if (valid and s_ok) else (1.0, dm, max_e)
    raw = joint_gate(card, metrics, th)
    if raw["passed"] != (key[0] == 0 and max_e <= 1):
        raise RuntimeError(f"{card.get('id')}: key {key} disagrees with the raw joint gate (passed={raw['passed']}, "
                           f"failed={raw['failed']})")
    if not valid:
        binding = "validity"
    elif not s_ok:
        binding = next(s["label"] for s in structural_entries(card) if s["label"] in raw["failed"])
    else:
        binding = arg
    return dict(key=key, max_e=max_e, e=es, binding=binding, passed=raw["passed"], valid=valid,
                structural_ok=s_ok, failed=raw["failed"])


def terminal_window(checks, n=common.TERMINAL):
    """Last n post-update metric checks (step > 0), ordered by step. checks: [{'step', 'metrics'}]."""
    post = sorted((c for c in checks if int(c["step"]) > 0), key=lambda c: int(c["step"]))
    return post[-n:]


def window_summary(card, window, thresholds=None):
    ck = [check_key(card, c["metrics"], thresholds) for c in window]
    keys = [c["key"] for c in ck]
    worst = max(range(len(keys)), key=lambda i: keys[i])     # first worst check on ties
    return dict(steps=[int(c["step"]) for c in window], keys=keys, per_check=ck, v1=keys[worst],
                v1_e=ck[worst]["max_e"], v1_step=int(window[worst]["step"]), binding_gate=ck[worst]["binding"],
                terminal_passes=sum(c["passed"] for c in ck), passed_all=all(c["passed"] for c in ck))


# ---------------------------------------------------------------- atoms: exact sustained
def exact_sustained(card, checks):
    """Exact sustained verdict for a pure-atom cell: PASS iff all 5 terminal checks pass the exact joint gate.
    On a continuous card returns status INVALID (D4). Fewer than 5 terminal checks -> INCOMPLETE."""
    if card.get("cohort") == "continuous":
        return dict(status="INVALID", reason="exact_sustained on a continuous cohort is INVALID (D4)")
    if card.get("cohort") != "atoms":
        raise CardError(f"{card.get('id')}: unknown cohort {card.get('cohort')!r}")
    window = terminal_window(checks)
    if len(window) < common.TERMINAL:
        return dict(status="INCOMPLETE", reason=f"{len(window)} terminal checks < {common.TERMINAL}")
    w = window_summary(card, window)
    return dict(status="COMPLETE", verdict="PASS" if w["passed_all"] else "FAIL", passed=w["passed_all"],
                U=[min(w["keys"]), max(w["keys"])], uncertainty="within-window movement (exact)", **w)


# ---------------------------------------------------------------- continuous: robust pass
def bootstrap_indices(seed, b, N):
    return np.random.default_rng([int(seed), int(b)]).integers(0, N, N)


def _order_stat_interval(keys):
    """2.5/97.5 percentiles of lexicographic keys as order statistics (numpy 'lower'/'higher' indices)."""
    s = sorted(keys)
    B = len(s)
    lo = s[int(math.floor(PCT[0] / 100 * (B - 1)))]
    hi = s[int(math.ceil(PCT[1] / 100 * (B - 1)))]
    return lo, hi


def robust_pass(card, draws, batch_scorer, *, chunk=256):
    """Observed sustained PASS AND eval-draw robust pass for a continuous cell.
    draws: (5, N, d) raw scored draws of the terminal window; batch_scorer(X (b, N, d)) -> {metric: array (b,)}.
    B and seed come ONLY from the frozen card['sampled'] (robust_B, robust_seed); there is no caller override
    (fixer finding R3-5). Raises CohortError on an atoms card (D4)."""
    if card.get("cohort") == "atoms":
        raise CohortError(f"{card.get('id')}: robust_pass is undefined on a pure-atom cohort (ruling 3, D4)")
    if card.get("cohort") != "continuous":
        raise CardError(f"{card.get('id')}: unknown cohort {card.get('cohort')!r}")
    s = card["sampled"]
    try:
        B, seed = int(s["robust_B"]), int(s["robust_seed"])
    except (KeyError, TypeError, ValueError) as error:
        raise CardError(f"{card.get('id')}: robust_B/robust_seed must be frozen in card['sampled'] ({error!r})") from None
    th = frozen(card)
    draws = np.asarray(draws, dtype=np.float64)
    if draws.ndim == 2:
        draws = draws[..., None]
    T, N = draws.shape[:2]
    if T != common.TERMINAL:
        raise ValueError(f"robust_pass needs the {common.TERMINAL} terminal checks, got {T}")
    obs = []
    for t in range(T):
        m = batch_scorer(draws[t][None])
        obs.append(check_key(card, {k: v[0] for k, v in m.items()}, th))
    observed = all(o["passed"] for o in obs)
    first = {}
    for t in range(T):                       # byte-identical checks (static law) share replicates
        first.setdefault(draws[t].tobytes(), t)
    ok = np.zeros((T, B), dtype=bool)
    keys = [[None] * B for _ in range(T)]
    for start in range(0, B, chunk):
        bs = range(start, min(B, start + chunk))
        idx = np.stack([bootstrap_indices(seed, b, N) for b in bs])
        for t in range(T):
            src = first[draws[t].tobytes()]
            if src != t:
                continue
            M = batch_scorer(draws[t][idx])
            for j, b in enumerate(bs):
                ck = check_key(card, {k: v[j] for k, v in M.items()}, th)
                ok[t, b], keys[t][b] = ck["passed"], ck["key"]
        for t in range(T):
            src = first[draws[t].tobytes()]
            if src != t:
                ok[t, start:start + len(bs)] = ok[src, start:start + len(bs)]
                keys[t][start:start + len(bs)] = keys[src][start:start + len(bs)]
    k = int(ok.all(0).sum())
    cp = cp_interval(k, B)
    per = [_order_stat_interval(keys[t]) for t in range(T)]
    robust = bool(observed and cp["lower"] >= ROBUST_LCB)
    return dict(status="COMPLETE", observed_sustained=observed, observed_keys=[o["key"] for o in obs],
                successes=k, trials=B, rate=k / B, lower=cp["lower"], upper=cp["upper"], level=cp["level"],
                robust=robust, verdict="PASS" if robust else "FAIL", bar=f"observed sustained PASS and CP95 LCB >= "
                f"{ROBUST_LCB}", per_check=[[lo, hi] for lo, hi in per], U=[min(p[0] for p in per),
                                                                         max(p[1] for p in per)],
                seed=seed, scheme=BOOT_SCHEME, interval=f"per-check {PCT[0]}/{PCT[1]} percentile order statistics of "
                "the bootstrap key (per-comparison marginal, no all-pairs Bonferroni)", label=ROBUST_LABEL,
                uncertainty="eval-draw resampling of the stored terminal draws (this seed-0 training path)")


# ---------------------------------------------------------------- interval order and endpoint dominance
def beats(A, B):
    """Interval order: A beats B iff max U(A) < min U(B) (tuple order). Same identity and cohort key only.
    A, B: {'identity', 'cohort', 'U': [lo, hi]}."""
    if A["identity"] != B["identity"]:
        raise CohortError(f"interval order across identities: {A['identity']} vs {B['identity']}")
    if A["cohort"] != B["cohort"]:
        raise CohortError(f"{A['identity']}: different served-law cohorts {A['cohort']!r} vs {B['cohort']!r}")
    for r in (A, B):
        if not r.get("U"):
            raise NotOrderable(f"{r.get('candidate')}: no uncertainty set")
    return key_tuple(A["U"][1]) < key_tuple(B["U"][0])


def dominates(sa, sb, gating=GATING):
    """Endpoint dominance on complete vectors: on every gating identity both endpoints of U(A) are <= those of U(B),
    strictly on at least one endpoint. sa, sb: {identity: [lo, hi]}."""
    le, strict = True, False
    for t in gating:
        for i in (0, 1):
            a, b = key_tuple(sa[t][i]), key_tuple(sb[t][i])
            if not a <= b:
                le = False
            elif a < b:
                strict = True
    return le and strict


def pareto_layers(rows, gating=GATING):
    """rows: {candidate: {'U': {identity: [lo, hi] | None}, 'cohort': {identity: key}}}. Complete vectors only
    (others listed in ``ineligible``: not layered). Rows are partitioned by their cohort keys over the gating identities
    (never pooled); within a group, layer 0 = undominated, layer k = undominated after removing layers < k.
    Amendment B-1: an INELIGIBLE candidate (``competent == "INELIGIBLE"``: outside the pure-atom cohort) is listed
    separately in ``ineligible_candidates`` and never layered."""
    eligible, ineligible, out_of_cohort = {}, {}, {}
    for c, r in sorted(rows.items()):
        if r.get("competent") == INELIGIBLE:
            out_of_cohort[c] = r.get("competent_reason") or "INELIGIBLE (outside the pure-atom cohort)"
            continue
        miss = [t for t in gating if not (r.get("U") or {}).get(t)]
        div = [t for t in miss if (r.get("cells") or {}).get(t) == "DIVERGED"]
        if div:   # amendment B-0: a numerical FAIL without a U (ineligible, not undetermined)
            ineligible[c] = (f"DIVERGED (non-finite served output; numerical FAIL, no U) on {', '.join(div)}"
                             + (f"; incomplete vector: no U on {', '.join(t for t in miss if t not in div)}"
                                if len(div) < len(miss) else ""))
        elif miss:
            ineligible[c] = f"incomplete vector: no U on {', '.join(miss)}"
        else:
            eligible[c] = r
    groups = {}
    for c, r in eligible.items():
        groups.setdefault(tuple((r.get("cohort") or {}).get(t) for t in gating), []).append(c)
    out, layer_of = [], {}
    for gi, (coh, members) in enumerate(sorted(groups.items(), key=lambda kv: [str(x) for x in kv[0]])):
        left, layers = sorted(members), []
        while left:
            front = [c for c in left if not any(dominates(eligible[o]["U"], eligible[c]["U"], gating)
                                                for o in left if o != c)]
            if not front:
                raise RuntimeError("dominance cycle (endpoint dominance must be a strict partial order)")
            layers.append(front)
            left = [c for c in left if c not in front]
        for li, front in enumerate(layers):
            for c in front:
                layer_of[c] = dict(group=gi, layer=li)
        out.append(dict(cohorts=dict(zip(gating, coh)), layers=layers))
    return dict(gating=list(gating), dominance="endpoint", groups=out, layer_of=layer_of, ineligible=ineligible,
                ineligible_candidates=out_of_cohort)


# ---------------------------------------------------------------- selection rule (declared in step A)
def competent(r8a_cell, g1d_cell):
    """competent iff exact sustained PASS on api-ring8-acquire-exact AND robust PASS on api-gaussian1d-acquisition-v3.
    Returns (True|False|None|"INELIGIBLE", reason). None: not determined (a gating cell is not COMPLETE and none FAILs).
    Amendment B-0: a DIVERGED cell with verdict FAIL (score_cells re-verified it) is a numerical FAIL: the
    deterministic seed-0 run was stopped by the recipe's own non-finite output, so its terminal window can never
    PASS; competence is determined False.
    Amendment B-1, order: (1) any gating cell FAIL/DIVERGED (numerical) -> False; (2) else the
    api-ring8-acquire-exact cell BLOCKED with eligibility INELIGIBLE (score_cells: config-only pin failures implied by
    the master recipe declaration) -> "INELIGIBLE" (outside the cohort: excluded from the competence determination,
    never FAIL, never undetermined); (3) else any gating cell not COMPLETE -> None (a runtime BLOCK, ERROR, ...);
    (4) PASS and PASS -> True; else False.
    Fixer (B-1), review finding 3: step (2) is the declared order, so an INELIGIBLE candidate's other gating cell does
    not decide competence even when it is INVALID or ERROR; its status is appended to the reason ("other gating cells
    (not counted): ...") and score_cells lists every INVALID cell in ``integrity``, so it is never hidden."""
    cells = {common.ID_R8A: r8a_cell or {}, common.ID_G1D: g1d_cell or {}}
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
    if cells[common.ID_R8A].get("verdict") == "PASS" and cells[common.ID_G1D].get("verdict") == "PASS":
        return True, "exact sustained PASS and robust PASS"
    return False, "verdict not PASS"


def select(cands, default_recipe=common.DEFAULT_RECIPE_EXPECTED, gating=GATING):
    """Declared selection rule. cands: {name: {'competent': bool|None|"INELIGIBLE", 'U': {id: [lo, hi]},
    'v1': {id: key}, 'cohort': {id: key}}}. Among competent: undominated (endpoint dominance within cohort groups),
    then smallest max over gating identities of headline v1, then DEFAULT_RECIPE, then name.
    Amendment B-1: INELIGIBLE candidates are excluded from both the competent and the undetermined sets and returned
    in ``ineligible`` (with ``ineligible_reasons``). NO_COMPETENT needs at least one ELIGIBLE candidate and every
    eligible candidate determined competent False; an undetermined eligible candidate makes the outcome UNDETERMINED;
    no eligible candidate at all is UNDETERMINED with a headline naming "no eligible candidate".
    Fixer (B-1), review finding 2: ``cands`` must be the whole field. score_cells.score_all passes every candidate of
    the frozen set (a frozen candidate with no cell has competent None, so the outcome is UNDETERMINED) and refuses a
    selection (BLOCKED) when no frozen set is bound; select() itself has no completeness argument."""
    inel = sorted(c for c, r in cands.items() if r.get("competent") == INELIGIBLE)
    elig = {c: r for c, r in cands.items() if c not in inel}
    comp = sorted(c for c, r in elig.items() if r.get("competent") is True)
    trail = dict(rule="competent -> undominated -> min max_t v1 -> DEFAULT_RECIPE -> name", competent=comp,
                 default_recipe=default_recipe, ineligible=inel,
                 ineligible_reasons={c: cands[c].get("competent_reason") for c in inel},
                 eligible=len(elig), ineligible_rule=INELIGIBLE_RULE)
    if not comp:
        # "No competent baseline" is a numerical claim: it needs at least one eligible candidate and a determined
        # competent=False (a COMPLETE gating FAIL or a re-verified DIVERGED FAIL) for EVERY eligible candidate. Any
        # undetermined eligible candidate (runtime BLOCKED, ERROR, INCOMPLETE, not run, ...) or no eligible candidate
        # makes the outcome UNDETERMINED (fixer finding R3-1; amendment B-1).
        und = sorted(c for c, r in elig.items() if r.get("competent") is not False)
        if elig and not und:
            return dict(trail, status="NO_COMPETENT", selected=None, headline=NO_COMPETENT,
                        h1="not run: no selection (H1 stays untouched)")
        if not elig:
            what = (f"{len(inel)} INELIGIBLE candidate(s) outside the pure-atom cohort: {', '.join(inel)}" if inel
                    else "the field has no candidates")
            return dict(trail, status="UNDETERMINED", selected=None, undetermined=[],
                        headline=f"{UNDETERMINED} (no eligible candidate: {what})",
                        h1="not run: no selection (H1 stays untouched)")
        why = "; ".join(f"{c}: {cands[c].get('competent_reason') or 'competence not determined'}" for c in und)
        return dict(trail, status="UNDETERMINED", selected=None, undetermined=und,
                    headline=f"{UNDETERMINED} (non-numerical: {why})",
                    h1="not run: no selection (H1 stays untouched)")
    par = pareto_layers({c: cands[c] for c in comp}, gating)
    if par["ineligible"]:
        raise RuntimeError(f"competent candidates without complete vectors: {par['ineligible']}")
    undominated = sorted(c for c, lo in par["layer_of"].items() if lo["layer"] == 0)
    mm = {c: max(key_tuple(cands[c]["v1"][t]) for t in gating) for c in undominated}
    best = min(mm.values())
    tied = sorted(c for c in undominated if mm[c] == best)
    if len(tied) == 1:
        sel, tb = tied[0], None
    elif default_recipe in tied:
        sel, tb = default_recipe, "DEFAULT_RECIPE"
    else:
        sel, tb = tied[0], "name"
    return dict(trail, status="SELECTED", selected=sel, undominated=undominated,
                minimax_v1={c: list(v) for c, v in mm.items()}, tied=tied, tie_break=tb,
                headline=f"selected {sel} (competent native baseline candidate on master 0.18.1 at seed 0)",
                h1="run once in step E with the frozen selection")

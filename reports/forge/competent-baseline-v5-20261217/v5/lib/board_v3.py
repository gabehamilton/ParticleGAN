"""board_v3: render THE one current leaderboard page (markdown + json) from selection/records.json only (policy v3).

Binding: D4 (v1 and the binding gate beside every exact verdict; the continuous robust pass labelled as a
competent-baseline rule with no Forge parity), D5 (BLOCKED/INELIGIBLE/ERROR/PREREQ_FAIL and other non-numerical
outcomes shown verbatim and never as FAIL), D7 (claim scope sentence; ring8 hold is stability only), D1 (H1 is a
confirmation stage; an exact FAIL reads "not confirmed at seed 0"). Spec: v3/SPEC-A.md section 5.3.
Amendment B-0: a re-verified DIVERGED cell (verdict FAIL) reads "FAIL (diverged @S)" and counts among the numerical
FAILs (cause "diverged (non-finite served output)"), never among the non-numerical outcomes; H1 reads "not confirmed
at seed 0 (diverged)". Fixer (B-0): an in-update stop (score_cells stop_kind "in_update": the run stopped inside
update S+1 and the post-failure served output at S is non-finite) reads "FAIL (diverged @S, stopped in update S+1)".
Amendment B-1: INELIGIBLE (candidate level): a BLOCKED gating pure-atom cell whose pin failure is a declared
served-law configuration (DV12/latent perturbation, routed row control, non-particle prior, output postprocessing) is
outside the cohort: excluded from the competence determination and listed in the scope line, never FAIL and never
undetermined. Such a cell (score_cells eligibility INELIGIBLE; ring8 acquire, or the non-gating hold) reads
"BLOCKED (ineligible: <short reason>)"; the scope line lists the INELIGIBLE candidates with counts; they are never
counted among the numerical FAILs nor among the non-numerical (undetermined) outcomes. A runtime pin failure stays a
plain BLOCKED (undetermined).
Fixer (B-1): a master build refusal of a declared configuration (extension awaiting ratification; e22_routed's routed
row policy) reads "BLOCKED (ineligible: routed row control (...), master refused to build the host)". The scope line
also names the other gating cell status of each INELIGIBLE candidate when it is not COMPLETE (review finding 3: an
INVALID or ERROR g1d cell is shown, not hidden), an "Integrity" line lists every INVALID cell, and a "Candidate set"
line shows the frozen candidate set (path, sha256, count, frozen candidates with no cell, scored candidates outside
it; review finding 2).
Fixer (B-1 review): the per-identity explanations count an ineligible-config cell as INELIGIBLE only when its
candidate's competence is INELIGIBLE (the scope line's source); a cell of a candidate that is a numerical FAIL (a g1d
FAIL outranks INELIGIBLE) or of a candidate outside the frozen set is listed as "BLOCKED (ineligible config; candidate
is a numerical FAIL via ...)" / "... candidate <competence>", in neither count.

    python lib/board_v3.py --records PATH --md PATH --json PATH

Writes ONLY to the two paths given (no default output paths: the caller names the one current page).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

LIB = Path(__file__).resolve().parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import common  # noqa: E402

R8A, R8H, G1D, H1 = common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1
SCHEMA = "leaderboard_competent_native_baseline_v3"
SHORT = {R8A: "r8a", G1D: "g1d", R8H: "r8h", H1: "h1", common.ID_PROXY: "px"}   # v4: proxy column


def _f(x):
    if isinstance(x, str) and x in ("inf", "-inf", "nan"):
        return float(x)
    return x


def fmt_key(k, d=3):
    """(0, e) -> 'e'; (1, dm, e) -> 'struct+dm|e' (invalid or structural failure ranks below every valid key)."""
    if not k:
        return "-"
    k = [_f(v) for v in k]
    e = k[-1]
    es = "inf" if not math.isfinite(e) else f"{e:.{d}f}"
    if k[0] == 0:
        return es
    dm = k[1]
    return f"struct+{'inf' if not math.isfinite(dm) else f'{dm:g}'}|{es}"


def fmt_U(U):
    return "-" if not U else f"[{fmt_key(U[0])}, {fmt_key(U[1])}]"


DIVERGED_CAUSE = "diverged (non-finite served output)"


def is_diverged(c):
    """A re-verified DIVERGED cell (score_cells): a numerical FAIL with no v1/U."""
    return c is not None and c.get("status") == "DIVERGED" and c.get("verdict") == "FAIL"


def is_ineligible_cell(c):
    """A BLOCKED ring8 cell that score_cells found outside the cohort (eligibility INELIGIBLE; amendment B-1)."""
    return c is not None and c.get("status") == "BLOCKED" and c.get("eligibility") == "INELIGIBLE"


def _stop_note(c):
    return f", stopped in update {c.get('stopped_in_update')}" if c.get("stop_kind") == "in_update" else ""


def label(c):
    """Verdict text for a cell: non-COMPLETE statuses verbatim (never FAIL), else the numerical verdict.
    A re-verified DIVERGED cell is the numerical FAIL "FAIL (diverged @S)" (amendment B-0)."""
    if c is None:
        return "NOT_RUN"
    if is_diverged(c):
        return f"FAIL (diverged @{c.get('diverged_step')}{_stop_note(c)})"
    if is_ineligible_cell(c):
        return f"BLOCKED (ineligible: {c.get('ineligible_short') or 'declared served-law configuration'})"
    if c["status"] != "COMPLETE":
        return c["status"]
    return c["verdict"]


def cell_r8(c):
    if is_diverged(c) or is_ineligible_cell(c):
        return label(c)
    if c is None or c["status"] != "COMPLETE":
        return label(c) + (f" ({c['reason']})" if c and c.get("reason") else "")
    return (f"{c['verdict']}, v1 {fmt_key(c['v1'])}, binding {c['binding_gate']}, "
            f"terminal {c['terminal_passes']}/5, U {fmt_U(c['U'])}")


def cell_g1(c):
    if is_diverged(c):
        return label(c)
    if c is None or c["status"] != "COMPLETE":
        return label(c) + (f" ({c['reason']})" if c and c.get("reason") else "")
    r = c["robust"]
    bind = (f"binding {c['binding_gate']}" if c["verdict"] == "PASS" or c["observed_verdict"] == "FAIL"
            else f"cause {ROBUST_CAUSE}, largest-e gate {c['binding_gate']}")
    return (f"{c['verdict']} (observed {c['observed_verdict']}, {r['successes']}/{r['trials']}, "
            f"LCB {_f(r['lower']):.3f}), v1 {fmt_key(c['v1'])}, {bind}, U {fmt_U(c['U'])}")


def cell_hold(c):
    if is_diverged(c):
        return "stability " + label(c)
    if is_ineligible_cell(c):
        return label(c)
    if c is None or c["status"] != "COMPLETE":
        return label(c) + (f" ({c['reason']})" if c and c.get("reason") else "")
    return f"stability {c['verdict']}, v1 {fmt_key(c['v1'])}, binding {c['binding_gate']}"


def competent_text(cand):
    v = cand.get("competent")
    if v == "INELIGIBLE":
        return "INELIGIBLE (outside the pure-atom cohort; excluded)"
    return "yes" if v is True else "no" if v is False else str(cand.get("competent_reason") or "not determined")


def scope_ineligible_text(r):
    """The scope-line sentence listing the INELIGIBLE candidates with counts (amendment B-1)."""
    si = r.get("scope_ineligible") or {}
    names = sorted((si.get("candidates") or {}).items())
    if not names:
        return "INELIGIBLE candidates (outside the pure-atom served cohort): none."
    counts = ", ".join(f"{k} {v}" for k, v in (si.get("by_configuration") or {}).items())
    other = si.get("other_gating") or {}

    def note(n):   # fixer (B-1), finding 3: a non-COMPLETE other gating cell stays visible (not counted)
        rest = [f"{SHORT.get(t, t)} {st}" for t, st in sorted((other.get(n) or {}).items()) if st != "COMPLETE"]
        return f"; other gating: {', '.join(rest)} (not counted)" if rest else ""
    return (f"INELIGIBLE candidates (BLOCKED on a declared served-law configuration: outside the pure-atom served "
            f"cohort, excluded from the competence determination, never FAIL, never undetermined): "
            f"{len(names)} of {si.get('of', '?')}" + (f" (by configuration: {counts})" if counts else "") + ": "
            + "; ".join(f"{n} ({why}{note(n)})" for n, why in names) + ".")


def candidate_set_text(r):
    """Fixer (B-1), review finding 2: the frozen candidate set the selection ranges over."""
    cs = r.get("candidate_set") or {}
    if cs.get("status") != "BOUND":
        return (f"no frozen candidate set bound ({cs.get('status') or 'MISSING'}: {cs.get('reason')}; "
                f"{cs.get('path')}): no selection.")
    man = cs.get("manifest") or {}
    txt = (f"frozen `{cs.get('path')}` sha256 `{str(cs.get('sha256'))[:16]}`"
           + (f" (manifest entry `{man.get('entry')}` verified)" if man else " (no manifest beside it)")
           + f": {cs.get('count')} candidates, {cs.get('scored')} with cells")
    if cs.get("missing"):
        txt += (f"; {len(cs['missing'])} frozen candidate(s) with no cell (undetermined): "
                + ", ".join(cs["missing"]))
    if cs.get("extra"):
        txt += f"; {len(cs['extra'])} scored candidate(s) outside the frozen set (never selectable): " + ", ".join(
            cs["extra"])
    return txt + "."


def integrity_text(r):
    """Fixer (B-1), review finding 3: every INVALID cell (provenance, sha, protocol or receipt mismatch)."""
    bad = r.get("integrity") or []
    if not bad:
        return "no INVALID cell."
    return (f"{len(bad)} INVALID cell(s) (provenance/sha/protocol mismatch; never scored, never FAIL): "
            + "; ".join(f"{c['candidate']} {SHORT.get(c['identity'], c['identity'])} ({c.get('reason')})" for c in bad)
            + ".")


def layer_text(cand):
    p = cand.get("pareto")
    return "-" if not p else f"G{p['group']}-L{p['layer']}"


ROBUST_CAUSE = "robust-pass LCB (observed sustained PASS)"


def fail_cause(c):
    """What made a COMPLETE FAIL cell fail. A continuous cell whose observed sustained check PASSES failed only on the
    robust-pass LCB; its binding gate is then the largest exceedance of passing checks, not a cause (fixer R3-8)."""
    if c.get("kind") == "sampled" and c.get("observed_verdict") == "PASS":
        return ROBUST_CAUSE
    return c["binding_gate"]


def _candidate_ineligible(r, name):
    """Fixer (B-1 review): the candidate-level determination (records ``candidates[name].competent``), the same source
    as the scope line; a BLOCKED-ineligible cell counts as INELIGIBLE only for an INELIGIBLE candidate."""
    return ((r.get("candidates") or {}).get(name) or {}).get("competent") == "INELIGIBLE"


def _moot_ineligible_note(r, name):
    """Why an ineligible-config cell is not counted as INELIGIBLE: its candidate is determined otherwise (a numerical
    FAIL outranks INELIGIBLE, BUILD-NOTES B-1 open issue 5) or is not a frozen candidate."""
    cand = (r.get("candidates") or {}).get(name) or {}
    why = cand.get("competent_reason") or "candidate-level competence not INELIGIBLE"
    if cand.get("competent") is False:
        return f"{name}: BLOCKED (ineligible config; candidate is a numerical FAIL via {why})"
    return f"{name}: BLOCKED (ineligible config; candidate {competent_text(cand)})"


def explanations(r, ids=(R8A, G1D, R8H)):
    cells = r["cells"]
    ex = []
    for t in ids:   # v4: board_v4 passes the proxy identity too
        done = [c for c in cells if c["identity"] == t and c["status"] == "COMPLETE"]
        div = [c for c in cells if c["identity"] == t and is_diverged(c)]
        inel_cells = [c for c in cells if c["identity"] == t and is_ineligible_cell(c)]
        # fixer (B-1 review): counted by the candidate-level determination, as in the scope line; an ineligible-config
        # cell of a candidate that is a numerical FAIL (or not a frozen candidate) is in neither count
        inel = [c for c in inel_cells if _candidate_ineligible(r, c["candidate"])]
        moot = [c for c in inel_cells if not _candidate_ineligible(r, c["candidate"])]
        other = Counter(c["status"] for c in cells if c["identity"] == t and c["status"] != "COMPLETE"
                        and not is_diverged(c) and not is_ineligible_cell(c))
        if not done and not other and not div and not inel_cells:
            continue
        freq = Counter(fail_cause(c) for c in done if c["verdict"] == "FAIL")
        if div:
            freq[DIVERGED_CAUSE] += len(div)
        npass = sum(c["verdict"] == "PASS" for c in done)
        txt = f"{t}: {npass}/{len(done)} complete cells PASS"
        if div:
            txt += (f"; {len(div)} DIVERGED cell(s) are numerical FAILs ("
                    + ", ".join(f"{c['candidate']} @{c.get('diverged_step')}" for c in div) + ")")
        if freq:
            txt += "; FAIL causes by frequency (binding gate, robust-pass LCB, or divergence): " + ", ".join(
                f"{g} ({n})" for g, n in freq.most_common())
        fails = [c for c in done if c["verdict"] == "FAIL"]
        if fails:
            near = min(fails, key=lambda c: (tuple(_f(v) for v in c["v1"]), c["candidate"]))
            if fail_cause(near) == ROBUST_CAUSE:
                rb = near.get("robust") or {}
                txt += (f"; nearest to pass: {near['candidate']} (observed sustained PASS, v1 {fmt_key(near['v1'])}; "
                        f"failed the robust-pass LCB: {rb.get('successes')}/{rb.get('trials')}, "
                        f"LCB {_f(rb.get('lower', math.nan)):.3f})")
            else:
                txt += (f"; nearest to pass: {near['candidate']} (v1 {fmt_key(near['v1'])}, "
                        f"binding {near['binding_gate']})")
        if other:
            txt += "; not numerical (never FAIL): " + ", ".join(f"{s} {n}" for s, n in sorted(other.items()))
        if inel:
            txt += (f"; INELIGIBLE (BLOCKED on a declared served-law configuration; outside the cohort, neither FAIL "
                    f"nor undetermined): {len(inel)} (" + ", ".join(sorted(c["candidate"] for c in inel)) + ")")
        if moot:
            txt += ("; not counted as INELIGIBLE (the candidate is determined otherwise): "
                    + "; ".join(_moot_ineligible_note(r, n) for n in sorted(c["candidate"] for c in moot)))
        ex.append(txt + ".")
    sel = r["selection"]
    ex.append(f"Selection: {sel.get('headline')}" + (f" (tie-break: {sel['tie_break']})" if sel.get("tie_break") else "")
              + f"; H1: {sel.get('h1')}.")
    return ex


def build(r):
    cands = r["candidates"]
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    order = sorted(cands, key=lambda n: (0 if cands[n].get("competent") is True else
                                         2 if cands[n].get("competent") == "INELIGIBLE" else 1,
                                         (cands[n].get("pareto") or {}).get("layer", math.inf), n))
    rows = []
    for n in order:
        cd = cands[n]
        coh = sorted({c.replace(t + "|", SHORT[t] + ": ", 1) for t, c in (cd.get("cohort") or {}).items() if c})
        rows.append(dict(candidate=n, default_recipe=n == r.get("default_recipe"), served_cohort=coh,
                         r8a=by.get((R8A, n)), g1d=by.get((G1D, n)), r8h=by.get((R8H, n)),
                         competent=cd.get("competent"), competent_reason=cd.get("competent_reason"),
                         pareto=cd.get("pareto"),
                         labels={t: label(by.get((t, n))) for t in (R8A, G1D, R8H)}))
    h1 = [c for c in r["cells"] if c["identity"] == H1]
    return rows, h1


def _esc(text):
    """Markdown table cell: escape '|' (cohort keys and struct keys contain it)."""
    return str(text).replace("|", "\\|")


def render_md(r, rows, h1, ex):
    L = []
    A = L.append
    ids = r["identities"]
    A("# Leaderboard: competent-native-baseline (current, policy v3)\n")
    A("Generated by `v3/lib/board_v3.py` from `v3/selection/records.json` only. This is the only current page for this goal.\n")
    A(f"- **Master:** {r['master_commit']} (ParticleGAN 0.18.1); DEFAULT_RECIPE {r.get('default_recipe')}.")
    A("- **Cards:** " + "; ".join(f"`{i}` sha256 `{(v.get('card_sha256') or 'missing')[:16]}` ({v.get('card_state')})"
                               for i, v in ids.items()))
    m = r.get("manifest") or {}
    A(f"- **Manifest:** sha256 `{m.get('sha256') or 'missing'}`.")
    A(f"- **Scope:** {r['scope']} {scope_ineligible_text(r)}")
    A(f"- **Candidate set:** {candidate_set_text(r)}")
    A(f"- **Integrity:** {integrity_text(r)}")
    A(f"- **Uncertainty:** {r['uncertainty']}.\n")
    A(f"**{r['selection'].get('headline')}**\n")
    A("## Board\n")
    A("v1 = worst check key over the 5 terminal checks (1 = pass line; `struct+d|e` = invalid table or wrong structural "
      "count, ranked below every valid key). U = [min, max] check key (atoms: within-window movement; gaussian1d: "
      "2.5/97.5 bootstrap percentiles). Robust pass = observed sustained PASS and CP95 LCB >= .90 over B paired "
      "eval-draw replicates (competent-baseline rule, no Forge parity). Non-numerical statuses are shown verbatim.\n")
    A(f"| candidate | served cohort | {R8A} (gating) | {G1D} (gating) | {R8H} (stability, non-gating) | competent | Pareto layer |")
    A("|---|---|---|---|---|---|---|")
    for row in rows:
        name = row["candidate"] + (" (DEFAULT_RECIPE)" if row["default_recipe"] else "")
        coh = "<br>".join(row["served_cohort"]) or "-"
        cols = [name, coh, cell_r8(row["r8a"]), cell_g1(row["g1d"]), cell_hold(row["r8h"]), competent_text(row),
                layer_text(row)]
        A("| " + " | ".join(_esc(c) for c in cols) + " |")
    A("")
    A("## Confirmation stage (H1, never a Forge holdout)\n")
    if not h1:
        A(f"- `{H1}`: {r['selection'].get('h1')}.\n")
    for c in h1:
        if is_diverged(c):
            A(f"- {c['candidate']}: not confirmed at seed 0 (diverged) (exact FAIL: non-finite served table at update "
              f"{c.get('diverged_step')}{_stop_note(c)}).")
        elif c["status"] != "COMPLETE":
            A(f"- {c['candidate']}: {c['status']}" + (f" ({c['reason']})" if c.get("reason") else "") + " - no confirmation available.")
        else:
            word = "confirmed at seed 0" if c["verdict"] == "PASS" else "not confirmed at seed 0"
            A(f"- {c['candidate']}: {word} (exact {c['verdict']}, v1 {fmt_key(c['v1'])}, binding {c['binding_gate']}, "
              f"terminal {c['terminal_passes']}/5).")
    A("")
    par = r.get("pareto") or {}
    A("## Pareto layers (endpoint dominance over the gating identities, complete vectors, by cohort group)\n")
    for gi, g in enumerate(par.get("groups") or []):
        A(f"- Group G{gi}: " + "; ".join(f"L{li} = {', '.join(m)}" for li, m in enumerate(g["layers"])))
    for c, why in sorted((par.get("ineligible") or {}).items()):
        A(f"- {c}: not layered ({why}).")
    for c, why in sorted((par.get("ineligible_candidates") or {}).items()):
        A(f"- {c}: INELIGIBLE, listed separately and not layered ({why}).")
    A("")
    A("## Explanations\n")
    for e in ex:
        A(f"- {e}")
    A("")
    return "\n".join(L) + "\n"


def _atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
    return common.sha256_file(path)


def write_board(records_path, md_path, json_path, log=None):
    """Render the board from records.json to exactly md_path and json_path. Returns their shas."""
    if md_path is None or json_path is None:
        raise ValueError("board_v3 writes only to explicit output paths")
    rec_sha = common.sha256_file(records_path)
    r = json.loads(Path(records_path).read_text())
    rows, h1 = build(r)
    ex = explanations(r)
    md = render_md(r, rows, h1, ex)
    md = md.replace("from `v3/selection/records.json` only.",
                    f"from `{records_path}` (sha256 `{rec_sha[:16]}`) only.")
    js = dict(schema=SCHEMA, current=True, generated_by="v3/lib/board_v3.py", records=str(records_path),
              records_sha256=rec_sha, master_commit=r["master_commit"], identities=r["identities"],
              manifest=r.get("manifest"), scope=r["scope"], scope_ineligible=r.get("scope_ineligible"),
              scope_ineligible_text=scope_ineligible_text(r), candidate_set=r.get("candidate_set"),
              candidate_set_text=candidate_set_text(r), integrity=r.get("integrity"),
              integrity_text=integrity_text(r), uncertainty=r["uncertainty"],
              headline=r["selection"].get("headline"), selection=r["selection"],
              board=[dict(candidate=x["candidate"], default_recipe=x["default_recipe"], served_cohort=x["served_cohort"],
                          labels=x["labels"], competent=x["competent"], competent_reason=x["competent_reason"],
                          pareto=x["pareto"],
                          r8a=_slim(x["r8a"]), g1d=_slim(x["g1d"]), r8h=_slim(x["r8h"])) for x in rows],
              confirmation=[_slim(c) for c in h1], pareto=r.get("pareto"), explanations=ex)
    out = dict(md=_atomic_write(md_path, md),
               json=_atomic_write(json_path, json.dumps(js, indent=1, allow_nan=False) + "\n"))
    if log:
        log("board", md_path=str(md_path), json_path=str(json_path), md_sha256=out["md"], json_sha256=out["json"])
    return out


def _slim(c):
    if c is None:
        return None
    return {k: v for k, v in c.items() if k != "checks"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--md", type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--log", type=Path, default=common.V3 / "logs" / "board_v3.log")
    a = ap.parse_args(argv)
    from score_cells import Log
    out = write_board(a.records, a.md, a.json, Log(a.log))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

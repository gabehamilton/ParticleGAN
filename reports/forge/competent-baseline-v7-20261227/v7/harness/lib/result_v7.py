"""result_v7 (BUILD-v7 O2): records/selection receipts and RESULT-v7.md, all derived from one records document.

Stages (each a canonical JSON receipt + ``.sha256`` sidecar via v7_layout.write_receipt; never rewritten):
  floor -> selection/floor-records.json            (bound by FLOOR-COMMIT, commit_v7.build_floor_commit)
  preH  -> selection/records.json + selection.json (bound by SELECTION-RECEIPT; selection.json = canonical selection,
                                                    the bytes ledger_v7.check_selection_json and the H approval name)
  H     -> selection/final/records.json + selection.json
RESULT-v7.md (one current page, replaced per stage) is rendered from the same records: outcome label + headline,
claim ceiling, leaderboard pointer, per-candidate floor / pre-H / H table, r4 calibration row, explanations and
recommendations keyed by the selection status, margins exactly as recorded (never used). Imports v7 modules only.
"""
from __future__ import annotations

import json
from pathlib import Path

import v7_layout as L
import rank_v7 as R
import score_cells_v7 as SC
import stream_v7 as S

STAGES = {"floor": ("floor-records.json", None), "preH": ("records.json", "selection.json"),
          "H": ("final/records.json", "final/selection.json")}
RESULT = "RESULT-v7.md"
RECOMMEND = {
    "H_CONFIRMED": "Publish with the claim ceiling. H is spent. Adoption still needs accepted calibration and "
                   "independent confirmation; no further run on these laws.",
    "H_FAIL": "Publish the H FAIL as a numerical FAIL. No retune on H; a new candidate needs new holdouts (new rule "
              "version and owner decision). Do not read this as a ranking against r4.",
    "H_NOT_RUN": "Publish SELECTED_PRE_H; H is retired. A later confirmation needs a new rule version.",
    "H_PENDING": "Within the H run deadline: run the approved H once, or record H_NOT_RUN before the H draw.",
    "H_LAPSED": "Publish SELECTED_PRE_H with H_LAPSED (final non-confirmation: no H start, rerun or cell counts at or "
                "after the H run deadline). H is retired; a later confirmation needs a new rule version.",
    "ABANDONED": "Publish ABANDONED (final non-confirmation): the holdout object failed after R* (verify_draw / "
                 "reverify_draw, a bad card or freeze receipt). No rerun, no re-draw; a later "
                 "confirmation needs a new rule version and new holdouts.",
    "SELECTED_PRE_H": "Owner decision, open only while `selection-receipt` still succeeds (its token must precede the "
                      "selection deadline): stamp it, then approve H for the selected candidate (owner file naming "
                      "APPROVE H, the recipe and the selection.json sha256) or decline (H_NOT_RUN) within its "
                      "windows. If the receipt is refused, or once the H run deadline has passed, H cannot run: "
                      "`records --stage H` writes the final label.",
    "PREH_FAIL": "Publish; pre-H is spent. A new candidate needs a new rule version and new holdouts.",
    "NO_CANDIDATE": "No holdout is drawn. Publish the floor result; a new field needs a new FC (and a new rule "
                    "version if R0 is spent).",
    "UNDETERMINED": "Owner decision only (rerun only after ERROR/INCOMPLETE with no terminal number, by decision "
                    "file); nothing is repaired or skipped.",
    "BLOCKED": "Retryable refusals are fixed and retried (environment, files, scope, census, check child); otherwise "
               "owner decision only. No re-draw under this rule.",
    "INVALID": "Nothing is published as a selection. Find the integrity break (records below), owner decision.",
}


def _frozen(path, records):
    """E51 (fix pass 10; E38 without its exception): the first records file of a stage IS its frozen record: its bytes
    are reused and the sibling files (sidecar, selection.json, RESULT) are completed from it; nothing is recomputed."""
    return json.loads(path.read_text()) if path.is_file() else records       # atomic writes: a published file is complete


def write_stage(v7, records, stage):
    """Write the stage receipts under v7/selection; returns {name: sha256}. Refuses an absolute path in records.
    E28: records, selection and RESULT are each atomic; a retry with the same records completes a killed write
    (receipts: same bytes + sidecar; RESULT: re-rendered)."""
    if stage not in STAGES:
        raise L.Refused(f"unknown stage {stage}")
    if records.get("schema") != SC.SCHEMA or L.absolute_paths(records):
        raise L.Refused("not v7 records, or absolute paths in records")
    sel_dir = Path(v7) / "selection"
    rec_name, sel_name = STAGES[stage]
    records = _frozen(sel_dir / rec_name, records)
    out = {rec_name: L.write_receipt(sel_dir / rec_name, records)}
    if sel_name:
        if L.json_sha256(records["selection"]) != records["selection_digest"]:
            raise L.Refused("records' selection_digest does not match its selection")
        out[sel_name] = L.write_receipt(sel_dir / sel_name, records["selection"])
    out[RESULT] = write_result(sel_dir / RESULT, records, records_rel=f"v7/selection/{rec_name}",
                               records_sha256=out[rec_name], stage=stage)
    return out


def _cell(c):
    if not c:
        return "NOT_RUN"
    s = str(c.get("status"))
    if c.get("verdict"):
        s += f" {c['verdict']}"
    if c.get("status") == "COMPLETE" and c.get("terminal_passes") is not None:
        s += f" ({c['terminal_passes']}/5)"
    if c.get("underlying"):
        u = c["underlying"]
        s += f" [underlying {u.get('status')} {u.get('verdict') or ''}]".replace(" ]", "]")
    return s


def _why(c):
    out = []
    if (c.get("stream") or {}).get("problems"):
        out += c["stream"]["problems"]
    out += c.get("attempt_problems") or []
    return "; ".join(str(x) for x in out[:3])


def explanations(r):
    """One line per candidate (and r4), derived from the records only."""
    sel, lines = r["selection"], []
    for n in r["preference_order"]:
        fl = r["cells"]["floor"].get(n) or {}
        lab = (sel.get("floor") or {}).get(n, "floor not ranked")
        bad = [f"{S.SHORT[i]} {_cell(fl.get(i))}" + (f" ({_why(fl[i])})" if fl.get(i) and _why(fl[i]) else "")
               for i in S.FLOOR if not R.is_pass(fl.get(i))]
        txt = f"- `{n}`: {lab}" + (f"; non-passing floor cells: {', '.join(bad)}" if bad else "; all six floor cells "
                                   "COMPLETE PASS 5/5 (selection-contaminated, weight zero)")
        p = (r["cells"]["preH"].get(n) or {}).get("preH")
        if p:
            txt += f"; pre-H {_cell(p)}"
        h = (r["cells"]["H"].get(n) or {}).get("H")
        if h:
            txt += f"; H {_cell(h)}"
        if sel.get("selected") == n:
            txt += f"; SELECTED ({sel.get('tie_break') or 'first passing survivor in preference order'})"
        lines.append(txt)
    cal = r["calibration"]["cells"]
    nr4 = [f"{S.SHORT[i]} {_cell(c)}" for i, c in ((cal.get("floor") or {}).items()) if not R.is_pass(c)]
    lines.append(f"- `{r['calibration']['recipe']}` (calibration, never ranked): "
                 + (f"non-passing floor cells {', '.join(nr4)}" if nr4 else "floor cells as listed") + ".")
    return lines


def render(r, *, records_rel, records_sha256, stage):
    sel, lab = r["selection"], r["labels"]
    order = r["preference_order"]
    out = [f"# RESULT-v7 (stage {stage}): {sel['status']}", "",
           f"**Outcome {sel['status']}**" + (f", selected `{sel['selected']}`" if sel.get("selected") else "")
           + f": {sel['headline']}", "",
           f"- Records: `{records_rel}` (sha256 `{records_sha256}`); selection digest `{r['selection_digest']}`.",
           "- Leaderboard: `leaderboard.md` / `leaderboard.json` at O (board_v7.write_board from these records; the "
           "one current page).",
           f"- Scope: {lab['ceiling']}", f"- Floor: {lab['floor']}", f"- r4: {lab['r4']}",
           f"- Margin: {lab['margin']}", f"- Rule: {sel['rule']}", "",
           "## Field (FC preference order)", "",
           "| # | recipe | " + " | ".join(S.SHORT[i] for i in S.FLOOR) + " | floor | pre-H | H | arms (self-reported) | delta |",
           "|" + "---|" * (len(S.FLOOR) + 7)]
    for k, n in enumerate(order, 1):
        fl = r["cells"]["floor"].get(n) or {}
        c = lab["candidates"][n]
        out.append(f"| {k} | `{n}` | " + " | ".join(_cell(fl.get(i)) for i in S.FLOOR)
                   + f" | {(sel.get('floor') or {}).get(n, '-')} | {_cell((r['cells']['preH'].get(n) or {}).get('preH'))}"
                   f" | {_cell((r['cells']['H'].get(n) or {}).get('H'))} | {c['arms']} | "
                   f"`{json.dumps(c['delta'], sort_keys=True)}` (parent `{c['parent']}`) |")
    cal = r["calibration"]["cells"]
    out += ["", "## Calibration reference (never ranked)", "",
            "| recipe | " + " | ".join(S.SHORT[i] for i in S.FLOOR) + " | pre-H | H |", "|" + "---|" * (len(S.FLOOR) + 3),
            f"| `{r['calibration']['recipe']}` | " + " | ".join(_cell((cal.get('floor') or {}).get(i)) for i in S.FLOOR)
            + f" | {_cell((cal.get('preH') or {}).get('preH'))} | {_cell((cal.get('H') or {}).get('H'))} |",
            "", "## Explanations (from the records)", "", *explanations(r),
            "", "## Margins (as recorded; never a gate, an order or a tie-break)", ""]
    rows = [(p, n, m) for p in ("preH", "H") for n, m in sorted((r.get("margins") or {}).get(p, {}).items())]
    if rows:
        out += ["| phase | recipe | v1 second | max exceedance e | 1 - e |", "|---|---|---|---|---|"]
        out += [f"| {p} | `{n}` | {m.get('v1_second')} | {m.get('max_exceedance')} | {m.get('one_minus_e')} |"
                for p, n, m in rows]
    else:
        out.append("No holdout cell recorded yet.")
    out += ["", "## Recommendation", "", RECOMMEND[sel["status"]], ""]
    return "\n".join(out)


def write_result(path, r, *, records_rel, records_sha256, stage):
    md = render(r, records_rel=records_rel, records_sha256=records_sha256, stage=stage)
    if "/Users/" in md or L.absolute_paths(records_rel):
        raise L.Refused("absolute path in RESULT-v7.md")
    return L.atomic_write(path, md)          # E28: derived page, replaced atomically

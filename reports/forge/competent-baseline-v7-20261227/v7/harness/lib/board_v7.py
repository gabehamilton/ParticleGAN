"""board_v7 (SPEC-v7 §9): the one current leaderboard (``leaderboard.{md,json}`` at O), from v7 records only.

* Before writing, the current v6.1 page is copied byte for byte to ``superseded/leaderboard-v6.1.{md,json}`` (only when
  the current page is the pinned v6.1 page). A destination with different bytes, a current page with an unknown schema,
  or a v6.1 page with unexpected bytes refuses. A current v7 page is simply replaced (one current page per goal).
* Refuses absolute paths and any missing label (candidate labels from FC, r4 label, floor label, claim ceiling, margin
  note). Holdout cells are shown as status, verdict and terminal passes only; margins stay in records.json.
* Unbound (not in step-C bound code) so a display fix never breaks the chain; it reads no cell and no law.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import v7_layout as L
import score_cells_v7 as SC
import stream_v7 as S

SCHEMA = "leaderboard_competent_native_baseline_v7"
V61_SCHEMA = "leaderboard_competent_native_baseline_v6_1"
V61_PAGE = {"md": "50912dd636a979253e47637d2104b7aa8623dbecf1d151b7bbc491a03504792c",
            "json": "9d3a71f06ad49e5589d3a5ea6e0bbfaf25399928441ff6a52d5ac174491642a5"}
README_LINE = ("- `leaderboard-v6.1.{md,json}`: the policy v6.1 page (PRE2_CONFIRMED, H1 row), superseded byte for byte "
               "by the policy v7 page.\n")
TITLE = "# Leaderboard: competent native baseline, policy v7 (current page; commit-then-draw holdouts)"


class BoardRefused(L.Refused):
    pass


def label_problems(r):
    lab = r.get("labels") or {}
    bad = [k for k in ("r4", "floor", "ceiling", "margin") if not lab.get(k)]
    for n in r.get("preference_order") or []:
        c = (lab.get("candidates") or {}).get(n) or {}
        bad += [f"{n}.{k}" for k in ("parent", "delta", "arms", "recipe_dict_sha256", "predictions_sha256")
                if not c.get(k)]
    if lab.get("r4") != SC.R4_LABEL or lab.get("floor") != SC.FLOOR_LABEL:
        bad.append("r4/floor label text changed")
    return bad


def supersede(md_path, json_path, dest_dir):
    md_path, json_path, dest_dir = Path(md_path), Path(json_path), Path(dest_dir)
    if not json_path.exists():
        return []
    try:
        schema = json.loads(json_path.read_text()).get("schema")
    except ValueError:
        raise BoardRefused(f"{json_path.name} is not JSON") from None
    if schema == SCHEMA:
        return []
    if schema != V61_SCHEMA:
        raise BoardRefused(f"current page schema {schema!r} is neither v6.1 nor v7")
    out = []
    for src, name, want in ((md_path, "leaderboard-v6.1.md", V61_PAGE["md"]),
                            (json_path, "leaderboard-v6.1.json", V61_PAGE["json"])):
        if L.sha256_file(src) != want:
            raise BoardRefused(f"the current {src.name} is a v6.1 page with unexpected bytes ({want[:8]} expected)")
        dst = dest_dir / name
        if dst.exists():
            if dst.read_bytes() != src.read_bytes():
                raise BoardRefused(f"{dst.name} exists with different bytes (a superseded page is never rewritten)")
            continue
        L.atomic_write(dst, src.read_bytes())                  # E28
        out.append(dst.name)
    readme = dest_dir / "README.md"
    text = readme.read_text() if readme.exists() else "# Superseded leaderboard pages (byte-for-byte copies)\n\n"
    if README_LINE not in text:
        L.atomic_write(readme, text + README_LINE)
    return out


def _cell(c):
    if not c:
        return "NOT_RUN"
    s = f"cell {c.get('status')}"
    if c.get("verdict"):
        s += f" {c['verdict']}"
    if c.get("terminal_passes") is not None and c.get("status") == "COMPLETE":
        s += f" ({c['terminal_passes']}/5)"
    return s


def build(r, records_rel, rec_sha):
    sel, lab = r["selection"], r["labels"]
    rows = []
    for n in r["preference_order"]:
        f = r["cells"]["floor"].get(n) or {}
        rows.append(dict(recipe=n, role="candidate", floor={S.SHORT[i]: _cell(f.get(i)) for i in S.FLOOR},
                         floor_label=sel.get("floor", {}).get(n), preH=_cell((r["cells"]["preH"].get(n) or {}).get("preH")),
                         H=_cell((r["cells"]["H"].get(n) or {}).get("H")), labels=lab["candidates"][n]))
    cal = r["calibration"]["cells"]
    r4 = dict(recipe=r["calibration"]["recipe"], role="calibration", label=lab["r4"],
              floor={S.SHORT[i]: _cell((cal.get("floor") or {}).get(i)) for i in S.FLOOR},
              preH=_cell((cal.get("preH") or {}).get("preH")), H=_cell((cal.get("H") or {}).get("H")))
    return dict(schema=SCHEMA, current=True, records=records_rel, records_sha256=rec_sha, selection=sel,
                selection_digest=r["selection_digest"], ceiling=lab["ceiling"], floor_label=lab["floor"],
                margin_note=lab["margin"], field=rows, calibration=r4)


def render_md(js):
    sel = js["selection"]
    out = [TITLE, "", f"Records: `{js['records']}` (sha256 `{js['records_sha256']}`).", "",
           f"**Outcome {sel['status']}**: {sel['headline']}", "", f"Selection digest `{js['selection_digest']}`.", "",
           f"- Scope: {js['ceiling']}", f"- Floor: {js['floor_label']}", f"- Margin: {js['margin_note']}",
           f"- Rule: {sel['rule']}", "", "| # | recipe | " + " | ".join(S.SHORT[i] for i in S.FLOOR)
           + " | floor | pre-H | H | arms (self-reported) | delta |", "|" + "---|" * (len(S.FLOOR) + 7)]
    for k, row in enumerate(js["field"], 1):
        out.append(f"| {k} | `{row['recipe']}` | " + " | ".join(row["floor"][S.SHORT[i]] for i in S.FLOOR)
                   + f" | {row['floor_label']} | {row['preH']} | {row['H']} | {row['labels']['arms']} | "
                   f"`{json.dumps(row['labels']['delta'], sort_keys=True)}` (parent `{row['labels']['parent']}`) |")
    c = js["calibration"]
    out += ["", "## Calibration reference (never ranked)", "", f"`{c['recipe']}`: {c['label']}", "",
            "| " + " | ".join(S.SHORT[i] for i in S.FLOOR) + " | pre-H | H |", "|" + "---|" * (len(S.FLOOR) + 2),
            "| " + " | ".join(c["floor"][S.SHORT[i]] for i in S.FLOOR) + f" | {c['preH']} | {c['H']} |", ""]
    return "\n".join(out)


def write_board(records_path, md_path, json_path, *, supersede_dir, base=L.O):
    raw = Path(records_path).read_text()
    r = json.loads(raw)
    if r.get("schema") != SC.SCHEMA:
        raise BoardRefused("not v7 records")
    bad = label_problems(r)
    if bad:
        raise BoardRefused(f"labels missing or changed: {bad}")
    if L.absolute_paths(r):
        raise BoardRefused(f"absolute paths in records: {L.absolute_paths(r)}")
    js = build(r, L.rel(records_path, base), L.sha256_bytes(raw.encode()))
    md = render_md(js)
    if L.absolute_paths(js) or "/Users/" in md:
        raise BoardRefused("absolute path on the board")
    moved = supersede(md_path, json_path, supersede_dir)
    L.atomic_write(json_path, json.dumps(js, indent=1, sort_keys=True) + "\n")     # E28: derived pages, atomic
    L.atomic_write(md_path, md)
    return dict(moved=moved, md_sha256=L.sha256_file(md_path), json_sha256=L.sha256_file(json_path))


def main(argv=None):   # pragma: no cover  (phase S only)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", type=Path, default=L.V7 / "selection" / "records.json")
    a = ap.parse_args(argv)
    print(json.dumps(write_board(a.records, L.O / "leaderboard.md", L.O / "leaderboard.json",
                                 supersede_dir=L.O / "superseded")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

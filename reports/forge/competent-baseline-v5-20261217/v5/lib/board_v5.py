"""board_v5: render THE one current leaderboard page (markdown + json) from v5 selection/records.json only.

board_v4's rules (statuses verbatim, never FAIL for a non-numerical outcome; DIVERGED is a numerical FAIL;
INELIGIBLE listed, not counted; v1, binding gate and U beside every exact verdict) plus, for policy v5 (SPEC-v5
section 9):
  * PX labelled score_cells.PX_LABEL ("selection task: observed at the v4 readout 2026-12-16") and the
    pre-registered pre-H1 identity as a 4th gating column; plan-(b) candidates show their recorded NOT_RUN /
    INELIGIBLE note, and "—" for an incomplete Pareto vector;
  * every label of every labelled candidate (v4 gap 1); the board refuses if a labelled candidate (records
    candidate_set.labelled, and candidates.json when its bytes still match the recorded sha) lost its labels;
  * header: checkout, cards, step-C manifest, pre-H1 receipt/chain/check_v2/ledger, anchors, carried, candidate set,
    integrity, plan (b), scope and the selection digest;
  * no absolute path anywhere in either output (v4 gap 2; critique I7): the board refuses to write.
Superseding: the current v4 page is copied byte for byte to O/superseded/leaderboard-v4.{md,json} once (a different
existing copy is refused; archived v4 bytes are never rewritten). Not bound at step B (critique I4): itests rehearse it.

    ${=PYV} lib/board_v5.py --records selection/records.json --md $O/leaderboard.md --json $O/leaderboard.json \
        --supersede-dir $O/superseded                       # tail -f v5/logs/board_v5.log
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import board_v3 as BV  # noqa: E402
import common  # noqa: E402
from score_cells import PX_LABEL  # noqa: E402  (one string for the PX label, review C9)

R8A, R8H, G1D, H1, PX, PRE = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1, common.ID_PROXY,
                              common.ID_PREH1)
SCHEMA = "leaderboard_competent_native_baseline_v5"
V4_SCHEMA = "leaderboard_competent_native_baseline_v4"
BV.SHORT.setdefault(PX, "px")
BV.SHORT.setdefault(PRE, "pre")
H1_PASS_WORDING = ("competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration "
                   "provisional, optimizer budget unequal")
EXPLAIN_IDS = (R8A, G1D, PX, PRE, R8H)
PX_COL = PX_LABEL
PRE_COL = "pre-registered, receipt edf07c7d"
CHECKOUT_TEXT = "master 0.18.1 presets + t4_nash_v3_placement + t4_nash_v3_placement_v2"


class BoardRefused(ValueError):
    """The board refused to write (labels dropped, absolute path, or a superseded copy that differs)."""


def _v(x):
    return x if isinstance(x, str) else json.dumps(x, sort_keys=True, separators=(",", ":"))


def labels_text(labels):
    return "; ".join(f"{k}: {_v(v)}" for k, v in sorted((labels or {}).items())) or "-"


def source_text(row):
    src = {}
    for t in (R8A, G1D, PX, PRE, R8H):
        c = row.get(t)
        if c:
            src.setdefault(("carried " if c.get("carried") else "ran on ") + str(c.get("source_label")), []).append(
                BV.SHORT[t])
    return "; ".join(f"{'/'.join(v)} {k}" for k, v in src.items()) or "-"


def pre_text(row):
    c, note = row.get(PRE), row.get("preh1_note")
    if c is None:
        return note or "NOT_RUN"
    return BV.cell_r8(c) + (f" ({note})" if note else "")


def layer_text(row):
    """D8: an incomplete gating vector (plan-(b) NOT_RUN) is shown as '—', never as a layer."""
    if not row.get("pareto") and any((row.get(t) or {}).get("status") != "COMPLETE" for t in (R8A, G1D, PX, PRE)):
        return "—"
    return BV.layer_text(row)


def build(r):
    rows, h1 = BV.build(r)
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    for row in rows:
        n = row["candidate"]
        cd = r["candidates"].get(n) or {}
        row.update({R8A: row["r8a"], G1D: row["g1d"], R8H: row["r8h"], PX: by.get((PX, n)), PRE: by.get((PRE, n)),
                    "px": by.get((PX, n)), "pre": by.get((PRE, n)), "cand_labels": cd.get("labels"),
                    "preh1_note": cd.get("preh1_note")})
        row["labels"][PX] = BV.label(by.get((PX, n)))
        row["labels"][PRE] = BV.label(by.get((PRE, n))) if by.get((PRE, n)) else (cd.get("preh1_note") or "NOT_RUN")
    return rows, h1


def label_problems(r):
    """Labelled candidates whose labels are missing from (or differ in) the records."""
    cs = r.get("candidate_set") or {}
    want = {n: None for n in cs.get("labelled") or []}
    path = common.O / str(cs.get("path") or "")
    if cs.get("path") and path.is_file() and common.sha256_file(path) == cs.get("sha256"):
        want.update(json.loads(path.read_text()).get("labels") or {})
    bad = []
    for n, lab in sorted(want.items()):
        got = (r["candidates"].get(n) or {}).get("labels")
        if not got or (lab is not None and common.canonical_json(got) != common.canonical_json(lab)):
            bad.append(n)
    sel = r.get("selection") or {}
    if sel.get("status") == "SELECTED" and sel.get("selected") in want and not sel.get("selected_labels"):
        bad.append(f"selection.selected_labels ({sel['selected']})")
    return bad


def anchors_text(r):
    a = r.get("anchors") or {}
    rows = a.get("anchors") or []
    if a.get("status") == "VALID":
        return (f"VALID: {len(rows)} anchor cells reproduced their reference fingerprints on the candidate checkout "
                f"({', '.join(sorted({BV.SHORT.get(x['identity'], x['identity']) + ' ' + x['candidate'] for x in rows}))}).")
    return f"{a.get('status') or 'MISSING'}: {a.get('reason')} (the whole selection is INVALID)."


def carried_text(r):
    c = r.get("carried") or {}
    split = ", ".join(f"{k} {v}" for k, v in sorted((c.get("split") or {}).items()))
    if c.get("status") == "VALID":
        return (f"VALID: {c.get('cells')} cells ({split}) re-scored read only, bound by sha and equal to their v4 "
                "records.")
    bad = c.get("invalid") or []
    return (f"{c.get('status') or 'MISSING'}: {c.get('reason') or ''}"
            + (f" {len(bad)} carried cell(s) INVALID: " + "; ".join(
                f"{x['candidate']} {BV.SHORT.get(x['identity'])}" for x in bad) if bad else "") + ".")


def preh1_text(r):
    p = r.get("preh1") or {}
    ch, led, sb = p.get("chain") or {}, p.get("ledger") or {}, p.get("step_b") or {}
    txt = (f"{p.get('status')}: receipt `{str(ch.get('receipt_sha256'))[:16]}` verify "
           f"{'ok' if not ch.get('receipt_verify') else ch.get('receipt_verify')}; chain step-C "
           f"`{str(ch.get('step_c_manifest_sha256'))[:16]}` / step-B `{str(ch.get('step_b_manifest_sha256'))[:16]}`; "
           f"check_v2 {(sb.get('check_v2') or {}).get('result')}; ledger {led.get('lines')} line(s), order "
           f"{led.get('order')}")
    if led.get("anomalies"):
        txt += f"; anomalies: {'; '.join(led['anomalies'])}"
    if led.get("reasons"):
        txt += f"; INVALID: {'; '.join(led['reasons'])}"
    return txt + "."


def plan_text(r):
    p = r.get("preh1") or {}
    return (f"plan (b): pre-H1 cells for {', '.join(p.get('plan') or [])} (the first selectable; the others "
            f"reference: calibration only, no selection value). {p.get('no_cell')}.")


def h1_lines(r, h1):
    out = []
    sel = r["selection"]
    if not h1:
        out.append(f"- `{H1}`: {sel.get('h1')}.")
    for c in h1:
        if BV.is_diverged(c):
            out.append(f"- {c['candidate']}: not confirmed at seed 0 (diverged) (exact FAIL at update "
                       f"{c.get('diverged_step')}).")
        elif c["status"] != "COMPLETE":
            out.append(f"- {c['candidate']}: {c['status']}" + (f" ({c['reason']})" if c.get("reason") else "")
                       + " - no confirmation available.")
        elif c["verdict"] == "PASS":
            labs = (r["candidates"].get(c["candidate"]) or {}).get("labels")
            out.append(f"- {c['candidate']}: {H1_PASS_WORDING}; labels: {labels_text(labs)} (exact PASS, v1 "
                       f"{BV.fmt_key(c['v1'])}, binding {c['binding_gate']}, terminal {c['terminal_passes']}/5).")
        else:
            out.append(f"- {c['candidate']}: not confirmed at seed 0 (exact FAIL, v1 {BV.fmt_key(c['v1'])}, binding "
                       f"{c['binding_gate']}, terminal {c['terminal_passes']}/5).")
    return out


def execution_text(r):
    """Critique I3: the cards are the v4 / pre-H1 declarations; new cells ran on the v5 checkout; v2 differs from its
    parent only from the update at which the fit-lr hold engages (1-D identities)."""
    eng = ((r.get("v5_controls") or {}).get("prefix_engage_step") or {})
    at = ", ".join(f"{BV.SHORT.get(i, i)} {k}" for i, k in sorted(eng.items()) if k is not None) or "not recorded"
    return (f"card `master` blocks are the v4 / pre-H1 declarations (38ce16c39); every new v5 cell executed on "
            f"{(r.get('checkout') or {}).get('commit')}; the t4_nash_v3_placement_v2 fit-lr hold engages at update "
            f"{at}, so in 1-D v2 differs from its parent only in the checks from that update on (the late terminal "
            "checks); in 2-D the centred radial step can act from step 0.")


def render_md(r, rows, h1, ex, records_rel, rec_sha):
    L = []
    A = L.append
    ck = r.get("checkout") or {}
    A("# Leaderboard: competent-native-baseline (current, policy v5)\n")
    A(f"Generated by `v5/lib/board_v5.py` from `{records_rel}` (sha256 `{rec_sha[:16]}`) only. This is the only "
      "current page for this goal; the policy v4 page is kept byte for byte under `superseded/`.\n")
    A(f"- **Checkout:** {ck.get('commit')} ({CHECKOUT_TEXT}; source sha256 `{str(ck.get('source_sha256'))[:16]}`); "
      f"DEFAULT_RECIPE {r.get('default_recipe')}.")
    A(f"- **Execution:** {execution_text(r)}")
    A("- **Cards:** " + "; ".join(f"`{i}` sha256 `{(v.get('card_sha256') or 'missing')[:16]}` ({v.get('card_state')})"
                               for i, v in r["identities"].items()))
    m = r.get("manifest") or {}
    A(f"- **Manifest (step C):** {m.get('status')} sha256 `{m.get('sha256') or 'missing'}`; freeze chain "
      f"{(r.get('freeze_chain') or {}).get('status')}.")
    A(f"- **Pre-H1:** {preh1_text(r)}")
    A(f"- **Anchors:** {anchors_text(r)}")
    A(f"- **Carried cells:** {carried_text(r)}")
    A(f"- **Candidate set:** {BV.candidate_set_text(r)}")
    A(f"- **Integrity:** {BV.integrity_text(r)}")
    A(f"- **Plan (b):** {plan_text(r)}")
    A(f"- **Scope:** {r['scope']} {BV.scope_ineligible_text(r)}")
    A(f"- **Uncertainty:** {r['uncertainty']}.")
    A(f"- **Selection digest:** `{str(r.get('selection_digest'))[:16]}`.\n")
    A(f"**{r['selection'].get('headline')}**\n")
    A("## Board\n")
    A("competent = exact sustained PASS on ring8 acquire, the proxy and the pre-H1 identity AND robust PASS on "
      "gaussian1d. v1 = worst check key over the 5 terminal checks (1 = pass line). U = [min, max] check key. "
      "Non-numerical statuses are shown verbatim (never FAIL). Labels are never a selection input.\n")
    A(f"| candidate | labels | source | {R8A} (gating) | {G1D} (gating) | {PX} (gating; {PX_COL}) | {PRE} (gating; "
      f"{PRE_COL}) | {R8H} (stability, non-gating) | competent | Pareto layer |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        name = row["candidate"] + (" (DEFAULT_RECIPE)" if row["default_recipe"] else "")
        cols = [name, labels_text(row.get("cand_labels")), source_text(row), BV.cell_r8(row["r8a"]),
                BV.cell_g1(row["g1d"]), BV.cell_r8(row["px"]), pre_text(row), BV.cell_hold(row["r8h"]),
                BV.competent_text(row), layer_text(row)]
        A("| " + " | ".join(BV._esc(c) for c in cols) + " |")
    A("")
    A("## Confirmation stage (H1, run once, never a Forge holdout)\n")
    L.extend(h1_lines(r, h1))
    A("")
    par = r.get("pareto") or {}
    A("## Pareto layers (endpoint dominance over the four gating identities, complete vectors, by cohort group)\n")
    for gi, g in enumerate(par.get("groups") or []):
        A(f"- Group G{gi}: " + "; ".join(f"L{li} = {', '.join(m)}" for li, m in enumerate(g["layers"])))
    A(f"- Not layered (incomplete vector, shown '—'): {len(par.get('ineligible') or {})} candidate(s).")
    for c, why in sorted((par.get("ineligible_candidates") or {}).items()):
        A(f"- {c}: INELIGIBLE, listed separately and not layered ({why}).")
    A("")
    A("## Explanations\n")
    for e in ex:
        A(f"- {e}")
    A("")
    return "\n".join(L) + "\n"


def supersede(md_path, json_path, dest_dir):
    """Copy a current policy-v4 page byte for byte to dest_dir/leaderboard-v4.{md,json} once; [] if the current page
    is not a v4 page or equal copies exist. A different existing copy is refused."""
    md_path, json_path, dest_dir = Path(md_path), Path(json_path), Path(dest_dir)
    if not json_path.exists():
        return []
    try:
        schema = json.loads(json_path.read_text()).get("schema")
    except ValueError:
        return []
    if schema != V4_SCHEMA:
        return []
    out = []
    for src, name in ((md_path, "leaderboard-v4.md"), (json_path, "leaderboard-v4.json")):
        dst = dest_dir / name
        if dst.exists():
            if dst.read_bytes() != src.read_bytes():
                raise BoardRefused(f"{dst.name} exists with different bytes (the superseded page is never rewritten)")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out.append(dst.name)
    return out


def write_board(records_path, md_path, json_path, log=None, supersede_dir=None):
    import score_cells
    if md_path is None or json_path is None:
        raise ValueError("board_v5 writes only to explicit output paths")
    rec_sha = common.sha256_file(records_path)
    r = json.loads(Path(records_path).read_text())
    bad = label_problems(r)
    if bad:
        raise BoardRefused(f"labels missing or changed in the records for {bad} (v4 gap 1)")
    rows, h1 = build(r)
    ex = BV.explanations(r, EXPLAIN_IDS)
    records_rel = score_cells.relativize(str(Path(records_path).resolve()))
    md = render_md(r, rows, h1, ex, records_rel, rec_sha)
    js = dict(schema=SCHEMA, current=True, generated_by="v5/lib/board_v5.py", records=records_rel,
              records_sha256=rec_sha, checkout=r.get("checkout"), master_commit=r.get("master_commit"),
              identities=r["identities"], manifest=r.get("manifest"), freeze_chain=r.get("freeze_chain"),
              preh1=r.get("preh1"), preh1_text=preh1_text(r), execution_text=execution_text(r), plan_text=plan_text(r), anchors_text=anchors_text(r),
              carried_text=carried_text(r), scope=r["scope"], scope_ineligible_text=BV.scope_ineligible_text(r),
              candidate_set_text=BV.candidate_set_text(r), integrity_text=BV.integrity_text(r),
              headline=r["selection"].get("headline"), selection=r["selection"],
              selection_digest=r.get("selection_digest"), columns=dict(px=PX_COL, pre=PRE_COL),
              board=[dict(candidate=x["candidate"], labels=x["labels"], candidate_labels=x.get("cand_labels"),
                          source=source_text(x), competent=x["competent"], competent_reason=x["competent_reason"],
                          pareto=x["pareto"], pareto_text=layer_text(x), preh1_note=x.get("preh1_note"),
                          r8a=BV._slim(x["r8a"]), g1d=BV._slim(x["g1d"]), px=BV._slim(x["px"]),
                          pre=BV._slim(x["pre"]), r8h=BV._slim(x["r8h"])) for x in rows],
              confirmation=[BV._slim(c) for c in h1], pareto=r.get("pareto"), explanations=ex)
    leaks = score_cells.absolute_paths(js) + score_cells.absolute_paths(md, "md")
    if leaks:
        raise BoardRefused(f"absolute path(s) in the board output: {leaks[:3]}")
    copied = supersede(md_path, json_path, supersede_dir) if supersede_dir else []
    js["superseded"] = copied
    out = dict(md=BV._atomic_write(md_path, md),
               json=BV._atomic_write(json_path, json.dumps(js, indent=1, allow_nan=False) + "\n"), superseded=copied)
    if log:
        log("board", md=score_cells.relativize(str(Path(md_path).resolve())), md_sha256=out["md"],
            json=score_cells.relativize(str(Path(json_path).resolve())), json_sha256=out["json"], superseded=copied)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--md", type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--supersede-dir", type=Path, default=None,
                    help="copy a current v4 page here byte for byte before replacing it (O/superseded)")
    ap.add_argument("--log", type=Path, default=common.V5 / "logs" / "board_v5.log")
    a = ap.parse_args(argv)
    from score_cells import Log
    try:
        print(json.dumps(write_board(a.records, a.md, a.json, Log(a.log), a.supersede_dir)))
    except BoardRefused as error:
        print(json.dumps(dict(refused=str(error))))
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

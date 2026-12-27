"""rank_v7 truth table, score_cells_v7 (margins recorded only, r4 calibration, attempts, labels), board_v7."""
import copy
import json
import shutil

import pytest

import v7_layout as L
import board_v7 as BV
import commit_v7 as CM
import rank_v7 as R
import score_cells_v7 as SC
import stream_v7 as S
import v7help as H

P = dict(status="COMPLETE", verdict="PASS", terminal_passes=5)
F = dict(status="COMPLETE", verdict="FAIL", terminal_passes=2)
DIV = dict(status="DIVERGED", verdict="FAIL")
ERR = dict(status="ERROR")
FLOOR_P = {i: P for i in S.FLOOR}


def sel(preh, h=None, floor=None, order=("A", "B"), **kw):
    floor = floor or {n: FLOOR_P for n in order}
    kw["holdout"] = {"preH": "ADMITTED", "H": "ADMITTED", **kw.get("holdout", {})}
    return R.select(list(order), floor, preh, h or {}, floor_ids=S.FLOOR, **kw)


@pytest.mark.parametrize("args,status,selected", [
    (dict(preh={"A": P, "B": P}), "SELECTED_PRE_H", "A"),                       # preference order, not margin
    (dict(preh={"A": P, "B": P}, order=("B", "A")), "SELECTED_PRE_H", "B"),
    (dict(preh={"A": F, "B": P}), "SELECTED_PRE_H", "B"),
    (dict(preh={"A": DIV, "B": P}), "SELECTED_PRE_H", "B"),
    (dict(preh={"A": ERR, "B": P}), "UNDETERMINED", None),                      # earlier-preferred undetermined
    (dict(preh={"A": dict(P, terminal_passes=4), "B": F}), "INVALID", None),     # inconsistent score
    (dict(preh={"A": F, "B": F}), "PREH_FAIL", None),
    (dict(preh={"A": P}, h={"A": P}), "H_CONFIRMED", "A"),
    (dict(preh={"A": P}, h={"A": F}), "H_FAIL", "A"),
    (dict(preh={"A": P}, h={"A": DIV}), "H_FAIL", "A"),
    (dict(preh={"A": P}, h={"A": ERR}), "UNDETERMINED", "A"),
    (dict(preh={"A": P}, h_decision="H_NOT_RUN"), "H_NOT_RUN", "A"),
    (dict(preh={"A": P}, holdout={"preH": "NOT_ADMITTED"}), "BLOCKED", None),
    (dict(preh={"A": P}, holdout={"H": "NO_LAW"}), "BLOCKED", "A"),
    (dict(preh={"A": P}, h={"A": P}, holdout={"H": "NO_LAW"}), "BLOCKED", "A"),
    (dict(preh={"A": P}, h={"A": F}, h_decision="H_NOT_RUN"), "H_FAIL", "A"),        # a cell exists -> rank it
    (dict(preh={"A": P}, h_decision="H_NOT_RUN", h_started=True), "INVALID", "A"),
    (dict(preh={"A": P}, h={"B": P}), "INVALID", "A"),                              # H cell, non-selected
    (dict(preh={"A": P}, holdout={"preH": None}), "BLOCKED", None),                 # missing status != ADMITTED
    (dict(preh={"A": P}, h={"A": P}, holdout={"H": None}), "BLOCKED", "A"),
    (dict(preh={"A": P}, integrity_statuses=["INVALID"]), "INVALID", None),     # r4 INVALID stops all
    (dict(preh={"A": dict(status="INVALID")}), "INVALID", None),
    (dict(preh={"A": P}, h_pending=True), "H_PENDING", "A"),                     # E22: within the H run deadline
    (dict(preh={"A": P}, h_pending=False), "H_LAPSED", "A"),                     # after it: non-confirmation
    (dict(preh={"A": P}, h={"A": P}, h_pending=False), "H_CONFIRMED", "A"),      # a cell exists -> rank it
    (dict(preh={"A": P}, h_decision="H_NOT_RUN", h_pending=False), "H_NOT_RUN", "A"),
    (dict(preh={"A": P}, holdout={"preH": "ABANDONED"}), "ABANDONED", None),     # E26: own final outcome
    (dict(preh={}, holdout={"preH": "ABANDONED"}), "ABANDONED", None),
    (dict(preh={"A": P}, holdout={"H": "ABANDONED"}), "ABANDONED", "A"),
    (dict(preh={"A": P}, h={"A": P}, h_late=True), "H_LAPSED", "A"),            # E27: late H cell is final lapse
    (dict(preh={"A": P}, h={"A": F}, h_late=True), "H_LAPSED", "A"),
])
def test_rank_truth_table(args, status, selected):
    out = sel(**args)
    assert (out["status"], out["selected"]) == (status, selected)
    assert R.CEILING in out["headline"] or status not in ("H_CONFIRMED", "SELECTED_PRE_H", "H_NOT_RUN")


def test_claim_wording_e24():
    """E24: the ceiling says two post-commitment draws from one family, host and initialization, never independent
    trials as a claim; the confirmed headline carries it; residuals point at E25."""
    assert "two post-commitment draws from one family, host and initialization" in R.CEILING
    assert "not independent trials" in R.CEILING and "E25" in R.CEILING
    out = sel(preh={"A": P}, h={"A": P})
    assert "two post-commitment draws" in out["headline"]
    assert "H_LAPSED" in sel(preh={"A": P}, h_pending=False)["headline"]
    ab = sel(preh={"A": P}, holdout={"preH": "ABANDONED"})["headline"]
    assert ab.startswith("ABANDONED") and "final non-confirmation" in ab and "owner decision" not in ab
    assert {"ABANDONED", "H_PENDING", "H_LAPSED"} <= set(CM.OUTCOME_LABELS)
    d = H.r0_doc()
    assert "at least MARGIN (60 s) before t(R*)" in d["draw"]["attestation"] and "ABANDONED" in d["outcome_labels"]


def test_floor_paths():
    fail = dict(FLOOR_P, **{S.ID_R8H: F})
    div = dict(FLOOR_P, **{S.ID_PX: DIV})
    und = dict(FLOOR_P, **{S.ID_PRE2: ERR})
    out = sel({"B": P}, floor={"A": fail, "B": FLOOR_P})
    assert out["floor"] == {"A": "DEV_FLOOR_FAIL", "B": "FLOOR_PASS"} and out["selected"] == "B"
    assert sel({}, floor={"A": div, "B": fail})["status"] == "NO_CANDIDATE"
    assert sel({"B": P}, floor={"A": und, "B": FLOOR_P})["status"] == "UNDETERMINED"
    assert sel({"A": P}, floor={"A": dict(FLOOR_P, **{S.ID_G1D: dict(status="INVALID")}), "B": FLOOR_P})[
        "status"] == "INVALID"
    out = sel({"A": P, "B": P}, floor={"A": fail, "B": FLOOR_P})             # pre-H cell of a floor-dropped candidate
    assert out["status"] == "INVALID" and "did not survive" in out["headline"]


# ---------------------------------------------------------------- score_all on a synthetic world
REFS = H.REFS
FC = H.fc_doc(H.h("r0"), ("candA", "candB"))
R4 = FC["calibration_reference"]["name"]


def attempts(preh=None, h=None, floor_override=None):
    att = {"floor": {n: {i: [H.raw(i, n)] for i in S.FLOOR} for n in ("candA", "candB", R4)}, "preH": {}, "H": {}}
    for (n, i), a in (floor_override or {}).items():
        att["floor"][n][i] = a
    for n, a in (preh or {}).items():
        att["preH"][n] = {"preH": a}
    for n, a in (h or {}).items():
        att["H"][n] = {"H": a}
    return att


ALLOWED = {p: {n: 1 for n in ("candA", "candB", R4)} for p in ("preH", "H")}


def score(att, **kw):
    kw.setdefault("holdout", {"preH": "ADMITTED", "H": "ADMITTED"})
    kw.setdefault("allowed", ALLOWED)
    return SC.score_all(fc=FC, fc_sha256=H.h("fc"), refs=REFS, attempts=att, **kw)


def test_margins_recorded_for_every_runner_never_select():
    att = attempts(preh={"candA": [H.raw("preH", "candA", e=0.9)], "candB": [H.raw("preH", "candB", e=0.1)],
                         R4: [H.raw("preH", R4, e=0.5, verdict="FAIL", passes=0)]})
    r = score(att)
    assert r["selection"]["selected"] == "candA" and r["selection"]["tie_break"] == "declared preference order"
    assert set(r["margins"]["preH"]) == {"candA", "candB", R4}
    assert r["margins"]["preH"]["candB"] == dict(v1_second=0.1, max_exceedance=0.1, one_minus_e=0.9)
    att2 = copy.deepcopy(att)
    att2["preH"]["candA"]["preH"][0].update(v1=[0, 0.99], v1_e=0.99)     # margins never order
    att2["preH"]["candB"]["preH"][0].update(v1=[0, 0.0], v1_e=0.0)
    att2["preH"][R4]["preH"][0].update(verdict="PASS", terminal_passes=5)  # r4 flip: calibration only
    r2 = score(att2)
    assert r2["selection"] == r["selection"] and r2["selection_digest"] == r["selection_digest"]
    assert not any(k in json.dumps(r["selection"]) for k in ("max_exceedance", "one_minus_e", "v1_second", "0.9"))


def test_r4_invalid_is_shared_integrity():
    r = score(attempts(preh={"candA": [H.raw("preH", "candA")]},
                       floor_override={(R4, S.ID_R8A): [H.raw(S.ID_R8A, R4, hsh="x" * 64)]}))
    assert r["selection"]["status"] == "INVALID"
    assert r["calibration"]["cells"]["floor"][S.ID_R8A]["underlying"]["verdict"] == "PASS"


def test_short_complete_run_is_incomplete_and_invalid_keeps_underlying():
    r = score(attempts(floor_override={("candA", S.ID_PX): [H.raw(S.ID_PX, "candA", n=600)]},
                       preh={"candB": [H.raw("preH", "candB")]}))
    c = r["cells"]["floor"]["candA"][S.ID_PX]
    assert c["status"] == "INCOMPLETE" and c["underlying"]["status"] == "COMPLETE"
    assert r["selection"]["status"] == "UNDETERMINED"
    r = score(attempts(preh={"candA": [H.raw("preH", "candA", hsh="d" * 64)]}))
    c = r["cells"]["preH"]["candA"]["preH"]
    assert c["status"] == "INVALID" and c["underlying"]["verdict"] == "PASS" and r["selection"]["status"] == "INVALID"


def test_diverged_is_numerical_fail_not_incomplete():
    r = score(attempts(floor_override={("candA", S.ID_R8A): [H.raw(S.ID_R8A, "candA", status="DIVERGED",
                                                                     verdict="FAIL", n=300)]},
                       preh={"candB": [H.raw("preH", "candB")]}))
    assert r["selection"]["floor"]["candA"] == "DEV_FLOOR_FAIL" and r["selection"]["selected"] == "candB"
    assert r["cells"]["floor"]["candA"][S.ID_R8A]["status"] == "DIVERGED"


@pytest.mark.parametrize("kw,why", [(dict(hsh="d" * 64), "prefix"), (dict(init={"G": "x"}), "initial_models"),
                                    (dict(n=1300), "no reference prefix"), (dict(core_sha="e" * 64), "FC recipe")])
def test_diverged_prefix_checked_invalid_beats_diverged(kw, why):
    """A DIVERGED cell whose consumed prefix / init / recipe differ is INVALID, not a FAIL."""
    c = SC.score_cell(H.raw(S.ID_R8A, "candA", status="DIVERGED", verdict="FAIL", **{"n": 300, **kw}),
                      REFS[S.ID_R8A], phase="floor", expect=dict(name="candA", recipe_core_sha256=H.core("candA")))
    assert c["status"] == "INVALID" and c["underlying"]["status"] == "DIVERGED"
    assert any(why in x for x in c["stream"]["problems"])


def test_scoring_binds_recipe_and_consumption():
    exp = dict(name="candA", recipe_core_sha256=H.core("candA"))
    ok = SC.score_cell(H.raw(S.ID_R8A, "candA"), REFS[S.ID_R8A], phase="floor", expect=exp)
    assert ok["status"] == "COMPLETE"
    for kw, want in ((dict(core_sha=H.h("x")), "INVALID"), (dict(batch=64), "BLOCKED"), (dict(seed=1), "BLOCKED"),
                     (dict(batch=None), "INVALID")):
        assert SC.score_cell(H.raw(S.ID_R8A, "candA", **kw), REFS[S.ID_R8A], phase="floor", expect=exp)[
            "status"] == want, kw
    c = SC.score_cell(H.raw(S.ID_R8A, "candA"), REFS[S.ID_R8A], phase="floor", expect=dict(exp, name="candB"))
    assert c["status"] == "INVALID"
    blocked = SC.score_cell(H.raw(S.ID_R8A, "candA", status="DIVERGED", n=300), REFS[S.ID_R8A], phase="floor",
                            consumption=["delta touches batch_size"])
    assert blocked["status"] == "BLOCKED"                                     # BLOCKED beats DIVERGED


def test_attempt_rules():
    ck = [dict(step=50, sha256="1"), dict(step=100, sha256="2")]
    ok = [H.raw("preH", "candA", status="ERROR", verdict=None, passes=None, checks=ck[:1]),
          H.raw("preH", "candA", checks=ck)]
    assert SC.resolve(ok, REFS["preH"], phase="preH", allowed=2)["status"] == "COMPLETE"
    bad_prefix = [ok[0], H.raw("preH", "candA", checks=[dict(step=50, sha256="X"), ck[1]])]
    assert SC.resolve(bad_prefix, REFS["preH"], phase="preH", allowed=2)["status"] == "INVALID"
    two = [H.raw("preH", "candA", content="c1"), H.raw("preH", "candA", content="c2")]
    assert SC.resolve(two, REFS["preH"], phase="preH", allowed=2)["status"] == "INVALID"
    assert SC.resolve(ok, REFS["preH"], phase="preH", allowed=1)["status"] == "INVALID"
    assert SC.resolve([], REFS["preH"], phase="preH")["status"] == "NOT_RUN"
    none = SC.resolve(ok[1:], REFS["preH"], phase="preH", allowed=None)          # no ledger allowance != unlimited
    assert none["status"] == "INVALID" and "allowance" in none["attempt_problems"][0]
    assert SC.resolve(ok[1:], REFS[S.ID_R8A], phase="floor")["status"] == "COMPLETE"


def test_attempt_rules_on_disk_rerun_rule_and_content_hash():
    """Item 6 (fix pass 3): holdout COMPLETE without a content hash is INVALID; an earlier attempt that is COMPLETE
    or has a terminal number makes the binding record INVALID (floor_v7.rerun_check's rule at scoring); > 1 + 2
    attempts is INVALID even with a matching allowance."""
    ck = [dict(step=50, sha256="1"), dict(step=100, sha256="2")]
    err = H.raw("preH", "candA", status="ERROR", verdict=None, passes=None, checks=ck[:1])
    good = H.raw("preH", "candA", checks=ck)
    assert SC.resolve([err, good], REFS["preH"], phase="preH", allowed=2)["status"] == "COMPLETE"
    nohash = SC.resolve([dict(good, content_sha256=None)], REFS["preH"], phase="preH", allowed=1)
    assert nohash["status"] == "INVALID" and "content hash" in nohash["attempt_problems"][0]
    assert SC.resolve([dict(good, content_sha256=None)], REFS[S.ID_R8A], phase="floor")["status"] == "COMPLETE"
    term = SC.resolve([dict(err, terminal_passes=3), good], REFS["preH"], phase="preH", allowed=2)
    assert term["status"] == "INVALID" and "earlier attempt" in " ".join(term["attempt_problems"])
    first_done = SC.resolve([good, dict(good)], REFS["preH"], phase="preH", allowed=2)
    assert first_done["status"] == "INVALID" and "earlier attempt is COMPLETE" in " ".join(first_done["attempt_problems"])
    noref = SC.resolve([good], None, phase="preH", allowed=1)                 # item 2: no frozen stream-ref
    assert noref["status"] == "INVALID" and "no bound stream reference" in json.dumps(noref), noref
    four = SC.resolve([err, err, err, good], REFS["preH"], phase="preH", allowed=4)
    assert four["status"] == "INVALID" and any("1 + 2 reruns" in x for x in four["attempt_problems"])


def test_labels_carried_and_relative_paths():
    r = score(attempts(preh={"candA": [H.raw("preH", "candA")]}))
    lab = r["labels"]["candidates"]["candA"]
    assert lab["arms"].startswith("3 dev arms (field total 6, discarded 4; self-reported")
    assert r["labels"]["r4"] == SC.R4_LABEL and r["cells"]["floor"]["candA"][S.ID_R8A]["label"] == SC.FLOOR_LABEL
    fc = copy.deepcopy(FC)
    fc["candidates"][0]["commit"] = "/Users/x/repo"
    with pytest.raises(L.Refused, match="absolute"):
        SC.score_all(fc=fc, fc_sha256=H.h("fc"), refs=REFS, attempts=attempts())


# ---------------------------------------------------------------- board
def _records(tmp_path, **kw):
    r = score(attempts(preh={"candA": [H.raw("preH", "candA")]}), **kw)
    p = tmp_path / "v7" / "selection" / "records.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(r, sort_keys=True))
    return p


def _pages(tmp_path):
    md, js = tmp_path / "leaderboard.md", tmp_path / "leaderboard.json"
    shutil.copyfile(L.O / "leaderboard.md", md)
    shutil.copyfile(L.O / "leaderboard.json", js)
    return md, js


def test_board_supersedes_v61_byte_for_byte_and_carries_labels(tmp_path):
    rec = _records(tmp_path)
    md, js = _pages(tmp_path)
    v61 = md.read_bytes(), js.read_bytes()
    sup = tmp_path / "superseded"
    out = BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)
    assert out["moved"] == ["leaderboard-v6.1.md", "leaderboard-v6.1.json"]
    assert (sup / "leaderboard-v6.1.md").read_bytes() == v61[0] and (sup / "leaderboard-v6.1.json").read_bytes() == v61[1]
    text, doc = md.read_text(), json.loads(js.read_text())
    for s in (SC.R4_LABEL, SC.FLOOR_LABEL, R.CEILING, SC.MARGIN_NOTE, "3 dev arms (field total 6, discarded 4; self-reported, not verifiable)"):
        assert s in text and s in json.dumps(doc)
    assert doc["records"] == "v7/selection/records.json" and not L.absolute_paths(doc) and "/Users/" not in text
    assert "max_exceedance" not in text and "one_minus_e" not in json.dumps(doc)       # margins stay in records
    BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)                      # v7 page replaced in place


def test_board_refusals(tmp_path):
    rec = _records(tmp_path)
    md, js = _pages(tmp_path)
    sup = tmp_path / "superseded"
    sup.mkdir()
    (sup / "leaderboard-v6.1.md").write_text("other bytes")
    with pytest.raises(BV.BoardRefused, match="different bytes"):
        BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)
    (sup / "leaderboard-v6.1.md").unlink()
    md.write_text(md.read_text() + "edited\n")
    with pytest.raises(BV.BoardRefused, match="unexpected bytes"):
        BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)
    js.write_text(json.dumps({"schema": "leaderboard_v5"}))
    with pytest.raises(BV.BoardRefused, match="neither"):
        BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)
    r = json.loads(rec.read_text())
    del r["labels"]["candidates"]["candA"]["delta"]
    rec.write_text(json.dumps(r))
    with pytest.raises(BV.BoardRefused, match="candA.delta"):
        BV.write_board(rec, md, js, supersede_dir=sup, base=tmp_path)

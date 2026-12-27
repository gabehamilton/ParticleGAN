"""Fix pass 13 (ERRATA-v7 E63-E67): a torn cell.json is no answer, an unanswered check is frozen only by the owner,
and R0 declares every label. Each test kills a named P13 mutant."""
import json
import os
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import rank_v7 as RK
import records_v7 as RC
import result_v7 as RW
import stream_v7 as S
import v7help as H
from test_fix11_v7 import FAIL, NAMES, PASS, _cell, _d, _law, _scorer, _to_h, w  # noqa: F401
from test_fix12_v7 import _attempts, _mute


# ------------------------------------------------------------------ 1: a torn cell.json is no answer (E63, E70)
@pytest.mark.parametrize("torn", ["", "{", "[]", b"\xff"])
@pytest.mark.parametrize("who", ["candA", CM.R4])
def test_a_torn_cell_is_no_answer(w, monkeypatch, who, torn):
    """At every clock a check without an answer: nothing is written, except by the owner's flag after the deadline
    (UNDETERMINED). Its scorer is never called. The restored bytes score as before."""
    _attempts(w, "none", [])
    cell = _d(w, "preH", who) / "cell.json"
    good = cell.read_bytes()
    cell.write_bytes(torn if isinstance(torn, bytes) else torn.encode())
    monkeypatch.setattr(RC, "holdout_scorer", lambda k: lambda i, n, d: pytest.fail("scored a torn cell")
                        if Path(d) == cell.parent else _scorer(i, n, d))
    for now in (w.sd - w.lead - 1, w.sd - w.lead, w.sd - 1, w.sd):
        with pytest.raises(L.Transient):
            RC.records_stage(w.v7, "preH", now=now)
    rec = RC.records_stage(w.v7, "preH", now=w.sd, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["unanswered"] == [f"preH/{who}/preH scorer"]
    monkeypatch.setattr(RC, "holdout_scorer", lambda k: _scorer)
    cell.write_bytes(good)
    assert "unanswered" not in RC.records_stage(w.v7, "preH", now=w.sd)


@pytest.mark.parametrize("who", ["candA", CM.R4])
def test_a_torn_floor_cell_is_no_answer(w, who):
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    (w.v7 / "selection" / "floor-records.json").unlink()                                 # not frozen yet
    (w.v7 / "runs" / "floor" / S.ID_PX / who / "cell.json").write_text("{")
    for now in (fdl - w.lead - 1, fdl - 1, fdl):
        with pytest.raises(L.Transient):
            RC.records_stage(w.v7, "floor", now=now)


@pytest.mark.parametrize("torn", ["{", "[]"])
def test_a_torn_h_cell_is_not_a_late_one(w, tsa, torn):
    """No answer about its completion time: never H_LAPSED; after the deadline UNDETERMINED on the owner's flag."""
    dl = _to_h(w, tsa)
    (_d(w, "H", "candA") / "cell.json").write_text(torn)
    for now in (dl - w.lead - 1, dl - w.lead, dl):
        with pytest.raises(L.Transient):
            RC.records_stage(w.v7, "H", now=now)
    rec = RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["h_late"] is False
    assert rec["unanswered"] == ["H completion time", "H/candA/H scorer"]


# ------------------------------------------------------------------ 4: --freeze-unanswered (E64)
def test_an_unanswered_check_is_frozen_only_by_the_owner(w, tsa, monkeypatch):
    dl = _to_h(w, tsa)
    monkeypatch.setattr(RW, "write_stage", w.real_write)
    out = w.v7 / "selection" / "final"
    _mute(monkeypatch, _d(w, "H", CM.R4))
    with pytest.raises(L.Transient, match="--freeze-unanswered"):
        RC.records_stage(w.v7, "H", now=dl)
    assert not out.exists()                                                      # a blip is not permanent
    with pytest.raises(L.Transient):                                             # the flag never opens the clock early
        RC.records_stage(w.v7, "H", now=dl - 1, freeze_unanswered=True)
    RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    raw = (out / "records.json").read_bytes()
    rec = json.loads(raw)
    assert rec["freeze_unanswered"] is True and rec["selection"]["status"] == "UNDETERMINED"
    L.sidecar(out / "selection.json").unlink()
    RC.records_stage(w.v7, "H", now=dl + 5)                                      # frozen: completed without the flag
    L.read_receipt(out / "selection.json")
    assert (out / "records.json").read_bytes() == raw


def test_the_flag_changes_nothing_when_every_check_answers(w, tsa):
    dl = _to_h(w, tsa)
    rec = RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    assert rec["selection"]["status"] == "H_CONFIRMED" and "freeze_unanswered" not in rec


def test_records_cli_passes_the_flag(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(RC, "records_stage", lambda *a, **k: seen.append(k["freeze_unanswered"]) or {})
    for extra in ([], ["--freeze-unanswered"]):
        assert RC.main(["records", "--stage", "H", *extra]) == 0
    assert seen == [False, True]


# ------------------------------------------------------------------ 5: the v6 fingerprint's read errors (E66)
def test_an_unreadable_file_is_no_v6_fingerprint_reject(tmp_path):
    class Reject(Exception):
        pass
    p = tmp_path / "exact-tap.json"

    def fp(identity, d):
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError) as e:
            raise Reject("unreadable") from None                                 # as v6 _load_json
    sc = RC.V6Scorer.__new__(RC.V6Scorer)
    sc.SC = types.SimpleNamespace(_Reject=Reject, fingerprint=fp)
    assert sc.fingerprint(S.ID_R8A, tmp_path) is None                            # missing
    p.write_text("{")
    assert sc.fingerprint(S.ID_R8A, tmp_path) is None                            # malformed
    os.chmod(p, 0)
    with pytest.raises(L.Transient, match="PermissionError"):
        sc.fingerprint(S.ID_R8A, tmp_path)


# ------------------------------------------------------------------ 6, 7: what R0 declares (E67)
def test_r0_declares_every_label():
    r0 = H.r0_doc()
    assert {"COMPLETE", "INCOMPLETE", "NOT_MEASURED", RK.UNANSWERED, "FLOOR_PASS", "FLOOR_UNDETERMINED"} <= set(r0["cell_labels"])
    assert set(RK.HEADLINES) <= set(r0["outcome_labels"]) and set(RW.RECOMMEND) <= set(r0["outcome_labels"])


# ------------------------------------------------------------------ 9: missing coverage
@pytest.mark.parametrize("who", ["candA", "candB", CM.R4])
def test_an_unread_preh_cell_never_selects(w, monkeypatch, who):
    _attempts(w, "none", [])
    _mute(monkeypatch, _d(w, "preH", who))
    rec = RC.records_stage(w.v7, "preH", now=w.sd, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["selection"]["selected"] is None
    for un, want in (((), "SELECTED_PRE_H"), (["x"], "UNDETERMINED")):           # the rank rule itself, any clock
        s = RK.select(["candA"], {"candA": {}}, {"candA": PASS}, {}, floor_ids=(), holdout={"preH": "ADMITTED"}, unanswered=un)
        assert s["status"] == want


def test_each_stage_uses_its_own_run_lead(w, tsa, monkeypatch):
    """The floor and pre-H windows end at their deadline - lead.preH, the H window at its deadline - lead.H."""
    dl = _to_h(w, tsa, names=())
    _law(w.v7, "H", ("candA", CM.R4))
    lead = dict(preH=300, H=900)
    monkeypatch.setattr(CM, "run_lead", lambda p, kind: lead[kind])
    (w.v7 / "runs" / "floor" / S.ID_R8A / "candB").rename(w.v7 / "gone")
    _d(w, "preH", "candB").rename(w.v7 / "gone2")
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    for stage, end in (("floor", fdl - 300), ("preH", w.sd - 300), ("H", dl - 900)):
        assert RC.stage_open_problems(w.v7, stage, None, now=end - 1), stage
        assert RC.stage_open_problems(w.v7, stage, None, now=end) == [], stage

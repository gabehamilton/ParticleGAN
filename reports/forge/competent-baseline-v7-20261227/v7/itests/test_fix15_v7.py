"""Fix pass 15 (ERRATA-v7 E73-E76): a missing anchor after t(R*) is BLOCKED through the draw itself, and a floor record
that cannot be read or committed is a refusal with a terminal path. Each test kills a named P15 mutant."""
import json
import os

import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import records_v7 as RC
import stream_v7 as S
import test_ledger_draw_v7 as T
from test_fix11_v7 import _to_h, w  # noqa: F401
from test_fix12_v7 import _attempts


# ------------------------------------------------------------------ 1: the draw gate comes first (E73)
@pytest.mark.parametrize("gone", ["token", "commit"])
def test_a_missing_floor_anchor_after_r_star_is_written_blocked(tmp_path, tsa, gone):
    v7, r0, fc, fl, r = T._floor_anchor(tmp_path, tsa)
    (fl.with_suffix(".tsr") if gone == "token" else fl).unlink()
    out, t = v7 / "holdout" / "preH" / "draw" / "draw-result.json", L.B.round_time(r)
    with pytest.raises(L.Refused) as e:
        T._draw(v7, r0, fc, fl, r, tsa, now=t - 1)
    assert not isinstance(e.value, CM.Blocked) and not out.exists()                # before t(R*): retryable
    b = T.Beacon()
    assert T._draw(v7, r0, fc, fl, r, tsa, now=t, beacon_fn=b)["status"] == "BLOCKED"
    assert "floor commit missing or unstamped at t(R*)" in L.read_receipt(out)[0]["reason"] and b.calls == 0


def test_a_missing_selection_receipt_after_r_star2_is_written_blocked(tmp_path, tsa):
    v7, _, _, _, _, r2, kw = T._h_world(tmp_path, tsa)
    kw["sel"].unlink()
    assert D.draw("H", now=L.B.round_time(r2), beacon_fn=T.Beacon(), **kw)["status"] == "BLOCKED"
    assert "selection receipt missing" in L.read_receipt(v7 / "holdout" / "H" / "draw" / "draw-result.json")[0]["reason"]


def test_the_chain_and_manifest_are_still_checked(tmp_path, tsa):
    v7, r0, fc, fl, r = T._floor_anchor(tmp_path, tsa)
    b = T.Beacon()
    with pytest.raises(L.Refused, match="draw gate"):
        T._draw(v7, r0, fc, fl, r, tsa, manifest=tmp_path / "none.json", beacon_fn=b)
    assert b.calls == 0 and not (v7 / "holdout" / "preH" / "draw" / "draw-result.json").exists()


# ------------------------------------------------------------------ 3: unreadable floor records (E75)
@pytest.mark.parametrize("stage", ["preH", "H"])
@pytest.mark.parametrize("fault", ["absent", "unreadable", "torn", "other", "no_commit_key"])
def test_unread_floor_records_are_no_answer(w, tsa, stage, fault):
    dl = _to_h(w, tsa) if stage == "H" else w.sd
    if stage == "preH":
        _attempts(w, "none", [])
    p = w.v7 / "selection" / "floor-records.json"
    raw, fl = p.read_bytes(), w.v7 / "commit" / "FLOOR-COMMIT.json"
    flraw = fl.read_bytes()
    if fault == "absent":
        p.unlink()
    elif fault == "unreadable":
        os.chmod(p, 0)
    elif fault == "no_commit_key":
        doc = json.loads(flraw)
        del doc["floor_records_sha256"]
        fl.unlink()
        L.sidecar(fl).unlink()
        L.write_receipt(fl, doc)
    else:
        p.write_bytes(raw[:100] if fault == "torn" else raw + b"\n")
    for now in (dl - w.lead, dl):
        with pytest.raises(L.Transient):
            RC.records_stage(w.v7, stage, now=now)
    rec = RC.records_stage(w.v7, stage, now=dl, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["unanswered"] == ["floor records"]
    assert rec["cells"]["floor"] == {}                                            # never the live floor runs (E68)
    if fault in ("absent", "unreadable", "torn", "other"):
        if fault == "unreadable":
            os.chmod(p, 0o644)
        p.write_bytes(raw)
        assert "unanswered" not in RC.records_stage(w.v7, stage, now=dl)


# ------------------------------------------------------------------ 4: a flagged floor record is not committed (E76)
def test_a_flagged_floor_record_has_no_outcome_to_commit(w):
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    (w.v7 / "selection" / "floor-records.json").unlink()
    (w.v7 / "runs" / "floor" / S.ID_PX / CM.R4 / "cell.json").write_text("{")
    rec = RC.records_stage(w.v7, "floor", now=fdl, freeze_unanswered=True)
    with pytest.raises(L.Refused, match="floor outcome UNDETERMINED.*no floor commit"):
        CM.floor_outcome(L.read_receipt(w.fc)[0], rec)

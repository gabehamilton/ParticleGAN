"""Fix pass 14 (ERRATA-v7 E68-E72): deletions. The holdout stages use the frozen floor and never the floor runs, an
unreadable cell is no answer, and R0's strings say only what the code does. Each test kills a named P14 mutant."""
import errno
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import records_v7 as RC
import stream_v7 as S
import v7help as H
from test_fix11_v7 import FAIL, PASS, _cell, _d, _law, _to_h, w  # noqa: F401
from test_fix12_v7 import _attempts


def _records(w, stage, now):
    return RC.records_stage(w.v7, stage, now=now)


# ------------------------------------------------------------------ 1: the holdouts use the frozen floor (E68)
@pytest.mark.parametrize("stage", ["preH", "H"])
def test_the_holdout_stages_never_read_the_floor_runs(w, tsa, stage):
    """A hung floor runner, a torn, changed or missing floor cell after the floor commit changes nothing."""
    dl = _to_h(w, tsa) if stage == "H" else w.sd
    if stage == "preH":
        _attempts(w, "none", [])
    now = dl - w.lead
    want, after = _records(w, stage, now), _records(w, stage, dl)
    assert want["selection"]["status"] == ("H_CONFIRMED" if stage == "H" else "SELECTED_PRE_H")
    frozen = json.loads((w.v7 / "selection" / "floor-records.json").read_text())
    assert want["cells"]["floor"] == frozen["cells"]["floor"]
    assert want["calibration"]["cells"]["floor"] == frozen["calibration"]["cells"]["floor"]
    floor = w.v7 / "runs" / "floor"
    p = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                          "fcntl.lockf(f, fcntl.LOCK_EX); print('up', flush=True); time.sleep(60)",
                          str(L.run_lock(floor / S.ID_R8A / CM.R4))], stdout=subprocess.PIPE)
    try:
        p.stdout.readline()
        (floor / S.ID_R8A / CM.R4 / "cell.json").write_text("{")
        (floor / S.ID_PX / CM.R4 / "host" / "receipt.json").unlink()                # rescored: INVALID
        _cell(floor / S.ID_PX / "candA", "candA", FAIL)
        (floor / S.ID_G1D / "candB").rename(w.v7 / "gone")
        assert _records(w, stage, now) == want and _records(w, stage, dl) == after
    finally:
        p.kill()
        p.wait()
    (w.v7 / "selection" / "floor-records.json").write_text(json.dumps(frozen, indent=1))
    with pytest.raises(L.Refused, match="not the file the floor commit binds"):
        _records(w, stage, now)


# ------------------------------------------------------------------ 4: one unreadable moment is no late finish (E70)
def test_a_read_error_is_no_completion_time(w, tsa, monkeypatch):
    dl = _to_h(w, tsa)
    cell, real, bad = _d(w, "H", "candA") / "cell.json", Path.read_text, [1]
    monkeypatch.setattr(Path, "read_text", lambda p, *a, **k: (_ for _ in ()).throw(OSError(errno.EIO, "io"))
                        if p == cell and bad and bad.pop() else real(p, *a, **k))
    for now in (dl - w.lead, dl):
        bad[:] = [1]
        with pytest.raises(L.Transient):
            _records(w, "H", now)
        assert not bad and _records(w, "H", now)["selection"]["status"] == "H_CONFIRMED"      # the retry


# ------------------------------------------------------------------ 9: missing coverage
@pytest.mark.parametrize("who", ["candA", CM.R4])
def test_a_killed_attempt_is_answered(w, who):
    """No cell.json is an INCOMPLETE attempt after the deadline too, not a check without an answer."""
    _attempts(w, who, [(None, None)])
    rec = _records(w, "preH", w.sd)
    assert "unanswered" not in rec
    cells = rec["calibration"]["cells"]["preH"] if who == CM.R4 else rec["cells"]["preH"][who]
    assert cells["preH"]["status"] == "INCOMPLETE"


def test_a_late_h_rerun_line_counts(w, tsa):
    dl = _to_h(w, tsa)
    led = w.v7 / "logs" / "law-H-observations.jsonl"
    late = RC.time.strftime("%Y-%m-%dT%H:%M:%SZ", RC.time.gmtime(dl + 5))
    L.C.append_jsonl(led, dict(event="RERUN", recipe="candA", out="v7/runs/H/H/candA__rerun1", utc=late,
                               decision_sha256=H.h("d")))
    assert dl + 5 in RC.h_times(w.v7, RC.LG.state(led), "candA")
    assert _records(w, "H", dl + 6)["selection"]["status"] == "H_LAPSED"


def test_the_floor_needs_the_flag_too(w):
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    (w.v7 / "selection" / "floor-records.json").unlink()                           # not frozen yet
    (w.v7 / "runs" / "floor" / S.ID_PX / CM.R4 / "cell.json").write_text("{")
    with pytest.raises(L.Transient, match="--freeze-unanswered"):
        _records(w, "floor", fdl)
    rec = RC.records_stage(w.v7, "floor", now=fdl, freeze_unanswered=True)
    assert rec["freeze_unanswered"] is True and rec["selection"]["status"] == "UNDETERMINED"


def test_any_read_error_is_no_v6_fingerprint_answer(tmp_path):
    class Reject(Exception):
        pass

    def fp(identity, d):
        try:
            raise OSError(errno.EIO, "io")
        except OSError:
            raise Reject("unreadable") from None                                  # as v6 _load_json
    sc = RC.V6Scorer.__new__(RC.V6Scorer)
    sc.SC = types.SimpleNamespace(_Reject=Reject, fingerprint=fp)
    with pytest.raises(L.Transient):
        sc.fingerprint(S.ID_R8A, tmp_path)


# ------------------------------------------------------------------ 2, 3, 6: R0's strings (E71, E72)
def test_r0_draw_strings_are_minimal():
    d = H.r0_doc()["draw"]
    blocked, abandoned = d["redraw"].split("ABANDONED: ")
    assert "NOT_ADMITTED" in blocked and "NOT_ADMITTED" not in abandoned
    assert "did not answer are retried, never a draw result" in abandoned
    assert d["anchors"]["h_run"].endswith("(checked before its token); the label is rank_v7's, bound in "
                                          "code_sha256")
    for text in ("readable", "unanswered", "finished", "H_LAPSED", "precedence"):
        assert text not in d["anchors"]["h_run"]
    assert "floor records" not in d["anchors"]["run_lead"]
    assert any(p.endswith("rank_v7.py") for p in L.bound_code())

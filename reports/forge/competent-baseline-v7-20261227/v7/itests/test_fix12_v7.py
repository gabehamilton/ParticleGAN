"""Fix pass 12 (ERRATA-v7 E59-E62): a partial rerun is no mismatch, an unread check never confirms, r4 never holds the
floor open past its use, and a completion time must be possible. Each test kills a named P12 mutant."""
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import records_v7 as RC
import result_v7 as RW
import score_cells_v7 as SC
import stream_v7 as S
import v7help as H
from test_fix11_v7 import FAIL, NAMES, PASS, _cell, _d, _law, _scorer, _to_h, w  # noqa: F401

ERR = dict(status="ERROR", verdict=None, terminal_passes=None)
A, AB, ABC = {"200": "a"}, {"200": "a", "400": "b"}, {"200": "a", "400": "b", "1200": "c"}
LEDGER = "logs/law-preH-observations.jsonl"


def _tap(self, identity, d):
    """As the v6 fingerprint: none without a cell.json."""
    p = Path(d) / "tap.json"
    return dict(checks=json.loads(p.read_text())) if p.is_file() and (Path(d) / "cell.json").is_file() else None


def _attempts(w, who, rows):
    """pre-H with every other recipe PASS; ``who``'s attempts from ``rows`` [(cell or None = killed, checks)]."""
    _law(w.v7, "preH", NAMES)
    for n in NAMES:
        if n != who:
            _cell(_d(w, "preH", n), n)
    for k, (cell, checks) in enumerate(rows):
        d = _d(w, "preH", who + (f"__rerun{k}" if k else ""))
        d.mkdir(parents=True)
        if k:
            L.C.append_jsonl(w.v7 / LEDGER, dict(event="RERUN", recipe=who, out=f"v7/runs/preH/preH/{d.name}",
                                                 decision_sha256=H.h(str(k)), utc=L.utc()))
        if cell:
            _cell(d, who, cell)
        if checks:
            H.write_json(d / "tap.json", checks)


def _mute(monkeypatch, *bad):
    """The scorer of each attempt dir in ``bad`` does not answer."""
    def sc(i, n, d):
        if Path(d) in bad:
            raise L.Transient("no answer (test)")
        return _scorer(i, n, d)
    monkeypatch.setattr(RC, "holdout_scorer", lambda k: sc)


# ------------------------------------------------------------------ 1: partial reruns (E59)
@pytest.mark.parametrize("who", [CM.R4, "candB"])
@pytest.mark.parametrize("rows,want", [
    ([(ERR, AB), (None, None)], "SELECTED_PRE_H"),                          # rerun killed before its first check
    ([(ERR, AB), (ERR, A)], "SELECTED_PRE_H"),                              # rerun failed earlier
    ([(ERR, AB), (None, None), (PASS, ABC)], "SELECTED_PRE_H"),
    ([(ERR, AB), (ERR, {"200": "X"})], "INVALID"),                          # what it did write differs
    ([(ERR, AB), (None, {"200": "X"})], "SELECTED_PRE_H"),                  # killed without a cell.json: not compared
    ([(ERR, AB), (None, None), (PASS, {"200": "a", "400": "X"})], "INVALID"),      # hidden behind an empty attempt
    ([(ERR, AB), (PASS, A)], "INVALID")])                                   # a complete rerun must have every check
def test_a_partial_rerun_is_compared_on_what_it_wrote(w, monkeypatch, who, rows, want):
    monkeypatch.setattr(RC.V6Scorer, "fingerprint", _tap)
    _attempts(w, who, rows)
    assert RC.records_stage(w.v7, "preH", now=w.sd - w.lead)["selection"]["status"] == want


@pytest.mark.parametrize("who", [CM.R4, "candB"])
def test_an_unread_rerun_is_neither_invalid_nor_a_selection(w, monkeypatch, who):
    """E59 + E60: ERROR, then a complete rerun whose scorer never answers: retried before the deadline; after it
    UNDETERMINED (not INVALID, not SELECTED_PRE_H), for r4 and a lower-preference candidate too."""
    monkeypatch.setattr(RC.V6Scorer, "fingerprint", _tap)
    _attempts(w, who, [(ERR, AB), (PASS, ABC)])
    _mute(monkeypatch, _d(w, "preH", f"{who}__rerun1"))
    with pytest.raises(L.Transient):
        RC.records_stage(w.v7, "preH", now=w.sd - 1)
    rec = RC.records_stage(w.v7, "preH", now=w.sd, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["unanswered"] == [f"preH/{who}/preH scorer"]


# ------------------------------------------------------------------ 2: a receipt without a run identity (E59)
def test_a_build_failure_receipt_does_not_void_the_selection(w):
    _attempts(w, CM.R4, [(ERR, None)])
    p = _d(w, "preH", CM.R4) / "host" / "receipt.json"
    for part in ({}, dict(reproducibility=dict(batch_sequence_sha256=H.h("batches")))):      # E69: the host copies it
        H.write_json(p, dict(dict(status="ERROR", completed_updates=0, seed=0, recipe=None), **part))
        rec = RC.records_stage(w.v7, "preH", now=w.sd - w.lead)
        assert rec["selection"]["status"] == "SELECTED_PRE_H"
        assert rec["calibration"]["cells"]["preH"]["preH"]["status"] == "ERROR"
    for part in (dict(recipe=dict(H.recipe_of(CM.R4), batch_size=128)), dict(recipe=dict(batch_size=128)),
                 dict(recipe=dict(name=CM.R4)), dict(recipe=dict(lr=1)), dict(completed_updates=7),
                 dict(reproducibility=dict(initial_models={"g": "other"}))):
        H.write_json(p, dict(dict(status="ERROR", completed_updates=0, seed=0, recipe=None), **part))
        assert RC.records_stage(w.v7, "preH", now=w.sd - w.lead)["selection"]["status"] == "INVALID"


# ------------------------------------------------------------------ 3, 8: the open window (E61)
@pytest.mark.parametrize("r4", ["missing", "killed", "error"])
def test_r4_never_holds_the_floor_open(w, r4):
    d = w.v7 / "runs" / "floor" / S.ID_R8A / CM.R4
    if r4 == "error":
        _cell(d, CM.R4, ERR)
    else:
        d.rename(w.v7 / "gone")
        if r4 == "killed":
            d.mkdir()
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    rec = RC.records_stage(w.v7, "floor", now=fdl - 10 * w.lead)
    assert CM.floor_outcome(L.read_receipt(w.fc)[0], rec)[0] == ["candA", "candB"]


def test_a_live_floor_runner_blocks_r4_too(w):
    """A cell is written before its sidecar: read in between it would score INVALID and void the floor for good."""
    other = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                              "fcntl.lockf(f, fcntl.LOCK_EX); print('up', flush=True); time.sleep(60)",
                              str(L.run_lock(w.v7 / "runs" / "floor" / S.ID_R8A / CM.R4))], stdout=subprocess.PIPE)
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    want = [f"floor/{S.ID_R8A}/{CM.R4}: {CM.R4}: running"]
    try:
        other.stdout.readline()
        assert RC.stage_open_problems(w.v7, "floor", None, now=fdl - 1) == want
        assert RC.stage_open_problems(w.v7, "floor", None, now=fdl) == []             # the clock is over
    finally:
        other.kill()
        other.wait()


def test_floor_candidates_are_open_until_the_deadline_minus_lead(w):
    """A missing candidate cell is open inside the window, unless the candidate already failed;
    after the window it is still refused, as FLOOR_UNDETERMINED."""
    fdl = L.read_receipt(w.fc)[0]["floor_deadline_unix"]
    end = fdl - w.lead
    d = w.v7 / "runs" / "floor" / S.ID_R8A / "candB"
    d.rename(w.v7 / "gone")
    assert RC.stage_open_problems(w.v7, "floor", None, now=end - 1) == [f"floor/{S.ID_R8A}/candB: not started"]
    assert RC.stage_open_problems(w.v7, "floor", None, now=end) == []
    with pytest.raises(L.Refused, match="UNDETERMINED for .'candB'"):
        RC.records_stage(w.v7, "floor", now=end)
    _cell(w.v7 / "runs" / "floor" / S.ID_PX / "candB", "candB", FAIL)
    assert RC.stage_open_problems(w.v7, "floor", None, now=end - 1) == []


def test_the_window_ends_before_the_next_tokens_cutoff(tmp_path):
    """E61: the least run lead R0 may declare is 2 x MARGIN: MARGIN is left after the last START to record and stamp."""
    p = tmp_path / "R0.json"
    for v, ok in ((2 * CM.MARGIN, True), (2 * CM.MARGIN - 1, False)):
        p.unlink(missing_ok=True)
        L.sidecar(p).unlink(missing_ok=True)
        L.write_receipt(p, dict(schema=CM.SCHEMA_R0, draw=dict(run_lead_seconds=dict(preH=v, H=v))))
        if ok:
            assert CM.run_lead(p, "preH") == v
            H.r0_doc(run_lead_seconds=dict(preH=v, H=v))
        else:
            with pytest.raises(L.Refused):
                CM.run_lead(p, "preH")
            with pytest.raises(L.Refused):
                H.r0_doc(run_lead_seconds=dict(preH=v, H=v))


def test_a_third_attempt_not_launched_yet_is_open(w):
    """RERUN 2 is written, its dir does not exist: open inside the window; once the dir exists the cap closes it."""
    _attempts(w, CM.R4, [(None, None)] * 3)
    d = _d(w, "preH", f"{CM.R4}__rerun2")
    d.rmdir()
    t = w.sd - w.lead - 1
    assert "started, no cell.json" in str(RC.stage_open_problems(w.v7, "preH", None, now=t))
    d.mkdir()
    assert RC.stage_open_problems(w.v7, "preH", None, now=t) == []


# ------------------------------------------------------------------ 4, 5: unread never confirms (E60)
@pytest.mark.parametrize("who", ["candA", CM.R4])
def test_an_unread_h_cell_is_never_a_confirmation(w, tsa, monkeypatch, who):
    """An H cell whose scorer does not answer after the deadline is not scored: UNANSWERED, never H_CONFIRMED,
    INVALID or H_LAPSED. The record and RESULT are written."""
    dl = _to_h(w, tsa)
    _mute(monkeypatch, _d(w, "H", who))
    with pytest.raises(L.Transient):
        RC.records_stage(w.v7, "H", now=dl - 1)
    monkeypatch.setattr(RW, "write_stage", w.real_write)
    RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    rec = json.loads((w.v7 / "selection" / "final" / "records.json").read_text())
    cell = (rec["calibration"]["cells"]["H"] if who == CM.R4 else rec["cells"]["H"][who])["H"]
    assert cell["status"] == "UNANSWERED" and rec["unanswered"] == [f"H/{who}/H scorer"]
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["selection_digest"] == L.json_sha256(rec["selection"])


def test_an_unreadable_stream_reference_is_a_non_answer(w, tsa, monkeypatch):
    """E60: retried before the deadline; after it UNDETERMINED (its cells are not INVALID); restored bytes read."""
    dl = _to_h(w, tsa)
    monkeypatch.setattr(RC, "stream_refs", w.real_refs)
    d = w.v7 / "holdout" / "H"
    for k in ("preH", "H"):
        p = w.v7 / "holdout" / k / "stream-ref.json"
        sha = L.write_receipt(p, dict(schema=RC.HOLDOUT_REF_SCHEMA, kind=k, reference=H.REFS[k]))
        H.write_json(p.with_name("FREEZE-RECEIPT.json"), dict(stream_ref=dict(sha256=sha)))
    L.write_receipt(w.v7 / "declarations" / "stream-refs.json",
                    dict(schema="v7-stream-refs-v1", status="OK", stream_references={i: H.REFS[i] for i in S.FLOOR}))
    assert RC.records_stage(w.v7, "H", now=dl)["selection"]["status"] == "H_CONFIRMED"
    os.chmod(d / "stream-ref.json", 0)
    try:
        with pytest.raises(L.Transient):
            RC.records_stage(w.v7, "H", now=dl - 1)
        rec = RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    finally:
        os.chmod(d / "stream-ref.json", 0o644)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["unanswered"] == ["H stream reference"]
    assert rec["cells"]["H"]["candA"]["H"]["status"] == "UNANSWERED"
    assert RC.records_stage(w.v7, "H", now=dl)["selection"]["status"] == "H_CONFIRMED"


# ------------------------------------------------------------------ 6: a usable completion time (E62)
def test_finished_must_be_after_its_start(w, tsa):
    dl = _to_h(w, tsa)
    cell = _d(w, "H", "candA") / "cell.json"
    st = RC.LG.state(w.v7 / "logs" / "law-H-observations.jsonl")
    t0 = RC._unix(st["starts"][0]["utc"])
    out = "v7/runs/H/H/candA"

    def times():
        return RC.h_times(w.v7, st, "candA")
    for bad in (t0 - 1, 0, -5):
        cell.write_text(json.dumps(dict(PASS, finished=bad)))
        assert times() == [t0, float("inf")]
    L.C.append_jsonl(w.v7 / "logs" / "queue-H-runs.jsonl", dict(event="run_end", out=out, cell=True, utc=L.utc()))
    assert times()[1] < dl
    cell.write_text(json.dumps(dict(PASS, finished=t0)))
    assert times() == [t0, t0]


# ------------------------------------------------------------------ 9: the v6 fingerprint reject
def test_a_v6_fingerprint_reject_is_no_fingerprint(tmp_path):
    class Reject(Exception):
        pass

    def fp(identity, d):
        raise Reject("no tap")
    sc = RC.V6Scorer.__new__(RC.V6Scorer)
    sc.SC = types.SimpleNamespace(_Reject=Reject, fingerprint=fp)
    assert sc.fingerprint(S.ID_R8A, tmp_path) is None
    raw = RC.raw_attempt(S.ID_R8A, "candA", tmp_path, dict(status="ERROR"), sc.fingerprint)
    assert raw["checks"] == [] and raw["content_sha256"] is None

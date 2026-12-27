"""Fix pass 11 (ERRATA-v7 E54-E58, as amended by E59-E62): one completion time, one clock per records stage, one open-cell rule, a killed
attempt claims nothing, and an unreadable file is no fact. Each test kills a named P11 mutant (BUILD-v7.md)."""
import errno
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import ledger_v7 as LG
import rank_v7 as RK
import records_v7 as RC
import result_v7 as RW
import score_cells_v7 as SC
import stream_v7 as S
import v7help as H

PASS = dict(status="COMPLETE", verdict="PASS", terminal_passes=5, v1=[0.0, 0.4], v1_e=0.4)
FAIL = dict(PASS, verdict="FAIL", terminal_passes=1)
NAMES = ("candA", "candB", CM.R4)


def _cell(d, name, doc=PASS):
    H.write_json(d / "host" / "receipt.json", dict(
        completed_updates=1200, seed=0, recipe=dict(H.recipe_of(name), batch_size=128),
        reproducibility=dict(batch_sequence_sha256=H.CHAIN[-1], initial_models=H.INIT)))
    H.write_json(d / "cell.json", doc)


def _scorer(identity, recipe, d):
    return json.loads((Path(d) / "cell.json").read_text())


def _law(v7, kind, names, start=None):
    led = v7 / "logs" / f"law-{kind}-observations.jsonl"
    LG.open_law(led, kind, H.h(f"law-{kind}"), list(names),
                other_ledgers=[v7 / "logs" / "law-preH-observations.jsonl"] if kind == "H" else ())
    names = names if start is None else start
    for ns in [list(names)] if kind == "H" else [[n] for n in names]:
        LG.start(led, ns, out={n: f"v7/runs/{kind}/{kind}/{n}" for n in ns})


@pytest.fixture
def w(tmp_path, tsa, monkeypatch):
    """A tree whose floor is complete (candA, candB, r4 PASS) and committed; preH allows all three (none started). The
    production records driver runs with stub scorers; ``w.on`` hooks run inside them."""
    v7 = tmp_path / "v7"
    _, fc, _ = H.world_r0_fc(v7, tsa)
    for i in S.FLOOR:
        for n in NAMES:
            _cell(v7 / "runs" / "floor" / i / n, n)
    fl = H.write_floor_commit(v7, fc)
    w = types.SimpleNamespace(v7=v7, fc=fc, fl=fl, sd=L.read_receipt(fl)[0]["selection_deadline_unix"], on={},
                              holdout={"preH": "ADMITTED", "H": "ADMITTED"},
                              lead=CM.run_lead(v7 / "rule" / "RULE-RECEIPT.json", "preH"))

    class V6:
        def __init__(self, *a, **k):
            w.on.get("init", lambda: None)()

        def __call__(self, identity, recipe, d):
            return _scorer(identity, recipe, d)

        def fingerprint(self, identity, d):
            return None

    def status(v, k):
        if w.holdout[k] is None:
            raise L.Transient("no answer (test)")
        return w.holdout[k]
    monkeypatch.setattr(RC, "V6Scorer", V6)
    monkeypatch.setattr(RC, "holdout_scorer", lambda k: w.on.get("score", lambda: None)() or _scorer)
    w.real_refs, w.real_write = RC.stream_refs, RW.write_stage
    monkeypatch.setattr(RC, "stream_refs", lambda *a, **k: H.REFS)
    monkeypatch.setattr(RC, "real_holdout_status", status)
    w.records = []
    monkeypatch.setattr(RW, "write_stage", lambda v, rec, stage: w.records.append(rec) or rec)
    for k in ("preH", "H"):
        H.write_json(v7 / "holdout" / k / "draw" / "draw-result.json", dict(status="ACCEPTED"))
    return w


def _d(w, kind, n):
    return w.v7 / "runs" / kind / kind / n


def _to_h(w, tsa, names=("candA", CM.R4)):
    """candA selected on preH, its selection receipt, and an H law whose cells all PASS. Returns the H deadline."""
    _law(w.v7, "preH", NAMES)
    for n in NAMES:
        _cell(_d(w, "preH", n), n)
    sr, _, _ = H.write_selection(w.v7, w.fc, w.fl, H.h("law-preH"), preh={"candA": "PASS", "candB": "PASS"})
    dl = L.read_receipt(sr)[0]["h_run_deadline_unix"]
    if names:
        _law(w.v7, "H", names)
        for n in names:
            _cell(_d(w, "H", n), n, dict(PASS, finished=dl - 100))
    return dl


# ------------------------------------------------------------------ 2: one clock per stage (E55)
@pytest.mark.parametrize("where", ["init", "score"])
def test_deadline_passing_during_the_build_freezes_nothing(w, tsa, monkeypatch, where):
    """The H deadline passes while the scorers start or run: the build and both open checks use the clock read once at
    the top, so the stage is refused as still pending. The next call, past the deadline, freezes a final outcome."""
    dl = _to_h(w, tsa, names=())
    clock = [dl - 10]
    monkeypatch.setattr(RC.time, "time", lambda: clock[0])
    w.on[where] = lambda: clock.__setitem__(0, dl + 10)
    with pytest.raises(L.Refused, match="selection H_PENDING"):
        RC.records_stage(w.v7, "H")
    assert not w.records and clock[0] == dl + 10
    assert RC.records_stage(w.v7, "H")["selection"]["status"] not in RC.OPEN_STATUS["H"]


# ------------------------------------------------------------------ 3, 4: one open-cell rule (E55)
def test_every_allowed_recipe_is_closed_before_the_window_ends(w, tsa):
    """While the queue still works no second terminal can freeze: each recipe of the OPEN line must have a closed
    attempt until deadline - lead. From then on nothing can start: a stage with candA PASS freezes as it stands."""
    _law(w.v7, "preH", NAMES, start=["candA", "candB"])
    _cell(_d(w, "preH", "candA"), "candA")
    _d(w, "preH", "candB").mkdir(parents=True)                             # killed: no cell.json, no receipt
    end = w.sd - w.lead
    with pytest.raises(L.Refused) as e:
        RC.records_stage(w.v7, "preH", now=end - 1)
    assert "preH/candB: candB: started, no cell.json" in str(e.value) and f"preH/{CM.R4}: not started" in str(e.value)
    assert "preH/candA" not in str(e.value)
    rec = RC.records_stage(w.v7, "preH", now=end)
    assert rec["selection"]["status"] == "SELECTED_PRE_H" and rec["selection"]["selected"] == "candA"


@pytest.mark.parametrize("who", [CM.R4, "candB"])
def test_a_crashed_lower_cell_never_changes_the_outcome(w, tsa, who):
    """r4 or a lower-preference candidate killed on preH (no cell, no host receipt) is INCOMPLETE, not INVALID (E56),
    and from deadline - lead on neither blocks the records nor changes candA's selection; a live runner blocks."""
    _law(w.v7, "preH", NAMES)
    for n in NAMES:
        if n != who:
            _cell(_d(w, "preH", n), n)
    d = _d(w, "preH", who)
    d.mkdir(parents=True)
    now = w.sd - w.lead
    other = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                              "fcntl.lockf(f, fcntl.LOCK_EX); print('up', flush=True); time.sleep(60)",
                              str(L.run_lock(d))], stdout=subprocess.PIPE)
    try:
        other.stdout.readline()
        with pytest.raises(L.Refused, match="running"):
            RC.records_stage(w.v7, "preH", now=now)
    finally:
        other.kill()
        other.wait()
    rec = RC.records_stage(w.v7, "preH", now=now)
    assert rec["selection"]["status"] == "SELECTED_PRE_H" and rec["selection"]["selected"] == "candA"


def test_killed_attempt_is_not_invalid_only_without_any_evidence():
    """E56: nothing on disk: its own status. A number without a receipt, or a receipt that does not bind: INVALID."""
    kw = dict(phase="preH", expect=dict(name="candA", recipe_core_sha256=H.core("candA")))
    raw = dict(H.raw("preH", "candA", status="ERROR", verdict=None, passes=None), facts={})
    ref = H.REFS["preH"]
    for st in SC.RERUN_FROM:
        assert SC.score_cell(dict(raw, status=st), ref, **kw)["status"] == st
        assert SC.score_cell(dict(raw, status=st), None, **kw)["status"] == st
    assert SC.score_cell(dict(raw, terminal_passes=5), ref, **kw)["status"] == "INVALID"
    assert SC.score_cell(dict(raw, status="COMPLETE"), ref, **kw)["status"] == "INVALID"
    assert SC.score_cell(H.raw("preH", "candA", status="ERROR", passes=None, hsh="x"), ref, **kw)["status"] == "INVALID"


# ------------------------------------------------------------------ 5: E52 everywhere (E57)
def _boom(exc):
    def f(*a, **k):
        raise exc
    return f


def test_raw_attempt_reads_only_missing_or_malformed_as_no_fact(tmp_path, monkeypatch):
    """Facts, fingerprint and content hash: missing or malformed files are the default; a read failure is Transient."""
    def raw(fp=None):
        return RC.raw_attempt("preH", "candA", tmp_path, dict(status="ERROR"), fp)
    names = ("facts", "fp", "content")
    for bad in (OSError(errno.EIO, "io"), PermissionError("no"), MemoryError()):
        for n in names:
            with monkeypatch.context() as m, pytest.raises(L.Transient):
                if n == "facts":
                    m.setattr(S, "cell_facts", _boom(bad))
                if n == "content":
                    m.setattr(RC, "holdout_content_sha256", _boom(bad))
                raw(_boom(bad) if n == "fp" else None)
    for data in (FileNotFoundError("x"), ValueError("x")):
        monkeypatch.setattr(S, "cell_facts", _boom(data))
        monkeypatch.setattr(RC, "holdout_content_sha256", _boom(data))
        out = raw(_boom(data))
        assert out["facts"] == {} and out["content_sha256"] is None


def test_holdout_ref_read_failure_is_transient(tmp_path, monkeypatch):
    d = tmp_path / "holdout" / "preH"
    H.write_json(d / "FREEZE-RECEIPT.json", {})
    (d / "stream-ref.json").write_text("{")
    assert RC.holdout_ref(tmp_path, "preH") is None                        # malformed: no reference
    monkeypatch.setattr(L, "read_receipt", _boom(PermissionError("no")))
    with pytest.raises(L.Transient):
        RC.holdout_ref(tmp_path, "preH")


def test_a_cell_read_failure_after_the_deadline_is_a_non_answer(w, tsa, monkeypatch):
    """raw_attempt runs under the same rule as the scorer: a retry before the deadline, UNDETERMINED after it."""
    _law(w.v7, "preH", NAMES)
    for n in NAMES:
        _cell(_d(w, "preH", n), n)
    real = S.cell_facts
    monkeypatch.setattr(S, "cell_facts", lambda d: _boom(OSError(errno.EIO, "io"))() if Path(d) == _d(w, "preH", "candA")
                        else real(d))
    with pytest.raises(L.Transient):
        RC.records_stage(w.v7, "preH", now=w.sd - 1)
    rec = RC.records_stage(w.v7, "preH", now=w.sd, freeze_unanswered=True)
    assert rec["unanswered"] == ["preH/candA/preH scorer"] and rec["selection"]["status"] == "UNDETERMINED"


def test_unanswered_h_holdout_check_is_never_a_confirmation(w, tsa):
    """An H holdout check that does not answer, with every H cell PASS, gives UNDETERMINED through the real builder; the
    same cells with an ADMITTED answer are H_CONFIRMED."""
    dl = _to_h(w, tsa)
    assert RC.records_stage(w.v7, "H", now=dl)["selection"]["status"] == "H_CONFIRMED"
    w.holdout["H"] = None
    with pytest.raises(L.Transient):
        RC.records_stage(w.v7, "H", now=dl - 1)
    rec = RC.records_stage(w.v7, "H", now=dl, freeze_unanswered=True)
    assert rec["selection"]["status"] == "UNDETERMINED" and rec["unanswered"] == ["H holdout check"]


# ------------------------------------------------------------------ 6: the selection receipt's sidecar (E58)
def test_records_complete_a_selection_receipt_without_its_sidecar(w, tsa):
    dl = _to_h(w, tsa)
    sr = w.v7 / "selection" / "SELECTION-RECEIPT.json"
    L.sidecar(sr).unlink()
    with pytest.raises(L.Refused):
        L.read_receipt(sr)
    assert RC.records_stage(w.v7, "H", now=dl)["selection"]["status"] == "H_CONFIRMED"
    assert L.read_receipt(sr)[0]["h_run_deadline_unix"] == dl

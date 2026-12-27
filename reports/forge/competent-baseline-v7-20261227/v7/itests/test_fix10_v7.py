"""Fix pass 10 (ERRATA-v7 E47-E53): the runner's own run lock, H completion times without recovery, no premature
frozen record, the first record is the record, no openssl pin, one deterministic-error rule in every scorer, and a
known ledger fact survives a check that does not answer. Each test kills a named P10 mutant (BUILD-v7.md)."""
import json
import os
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import ledger_v7 as LG
import rank_v7 as RK
import records_v7 as RC
import result_v7 as RW
import run_selection_v7 as RS
import stream_v7 as S
import v7help as H
from test_fix8_v7 import HV, _records
from test_fix9_v7 import _queue_died_after_child
from test_queue_decl_v7 import _h_ready, fake_cmd, qw  # noqa: F401


# ------------------------------------------------------------------ 1: the runner holds its own lock (E48)
RUNNER = f"""import os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, {str(L.HLIB)!r})
import v7_layout as L
out, d = sys.argv[1], Path(sys.argv[2])
L.hold_run_lock(out)
assert L.LAUNCH_FD not in os.environ
subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], close_fds=False)
(d / "tmp").write_text(str(os.getppid()))
os.rename(d / "tmp", d / "up")
for _ in range(600):
    if (d / "go").exists():
        break
    time.sleep(0.05)
"""
UVLIKE = "import subprocess, sys; subprocess.run([sys.executable, *sys.argv[1:]], close_fds=False)"


def _until(cond, seconds=60):
    end = time.time() + seconds
    while time.time() < end and not cond():
        time.sleep(0.05)
    return cond()


@pytest.mark.parametrize("parent", ["uv-like", "uv"])
def test_attempt_stays_live_when_the_parent_of_the_runner_is_killed(qw, tmp_path, parent):
    """E48: production children run behind ``uv run`` (the queue's child is uv, the runner is uv's child). SIGKILL of
    uv ends the queue's wait, but the attempt stays live until the RUNNER exits; a grandchild that outlives the
    runner (inheriting every inheritable fd) does not keep it live. A second runner of the attempt is refused."""
    script = tmp_path / "runner.py"
    script.write_text(RUNNER)
    pre = [sys.executable, "-B", "-c", UVLIKE] if parent == "uv-like" else L.interpreter()
    out = qw.v7 / "runs" / "anchors" / "x" / "minimal"
    argv = [*pre, *(["-B"] if parent == "uv-like" else []), str(script), str(out), str(tmp_path)]
    with qw.lock():
        lock = RS._launch(qw, "anchors", "x", "minimal", out, argv, qw.queue_runs_floor)
    t = threading.Thread(target=RS._run_child, args=(qw, "anchors", "x", "minimal", out, argv),
                         kwargs=dict(run_ledger=qw.queue_runs_floor, lock=lock))
    t.start()
    try:
        assert _until((tmp_path / "up").exists), "runner did not start"
        os.kill(int((tmp_path / "up").read_text()), signal.SIGKILL)
        t.join(20)
        assert not t.is_alive()
        assert [x["returncode"] for x in L.C.entries(qw.queue_runs_floor) if x["event"] == "run_end"][-1] != 0
        assert RS.child_live(out)
        with pytest.raises(L.Refused, match="still running"):
            L.hold_run_lock(out)
    finally:
        (tmp_path / "go").write_text("")
        t.join(20)
    assert _until(lambda: not RS.child_live(out), 10)


def test_holdout_run_takes_the_run_lock_first(tmp_path, monkeypatch, capsys):
    """E48: ``holdout_v7 run`` holds its run lock before the binding; a held lock is refused (exit 3, no binding)."""
    fc = tmp_path / "fc.json"
    fc.write_text(json.dumps({"checkout": {"commit": "c"}}))
    seen = []

    def bind(*a, **k):
        seen.append(H.run_lock_held(out))
        raise RuntimeError("stop (test)")
    monkeypatch.setattr(HV, "bind", bind)

    def run():
        return HV.main(["run", "--kind", "preH", "--recipe", "candA", "--out", str(out), "--v7", str(tmp_path), "--fc",
                        str(fc), "--manifest-sha256", "x", "--checkout", "c", "--commit", "c"])
    out = tmp_path / "a"
    assert run() == 4 and seen == [True]
    out = tmp_path / "b"
    other = subprocess.Popen([sys.executable, "-c", "import fcntl, sys, time; f = open(sys.argv[1], 'a'); "
                              "fcntl.lockf(f, fcntl.LOCK_EX); print('up', flush=True); time.sleep(60)",
                              str(L.run_lock(out))], stdout=subprocess.PIPE)
    try:
        other.stdout.readline()
        capsys.readouterr()
        assert run() == 3 and seen == [True]
        assert "still running" in json.loads(capsys.readouterr().out)["refused"]
    finally:
        other.kill()
        other.wait()


FLOOR_LOCK = """import sys
from pathlib import Path
sys.path[:0] = [{run!r}, {itests!r}]
import floor_v7 as F
from v7help import run_lock_held
real = F.preflight
def preflight(identity, recipe, out, **k):
    print("HELD", run_lock_held(out), flush=True)
    return real(identity, recipe, out, **k)
F.preflight = preflight
F.main(sys.argv[1:], v7=Path({v7!r}), worktree=Path({repo!r}), runner=lambda ctx, log: 0)
"""


def test_floor_main_takes_the_run_lock_first(tmp_path):
    """E48: the floor wrapper holds its run lock before its preflight."""
    from test_floor_records_v7 import RUN, world
    v7, repo = world(tmp_path)
    lp = tmp_path / "lock.py"
    lp.write_text(FLOOR_LOCK.format(run=str(RUN), itests=str(Path(__file__).parent), v7=str(v7), repo=str(repo)))
    out = v7 / "runs" / "floor" / S.ID_G1D / "candA"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, "-B", str(lp), "--identity", S.ID_G1D, "--recipe", "candA", "--out", str(out)],
                       capture_output=True, text=True, timeout=200)
    assert "HELD True" in r.stdout, r.stdout + r.stderr


# ------------------------------------------------------------------ 2: the H completion time (E49)
def test_on_time_h_cell_without_run_end_counts_after_the_deadline(qw, tsa, tmp_path, monkeypatch):
    """rr9 P2 inverted: the queue died after an on-time H child; ``records --stage H`` after the deadline, with no
    queue call in between, uses the cell's own ``finished``. Late or unusable ``finished``: H_LAPSED."""
    _, _, dl = _queue_died_after_child(qw, tsa, tmp_path, monkeypatch)
    cell = RS.out_dir(qw, "H", "H", "candA") / "cell.json"
    assert not [x for x in L.C.entries(qw.queue_runs["H"]) if x["event"] == "run_end"]

    def late():
        return RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=dl + 1)["h_late"]
    assert late() is False
    for fin, want in ((dl - 1, False), (dl, True), (None, True), ("soon", True)):
        cell.write_text(json.dumps(dict(finished=fin)))
        assert late() is want, fin
    cell.write_text("[]")
    with pytest.raises(L.Transient):                       # E70: no answer, never a completion time
        late()


def test_finished_wins_over_the_queue_run_end(qw, tsa, tmp_path):
    """E54: the cell's own finite ``finished`` is the completion time (a run_end written after a sleep or a lock wait
    never makes an on-time cell late); without one, the queue run_end written for the cell; a run_end without the cell
    (uv killed) is no completion time."""
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    dl = L.read_receipt(qw.selection_receipt)[0]["h_run_deadline_unix"]
    cell = RS.out_dir(qw, "H", "H", "candA") / "cell.json"
    lines = L.C.entries(qw.queue_runs["H"])

    def late(finished, end, has_cell=True):
        cell.write_text(json.dumps(dict(finished=finished)))
        qw.queue_runs["H"].unlink()
        for x in lines:
            x = {k: v for k, v in x.items() if k not in ("prev", "prev_sha256", "n", "sha256")}
            if x["event"] == "run_end":
                x = dict(x, cell=has_cell, utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(end)))
            L.C.append_jsonl(qw.queue_runs["H"], x)
        return RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=dl + 1)["h_late"]
    assert late(dl - 5, dl + 50) is False                                  # on time, bookkeeping late
    assert late(dl + 5, dl - 50) is True
    for none in (None, float("nan"), float("-inf"), "soon"):
        assert late(none, dl - 5) is False and late(none, dl + 5) is True, none
    assert late(None, dl - 5, has_cell=False) is True


# ------------------------------------------------------------------ 3: no premature frozen record (E50)
SDL = 2 * 10 ** 9


def _floor_commit(v7):
    L.write_receipt(v7 / "commit" / "FLOOR-COMMIT.json", dict(schema=CM.SCHEMA_FLOOR, selection_deadline_unix=SDL))


@pytest.mark.parametrize("stage,status,refused", [("preH", "BLOCKED", True), ("H", "BLOCKED", True),
                                                  ("H", "SELECTED_PRE_H", True), ("preH", "SELECTED_PRE_H", False),
                                                  ("preH", "PREH_FAIL", False)])
def test_open_statuses_are_refused_before_the_stage_deadline(tmp_path, tsa, stage, status, refused):
    """rr9 P3 inverted: BLOCKED (which a step not done yet also gives) and, at the H stage, SELECTED_PRE_H (no
    selection receipt yet) are not frozen before the stage deadline; after it the stage freezes as it stands."""
    v7, _, rec = _records(tmp_path, tsa)
    _floor_commit(v7)
    rec = dict(rec, selection=dict(rec["selection"], status=status))
    bad = RC.stage_open_problems(v7, stage, rec, now=0)
    assert (bad == [f"selection {status}"]) is refused and bool(bad) is refused
    assert RC.stage_open_problems(v7, stage, rec, now=SDL) == []


def test_h_stage_closes_when_the_receipt_can_no_longer_be_stamped(tmp_path, tsa):
    """E50: without a selection receipt the H stage clock is the selection deadline - MARGIN (E34's rule)."""
    v7, _, _ = _records(tmp_path, tsa)
    assert not RC.stage_closed(v7, "H", now=SDL)                               # no floor commit: no clock
    _floor_commit(v7)
    assert not (v7 / "selection" / "SELECTION-RECEIPT.json").exists()
    assert not RC.stage_closed(v7, "H", now=SDL - CM.MARGIN - 1)
    assert RC.stage_closed(v7, "H", now=SDL - CM.MARGIN) and not RC.stage_closed(v7, "preH", now=SDL - 1)


# ------------------------------------------------------------------ 4: RESULT advice (E51)
def test_pre_h_result_never_advises_an_unconditional_approval():
    """E51: the pre-H page may outlive its window, so its advice is conditional and names the final-label command."""
    t = RW.RECOMMEND["SELECTED_PRE_H"]
    assert "only while `selection-receipt` still succeeds" in t and "records --stage H" in t


# ------------------------------------------------------------------ 5: no openssl pin (E47)
def test_openssl_is_not_an_environment_file(tmp_path, monkeypatch):
    """E47: a routine openssl upgrade does not change R0's environment files (a swapped openssl is residual R9)."""
    env = L.environment_files()
    assert not [k for k in env if "ssl" in k or "crypto" in k]
    monkeypatch.setattr(L.TSA, "OPENSSL", str(tmp_path / "none"))
    assert L.environment_files() == env


# ------------------------------------------------------------------ 6: E41 inside the scorers (E52)
class Reject(Exception):
    reason = "reject (test)"


DATA = (Reject(), KeyError("v1"), ValueError("x"), AttributeError("y"))
INFRA = (OSError(24, "EMFILE"), MemoryError(), RuntimeError("out of memory"))


def _raiser(e):
    def f(*a, **k):
        raise e
    return f


def _sc(score_cell):
    return types.SimpleNamespace(_Reject=Reject, score_cell=score_cell, _bad=lambda i, r, s, reason="", **k: dict(
        identity=i, candidate=r, status=s, reason=reason))


def _holdout_scorer(tmp_path, score_cell, provenance):
    s = object.__new__(HV.Scorer)
    s.ns, s.p = dict(identity="X", kind="preH"), dict(ledger=tmp_path / "l", dir=tmp_path, receipt=tmp_path / "r")
    s.SC, s.SC6 = _sc(score_cell), types.SimpleNamespace(dispatch_score_table=None)
    s.commit, s.entry, s.card, s.frozen_utc, s.manifest_sha256 = "c" * 40, {}, {}, "x", "m"
    s.rp = types.SimpleNamespace(cell_provenance=provenance)
    return s


def test_holdout_scorer_only_data_errors_are_invalid(tmp_path):
    """E52: score_cell and cell_provenance inside the holdout scorer: a data error or a reject is INVALID, an I/O or
    resource error propagates (transient), also while reading the runner ledger."""
    (tmp_path / "cell.json").write_text(json.dumps(dict(status="COMPLETE")))

    def ok(*a, **k):
        return dict(status="COMPLETE", verdict="PASS", terminal_passes=5)
    for e in DATA:
        assert _holdout_scorer(tmp_path, _raiser(e), None)("preH", "r", tmp_path)["status"] == "INVALID"
        assert _holdout_scorer(tmp_path, ok, _raiser(e))("preH", "r", tmp_path)["status"] == "INVALID"
    for e in INFRA:
        for args in ((_raiser(e), None), (ok, _raiser(e))):
            with pytest.raises(type(e)):
                _holdout_scorer(tmp_path, *args)("preH", "r", tmp_path)


def test_unreadable_runner_ledger_is_not_an_invalid_cell(tmp_path, monkeypatch):
    """E52: an I/O error reading the runner ledger propagates (it used to read as an empty ledger: INVALID rerun)."""
    s = _holdout_scorer(tmp_path, None, None)
    monkeypatch.setattr(HV, "start_problems", lambda *a: ["called"])
    monkeypatch.setattr(HV, "_rel", str)
    assert s._law_start("r", tmp_path) == ["called"]                                    # no ledger yet
    (tmp_path / "l").write_text("")
    monkeypatch.setattr(L.C, "entries", _raiser(OSError(5, "EIO")))
    with pytest.raises(OSError):
        s._law_start("r", tmp_path)


@pytest.mark.parametrize("identity", [S.ID_R8A, S.ID_PRE2])
def test_floor_scorer_only_data_errors_are_invalid(tmp_path, monkeypatch, identity):
    """E52: the same rule in the floor scorer (score_cell, the PRE2 provenance, the sidecar read)."""
    (tmp_path / "cell.json").write_text(json.dumps(dict(status="COMPLETE", verdict="PASS")))
    monkeypatch.setattr(RC, "sidecar_env_problems", lambda *a: [])

    def scorer(score_cell, prov=None):
        s = object.__new__(RC.V6Scorer)
        s.SC, s.SC6 = _sc(score_cell), types.SimpleNamespace(dispatch_score_table=None)
        s.cards = {i: dict(card={}, sha256="x") for i in S.FLOOR}
        s.commit, s.env_files, s.px_manifest, s.created, s.fc_sha = "c" * 40, {}, {}, "x", "f"
        s.ledgers, s.p2 = dict(pre1="a", pre2="b"), types.SimpleNamespace(cell_provenance=prov)
        return s

    def ok(*a, **k):
        return dict(status="COMPLETE", verdict="PASS", terminal_passes=5)
    for e in DATA:
        assert scorer(_raiser(e))(identity, "r", tmp_path)["status"] == "INVALID"
    for e in INFRA:
        with pytest.raises(L.Transient):
            scorer(_raiser(e))(identity, "r", tmp_path)
    if identity == S.ID_PRE2:
        assert scorer(ok, _raiser(KeyError("x")))(identity, "r", tmp_path)["status"] == "INVALID"
        with pytest.raises(L.Transient):
            scorer(ok, _raiser(MemoryError()))(identity, "r", tmp_path)


def test_sidecar_read_failure_is_transient(tmp_path, monkeypatch):
    """E52: a missing or malformed sidecar is a fact about the cell; an I/O error is not."""
    assert "FileNotFoundError" in RC.sidecar_env_problems(tmp_path, {"a": "b"})[0]
    monkeypatch.setattr(Path, "read_text", _raiser(OSError(24, "EMFILE")))
    with pytest.raises(L.Transient):
        RC.sidecar_env_problems(tmp_path, {"a": "b"})


# ------------------------------------------------------------------ 7: a known ledger fact (E53)
def test_a_decline_stays_a_decline_when_its_re_check_does_not_answer():
    """E53: H_NOT_RUN with an unanswered re-check of its owner file publishes H_NOT_RUN, never H_LAPSED."""
    P = dict(status="COMPLETE", verdict="PASS", terminal_passes=5)
    kw = dict(floor_ids=(), holdout={"preH": "ADMITTED"}, h_pending=False, unanswered=["H_NOT_RUN decision check"])
    assert RK.select(["A"], {"A": {}}, {"A": P}, {}, h_decision="H_NOT_RUN", **kw)["status"] == "H_NOT_RUN"
    m = []
    assert RC.answered(_raiser(L.Transient("x")), "w", m, known="fact") == "fact" and m == ["w"]

"""Fix pass 9 (ERRATA-v7 E37-E46): interactions between the fix pass 8 rules, resolved by simpler rules. Each test
kills a named P9 mutant (BUILD-v7.md, Review fixes 9)."""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import ledger_v7 as LG
import make_declarations_v7 as MD
import rank_v7 as RK
import records_v7 as RC
import result_v7 as RW
import run_selection_v7 as RS
import v7help as H
from test_fix8_v7 import HV, _records
from test_queue_decl_v7 import _draw, _h_ready, _preh_world, fake_cmd, qw, slow, tlog  # noqa: F401


# ------------------------------------------------------------------ 1: the queue run_end (E39, E49)
def _queue_died_after_child(qw, tsa, tmp_path, monkeypatch):
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    real = RS._run_child

    def died(w, phase, ident, recipe, out, argv, run_ledger=None, lock=None):
        subprocess.run(argv, pass_fds=(lock.fileno(),), check=True)
        lock.close()
        raise OSError("queue killed after the child")
    monkeypatch.setattr(RS, "_run_child", died)
    with pytest.raises(OSError):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    monkeypatch.setattr(RS, "_run_child", real)
    return appr, sha, L.read_receipt(qw.selection_receipt)[0]["h_run_deadline_unix"]


def test_real_run_end_written_under_the_queue_lock(qw, tsa, tmp_path, monkeypatch):
    """E39: the real run_end is appended while the queue lock is held (one writer at a time)."""
    import fcntl
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    real, held = L.C.append_jsonl, []

    def spy(path, rec, *a, **k):
        if rec.get("event") == "run_end":
            with open(qw.logs / ".queue.lock", "a") as fh:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held.append(False)
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except BlockingIOError:
                    held.append(True)
        return real(path, rec, *a, **k)
    monkeypatch.setattr(L.C, "append_jsonl", spy)
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert held and all(held)


def test_run_lead_checked_once_where_the_start_is_written(qw, tsa, monkeypatch):
    """E39: inside the pre-H run-lead window an existing START (never observed) is relaunched; a NEW START is
    refused. The real run_end is written under the queue lock."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    LG.open_law(qw.ledger["preH"], "preH", law, ["candA", "candB", CM.R4])
    LG.start(qw.ledger["preH"], ["candA"], out=L.rel(RS.out_dir(qw, "preH", "preH", "candA"), qw.v7.parent))
    dl = L.read_receipt(qw.floor_commit)[0]["selection_deadline_unix"]
    monkeypatch.setattr(RS, "_now", lambda: dl - H.LEAD["preH"] + 1)
    with pytest.raises(L.Refused, match="pre-H run window closed"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert (RS.out_dir(qw, "preH", "preH", "candA") / "cell.json").is_file()
    assert [s["recipes"] for s in LG.state(qw.ledger["preH"])["starts"]] == [["candA"]]


def test_run_deadlines_must_leave_prep_slack_and_lead(tmp_path, tsa, tlog):
    """E40: the floor commit's selection deadline and the selection receipt's H run deadline are stamped only if
    they lie beyond t(R*) + run_prep_slack_seconds + run lead (checked before the token; nothing written)."""
    from test_crash_v7 import _floor_world
    prep = H.SLACK + H.LEAD["preH"]
    v7, r0, fc, fcdoc, t1 = _floor_world(tmp_path, tsa, int(time.time()) + 3000)
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    with pytest.raises(L.Refused, match="run prep slack"):
        MD.floor_commit(created="x", selection_deadline_unix=t1 + prep, v7=v7, post=tsa.post, cafile=tsa.cafile)
    assert not fl.exists()
    MD.floor_commit(created="x", selection_deadline_unix=t1 + prep + 1, v7=v7, post=tsa.post, cafile=tsa.cafile)
    L.write_receipt(v7 / "holdout" / "preH" / "draw" / "draw-result.json",
                    dict(status="ACCEPTED", result=dict(law_sha256=H.h("law"))))
    H.floor_records(v7 / "selection" / "records.json", fcdoc, L.read_receipt(fc)[1],
                    preh={"candA": "PASS", "candB": "FAIL"})
    t2 = L.B.round_time(CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0])
    sp = v7 / "selection" / "SELECTION-RECEIPT.json"
    with pytest.raises(L.Refused, match="run prep slack"):
        MD.selection_receipt(created="x", h_run_deadline_unix=t2 + H.SLACK + H.LEAD["H"], v7=v7, post=tsa.post,
                             cafile=tsa.cafile)
    assert not sp.exists()
    MD.selection_receipt(created="x", h_run_deadline_unix=t2 + H.SLACK + H.LEAD["H"] + 1, v7=v7, post=tsa.post,
                         cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="run_prep_slack_seconds"):
        H.r0_doc(run_prep_slack_seconds=H.CAP)


# ------------------------------------------------------------------ 3: the frozen stage record (E38)
def _bound_or_not(tmp_path, tsa, bound, status="SELECTED_PRE_H"):
    v7, fcdoc, rec = _records(tmp_path, tsa)
    p = v7 / "selection" / "records.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    first = dict(rec, selection=dict(rec["selection"], status=status))
    first["selection_digest"] = L.json_sha256(first["selection"])
    if bound:
        L.write_receipt(p, first)
    else:
        p.write_text(L.canonical(first) + "\n")
    later = dict(rec, h_pending=False, selection=dict(rec["selection"], status="H_LAPSED"))
    later["selection_digest"] = L.json_sha256(later["selection"])
    return v7, p, first, later


@pytest.mark.parametrize("bound", [True, False])
def test_records_file_is_the_frozen_record(tmp_path, tsa, bound):
    """rr8 P1 / E51: a stage's first records file, bound or not (kill before the sidecar or selection.json), is reused
    as it stands and its siblings completed from it, whatever the clock now says."""
    v7, p, first, later = _bound_or_not(tmp_path, tsa, bound=bound)
    RW.write_stage(v7, later, "preH")
    assert json.loads(p.read_text()) == json.loads(L.canonical(first))
    assert L.read_receipt(v7 / "selection" / "selection.json")[0] == json.loads(L.canonical(first["selection"]))


# ------------------------------------------------------------------ 4: unanswered (E37)
def test_unanswered_never_overrides_a_final_outcome():
    """E37: unanswered turns only a non-final outcome into UNDETERMINED; a parsed final non-confirmation stands."""
    P = dict(status="COMPLETE", verdict="PASS", terminal_passes=5)
    F = dict(status="COMPLETE", verdict="FAIL", terminal_passes=1)
    both = dict(floor_ids=(), holdout={"preH": "ADMITTED", "H": "ADMITTED"})
    assert RK.select(["A"], {"A": {}}, {"A": P}, {"A": F}, unanswered=["x"], **both)["status"] == "H_FAIL"
    ab = dict(floor_ids=(), holdout={"preH": "ADMITTED", "H": "ABANDONED"})
    assert RK.select(["A"], {"A": {}}, {"A": P}, {"A": P}, unanswered=["x"], **ab)["status"] == "ABANDONED"
    assert RK.select(["A"], {"A": {}}, {"A": P}, {}, unanswered=["x"], floor_ids=(),
                     holdout={"preH": "ADMITTED"}, h_pending=True)["status"] == "UNDETERMINED"
    fin = dict(floor_ids=(), holdout={"preH": "ADMITTED", "H": "ADMITTED"})
    assert RK.select(["A"], {"A": {}}, {"A": P}, {"A": P}, unanswered=["x"], **fin)["status"] == "UNDETERMINED"  # E60
    mute = dict(floor_ids=(), holdout={"preH": "ADMITTED", "H": "UNANSWERED"})
    assert RK.select(["A"], {"A": {}}, {"A": P}, {"A": P}, unanswered=["H holdout check"], **mute)["status"] == \
        "UNDETERMINED"
    assert RK.select(["A"], {"A": {}}, {"A": P}, {"A": P}, **mute)["status"] == "BLOCKED"


def test_ledger_facts_h_not_run_check_uses_the_helper(tmp_path, tsa, monkeypatch):
    """E37/E53: a Transient re-verifying the H_NOT_RUN CLOSE line propagates before the deadline; after it the check is
    recorded as unanswered and the ledger's decision stands (a decline never publishes as a lapse)."""
    v7 = tmp_path / "v7"
    (v7 / "logs").mkdir(parents=True)
    LG.close(v7 / "logs" / "law-H-observations.jsonl", "H_NOT_RUN",
             decision=dict(path="v7/x.md", sha256=H.h("x"), tsr_sha256=H.h("t"), gen_time_unix=1))
    monkeypatch.setattr(CM, "owner_file", lambda *a, **k: (_ for _ in ()).throw(L.Transient("openssl (test)")))
    with pytest.raises(L.Transient):
        RC.ledger_facts(v7, cafile=tsa.cafile)
    m = []
    assert RC.ledger_facts(v7, cafile=tsa.cafile, mute=m)["h_decision"] == "H_NOT_RUN"
    assert m == ["H_NOT_RUN decision check"]


# ------------------------------------------------------------------ 5: score child (E41)
def test_score_child_resource_errors_are_transient(tmp_path, monkeypatch, capsys):
    """E41: only deterministic data errors about the cell are INVALID; MemoryError / RuntimeError are transient."""
    fc = tmp_path / "fc.json"
    fc.write_text(json.dumps({"checkout": {"commit": "c"}}))
    monkeypatch.setattr(HV, "bind", lambda *a, **k: {})
    monkeypatch.setattr(L, "code_guard", lambda *a: None)
    argv = ["score", "--kind", "preH", "--recipe", "candA", "--cell", str(tmp_path), "--v7", str(tmp_path),
            "--fc", str(fc), "--manifest-sha256", "x", "--checkout", "c", "--commit", "c"]
    for exc, code, key in ((MemoryError(), 4, "transient"), (RuntimeError("CUDA out of memory"), 4, "transient"),
                           (KeyError("v1"), 3, "refused")):
        class S:
            def __init__(self, *a, **k):
                pass

            def __call__(self, *a, e=exc):
                raise e
        monkeypatch.setattr(HV, "Scorer", S)
        assert HV.main(argv) == code
        assert key in json.loads(capsys.readouterr().out.strip().splitlines()[-1])


# ------------------------------------------------------------------ 7, 8, 9, 10
def test_created_reuse_never_points_at_stamp_for_a_different_body(tmp_path, tsa, monkeypatch):
    """E43: a token step re-run with a different body is refused as never rewritten, with no pointer to stamp."""
    monkeypatch.setattr(MD, "LOG", L.JLog(tmp_path / "decl.log"))          # never the real declarations log
    cands = tmp_path / "cands"
    with pytest.raises(L.Transient):
        MD.entry(created="A", text=H.STOP_RULE, cand_dir=cands, post=tsa.failing, cafile=tsa.cafile)
    with pytest.raises(L.Refused) as e:
        MD.entry(text=H.STOP_RULE + " changed", cand_dir=cands, post=slow(tsa), cafile=tsa.cafile)
    assert "stamp" not in str(e.value)
    with pytest.raises(L.Refused) as e:
        MD.entry(created="B", text=H.STOP_RULE, cand_dir=cands, post=slow(tsa), cafile=tsa.cafile)
    assert "stamp" not in str(e.value)


def test_child_stdout_exempt_from_the_barrier(qw):
    """E44: child stdout under logs/selection/ names holdout objects by design; other logs are still scanned."""
    so = qw.logs / "selection" / "preH__preH__candA.stdout"
    so.parent.mkdir(parents=True, exist_ok=True)
    so.write_text("loaded holdout/preH/card\n")
    assert RS.barrier_problems(qw) == []
    (qw.logs / "other.log").write_text("holdout/preH/card\n")
    assert RS.barrier_problems(qw)


FLOOR_ORDER = """import json, sys
from pathlib import Path
sys.path[:0] = [{run!r}, {itests!r}]
import floor_v7 as F
import v7_layout as L
seen = []
real = F.write_sidecar
def ws(ctx, *a):
    seen.append([x["event"] for x in L.C.entries(F.run_ledger(ctx))])
    return real(ctx, *a)
F.write_sidecar = ws
def runner(ctx, log):
    Path(ctx["out"]).mkdir(parents=True, exist_ok=True)
    (Path(ctx["out"]) / "cell.json").write_text("{{}}")
    return 0
F.main(sys.argv[1:], v7=Path({v7!r}), worktree=Path({repo!r}), runner=runner)
print("SEEN", json.dumps(seen))
"""


def test_floor_sidecar_written_before_run_end(tmp_path):
    """E46: the floor wrapper writes its sidecar before its run_end line (run_end marks the attempt complete)."""
    from test_floor_records_v7 import RUN, world
    import stream_v7 as S
    v7, repo = world(tmp_path)
    lp = tmp_path / "order.py"
    lp.write_text(FLOOR_ORDER.format(run=str(RUN), itests=str(Path(__file__).parent), v7=str(v7), repo=str(repo)))
    out = v7 / "runs" / "floor" / S.ID_G1D / "candA"
    r = subprocess.run([sys.executable, "-B", str(lp), "--identity", S.ID_G1D, "--recipe", "candA", "--out", str(out)],
                       capture_output=True, text=True, timeout=200)
    seen = [ln for ln in r.stdout.splitlines() if ln.startswith("SEEN ")]
    assert seen and json.loads(seen[0][5:]) == [["run_start"]], r.stdout + r.stderr
    assert [x["event"] for x in L.C.entries(v7 / "logs" / "floor-runs.jsonl")] == ["run_start", "run_end"]

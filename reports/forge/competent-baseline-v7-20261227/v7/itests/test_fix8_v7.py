"""Fix pass 8 (ERRATA-v7 E31-E36): one openssl/TSA/BLS classification rule, crash-safe staging removal, terminal
records after a stage deadline, child-lock liveness and uncounted non-observations, the run lead time, token-step
retries and the writer table. Each test kills a named P8 mutant (BUILD-v7.md, Review fixes 8)."""
import fcntl
import json
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import ledger_v7 as LG
import make_declarations_v7 as MD
import rank_v7 as RK
import records_v7 as RC
import run_selection_v7 as RS
import v7help as H
from test_crash_v7 import ADM, CARD, DER, _freeze_ns, _kill_at, _tree
from test_ledger_draw_v7 import _h_world
from test_queue_decl_v7 import (_cands, _draw, _h_ready, _pin, _preh_world, fake_cmd, qw, slow,  # noqa: F401
                                tlog)

sys.path.insert(0, str(L.O / "v7" / "holdout" / "lib"))
import holdout_v7 as HV  # noqa: E402

OPENSSL = L.TSA.OPENSSL


def _wrapper(tmp_path, name, verify_action, reply_action=None):
    """An openssl wrapper: ``ts -verify`` (and optionally ``ts -reply``) replaced by a shell action."""
    p = tmp_path / name
    body = f'case "$*" in *"ts -verify"*) {verify_action};; esac\n'
    if reply_action:
        body += f'case "$*" in *"ts -reply"*) {reply_action};; esac\n'
    p.write_text(f"#!/bin/sh\n{body}exec {OPENSSL} \"$@\"\n")
    p.chmod(0o755)
    return str(p)


def _segv_on(monkeypatch, tmp_path, digest=None):
    """Route ``ts -verify`` (for ``digest`` only, when given) through a wrapper killed by SIGSEGV."""
    w = _wrapper(tmp_path, "openssl-segv", "kill -SEGV $$")
    real = CM._openssl

    def f(args, data):
        if args[1:3] == ["ts", "-verify"] and (digest is None or args[args.index("-digest") + 1] == digest):
            args = [w, *args[1:]]
        return real(args, data)
    monkeypatch.setattr(CM, "_openssl", f)


def _stamped(tmp_path, tsa, name="R.json"):
    p = tmp_path / name
    L.write_receipt(p, {"schema": "s", "x": name})
    H.stamp(p, tsa)
    return p


# ------------------------------------------------------------------ A: one classification rule (E31)
def test_tsa_verdict_one_rule(tmp_path, tsa):
    """Only exit 1 + 'Verification: FAILED' with a loadable CAfile is a bad token; a signal, another exit code, no
    verdict, an unloadable/missing CAfile, an unreadable token or an unreadable genTime are Transient."""
    p = _stamped(tmp_path, tsa)
    tsr, sha = CM.tsr_path(p), L.sha256_file(p)
    assert type(CM.tsa_check(tsr, sha, cafile=tsa.cafile)) is int
    with pytest.raises(L.Refused, match="does not verify") as e:
        CM.tsa_check(tsr, H.h("other"), cafile=tsa.cafile)
    assert not isinstance(e.value, L.Transient)
    torn = tmp_path / "torn.tsr"
    torn.write_bytes(tsr.read_bytes()[:100])
    with pytest.raises(L.Refused) as e:
        CM.tsa_check(torn, sha, cafile=tsa.cafile)                            # a torn token is the token's fault
    assert not isinstance(e.value, L.Transient)
    junk = tmp_path / "junk.crt"
    junk.write_text("junk\n")
    for kw in (dict(openssl=_wrapper(tmp_path, "segv", "kill -SEGV $$")),
               dict(openssl=_wrapper(tmp_path, "rc2", "echo 'Verification: FAILED'; exit 2")),
               dict(openssl=_wrapper(tmp_path, "noverdict", "exit 1")),
               dict(openssl=_wrapper(tmp_path, "replysegv", f'exec {OPENSSL} "$@"', "kill -SEGV $$")),
               dict(cafile=str(junk)), dict(cafile=str(tmp_path / "missing.crt"))):
        with pytest.raises(L.Transient, match="openssl could not run"):
            CM.tsa_check(tsr, sha, **{"cafile": tsa.cafile, **kw})
    with pytest.raises(L.Transient):
        CM.tsa_check(tmp_path / "missing.tsr", sha, cafile=tsa.cafile)


def test_stamp_file_never_quarantines_on_a_signal(tmp_path, tsa, monkeypatch):
    """rr7 P2: a good unbound token (kill before the sidecar bind) under a SIGSEGV openssl is Transient and stays in
    place; the next call binds the SAME token (no second token)."""
    p = _stamped(tmp_path, tsa)
    side = L.sidecar(p)
    side.write_text("".join(ln + "\n" for ln in side.read_text().splitlines() if not ln.endswith(".tsr")))
    sha, before = L.sha256_file(p), CM.tsr_path(p).read_bytes()
    with pytest.raises(L.Transient):
        CM.stamp_file(p, sha, post=tsa.post, cafile=tsa.cafile, openssl=_wrapper(tmp_path, "segv", "kill -SEGV $$"))
    assert CM.tsr_path(p).read_bytes() == before and not list(tmp_path.glob(".*unverified*"))
    rec = CM.stamp_file(p, sha, post=None, cafile=tsa.cafile)
    assert rec["recovered"] and CM.tsr_path(p).read_bytes() == before


def test_anchor_and_attestation_transient_on_a_signal_after_rstar(tmp_path, tsa, monkeypatch):
    """rr7 P2b/P2c: after t(R*) an openssl signal is Transient, never BLOCKED."""
    seg = _wrapper(tmp_path, "segv", "kill -SEGV $$")
    p = _stamped(tmp_path, tsa, "A.json")
    with pytest.raises(L.Transient):
        CM._anchor_token(p, "s", t_rstar=0, now=1, cafile=tsa.cafile, openssl=seg, what="floor commit")
    d = tmp_path / "dec"
    d.mkdir()
    sha = "ab" * 32
    H.owner_file(d / "att", f"ATTEST FIELD-COMMIT {sha}\n", tsa)
    with pytest.raises(L.Transient):
        CM._attestation(d, "FIELD-COMMIT", sha, anchor_t=0, t_rstar=10 ** 10, rec=None, now=10 ** 10 + 1,
                        cafile=tsa.cafile, openssl=seg)
    real = CM.attest_files                     # the listing verifies; the selected file's own check is transient
    monkeypatch.setattr(CM, "attest_files", lambda *a, **k: real(*a, **dict(k, openssl=OPENSSL)))
    with pytest.raises(L.Transient):
        CM._attestation(d, "FIELD-COMMIT", sha, anchor_t=0, t_rstar=10 ** 10, rec=None, now=10 ** 10 + 1,
                        cafile=tsa.cafile, openssl=seg)


def test_anchor_incomplete_write_is_transient_after_rstar_m16(tmp_path, tsa):
    """rr7 M16: an anchor whose verifying token is not yet bound by its sidecar (kill between writes) is Transient
    after t(R*); a missing anchor is BLOCKED."""
    p = _stamped(tmp_path, tsa, "A.json")
    side = L.sidecar(p)
    side.write_text("".join(ln + "\n" for ln in side.read_text().splitlines() if not ln.endswith(".tsr")))
    with pytest.raises(L.Transient, match="incomplete write"):
        CM._anchor_token(p, "s", t_rstar=0, now=1, cafile=tsa.cafile, openssl=OPENSSL, what="floor commit")
    with pytest.raises(CM.Blocked):
        CM._anchor_token(tmp_path / "none.json", "s", t_rstar=0, now=1, cafile=tsa.cafile, openssl=OPENSSL,
                         what="floor commit")


def test_h_draw_approval_signal_after_rstar_writes_nothing(tmp_path, tsa, monkeypatch):
    """An openssl signal while verifying the H approval after t(R*2) is Transient: no BLOCKED draw is written."""
    v7, r0, pre, sel, _, r2, kw = _h_world(tmp_path, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H for candA; selection.json {L.sha256_file(sel)}")
    _segv_on(monkeypatch, tmp_path, digest=sha)
    kw["beacon_fn"] = H.fake_beacon()
    with pytest.raises(L.Transient):
        D.draw("H", approval=appr, approval_sha256=sha, now=L.B.round_time(r2) + 10, **kw)
    assert not (v7 / "holdout" / "H" / "draw" / "draw-result.json").exists()


def test_bls_prefix_rule():
    """Only the verifier's own 'BLS signature does not verify' verdict is an object problem (prefix, not substring)."""
    b = H.fake_round(5)
    b["previous_round"] = H.fake_round(4, "22" * 48, "33" * 48)

    def bls(msg):
        def f(rounds):
            raise L.B.BeaconError(msg)
        return f
    assert D.beacon_problems(b, bls("BLS signature does not verify for round 5"))
    with pytest.raises(L.Transient):
        D.beacon_problems(b, bls("BLS verifier failed (exit 2): BLS signature does not verify"))


def test_h_decision_given_must_verify_and_signal_is_transient(tmp_path, tsa, monkeypatch):
    """_stamped re-raises Transient; the given --owner-approval / decision counts only if it verifies."""
    d = tmp_path / "decisions"
    d.mkdir()
    w = types.SimpleNamespace(cafile=tsa.cafile, attest_dir=d, selection_json=tmp_path / "none.json")
    plain = tmp_path / "plain.md"
    plain.write_text("H_NOT_RUN\n")
    with pytest.raises(L.Refused, match="not a stamped owner file"):
        RS.h_decision_files(w, plain)
    dec, sha = H.owner_file(tmp_path / "o" / "H.md", "H_NOT_RUN\n", tsa)
    assert RS.h_decision_files(w, dec) == [Path(dec).resolve()]
    _segv_on(monkeypatch, tmp_path, digest=sha)
    with pytest.raises(L.Transient):
        RS.h_decision_files(w, dec)


def test_chain_entry_and_ledger_facts_reraise_transient(tmp_path, monkeypatch):
    def down(*a, **k):
        raise L.Transient("openssl could not run (test)")
    monkeypatch.setattr(CM, "token_time", down)
    monkeypatch.setattr(L, "read_receipt", lambda *a, **k: ({}, H.h("x")))
    with pytest.raises(L.Transient):
        CM.chain_problems(tmp_path / "r0", tmp_path / "fc")
    with pytest.raises(L.Transient):
        CM.entry_rule_problems(tmp_path / "entry", tmp_path / "fc")
    monkeypatch.undo()
    v7 = tmp_path / "v7"
    (v7 / "logs").mkdir(parents=True)
    LG.close(v7 / "logs" / "law-H-observations.jsonl", "H_NOT_RUN",
             decision=dict(path="v7/x.md", sha256=H.h("x"), tsr_sha256=H.h("t"), gen_time_unix=1))
    monkeypatch.setattr(CM, "owner_file", down)
    with pytest.raises(L.Transient):
        RC.ledger_facts(v7)


def test_holdout_retry_status_real_path_m03(tmp_path, monkeypatch):
    """rr7 M03: a real partial freeze makes check() report ``retry:`` and status() RETRY; the records' status child
    reading it is Transient and the queue refuses retryably (never ABANDONED)."""
    root = tmp_path / "w"
    ns = _freeze_ns(root, monkeypatch)
    real = _kill_at(monkeypatch, L, "write_once", 3)
    with pytest.raises(OSError):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    monkeypatch.setattr(L, "write_once", real)
    p = ns["paths"]
    H.write_json(p["draw"], dict(status="ACCEPTED"))
    monkeypatch.setattr(HV, "draw_problems", lambda ns, rule_receipt: [])
    probs = HV.check(dict(ns, v7=root / "v7", receipt=None), rule_receipt=tmp_path / "R0.json")
    st = HV.status("preH", root / "v7", probs)
    assert st == "RETRY" and probs[0].startswith("retry: freeze incomplete")
    line = json.dumps(dict(kind="preH", status=st, problems=list(probs)))
    with pytest.raises(L.Transient):
        RC.real_holdout_status(root / "v7", "preH", python=[sys.executable, "-c", f"print({line!r})"])
    w = types.SimpleNamespace(holdout_check_fn=lambda w_, k: dict(status=st, problems=list(probs)),
                              qlog=lambda *a, **k: None)
    with pytest.raises(L.Refused, match="retryable") as e:
        RS._holdout_admitted(w, "preH")
    assert not isinstance(e.value, RS.HoldoutFailure)


# ------------------------------------------------------------------ B: staging removal (E32)
@pytest.mark.parametrize("how", ["rename", "rmtree-complete-first", "rmtree-file-first"])
def test_freeze_kill_while_removing_staging(tmp_path, monkeypatch, how):
    """rr7 P1/P1b: a kill at the staging rename, or mid-delete (COMPLETE or a numbered file gone first), leaves a
    DONE freeze; freeze_resume discards the leftover; the tree equals an uninterrupted freeze; check() is clean."""
    root = tmp_path / "w"
    ns = _freeze_ns(root, monkeypatch)
    if how == "rename":
        import os
        real = os.rename
        monkeypatch.setattr(os, "rename", lambda *a: (_ for _ in ()).throw(OSError("killed at rename")))
    else:
        real = shutil.rmtree
        first = "COMPLETE" if how == "rmtree-complete-first" else "00"

        def partial(path, *a, **k):
            (Path(path) / first).unlink()
            raise OSError("killed mid-delete")
        monkeypatch.setattr(shutil, "rmtree", partial)
    with pytest.raises(OSError):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    monkeypatch.undo()
    ns = _freeze_ns(root, monkeypatch)
    assert HV.freeze_state(ns["paths"]) == "DONE"
    assert HV.freeze_resume(ns) is None
    assert not list((root / "v7").rglob(".freeze-staging")) and not list((root / "v7").rglob(".done-*"))
    got = _tree(root)
    shutil.rmtree(root)
    ns = _freeze_ns(root, monkeypatch)
    HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    assert got == _tree(root)
    del real


def test_publish_tolerates_a_missing_staged_file(tmp_path, monkeypatch):
    """_publish skips a staged file that is gone when its destination already has the planned bytes."""
    root = tmp_path / "w"
    ns = _freeze_ns(root, monkeypatch)
    real = _kill_at(monkeypatch, L, "write_once", 2)
    with pytest.raises(OSError):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    monkeypatch.setattr(L, "write_once", real)
    (HV._staging(ns["paths"]) / "00").unlink()                 # published already (step 0)
    HV.freeze_resume(ns)
    assert HV.freeze_state(ns["paths"]) == "DONE"


@pytest.mark.parametrize("how", ["rename", "rmtree"])
def test_owner_file_kill_while_removing_staging(tmp_path, tsa, tlog, monkeypatch, how):
    """Owner-file staging removal: a kill at the rename or mid-delete; the same call returns the published file
    (same token), the leftover is gone, and a third call is refused (never rewritten)."""
    v7 = tmp_path / "v7"
    d = v7 / "owner" / "decisions"
    text = "ATTEST FIELD-COMMIT " + "c" * 64 + "\n"
    import os
    real_rename, real_rmtree = os.rename, shutil.rmtree
    if how == "rename":
        monkeypatch.setattr(os, "rename", lambda *a: (_ for _ in ()).throw(OSError("killed at rename")))
    else:
        def partial(path, *a, **k):
            if not Path(path).name.startswith(".done-"):
                return real_rmtree(path, *a, **k)
            for q in Path(path).iterdir():
                q.unlink()
                break
            raise OSError("killed mid-delete")
        monkeypatch.setattr(shutil, "rmtree", partial)
    with pytest.raises(OSError):
        MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, post=tsa.post, cafile=tsa.cafile)
    monkeypatch.setattr(os, "rename", real_rename)
    monkeypatch.setattr(shutil, "rmtree", real_rmtree)
    tok = CM.tsr_path(d / "ATTEST-FC.md").read_bytes()
    p, sha, t = MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, cafile=tsa.cafile)    # no transport
    assert CM.tsr_path(p).read_bytes() == tok and not (d / ".staging" / "ATTEST-FC.md").exists()
    assert not list((d / ".staging").glob(".done-*"))
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, post=tsa.post, cafile=tsa.cafile)


# ------------------------------------------------------------------ C: terminal records (E33)
def _records(tmp_path, tsa, **kw):
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa)
    rec = H.floor_records(tmp_path / "r.json", fcdoc, L.read_receipt(fc)[1], preh={"candA": "PASS", "candB": "FAIL"})
    return v7, fcdoc, rec


def test_records_stage_checks_attempts_before_any_child(tmp_path, tsa, monkeypatch):
    """records_stage refuses an open stage before building (no scorer or check child runs); a closed one builds
    through build_records_frozen (the deadline-tolerant builder)."""
    monkeypatch.setattr(RC, "stage_open_problems", lambda v7, stage, rec, now=None: ["preH/candA: open"])
    monkeypatch.setattr(RC, "build_records_frozen", lambda *a, **k: pytest.fail("built while open"))
    with pytest.raises(L.Refused, match="still open"):
        RC.records_stage(tmp_path, "preH")

    class Stop(Exception):
        pass
    v7, _, _ = _records(tmp_path, tsa)
    monkeypatch.setattr(RC, "stage_open_problems", lambda *a, **k: [])
    monkeypatch.setattr(RC, "V6Scorer", lambda *a, **k: types.SimpleNamespace(fingerprint=None))
    monkeypatch.setattr(RC, "build_records_frozen", lambda *a, **k: (_ for _ in ()).throw(Stop()))
    with pytest.raises(Stop):
        RC.records_stage(v7, "preH")


def test_score_child_cell_exception_invalid_io_transient(tmp_path, monkeypatch, capsys):
    """holdout_v7.py score: an exception scoring one cell is {"refused"} (INVALID); an OSError / Transient is
    {"transient"} (retryable); the parent scorer turns {"transient"} into Transient."""
    fc = tmp_path / "fc.json"
    fc.write_text(json.dumps({"checkout": {"commit": "c"}}))
    monkeypatch.setattr(HV, "bind", lambda *a, **k: {})
    monkeypatch.setattr(L, "code_guard", lambda *a: None)
    argv = ["score", "--kind", "preH", "--recipe", "candA", "--cell", str(tmp_path), "--v7", str(tmp_path),
            "--fc", str(fc), "--manifest-sha256", "x", "--checkout", "c", "--commit", "c"]
    for exc, code, key in ((ValueError("bad cell"), 3, "refused"), (OSError("EIO"), 4, "transient"),
                           (L.Transient("env"), 4, "transient")):
        class S:
            def __init__(self, *a, **k):
                pass

            def __call__(self, *a, e=exc):
                raise e
        monkeypatch.setattr(HV, "Scorer", S)
        assert HV.main(argv) == code
        assert key in json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    with pytest.raises(L.Transient):
        RC.holdout_scorer("preH", python=[sys.executable, "-c", "print('{\"transient\": \"x\"}')"])("i", "c", tmp_path)


# test_h_pending_stored_only_when_it_decides and test_killed_records_write_binds_first_bytes were removed in fix
# pass 9: E38 (the first records file is the frozen record) replaces both rules (test_fix9_v7.py).


# ------------------------------------------------------------------ D: liveness and attempts (E33)
def test_runner_refusal_is_not_an_attempt_and_relaunches(qw, tsa):
    """D.2: a queue run_start + run_end with no cell and no runner run_start (the runner refused before its
    run_start) is no observation: relaunched under the same START, no RERUN possible or needed."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    refuse = lambda *a: [sys.executable, "-B", "-c", "import sys; sys.exit(3)"]  # noqa: E731
    RS.run_phase(qw, "preH", job_cmd=refuse)
    out = RS.out_dir(qw, "preH", "preH", "candA")
    assert not (out / "cell.json").exists() and LG.launched(out, [qw.queue_runs["preH"]])
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    st = LG.state(qw.ledger["preH"])
    assert (out / "cell.json").exists() and len(LG.attempt_outs(st, "candA")) == 1 and not st["reruns"]


def test_child_lock_liveness_rerun_refused_while_held(qw, tsa):
    """D.1: a held child lock (a child of a dead queue still running) is skipped by the queue and refuses RERUN;
    once released with a runner run_start and no cell it is INCOMPLETE (needs an owner RERUN)."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    out = RS.out_dir(qw, "preH", "preH", "candA")
    LG.open_law(qw.ledger["preH"], "preH", law, ["candA", "candB", CM.R4])
    LG.start(qw.ledger["preH"], ["candA"], out=L.rel(out, qw.v7.parent))
    out.mkdir(parents=True)
    L.C.append_jsonl(qw.run_ledger["preH"], dict(event="run_start", out=L.rel(out, qw.v7.parent), out_abs=str(out)))
    fh = open(RS.child_lock(out), "a")
    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
    try:
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
        assert any(e.get("reason", "").startswith("running") for e in
                   [json.loads(x) for x in (qw.logs / "selection-queue.log").read_text().splitlines()])
        dec, dsha = H.owner_file(qw.v7 / "owner" / "RERUN-candA.md", f"RERUN candA on {law}\n", tsa)
        with pytest.raises(L.Refused, match="still running"):
            RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=dsha, job_cmd=fake_cmd)
    finally:
        fh.close()
    RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=dsha, job_cmd=fake_cmd)
    assert [x["prior_status"] for x in LG.state(qw.ledger["preH"])["reruns"]] == ["INCOMPLETE"]


def test_child_stdout_is_appended(qw):
    """G: a relaunch appends to the child's stdout file (no truncation of an earlier attempt's output)."""
    jobs = RS._gate(qw, "anchors")[0]
    ident, recipe = jobs[0]
    out = RS.out_dir(qw, "anchors", ident, recipe)
    so = qw.logs / "selection" / f"anchors__{ident}__{out.name}.stdout"
    so.parent.mkdir(parents=True, exist_ok=True)
    so.write_text("earlier attempt\n")
    RS.run_phase(qw, "anchors", job_cmd=fake_cmd)
    assert so.read_text().startswith("earlier attempt\n") and "--- launch" in so.read_text()


# ------------------------------------------------------------------ E: run lead (E34)
def test_run_lead_declared_in_r0():
    doc = H.r0_doc(run_lead_seconds=None)
    assert doc["draw"]["run_lead_seconds"] == CM.RUN_LEAD_SECONDS == {"preH": 7200, "H": 7200}
    for bad in ({"preH": 119, "H": 600}, {"preH": 600}, {"preH": H.CAP, "H": 600}):
        with pytest.raises(L.Refused, match="run lead"):
            H.r0_doc(run_lead_seconds=bad)


def test_selection_window_closed_is_final_non_confirmation(qw, tsa):
    """E34: pre-H started, no selection receipt, and the selection deadline - 60 s reached: H can no longer run, so
    the records rank H_LAPSED (final), never SELECTED_PRE_H (RESULT never advises APPROVE H)."""
    fl = _preh_world(qw, tsa)
    _draw(qw, "preH")
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    sdl = L.read_receipt(fl)[0]["selection_deadline_unix"]
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=sdl - CM.MARGIN - 1)["h_pending"] is None
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=sdl - CM.MARGIN)["h_pending"] is False
    s = RK.select(["A"], {"A": {}}, {"A": dict(status="COMPLETE", verdict="PASS", terminal_passes=5)},
                  floor_ids=(), holdout={"preH": "ADMITTED"}, h_pending=False)
    assert s["status"] == "H_LAPSED"


# ------------------------------------------------------------------ F: token step retries (E35)
def test_token_step_retry_reuses_created(tmp_path, tsa, tlog, monkeypatch):
    """r0, entry, fc: a TSA failure after the receipt is written; the retry without --created reuses the receipt's
    own value (same bytes, token completed); a different --created is refused as never rewritten (E43: no pointer
    to ``stamp``)."""
    _pin(monkeypatch)
    repo = _cands(tmp_path / "cands", tmp_path / "repo")
    rule = tmp_path / "rule"
    with pytest.raises(L.Transient):
        MD.r0(created="A", out_dir=rule, post=tsa.failing, cafile=tsa.cafile, checkout=repo)
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.r0(created="B", out_dir=rule, post=slow(tsa), cafile=tsa.cafile, checkout=repo)
    MD.r0(out_dir=rule, post=slow(tsa), cafile=tsa.cafile, checkout=repo)
    assert L.read_receipt(rule / "RULE-RECEIPT.json")[0]["created"] == "A"
    cands = tmp_path / "cands"
    with pytest.raises(L.Transient):
        MD.entry(created="A", text=H.STOP_RULE, cand_dir=cands, post=tsa.failing, cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.entry(created="B", text=H.STOP_RULE, cand_dir=cands, post=slow(tsa), cafile=tsa.cafile)
    MD.entry(text=H.STOP_RULE, cand_dir=cands, post=slow(tsa), cafile=tsa.cafile)
    assert L.read_receipt(cands / "ENTRY-STOP-RULE.json")[0]["created"] == "A"
    head = H.git(repo, "rev-parse", "HEAD")
    for n in ("candA", "candB"):
        H.write_json(cands / n / "ARMS.json", dict(parent="t4_nash_v3_placement", delta={"lr": 0.02}, commit=head,
                                                   arms=2))
    kw = dict(rule_receipt=rule / "RULE-RECEIPT.json", cand_dir=cands, out_dir=tmp_path / "commit", repo=repo,
              cafile=tsa.cafile)
    with pytest.raises(L.Transient):
        MD.fc(created="A", post=tsa.failing, **kw)
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.fc(created="B", post=slow(tsa), **kw)
    MD.fc(post=slow(tsa), **kw)
    assert L.read_receipt(tmp_path / "commit" / "FIELD-COMMIT.json")[0]["created"] == "A"


def test_floor_and_selection_receipt_retry_reuse_created(tmp_path, tsa, tlog, monkeypatch):
    from test_crash_v7 import _floor_world
    now = int(time.time())
    v7, r0, fc, fcdoc, t1 = _floor_world(tmp_path, tsa, now + 3000)
    kw = dict(selection_deadline_unix=t1 + 5000, v7=v7, cafile=tsa.cafile)
    with pytest.raises(L.Transient):
        MD.floor_commit(created="A", post=tsa.failing, **kw)
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.floor_commit(created="B", post=tsa.post, **kw)
    MD.floor_commit(post=tsa.post, **kw)
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    assert L.read_receipt(fl)[0]["created"] == "A"
    L.write_receipt(v7 / "holdout" / "preH" / "draw" / "draw-result.json",
                    dict(status="ACCEPTED", result=dict(law_sha256=H.h("law"))))
    H.floor_records(v7 / "selection" / "records.json", fcdoc, L.read_receipt(fc)[1],
                    preh={"candA": "PASS", "candB": "FAIL"})
    t2 = L.B.round_time(CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0])
    kw = dict(h_run_deadline_unix=t2 + 3600, v7=v7, cafile=tsa.cafile)
    with pytest.raises(L.Transient):
        MD.selection_receipt(created="A", post=tsa.failing, **kw)
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.selection_receipt(created="B", post=tsa.post, **kw)
    MD.selection_receipt(post=tsa.post, **kw)
    assert L.read_receipt(v7 / "selection" / "SELECTION-RECEIPT.json")[0]["created"] == "A"


def test_step_c_frozen_utc_reused(tmp_path):
    m = tmp_path / "manifest.json"
    assert MD._created(m, None, key="frozen_utc")                               # nothing on disk: now
    m.write_text(json.dumps(dict(frozen_utc="A")))
    assert MD._created(m, None, key="frozen_utc") == "A" == MD._created(m, "A", key="frozen_utc")
    with pytest.raises(L.Refused, match="never rewritten"):
        MD._created(m, "B", key="frozen_utc")


# ------------------------------------------------------------------ G: writer table (E36)
def test_admission_log_exempt_from_barrier(qw):
    (qw.logs).mkdir(parents=True, exist_ok=True)
    (qw.logs / "holdout-preH-admission.log").write_text('{"card": "v7/holdout/preH/card.json"}\n')
    assert RS.barrier_problems(qw) == []
    (qw.logs / "other.log").write_text("v7/holdout/preH/card.json\n")
    assert RS.barrier_problems(qw)

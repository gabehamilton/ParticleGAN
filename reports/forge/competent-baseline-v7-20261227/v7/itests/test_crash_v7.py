"""E28 (fix pass 7): crash injection per protocol writer (a kill/raise between each pair of writes, then the same
call retried completes with the same bytes), the transient/object failure classification and stamp dispatch.
Synthetic tmp worlds only (local TSA, fake ns); nothing real is written, drawn or stamped."""
import json
import sys
import time
import types
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import make_declarations_v7 as MD
import records_v7 as RC
import v7help as H

sys.path.insert(0, str(L.O / "v7" / "holdout" / "lib"))
import holdout_v7 as HV  # noqa: E402


@pytest.fixture
def tlog(tmp_path, monkeypatch):
    monkeypatch.setattr(MD, "LOG", L.JLog(tmp_path / "decl.log"))
    return tmp_path / "decl.log"


def _kill_at(monkeypatch, mod, name, k, exc=OSError):
    """Make mod.name raise ``exc`` on its k-th call (0-based); earlier calls run normally."""
    real, n = getattr(mod, name), [0]

    def f(*a, **kw):
        if n[0] == k:
            raise exc(f"killed at {name} #{k}")
        n[0] += 1
        return real(*a, **kw)
    monkeypatch.setattr(mod, name, f)
    return real


# ------------------------------------------------------------------ atomic writer, receipts, tokens
def test_atomic_write_never_publishes_partial(tmp_path, monkeypatch):
    p = tmp_path / "x.json"
    L.atomic_write(p, "old\n")
    monkeypatch.setattr(L.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("killed before rename")))
    with pytest.raises(OSError):
        L.atomic_write(p, "new\n")
    (tmp_path / ".x.json.tmp-killed").write_text("partial")                  # a temp left by a hard kill
    assert p.read_text() == "old\n" and L.protocol_files(tmp_path) == [p]        # never scanned
    monkeypatch.undo()
    assert L.write_once(p, "old\n") is False                                        # same bytes: nothing to do
    with pytest.raises(L.Refused, match="different bytes"):
        L.write_once(p, "other\n")
    with pytest.raises(FileExistsError):
        L.atomic_write(p, "x", exclusive=True)


def test_write_receipt_kill_before_sidecar_resumes(tmp_path, monkeypatch):
    p = tmp_path / "R.json"
    _kill_at(monkeypatch, L, "_sidecar_add", 0)
    with pytest.raises(OSError):
        L.write_receipt(p, {"schema": "s", "x": 1})
    monkeypatch.undo()
    assert p.is_file() and not L.sidecar(p).exists()
    with pytest.raises(L.Refused, match="does not bind"):
        L.read_receipt(p)
    with pytest.raises(L.Refused, match="never rewritten"):
        L.write_receipt(p, {"schema": "s", "x": 2})                            # different bytes refuse
    sha = L.write_receipt(p, {"schema": "s", "x": 1})                          # same bytes complete the sidecar
    assert L.read_receipt(p)[1] == sha
    with pytest.raises(L.Refused, match="already binds another"):
        L._sidecar_add(p, "0" * 64)


def test_timestamp_crash_windows(tmp_path, tsa):
    """(a) TSA failure: Transient, no .tsr, no temp; (b) a torn (truncated, unbound) .tsr is set aside and replaced;
    (c) a kill after the .tsr link before the sidecar is completed without a second token."""
    p = tmp_path / "R.json"
    L.write_receipt(p, {"schema": "s", "x": 1})

    def down(url, q):
        raise L.TSA.TSAError("connection refused (test)")
    with pytest.raises(L.Transient, match="TSA"):
        CM.timestamp(p, post=down, cafile=tsa.cafile)
    assert not CM.tsr_path(p).exists() and L.protocol_files(tmp_path) == [p, L.sidecar(p)]
    CM.tsr_path(p).write_bytes(b"\x30\x82")                                    # torn token from an old writer
    rec = CM.timestamp(p, post=tsa.post, cafile=tsa.cafile)
    assert CM.token_time(p, cafile=tsa.cafile) == rec["gen_time_unix"] and list(tmp_path.glob(".R.tsr.unverified-*"))
    side = L.sidecar(p)
    side.write_text("".join(ln + "\n" for ln in side.read_text().splitlines() if not ln.endswith(".tsr")))
    assert CM.incomplete_write(p, cafile=tsa.cafile)
    again = CM.timestamp(p, post=None, cafile=tsa.cafile)                       # no network needed
    assert again["recovered"] and again["gen_time_unix"] == rec["gen_time_unix"]
    assert not CM.incomplete_write(p, cafile=tsa.cafile)


# ------------------------------------------------------------------ owner decision files
@pytest.mark.parametrize("k", range(4))
def test_owner_decision_kill_at_each_publish_step(tmp_path, tsa, tlog, monkeypatch, k):
    """Publish order .tsr, .sha256, file; a kill before publish step k leaves no published owner file (k < 3)
    and no ATTEST counts; the same call (or ``stamp --receipt`` on the staged file) completes it with the same
    token; a different text is refused."""
    v7 = tmp_path / "v7"
    d = v7 / "owner" / "decisions"
    text = "ATTEST FIELD-COMMIT " + "a" * 64 + "\n"
    calls = []
    real = L.write_once

    def wo(path, data):
        if Path(path).parent == d:
            calls.append(Path(path).name)
            if len(calls) == k + 1:
                raise OSError("killed while publishing")
        return real(path, data)
    monkeypatch.setattr(L, "write_once", wo)
    with pytest.raises(OSError) if k < 3 else _nullctx():
        MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, post=tsa.post, cafile=tsa.cafile)
    monkeypatch.setattr(L, "write_once", real)
    staged = d / ".staging" / "ATTEST-FC.md" / "ATTEST-FC.md"
    assert not (d / "ATTEST-FC.md").exists() or k >= 3
    assert CM.attest_files(d, "FIELD-COMMIT", cafile=tsa.cafile) == ({} if k < 3 else {d / "ATTEST-FC.md": ["a" * 64]})
    if k < 3:
        gt_staged = CM.tsa_check(CM.tsr_path(staged), L.sha256_file(staged), cafile=tsa.cafile)
        with pytest.raises(L.Refused, match="different text is staged|never rewritten"):
            MD.owner_decision(name="ATTEST-FC.md", text="other\n", v7=v7, post=tsa.post, cafile=tsa.cafile)
        if k % 2:
            MD.stamp(receipt=staged, cafile=tsa.cafile)                         # no transport needed
        else:
            MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, cafile=tsa.cafile)
        p = d / "ATTEST-FC.md"
        assert CM.owner_file(p, L.sha256_bytes(text.encode()), (), cafile=tsa.cafile)["gen_time_unix"] == gt_staged
    assert not (d / ".staging" / "ATTEST-FC.md").exists()
    assert list(CM.attest_files(d, "FIELD-COMMIT", cafile=tsa.cafile)) == [d / "ATTEST-FC.md"]
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.owner_decision(name="ATTEST-FC.md", text=text, v7=v7, post=tsa.post, cafile=tsa.cafile)


class _nullctx:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_owner_decision_tsa_down_is_transient_and_unstamped_never_counts(tmp_path, tsa, tlog):
    v7 = tmp_path / "v7"
    d = v7 / "owner" / "decisions"

    def down(url, q):
        raise L.TSA.TSAError("timeout (test)")
    with pytest.raises(L.Transient):
        MD.owner_decision(name="ATTEST-FC.md", attest=None, text="ATTEST FIELD-COMMIT " + "b" * 64 + "\n", v7=v7,
                          post=down, cafile=tsa.cafile)
    assert not (d / "ATTEST-FC.md").exists()
    (d / "HAND.md").write_text("ATTEST FIELD-COMMIT " + "b" * 64 + "\n")      # an unstamped hand-written file
    assert CM.attest_files(d, "FIELD-COMMIT", cafile=tsa.cafile) == {}
    p, _, _ = MD.owner_decision(name="ATTEST-FC.md", text="ATTEST FIELD-COMMIT " + "b" * 64 + "\n", v7=v7,
                                post=tsa.post, cafile=tsa.cafile)
    assert list(CM.attest_files(d, "FIELD-COMMIT", cafile=tsa.cafile)) == [p]


# ------------------------------------------------------------------ holdout freeze chain
CARD, DER, ADM = dict(id="syn", state="NOT_FROZEN"), dict(derived=1), dict(admitted=True)


def _freeze_ns(root, monkeypatch):
    monkeypatch.setitem(sys.modules, "gap_v3", types.SimpleNamespace(_jsonable=lambda x: x))
    A = types.SimpleNamespace(freeze=lambda card, der, adm, s, b, utc: dict(card, frozen_utc=utc, chain=[s, b],
                                                                            admission=dict(adm)))
    return dict(admit=A, paths=HV.paths("preH", root / "v7"), identity=HV.IDENTITIES["preH"], kind="preH")


def _tree(root):
    return {q.relative_to(root): q.read_bytes() for q in sorted(Path(root).rglob("*")) if q.is_file()}


@pytest.mark.parametrize("k", range(7))
def test_freeze_kill_at_each_publish_step(tmp_path, monkeypatch, k):
    """A kill before publish step k leaves a STAGED freeze that check() reports as retry; freeze_resume (or freeze
    with other inputs) publishes the staged bytes, identical to an uninterrupted freeze; DONE refuses a re-freeze."""
    root = tmp_path / "w"
    ns = _freeze_ns(root, monkeypatch)
    real = _kill_at(monkeypatch, L, "write_once", k)
    with pytest.raises(OSError):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    monkeypatch.setattr(L, "write_once", real)
    assert HV.freeze_state(ns["paths"]) == "STAGED"
    HV.freeze(ns, dict(CARD, other=True), DER, ADM, build=dict(commit="c"), frozen_utc="LATER")   # staged bytes win
    assert HV.freeze_state(ns["paths"]) == "DONE"
    got = _tree(root)
    import shutil
    shutil.rmtree(root)
    ns = _freeze_ns(root, monkeypatch)
    HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    assert got == _tree(root) and len(got) == 7
    with pytest.raises(HV.Refused, match="a holdout card exists"):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")


def test_freeze_kill_while_staging_is_discarded(tmp_path, monkeypatch):
    root = tmp_path / "w"
    ns = _freeze_ns(root, monkeypatch)
    real = _kill_at(monkeypatch, L, "atomic_write", 7)                         # the PLAN.json write
    with pytest.raises(OSError):
        HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    monkeypatch.setattr(L, "atomic_write", real)
    assert HV.freeze_state(ns["paths"]) == "PARTIAL" and HV.freeze_resume(ns) is None
    HV.freeze(ns, CARD, DER, ADM, build=dict(commit="c"), frozen_utc="U")
    assert HV.freeze_state(ns["paths"]) == "DONE"


def _receipt_ns(root, monkeypatch):
    v7 = root / "v7"
    p = HV.paths("preH", v7)
    card = dict(admission=dict(derivation="d.json"), draw=dict(result_sha256="r" * 64), eligibility=dict(ok=True))
    files = {p["card"]: json.dumps(card), p["admission"] / "d.json": "{}", p["draw"]: "{}", p["stream_ref"]: "{}",
             root / "R0.json": "r0", root / "A.json": "a", root / "FC.json": "fc", root / "v5r": "1", root / "v5s": "2",
             root / "OWNER.md": "v1\n"}
    for q, t in files.items():
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text(t)
    monkeypatch.setitem(sys.modules, "gap_v3", types.SimpleNamespace(card_state=lambda c: ("ADMITTED",)))
    monkeypatch.setattr(HV, "law_of_draw", lambda ns, path: ("law", {}))
    ns = dict(kind="preH", identity=HV.IDENTITIES["preH"], v7=v7, paths=p,
              common=types.SimpleNamespace(json_sha256=L.json_sha256, sha256_bytes=L.sha256_bytes),
              host=types.SimpleNamespace(freeze_chain=lambda d: ({"build": {"commit": "c"}}, "c" * 64, "b" * 64),
                                         validate_card=lambda c, law: None),
              receipt=types.SimpleNamespace(verify=lambda rec, d: [], V5_RECORDS=root / "v5r", V5_RESULT=root / "v5s"))
    kw = dict(rule_receipt=root / "R0.json", anchor=root / "A.json", field_commit=root / "FC.json",
              owner_doc=root / "OWNER.md")
    return ns, kw


@pytest.mark.parametrize("k", range(3))
def test_freeze_receipt_kill_between_snapshot_receipt_sidecar(tmp_path, monkeypatch, k):
    """Snapshot, receipt, sidecar: a kill before write k; the owner file changes before the retry. The retry (even
    with another --frozen-utc) completes the same receipt and binds the snapshot written first (k >= 1)."""
    ns, kw = _receipt_ns(tmp_path, monkeypatch)
    real = _kill_at(monkeypatch, L, "write_once", k)
    with pytest.raises(OSError):
        HV.freeze_receipt(ns, frozen_utc="U", **kw)
    monkeypatch.setattr(L, "write_once", real)
    kw["owner_doc"].write_text("v2: the owner appended a line\n")
    utc = "U" if k < 2 else "LATER"
    doc = HV.freeze_receipt(ns, frozen_utc=utc, **kw)
    p = ns["paths"]
    assert p["owner_snapshot"].read_text() == ("v1\n" if k >= 1 else "v2: the owner appended a line\n")
    assert doc["owner_doc"]["sha256"] == L.sha256_file(p["owner_snapshot"]) and doc["frozen_utc"] == "U"
    assert L.sidecar_map(p["receipt"])[p["receipt"].name] == L.sha256_file(p["receipt"])
    with pytest.raises(HV.Refused, match="freeze receipt exists"):
        HV.freeze_receipt(ns, frozen_utc="U", **kw)


# ------------------------------------------------------------------ failure classification (E28 B)
def test_bls_classification():
    b = H.fake_round(5)
    b["previous_round"] = H.fake_round(4, "22" * 48, "33" * 48)

    def bls(msg):
        def f(rounds):
            raise L.B.BeaconError(msg)
        return f
    assert D.beacon_problems(b, bls("BLS signature does not verify")) == ["BLS: BLS signature does not verify"]
    for msg in ("could not run the verifier", "failed (exit 2)", "environment differs (uv cache)"):
        with pytest.raises(L.Transient, match="did not answer"):
            D.beacon_problems(b, bls(msg))


def test_holdout_children_crash_is_transient(tmp_path):
    py = sys.executable
    for argv in ([str(tmp_path / "no-such-python")], [py, "-c", "import sys; sys.exit(1)"],
                 [py, "-c", "print('not json')"], [py, "-c", "print('{\"status\": \"RETRY\"}')"]):
        with pytest.raises(L.Transient):
            RC.real_holdout_status(tmp_path, "preH", python=argv)
    assert RC.real_holdout_status(tmp_path, "preH", python=[py, "-c", "print('{\"status\": \"NOT_ADMITTED\"}')"]) \
        == "NOT_ADMITTED"                                                         # only a parsed answer is final
    for argv in ([str(tmp_path / "no-such-python")], [py, "-c", "import sys; sys.exit(3)"], [py, "-c", "print(1)"]):
        with pytest.raises(L.Transient):
            RC.holdout_scorer("preH", python=argv)("id", "candA", tmp_path)
    rec = RC.holdout_scorer("preH", python=[py, "-c", "print('{\"refused\": \"bad cell\"}')"])("id", "candA", tmp_path)
    assert rec["status"] == "INVALID"                                            # a parsed refusal stays INVALID


# ------------------------------------------------------------------ stamp dispatch (E28 D) and M16
def _floor_world(tmp_path, tsa, fdl):
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa, floor_deadline_unix=fdl)
    fc_sha = L.read_receipt(fc)[1]
    L.write_receipt(v7 / "selection" / "floor-records.json", H.floor_records(tmp_path / "fr.json", fcdoc, fc_sha, ()))
    t1 = L.B.round_time(CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0])
    return v7, r0, fc, fcdoc, t1


def test_stamp_dispatch_runs_the_steps_deadline_checks(tmp_path, tsa, tlog, monkeypatch):
    """A floor commit written but unstamped: ``stamp`` refuses a new token within 60 s of the FC floor deadline
    (pre-check, nothing requested); a verifying token that is late is reported BLOCKED and logged, never silently
    bound; an on-time one is bound."""
    now = int(time.time())
    v7, r0, fc, fcdoc, t1 = _floor_world(tmp_path, tsa, now + 3000)
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    real = MD.CM.timestamp
    monkeypatch.setattr(MD.CM, "timestamp", lambda *a, **k: (_ for _ in ()).throw(OSError("killed before token")))
    with pytest.raises(OSError):
        MD.floor_commit(created="x", selection_deadline_unix=t1 + 5000, v7=v7, post=tsa.post, cafile=tsa.cafile)
    monkeypatch.setattr(MD.CM, "timestamp", real)
    assert fl.is_file() and not CM.tsr_path(fl).exists()
    monkeypatch.setattr(MD, "_now", lambda: fcdoc["floor_deadline_unix"] - 59)
    with pytest.raises(L.Refused, match="less than 60 s away"):
        MD.stamp(receipt=fl, post=tsa.post, cafile=tsa.cafile)
    assert not CM.tsr_path(fl).exists()
    monkeypatch.setattr(MD, "_now", lambda: fcdoc["floor_deadline_unix"] - 60)
    tok = MD.stamp(receipt=fl, post=tsa.post, cafile=tsa.cafile)
    assert CM.token_time(fl, cafile=tsa.cafile) == tok["gen_time_unix"]
    rt = CM.token_time
    monkeypatch.setattr(CM, "token_time", lambda p, **k: fcdoc["floor_deadline_unix"] + 1 if Path(p) == fl else rt(p, **k))
    with pytest.raises(CM.Blocked, match="later than the FC floor deadline"):
        MD.stamp(receipt=fl, cafile=tsa.cafile)                              # resumed token, late: loud
    assert any(json.loads(x)["event"] == "blocked" for x in tlog.read_text().splitlines())


def test_selection_deadline_slack_boundary_m16(tmp_path, tsa, tlog, monkeypatch):
    """M16: the selection receipt pre-check refuses at selection_deadline - 59 and passes at - 60 (before the token;
    nothing written on refusal)."""
    now = int(time.time())
    v7, r0, fc, fcdoc, t1 = _floor_world(tmp_path, tsa, now + 3000)
    fc_sha = L.read_receipt(fc)[1]
    MD.floor_commit(created="x", selection_deadline_unix=t1 + 1000, v7=v7, post=tsa.post, cafile=tsa.cafile)
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    dr = v7 / "holdout" / "preH" / "draw" / "draw-result.json"
    L.write_receipt(dr, dict(status="ACCEPTED", result=dict(law_sha256=H.h("law"))))
    H.floor_records(v7 / "selection" / "records.json", fcdoc, fc_sha, preh={"candA": "PASS", "candB": "FAIL"})
    t2 = L.B.round_time(CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0])
    sel = v7 / "selection" / "SELECTION-RECEIPT.json"
    monkeypatch.setattr(MD, "_now", lambda: t1 + 1000 - 59)
    with pytest.raises(L.Refused, match="less than 60 s"):
        MD.selection_receipt(created="x", h_run_deadline_unix=t2 + 3600, v7=v7, post=tsa.post, cafile=tsa.cafile)
    assert not sel.exists()
    monkeypatch.setattr(MD, "_now", lambda: t1 + 1000 - 60)
    rt = CM.token_time
    monkeypatch.setattr(CM, "token_time", lambda p, **k: t1 + 1000 if Path(p) == sel else rt(p, **k))
    MD.selection_receipt(created="x", h_run_deadline_unix=t2 + 3600, v7=v7, post=tsa.post, cafile=tsa.cafile)
    assert CM.tsr_path(sel).exists()

"""Blocker 3b: PRE1/PRE2 (and every floor identity) reruns through the floor wrapper (SPEC §7): rerun_check on
synthetic attempt dirs, and the wrapper's ledger rule in a fresh process. No runner, no training."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import v7_layout as L
import records_v7 as RC
import stream_v7 as S
import v7help as H
from test_floor_records_v7 import RUN, launcher, world

sys.path.insert(0, str(RUN))
import floor_v7 as F  # noqa: E402


def _attempt(v7, ident, name, **cell):
    d = v7 / "runs" / "floor" / ident / name
    d.mkdir(parents=True)
    (d / "cell.json").write_text(json.dumps(cell))
    return d


TSA_BOX = {}


def _decision(tmp_path, text):
    """A TSA-stamped owner decision file (fix pass 4 item 2), one directory per decision."""
    n = len(list(tmp_path.glob("dec*")))
    p, sha = H.owner_file(tmp_path / f"dec{n}" / "OWNER-RERUN.md", text, TSA_BOX["tsa"])
    return str(p), sha


def _ctx(v7, ident, k):
    name = "candA" + (f"__rerun{k}" if k else "")
    return F.preflight(ident, "candA", v7 / "runs" / "floor" / ident / name, v7=v7)


@pytest.fixture
def rw(tmp_path, monkeypatch, tsa):
    monkeypatch.setattr(F, "DECISION_ROOT", tmp_path)
    monkeypatch.setattr(F, "CAFILE", tsa.cafile)
    TSA_BOX["tsa"] = tsa
    v7, _ = world(tmp_path)
    return v7


def test_killed_floor_run_is_rerunnable_with_run_start(rw, tmp_path):
    """E22 (item 6): a killed floor run (out dir, no cell.json) has nothing to rerun from unless the wrapper's run
    ledger has its run_start line; with it, the attempt is INCOMPLETE (no terminal number) and one rerun is allowed."""
    ident = S.ID_PRE1
    d = rw / "runs" / "floor" / ident / "candA"
    d.mkdir(parents=True)
    ctx = _ctx(rw, ident, 1)
    ok_text = f"RERUN {ident} candA after a killed run (owner)"
    with pytest.raises(L.Refused, match="no runner run_start"):
        F.rerun_check(ctx, *_decision(tmp_path, ok_text))
    L.C.append_jsonl(F.run_ledger(ctx), dict(event="run_start", identity=ident, recipe="candA", out=L.rel(d)))
    assert F.rerun_check(ctx, *_decision(tmp_path, ok_text))["k"] == 1


def test_rerun_check_rules(rw, tmp_path):
    ident = S.ID_PRE1
    ok_text = f"RERUN {ident} candA after ERROR (owner)"
    assert F.rerun_check(_ctx(rw, ident, 0), None, None) is None
    with pytest.raises(L.Refused, match="only to a <recipe>__rerun"):
        F.rerun_check(_ctx(rw, ident, 0), *_decision(tmp_path, ok_text))
    with pytest.raises(L.Refused, match="exactly 1 earlier"):
        F.rerun_check(_ctx(rw, ident, 1), *_decision(tmp_path, ok_text))
    first = _attempt(rw, ident, "candA", status="ERROR", terminal_passes=None)
    ctx = _ctx(rw, ident, 1)
    with pytest.raises(L.Refused, match="needs --rerun-decision"):
        F.rerun_check(ctx, None, None)
    path, sha = _decision(tmp_path, ok_text)
    with pytest.raises(L.Refused, match="does not match"):
        F.rerun_check(ctx, path, "0" * 64)
    with pytest.raises(L.Refused, match="does not name"):
        F.rerun_check(ctx, *_decision(tmp_path, "RERUN candA"))                  # identity missing
    with pytest.raises(L.Refused, match="does not name"):
        F.rerun_check(ctx, *_decision(tmp_path, f"RERUN {ident} candAB"))       # whole tokens only
    plain = tmp_path / "plain.md"                                              # E14: unstamped never counts
    plain.write_text(ok_text)
    with pytest.raises(L.Refused, match="does not bind"):
        F.rerun_check(ctx, str(plain), L.sha256_file(plain))
    info = F.rerun_check(ctx, *_decision(tmp_path, ok_text))
    assert info["k"] == 1 and info["prior"] == [L.rel(first)] and info["decision_tsr_sha256"]
    for cell, why in ((dict(status="COMPLETE", verdict="FAIL", terminal_passes=0), "rerun only after"),
                      (dict(status="INCOMPLETE", terminal_passes=3), "terminal_written=True"),
                      (dict(status="BLOCKED"), "rerun only after"), (dict(status="DIVERGED"), "rerun only after")):
        (first / "cell.json").write_text(json.dumps(cell))
        with pytest.raises(L.Refused, match=why):
            F.rerun_check(ctx, *_decision(tmp_path, ok_text))
    (first / "cell.json").write_text(json.dumps(dict(status="INCOMPLETE")))
    path, sha = _decision(tmp_path, ok_text)
    second = _attempt(rw, ident, "candA__rerun1", status="ERROR")
    (second / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(rerun=dict(decision_sha256=sha))))
    with pytest.raises(L.Refused, match="already used"):
        F.rerun_check(_ctx(rw, ident, 2), path, sha)
    assert F.rerun_check(_ctx(rw, ident, 2), *_decision(tmp_path, ok_text + " second"))["k"] == 2
    _attempt(rw, ident, "candA__rerun2", status="ERROR")
    with pytest.raises(L.Refused, match="at most 2 reruns"):
        F.rerun_check(_ctx(rw, ident, 3), *_decision(tmp_path, ok_text + " third"))
    with pytest.raises(L.Refused, match="must be v7/runs"):
        F.preflight(ident, "candA", rw / "runs" / "floor" / ident / "candB__rerun1", v7=rw)


@pytest.mark.parametrize("ident,key", [(S.ID_PRE1, "pre1"), (S.ID_PRE2, "pre2")])
def test_wrapper_ledger_rule_fresh_process(tmp_path, ident, key):
    """A first attempt with an existing v7 ledger line, and a rerun dir without an owner decision, both refuse
    (exit 3, nothing created); the v7 ledger is unchanged."""
    v7, repo = world(tmp_path)
    led = RC.ledgers(v7)[key]
    led.parent.mkdir(parents=True, exist_ok=True)
    led.write_text(json.dumps(dict(recipe="candA", out="x")) + "\n")
    before = led.read_bytes()
    lp = launcher(tmp_path, v7, repo, stub=True)
    base = v7 / "runs" / "floor" / ident
    for out, why in ((base / "candA", "the v7 ledger has 1 line(s)"),
                     (base / "candA__rerun1", "exactly 1 earlier attempts")):
        r = subprocess.run([sys.executable, "-B", str(lp), "--identity", ident, "--recipe", "candA", "--out", str(out)],
                           capture_output=True, text=True, timeout=200)
        assert r.returncode == 3, r.stdout + r.stderr
        assert why in json.loads(r.stdout.strip().splitlines()[-1])["reason"]
        assert not out.exists()
    assert led.read_bytes() == before

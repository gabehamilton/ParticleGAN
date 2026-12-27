"""ledger_v7 (single use, reruns, H_NOT_RUN, H lock: controls v, vi) and draw_v7 (gates before the beacon, seed,
exclusions, verify_draw, NotYet vs BeaconError, no re-draw)."""
import hashlib
import json
import os

import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import ledger_v7 as LG
import v7help as H

LAW, LAW2, LAW3 = H.h("law-preH"), H.h("law-H"), H.h("law-3")


def test_control_vi_retired_law_refuses_second_recipe(tmp_path):
    p = tmp_path / "law-preH.jsonl"
    LG.open_law(p, "preH", LAW, ["candA", "t4_nash_v3_placement_r4"])
    LG.start(p, ["candA"], out="runs/preH/candA")
    assert LG.state(p)["retired"]
    with pytest.raises(L.Refused, match="retired"):
        LG.start(p, ["candC"], out="x")                    # a later recipe
    with pytest.raises(L.Refused, match="one start per recipe"):
        LG.start(p, ["candA"], out="x")                    # second start of the same recipe
    with pytest.raises(L.Refused, match="opened once"):
        LG.open_law(p, "preH", LAW, ["candA", "candC"])    # no extension
    LG.start(p, ["t4_nash_v3_placement_r4"], out="y")       # declared calibration start
    LG.close(p, "SELECTED")
    with pytest.raises(L.Refused, match="closed"):
        LG.start(p, ["candA"], out="z")
    other = tmp_path / "law-H.jsonl"
    with pytest.raises(L.Refused, match="another v7 ledger"):
        LG.open_law(other, "H", LAW, ["candA", "r4"], other_ledgers=[p])
    with pytest.raises(L.Refused, match="spent_laws"):
        LG.open_law(other, "H", LAW2, ["candA", "r4"], spent=[LAW2])
    with pytest.raises(L.Refused, match="hex"):
        LG.open_law(other, "H", "not-a-sha", ["candA", "r4"])


def test_single_use_any_appearance_and_at_start(tmp_path):
    """A law merely OPENed in another ledger (no START yet) is already used; start() re-checks single use."""
    a, b = tmp_path / "law-preH.jsonl", tmp_path / "law-H.jsonl"
    LG.open_law(a, "preH", LAW3, ["candA", "r4"])
    with pytest.raises(L.Refused, match="another v7 ledger"):
        LG.open_law(b, "H", LAW3, ["candA", "r4"], other_ledgers=[a])
    with pytest.raises(L.Refused, match="spent_laws"):
        LG.start(a, ["candA"], out="x", spent=[LAW3])
    LG.open_law(b, "H", LAW2, ["candA", "r4"])
    c = tmp_path / "law-X.jsonl"
    LG.open_law(c, "preH", LAW2, ["candA"])                  # (written without the cross-check, as damage)
    with pytest.raises(L.Refused, match="another v7 ledger"):
        LG.start(b, ["candA", "r4"], out="x", other_ledgers=[a, c])
    assert not LG.state(b)["starts"]


def test_h_one_line_lists_selected_and_r4(tmp_path):
    p = tmp_path / "law-H.jsonl"
    with pytest.raises(L.Refused, match="exactly"):
        LG.open_law(p, "H", LAW2, ["candA"])
    LG.open_law(p, "H", LAW2, ["candA", "r4"])
    with pytest.raises(L.Refused, match="together"):
        LG.start(p, ["candA"], out="x")
    LG.start(p, ["candA", "r4"], out="runs/H")
    with pytest.raises(L.Refused, match="together, once"):
        LG.start(p, ["candA", "r4"], out="runs/H")
    with pytest.raises(L.Refused, match="after an H START"):
        LG.close(p, "H_NOT_RUN")


def _cell(tmp_path, name, **doc):
    p = tmp_path / name / "cell.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc))
    return p.parent


def test_rerun_rules_from_prior_cell_on_disk(tmp_path, tsa):
    p = tmp_path / "law-preH.jsonl"
    LG.open_law(p, "preH", LAW, ["candA", "r4"])
    LG.start(p, ["candA"], out="x")
    dec, sha = H.owner_file(tmp_path / "dec" / "OWNER-DECISION-rerun.md",
                            f"RERUN candA once on law {LAW} after ERROR\n", tsa)
    err = _cell(tmp_path, "err", status="ERROR", terminal_passes=None)
    kw = dict(decision=dec, decision_sha256=sha, out="x2", cafile=tsa.cafile)
    for cell, match in ((_cell(tmp_path, "c", status="COMPLETE"), "rerun only"),
                        (_cell(tmp_path, "t", status="ERROR", terminal_passes=3), "rerun only"),
                        (_cell(tmp_path, "tc", status="INCOMPLETE", terminal_checks=[1]), "rerun only"),
                        (tmp_path / "missing", "no cell.json and no runner run_start")):
        with pytest.raises(L.Refused, match=match):
            LG.rerun(p, "candA", prior_dir=cell, **kw)
    with pytest.raises(L.Refused, match="owner file"):
        LG.rerun(p, "candA", prior_dir=err, **dict(kw, decision_sha256=H.h("x")))
    plain = tmp_path / "plain.md"                                       # E14: an unstamped decision never counts
    plain.write_text(f"RERUN candA once on law {LAW}\n")
    with pytest.raises(L.Refused, match="does not bind"):
        LG.rerun(p, "candA", prior_dir=err, **dict(kw, decision=plain, decision_sha256=L.sha256_file(plain)))
    gt = LG.owner_file(dec, sha, (), cafile=tsa.cafile)["gen_time_unix"]
    with pytest.raises(L.Refused, match="not strictly before"):         # stamped after the attempt it permits
        LG.rerun(p, "candA", prior_dir=err, now=gt, **kw)
    for k, (text, miss) in enumerate(((f"rerun candA on law {LAW}", "RERUN"),
                                      (f"RERUN candA on law {LAW[:40]}", LAW[:12]),
                                      (f"RERUN candAB on law {LAW}", "candA"))):
        d2, s2 = H.owner_file(tmp_path / f"d{k}" / "d2.md", text, tsa)
        with pytest.raises(L.Refused, match=f"does not name.*{miss}"):
            LG.rerun(p, "candA", prior_dir=err, **dict(kw, decision=d2, decision_sha256=s2, out="x"))
    with pytest.raises(L.Refused, match="never started"):
        LG.rerun(p, "r4", prior_dir=err, **kw)
    line = LG.rerun(p, "candA", prior_dir=_cell(tmp_path, "inc", status="INCOMPLETE"), **kw)
    assert line["decision_gen_time_unix"] == gt and line["decision_tsr_sha256"]
    with pytest.raises(L.Refused, match="already used"):
        LG.rerun(p, "candA", prior_dir=err, **dict(kw, out="x3"))


def test_rerun_after_start_without_cell_is_incomplete(tmp_path, tsa):
    """E16 (E12 rejected): a START whose runner wrote a run_start line but no cell.json is INCOMPLETE with no terminal
    number, rerunnable (v6 rerun_refusal); without the run_start line there is nothing to rerun from."""
    C = L.C
    p = tmp_path / "law-preH.jsonl"
    LG.open_law(p, "preH", LAW, ["candA", "r4"])
    LG.start(p, ["candA"], out="x")
    d = tmp_path / "runs" / "candA"
    runs = tmp_path / "holdout-preH-runs.jsonl"
    dec, sha = H.owner_file(tmp_path / "dec" / "R.md", f"RERUN candA on law {LAW}\n", tsa)
    with pytest.raises(L.Refused, match="no cell.json and no runner run_start"):
        LG.rerun(p, "candA", prior_dir=d, run_ledger=runs, decision=dec, decision_sha256=sha, out="y",
                 cafile=tsa.cafile)
    C.append_jsonl(runs, dict(event="run_start", out=os.path.relpath(d, L.O)))
    assert LG.prior_cell(d, runs) == ("INCOMPLETE", False)
    assert LG.rerun(p, "candA", prior_dir=d, run_ledger=runs, decision=dec, decision_sha256=sha, out="y",
                    cafile=tsa.cafile)["prior_status"] == "INCOMPLETE"


def test_ledger_tamper_refused(tmp_path):
    p = tmp_path / "law-preH.jsonl"
    LG.open_law(p, "preH", LAW, ["candA", "r4"])
    LG.start(p, ["candA"], out="x")
    rows = p.read_text().splitlines()
    p.write_text(rows[0].replace("candA", "candZ") + "\n" + rows[1] + "\n")     # deliberate damage
    with pytest.raises(L.Refused, match="chain broken"):
        LG.state(p)


DEC = dict(path="v7/owner/decisions/H-NOT-RUN.md", sha256="d" * 64, tsr_sha256="e" * 64, gen_time_unix=1)


def test_h_not_run_retires_records_law_and_blocks_draw(tmp_path):
    p = tmp_path / "law-H.jsonl"
    LG.require_drawable(p)
    with pytest.raises(L.Refused, match="decision snapshot"):              # E21: the decision is recorded
        LG.close(p, "H_NOT_RUN", law_sha256=LAW2, decision=dict(DEC, tsr_sha256=None))
    LG.close(p, "H_NOT_RUN", law_sha256=LAW2, decision=DEC)
    assert json.loads(p.read_text().splitlines()[-1])["decision"] == DEC
    assert LG.state(p)["law_sha256"] == LAW2 and LG.laws_in([p]) == {LAW2}
    assert json.loads(p.read_text().splitlines()[0])["law_sha256"] == LAW2
    with pytest.raises(L.Refused, match="H_NOT_RUN"):
        LG.require_drawable(p)
    with pytest.raises(L.Refused, match="opened once"):
        LG.open_law(p, "H", LAW2, ["a", "b"])
    q = tmp_path / "law-preH.jsonl"
    with pytest.raises(L.Refused, match="only H_NOT_RUN"):
        LG.close(q, "SELECTED")
    o = tmp_path / "law-H2.jsonl"
    LG.open_law(o, "H", LAW3, ["a", "b"])
    LG.close(o, "H_NOT_RUN", decision=DEC)
    assert json.loads(o.read_text().splitlines()[-1])["law_sha256"] == LAW3


# ---------------------------------------------------------------- H lock (control v)
@pytest.fixture
def hworld(tmp_path, tsa):
    v7 = tmp_path / "v7"
    _, fc, _ = H.world_r0_fc(v7, tsa)
    fl = H.write_floor_commit(v7, fc, tsa)
    sr, sel, _ = H.write_selection(v7, fc, fl, LAW, tsa)
    v61 = tmp_path / "v6.1" / "H1-RUN-LOCK.json"
    v61.parent.mkdir()
    v61.write_text("{}")
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    others = [tmp_path / "v6c", tmp_path / "v5c"]
    kw = dict(selected="candA", r4="r4", selection_json=sel, selection_receipt=sr, approval=appr,
              approval_sha256=sha, cafile=tsa.cafile, v61_lock=v61, v61_sha=L.sha256_file(v61), other_dirs=others)
    return tmp_path, kw


def test_control_v_h_lock_chain(hworld):
    tmp_path, kw = hworld
    lock_dir = tmp_path / "confirmation"
    doc = LG.acquire_h_lock(lock_dir, **kw)
    assert doc["recipes"] == ["candA", "r4"] and doc["chain"]["v61_h1_lock_sha256"] == kw["v61_sha"]
    with pytest.raises(L.Refused, match="v7 H lock exists"):
        LG.acquire_h_lock(lock_dir, **kw)


@pytest.mark.parametrize("damage,match", [
    ("extra_h1", "H1 lock exists"), ("v61_missing", "v6.1 H1 lock"), ("v61_changed", "v6.1 H1 lock"),
    ("approval_sha", "not sha256"), ("not_selected", "does not select"), ("approval_names", "does not name"),
    ("no_approve_token", "APPROVE H"), ("selection_json_changed", "not the selection bound"),
])
def test_control_v_refusals(hworld, tsa, damage, match):
    tmp_path, kw = hworld
    if damage == "extra_h1":
        kw["other_dirs"][0].mkdir()
        (kw["other_dirs"][0] / "H1-RUN-LOCK.json").write_text("{}")
    elif damage == "v61_missing":
        kw["v61_lock"].unlink()
    elif damage == "v61_changed":
        kw["v61_lock"].write_text("{ }")
    elif damage == "approval_sha":
        kw["approval_sha256"] = H.h("other")
    elif damage == "not_selected":
        kw["selected"] = "candB"
    elif damage in ("approval_names", "no_approve_token"):
        (tmp_path / "x").mkdir()
        text = ("APPROVE H once for candA (selection sha not named)." if damage == "approval_names"
                else f"Approve H for candA; selection.json {L.sha256_file(kw['selection_json'])}")
        p, sha = H.approval(tmp_path / "x", tsa, text)
        kw.update(approval=p, approval_sha256=sha)
    elif damage == "selection_json_changed":
        sel = json.loads(kw["selection_json"].read_text())
        kw["selection_json"].write_text(L.canonical(dict(sel, passers=["candA", "candB"])) + "\n")
    with pytest.raises(L.Refused, match=match):
        LG.acquire_h_lock(tmp_path / "confirmation", **kw)
    assert not (tmp_path / "confirmation" / "H-RUN-LOCK.json").exists()


def test_real_v61_lock_pinned():
    assert L.sha256_file(LG.V61_H1_LOCK) == LG.V61_H1_LOCK_SHA256


# ---------------------------------------------------------------- draw
def test_seed_rule_tags():
    a, b = D.seed_v7(H.h("r0"), "cd" * 32, "preH"), D.seed_v7(H.h("r0"), "cd" * 32, "H")
    assert a != b and len(a) == 32
    import hashlib
    assert a == hashlib.sha256(bytes.fromhex(H.h("r0")) + bytes.fromhex("cd" * 32) + b"v7-preH").digest()


def test_exclusions_extend():
    base = {"h1": ([1.0], [1.0])}
    pre = D.exclusion_refs("preH", base, ([2.0], [1.0]), H.mirror)
    assert sorted(pre) == ["h1", "pre2", "pre2_mirror"] and pre["pre2_mirror"] == ([-2.0], [1.0])
    hh = D.exclusion_refs("H", base, ([3.0], [1.0]), H.mirror, ([3.0], [1.0]))
    assert {"preh", "preh_mirror"} <= set(hh)
    with pytest.raises(L.Refused, match="pre-H law"):
        D.exclusion_refs("H", base, ([2.0], [1.0]), H.mirror)


def _floor_anchor(tmp_path, tsa, fail=(), **fc_kw):
    """World with R0, FC (attested), floor commit (stamped, attested); R*1 = r_star_for (ERRATA-v7 E13; 0 when the
    deadline is out of its window)."""
    v7 = tmp_path / "v7"
    r0, fc, _ = H.world_r0_fc(v7, tsa, **fc_kw)
    fl = H.write_floor_commit(v7, fc, tsa, fail=fail)
    try:
        r = CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0]
    except CM.Blocked:
        r = 0
    return v7, r0, fc, fl, r


class Beacon:
    def __init__(self, **kw):
        self.calls, self.fn = 0, H.fake_beacon(**kw)

    def __call__(self, r):
        self.calls += 1
        return self.fn(r)


def _common(v7, tsa):
    return dict(manifest=v7 / "declarations" / "manifest.json", attest_dir=H.attest_dir(v7),
                pre2_draw=v7.parent / D.PRE2_KEY, draw_fn=H.fake_draw(),
                base_refs_fn=lambda: {"h1": ([1.0], [1.0])}, mirror=H.mirror, law_refs_fn=H.fake_law_refs,
                bls=H.fake_bls, cafile=tsa.cafile)


def _draw(v7, r0, fc, fl, r, tsa, **kw):
    args = dict(root=v7 / "holdout" / "preH" / "draw", r_star=r, rule_receipt=r0, fc=fc, floor=fl,
                ledger=v7 / "logs" / "law-preH.jsonl", beacon_fn=Beacon(), **_common(v7, tsa))
    args.update(kw)
    return D.draw("preH", **args)


def _reverify(res, v7, r0, kind="preH", **kw):
    args = dict(kind=kind, r0doc=L.read_receipt(r0)[0], pre2_draw=v7.parent / D.PRE2_KEY,
                draw_fn=H.fake_draw(), base_refs_fn=lambda: {"h1": ([1.0], [1.0])}, mirror=H.mirror,
                law_refs_fn=H.fake_law_refs, bls=H.fake_bls)
    args.update(kw)
    return D.reverify_draw(res, **args)


def test_draw_once_blocked_paths_and_verify(tmp_path, tsa):
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    with pytest.raises(L.Refused, match="anchor round"):
        _draw(v7, r0, fc, fl, r + 1, tsa)
    res = _draw(v7, r0, fc, fl, r, tsa)
    r0_sha = L.read_receipt(r0)[1]
    assert res["status"] == "ACCEPTED" and res["exclusions"] == ["h1", "pre2", "pre2_mirror"]
    assert res["recipes"] == ["candA", "candB", CM.R4]
    assert res["gate"]["anchor_sha256"] == L.read_receipt(fc)[1]
    assert res["gate"]["floor_commit_sha256"] == L.read_receipt(fl)[1]
    assert res["inputs"]["pre2_draw"]["sha256"] == H.PRE2_SHA
    assert res["beacon"]["signature"] == H.SIG and res["beacon"]["previous_round"]["round"] == r - 1
    assert res["seed_sha256"] == D.seed_v7(r0_sha, H.RANDOMNESS, "preH").hex()
    assert D.verify_draw(res, kind="preH", r0_sha256=r0_sha, r_star=r) == []
    assert _reverify(res, v7, r0) == []
    for change, why in ((dict(seed_sha256=H.h("x")), "seed"), (dict(beacon=dict(round=r + 1, randomness="ab" * 32)),
                                                                "round"),
                        (dict(beacon=dict(round=r, randomness="ab" * 16)), "randomness"),
                        (dict(result=dict(status="ACCEPTED", law_sha256="LAW")), "hex law"),
                        (dict(exclusions=["h1"]), "PRE2")):
        assert any(why in x for x in D.verify_draw(dict(res, **change), kind="preH", r0_sha256=r0_sha, r_star=r))
    assert D.verify_draw(res, kind="preH", r0_sha256=r0_sha, r_star=r, spent=[res["result"]["law_sha256"]])
    with pytest.raises(L.Refused, match="no re-draw"):
        _draw(v7, r0, fc, fl, r, tsa)
    w = tmp_path / "fetch_fail"                    # E28 B: a beacon fetch failure is retryable; nothing written
    with pytest.raises(L.Transient, match="beacon fetch failed"):
        _draw(v7, r0, fc, fl, r, tsa, root=w, ledger=w / "l.jsonl", beacon_fn=H.fake_beacon(fail=True))
    assert not (w / "draw-result.json").exists()
    for kw, why in ((dict(draw_fn=H.fake_draw("NO_LAW")), "draw NO_LAW"),
                    (dict(beacon_fn=H.fake_beacon(round_offset=1)), "not R*"),
                    (dict(draw_fn=H.fake_draw(law=H.h("spent"))), "spent")):
        w = tmp_path / why.replace(" ", "_").replace("*", "")
        res = _draw(v7, r0, fc, fl, r, tsa, root=w, ledger=w / "l.jsonl", **kw)
        assert res["status"] == "BLOCKED" and why in res["reason"], res["reason"]
        assert json.loads((w / "draw-result.json").read_text())["status"] == "BLOCKED"


def test_reverify_detects_tampered_beacon_law_and_inputs(tmp_path, tsa):
    """Item 7: every holdout gate re-verifies the stored BLS material, recomputes the seed, re-executes the draw."""
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    res = _draw(v7, r0, fc, fl, r, tsa)
    assert _reverify(res, v7, r0) == []
    b = res["beacon"]
    cases = (
        (dict(res, beacon=dict(b, signature="44" * 48)), "sha256(signature)"),
        (dict(res, beacon=dict(b, previous_signature="55" * 48)), "previous_signature"),
        (dict(res, beacon={k: v for k, v in b.items() if k != "signature"}), "incomplete"),
        (dict(res, result=dict(res["result"], law_sha256=H.h("other"))), "re-executed draw"),
        (dict(res, exclusions_sha256=H.h("x")), "exclusion content"),
        (dict(res, seed_sha256=H.h("x")), "seed does not recompute"),
    )
    for doc, why in cases:
        assert any(why in x for x in _reverify(doc, v7, r0)), why
    assert any("re-executed" in x for x in _reverify(res, v7, r0, draw_fn=H.fake_draw(law=H.h("z"))))
    bls_bad = dict(b, signature="00" * 48, randomness=hashlib.sha256(bytes(48)).hexdigest())
    assert any("BLS" in x for x in _reverify(dict(res, beacon=bls_bad), v7, r0))
    assert any("no BLS" in x for x in _reverify(res, v7, r0, bls=None))
    (v7.parent / D.PRE2_KEY).write_text(H.PRE2_TEXT + " ")
    assert any("PRE2 draw result is not the file R0 binds" in x for x in _reverify(res, v7, r0))


def test_draw_verifies_beacon_before_accepting(tmp_path, tsa):
    """Fix pass 4 item 3: draw() checks randomness == sha256(signature), the previous-round link and BLS (through
    the ``bls`` argument) before ACCEPTED; any failure is BLOCKED (written)."""
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    for name, kw, why in (("bls", dict(beacon_fn=H.fake_beacon(sig="00" * 48)), "BLS"),
                          ("rnd", dict(beacon_fn=H.fake_beacon(randomness="ab" * 32)), "sha256(signature)"),
                          ("nobls", dict(bls=None), "no BLS")):
        w = tmp_path / name
        res = _draw(v7, r0, fc, fl, r, tsa, root=w, ledger=w / "l.jsonl", **kw)
        assert res["status"] == "BLOCKED" and why in res["reason"], res["reason"]
    real = H.fake_beacon()

    def unlinked(rr):
        d = real(rr)
        d["previous_round"]["signature"] = "66" * 48
        return d
    w = tmp_path / "prev"
    res = _draw(v7, r0, fc, fl, r, tsa, root=w, ledger=w / "l.jsonl", beacon_fn=unlinked)
    assert res["status"] == "BLOCKED" and "previous" in res["reason"]


def test_pre2_and_manifest_checked_before_the_beacon(tmp_path, tsa):
    """Item 7: the PRE2 law comes from the bound v6 PRE2 draw result; manifest + chain run before any fetch."""
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    b = Beacon()
    (v7.parent / D.PRE2_KEY).write_text(H.PRE2_TEXT + " ")
    with pytest.raises(L.Refused, match="PRE2 draw result is not the file R0 binds"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    H.pre2_file(v7)
    m = v7 / "declarations" / "manifest.json"
    doc = L.read_receipt(m)[0]
    m.unlink()
    L.sidecar(m).unlink()
    L.write_receipt(m, dict(doc, status="BLOCKED"))
    with pytest.raises(L.Refused, match="manifest is not OK"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    assert b.calls == 0 and not (v7 / "holdout").exists()


def test_floor_commit_after_deadline_is_blocked(tmp_path, tsa):
    """Items 4 / E13: an FC floor deadline outside (genTime(FC), + R0 cap] (here: already past) => BLOCKED (written),
    no beacon fetch."""
    import time
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa, floor_deadline_unix=int(time.time()) - 5)
    b = Beacon()
    res = _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    assert res["status"] == "BLOCKED" and "floor deadline" in res["reason"] and b.calls == 0
    with pytest.raises(L.Refused, match="no re-draw"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)


def test_reissued_floor_commit_or_missing_attestation_cannot_anchor(tmp_path, tsa):
    """Item 4 / E14: an anchor without its attestation file refuses while t(R*) is ahead (nothing written); a
    deleted/re-issued floor commit cannot re-anchor: its second attestation file makes the draw BLOCKED (written)."""
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    b = Beacon()
    att = next(H.attest_dir(v7).glob("ATTEST-FLOOR-COMMIT*.md"))
    hidden = tmp_path / att.name
    att.rename(hidden)
    with pytest.raises(L.Refused, match="FLOOR-COMMIT") as e:
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    assert not isinstance(e.value, CM.Blocked) and not (v7 / "holdout").exists()
    hidden.rename(att)
    for q in fl.parent.glob("FLOOR-COMMIT*"):
        q.unlink()
    fl2 = H.write_floor_commit(v7, fc, tsa, fail=[("candB", "api-line1d-proxy-exact")])   # re-issued + re-attested
    res = _draw(v7, r0, fc, fl2, r, tsa, beacon_fn=b)
    assert res["status"] == "BLOCKED" and "FLOOR-COMMIT" in res["reason"] and b.calls == 0


def test_draw_not_yet_refuses_and_writes_nothing(tmp_path, tsa):
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    with pytest.raises(L.Refused, match="not published yet"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=H.fake_beacon(not_yet=True))
    assert not (v7 / "holdout" / "preH").exists()
    with pytest.raises(RuntimeError, match="boom"):                         # not a BeaconError: no BLOCKED written

        def boom(r):
            raise RuntimeError("boom")
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=boom)
    assert not (v7 / "holdout" / "preH").exists()
    assert _draw(v7, r0, fc, fl, r, tsa)["status"] == "ACCEPTED"


def test_draw_gates_run_before_the_beacon(tmp_path, tsa, monkeypatch):
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    b = Beacon()
    real = CM.commitment_gate

    def late(fc_, name, sha, r_star, **k):
        if name == "candB":
            raise L.Refused("candB: commitment genTime is not strictly earlier (test)")
        return real(fc_, name, sha, r_star, **k)
    monkeypatch.setattr(CM, "commitment_gate", late)
    with pytest.raises(L.Refused, match="candB"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    assert b.calls == 0 and not (v7 / "holdout").exists()


def test_no_survivor_no_draw(tmp_path, tsa):
    fail = [("candA", "api-ring8-hold-exact"), ("candB", "api-line1d-proxy-exact")]
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa, fail=fail)
    assert L.read_receipt(fl)[0]["survivors"] == []
    b = Beacon()
    with pytest.raises(L.Refused, match="no floor survivor"):
        _draw(v7, r0, fc, fl, r, tsa, beacon_fn=b)
    assert b.calls == 0 and not (v7 / "holdout").exists()


def test_draw_refuses_after_h_not_run_or_observation(tmp_path, tsa):
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    led = v7 / "logs" / "law-preH.jsonl"
    LG.open_law(led, "preH", LAW, ["candA", "r4"])
    with pytest.raises(L.Refused, match="no re-draw"):
        _draw(v7, r0, fc, fl, r, tsa)
    assert not (v7 / "holdout" / "preH" / "draw" / "draw-result.json").exists()


def _h_world(tmp_path, tsa, preh=None):
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    pre = _draw(v7, r0, fc, fl, r, tsa)
    preh_draw = v7 / "holdout" / "preH" / "draw" / "draw-result.json"
    sr, sel, rec = H.write_selection(v7, fc, fl, pre["result"]["law_sha256"], tsa, preh=preh)
    r2 = CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0]          # E19: anchored on the floor commit
    kw = dict(root=v7 / "holdout" / "H" / "draw", r_star=r2, rule_receipt=r0, fc=fc, floor=fl, sel=sr,
              ledger=v7 / "logs" / "law-H.jsonl", preh_draw=preh_draw, other_ledgers=[v7 / "logs" / "law-preH.jsonl"],
              selection_json=sel, **_common(v7, tsa))
    return v7, r0, pre, sel, rec, r2, kw


def test_h_draw_needs_selected_receipt_and_approval_before_beacon(tmp_path, tsa):
    v7, r0, pre, sel, _, r2, kw = _h_world(tmp_path, tsa)
    preh_law = pre["result"]["law_sha256"]
    b = Beacon()
    kw["beacon_fn"] = b
    with pytest.raises(L.Refused, match="owner file"):
        D.draw("H", **kw)
    (tmp_path / "a1").mkdir()
    appr, sha = H.approval(tmp_path / "a1", tsa, f"Approve H for candA; {L.sha256_file(sel)}")
    with pytest.raises(L.Refused, match="APPROVE H"):
        D.draw("H", approval=appr, approval_sha256=sha, **kw)
    assert b.calls == 0 and not (v7 / "holdout" / "H").exists()
    (tmp_path / "a2").mkdir()
    appr, sha = H.approval(tmp_path / "a2", tsa, f"APPROVE H for candA; selection.json {L.sha256_file(sel)}")
    res = D.draw("H", approval=appr, approval_sha256=sha, **kw)
    assert res["status"] == "ACCEPTED" and b.calls == 1 and {"preh", "preh_mirror"} <= set(res["exclusions"])
    assert res["gate"]["anchor"] == "FLOOR-COMMIT.json"                    # E19: R*2 anchored like R*1
    assert res["gate"]["selection_receipt_sha256"] == L.read_receipt(kw["sel"])[1]
    assert D.verify_draw(res, kind="H", r0_sha256=L.read_receipt(r0)[1], r_star=r2, preh_law=preh_law) == []
    assert D.verify_draw(res, kind="H", r0_sha256=L.read_receipt(r0)[1], r_star=r2, preh_law=res["result"][
        "law_sha256"])
    assert _reverify(res, v7, r0, kind="H", preh_draw=kw["preh_draw"]) == []
    assert res["gate"]["approval"]["sha256"] == sha and set(res["gate"]["attestations"]) == {"SELECTION-RECEIPT"}


def test_h_draw_selection_attestation_missing_or_duplicate(tmp_path, tsa):
    """Kills 4g: the H gate needs exactly one stamped SELECTION-RECEIPT attestation: missing -> Refused (t(R*2)
    ahead, nothing written); duplicate -> BLOCKED (written); an approval after t(R*2) has passed -> BLOCKED."""
    v7, r0, pre, sel, _, r2, kw = _h_world(tmp_path, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H for candA; selection.json {L.sha256_file(sel)}")
    b = Beacon()
    kw.update(beacon_fn=b, approval=appr, approval_sha256=sha)
    att = next(H.attest_dir(v7).glob("ATTEST-SELECTION-RECEIPT*.md"))
    hidden = tmp_path / att.name
    att.rename(hidden)
    with pytest.raises(L.Refused, match="SELECTION-RECEIPT") as e:
        D.draw("H", **kw)
    assert not isinstance(e.value, CM.Blocked) and not (v7 / "holdout" / "H").exists()
    hidden.rename(att)
    late = dict(kw, root=tmp_path / "late", ledger=tmp_path / "late" / "l.jsonl", now=2 ** 40, approval=None)
    res = D.draw("H", **late)
    assert res["status"] == "BLOCKED" and "H approval" in res["reason"] and b.calls == 0
    H.attest(v7, "SELECTION-RECEIPT", kw["sel"], tsa)                     # a second file: duplicate
    res = D.draw("H", **kw)
    assert res["status"] == "BLOCKED" and "SELECTION-RECEIPT" in res["reason"] and b.calls == 0


def test_h_draw_approval_needs_margin_before_r_star2(tmp_path, tsa, monkeypatch):
    """E19 (h_appr_draw): the H approval token must be at least CM.MARGIN before t(R*2): inside the margin it is
    Refused before t(R*2) and BLOCKED (written, no beacon) after it; the selection attestation (earlier) still holds."""
    v7, r0, pre, sel, _, r2, kw = _h_world(tmp_path, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H for candA; selection.json {L.sha256_file(sel)}")
    gt = CM.owner_file(appr, sha, (), cafile=tsa.cafile)["gen_time_unix"]
    monkeypatch.setattr(CM, "MARGIN", L.B.round_time(r2) - gt + 1)          # approval inside, attestation outside
    b = Beacon()
    kw.update(beacon_fn=b, approval=appr, approval_sha256=sha)
    with pytest.raises(L.Refused, match="at least"):
        D.draw("H", now=0, **kw)
    assert not (v7 / "holdout" / "H" / "draw" / "draw-result.json").exists()
    res = D.draw("H", now=L.B.round_time(r2), **kw)
    assert res["status"] == "BLOCKED" and "H approval" in res["reason"] and b.calls == 0


def test_h_draw_refused_unless_selected(tmp_path, tsa):
    v7, r0, pre, sel, rec, r2, kw = _h_world(tmp_path, tsa, preh={"candA": "FAIL", "candB": "FAIL"})
    assert rec["selection"]["status"] == "PREH_FAIL"
    b = Beacon()
    with pytest.raises(L.Refused, match="no H draw"):
        D.draw("H", beacon_fn=b, **kw)
    assert b.calls == 0


def test_draw_result_kill_before_sidecar_completed(tmp_path, tsa):
    """E28 A: a draw-result published without its sidecar line (kill) is completed by the next draw call, which
    still refuses a re-draw."""
    v7, r0, fc, fl, r = _floor_anchor(tmp_path, tsa)
    _draw(v7, r0, fc, fl, r, tsa)
    out = v7 / "holdout" / "preH" / "draw" / "draw-result.json"
    sha = L.read_receipt(out)[1]
    L.sidecar(out).unlink()
    with pytest.raises(L.Refused, match="no re-draw"):
        _draw(v7, r0, fc, fl, r, tsa)
    assert L.read_receipt(out)[1] == sha

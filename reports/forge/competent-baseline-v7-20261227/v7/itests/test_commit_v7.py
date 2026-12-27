"""commit_v7: receipts, tokens (local TSA), R0/FC builders, floor commit and selection receipt recomputation,
controls (ii) and (iii) incl. the genTime == t(R*) and equal-genTime edges."""
import json

import pytest

import v7_layout as L
import commit_v7 as CM
import make_declarations_v7 as MD
import recipe_v7 as RV
import v7help as H

B = L.B
ADM = {"v6/lib/preh2_draw.py": H.h("adm")}


def _r0(**kw):
    args = dict(stream_contract=H.CONTRACT, exclusions={"preH": [1], "H": [1]}, admission_controls=[],
                admission_code_sha256=ADM, spent_laws=[], code_sha256={}, created="x",
                inputs_sha256={"in": H.h("in")}, environment=dict(H.ENV), draw_delays=dict(H.DELAYS),
                tsa_ca_sha256=H.h("ca"), checkout_commit="0" * 40, r4_pin=dict(name=CM.R4, recipe_dict_sha256=H.R4_SHA),
                floor_deadline_cap_seconds=H.CAP, attest_window_seconds=600, environment_files={"interpreter": H.h("py")})
    args.update(kw)
    return CM.build_rule_receipt(**args)


def test_r0_names_no_round_and_requires_contract_and_admission_code():
    doc = H.r0_doc()
    assert doc["rule_id"] == "v7-law-draw-v1" and doc["draw"]["delays_seconds"] == {"preH": 600, "H": 600}
    assert doc["inputs_sha256"] and doc["environment"]["torch"]
    assert doc["stream_contract"]["preH"] == dict(update_budget=1200, batch_size=128, seed=0)
    assert not CM._round_keys(doc)
    with pytest.raises(L.Refused, match="beacon round"):
        _r0(notes=[{"r_star": 5}])
    with pytest.raises(L.Refused, match="update_budget"):
        _r0(stream_contract={"a": dict(update_budget=0, batch_size=128, seed=0)})
    with pytest.raises(L.Refused, match="update_budget"):
        _r0(stream_contract={"a": dict(update_budget=10, seed=0)})                   # batch_size frozen too
    with pytest.raises(L.Refused, match="admission code"):
        _r0(admission_code_sha256={})
    with pytest.raises(L.Refused, match="allowlist"):
        _r0(post_r0_allowlist=["v7/harness/lib/x.py"])


@pytest.mark.parametrize("change,match", [
    (dict(inputs_sha256={}), "data inputs"),
    (dict(inputs_sha256={"x": "nothex"}), "data inputs"),
    (dict(environment=dict(H.ENV, scipy="")), "versions"),
    (dict(draw_delays={"preH": 600}), "D1"),
    (dict(draw_delays={"preH": 600, "H": 599}), "D1"),
    (dict(tsa_ca_sha256="x"), "TSA"),
    (dict(checkout_commit="abc"), "checkout commit"),
    (dict(r4_pin=dict(name="other", recipe_dict_sha256=H.R4_SHA)), "r4"),
    (dict(r4_pin=dict(name=CM.R4)), "r4"),
    (dict(floor_deadline_cap_seconds=0), "cap"),
    (dict(attest_window_seconds=599), "attestation window"),
    (dict(environment_files={}), "environment_files"),
])
def test_r0_binds_inputs_environment_and_delays(change, match):
    """Item 9 / E7: R0 refuses without data-input shas, pinned versions, or D1/D2 >= 600 s."""
    with pytest.raises(L.Refused, match=match):
        _r0(**change)


def test_receipt_sidecar_canonical_and_no_overwrite(tmp_path):
    p = tmp_path / "R.json"
    sha = L.write_receipt(p, {"schema": "s", "a": 1})
    assert L.read_receipt(p, "s")[1] == sha
    assert L.write_receipt(p, {"schema": "s", "a": 1}) == sha             # identical bytes: no-op
    with pytest.raises(L.Refused, match="different bytes"):
        L.write_receipt(p, {"schema": "s", "a": 2})
    p.write_text(p.read_text().replace("1", "2"))                         # deliberate damage
    with pytest.raises(L.Refused, match="does not bind"):
        L.read_receipt(p)


@pytest.mark.parametrize("change,match", [
    (dict(candidates=[H.cand("a"), H.cand("b"), H.cand("c")]), "field size"),
    (dict(candidates=[H.cand(CM.R4)]), "calibration reference"),
    (dict(arm_counts=dict(total=13, discarded=0)), "approved budget"),
    (dict(arm_counts=dict(total=1, discarded=0)), "approved budget"),
    (dict(entry_stop_rule=dict(text="x", sha256=H.h("y"), frozen_before_arm1=True)), "entry/stop"),
    (dict(entry_stop_rule=dict(text=H.STOP_RULE, sha256=L.sha256_bytes(H.STOP_RULE.encode()))), "frozen before"),
    (dict(candidates=[H.cand("a", delta={})]), "delta"),
    (dict(candidates=[H.cand("a", recipe_dict_sha256="git-date")]), "malformed"),
    (dict(candidates=[H.cand("a", commit="1" * 40)]), "not the FC checkout commit"),
    (dict(checkout=dict(commit="0" * 40)), "git dates"),
    (dict(floor_deadline_unix=None), "floor-commit deadline"),
    (dict(floor_deadline_unix=1.5), "floor-commit deadline"),
    (dict(entry_stop_rule=dict(text=H.STOP_RULE, sha256=L.sha256_bytes(H.STOP_RULE.encode()),
                               frozen_before_arm1=True)), "receipt_sha256"),
    (dict(scope=None), "scope"),
    (dict(scope=dict(base_commit="0" * 40, changed=[])), "scope"),
])
def test_fc_refusals(change, match):
    with pytest.raises(L.Refused, match=match):
        H.fc_doc(H.h("r0"), **change)


def test_fc_records_preference_order_arms_and_git_facts():
    doc = H.fc_doc(H.h("r0"), ("b", "a"))
    assert doc["preference_order"] == ["b", "a"] and doc["arm_counts"] == dict(total=6, discarded=4, reported="self-reported (not verifiable)")
    assert doc["checkout"]["note"] == "recorded, not trusted" and "committer_unix" in doc["checkout"]


def test_census_rule_fresh_process_on_checkout(tmp_path):
    """recipe_dict_sha256 = v6 census rule in a fresh process on the FC checkout; HEAD/dirty refusals."""
    repo, head = H.fake_repo(tmp_path / "repo")
    res = RV.resolve(repo, head, ["candA", CM.R4])
    assert res["recipes"]["candA"]["recipe_dict_sha256"] == L.json_sha256(H.recipe_of("candA"))
    assert res["recipes"][CM.R4]["recipe_core_sha256"] == H.core(CM.R4)
    assert res["git"]["commit"] == head and isinstance(res["git"]["committer_unix"], int)
    with pytest.raises(L.Refused, match="HEAD"):
        RV.resolve(repo, "1" * 40, ["candA"])
    (repo / "particlegan" / "recipes.json").write_text("{}")
    with pytest.raises(L.Refused, match="dirty"):
        RV.resolve(repo, head, ["candA"])


def test_timestamp_requires_injected_transport(tmp_path, tsa):
    p = tmp_path / "R.json"
    L.write_receipt(p, H.r0_doc())
    with pytest.raises(L.Refused, match="no TSA transport"):
        CM.timestamp(p, post=None)
    with pytest.raises(L.Refused, match="TSA"):
        CM.timestamp(p, post=tsa.failing, cafile=tsa.cafile)
    rec = H.stamp(p, tsa)
    assert CM.token_time(p, cafile=tsa.cafile) == rec["gen_time_unix"]
    again = CM.timestamp(p, post=None, cafile=tsa.cafile)              # E26: an existing verifying .tsr is re-bound
    assert again["recovered"] and again["gen_time_unix"] == rec["gen_time_unix"]


def test_timestamp_recovers_kill_between_tsr_and_sidecar(tmp_path, tsa, monkeypatch):
    """Fix pass 6 item 7: a kill after the .tsr write and before the sidecar bind is recoverable without network (the
    stamp driver); a .tsr that does not verify over the receipt is refused (one token per receipt)."""
    monkeypatch.setattr(MD, "LOG", L.JLog(tmp_path / "decl.log"))
    p, q = tmp_path / "R.json", tmp_path / "Q.json"
    L.write_receipt(p, H.r0_doc())
    L.write_receipt(q, {"schema": "s", "x": 2})
    rec = H.stamp(p, tsa)
    side = L.sidecar(p)
    side.write_text("".join(ln + "\n" for ln in side.read_text().splitlines() if not ln.endswith(".tsr")))
    with pytest.raises(L.Refused, match="does not bind"):
        CM.token_time(p, cafile=tsa.cafile)
    tok = MD.stamp(receipt=p, cafile=tsa.cafile)                       # no transport needed
    assert tok["recovered"] and CM.token_time(p, cafile=tsa.cafile) == rec["gen_time_unix"]
    H.stamp(q, tsa)
    L.write_receipt(tmp_path / "S.json", {"schema": "s", "x": 3})
    CM.tsr_path(tmp_path / "S.json").write_bytes(CM.tsr_path(q).read_bytes())    # a token over another receipt
    with pytest.raises(L.Refused, match="no TSA transport"):       # E28: an unbound foreign/torn token is set aside
        MD.stamp(receipt=tmp_path / "S.json", cafile=tsa.cafile)
    assert not CM.tsr_path(tmp_path / "S.json").exists() and list(tmp_path.glob(".S.tsr.unverified-*"))
    CM.tsr_path(tmp_path / "S.json").write_bytes(CM.tsr_path(q).read_bytes())    # bound and not verifying: refused
    L._sidecar_add(tmp_path / "S.json", L.sha256_file(CM.tsr_path(tmp_path / "S.json")), "S.tsr")
    with pytest.raises(L.Refused, match="does not verify"):
        MD.stamp(receipt=tmp_path / "S.json", cafile=tsa.cafile)
    L.write_receipt(tmp_path / "U.json", {"schema": "s", "x": 4})
    with pytest.raises(L.Refused, match="no TSA transport"):                   # unstamped, no transport: loud
        MD.stamp(receipt=tmp_path / "U.json", cafile=tsa.cafile)


def test_token_over_other_receipt_refused(tmp_path, tsa):
    a, b = tmp_path / "A.json", tmp_path / "B.json"
    L.write_receipt(a, {"schema": "s", "x": 1})
    L.write_receipt(b, {"schema": "s", "x": 2})
    H.stamp(a, tsa)
    (tmp_path / "B.tsr").write_bytes((tmp_path / "A.tsr").read_bytes())
    L._sidecar_add(b, L.sha256_file(tmp_path / "B.tsr"), "B.tsr")
    with pytest.raises(L.Refused, match="does not verify|B.tsr"):
        CM.token_time(b, cafile=tsa.cafile)


def test_anchor_round_is_first_round_600s_after():
    for t in (B.GENESIS + 12345, B.GENESIS + 30 * 1000, B.GENESIS + 30 * 1000 + 1):
        r = CM.anchor_round(t)
        assert B.round_time(r) >= t + 600 > B.round_time(r - 1)
    r = 5000
    assert CM.anchor_round(B.round_time(r) - 600) == r                    # genTime + 600 == t(R) exactly -> R


def _deadline(monkeypatch, t=None, delays=None):
    """Patch reads of FC (floor_deadline_unix) and R0 (draw delays) as the owner could have declared them."""
    real = L.read_receipt

    def rr(p, schema=None):
        doc, sha = real(p, schema)
        if schema == CM.SCHEMA_FC and t is not None:
            doc = dict(doc, floor_deadline_unix=t)
        if schema == CM.SCHEMA_R0 and delays:
            doc = dict(doc, draw=dict(doc["draw"], delays_seconds=delays))
        return doc, sha
    monkeypatch.setattr(CM.L, "read_receipt", rr)


def test_control_iii_draw_gate(tmp_path, tsa):
    """E13/E14: R*1 = first round with t >= max(genTime(FC) + D1, deadline + 600); a missing floor token or any other
    round refuses; attestations are stamped owner files (after the anchor, before t(R*)); R*2 from the selection
    receipt."""
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa)
    fl = H.write_floor_commit(v7, fc)
    kw = dict(r0=r0, fc=fc, floor=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="no token"):
        CM.draw_gate("preH", r_star=10, **kw)
    H.stamp(fl, tsa)
    H.attest(v7, "FLOOR-COMMIT", fl, tsa)
    fc_t = CM.token_time(fc, cafile=tsa.cafile)
    r = CM.first_round_at(max(fc_t + 600, fcdoc["floor_deadline_unix"] + 600))
    assert CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0] == r
    g = CM.draw_gate("preH", r_star=r, **kw)
    assert g["r_star"] == r and g["anchor_sha256"] == L.read_receipt(fc)[1]
    assert g["floor_commit_sha256"] == L.read_receipt(fl)[1] and g["delay_seconds"] == 600
    assert set(g["attestations"]) == {"FIELD-COMMIT", "FLOOR-COMMIT"}
    assert all(a["gen_time_unix"] < g["t_r_star"] for a in g["attestations"].values())
    for bad in (r - 1, r + 1):
        with pytest.raises(L.Refused, match="not the anchor round"):
            CM.draw_gate("preH", r_star=bad, **kw)
    with pytest.raises(L.Refused, match="schema|selection"):
        CM.draw_gate("H", r_star=r, r0=r0, fc=fc, floor=fl, sel=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile)
    # E19: R*2 is anchored like R*1: max(genTime(floor commit) + D2, floor-commit selection deadline + W)
    fl_t, dl = CM.token_time(fl, cafile=tsa.cafile), L.read_receipt(fl)[0]["selection_deadline_unix"]
    assert CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0] == CM.first_round_at(max(fl_t, dl) + 600)
    # E19 (item 8): a missing anchor receipt or token is a retryable Refused before t(R*) and BLOCKED once it passed
    r2 = CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0]
    hk = dict(r0=r0, fc=fc, floor=fl, sel=tmp_path / "no-selection.json", attest_dir=H.attest_dir(v7),
              cafile=tsa.cafile, r_star=r2)
    with pytest.raises(L.Refused, match="selection receipt") as e:
        CM.draw_gate("H", now=0, **hk)
    assert not isinstance(e.value, CM.Blocked)
    with pytest.raises(CM.Blocked, match="selection receipt"):
        CM.draw_gate("H", now=L.B.round_time(r2), **hk)
    with pytest.raises(CM.Blocked, match="floor commit"):
        CM.draw_gate("preH", now=L.B.round_time(r), **dict(kw, floor=tmp_path / "no-floor.json"), r_star=r)


def test_attestation_files_recorded_snapshot_and_late(tmp_path, tsa):
    """E14: a second (re-issued) attestation file is BLOCKED for a fresh gate, but an accepted draw's recorded
    snapshot still verifies (gates after R* check the snapshot, not the live directory); editing the recorded file
    breaks it; a missing attestation is Refused before t(R*) and Blocked at/after it; an attestation stamped at or
    after t(R*) never counts."""
    v7 = tmp_path / "v7"
    r0, fc, _ = H.world_r0_fc(v7, tsa)
    fl = H.write_floor_commit(v7, fc, tsa)
    r = CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0]
    kw = dict(r0=r0, fc=fc, floor=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile, r_star=r)
    g = CM.draw_gate("preH", **kw)
    assert CM.draw_gate("preH", recorded=g, **kw) == g
    dup, _ = H.attest(v7, "FLOOR-COMMIT", fl, tsa, text=f"ATTEST FLOOR-COMMIT {H.h('reissued')}\n")
    with pytest.raises(CM.Blocked, match="FLOOR-COMMIT"):
        CM.draw_gate("preH", **kw)
    assert CM.draw_gate("preH", recorded=g, **kw) == g                  # snapshot, not the live directory
    dup.unlink()
    att = H.attest_dir(v7) / g["attestations"]["FIELD-COMMIT"]["name"]
    text = att.read_text()
    att.write_text(text + "edited\n")
    with pytest.raises(L.Refused, match="FIELD-COMMIT|ATTEST-FIELD-COMMIT"):
        CM.draw_gate("preH", recorded=g, **kw)
    att.write_text(text)
    hidden = tmp_path / att.name
    att.rename(hidden)
    with pytest.raises(L.Refused, match="no owner attestation") as e:
        CM.draw_gate("preH", **kw)
    assert not isinstance(e.value, CM.Blocked)
    with pytest.raises(CM.Blocked, match="no owner attestation"):
        CM.draw_gate("preH", now=g["t_r_star"], **kw)
    hidden.rename(att)
    fl_sha = g["floor_commit_sha256"]
    one = H.attest_dir(v7) / g["attestations"]["FLOOR-COMMIT"]["name"]
    gt = g["attestations"]["FLOOR-COMMIT"]["gen_time_unix"]
    for tr in (gt, gt + CM.MARGIN - 1):                                     # E19: 60 s skew margin before t(R*)
        with pytest.raises(CM.Blocked, match="at least 60 s before"):
            CM._attestation(H.attest_dir(v7), "FLOOR-COMMIT", fl_sha, anchor_t=0, t_rstar=tr, rec=None, now=tr,
                            cafile=tsa.cafile, openssl=L.TSA.OPENSSL)
    assert CM._attestation(H.attest_dir(v7), "FLOOR-COMMIT", fl_sha, anchor_t=0, t_rstar=gt + CM.MARGIN, rec=None,
                           now=0, cafile=tsa.cafile, openssl=L.TSA.OPENSSL)
    with pytest.raises(L.Refused, match="not strictly after"):              # token not after its anchor
        CM._attestation(H.attest_dir(v7), "FLOOR-COMMIT", fl_sha, anchor_t=gt, t_rstar=gt + 10_000, rec=None, now=0,
                        cafile=tsa.cafile, openssl=L.TSA.OPENSSL)
    assert one.is_file()


def test_floor_deadline_cap_and_late_floor(tmp_path, tsa, monkeypatch):
    """E13: genTime(FC) < deadline <= genTime(FC) + R0 cap, else Blocked; a floor commit stamped after the deadline is
    Blocked; deadline + 600 dominates FC + D1 when later."""
    v7 = tmp_path / "v7"
    r0, fc, _ = H.world_r0_fc(v7, tsa)
    fl = H.write_floor_commit(v7, fc, tsa)
    fc_t, fl_t = CM.token_time(fc, cafile=tsa.cafile), CM.token_time(fl, cafile=tsa.cafile)
    for bad in (fc_t, fc_t + H.CAP + 1):
        _deadline(monkeypatch, bad)
        with pytest.raises(CM.Blocked, match="not within"):
            CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)
    _deadline(monkeypatch, fc_t + H.CAP)
    assert CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0] == CM.first_round_at(fc_t + H.CAP + 600)
    _deadline(monkeypatch, fl_t - 1)
    r = CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0]
    with pytest.raises(CM.Blocked, match="later than the FC floor deadline"):
        CM.draw_gate("preH", r_star=r, r0=r0, fc=fc, floor=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile)
    _deadline(monkeypatch, fl_t)                                             # token == deadline: on time
    r = CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0]
    assert CM.draw_gate("preH", r_star=r, r0=r0, fc=fc, floor=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile)


def test_r_star1_anchored_on_fc_not_floor_token(tmp_path, tsa, monkeypatch):
    """Kills mutant 4a: FC and floor tokens straddle a beacon period with D1 = 3600 s, so FC + D1 and floor + D1 name
    different rounds; R*1 is the FC one."""
    v7 = tmp_path / "v7"
    r0, fc, _ = H.world_r0_fc(v7, tsa)
    fl = H.write_floor_commit(v7, fc, tsa)
    fl_t = CM.token_time(fl, cafile=tsa.cafile)
    real = CM.token_time
    monkeypatch.setattr(CM, "token_time", lambda p, *, schema=None, **k: fl_t - 40 if schema == CM.SCHEMA_FC
                        else real(p, schema=schema, **k))
    _deadline(monkeypatch, fl_t, delays={"preH": 3600, "H": 600})
    want, wrong = CM.first_round_at(fl_t - 40 + 3600), CM.first_round_at(fl_t + 3600)
    assert want != wrong
    kw = dict(r0=r0, fc=fc, floor=fl, attest_dir=H.attest_dir(v7), cafile=tsa.cafile)
    assert CM.draw_gate("preH", r_star=want, **kw)["r_star"] == want
    with pytest.raises(L.Refused, match="not the anchor round"):
        CM.draw_gate("preH", r_star=wrong, **kw)


def test_control_ii_commitment_strictly_earlier(tmp_path, tsa):
    v7 = tmp_path / "v7"
    _, fc, doc = H.world_r0_fc(v7, tsa)
    sha_a = doc["candidates"][0]["recipe_dict_sha256"]
    gt = CM.token_time(fc, cafile=tsa.cafile)
    r_ok = CM.anchor_round(gt)
    assert CM.commitment_gate(fc, "candA", sha_a, r_ok, cafile=tsa.cafile) == gt
    assert CM.commitment_gate(fc, CM.R4, H.R4_SHA, r_ok, cafile=tsa.cafile) == gt
    r_same = (gt - B.GENESIS) // B.PERIOD + 1               # t(r_same) <= genTime: not strictly earlier
    assert B.round_time(r_same) <= gt
    with pytest.raises(L.Refused, match="not strictly earlier"):
        CM.commitment_gate(fc, "candA", sha_a, r_same, cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="not committed"):
        CM.commitment_gate(fc, "candA", H.h("tweaked"), r_ok, cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="not committed"):
        CM.commitment_gate(fc, "late_cand", H.h("late_cand"), r_ok, cafile=tsa.cafile)


def test_control_ii_gen_time_equal_to_t_r_star_refused(tmp_path, tsa, monkeypatch):
    """Edge (kills `<` -> `<=`): genTime == t(R*) is not strictly earlier; one second earlier is."""
    v7 = tmp_path / "v7"
    _, fc, doc = H.world_r0_fc(v7, tsa)
    r, sha_a = 7000, doc["candidates"][0]["recipe_dict_sha256"]
    monkeypatch.setattr(CM, "token_time", lambda *a, **k: B.round_time(r))
    with pytest.raises(L.Refused, match="not strictly earlier"):
        CM.commitment_gate(fc, "candA", sha_a, r, cafile=tsa.cafile)
    monkeypatch.setattr(CM, "token_time", lambda *a, **k: B.round_time(r) - 1)
    assert CM.commitment_gate(fc, "candA", sha_a, r, cafile=tsa.cafile) == B.round_time(r) - 1


def test_chain_equal_gen_time_refused(tmp_path, tsa, monkeypatch):
    """Edge (kills `>` -> `>=`): FC with the same genTime as R0 is not later."""
    v7 = tmp_path / "v7"
    r0, fc, _ = H.world_r0_fc(v7, tsa)
    assert CM.chain_problems(r0, fc, cafile=tsa.cafile) == []
    monkeypatch.setattr(CM, "token_time", lambda *a, **k: 1_800_000_000)
    assert any("not later" in p for p in CM.chain_problems(r0, fc, cafile=tsa.cafile))


def test_chain_r0_fc_floor_selection(tmp_path, tsa):
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa)
    assert CM.chain_problems(r0, fc, cafile=tsa.cafile) == []
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    doc = H.write_floor_commit(v7, fc)
    good = json.loads(doc.read_text())
    bad = dict(good, field_commit_sha256=H.h("other"))
    fl.unlink()
    L.sidecar(fl).unlink()
    L.write_receipt(fl, bad)
    H.stamp(fl, tsa)
    assert any("does not bind" in p for p in CM.chain_problems(r0, fc, fl, cafile=tsa.cafile))


def test_fc_before_r0_token_refused(tmp_path, tsa):
    """FC timestamped before R0 (or R0 without a token) breaks the chain."""
    r0 = tmp_path / "RULE-RECEIPT.json"
    sha = L.write_receipt(r0, H.r0_doc())
    fc = tmp_path / "FIELD-COMMIT.json"
    L.write_receipt(fc, H.fc_doc(sha))
    H.stamp(fc, tsa)
    assert any("no token" in p for p in CM.chain_problems(r0, fc, cafile=tsa.cafile))
    H.stamp(r0, tsa)
    assert any("not later" in p for p in CM.chain_problems(r0, fc, cafile=tsa.cafile))


# ---------------------------------------------------------------- floor commit / selection receipt recomputation
def _fc(tmp_path):
    fc = tmp_path / "FIELD-COMMIT.json"
    doc = H.fc_doc(H.h("r0"))
    return fc, doc, L.write_receipt(fc, doc)


def test_floor_commit_recomputed_from_records(tmp_path):
    fc, doc, sha = _fc(tmp_path)
    recp = tmp_path / "floor-records.json"
    rec = H.floor_records(recp, doc, sha, fail=[("candA", "api-ring8-hold-exact")])
    assert CM.floor_outcome(doc, rec) == (["candB"], {"candA": "DEV_FLOOR_FAIL"})
    kw = dict(fc_doc=doc, field_commit_sha256=sha, floor_records=recp, created="x", selection_deadline_unix=2 ** 31)
    assert CM.build_floor_commit(survivors=["candB"], dropped={"candA": "DEV_FLOOR_FAIL"}, **kw)["survivors"] == ["candB"]
    for s, d in ((["candA", "candB"], {}), (["candB"], {}), ([], {"candA": "DEV_FLOOR_FAIL"})):
        with pytest.raises(L.Refused, match="recomputed"):
            CM.build_floor_commit(survivors=s, dropped=d, **kw)
    rec2 = H.floor_records(tmp_path / "r2.json", doc, sha)
    assert CM.floor_outcome(doc, rec2)[0] == ["candA", "candB"]          # FC order
    with pytest.raises(L.Refused, match="recomputed"):
        CM.build_floor_commit(survivors=["candB", "candA"], dropped={}, **dict(kw, floor_records=tmp_path / "r2.json"))
    with pytest.raises(L.Refused, match="do not bind"):
        CM.build_floor_commit(survivors=["candB"], dropped={}, **dict(kw, field_commit_sha256=H.h("x")))


def test_selection_receipt_recomputed_and_keeps_no_margin(tmp_path):
    fc, doc, sha = _fc(tmp_path)
    recp = tmp_path / "records.json"
    rec = H.floor_records(recp, doc, sha, preh={"candA": "FAIL", "candB": "PASS"})
    kw = dict(fc_doc=doc, field_commit_sha256=sha, floor_commit_sha256=H.h("fl"), preh_law_sha256=H.h("law"),
              records=recp, created="x", h_run_deadline_unix=2 ** 31)
    out = CM.build_selection_receipt(**kw)
    assert out["selection"]["status"] == "SELECTED_PRE_H" and out["selection"]["selected"] == "candB"
    assert out["selection_digest"] == L.json_sha256(rec["selection"])
    assert not any(k in json.dumps(out) for k in ("max_exceedance", "one_minus_e", "v1_second"))
    rec["selection"]["selected"] = "candA"                                 # records' selection tampered
    H.write_json(recp, rec)
    with pytest.raises(L.Refused, match="differs from rank_v7.select"):
        CM.build_selection_receipt(**kw)


@pytest.mark.parametrize("win,d2,late", [(3600, 7200, 50000), (3600, 600, 0), (3600, 600, 50000)])
def test_r_star_formulas_with_declared_window(monkeypatch, win, d2, late):
    """Item 9: R*1 and R*2 use the R0-declared W and D (no hard-coded 600) and the max of both terms: a late floor
    commit token makes genTime(floor) + D2 dominate; otherwise selection_deadline + W dominates."""
    t0 = 2_000_000_000
    r0 = dict(draw=dict(delays_seconds={"preH": 900, "H": d2}, attest_window_seconds=win, floor_deadline_cap_seconds=H.CAP))
    fc = dict(floor_deadline_unix=t0 + 5000)
    docs = {"r0": r0, "fc": fc}
    times = {"fc": t0}
    t1 = B.round_time(CM.first_round_at(max(t0 + 900, t0 + 5000 + win)))
    assert t1 >= t0 + 5000 + win and t1 < t0 + 5000 + win + B.PERIOD
    docs["fl"] = dict(selection_deadline_unix=t1 + 1000)
    times["fl"] = t1 + late
    monkeypatch.setattr(L, "read_receipt", lambda p, schema=None: (docs[p], H.h(p)))
    monkeypatch.setattr(CM, "token_time", lambda p, **k: times[p])
    assert CM.r_star_for("preH", r0="r0", fc="fc")[0] == CM.first_round_at(t0 + 5000 + win)
    r2 = CM.r_star_for("H", r0="r0", fc="fc", floor="fl")[0]
    assert r2 == CM.first_round_at(max(t1 + late + d2, t1 + 1000 + win))
    assert (B.round_time(r2) >= t1 + late + d2) and B.round_time(r2) >= t1 + 1000 + win

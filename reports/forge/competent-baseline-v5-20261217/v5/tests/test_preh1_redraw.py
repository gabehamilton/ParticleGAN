"""preh1_redraw (critique I2): imports the r1 rule unchanged, derives seed2 from a post-declaration element, refuses
every precondition breach, rejects an r1-like law (review fix: r1 and its mirror are look-alike references), and
records a renamed r2 law. Record tests use a SYNTHETIC seed1 and a SYNTHETIC stand-in r1 law (never the owner seed)."""
import hashlib

import pytest

import common
import preh1_draw as D
import preh1_redraw as RD
import synhelp as S

SEED1 = hashlib.sha256(b"synthetic-preh1-redraw-seed").digest()


def test_rule_file_unchanged_and_seed2():
    assert common.sha256_file(D.__file__) == "aac8648f216cff2c51bebb1becd12e7874171d26290c6af83a6e9619c042264d"
    a, b = RD.seed2(SEED1, b"word"), RD.seed2(SEED1, b"word")
    assert a == b != RD.seed2(SEED1, b"other") and len(a) == 32
    with pytest.raises(SystemExit):
        RD.seed2(SEED1, b"  ")


def _syn_r1():
    law, spec, _ = S.syn()
    return (law.components, law.masses), spec


def test_r2_references_reject_an_r1_like_law(tmp_path):
    ref, spec = _syn_r1()
    refs = RD.references(ref)
    assert set(refs) == set(D.references()) | {"r1", "r1_mirror"}
    assert D.evaluate(spec, D.references())[0] == []                  # accepted by the r1 rule's references ...
    reasons, values = D.evaluate(spec, refs)                           # ... rejected once r1 is a reference
    assert "distinct" in reasons and values["ks"]["r1"] == 0.0
    result = S.write_json(tmp_path / "draw-result.json", dict(result=dict(spec=spec)))
    r1 = dict(draw_result=dict(path=str(result), sha256=common.sha256_file(result)))
    got = RD.r1_reference(r1)
    assert (tuple(got[0]), tuple(got[1])) == (tuple(ref[0]), tuple(ref[1]))
    with pytest.raises(SystemExit):
        RD.r1_reference(dict(draw_result=dict(path=str(result), sha256="0" * 64)))


def test_record_renames_the_r2_law():
    r1 = dict(card=dict(state="NOT_ADMITTED"))
    ref, _ = _syn_r1()
    rec = RD.record(SEED1, b"beacon-123", "2027-01-02T00:00:00Z", r1, r1_ref=ref)
    assert rec["identity"] == "api-line1d-preh1-exact-r2" and rec["r1"] == r1 and rec["rule"] == RD.RULE_ID
    assert {"r1", "r1_mirror"} <= set(rec["references"])
    assert rec["result_sha256"] == D.json_sha256(D.draw(RD.seed2(SEED1, b"beacon-123"), refs=RD.references(ref)))
    if rec["result"]["status"] == "ACCEPTED":
        assert rec["law_r2"]["law"]["name"] == RD.R2_ID
        assert rec["law_r2"]["law_sha256"] != rec["result"]["law_sha256"]       # renamed object, same parameters


def _r1(tmp_path, admitted):
    card, _, _ = S.admitted_syn_card()
    if not admitted:
        card["thresholds"]["admitted"] = False
        card["admission"]["admitted"] = False
    d = tmp_path / "preh1"
    sb = S.write_json(d / "step-B" / "card.json", dict(card, thresholds=None))
    b_sha = S.bind(d / "step-B", [sb], step="B", declared_utc="2026-12-17T06:00:00Z")
    cp = S.write_json(d / f"{common.ID_PREH1}.json", card)
    S.bind(d, [cp], step="C", step_b_manifest_sha256=b_sha, frozen_utc="2026-12-18T00:00:00Z")
    dec = tmp_path / "decision.md"
    dec.write_text("owner: re-draw allowed\n")
    return d, dec, common.sha256_file(dec)


def test_preconditions(tmp_path):
    d, dec, sha = _r1(tmp_path / "ok", admitted=False)
    r1 = RD.preconditions(decision=dec, decision_sha256=sha, element_utc="2026-12-19T00:00:00Z", preh1_dir=d,
                          result=tmp_path / "none.json")
    assert r1["card"]["state"] == "NOT_ADMITTED" and r1["decision"]["sha256"] == sha
    bad = [dict(element_utc="2026-12-17T12:00:00Z"), dict(element_utc="2026-12-19T00:00:00"),
           dict(decision_sha256="0" * 64), dict(result=dec)]
    for b in bad:
        kw = dict(decision=dec, decision_sha256=sha, element_utc="2026-12-19T00:00:00Z", preh1_dir=d,
                  result=tmp_path / "none.json")
        kw.update(b)
        with pytest.raises(SystemExit):
            RD.preconditions(**kw)
    d2, dec2, sha2 = _r1(tmp_path / "adm", admitted=True)
    with pytest.raises(SystemExit, match="NOT_ADMITTED"):
        RD.preconditions(decision=dec2, decision_sha256=sha2, element_utc="2026-12-19T00:00:00Z", preh1_dir=d2,
                         result=tmp_path / "none.json")
    with pytest.raises(SystemExit):
        RD.preconditions(decision=dec, decision_sha256=sha, element_utc="2026-12-19T00:00:00Z",
                         preh1_dir=tmp_path / "missing", result=tmp_path / "none.json")

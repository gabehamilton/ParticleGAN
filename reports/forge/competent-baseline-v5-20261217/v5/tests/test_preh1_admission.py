"""admit_preh1 on SYNTHETIC laws: derivation, controls 1-9, both power controls (I4), the attainability path, the
NOT_ADMITTED paths and the freeze guards. The real admission (P3) is run by the main session only."""
import copy

import numpy as np
import pytest

import admit_preh1 as A
import common
import gap_v3
import preh1_law
import synhelp as S


def _admit(card=None, **kw):
    law, _, _ = S.syn()
    kw.setdefault("fresh_process", False)
    return A.admit(card or S.syn_card(), law, preh1_law.synthetic_scorer(law), S.fixture_class(law), **kw)


def test_admit_syn_controls_power_and_short_attainability():
    der, adm, refs, metrics, fitted = _admit(capacity_steps=200)
    assert der["admitted"] and set(refs) == {"witness", *S.syn()[2]["defects"]}
    ctrl = adm["semantic_controls"]
    assert ctrl["all_pass"] and "10_fresh_process" not in ctrl
    assert ctrl["power_i_rank_block_fails_joint_gate"] and ctrl["7_wrong_law_fails_joint_gate"]
    summ = adm["derivation_summary"]
    rb = ctrl["detail"]["rank_block"]
    assert rb["required_gate"] == "mix_ks<=" and rb["fired"]["mix_ks<="] and "mix_ks<=" in rb["failed"]
    assert set(rb["fired"]) == set(summ)
    assert adm["power"]["mix_ks_bound_ok"] and adm["power"]["mix_ks_tau"] <= preh1_law.V4_MISS_MIX_KS
    assert set(summ) == {f"{m}{op}" for m, (op, _) in preh1_law.GATES.items()}
    for key in ("comp_w1<=", "comp_ks<=", "mix_ks<="):
        assert summ[key]["tau_over_L"] >= 1 and summ[key]["U_over_tau"] > 1
    cap = adm["attainability_control"]                                   # 200 steps: a test fit, not the declared one
    assert cap["declared_steps"] is False and fitted.shape == (256, 1)
    assert adm["admitted"] == cap["passed"] and adm["label"] == (None if cap["passed"] else "NOT_ADMITTED")
    frozen = A.freeze(S.syn_card(), der, gap_v3._jsonable(adm), "0" * 64, "0" * 64, S.FAKE_UTC)
    assert gap_v3.card_state(frozen)[0] == ("ADMITTED" if adm["admitted"] else "NOT_ADMITTED")


@pytest.mark.slow
def test_declared_20000_step_attainability_on_syn():
    der, adm, _, _, _ = _admit()
    assert adm["attainability_control"]["declared_steps"] is True
    assert adm["admitted"], adm["failures"]


def test_not_admitted_when_a_defect_passes_its_gate():
    card = S.syn_card()
    law, _, _ = S.syn()
    card["defects"]["tv0.10"] = {"constructor": "tables.line3_tv", "params": {"masses": list(law.masses)}}
    der, adm, _, _, _ = _admit(card, attainability=False)
    assert not der["admitted"] and not adm["admitted"] and adm["label"] == "NOT_ADMITTED"
    frozen = A.freeze(card, der, gap_v3._jsonable(adm), "0" * 64, "0" * 64, S.FAKE_UTC)
    assert gap_v3.card_state(frozen)[0] == "NOT_ADMITTED"


def test_power_bound_makes_not_admitted(monkeypatch):
    monkeypatch.setattr(preh1_law, "V4_MISS_MIX_KS", 1e-6)
    _, adm, _, _, _ = _admit(attainability=False)
    assert not adm["admitted"] and any(f.startswith("power (ii)") for f in adm["failures"])


def test_power_rank_block_must_fail(monkeypatch):
    """If the rank block were invisible to the gates (here: replaced by the witness itself), admission fails."""
    law, _, _ = S.syn()
    monkeypatch.setattr(preh1_law, "rank_block", lambda law_, rows: preh1_law.build(preh1_law.WITNESS, law_))
    _, adm, _, _, _ = _admit(attainability=False)
    assert adm["semantic_controls"]["power_i_rank_block_fails_joint_gate"] is False and not adm["admitted"]


def test_power_rank_block_must_fail_through_mix_ks():
    """Review fix: a rank block caught only by comp_ks (here a mix_ks-blind scorer reports the witness's mix_ks for the
    rank-block table) does not satisfy power (i): NOT_ADMITTED, with the gates that fired recorded."""
    law, _, _ = S.syn()
    scorer = preh1_law.synthetic_scorer(law)
    _, rb_sha = A.as_table(preh1_law.rank_block(law, common.ROWS))
    W, w_sha = A.as_table(preh1_law.build(preh1_law.WITNESS, law))
    mix_w = scorer(common.ID_PREH1, W, w_sha)["mix_ks"]

    def blind(identity, table, sha):
        m = dict(scorer(identity, table, sha))
        return dict(m, mix_ks=mix_w) if sha == rb_sha else m
    _, adm, _, _, _ = A.admit(S.syn_card(), law, blind, S.fixture_class(law), attainability=False,
                              fresh_process=False)
    rb = adm["semantic_controls"]["detail"]["rank_block"]
    assert rb["failed"] and "comp_ks<=" in rb["failed"] and not rb["fired"]["mix_ks<="]
    assert adm["semantic_controls"]["power_i_rank_block_fails_joint_gate"] is False and not adm["admitted"]


def test_edge_margin_flags_a_row_on_an_edge():
    law, _, _ = S.syn()
    T = np.ascontiguousarray(preh1_law.build(preh1_law.WITNESS, law).astype(common.TABLE_DTYPE))
    E = T.copy()
    E[0, 0] = np.float32(law.boundaries[0])
    _, close = A.edge_margins({"witness": (T, ""), "edge": (E, "")}, law)
    assert close == ["edge"]


def test_damage_control_flips_on_syn():
    card, _, _ = S.admitted_syn_card()
    law, _, _ = S.syn()
    T = np.ascontiguousarray(preh1_law.build(preh1_law.WITNESS, law).astype(common.TABLE_DTYPE))
    d = A.damage_control(card, (T, common.table_sha256(T)), preh1_law.synthetic_scorer(law), preh1_law.damage_x(law))
    assert d["passed"] and d["flipping_k"] >= 1 and d["x"] < law.cores[0][0]


def test_freeze_and_step_b_guards(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "PREH1", tmp_path)
    (tmp_path / f"{common.ID_PREH1}.json").write_text("{}")
    with pytest.raises(SystemExit, match="frozen"):
        A.main()
    with pytest.raises(SystemExit, match="not bound"):
        A.verify_step_b(tmp_path / "step-B")
    card = S.syn_card()
    path = S.write_json(tmp_path / "sb" / f"{common.ID_PREH1}.json", card)
    S.bind(tmp_path / "sb", [path], step="B", build=dict(commit="f" * 40), bound_code={})
    with pytest.raises(SystemExit, match="declared"):
        A.verify_step_b(tmp_path / "sb")
    path.write_text(path.read_text() + " ")
    with pytest.raises(SystemExit, match="binding broken"):
        A.verify_step_b(tmp_path / "sb")


def test_fresh_process_import_control_without_scoring():
    r = A.fresh_process_control(score=False)
    assert r["passed"], r
    assert r["after"]["h1"] == A.H1_LAW_SHA256 and r["after"]["ids"] == A.H1_EXACT_IDS and "scorer_equal" not in r


def test_admission_is_deterministic_on_syn():
    a = _admit(attainability=False)[0]
    b = _admit(card=copy.deepcopy(S.syn_card()), attainability=False)[0]
    assert common.json_sha256(gap_v3._jsonable(a)) == common.json_sha256(gap_v3._jsonable(b))

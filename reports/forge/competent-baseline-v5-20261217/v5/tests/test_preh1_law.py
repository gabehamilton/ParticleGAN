"""preh1_law: declared literals equal the draw, the provenance guard, call-time law binding (I7) and the rank-block
power control (I4). Every metric is computed on SYNTHETIC laws; the declared law only meets guards that refuse first."""
import json

import numpy as np
import pytest

import common
import exact_eval
import line3_law
import preh1_draw as D
import preh1_law as L
import synhelp as S

DRAW = json.loads((common.PREH1_DIR / "draw" / "draw-result.json").read_text())


def table(law):
    T = np.ascontiguousarray(L.build(L.WITNESS, law).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def test_declared_and_catalog_equal_the_draw():
    res = DRAW["result"]
    assert DRAW["result_sha256"] == L.DRAW_RESULT_SHA256
    assert L.DECLARED.sha256() == res["law_sha256"] == L.DRAW_LAW_SHA256
    assert L.DECLARED.to_dict() == D.law_of(res["spec"]).to_dict()
    d = res["derived"]
    assert (d["witness"], d["defects"], d["catch_map"]) == (L.WITNESS, L.DEFECTS, L.CATCH)
    assert d["damage_x"] == L.DAMAGE_X == L.damage_x() and d["comp_ks_eps_g"] == L.COMP_KS_EPS_G
    assert L.DECLARED.alloc == (90, 51, 115) and L.narrowest() == 2
    assert L.formula() == res["formula"]


def test_guard_refuses_before_evaluating():
    T = np.zeros((256, 1), dtype=np.float32)
    sha = common.table_sha256(T)
    bad = [({"source": "oracle_closed_form"}, sha, common.ID_PREH1), (T.tolist(), sha, common.ID_PREH1),
           (T, sha, common.ID_H1), (T, sha, common.ID_PROXY), (np.zeros((255, 1), np.float32), sha, common.ID_PREH1),
           (T.astype(np.int32), sha, common.ID_PREH1), (np.full((256, 1), 0.1, np.float64), sha, common.ID_PREH1),
           (T, "0" * 64, common.ID_PREH1)]
    for tbl, s, ident in bad:
        with pytest.raises(ValueError):
            L.score_table(ident, tbl, s)
    with pytest.raises(ValueError):
        exact_eval.score_table(common.ID_PREH1, T, sha)     # forbidden fallback, the other way
    with pytest.raises(ValueError):
        L.synthetic_scorer(L.DECLARED)


def test_synthetic_scoring_row_order_nan_and_labels():
    law, _, _ = S.syn()
    score = L.synthetic_scorer(law)
    T, sha = table(law)
    m = score(common.ID_PREH1, T, sha)
    assert m["valid"] is True and m["guard"] == L.GUARD_VERSION + "-synthetic" and m["law_sha256"] == law.sha256()
    Tp = np.ascontiguousarray(T[np.random.default_rng(1).permutation(256)])
    mp = score(common.ID_PREH1, Tp, common.table_sha256(Tp))
    assert all(m[k] == mp[k] for k in L.GATES)
    bad = T.copy()
    bad[3, 0] = np.nan
    assert score(common.ID_PREH1, bad, common.table_sha256(bad))["valid"] is not True


def test_score_table_reads_the_law_at_call_time(monkeypatch):
    """Critique I7: no definition-time default. Rebinding preh1_law.DECLARED (to SYN) changes what score_table uses."""
    law, _, _ = S.syn()
    T, sha = table(law)
    monkeypatch.setattr(L, "DECLARED", law)
    m = L.score_table(common.ID_PREH1, T, sha)
    assert m["law_sha256"] == law.sha256() and m["guard"] == L.GUARD_VERSION
    assert line3_law.DECLARED.sha256() == "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4"


def test_rank_block_power_control_on_syn():
    law, _, _ = S.syn()
    W = L.build(L.WITNESS, law)
    R = L.rank_block(law, 256)
    k, a = L.narrowest(law), law.alloc
    changed = np.flatnonzero(R[:, 0] != W[:, 0])
    base = sum(a[:k])
    assert list(changed) == list(range(base + 18, base + 29))
    assert (law.cell_index(R[:, 0]) == law.cell_index(W[:, 0])).all() and law.in_core(R[:, 0]).all()
    score = L.synthetic_scorer(law)
    mw = score(common.ID_PREH1, *table(law))
    Rt = np.ascontiguousarray(R.astype(common.TABLE_DTYPE))
    mr = score(common.ID_PREH1, Rt, common.table_sha256(Rt))
    assert mr["mass_tv"] == mw["mass_tv"] and mr["outlier_mass"] == mw["outlier_mass"]
    assert mr["mix_ks"] > mw["mix_ks"] + 5 / 256 and mr["comp_ks"] > mw["comp_ks"]
    with pytest.raises(ValueError):
        L.rank_block(law, 256, start=a[k] - 5)


def test_core_fraction_control():
    law, _, _ = S.syn()
    import torch
    x = line3_law.sample_line3(4096, torch.Generator().manual_seed(0), law=law).numpy()
    h1 = line3_law.sample_line3(4096, torch.Generator().manual_seed(0)).numpy()
    assert L.binomial_ok(L.core_fractions(x, law), law.masses, 4096)
    assert not L.binomial_ok(L.core_fractions(h1, law), law.masses, 4096)

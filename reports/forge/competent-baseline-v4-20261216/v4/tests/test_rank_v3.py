"""Tests for lib/rank_v3.py (D2 exceedance, D4 verdicts, ruling 3; SPEC-A 5.2). Synthetic cards, metrics and draws
only (synthetic laws differ from every declared law)."""
import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.dont_write_bytecode = True                       # never write bytecode into the read-only master tree
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import common  # noqa: E402
import gap_v3 as G  # noqa: E402
import rank_v3 as R  # noqa: E402
import score_cells as S  # noqa: E402

INF = math.inf


def gate(metric, op, cls, badness="x"):
    return {"metric": metric, "op": op, "class": cls, "badness": badness, "catches": ["d"]}


def atoms_card():
    gates = [gate("hq", ">=", "mass", "1-x"), gate("tv", "<=", "mass"), gate("ks", "<=", "scale"),
             gate("eig", ">=", "scale")]
    th = {"hq>=": dict(tau=.1, zero=0.0), "tv<=": dict(tau=.05, zero=0.0), "ks<=": dict(tau=.04, zero=1 / 64),
          "eig>=": dict(tau=.5, zero=.9)}
    return {"id": "synthetic-atoms", "cohort": "atoms", "gates": gates, "structural": [["modes", "==", 3]],
            "structural_catches": {"modes==": ["d"]},
            "validity": ["rows==256", "sum_w==1", "finite"], "thresholds": {"gates": th, "admitted": True}}


def good_metrics(**kw):
    m = dict(valid=True, rows=256, sum_w=1.0, modes=3, hq=.97, tv=.01, ks=.02, eig=.8)
    m.update(kw)
    return m


SYN_SPEC = {"means": [[-1.0]], "covariances": [[[0.09]]]}       # synthetic law, not the declared N(2, .5^2)


def cont_card(B=200):
    gates = [gate("mean_error_sigma", "<=", "scale"), gate("std_ratio", ">=", "scale"),
             gate("std_ratio", "<=", "scale"), gate("cdf_ks", "<=", "scale")]
    th = {"mean_error_sigma<=": dict(tau=.2, zero=.02), "std_ratio>=": dict(tau=.8, zero=.99),
          "std_ratio<=": dict(tau=1.2, zero=1.01), "cdf_ks<=": dict(tau=.05, zero=.012)}
    return {"id": "synthetic-continuous", "cohort": "continuous", "gates": gates, "structural": [],
            "validity": [["sample_count", ">=", 4096], ["finite_fraction", "==", 1.0]], "law": SYN_SPEC,
            "sampled": dict(n=4096, alpha=.05, G=4, threshold_n=4000, admission_n=4000, robust_B=B, robust_seed=17),
            "thresholds": {"gates": th, "admitted": True}}


# ---------------------------------------------------------------- exceedance
def test_exceedance_le_one_iff_raw_gate_passes_randomized():
    rng = np.random.default_rng(0)
    kinds = [("mass", "<=", "x"), ("mass", ">=", "1-x"), ("scale", "<=", "x"), ("scale", ">=", "x"),
             ("scale", ">=", "1-x")]
    n = 0
    for _ in range(4000):
        cls, op, bad = kinds[rng.integers(len(kinds))]
        g = gate("x", op, cls, bad)
        eop = G.eff_op(g)
        w = float(rng.uniform(.01, 1.0)) if cls == "scale" else float(rng.uniform(0, .5))
        tau = w * float(rng.uniform(1.01, 5)) if eop == "<=" else w / float(rng.uniform(1.01, 5))
        if cls == "mass":
            tau = w + float(rng.uniform(.001, .5))
        th = dict(tau=tau, zero=w)
        b_choices = [tau, w, tau * (1 + 1e-15), tau * (1 - 1e-15), float(rng.uniform(-.5, 3)) * tau,
                     float(rng.uniform(0, 2)), 0.0, INF, -INF, math.nan, None]
        for b in b_choices:
            x = None if b is None else (1 - b if bad == "1-x" else b)
            e = R.exceedance(g, th, x)
            raw = G.passes(eop, G.bval(g, x), tau)
            assert (e <= 1) == raw, (cls, op, bad, w, tau, x, e)
            assert e >= 0
            n += 1
    assert n > 40000


def test_exceedance_zero_point_and_scale_forms():
    th = dict(tau=.04, zero=.01)
    g = gate("ks", "<=", "scale")
    assert R.exceedance(g, th, .005) == 0.0 and R.exceedance(g, th, .01) == 0.0
    assert R.exceedance(g, th, .02) == pytest.approx(math.log(2) / math.log(4))
    assert R.exceedance(g, th, .04) == 1.0
    g = gate("eig", ">=", "scale")
    th = dict(tau=.5, zero=.9)
    assert R.exceedance(g, th, .45) == pytest.approx(math.log(.45 / .9) / math.log(.5 / .9))
    assert R.exceedance(g, th, 0.0) == INF and R.exceedance(g, th, 1.2) == 0.0
    g = gate("hq", ">=", "mass", "1-x")
    th = dict(tau=.1, zero=0.0)
    assert R.exceedance(g, th, .95) == pytest.approx(.5) and R.exceedance(g, th, float("nan")) == INF


# ---------------------------------------------------------------- check keys
def test_check_key_forms_and_binding():
    card = atoms_card()
    k = R.check_key(card, good_metrics())
    assert k["key"][0] == 0 and k["passed"] and k["max_e"] <= 1
    k = R.check_key(card, good_metrics(modes=1, ks=.03))
    assert k["key"][:2] == (1.0, 2.0) and not k["passed"] and k["binding"] == "modes==3"
    k = R.check_key(card, good_metrics(sum_w=.9))
    assert k["key"][0] == 1 and k["binding"] == "validity" and not k["passed"]
    k = R.check_key(card, good_metrics(tv=.2, ks=.05))
    assert k["key"][0] == 0 and k["max_e"] > 1 and k["binding"] == "tv<="


def test_check_key_property_against_raw_gate():
    card = atoms_card()
    rng = np.random.default_rng(1)
    for _ in range(3000):
        m = good_metrics(modes=int(rng.choice([2, 3, 3, 3])), hq=float(rng.uniform(.8, 1)), tv=float(rng.uniform(0, .08)),
                         ks=float(rng.uniform(0, .06)), eig=float(rng.uniform(.3, 1.1)),
                         sum_w=float(rng.choice([1.0, 1.0, .99])))
        k = R.check_key(card, m)
        assert (k["key"][0] == 0 and k["max_e"] <= 1) == G.joint_gate(card, m)["passed"]


def test_semantic_control_detects_a_wrong_exceedance(monkeypatch):
    monkeypatch.setattr(R, "exceedance", lambda g, th, x: 0.0)      # deliberately wrong formula (own module)
    with pytest.raises(RuntimeError):
        R.check_key(atoms_card(), good_metrics(tv=.2))


# ---------------------------------------------------------------- exact sustained
def checks(values, start=0):
    return [dict(step=s, metrics=v) for s, v in zip(range(start, start + 50 * len(values), 50), values)]


def test_exact_sustained_pass_fail_window_and_headline():
    card = atoms_card()
    seq = [good_metrics(tv=.3)] + [good_metrics(tv=.01 * i) for i in range(1, 25)]   # step 0 bad, ignored
    res = R.exact_sustained(card, checks(seq[:20] + [good_metrics(tv=.01)] * 5))
    assert res["status"] == "COMPLETE" and res["verdict"] == "PASS" and res["terminal_passes"] == 5
    win = [good_metrics(tv=.01), good_metrics(tv=.06), good_metrics(tv=.02), good_metrics(modes=2), good_metrics()]
    res = R.exact_sustained(card, checks(seq[:20] + win))
    assert res["verdict"] == "FAIL" and res["terminal_passes"] == 3
    assert res["v1"][0] == 1 and res["binding_gate"] == "modes==3" and res["v1_step"] == 23 * 50
    assert res["U"][0] == min(res["keys"]) and res["U"][1] == max(res["keys"]) == res["v1"]
    assert R.exact_sustained(card, checks([good_metrics()] * 5))["status"] == "INCOMPLETE"   # step 0 excluded


def test_exact_sustained_on_continuous_is_invalid():
    assert R.exact_sustained(cont_card(), [])["status"] == "INVALID"


def test_robust_pass_raises_on_atoms():
    with pytest.raises(R.CohortError):
        R.robust_pass(atoms_card(), np.zeros((5, 4096, 1)), S.g1d_batch_scorer(SYN_SPEC))


# ---------------------------------------------------------------- continuous robust pass (synthetic law)
def test_g1d_batch_scorer_bitwise_equals_repo_scorer():
    rng = np.random.default_rng(2)
    one, batch = S.g1d_scorer(SYN_SPEC), S.g1d_batch_scorer(SYN_SPEC)
    X = (-1 + .3 * rng.standard_normal((6, 4096, 1))).astype(np.float32)
    X[5, 7, 0] = np.nan
    M = batch(X)
    for j in range(6):
        ref = one(X[j])
        for k in ("mean_error_sigma", "std_ratio", "cdf_ks", "sample_count", "finite_fraction"):
            if ref[k] is None:
                assert math.isnan(M[k][j])
            else:
                assert M[k][j] == ref[k], (j, k)


def test_robust_pass_synthetic_pass_and_fail_and_pairing():
    card = cont_card(B=200)
    rng = np.random.default_rng(3)
    good = (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32)
    draws = np.stack([good] * 5)                      # host reuses one eval seed: static law -> identical checks
    batch = S.g1d_batch_scorer(SYN_SPEC)
    r = R.robust_pass(card, draws, batch)
    assert r["observed_sustained"] and r["successes"] == 200 and r["robust"] and r["verdict"] == "PASS"
    assert r["lower"] == pytest.approx(.025 ** (1 / 200)) and r["per_check"][0] == r["per_check"][4]
    assert r["label"] == R.ROBUST_LABEL
    assert R.robust_pass(card, draws, batch) == r      # deterministic from the card seed
    bad = (-1 + .3 * .85 * rng.standard_normal((4096, 1))).astype(np.float32)   # narrow: std_ratio ~.85
    card_tight = cont_card(B=200)
    card_tight["thresholds"]["gates"]["std_ratio>="]["tau"] = .85
    r2 = R.robust_pass(card_tight, np.stack([good] * 4 + [bad]), batch)
    assert r2["verdict"] == "FAIL" and r2["lower"] < R.ROBUST_LCB


# ---------------------------------------------------------------- interval order, dominance, layers
def rand_interval(rng):
    def key():
        return (0.0, float(rng.uniform(0, 5))) if rng.random() < .8 else (1.0, float(rng.integers(1, 3)),
                                                                          float(rng.uniform(0, 5)))
    a, b = key(), key()
    return [min(a, b), max(a, b)]


def test_interval_order_is_transitive_irreflexive_asymmetric():
    rng = np.random.default_rng(4)
    xs = [dict(identity="i", cohort="c", U=rand_interval(rng), candidate=str(n)) for n in range(40)]
    for a in xs:
        assert not R.beats(a, a)
    for a, b in itertools.permutations(xs, 2):
        assert not (R.beats(a, b) and R.beats(b, a))
    for a, b, c in itertools.permutations(xs[:25], 3):
        if R.beats(a, b) and R.beats(b, c):
            assert R.beats(a, c)
    with pytest.raises(R.CohortError):
        R.beats(xs[0], dict(xs[1], cohort="other"))
    with pytest.raises(R.CohortError):
        R.beats(xs[0], dict(xs[1], identity="j"))


def longest_chain(names, rows):
    depth = {}

    def d(x):
        if x not in depth:
            ups = [y for y in names if y != x and R.dominates(rows[y]["U"], rows[x]["U"])]
            depth[x] = 0 if not ups else 1 + max(d(y) for y in ups)
        return depth[x]
    return {x: d(x) for x in names}


def test_pareto_layers_hand_example_and_random():
    I = R.GATING
    rows = {"a": {"U": {I[0]: [(0, 1.), (0, 2.)], I[1]: [(0, 1.), (0, 2.)]}},
            "b": {"U": {I[0]: [(0, 1.), (0, 3.)], I[1]: [(0, 1.), (0, 2.)]}},       # dominated by a
            "c": {"U": {I[0]: [(0, .5), (0, 4.)], I[1]: [(0, 1.), (0, 2.)]}},       # incomparable with a
            "d": {"U": {I[0]: [(0, 2.), (0, 5.)], I[1]: [(0, 3.), (0, 4.)]}},       # below a, b, c
            "e": {"U": {I[0]: None, I[1]: [(0, 0.), (0, 0.)]}}}
    p = R.pareto_layers(rows)
    assert p["groups"][0]["layers"] == [["a", "c"], ["b"], ["d"]] and "e" in p["ineligible"]
    rng = np.random.default_rng(5)
    rows = {f"c{n}": {"U": {t: rand_interval(rng) for t in I}} for n in range(30)}
    p = R.pareto_layers(rows)
    lc = longest_chain(list(rows), rows)
    assert {c: v["layer"] for c, v in p["layer_of"].items()} == lc
    rows2 = dict(rows, other={"U": rows["c0"]["U"], "cohort": {I[0]: "x", I[1]: "y"}})
    assert len(R.pareto_layers(rows2)["groups"]) == 2      # cohorts never pooled


def test_dominance_needs_a_strict_endpoint():
    I = R.GATING
    U = {I[0]: [(0, 1.), (0, 2.)], I[1]: [(0, 1.), (0, 2.)]}
    assert not R.dominates(U, U)
    V = {I[0]: [(0, 1.), (0, 2.)], I[1]: [(0, 1.), (0, 2.5)]}
    assert R.dominates(U, V) and not R.dominates(V, U)


# ---------------------------------------------------------------- competence and the selection rule
def cand(comp, u8, ug, v8, vg):
    I = R.GATING
    return dict(competent=comp, U={I[0]: [(0, u8[0]), (0, u8[1])], I[1]: [(0, ug[0]), (0, ug[1])]},
                v1={I[0]: (0, v8), I[1]: (0, vg)})


def test_competent_rule():
    P = dict(status="COMPLETE", verdict="PASS")
    F = dict(status="COMPLETE", verdict="FAIL")
    B = dict(status="BLOCKED")
    assert R.competent(P, P)[0] is True
    assert R.competent(P, F)[0] is False and R.competent(F, B)[0] is False
    assert R.competent(P, B)[0] is None and R.competent(None, P)[0] is None


def test_competent_rule_diverged_is_a_determined_fail():
    """Amendment B-0: a re-verified DIVERGED cell (verdict FAIL) on either gating identity determines competence
    False; a DIVERGED record without the FAIL verdict (never re-verified) stays undetermined."""
    I = R.GATING
    P = dict(status="COMPLETE", verdict="PASS")
    F = dict(status="COMPLETE", verdict="FAIL")
    D = dict(status="DIVERGED", verdict="FAIL", diverged_step=600)
    assert R.competent(D, P) == (False, f"DIVERGED (non-finite served output) on {I[0]} at update 600")
    assert R.competent(P, D) == (False, f"DIVERGED (non-finite served output) on {I[1]} at update 600")
    both = R.competent(D, F)
    assert both[0] is False and both[1] == (f"FAIL on {I[1]}; DIVERGED (non-finite served output) on {I[0]} "
                                            "at update 600")
    assert R.competent(D, dict(status="BLOCKED"))[0] is False
    assert R.competent(dict(status="DIVERGED"), P)[0] is None
    rows = {"d": {"U": {I[0]: None, I[1]: [(0, .5), (0, .6)]}, "cells": {I[0]: "DIVERGED", I[1]: "COMPLETE"}},
            "e": {"U": {I[0]: None, I[1]: [(0, .5), (0, .6)]}, "cells": {I[0]: "ERROR", I[1]: "COMPLETE"}}}
    inel = R.pareto_layers(rows)["ineligible"]
    assert inel["d"].startswith("DIVERGED (non-finite served output; numerical FAIL, no U) on " + I[0])
    assert inel["e"] == f"incomplete vector: no U on {I[0]}"
    fails = {"x": dict(cand(False, (0, 1), (0, 1), 1, 1), competent_reason=R.competent(D, P)[1]),
             "y": cand(False, (0, 1), (0, 1), 1, 1)}
    assert R.select(fails)["status"] == "NO_COMPETENT"


def test_selection_rule_and_tie_breaks():
    s = R.select({"x": cand(False, (0, 1), (0, 1), 1, 1)})
    assert s["status"] == "NO_COMPETENT" and s["selected"] is None and s["headline"] == R.NO_COMPETENT
    assert "untouched" in s["h1"]
    cs = {"dom": cand(True, (.5, .9), (.5, .9), .9, .9),        # dominated by "a"
          "a": cand(True, (.2, .8), (.2, .8), .8, .7),
          "b": cand(True, (.1, .95), (.2, .8), .95, .3)}          # incomparable with a; larger minimax v1
    s = R.select(cs)
    assert s["undominated"] == ["a", "b"] and s["selected"] == "a" and s["tie_break"] is None
    tie = {"zed": cand(True, (.2, .8), (.3, .7), .8, .5), "unified_v20": cand(True, (.3, .7), (.2, .8), .8, .6),
           "abc": cand(True, (.25, .75), (.25, .75), .5, .8)}
    s = R.select(tie, default_recipe="unified_v20")
    assert s["tied"] == ["abc", "unified_v20", "zed"] and s["selected"] == "unified_v20" and s["tie_break"] == "DEFAULT_RECIPE"
    s = R.select(tie, default_recipe="not_there")
    assert s["selected"] == "abc" and s["tie_break"] == "name"


# ---------------------------------------------------------------- fixer regressions (step A review findings)
def test_no_competent_needs_every_candidate_determined_false():
    """R3-1: 'no competent native baseline' is a numerical claim; an undetermined candidate (BLOCKED, ERROR,
    INCOMPLETE, not run) or an empty field makes the outcome UNDETERMINED, never NO_COMPETENT."""
    F = cand(False, (0, 1), (0, 1), 1, 1)
    s = R.select({"x": F, "y": dict(cand(None, (0, 1), (0, 1), 1, 1), competent_reason="not determined (g1d: BLOCKED)")})
    assert s["status"] == "UNDETERMINED" and s["selected"] is None and s["undetermined"] == ["y"]
    assert s["headline"].startswith(R.UNDETERMINED) and "g1d: BLOCKED" in s["headline"]
    assert R.NO_COMPETENT not in s["headline"] and "untouched" in s["h1"]
    e = R.select({})
    assert e["status"] == "UNDETERMINED" and "no candidates" in e["headline"]
    assert R.select({"x": F, "z": F})["status"] == "NO_COMPETENT"


def test_exceedance_refuses_degenerate_frozen_thresholds():
    """R3-3: tau == zero (ln(tau/w) = 0 or a zero mass span), a non-positive scale zero/tau and non-finite values
    are CardErrors, never a silent ZeroDivision/nan exceedance."""
    for g, th in [(gate("ks", "<=", "scale"), dict(tau=.04, zero=.04)),
                  (gate("eig", ">=", "scale"), dict(tau=.5, zero=.5)),
                  (gate("tv", "<=", "mass"), dict(tau=.05, zero=.05)),
                  (gate("ks", "<=", "scale"), dict(tau=.04, zero=0.0)),
                  (gate("eig", ">=", "scale"), dict(tau=-.5, zero=.9)),
                  (gate("ks", "<=", "scale"), dict(tau=math.nan, zero=.01))]:
        with pytest.raises(G.CardError):
            R.exceedance(g, th, .02)
    assert R.exceedance(gate("tv", "<=", "mass"), dict(tau=.05, zero=0.0), .01) == pytest.approx(.2)


def test_robust_pass_takes_B_and_seed_only_from_the_card():
    """R3-5: no caller override of the frozen bootstrap size or seed."""
    import inspect
    params = inspect.signature(R.robust_pass).parameters
    assert "B" not in params and "seed" not in params
    draws, batch = np.zeros((5, 4096, 1)), S.g1d_batch_scorer(SYN_SPEC)
    with pytest.raises(TypeError):
        R.robust_pass(cont_card(B=10), draws, batch, B=5)
    card = cont_card(B=10)
    del card["sampled"]["robust_seed"]
    with pytest.raises(G.CardError, match="robust_B/robust_seed"):
        R.robust_pass(card, draws, batch)


# ---------------------------------------------------------------- amendment B-1: INELIGIBLE candidates
INEL = dict(status="BLOCKED", eligibility="INELIGIBLE", ineligible_short="DV12/latent perturbation (continuous_policy='dv12')")


def test_competent_ineligible_ordering():
    """FAIL/DIVERGED (numerical) beats INELIGIBLE; INELIGIBLE beats an undetermined gating cell; a runtime BLOCK
    (eligibility UNDETERMINED) stays undetermined; only a BLOCKED acquire cell can make a candidate INELIGIBLE."""
    P = dict(status="COMPLETE", verdict="PASS")
    F = dict(status="COMPLETE", verdict="FAIL")
    D = dict(status="DIVERGED", verdict="FAIL", diverged_step=600)
    assert R.competent(INEL, F) == (False, f"FAIL on {R.GATING[1]}")              # g1d FAIL beats INELIGIBLE
    assert R.competent(INEL, D)[0] is False
    for g1d in (None, dict(status="ERROR"), dict(status="BLOCKED"), dict(status="INCOMPLETE"), P):
        value, why = R.competent(INEL, g1d)                                        # beats an undetermined g1d
        assert value == R.INELIGIBLE == "INELIGIBLE" and "DV12" in why and "outside the pure-atom cohort" in why
    runtime = dict(status="BLOCKED", eligibility="UNDETERMINED")
    assert R.competent(runtime, P)[0] is None and R.competent(runtime, None)[0] is None
    assert R.competent(dict(INEL, status="ERROR"), P)[0] is None                    # eligibility needs a BLOCKED cell
    assert R.competent(P, INEL)[0] is None                                          # the g1d cell is never the cause


def test_select_excludes_ineligible_candidates():
    F = cand(False, (0, 1), (0, 1), 1, 1)
    T = cand(True, (.2, .8), (.2, .8), .8, .7)
    X = dict(cand(R.INELIGIBLE, (0, 1), (0, 1), 1, 1), competent_reason="INELIGIBLE: DV12")
    U = dict(cand(None, (0, 1), (0, 1), 1, 1), competent_reason="not determined (acquire: BLOCKED)")
    s = R.select({"f": F, "i": X})
    assert s["status"] == "NO_COMPETENT" and s["headline"] == R.NO_COMPETENT and s["ineligible"] == ["i"]
    assert s["ineligible_reasons"] == {"i": "INELIGIBLE: DV12"} and s["eligible"] == 1
    s = R.select({"f": F, "i": X, "u": U})
    assert s["status"] == "UNDETERMINED" and s["undetermined"] == ["u"] and "i:" not in s["headline"]
    assert R.NO_COMPETENT not in s["headline"]
    s = R.select({"i": X, "j": X})
    assert s["status"] == "UNDETERMINED" and s["undetermined"] == [] and s["ineligible"] == ["i", "j"]
    assert "no eligible candidate" in s["headline"] and R.NO_COMPETENT not in s["headline"]
    assert "no eligible candidate" in R.select({})["headline"]
    s = R.select({"t": T, "i": X, "f": F})
    assert s["status"] == "SELECTED" and s["selected"] == "t" and s["ineligible"] == ["i"]
    par = R.pareto_layers({"t": T, "i": X, "f": F})
    assert par["ineligible_candidates"] == {"i": "INELIGIBLE: DV12"}
    assert "i" not in par["ineligible"] and "i" not in par["layer_of"] and set(par["layer_of"]) == {"t", "f"}


def test_ineligible_reason_keeps_a_non_complete_g1d_visible():
    """Fixer (B-1), review finding 3: the declared order keeps INELIGIBLE beside an INVALID / ERROR / missing g1d cell,
    but the reason names that cell's status (never hidden); a COMPLETE g1d adds nothing."""
    for g1d, label in ((dict(status="INVALID"), "INVALID"), (dict(status="ERROR"), "ERROR"), (None, "NOT_RUN")):
        value, why = R.competent(INEL, g1d)
        assert value == R.INELIGIBLE and why.endswith(f"; other gating cells (not counted): {R.GATING[1]}: {label}")
    value, why = R.competent(INEL, dict(status="COMPLETE", verdict="PASS"))
    assert value == R.INELIGIBLE and "other gating cells" not in why

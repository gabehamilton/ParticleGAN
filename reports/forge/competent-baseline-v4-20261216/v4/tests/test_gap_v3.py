"""Tests for lib/gap_v3.py (D2 typed gap rule, rulings 1-2, D5; SPEC-A 5.1). Synthetic cards and metrics only:
no declared witness, defect, oracle or replicate value is computed here."""
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

sys.dont_write_bytecode = True                       # never write bytecode into the read-only master tree
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import gap_v3 as G  # noqa: E402

STEP = 1 / 256
ALLOC = [128, 77, 51]


def mass_gate(metric="m", badness="x", op="<=", lattice=None, catches=("d",)):
    return dict(metric=metric, op=op, badness=badness, **{"class": "mass"}, eps_g=None,
                lattice=lattice or {"kind": "multiples", "step": STEP}, catches=list(catches))


def synth_card():
    return {"id": "synthetic-atoms", "cohort": "atoms", "rows": 256, "dim": 2,
            "gates": [
                {"metric": "hq", "op": ">=", "class": "mass", "badness": "1-x", "eps_g": None,
                 "lattice": {"kind": "multiples", "step": STEP}, "catches": ["d_spread"]},
                {"metric": "mass_tv", "op": "<=", "class": "mass", "badness": "x", "eps_g": None,
                 "lattice": {"kind": "multiples", "step": STEP}, "catches": ["d_tv"]},
                {"metric": "min_ratio", "op": ">=", "class": "mass", "badness": "1-x", "eps_g": None,
                 "lattice": {"kind": "ratios", "rows": 256, "alloc": ALLOC}, "catches": ["d_collapse"]},
                {"metric": "ks", "op": "<=", "class": "scale", "badness": "x", "eps_g": 1 / 64, "lattice": None,
                 "catches": ["d_wide", "d_narrow"]},
                {"metric": "eig", "op": ">=", "class": "scale", "badness": "x", "eps_g": None, "lattice": None,
                 "catches": ["d_delta"]}],
            "structural": [["modes", "==", 3]], "structural_catches": {"modes==": ["d_collapse"]},
            "validity": ["rows==256", "sum_w==1", "finite"],
            "defects": {d: {"constructor": "synthetic", "params": {}} for d in
                        ("d_spread", "d_tv", "d_collapse", "d_wide", "d_narrow", "d_delta")},
            "witness": {"constructor": "synthetic", "params": {}}, "thresholds": None}


def synth_refs():
    w = dict(valid=True, rows=256, sum_w=1.0, modes=3, hq=1.0, mass_tv=0.0, min_ratio=1.0, ks=.01, eig=.9)
    d = {"d_spread": dict(w, hq=.75), "d_tv": dict(w, mass_tv=10 / 256), "d_collapse": dict(w, modes=2, min_ratio=0.0),
         "d_wide": dict(w, ks=.2), "d_narrow": dict(w, ks=.1), "d_delta": dict(w, eig=.3)}
    o = dict(source=G.ORACLE_SOURCE, modes=3, hq=1 - math.exp(-4.5), mass_tv=0.0, min_ratio=1.0, ks=0.0, eig=1.0)
    return w, d, o


def ratio_badness_lattice():
    return sorted({1 - Fraction(c, a) for a in ALLOC for c in range(257)})


# ---------------------------------------------------------------- lattice placement
def test_multiples_lattice_non_tie_and_ties():
    g = mass_gate()
    assert G.lattice_bracket(g, 1 / 512) == (0.0, STEP, False)                 # m between 0 and 1/256
    assert G.lattice_bracket(g, 2.5 / 256) == (2 * STEP, 3 * STEP, False)
    lo, hi, hit = G.lattice_bracket(g, 1 / 256)                                 # m achievable: stricter side
    assert hit and lo == 0.0 and hi == STEP
    lo, hi, hit = G.lattice_bracket(mass_gate(badness="1-x", op=">="), 32 / 256)
    assert hit and (lo, hi) == (31 * STEP, 32 * STEP)


def test_exact_tie_goes_to_stricter_side():
    card = {"id": "t", "cohort": "atoms", "gates": [mass_gate()], "validity": [], "thresholds": None}
    w = dict(m=0.0)
    rec = G.derive_exact(card, w, {"d": dict(m=2 * STEP)}, dict(source=G.ORACLE_SOURCE, m=0.0))
    g = rec["gates"][0]
    assert g["m"] == STEP and g["m_achievable"] and g["bracket"] == [0.0, STEP]
    assert g["tau"] == float(f"{STEP / 2:.6g}")
    assert not G.passes("<=", STEP, g["tau"])          # m itself fails
    assert G.passes("<=", 0.0, g["tau"]) and rec["admitted"]


def test_ratio_lattice_tie_and_brute_force():
    g = mass_gate(metric="r", badness="1-x", op=">=", lattice={"kind": "ratios", "rows": 256, "alloc": ALLOC})
    lo, hi, hit = G.lattice_bracket(g, .5)                     # 1 - 64/128 is achievable
    assert hit and hi == .5 and math.isclose(lo, 1 - 39 / 77, abs_tol=1e-15)   # largest badness below .5
    lat = ratio_badness_lattice()
    rng = np.random.default_rng(3)
    for _ in range(300):
        i, j = sorted(rng.choice(len(lat), 2, replace=False))
        L, U = float(lat[i]), float(lat[j])
        m = (L + U) / 2
        lo, hi, hit = G.lattice_bracket(g, m)
        mf = (lat[i] + lat[j]) / 2
        exact_hit = mf in set(lat)
        assert hit == exact_hit
        if exact_hit:
            assert math.isclose(hi, float(mf), abs_tol=1e-12)
            assert math.isclose(lo, float(max(v for v in lat if v < mf)), abs_tol=1e-12)
        else:
            assert math.isclose(lo, float(max(v for v in lat if v < mf)), abs_tol=1e-12)
            assert math.isclose(hi, float(min(v for v in lat if v > mf)), abs_tol=1e-12)
        tau = (lo + hi) / 2
        assert L < tau < U                             # strictly between the adjacent achievable values
        assert not any(lo + 1e-12 < float(v) < hi - 1e-12 for v in lat)   # adjacent (1-ulp float vs Fraction)


def test_random_multiples_placement_is_between_adjacent_values():
    rng = np.random.default_rng(5)
    g = mass_gate()
    for _ in range(500):
        a, b = sorted(rng.choice(200, 2, replace=False))
        L, U = a * STEP, b * STEP
        lo, hi, hit = G.lattice_bracket(g, (L + U) / 2)
        assert math.isclose(hi - lo, STEP, rel_tol=1e-12)
        tau = (lo + hi) / 2
        assert L < tau < U
        assert hit == ((a + b) % 2 == 0)
        if hit:
            assert not G.passes("<=", (L + U) / 2, tau)


# ---------------------------------------------------------------- the typed rule end to end (synthetic)
def test_derive_exact_synthetic_values_and_admission():
    w, d, o = synth_refs()
    rec = G.derive_exact(synth_card(), w, d, o)
    by = {g["key"]: g for g in rec["gates"]}
    assert by["hq>="]["tau"] == float(f"{31.5 / 256:.6g}") and by["hq>="]["m_achievable"]
    assert math.isclose(by["hq>="]["raw_threshold"], 1 - 31.5 / 256, rel_tol=1e-6)
    assert by["mass_tv<="]["tau"] == float(f"{4.5 / 256:.6g}")
    assert by["min_ratio>="]["tau"] == float(f"{(1 - 39 / 77 + .5) / 2:.6g}")
    assert by["ks<="]["L"] == 1 / 64 and by["ks<="]["floor_applied"] == 1 / 64 and by["ks<="]["L_witness"] == .01
    assert by["ks<="]["binding_defect"] == "d_narrow" and by["ks<="]["tau"] == float(f"{math.sqrt(.1 / 64):.6g}")
    assert by["eig>="]["tau"] == float(f"{math.sqrt(.9 * .3):.6g}") and by["eig>="]["zero"] == .9
    for g in rec["gates"]:
        assert g["formula"] and g["digits"] >= 6 and "U" in g and "eps_g" in g
    assert rec["admitted"], rec["admission"]["failures"]
    assert [c["fails"] for c in rec["admission"]["checks"]["c"]] == [True] * 6
    assert rec["admission"]["checks"]["d"] == [dict(defect="d_collapse", gate="modes==3", fails=True)]
    block = G.thresholds_block(rec)
    assert set(block["gates"]) == set(by) and block["admitted"] is True


def test_l_ge_u_is_not_admitted_and_names_the_pair():
    card = synth_card()
    card["gates"][3]["catches"].append("d_bad")
    card["defects"]["d_bad"] = {"constructor": "synthetic", "params": {}}
    w, d, o = synth_refs()
    d["d_bad"] = dict(w, ks=.012)                 # below the eps floor 1/64: L >= U
    rec = G.derive_exact(card, w, d, o)
    assert not rec["admitted"]
    assert any("(d_bad, ks<=)" in f for f in rec["admission"]["failures"])
    g = next(g for g in rec["gates"] if g["key"] == "ks<=")
    assert g["tau"] is None and g["unseparated_pairs"] == [["d_bad", "ks<="]]


@pytest.mark.parametrize("change,needle", [
    (lambda w, d, o: o.update(ks=.05), "(a) oracle fails ks<="),
    (lambda w, d, o: w.update(sum_w=.99), "(b) witness fails"),
    (lambda w, d, o: d["d_collapse"].update(modes=3), "(d) (d_collapse, modes==3)"),
])
def test_admission_checks_a_b_d(change, needle):
    w, d, o = synth_refs()
    change(w, d, o)
    rec = G.derive_exact(synth_card(), w, d, o)
    assert not rec["admitted"] and any(needle in f for f in rec["admission"]["failures"])


def test_gate_without_defect_raises():
    card = synth_card()
    card["gates"][1]["catches"] = []
    with pytest.raises(G.CardError):
        G.derive_exact(card, *synth_refs())


def test_mass_gate_must_be_le_on_badness_scale_and_needs_lattice():
    card = synth_card()
    card["gates"][2]["badness"] = "x"           # raw '>=' mass gate without 1-x
    with pytest.raises(G.CardError):
        G.check_card(card)
    card = synth_card()
    card["gates"][1]["lattice"] = None
    with pytest.raises(G.CardError):
        G.check_card(card)


def test_wrong_evaluator_oracle_dicts_refused():
    w, d, o = synth_refs()
    with pytest.raises(G.CardError):
        G.derive_exact(synth_card(), dict(w, source=G.ORACLE_SOURCE), d, o)
    with pytest.raises(G.CardError):
        G.derive_exact(synth_card(), w, d, {k: v for k, v in o.items() if k != "source"})


def test_eps_witness_and_publish_more_digits():
    card = {"id": "t", "cohort": "atoms", "validity": [], "thresholds": None,
            "gates": [dict(metric="w1", op="<=", badness="x", eps_g="witness", lattice=None, catches=["d"],
                           **{"class": "scale"})]}
    L, U = .1000001, .1000003
    rec = G.derive_exact(card, dict(w1=L), {"d": dict(w1=U)}, dict(source=G.ORACLE_SOURCE, w1=0.0))
    g = rec["gates"][0]
    assert g["floor_applied"] == L and L < g["tau"] < U and g["digits"] > 6


def test_nonfinite_witness_or_missing_metric_never_passes():
    w, d, o = synth_refs()
    w["ks"] = float("nan")
    rec = G.derive_exact(synth_card(), w, d, o)
    assert not rec["admitted"]
    th = {"x<=": dict(tau=1.0, zero=.1)}
    card = {"cohort": "atoms", "gates": [dict(metric="x", op="<=", badness="x", **{"class": "scale"})]}
    assert not G.joint_gate(card, {}, th)["passed"]
    assert not G.joint_gate(card, {"x": None}, th)["passed"]
    assert not G.joint_gate(card, {"x": float("inf")}, th)["passed"]


# ---------------------------------------------------------------- continuous branch and CP
def cont_card(threshold_n=4000, admission_n=4000):
    """Every frozen sampling key is declared (fixer finding R3-4: nothing is defaulted)."""
    return {"id": "synthetic-continuous", "cohort": "continuous", "dim": 1,
            "gates": [dict(metric="mean_err", op="<=", badness="x", eps_g=None, lattice=None, catches=["d_shift"],
                           **{"class": "scale"}),
                      dict(metric="sr", op=">=", badness="x", eps_g=None, lattice=None, catches=["d_narrow"],
                           **{"class": "scale"}),
                      dict(metric="ks", op="<=", badness="x", eps_g=None, lattice=None, catches=[], original=.05,
                           **{"class": "scale"})],
            "structural": [], "validity": [["sample_count", ">=", 100], ["finite_fraction", "==", 1.0]],
            "defects": {"d_shift": {}, "d_narrow": {}},
            "sampled": dict(n=100, alpha=.05, G=3, defect_quantile=.10, robust_B=200, robust_seed=1,
                            threshold_n=threshold_n, admission_n=admission_n),
            "thresholds": None}


def cont_refs(n, rng, oracle_ok=True):
    def ref(me, sr, ks):
        return dict(mean_err=np.abs(rng.normal(me, .01, n)), sr=rng.normal(sr, .01, n), ks=np.abs(rng.normal(ks, .003, n)),
                    sample_count=np.full(n, 100.0), finite_fraction=np.ones(n))
    return {"oracle": ref(0, 1.0, .01), "d_shift": ref(.2, 1.0, .01), "d_narrow": ref(0, .8, .01)}


def test_continuous_branch_rule_and_admission():
    rng = np.random.default_rng(11)
    T, A = cont_refs(4000, rng), cont_refs(4000, rng)
    rec = G.derive_continuous(cont_card(), T, A)
    by = {g["key"]: g for g in rec["gates"]}
    ox = T["oracle"]["mean_err"]
    L = float(np.quantile(ox, 1 - .05 / 3, method="higher"))
    U = float(np.quantile(T["d_shift"]["mean_err"], .10, method="lower"))
    assert by["mean_err<="]["L"] == L and by["mean_err<="]["U"] == U
    assert by["mean_err<="]["tau"] == float(f"{math.sqrt(L * U):.6g}")
    assert by["mean_err<="]["zero"] == float(np.median(ox))
    assert by["ks<="]["tau"] == .05 and by["ks<="]["formula"] == "original (no declared defect)"
    assert rec["admitted"], rec["admission"]["failures"]
    assert rec["admission"]["oracle"]["status"] == "PASS"
    assert rec["admission"]["defects"]["d_shift"]["status"] == "PASS"


def test_continuous_indeterminate_is_not_admitted():
    rng = np.random.default_rng(12)
    T, A = cont_refs(4000, rng), cont_refs(1000, rng)
    rec0 = G.derive_continuous(cont_card(admission_n=1000), T, A)
    tau = next(g["tau"] for g in rec0["gates"] if g["key"] == "mean_err<=")
    A["oracle"]["mean_err"][:45] = 10 * tau          # 955/1000 oracle passes: CP straddles .95
    rec = G.derive_continuous(cont_card(admission_n=1000), T, A)
    assert rec["admission"]["oracle"]["successes"] == 955
    assert rec["admission"]["oracle"]["status"] == "INDETERMINATE" and not rec["admitted"]
    assert any("INDETERMINATE" in f for f in rec["admission"]["failures"])


def test_continuous_gate_without_defect_needs_original():
    card = cont_card(100, 100)
    del card["gates"][2]["original"]
    rng = np.random.default_rng(1)
    with pytest.raises(G.CardError, match="original"):
        G.derive_continuous(card, cont_refs(100, rng), cont_refs(100, rng))


def test_cp_beta_ppf_large_n_no_overflow():
    for k in (0, 1, 8500, 15400, 16999, 17000):
        cp = G.cp_interval(k, 17000)
        assert 0 <= cp["lower"] <= k / 17000 <= cp["upper"] <= 1 and math.isfinite(cp["lower"])
    assert G.cp_interval(17000, 17000)["lower"] == pytest.approx(.025 ** (1 / 17000), rel=1e-12)
    assert G.cp_interval(0, 17000)["upper"] == pytest.approx(1 - .025 ** (1 / 17000), rel=1e-9)


def test_cp_matches_repo_clopper_pearson_small_n():
    import common
    common.ensure_master_on_path()
    from experiments.forge.calibration import clopper_pearson
    for n in (2, 17, 40):
        for k in range(n + 1):
            a, b = G.cp_interval(k, n), clopper_pearson(k, n)
            assert a["lower"] == pytest.approx(b["lower"], abs=1e-9)
            assert a["upper"] == pytest.approx(b["upper"], abs=1e-9)


def test_bar_status():
    assert G.bar_status(.96, .99, .95, "lcb>=") == "PASS"
    assert G.bar_status(.94, .96, .95, "lcb>=") == "INDETERMINATE"
    assert G.bar_status(.90, .94, .95, "lcb>=") == "FAIL"
    assert G.bar_status(.0, .09, .10, "ucb<=") == "PASS"
    assert G.bar_status(.05, .12, .10, "ucb<=") == "INDETERMINATE"
    assert G.bar_status(.11, .2, .10, "ucb<=") == "FAIL"


# ---------------------------------------------------------------- fixer regressions (step A review findings)
@pytest.mark.parametrize("key", ["n", "threshold_n", "admission_n", "robust_B", "robust_seed", "alpha", "G"])
def test_continuous_card_without_a_frozen_sampling_key_is_refused(key):
    """R3-4: n, threshold_n, admission_n, B and seed are frozen in the card and never defaulted."""
    card = cont_card()
    del card["sampled"][key]
    with pytest.raises(G.CardError, match=key):
        G.check_card(card, "continuous")
    rng = np.random.default_rng(2)
    with pytest.raises(G.CardError):
        G.derive_continuous(card, cont_refs(4000, rng), cont_refs(4000, rng))


def test_replicate_counts_must_match_the_frozen_card():
    rng = np.random.default_rng(4)
    with pytest.raises(G.CardError, match="threshold replicates"):
        G.derive_continuous(cont_card(threshold_n=3000), cont_refs(4000, rng), cont_refs(4000, rng))
    with pytest.raises(G.CardError, match="admission replicates"):
        G.derive_continuous(cont_card(admission_n=3000), cont_refs(4000, rng), cont_refs(4000, rng))


def test_zero_point_equal_to_tau_is_not_a_valid_zero():
    """R3-3: zero == tau would put ln(tau/zero) = 0 in the scale exceedance; equality is refused (not admitted)."""
    rng = np.random.default_rng(13)
    T, A = cont_refs(4000, rng), cont_refs(4000, rng)
    T["oracle"]["ks"] = np.full(4000, .05)               # median == the 'original' tau .05
    rec = G.derive_continuous(cont_card(), T, A)
    g = next(g for g in rec["gates"] if g["key"] == "ks<=")
    assert g["tau"] is None and g["status"] == "zero point not strictly on the passing side"
    assert not rec["admitted"] and any("ks<=: no threshold" in f for f in rec["admission"]["failures"])


def test_structural_entry_without_catching_defect_is_refused_on_exact_branch():
    """R3-6 / R5-3: an exact structural gate with no declared defect would make admission (d) vacuous."""
    card = synth_card()
    card["structural_catches"] = {}
    with pytest.raises(G.CardError, match="structural gate without a declared catching defect"):
        G.check_card(card, "exact")
    with pytest.raises(G.CardError):
        G.derive_exact(card, *synth_refs())


@pytest.mark.parametrize("lattice,needle", [({"kind": "ratios", "rows": 256, "denominators": ALLOC}, "alloc"),
                                            ({"kind": "ratios", "alloc": ALLOC}, "rows"),
                                            ({"kind": "multiples"}, "step"),
                                            ({"kind": "steps", "step": STEP}, "unknown lattice kind")])
def test_malformed_lattice_is_a_card_error(lattice, needle):
    """R3-9: a lattice without its declared keys is a CardError (never a KeyError deep in the bracket search)."""
    card = synth_card()
    card["gates"][2]["lattice"] = lattice
    with pytest.raises(G.CardError, match=needle):
        G.check_card(card, "exact")
    with pytest.raises(G.CardError, match=needle):
        G.lattice_bracket(card["gates"][2], .3)


def test_oracle_pass_inside_its_error_bound_is_not_admitted():
    """R1-M2: admission (a) uses the oracle's stated error bound toward the failing side."""
    w, d, o = synth_refs()
    rec = G.derive_exact(synth_card(), w, d, dict(o, error_bound=1e-13))
    assert rec["admitted"], rec["admission"]["failures"]
    a = {c["gate"]: c for c in rec["admission"]["checks"]["a"]}
    assert a["ks<="]["error_bound"] == 1e-13 and a["ks<="]["passes_at_error_bound"]
    tau = next(g["tau"] for g in rec["gates"] if g["key"] == "ks<=")
    rec = G.derive_exact(synth_card(), w, d, dict(o, error_bounds={"ks": 2 * tau}))
    assert not rec["admitted"]
    assert any("(a) oracle passes ks<= only inside its stated error bound" in f and "INDETERMINATE" in f
               for f in rec["admission"]["failures"])
    rec = G.derive_exact(synth_card(), w, d, dict(o, error_bounds={"ks": "unknown"}))
    assert not rec["admitted"]                            # a non-numeric bound is unbounded


def test_admission_state_needs_a_true_flag_everywhere():
    """R2H-1 / R5-2: one admission rule for scorer and runners; no flag or any non-True flag is NOT_ADMITTED."""
    w, d, o = synth_refs()
    card = synth_card()
    card["thresholds"] = G.thresholds_block(G.derive_exact(card, w, d, o))
    assert G.card_state(card) == ("ADMITTED", "") and G.require_admitted(card) is card
    for mutate in (lambda c: c["thresholds"].pop("admitted"),
                   lambda c: c["thresholds"].update(admitted=False),
                   lambda c: c["thresholds"].update(admitted="true"),
                   lambda c: c.update(admission={"admitted": False}),
                   lambda c: c.update(admitted=False)):
        bad = dict(card, thresholds=dict(card["thresholds"]))
        mutate(bad)
        state, why = G.card_state(bad)
        assert state == "NOT_ADMITTED" and why.startswith("identity not admitted"), (state, why)
        with pytest.raises(G.CardError, match="NOT_ADMITTED"):
            G.require_admitted(bad)
    assert G.card_state(dict(card, thresholds=None))[0] == "NOT_FROZEN"


def test_frozen_refuses_malformed_threshold_blocks():
    card = synth_card()
    for th in ([{"metric": "hq", "tau": .1}], {"gates": [1, 2]}, {"gates": {"hq>=": {"tau": .1}}, "admitted": True},
               {"gates": {"hq>=": 0.1}, "admitted": True}):
        with pytest.raises(G.CardError):
            G.frozen(dict(card, thresholds=th))

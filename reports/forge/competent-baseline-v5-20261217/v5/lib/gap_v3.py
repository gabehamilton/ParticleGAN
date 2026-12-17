"""gap_v3: gate primitives, the typed gap rule v3 and exact admission (policy v3, step A).

Binding: D2 (typed rule with the canonical witness only; mass gates arithmetic midpoint + lattice placement with ties
to the stricter side; scale gates geometric midpoint with the frozen floor eps_g), ruling 1 (bar anchored on the
reference set: canonical witness for pure atoms, oracle for continuous served laws), ruling 2 (catalog, n and formula
frozen before any rate; nothing is dropped or tuned), D4 (continuous branch keeps CP bounds), D5 (a failed admission is
NOT ADMITTED, never FAIL). Spec: v3/SPEC-A.md section 5.1.

Everything here is a pure function of declared inputs. Nothing in this module computes a reference value: the caller
passes metric dicts (exact branch) or replicate metric arrays (continuous branch) produced in step C by the declared
evaluators. Step-A tests use synthetic laws only.

Badness scale: a gate is scored on b = x (badness "x") or b = 1 - x (badness "1-x", only for raw op ">=", which becomes
"<=" on the badness scale). Lattices describe achievable values of the RAW metric x and are mapped through b.
Non-finite or missing values are the worst value on the failing side, so they can never pass.
"""
from __future__ import annotations

import math
import operator
import sys
from pathlib import Path

import numpy as np

LIB = Path(__file__).resolve().parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
import common  # noqa: E402

RULE_ID = "gap_v3_typed_canonical_witness"
DIGITS = 6                       # published significant digits (more only if needed, section 5.1)
ORACLE_SOURCE = "oracle_closed_form"
ORACLE_LCB_BAR = .95             # continuous admission: LCB(oracle joint pass) >= .95
DEFECT_UCB_BAR = .10             # continuous admission: UCB(each declared defect joint pass) <= .10
CP_LEVEL = .95
LATTICE_TOL = 1e-9               # relative tolerance for "m is itself achievable"
OPS = {"<=": operator.le, ">=": operator.ge, "==": operator.eq}
CLASSES = ("mass", "scale")


class CardError(ValueError):
    """A card that violates the v3 card contract (raised, never silently repaired)."""


# ---------------------------------------------------------------- gate primitives (shared with rank_v3)
def gate_key(g):
    return f"{g['metric']}{g['op']}"


def eff_op(g):
    """Operator on the badness scale."""
    b, op = g.get("badness", "x"), g["op"]
    if op not in ("<=", ">="):
        raise CardError(f"{g.get('metric')}: gate op must be <= or >= (structural '==' entries go in 'structural')")
    if b == "1-x":
        if op != ">=":
            raise CardError(f"{gate_key(g)}: badness '1-x' is only defined for a raw '>=' gate")
        return "<="
    if b != "x":
        raise CardError(f"{gate_key(g)}: unknown badness {b!r}")
    return op


def badness(g, x):
    """Raw badness value (may be non-finite; None/non-numeric -> nan)."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return math.nan
    return 1.0 - x if g.get("badness", "x") == "1-x" else x


def bval(g, x):
    """Badness with non-finite values mapped to the worst value on the failing side."""
    v = badness(g, x)
    if math.isfinite(v):
        return v
    return math.inf if eff_op(g) == "<=" else -math.inf


def passes(op, v, tau):
    """Gate comparison on the badness scale. Non-finite values never pass."""
    v = float(v)
    return math.isfinite(v) and (v <= tau if op == "<=" else v >= tau)


#: Frozen sampling keys of a continuous-branch card (D4, ruling 2: n, replicate counts, bootstrap B and seed are
#: read from the card, never defaulted; fixer finding R3-4).
CONTINUOUS_SAMPLED_KEYS = ("n", "alpha", "G", "threshold_n", "admission_n", "robust_B", "robust_seed")


def check_lattice(g):
    """A mass gate's declared lattice: {'kind':'multiples','step'} or {'kind':'ratios','rows','alloc':[a_k]}
    (SPEC-A 5.1). Raises CardError naming the missing key (BUILD-NOTES B5 erratum: the key is 'alloc', not
    'denominators'; fixer finding R3-9)."""
    lat = g.get("lattice")
    if not isinstance(lat, dict):
        raise CardError(f"{gate_key(g)}: a mass gate needs a declared lattice object")
    kind = lat.get("kind")
    if kind == "multiples":
        if "step" not in lat:
            raise CardError(f"{gate_key(g)}: 'multiples' lattice needs 'step'")
    elif kind == "ratios":
        for key in ("rows", "alloc"):
            if key not in lat:
                raise CardError(f"{gate_key(g)}: 'ratios' lattice needs {key!r} (SPEC-A 5.1: "
                                "{'kind':'ratios','rows':256,'alloc':[a_k]}; not 'denominators')")
    else:
        raise CardError(f"{gate_key(g)}: unknown lattice kind {kind!r}")
    return lat


def check_card(card, branch=None):
    """Validate the gate table of a card. branch 'exact' additionally forbids gates and structural entries without a
    declared defect; branch 'continuous' requires every frozen sampling key in card['sampled']."""
    cohort = card.get("cohort")
    if cohort not in ("atoms", "continuous"):
        raise CardError(f"{card.get('id')}: cohort must be 'atoms' or 'continuous', got {cohort!r}")
    branch = branch or ("exact" if cohort == "atoms" else "continuous")
    keys = set()
    for g in card["gates"]:
        k = gate_key(g)
        if k in keys:
            raise CardError(f"{card.get('id')}: duplicate gate {k}")
        keys.add(k)
        op = eff_op(g)
        if g.get("class") not in CLASSES:
            raise CardError(f"{k}: class must be one of {CLASSES}")
        if g["class"] == "mass":
            if op != "<=":
                raise CardError(f"{k}: a mass gate must be '<=' on the badness scale (use badness '1-x' for a raw '>=')")
            if branch == "exact":
                if not g.get("lattice"):
                    raise CardError(f"{k}: a mass gate needs a declared lattice")
                check_lattice(g)
        if branch == "continuous" and g["class"] != "scale":
            raise CardError(f"{k}: every continuous-branch gate is scale-type (section 5.1)")
        catches = list(g.get("catches") or [])
        if branch == "exact" and not catches:
            raise CardError(f"{k}: gates without a declared defect are not allowed in a v3 card")
        if card.get("defects") is not None:
            missing = [d for d in catches if d not in card["defects"]]
            if missing:
                raise CardError(f"{k}: catching defects {missing} are not in the card's defect catalog")
    for s in structural_entries(card):
        if branch == "exact" and not s["catches"]:
            # Admission (d) needs at least one structural defect per structural gate (SPEC-A 5.1 (d); fixer findings
            # R3-6/R5-3): an entry without catches would make (d) vacuous.
            raise CardError(f"{s['label']}: a structural gate without a declared catching defect is not allowed in a "
                            "v3 card (declare it in structural_catches['<metric>=='] or as the 4th list element)")
        if card.get("defects") is not None:
            missing = [d for d in s["catches"] if d not in card["defects"]]
            if missing:
                raise CardError(f"{s['label']}: structural defects {missing} are not in the defect catalog")
    if branch == "continuous":
        s = card.get("sampled")
        if not isinstance(s, dict):
            raise CardError(f"{card.get('id')}: a continuous card needs its frozen 'sampled' block")
        missing = [key for key in CONTINUOUS_SAMPLED_KEYS if s.get(key) is None]
        if missing:
            raise CardError(f"{card.get('id')}: sampled block lacks frozen {missing} (D4, ruling 2: never defaulted)")
    return branch


# ---------------------------------------------------------------- admission state of a frozen card
def admission_flags(card):
    """Every admission flag a card carries: thresholds.admitted (gap_v3.thresholds_block), admission.admitted
    (derivation record copied into the card) and a top-level admitted."""
    flags = {}
    th = card.get("thresholds")
    if isinstance(th, dict) and "admitted" in th:
        flags["thresholds.admitted"] = th["admitted"]
    adm = card.get("admission")
    if isinstance(adm, dict) and "admitted" in adm:
        flags["admission.admitted"] = adm["admitted"]
    if "admitted" in card:
        flags["admitted"] = card["admitted"]
    return flags


def is_admitted(card):
    """(True, flags) iff the card carries at least one admission flag and every flag it carries is exactly True
    (D5: a card with no admission flag, or with any flag not True, is NOT ADMITTED)."""
    flags = admission_flags(card)
    return bool(flags) and all(v is True for v in flags.values()), flags


def card_state(card):
    """('ADMITTED'|'NOT_ADMITTED'|'NOT_FROZEN', reason). An ADMITTED card also passes check_card and frozen()
    (a malformed frozen card raises CardError; it is never treated as measured)."""
    th = card.get("thresholds")
    if th is None:
        return "NOT_FROZEN", "thresholds are null (card not frozen in step C)"
    ok, flags = is_admitted(card)
    if not ok:
        failures = th.get("admission_failures") if isinstance(th, dict) else None
        if failures:
            why = "; ".join(failures)
        elif not flags:
            why = "no admission flag (thresholds.admitted) on the card"
        else:
            why = f"admission flags {flags}"
        return "NOT_ADMITTED", "identity not admitted: " + why
    check_card(card)
    frozen(card)
    return "ADMITTED", ""


def require_admitted(card):
    """Raise CardError unless card_state(card) is ADMITTED (runners call this before anything is created)."""
    state, why = card_state(card)
    if state != "ADMITTED":
        raise CardError(f"{card.get('id')}: card is {state}: {why}")
    return card


def structural_entries(card):
    """Normalized structural gates. Forms: [metric, '==', value], [metric, '==', value, [defects]], or
    {'metric','op','value','catches'}; list forms may take their defects from card['structural_catches'][metric+op]."""
    sc = card.get("structural_catches") or {}
    out = []
    for s in card.get("structural") or []:
        if isinstance(s, dict):
            m, op, v, catches = s["metric"], s["op"], s["value"], s.get("catches")
        else:
            m, op, v = s[0], s[1], s[2]
            catches = s[3] if len(s) > 3 else None
        if op != "==":
            raise CardError(f"structural gate {m}{op}{v}: only '==' is defined")
        if catches is None:
            catches = sc.get(f"{m}{op}", sc.get(f"{m}{op}{v}", []))
        out.append(dict(metric=m, op=op, value=float(v), catches=list(catches), label=f"{m}{op}{float(v):g}"))
    return out


def structural_distance(card, metrics):
    """(ok, dm): dm = sum over structural '==' entries of |x - target| (non-finite or missing -> inf)."""
    dm = 0.0
    for s in structural_entries(card):
        try:
            x = float(metrics.get(s["metric"]))
        except (TypeError, ValueError):
            x = math.nan
        dm += abs(x - s["value"]) if math.isfinite(x) else math.inf
    return dm == 0.0, dm


def _validity_entry(v, m):
    if isinstance(v, str):
        if v.startswith("rows=="):
            return "rows" in m and m["rows"] is not None and int(m["rows"]) == int(v[6:])
        if v == "sum_w==1":
            try:
                return abs(float(m["sum_w"]) - 1.0) <= 1e-12
            except (KeyError, TypeError, ValueError):
                return False
        if v == "finite":
            if "finite_fraction" in m:
                return m["finite_fraction"] == 1.0
            if "valid" in m:
                return m["valid"] is True
            return False
        raise CardError(f"unknown validity entry {v!r}")
    key, op, thr = v
    try:
        return bool(OPS[op](float(m[key]), thr))
    except (KeyError, TypeError, ValueError):
        return False


def validity_ok(card, metrics):
    """All validity entries hold and the evaluator did not flag the input invalid (a NaN can never pass)."""
    if "valid" in metrics and metrics["valid"] is not True:
        return False
    return all(_validity_entry(v, metrics) for v in card.get("validity") or [])


def frozen(card):
    """{gate_key: {'tau','zero',...}} from a card whose thresholds are frozen; raises on null thresholds."""
    th = card.get("thresholds")
    if th is None:
        raise CardError(f"{card.get('id')}: thresholds are null (card not frozen in step C)")
    if not isinstance(th, dict):
        raise CardError(f"{card.get('id')}: thresholds must be the gap_v3.thresholds_block mapping")
    gates = th.get("gates", th)
    if not isinstance(gates, dict):
        raise CardError(f"{card.get('id')}: thresholds.gates must map gate keys '<metric><op>' to {{tau, zero}}")
    for g in card["gates"]:
        k = gate_key(g)
        if (k not in gates or not isinstance(gates[k], dict) or gates[k].get("tau") is None
                or gates[k].get("zero") is None):
            raise CardError(f"{card.get('id')}: no frozen tau/zero for gate {k}")
    return gates


def joint_gate(card, metrics, thresholds=None):
    """The raw joint gate: validity + structural + every gate (badness scale, frozen tau). Returns
    {'passed', 'valid', 'structural_ok', 'failed': [labels]}."""
    th = frozen(card) if thresholds is None else thresholds
    failed = []
    valid = validity_ok(card, metrics)
    if not valid:
        failed.append("validity")
    s_ok = True
    for s in structural_entries(card):
        try:
            x = float(metrics.get(s["metric"]))
        except (TypeError, ValueError):
            x = math.nan
        if not (math.isfinite(x) and x == s["value"]):
            s_ok = False
            failed.append(s["label"])
    for g in card["gates"]:
        k = gate_key(g)
        if not passes(eff_op(g), bval(g, metrics.get(g["metric"])), th[k]["tau"]):
            failed.append(k)
    return dict(passed=not failed, valid=valid, structural_ok=s_ok, failed=failed)


# ---------------------------------------------------------------- Clopper-Pearson (exact Beta quantiles)
def cp_interval(k, n, level=CP_LEVEL):
    """Two-sided Clopper-Pearson interval via scipy.stats.beta.ppf (no closed form; safe at large n)."""
    from scipy.stats import beta
    k, n = int(k), int(n)
    if not 0 <= k <= n or n < 1:
        raise ValueError(f"Clopper-Pearson needs 0 <= k <= n, n >= 1 (got {k}/{n})")
    a = 1.0 - level
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return dict(method="clopper_pearson_beta_ppf", level=level, successes=k, trials=n, estimate=k / n,
                lower=lo, upper=hi)


def bar_status(lower, upper, bar, side):
    """side 'lcb>=': PASS if lower >= bar, FAIL if upper < bar, else INDETERMINATE (the bound straddles its bar).
    side 'ucb<=': PASS if upper <= bar, FAIL if lower > bar, else INDETERMINATE."""
    if side == "lcb>=":
        return "PASS" if lower >= bar else "FAIL" if upper < bar else "INDETERMINATE"
    if side == "ucb<=":
        return "PASS" if upper <= bar else "FAIL" if lower > bar else "INDETERMINATE"
    raise ValueError(side)


# ---------------------------------------------------------------- lattice placement (mass gates)
def _lattice_badness_values(g):
    lat = check_lattice(g)
    if lat.get("kind") != "ratios":
        raise CardError(f"{gate_key(g)}: unknown lattice {lat!r}")
    rows, alloc = int(lat["rows"]), [int(a) for a in lat["alloc"]]
    if any(a <= 0 for a in alloc):
        raise CardError(f"{gate_key(g)}: allocation entries must be positive")
    vals = sorted({badness(g, c / a) for a in alloc for c in range(rows + 1)})
    out = []
    for v in vals:                    # collapse float duplicates (e.g. 64/128 vs 32/64)
        if not out or v - out[-1] > LATTICE_TOL * max(1.0, abs(v)):
            out.append(v)
    return out


def lattice_bracket(g, m):
    """Bracketing achievable pair (lo, hi) around m on the badness scale for a '<=' mass gate, with
    m itself achievable -> the stricter side (lo < tau < m, so m fails). Returns (lo, hi, m_achievable)."""
    lat = check_lattice(g)
    tol = LATTICE_TOL * max(1.0, abs(m))
    if lat.get("kind") == "multiples":
        step = float(lat["step"])
        if not step > 0:
            raise CardError(f"{gate_key(g)}: lattice step must be > 0")
        off = 1.0 if g.get("badness", "x") == "1-x" else 0.0       # b = 1 - k*step = 1 + (-k)*step
        j = (m - off) / step
        jr = round(j)
        if abs(m - (off + jr * step)) <= tol:
            return off + (jr - 1) * step, off + jr * step, True
        jf = math.floor(j)
        return off + jf * step, off + (jf + 1) * step, False
    vals = _lattice_badness_values(g)
    hit = [v for v in vals if abs(v - m) <= tol]
    if hit:
        below = [v for v in vals if v < hit[0] - tol]
        if not below:
            raise CardError(f"{gate_key(g)}: no achievable value below m={m!r}")
        return below[-1], hit[0], True
    below = [v for v in vals if v < m]
    above = [v for v in vals if v > m]
    if not below or not above:
        raise CardError(f"{gate_key(g)}: m={m!r} lies outside the declared lattice")
    return below[-1], above[0], False


def publish(tau, L, U, op, refs, bracket=None):
    """Round tau to DIGITS significant digits, more if needed to stay strictly inside (L, U) (and inside the lattice
    bracket) and keep every reference verdict unchanged. refs: {name: badness value or array}."""
    lo_, hi_ = (L, U) if op == "<=" else (U, L)

    def verdicts(t):
        out = {}
        for name, v in refs.items():
            a = np.asarray(v, dtype=np.float64)
            p = np.isfinite(a) & ((a <= t) if op == "<=" else (a >= t))
            out[name] = p.tobytes()
        return out

    base = verdicts(tau)
    for d in range(DIGITS, 18):
        r = float(f"{tau:.{d}g}")
        if not lo_ < r < hi_:
            continue
        if bracket is not None and not bracket[0] < r < bracket[1]:
            continue
        if verdicts(r) != base:
            continue
        return r, d
    return None, None


def _raw_threshold(g, tau, digits):
    if tau is None:
        return None
    return float(f"{1.0 - tau:.{digits + 2}g}") if g.get("badness", "x") == "1-x" else tau


def _separated(op, L, u):
    return u > L if op == "<=" else u < L


# ---------------------------------------------------------------- exact branch (atoms)
def oracle_error_bound(oracle, metric):
    """Stated absolute error bound of an oracle value: error_bounds[metric] (line3) or the scalar error_bound
    (ring8, <= 1e-12 by construction); 0 when the oracle states none. A non-numeric bound is treated as unbounded."""
    eb = (oracle.get("error_bounds") or {}).get(metric) if isinstance(oracle.get("error_bounds"), dict) else None
    if eb is None:
        eb = oracle.get("error_bound", 0.0)
    try:
        eb = float(eb)
    except (TypeError, ValueError):
        return math.inf
    return abs(eb) if not math.isnan(eb) else math.inf


def _exact_gate(g, witness, defects, oracle):
    k, op, cls = gate_key(g), eff_op(g), g["class"]
    L_w = bval(g, witness.get(g["metric"]))
    eps = g.get("eps_g")
    L, floor = L_w, None
    if cls == "scale" and op == "<=" and eps is not None:
        floor = L_w if eps == "witness" else float(eps)
        L = max(L_w, floor)
    catches = list(g.get("catches") or [])
    if not catches:
        raise CardError(f"{k}: gates without a declared defect are not allowed in a v3 card")
    U_by = {}
    for d in catches:
        if d not in defects:
            raise CardError(f"{k}: no metrics for declared defect {d}")
        U_by[d] = bval(g, defects[d].get(g["metric"]))
    tight = min(catches, key=lambda d: U_by[d]) if op == "<=" else max(catches, key=lambda d: U_by[d])
    U = U_by[tight]
    rec = dict(key=k, metric=g["metric"], op=g["op"], op_badness=op, cls=cls, badness=g.get("badness", "x"),
               eps_g=eps, floor_applied=floor, L_witness=L_w, L=L, U=U, binding_defect=tight, U_by_defect=U_by,
               lattice=g.get("lattice"), tau=None, tau_unrounded=None, digits=None, zero=L, status="ok")
    bad = [d for d in catches if not _separated(op, L, U_by[d])]
    if bad:
        rec.update(status="L>=U", unseparated_pairs=[[d, k] for d in bad],
                   formula="none: L >= U for a declared (defect, gate) pair")
        return rec
    if not (math.isfinite(L) and math.isfinite(U)):
        rec.update(status="non-finite reference", formula="none: non-finite L or U")
        return rec
    bracket = None
    if cls == "mass":
        m = (L + U) / 2
        lo, hi, hit = lattice_bracket(g, m)
        tau0 = (lo + hi) / 2
        bracket = (lo, hi)
        rec.update(m=m, bracket=[lo, hi], m_achievable=hit,
                   formula=f"mass: m=(L+U)/2; lattice {g['lattice']['kind']}; tau = midpoint of the adjacent achievable "
                           "pair around m" + (" (m achievable: tie to the stricter side, m fails)" if hit else ""))
    else:
        if (op == "<=" and not L > 0) or (op == ">=" and not U > 0):
            rec.update(status="non-positive reference", formula="none: geometric midpoint needs L, U > 0")
            return rec
        tau0 = math.sqrt(L * U)
        rec.update(formula="scale: tau = sqrt(L*U)" + (f"; L floored at eps_g={eps}" if floor is not None else ""))
    refs = {"witness": L_w, **{f"defect:{d}": bval(g, v.get(g["metric"])) for d, v in defects.items()}}
    if oracle is not None and g["metric"] in oracle:
        refs["oracle"] = bval(g, oracle[g["metric"]])
    r, digits = publish(tau0, L, U, op, refs, bracket)
    if r is None:
        rec.update(status="unpublishable", tau_unrounded=tau0)
        return rec
    rec.update(tau_unrounded=tau0, tau=r, digits=digits, raw_threshold=_raw_threshold(g, r, digits))
    return rec


def derive_exact(card, witness, defects, oracle):
    """Gap rule v3 + admission (a)-(d) for an atoms card.
    witness: metrics of the canonical witness table; defects: {name: metrics} (every declared defect);
    oracle: the closed-form oracle dict (source 'oracle_closed_form'). Returns the derivation record."""
    check_card(card, "exact")
    if (oracle or {}).get("source") != ORACLE_SOURCE:
        raise CardError("admission (a) needs the closed-form oracle dict (source 'oracle_closed_form')")
    for name, m in [("witness", witness), *defects.items()]:
        if (m or {}).get("source") == ORACLE_SOURCE:
            raise CardError(f"{name}: an oracle dict is not a table result (wrong evaluator)")
    gates = [_exact_gate(g, witness, defects, oracle) for g in card["gates"]]
    th = {r["key"]: dict(tau=r["tau"], zero=r["zero"]) for r in gates}
    failures, checks = [], dict(a=[], b=None, c=[], d=[])
    for r in gates:
        if r["tau"] is None:
            if r["status"] == "L>=U":
                failures += [f"L>=U: ({d}, {gate}) not separated" for d, gate in r["unseparated_pairs"]]
            else:
                failures.append(f"{r['key']}: no threshold ({r['status']})")
    if not failures:
        for g in card["gates"]:
            k = gate_key(g)
            if g["metric"] not in oracle:
                checks["a"].append(dict(gate=k, passed=False, reason="oracle metric missing"))
                failures.append(f"(a) oracle has no {g['metric']}")
                continue
            op = eff_op(g)
            v = bval(g, oracle[g["metric"]])
            ok = passes(op, v, th[k]["tau"])
            # The oracle's stated error bound (fixer finding R1-M2): the check uses the oracle value; the value moved
            # by its bound toward the failing side must pass too, else the pass rests inside the bound
            # (INDETERMINATE -> not admitted). line3's mix_ks bound is conservative (Lipschitz grid slack, ~1e-7,
            # while the value is accurate to ~1e-16), so a disagreement can only make admission stricter.
            eb = oracle_error_bound(oracle, g["metric"])
            ok_b = passes(op, v + eb if op == "<=" else v - eb, th[k]["tau"]) if math.isfinite(eb) else False
            checks["a"].append(dict(gate=k, passed=ok, error_bound=eb, passes_at_error_bound=ok_b))
            if not ok:
                failures.append(f"(a) oracle fails {k}")
            elif not ok_b:
                failures.append(f"(a) oracle passes {k} only inside its stated error bound {eb:.3g} (INDETERMINATE)")
        jw = joint_gate(card, witness, th)
        checks["b"] = jw
        if not jw["passed"]:
            failures.append(f"(b) witness fails the joint gate: {jw['failed']}")
        for g in card["gates"]:
            k = gate_key(g)
            for d in g["catches"]:
                fails = not passes(eff_op(g), bval(g, defects[d].get(g["metric"])), th[k]["tau"])
                checks["c"].append(dict(defect=d, gate=k, fails=fails))
                if not fails:
                    failures.append(f"(c) ({d}, {k}) passes its catching gate")
        for s in structural_entries(card):
            for d in s["catches"]:
                if d not in defects:
                    raise CardError(f"no metrics for structural defect {d}")
                try:
                    x = float(defects[d].get(s["metric"]))
                except (TypeError, ValueError):
                    x = math.nan
                fails = not (math.isfinite(x) and x == s["value"])
                checks["d"].append(dict(defect=d, gate=s["label"], fails=fails))
                if not fails:
                    failures.append(f"(d) ({d}, {s['label']}) passes its structural gate")
    return dict(rule=RULE_ID, branch="exact", identity=card.get("id"), gates=gates, admission=dict(
        admitted=not failures, failures=failures, checks=checks), admitted=not failures)


# ---------------------------------------------------------------- continuous branch (sampled, oracle anchor)
def _arr(g, values):
    return np.array([bval(g, x) for x in np.asarray(values, dtype=object).ravel()], dtype=np.float64)


def _q(v, level, method):
    return float(np.quantile(v, level, method=method))


def _replicate_metrics(ref, i):
    return {k: (v[i] if np.ndim(v) else v) for k, v in ref.items()}


def derive_continuous(card, T, A):
    """Gap rule v3, continuous branch. T / A: {'oracle': {metric: array}, defect: {metric: array}} over the frozen
    threshold / admission replicates (arrays include validity keys). Returns the derivation record."""
    check_card(card, "continuous")          # requires every frozen sampling key (n, threshold_n, admission_n, B, seed)
    s = card["sampled"]
    alpha, G, dq = float(s["alpha"]), int(s["G"]), float(s.get("defect_quantile", .10))
    level = alpha / G
    gates = []
    for g in card["gates"]:
        k, op = gate_key(g), eff_op(g)
        ox = _arr(g, T["oracle"][g["metric"]])
        if len(ox) != int(s["threshold_n"]):
            raise CardError(f"{k}: {len(ox)} threshold replicates, card freezes {s['threshold_n']}")
        L = _q(ox, 1 - level, "higher") if op == "<=" else _q(ox, level, "lower")
        zero = float(np.median(ox))
        rec = dict(key=k, metric=g["metric"], op=g["op"], op_badness=op, cls="scale", badness=g.get("badness", "x"),
                   level=level, L=L, zero=zero, tau=None, digits=None, status="ok")
        catches = list(g.get("catches") or [])
        if not catches:
            if g.get("original") is None:
                raise CardError(f"{k}: a continuous gate without a declared defect needs its 'original' threshold")
            tau = float(g["original"]) if g.get("badness", "x") == "x" else 1.0 - float(g["original"])
            rec.update(tau=tau, digits=None, U=None, binding_defect=None, formula="original (no declared defect)")
        else:
            U_by = {}
            for d in catches:
                dv = _arr(g, T[d][g["metric"]])
                U_by[d] = _q(dv, dq, "lower") if op == "<=" else _q(dv, 1 - dq, "higher")
            tight = min(catches, key=lambda d: U_by[d]) if op == "<=" else max(catches, key=lambda d: U_by[d])
            U = U_by[tight]
            rec.update(U=U, binding_defect=tight, U_by_defect=U_by)
            bad = [d for d in catches if not _separated(op, L, U_by[d])]
            ok_sign = (L > 0) if op == "<=" else (U > 0)
            if bad:
                rec.update(status="L>=U", unseparated_pairs=[[d, k] for d in bad])
            elif not (ok_sign and math.isfinite(L) and math.isfinite(U)):
                rec.update(status="non-positive or non-finite reference")
            else:
                tau0 = math.sqrt(L * U)
                refs = {"oracle": ox, **{f"defect:{d}": _arr(g, T[d][g["metric"]]) for d in T if d != "oracle"
                                         and g["metric"] in T[d]}}
                r, digits = publish(tau0, L, U, op, refs)
                rec.update(tau_unrounded=tau0, formula="scale: tau = sqrt(L*U); L = oracle quantile at alpha/G on the "
                           f"passing side; U = tightest declared defect's {dq:g} quantile")
                if r is None:
                    rec.update(status="unpublishable")
                else:
                    rec.update(tau=r, digits=digits)
        if rec["tau"] is not None:
            rec["raw_threshold"] = _raw_threshold(g, rec["tau"], rec["digits"] or DIGITS)
            # Strictly on the passing side (fixer finding R3-3): zero == tau would make ln(tau/zero) = 0 in the
            # exceedance, so equality is not a valid zero point.
            strict = (zero < rec["tau"]) if op == "<=" else (zero > rec["tau"])
            if not (math.isfinite(zero) and strict and zero > 0):
                rec.update(status="zero point not strictly on the passing side", tau=None)
        gates.append(rec)
    failures = []
    for r in gates:
        if r["tau"] is None:
            if r["status"] == "L>=U":
                failures += [f"L>=U: ({d}, {gate}) not separated" for d, gate in r["unseparated_pairs"]]
            else:
                failures.append(f"{r['key']}: no threshold ({r['status']})")
    adm = dict(oracle=None, defects={})
    if not failures:
        th = {r["key"]: dict(tau=r["tau"], zero=r["zero"]) for r in gates}
        declared = list(card.get("defects") or sorted({d for g in card["gates"] for d in g.get("catches") or []}))
        for name in ["oracle", *declared]:
            if name not in A:
                raise CardError(f"admission replicates missing for {name}")
            ref = A[name]
            n = len(next(iter(ref.values())))
            if n != int(s["admission_n"]):
                raise CardError(f"{name}: {n} admission replicates, card freezes {s['admission_n']}")
            k = sum(joint_gate(card, _replicate_metrics(ref, i), th)["passed"] for i in range(n))
            cp = cp_interval(k, n)
            if name == "oracle":
                st = bar_status(cp["lower"], cp["upper"], ORACLE_LCB_BAR, "lcb>=")
                adm["oracle"] = dict(cp, status=st, bar=f"LCB >= {ORACLE_LCB_BAR}")
                if st != "PASS":
                    failures.append(f"oracle joint pass {k}/{n}: LCB {cp['lower']:.4f} vs .95 -> {st}")
            else:
                st = bar_status(cp["lower"], cp["upper"], DEFECT_UCB_BAR, "ucb<=")
                adm["defects"][name] = dict(cp, status=st, bar=f"UCB <= {DEFECT_UCB_BAR}")
                if st != "PASS":
                    failures.append(f"{name} joint pass {k}/{n}: UCB {cp['upper']:.4f} vs .10 -> {st}")
    return dict(rule=RULE_ID, branch="continuous", identity=card.get("id"), alpha=alpha, G=G, level=level,
                defect_quantile=dq, gates=gates, admission=dict(admitted=not failures, failures=failures, **adm),
                admitted=not failures)


# ---------------------------------------------------------------- literal numbers for the card
def thresholds_block(derivation):
    """The literal, hashable threshold block for card['thresholds'] (the derivation stays the derivation record)."""
    gates = {}
    for r in derivation["gates"]:
        gates[r["key"]] = dict(tau=r["tau"], zero=r["zero"], op_badness=r["op_badness"], cls=r["cls"],
                               badness=r["badness"], raw_threshold=r.get("raw_threshold"), digits=r.get("digits"),
                               L=r.get("L"), U=r.get("U"), binding_defect=r.get("binding_defect"))
    return dict(rule=RULE_ID, branch=derivation["branch"], gates=gates, admitted=derivation["admitted"],
                admission_failures=derivation["admission"]["failures"],
                derivation_sha256=common.json_sha256(_jsonable(derivation)))


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.floating, float)):
        x = float(x)
        return x if math.isfinite(x) else ("inf" if x > 0 else "-inf" if x < 0 else "nan")
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x

"""Policy v3, step C (Admission): ONE deterministic pass that derives and freezes the literal thresholds and the
admission verdicts of every identity declared in step B, before any candidate runs.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy \
        --with matplotlib --with pillow python -B admission/run_admission.py
    tail -f v3/logs/admission.log

Order: verify the step-B manifest (declarations, bound code, owner documents) -> ring8 references (witness + 11
defects, float32, score_table) + closed-form oracle -> gap_v3.derive_exact for acquire and hold -> gaussian1d-v3
replicates (threshold seeds 600000..607999, admission seeds 700000..703999) -> gap_v3.derive_continuous -> H1
references + edge-margin rule + oracle -> derive_exact -> H1 capacity control (D3) -> semantic controls on the real
witnesses -> frozen cards declarations/<id>.json + declarations/manifest.json. Refuses to overwrite a frozen card.
"""
from __future__ import annotations

import copy
import json
import math
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
V3 = Path(__file__).resolve().parents[1]
for _p in (V3, V3 / "lib", V3 / "run", V3 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib import common  # noqa: E402

common.ensure_master_on_path()
import numpy as np  # noqa: E402

import exact_eval  # noqa: E402
import gap_v3  # noqa: E402
import line3_law  # noqa: E402
import score_cells  # noqa: E402
import tables  # noqa: E402

O = common.O
STEP_B = V3 / "declarations" / "step-B"
DECL = V3 / "declarations"
ADM = V3 / "admission"
LOG = V3 / "logs" / "admission.log"
FROZEN_DATE = "2026-12-15"
IDS = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1)


def log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw)
    with LOG.open("a") as f:
        f.write(json.dumps(exact_eval.json_safe(rec), sort_keys=True) + "\n")
    print(json.dumps(exact_eval.json_safe(rec), sort_keys=True)[:400], flush=True)


def _sha(p):
    return common.sha256_file(p)


# ---------------------------------------------------------------- step-B binding
def verify_step_b():
    man_p = STEP_B / "manifest.json"
    line = (STEP_B / "manifest.sha256").read_text().split()[0]
    if _sha(man_p) != line:
        raise SystemExit("step-B manifest.json does not match manifest.sha256")
    man = json.loads(man_p.read_text())
    bad = [k for sect in ("files", "bound_code", "owner_documents") for k, v in man[sect].items() if _sha(O / k) != v]
    if bad:
        raise SystemExit(f"step-B binding broken (changed since freeze): {bad}")
    cards = {i: json.loads((STEP_B / f"{i}.json").read_text()) for i in IDS}
    for i, c in cards.items():
        if gap_v3.card_state(c)[0] != "NOT_FROZEN":
            raise SystemExit(f"{i}: step-B card is not NOT_FROZEN")
    log("step_b_verified", manifest_sha256=line, files=len(man["files"]), bound_code=len(man["bound_code"]))
    return man, line, cards


# ---------------------------------------------------------------- exact references
def as_table(X):
    T = np.ascontiguousarray(np.asarray(X, dtype=np.float64).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def build_refs(card, law_kwargs):
    out = {"witness": as_table(tables.build(card["witness"], **law_kwargs))}
    for name, spec in card["defects"].items():
        out[name] = as_table(tables.build(spec, **law_kwargs))
    return out


def score_refs(identity, refs):
    return {name: exact_eval.score_table(identity, T, sha) for name, (T, sha) in refs.items()}


def save_refs(identity, refs, metrics):
    p = ADM / f"{identity}-references.npz"
    np.savez(p, **{n: T for n, (T, _) in refs.items()})
    meta = dict(identity=identity, file=p.name, sha256=_sha(p),
                tables={n: dict(table_sha256=sha, shape=list(T.shape)) for n, (T, sha) in refs.items()},
                metrics={n: exact_eval.json_safe(m) for n, m in metrics.items()})
    common.write_json(ADM / f"{identity}-references.json", meta)
    return dict(file=p.name, sha256=meta["sha256"], meta=f"{identity}-references.json",
                meta_sha256=_sha(ADM / f"{identity}-references.json"))


def ring_kwargs():
    C = tables.ring_centers(8, 3.0)
    if not np.array_equal(C, exact_eval.ring8_centers()):
        raise SystemExit("tables.ring_centers(8, 3) differs from the evaluator's ring8_centers()")
    return dict(centers=C, sigma=0.07, rows=common.ROWS)


def semantic_controls(identity, card, witness):
    """Wrong-formula / wrong-evaluator controls on the REAL witness, after thresholds are frozen."""
    T, sha = witness
    out = {}
    m = exact_eval.score_table(identity, T, sha)
    out["witness_passes_joint_gate"] = gap_v3.joint_gate(card, m)["passed"]
    bad = T.copy()
    bad[0, 0] = np.nan
    mb = exact_eval.score_table(identity, bad, common.table_sha256(bad))
    jb = gap_v3.joint_gate(card, mb)
    out["nan_row_fails_validity"] = (not jb["passed"]) and "validity" in jb["failed"]
    try:
        exact_eval.score_table(identity, T, "0" * 64)
        out["wrong_sha_refused"] = False
    except ValueError:
        out["wrong_sha_refused"] = True
    oracle = (exact_eval.ring8_oracle_metrics() if card["dim"] == 2 else
              exact_eval.line3_oracle_metrics(law=line3_law.DECLARED))
    try:
        exact_eval.score_table(identity, oracle, sha)
        out["oracle_dict_refused"] = False
    except ValueError:
        out["oracle_dict_refused"] = True
    perm = np.random.default_rng(12345).permutation(len(T))
    Tp = np.ascontiguousarray(T[perm])
    mp = exact_eval.score_table(identity, Tp, common.table_sha256(Tp))
    keys = [g["metric"] for g in card["gates"]]
    out["row_order_invariant"] = all(m[k] == mp[k] for k in keys)
    dmg = damage_control(identity, card, witness)
    out["damage_flips_joint_gate"] = dmg["passed"]
    out["all_pass"] = all(out.values())
    out["damage"] = dmg
    return out


def damage_control(identity, card, witness):
    """SPEC-A 6.5 on the REAL witness with frozen thresholds: moving k rows flips the declared joint gate.
    ring8: the first k rows of mode 0 (mode-major) move to 2 * center_0 (radius 6, far outside every mode);
    H1: the first k rows of component 0 (component-major) move to -5.00 (outside every core). Smallest flipping k."""
    T, _ = witness
    for k in range(1, 129):
        D = T.copy()
        if card["dim"] == 2:
            if k > 32:
                break
            D[:k] = (2.0 * exact_eval.ring8_centers()[0]).astype(np.float32)
        else:
            D[:k, 0] = np.float32(-5.0)
        m = exact_eval.score_table(identity, D, common.table_sha256(D))
        jg = gap_v3.joint_gate(card, m)
        if not jg["passed"]:
            return dict(passed=True, flipping_k=k, failed=jg["failed"])
    return dict(passed=False, flipping_k=None, failed=[])


def derive_exact_identity(card, refs, oracle):
    metrics = score_refs(card["id"], refs)
    witness = metrics.pop("witness")
    der = gap_v3.derive_exact(card, witness, metrics, oracle)
    return der, dict(witness=witness, **metrics)


# ---------------------------------------------------------------- gaussian1d-v3 replicates
def g1d_replicates(card, seeds, scorer, chunk=250):
    s = card["sampled"]
    n = int(s["n"])
    names = ["oracle", *card["defects"]]
    mu = float(card["law"]["means"][0][0])
    sd = math.sqrt(float(card["law"]["covariances"][0][0][0]))

    def ref(name, eps):
        if name == "oracle":
            return mu + sd * eps
        p = card["defects"][name]["params"]
        if "d" in p:
            return mu + float(p["d"]) * sd + sd * eps
        return mu + float(p["f"]) * sd * eps

    acc = {nm: {} for nm in names}
    for start in range(0, len(seeds), chunk):
        block = seeds[start:start + chunk]
        eps = np.stack([np.random.default_rng([int(x), 1]).standard_normal((n, 1)) for x in block])
        for nm in names:
            X = ref(nm, eps).astype(np.float32)
            res = scorer(X)
            for k, v in res.items():
                acc[nm].setdefault(k, []).append(np.asarray(v, dtype=np.float64))
    return {nm: {k: np.concatenate(v) for k, v in d.items()} for nm, d in acc.items()}


def g1d_parity(card, scorer):
    """The batched scorer equals master score_samples on two reference replicates (bitwise)."""
    rep = score_cells.g1d_scorer(score_cells.g1d_spec(card))
    eps = np.random.default_rng([600000, 1]).standard_normal((int(card["sampled"]["n"]), 1))
    ok = True
    for X in (2.0 + .5 * eps, 2.0 + .1 * .5 + .5 * eps):
        X = X.astype(np.float32)
        a = rep(X)
        b = scorer(X[None])
        for k in ("mean_error_sigma", "std_ratio", "cdf_ks"):
            ok &= float(a[k]) == float(b[k][0])
    return bool(ok)


# ---------------------------------------------------------------- frozen card
def freeze(card, der, admission, step_b_sha, man_sha):
    c = copy.deepcopy(card)
    c["thresholds"] = gap_v3.thresholds_block(der)
    c["admission"] = admission
    c["frozen"] = dict(step="C", date=FROZEN_DATE, step_b_card_sha256=step_b_sha, step_b_manifest_sha256=man_sha,
                       rule="the step-B card plus thresholds (gap_v3.thresholds_block) and admission; nothing else "
                            "changed")
    return c


def main():
    ADM.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        if (DECL / f"{i}.json").exists():
            raise SystemExit(f"{i}: frozen card already exists; step C runs once")
    stale = sorted(p.name for p in ADM.iterdir() if p.suffix in (".json", ".npz", ".npy"))
    if stale or (DECL / "manifest.json").exists():
        raise SystemExit(f"step C artefacts already exist ({stale[:4]}...); step C runs once, nothing is overwritten")
    log("start", pass_="step C admission (one deterministic pass)")
    man, man_sha, cards = verify_step_b()
    frozen, summary = {}, {}

    # ---- ring8 (acquire, then hold from the same references)
    kw = ring_kwargs()
    oracle_r = exact_eval.ring8_oracle_metrics(shift=(0.0, 0.0), sigma=0.07, quality_sigmas=3, max_error=1e-12)
    refs_r = build_refs(cards[common.ID_R8A], kw)
    der_a, met_a = derive_exact_identity(cards[common.ID_R8A], refs_r, oracle_r)
    files_a = save_refs(common.ID_R8A, refs_r, met_a)
    der_h, met_h = derive_exact_identity(cards[common.ID_R8H], refs_r, oracle_r)
    strip = lambda met: json.dumps(exact_eval.json_safe({n: {k: v for k, v in m.items() if k != "identity"}  # noqa: E731
                                                         for n, m in met.items()}), sort_keys=True)
    same = (strip(met_a) == strip(met_h) and gap_v3.thresholds_block(der_a)["gates"] == gap_v3.thresholds_block(der_h)["gates"])
    log("ring8_derived", admitted=der_a["admitted"], failures=der_a["admission"]["failures"], hold_identical=same)
    for ident, der, card in ((common.ID_R8A, der_a, cards[common.ID_R8A]), (common.ID_R8H, der_h,
                                                                             cards[common.ID_R8H])):
        p = ADM / f"{ident}-derivation.json"
        common.write_json(p, gap_v3._jsonable(der))
        tmp = freeze(card, der, None, _sha(STEP_B / f"{ident}.json"), man_sha)
        ctrl = semantic_controls(ident, tmp, refs_r["witness"]) if der["admitted"] else None
        fails = list(der["admission"]["failures"])
        if ident == common.ID_R8H and not same:
            fails.append("hold derivation differs from acquire")
        if ident == common.ID_R8H and not summary[common.ID_R8A]["admitted"]:
            fails.append("acquire identity not admitted (the hold prerequisite is the acquire gate)")
        diag = None
        if ident == common.ID_R8A and der["admitted"]:
            import capacity
            diag, fitted = capacity.run(ident, tmp, refs_r["witness"][0], log=log, tag="ring8_attainability")
            np.save(ADM / "ring8-attainability-fitted.npy", fitted)
            diag.update(fitted_file_sha256=_sha(ADM / "ring8-attainability-fitted.npy"),
                        role="NON-GATING diagnostic: never changes admission")
            log("ring8_attainability", passed=diag["passed"], failed=diag["failed"],
                max_abs_error=diag["max_abs_error"])
        if ctrl is not None and not ctrl["all_pass"]:
            fails.append(f"semantic controls failed: {[k for k, v in ctrl.items() if v is False]}")
        adm = dict(admitted=der["admitted"] and not fails, failures=fails, derivation=p.name,
                   derivation_sha256=_sha(p), references=files_a, semantic_controls=ctrl,
                   attainability_diagnostic=diag,
                   label=None if (der["admitted"] and not fails) else (
                       "no admitted pure-atom selection identity" if ident == common.ID_R8A else
                       "hold identity not admitted (non-gating)"))
        frozen[ident] = freeze(card, der, adm, _sha(STEP_B / f"{ident}.json"), man_sha)
        summary[ident] = adm

    # ---- gaussian1d-v3
    gc = cards[common.ID_G1D]
    s = gc["sampled"]
    scorer = score_cells.g1d_batch_scorer(score_cells.g1d_spec(gc))
    parity = g1d_parity(gc, scorer)
    t_seeds = list(range(s["threshold_seeds"][0], s["threshold_seeds"][1] + 1))
    a_seeds = list(range(s["admission_seeds"][0], s["admission_seeds"][1] + 1))
    if len(t_seeds) != s["threshold_n"] or len(a_seeds) != s["admission_n"]:
        raise SystemExit("g1d seed ranges do not match threshold_n / admission_n")
    log("g1d_replicates_start", threshold_n=len(t_seeds), admission_n=len(a_seeds), scorer_parity=parity)
    T = g1d_replicates(gc, t_seeds, scorer)
    A = g1d_replicates(gc, a_seeds, scorer)
    der_g = gap_v3.derive_continuous(gc, T, A)
    p = ADM / f"{common.ID_G1D}-derivation.json"
    common.write_json(p, gap_v3._jsonable(der_g))
    fails = list(der_g["admission"]["failures"]) + ([] if parity else ["batched scorer != master score_samples"])
    adm = dict(admitted=der_g["admitted"] and parity, failures=fails, derivation=p.name, derivation_sha256=_sha(p),
               scorer_parity=parity, label=None if der_g["admitted"] and parity else
               "gaussian1d-v3 not admitted: no selection (BLOCKED)")
    frozen[common.ID_G1D] = freeze(gc, der_g, adm, _sha(STEP_B / f"{common.ID_G1D}.json"), man_sha)
    summary[common.ID_G1D] = adm
    log("g1d_derived", admitted=adm["admitted"], failures=fails)

    # ---- H1
    hc = cards[common.ID_H1]
    hk = dict(law=line3_law.DECLARED, rows=common.ROWS)
    refs_h = build_refs(hc, hk)
    margins = {}
    for name, (Tb, _) in refs_h.items():
        mval, edge = line3_law.DECLARED.edge_margin(Tb.astype(np.float64))
        margins[name] = dict(margin=mval, edge=edge, ok=bool(mval >= line3_law.EDGE_MARGIN_MIN))
    edge_ok = all(v["ok"] for v in margins.values())
    oracle_h = exact_eval.line3_oracle_metrics(law=line3_law.DECLARED, grid_points=200001, tail=1e-17)
    der_1, met_1 = derive_exact_identity(hc, refs_h, oracle_h)
    files_h = save_refs(common.ID_H1, refs_h, met_1)
    p = ADM / f"{common.ID_H1}-derivation.json"
    common.write_json(p, gap_v3._jsonable(der_1))
    log("h1_derived", admitted=der_1["admitted"], failures=der_1["admission"]["failures"], edge_margins_ok=edge_ok)
    fails = list(der_1["admission"]["failures"])
    if not edge_ok:
        fails.append("edge margin: " + ", ".join(f"{n} {v['margin']:.3g} at {v['edge']}" for n, v in margins.items()
                                                 if not v["ok"]))
    tmp = freeze(hc, der_1, None, _sha(STEP_B / f"{common.ID_H1}.json"), man_sha)
    cap = ctrl = None
    if der_1["admitted"]:
        import capacity
        cap, fitted = capacity.run(common.ID_H1, tmp, refs_h["witness"][0], log=log, tag="h1_capacity")
        np.save(ADM / "h1-capacity-fitted.npy", fitted)
        cap["fitted_file_sha256"] = _sha(ADM / "h1-capacity-fitted.npy")
        log("h1_capacity", passed=cap["passed"], failed=cap["failed"], max_abs_error=cap["max_abs_error"])
        if not cap["passed"]:
            fails.append(f"capacity control (D3) failed: {cap['failed']}")
        ctrl = semantic_controls(common.ID_H1, tmp, refs_h["witness"])
        if not ctrl["all_pass"]:
            fails.append(f"semantic controls failed: {[k for k, v in ctrl.items() if v is False]}")
    ok = der_1["admitted"] and not fails
    adm = dict(admitted=ok, failures=fails, derivation=p.name, derivation_sha256=_sha(p), references=files_h,
               edge_margins=margins, capacity_control=cap, semantic_controls=ctrl,
               label=None if ok else "no independent holdout")
    frozen[common.ID_H1] = freeze(hc, der_1, adm, _sha(STEP_B / f"{common.ID_H1}.json"), man_sha)
    summary[common.ID_H1] = adm

    # ---- write frozen cards + manifest
    for i, c in frozen.items():
        gap_v3.check_card(c)
        state, why = gap_v3.card_state(c)
        log("card_state", identity=i, state=state, why=why)
        (DECL / f"{i}.json").write_text(json.dumps(c, indent=2, sort_keys=True, allow_nan=False) + "\n")
    files = sorted([*(DECL / f"{i}.json" for i in IDS), *ADM.glob("*.json"), *ADM.glob("*.npz"),
                    *ADM.glob("*.npy"), Path(__file__).resolve(), V3 / "controls" / "capacity.py"])
    man_c = dict(schema="competent-baseline-v3-manifest-v1", step="C", date=FROZEN_DATE,
                 step_b_manifest_sha256=man_sha, files={str(f.relative_to(O)): _sha(f) for f in files},
                 admitted={i: frozen[i]["admission"]["admitted"] for i in IDS})
    (DECL / "manifest.json").write_text(json.dumps(man_c, indent=2, sort_keys=True) + "\n")
    (DECL / "manifest.sha256").write_text(f"{_sha(DECL / 'manifest.json')}  manifest.json\n")
    log("done", admitted=man_c["admitted"], manifest_sha256=_sha(DECL / "manifest.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

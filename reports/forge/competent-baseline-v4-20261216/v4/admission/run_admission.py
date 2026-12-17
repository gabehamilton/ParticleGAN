"""Policy v4, step C (Admission): ONE deterministic pass that derives and freezes the proxy card's thresholds and its
admission verdict, before any candidate runs (SPEC-B section 3.4; FREEZE-PLAN step 2). The four v3 cards are already
frozen; they are only checked (byte copies bound by the step-B manifest) and listed in the step-C manifest.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT uv run --quiet --no-project --python 3.12 --with torch==2.15.0 \
        --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
        python -B admission/run_admission.py
    tail -f v4/logs/admission.log

Order: verify the declared checkout and the step-B manifest (files, bound code, owner documents) -> proxy references
(witness + 9 defects: proxy_law.build, float32, proxy_law.score_table) + closed-form oracle -> gap_v3.derive_exact ->
semantic controls on the real witness -> attainability control (capacity.run with the proxy scorer; GATING) ->
frozen card declarations/api-line1d-proxy-exact.json + step-C declarations/manifest.json (+ .sha256) listing all five
cards. Refuses to overwrite a frozen card. ``admit`` is law/scorer-parametric so tests run it on a synthetic law only.
"""
from __future__ import annotations

import copy
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
V4 = Path(__file__).resolve().parents[1]
for _p in (V4, V4 / "lib", V4 / "run", V4 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib import common  # noqa: E402

import numpy as np  # noqa: E402

import gap_v3  # noqa: E402
import proxy_law  # noqa: E402

O = common.O
STEP_B = V4 / "declarations" / "step-B"
DECL = V4 / "declarations"
ADM = V4 / "admission"
LOG = V4 / "logs" / "admission.log"
FROZEN_DATE = "2026-12-16"
MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"
V3_CARD_IDS = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1)
ALL_IDS = (*V3_CARD_IDS, common.ID_PROXY)
DAMAGE_X = -4.0                       # outside every core of the declared law (core 0 is [-2.1, -0.9])


def log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = gap_v3._jsonable(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw))
    line = json.dumps(rec, sort_keys=True)
    with LOG.open("a") as f:
        f.write(line + "\n")
    print(line[:400], flush=True)


def _sha(p):
    return common.sha256_file(p)


# ---------------------------------------------------------------- step-B binding
def verify_step_b(step_b=STEP_B):
    """(manifest doc, manifest sha, step-B proxy card). Every file, bound code and owner document must be unchanged."""
    try:
        man, sha = common.bound_manifest(step_b, MANIFEST_SCHEMA)
    except common.ManifestError as e:
        raise SystemExit(f"step-B manifest not bound: {e}")
    if man.get("step") != "B":
        raise SystemExit(f"step-B manifest step {man.get('step')!r} != 'B'")
    bad = [k for sect in ("files", "bound_code", "owner_documents") for k, v in man.get(sect, {}).items()
           if not (O / k).is_file() or _sha(O / k) != v]
    if bad:
        raise SystemExit(f"step-B binding broken (changed since step B): {bad}")
    if man["build"]["commit"] != common.MASTER_COMMIT_FULL:
        raise SystemExit(f"step B was declared on {man['build']['commit']}, this process runs {common.MASTER_COMMIT_FULL}")
    card = json.loads((step_b / f"{common.ID_PROXY}.json").read_text())
    if gap_v3.card_state(card)[0] != "NOT_FROZEN":
        raise SystemExit("step-B proxy card is not NOT_FROZEN")
    for i in V3_CARD_IDS:
        if common.manifest_entry(man, DECL / f"{i}.json") != _sha(DECL / f"{i}.json"):
            raise SystemExit(f"{i}: the v3 card copy is not the one the step-B manifest binds")
    log("step_b_verified", manifest_sha256=sha, files=len(man["files"]), bound_code=len(man["bound_code"]))
    return man, sha, card


# ---------------------------------------------------------------- references, derivation, controls (law-parametric)
def as_table(X):
    T = np.ascontiguousarray(np.asarray(X, dtype=np.float64).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def build_refs(card, law):
    out = {"witness": as_table(proxy_law.build(card["witness"], law))}
    for name, spec in card["defects"].items():
        out[name] = as_table(proxy_law.build(spec, law))
    return out


def score_refs(refs, scorer):
    return {name: scorer(common.ID_PROXY, T, sha) for name, (T, sha) in refs.items()}


def damage_control(card, witness, scorer):
    """Moving the first k rows of component 0 (component-major) to DAMAGE_X flips the frozen joint gate (smallest k)."""
    T, _ = witness
    for k in range(1, 129):
        D = T.copy()
        D[:k, 0] = np.float32(DAMAGE_X)
        jg = gap_v3.joint_gate(card, scorer(common.ID_PROXY, D, common.table_sha256(D)))
        if not jg["passed"]:
            return dict(passed=True, flipping_k=k, failed=jg["failed"])
    return dict(passed=False, flipping_k=None, failed=[])


def semantic_controls(card, witness, scorer, oracle):
    """Wrong-formula / wrong-evaluator controls on the REAL witness, after thresholds are frozen."""
    T, sha = witness
    out = {}
    m = scorer(common.ID_PROXY, T, sha)
    out["witness_passes_joint_gate"] = bool(gap_v3.joint_gate(card, m)["passed"])
    bad = T.copy()
    bad[0, 0] = np.nan
    jb = gap_v3.joint_gate(card, scorer(common.ID_PROXY, bad, common.table_sha256(bad)))
    out["nan_row_fails_validity"] = (not jb["passed"]) and "validity" in jb["failed"]
    try:
        scorer(common.ID_PROXY, T, "0" * 64)
        out["wrong_sha_refused"] = False
    except ValueError:
        out["wrong_sha_refused"] = True
    try:
        scorer(common.ID_PROXY, oracle, sha)
        out["oracle_dict_refused"] = False
    except ValueError:
        out["oracle_dict_refused"] = True
    perm = np.random.default_rng(12345).permutation(len(T))
    Tp = np.ascontiguousarray(T[perm])
    mp = scorer(common.ID_PROXY, Tp, common.table_sha256(Tp))
    out["row_order_invariant"] = all(m[g["metric"]] == mp[g["metric"]] for g in card["gates"])
    dmg = damage_control(card, witness, scorer)
    out["damage_flips_joint_gate"] = dmg["passed"]
    out["all_pass"] = all(out.values())
    out["damage"] = dmg
    return out


def admit(card, law, scorer, *, capacity_steps=None, attainability=True):
    """Derive, control and freeze-ready admission of a proxy step-B card on ``law`` with ``scorer``. Returns
    (derivation, admission dict, refs, metrics, fitted table or None). Nothing is written."""
    gap_v3.check_card(card, "exact")
    refs = build_refs(card, law)
    metrics = score_refs(refs, scorer)
    oracle = proxy_law.oracle_metrics(law)
    witness_m = metrics["witness"]
    defects = {k: v for k, v in metrics.items() if k != "witness"}
    der = gap_v3.derive_exact(card, witness_m, defects, oracle)
    fails = list(der["admission"]["failures"])
    tmp = copy.deepcopy(card)
    tmp["thresholds"] = gap_v3.thresholds_block(der)
    ctrl, cap, fitted = None, None, None
    if der["admitted"]:
        ctrl = semantic_controls(tmp, refs["witness"], scorer, oracle)
        if not ctrl["all_pass"]:
            fails.append(f"semantic controls failed: {[k for k, v in ctrl.items() if v is False]}")
        if attainability:
            import capacity
            kw = {} if capacity_steps is None else dict(steps=capacity_steps)
            cap, fitted = capacity.run(common.ID_PROXY, tmp, refs["witness"][0], scorer=scorer,
                                       tag="proxy_attainability", **kw)
            cap["declared_steps"] = capacity_steps is None
            if not cap["passed"]:
                fails.append(f"attainability control failed: {cap['failed']}")
        else:
            fails.append("attainability control not run")
    ok = bool(der["admitted"]) and not fails
    adm = dict(admitted=ok, failures=fails, semantic_controls=ctrl, attainability_control=cap,
               oracle=oracle, label=None if ok else "no admitted gating proxy")
    return der, adm, refs, metrics, fitted


def freeze(card, der, admission, step_b_sha, man_sha):
    c = copy.deepcopy(card)
    c["thresholds"] = gap_v3.thresholds_block(der)
    if not admission["admitted"]:
        c["thresholds"]["admitted"] = False
        c["thresholds"]["admission_failures"] = list(admission["failures"])
    c["admission"] = admission
    c["frozen"] = dict(step="C", date=FROZEN_DATE, step_b_card_sha256=step_b_sha, step_b_manifest_sha256=man_sha,
                       rule="the step-B card plus thresholds (gap_v3.thresholds_block) and admission; nothing else "
                            "changed")
    return c


def main():
    common.ensure_master_on_path()
    import proxy_host
    if proxy_host.ProxyFixture.exact_scorer is not proxy_host.score_proxy_table:
        raise SystemExit("ProxyFixture.exact_scorer is not the provenance-guarded proxy scorer")
    target = DECL / f"{common.ID_PROXY}.json"
    if target.exists():
        raise SystemExit(f"{target} exists: the proxy card is frozen (never overwritten)")
    man, man_sha, card = verify_step_b()
    ADM.mkdir(parents=True, exist_ok=True)
    der, adm, refs, metrics, fitted = admit(card, proxy_law.DECLARED, proxy_law.score_table)
    p = ADM / f"{common.ID_PROXY}-derivation.json"
    common.write_json(p, gap_v3._jsonable(der))
    npz = ADM / f"{common.ID_PROXY}-references.npz"
    np.savez(npz, **{n: T for n, (T, _) in refs.items()})
    common.write_json(ADM / f"{common.ID_PROXY}-references.json", gap_v3._jsonable(dict(
        identity=common.ID_PROXY, file=npz.name, sha256=_sha(npz),
        tables={n: dict(table_sha256=sha, shape=list(T.shape)) for n, (T, sha) in refs.items()}, metrics=metrics)))
    if fitted is not None:
        np.save(ADM / "proxy-attainability-fitted.npy", fitted)
        adm["attainability_control"]["fitted_file_sha256"] = _sha(ADM / "proxy-attainability-fitted.npy")
    adm.update(derivation=p.name, derivation_sha256=_sha(p), references=npz.name, references_sha256=_sha(npz))
    log("proxy_admission", admitted=adm["admitted"], failures=adm["failures"],
        taus={r["key"]: r["tau"] for r in der["gates"]})
    frozen = freeze(card, der, gap_v3._jsonable(adm), _sha(STEP_B / f"{common.ID_PROXY}.json"), man_sha)
    gap_v3.check_card(frozen)
    target.write_text(json.dumps(frozen, indent=2, sort_keys=True, allow_nan=False) + "\n")
    log("card_state", identity=common.ID_PROXY, state=gap_v3.card_state(frozen)[0])
    files = sorted([*(DECL / f"{i}.json" for i in ALL_IDS), *ADM.glob("*.json"), *ADM.glob("*.npz"),
                    *ADM.glob("*.npy")])
    admitted = {i: gap_v3.card_state(json.loads((DECL / f"{i}.json").read_text()))[0] == "ADMITTED" for i in ALL_IDS}
    man_c = dict(schema=MANIFEST_SCHEMA, step="C", date=FROZEN_DATE, step_b_manifest_sha256=man_sha,
                 build=man["build"], files={str(f.relative_to(O)): _sha(f) for f in files},
                 bound_code=man["bound_code"], admitted=admitted)
    (DECL / "manifest.json").write_text(json.dumps(man_c, indent=2, sort_keys=True) + "\n")
    (DECL / "manifest.sha256").write_text(f"{_sha(DECL / 'manifest.json')}  manifest.json\n")
    log("done", admitted=admitted, manifest_sha256=_sha(DECL / "manifest.json"))
    return 0 if admitted[common.ID_PROXY] else 1


if __name__ == "__main__":
    raise SystemExit(main())

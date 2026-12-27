"""P3 (admit): ONE deterministic pass that derives and freezes the pre-H2 card's thresholds and admission verdict.

Binding: placement/preh2/DESIGN.md sections 3.4 and 5 (adapted from v5 preh1/admit_preh1.py). No candidate, recipe
or data-driven training runs here; the only fit is the declared attainability control (capacity.run, 20000 Adam
steps on the witness) on the r4 checkout (the step-B build block).

    ${=PYC} preh2/admit_preh2.py            # tail -f v6/logs/preh2-admission.log

Order: verify the step-B manifest (files, bound code, build == this process's checkout) -> preh2_law.preview: the
witness and 12 defects (preh2_law.build, float32), edge margins, scores (preh2_law.score_table), closed-form oracle,
gap_v3.derive_exact, power check (ii) tau(mix_ks<=) <= .0233 and the coherent-offset band (critique I4) -> semantic
controls 1-10 and power check (i) -> attainability -> frozen card preh2/api-line1d-preh2-exact.json + step-C
manifest preh2/manifest.json (+ .sha256). Exit 0 ADMITTED, 1 NOT_ADMITTED (stop and report; DESIGN note 3). Refuses
to overwrite a frozen card. ``admit`` is law/scorer/fixture-parametric so tests run it on SYNTHETIC laws only.

Pre-H2 deltas from pre-H1: control 7 scores the witness under BOTH wrong laws (H1 and pre-H1); control 9's negative
streams are H1's and pre-H1's; control 10's fresh process checks pre-H1's law sha too; the coherent-offset band is a
gating control (pre-H1's min delta* <= min_(k,s) delta* <= .0076; OFFSET_BAND_GATING, owner decision 9). The draw
already rejected every law whose preview fails (criterion ``admissible``), so P3 re-verifies it deterministically.
"""
from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
import common  # noqa: E402  (v7: the bound v7 common; holdout_v7.bind put it and the paths on sys.path)
if getattr(common, "HOLDOUT_LIB", None) is None:
    raise ImportError("v7 copy: import only after holdout_v7.bind (common has no holdout binding)")
V6 = common.V6   # v7: the bound common's root (O/v7)

import numpy as np  # noqa: E402

import gap_v3  # noqa: E402
import preh2_law  # noqa: E402

O = common.O
ID = common.ID_PREH2
PREH2 = common.PREH2_DIR
STEP_B = common.PREH2_STEP_B
ADM = PREH2 / "admission"
LOG = common.HOLDOUT_ADMISSION_LOG     # v7: v7/logs/holdout-<kind>-admission.log
H1_LAW_SHA256 = "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4"
H1_EXACT_IDS = sorted([common.ID_R8A, common.ID_R8H, common.ID_H1])
SAMPLER_N = 4096
RANK_BLOCK_GATE = "mix_ks<="          # power (i) must fail through this gate (the metric of the v4 proxy miss)
OFFSET_BAND_GATING = True             # critique I4 / owner decision 9: False would make the band report-only


def log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(gap_v3._jsonable(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw)), sort_keys=True)
    with LOG.open("a") as f:
        f.write(line + "\n")
    print(line[:400], flush=True)


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    import os
    return os.path.relpath(Path(p).resolve(), O)


# ---------------------------------------------------------------- step-B binding
def verify_step_b(step_b=STEP_B):
    """(manifest, manifest sha, step-B card). Every file and bound-code sha must hold; build == this checkout."""
    try:
        man, sha = common.bound_manifest(step_b, common.PREH2_MANIFEST_SCHEMA)
    except common.ManifestError as e:
        raise SystemExit(f"pre-H2 step-B manifest not bound: {e}")
    if man.get("step") != "B":
        raise SystemExit(f"pre-H2 step-B manifest step {man.get('step')!r} != 'B'")
    bad = [k for sect in ("files", "bound_code") for k, v in man.get(sect, {}).items()
           if not (O / k).is_file() or _sha(O / k) != v]
    if bad:
        raise SystemExit(f"pre-H2 step-B binding broken (changed since P2): {bad}")
    if man["build"]["commit"] != common.MASTER_COMMIT_FULL:
        raise SystemExit(f"P2 declared {man['build']['commit']}, this process runs {common.MASTER_COMMIT_FULL}")
    card_path = Path(step_b) / f"{ID}.json"
    if common.manifest_entry(man, card_path) != _sha(card_path):
        raise SystemExit("the step-B card is not the one the step-B manifest binds")
    card = json.loads(card_path.read_text())
    if gap_v3.card_state(card)[0] != "NOT_FROZEN":
        raise SystemExit("the step-B pre-H2 card is not NOT_FROZEN")
    return man, sha, card


# ---------------------------------------------------------------- references (law-parametric)
def as_table(X):
    T = np.ascontiguousarray(np.asarray(X, dtype=np.float64).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def summary(der):
    """Per gate: tau, L, U, binding defect, tau/L and U/tau (pre-H1 critique I4 report)."""
    out = {}
    for r in der["gates"]:
        tau, L, U = r.get("tau"), r.get("L"), r.get("U")
        ok = tau is not None and all(isinstance(v, (int, float)) and math.isfinite(v) for v in (tau, L, U))
        out[r["key"]] = dict(tau=tau, L=L, U=U, binding_defect=r.get("binding_defect"),
                             tau_over_L=(tau / L) if ok and L > 0 else None,
                             U_over_tau=(U / tau) if ok and tau > 0 else None)
    return out


# ---------------------------------------------------------------- controls (law/scorer/fixture-parametric)
def damage_control(card, witness, scorer, x):
    """Moving the first k rows of component 0 (component-major) to ``x`` flips the frozen joint gate (smallest k)."""
    T, _ = witness
    for k in range(1, 129):
        D = T.copy()
        D[:k, 0] = np.float32(x)
        jg = gap_v3.joint_gate(card, scorer(ID, D, common.table_sha256(D)))
        if not jg["passed"]:
            return dict(passed=True, flipping_k=k, x=x, failed=jg["failed"])
    return dict(passed=False, flipping_k=None, x=x, failed=[])


def _refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def wrong_laws():
    """{name: law} for control 7 and control 9's negative streams: H1 (line3_law.DECLARED) and pre-H1."""
    import line3_law
    return {"h1": line3_law.DECLARED, "preh1": preh2_law.preh1_reference()[0]}


def sampler_control(fixture_class, law, n=SAMPLER_N, wrong=None):
    """Control 9: the fixture's data sampler on its critic stream (Generator seed 0) is byte-equal to
    sample_line3(law=law), differs from each wrong law's stream, lies within 4 binomial sd of law's masses (core
    fractions); every wrong stream (a fixture wrongly bound to H1 or pre-H1) fails that test. No fixture is built and no
    recipe is constructed."""
    import torch
    import line3_law
    wrong = wrong_laws() if wrong is None else wrong
    gen = lambda: torch.Generator(device="cpu").manual_seed(common.SEED)  # noqa: E731
    host = fixture_class.sample(n, gen()).numpy()
    ref = line3_law.sample_line3(n, gen(), law=law).numpy()
    fr = preh2_law.core_fractions(host, law)
    neg = {}
    for name, w in wrong.items():
        s = line3_law.sample_line3(n, gen(), law=w).numpy()
        f = preh2_law.core_fractions(s, law)
        neg[name] = dict(differs=host.tobytes() != s.tobytes(), core_fractions=f,
                         fails=not preh2_law.binomial_ok(f, law.masses, n))
    return dict(byte_equal_declared=host.tobytes() == ref.tobytes(), core_fractions=fr,
                within_4sd=preh2_law.binomial_ok(fr, law.masses, n), negatives=neg,
                differs_from_wrong=all(v["differs"] for v in neg.values()),
                wrong_streams_fail=all(v["fails"] for v in neg.values()), passed=None)


FRESH = r"""
import json, sys
lib, worktree, commit, source, score = sys.argv[1:6]
sys.path.insert(0, lib)
import common
common.configure(worktree, commit, source)
common.ensure_master_on_path()
import line3_law, exact_eval
before = dict(h1=line3_law.DECLARED.sha256(), ids=sorted(exact_eval.EXACT_IDENTITIES))
import numpy as np
import preh2_law, preh2_host
out = dict(before=before, after=dict(h1=line3_law.DECLARED.sha256(), ids=sorted(exact_eval.EXACT_IDENTITIES)),
           preh1=preh2_law.preh1_reference()[0].sha256(),
           scorer_bound=preh2_host.PreH2Fixture.__dict__["exact_scorer"].__func__ is preh2_host.score_preh2_table)
if score == "score":    # P3 only: the declared law exists; scores its witness through both paths
    out["declared_sha256"] = preh2_law.DECLARED().sha256()
    out["draw_law_sha256"] = preh2_law.DRAW()["law_sha256"]
    T = np.ascontiguousarray(preh2_law.build(preh2_law.CATALOG()["witness"]).astype("<f4"))
    sha = common.table_sha256(T)
    a = preh2_host.PreH2Fixture.exact_scorer(T, sha)
    b = preh2_law.score_table(common.ID_PREH2, T, sha)
    keys = ("mass_tv", "min_mass_ratio", "comp_w1", "comp_ks", "outlier_mass", "mix_ks", "guard", "law_sha256")
    out.update(scorer_equal=all(a[k] == b[k] for k in keys), guard=a["guard"], law_sha256=a["law_sha256"])
print(json.dumps(out))
"""


def fresh_process_control(score=True):
    """Control 10 in a fresh interpreter on this process's declared checkout: import order leaves H1's law and the
    exact identity table unchanged, pre-H1's law rebuilds, the fixture's scorer is the guarded one, and (``score``, P3
    only) both scoring paths give equal metrics on the declared witness. Tests call it with score=False."""
    proc = subprocess.run([sys.executable, "-B", str(common.HOLDOUT_LIB / "holdout_v7.py"), "fresh",   # v7: bind, then FRESH
                           common.HOLDOUT_KIND, str(common.HOLDOUT_V7), str(common.MASTER),
                           common.MASTER_COMMIT_FULL, common.MASTER_SOURCE_SHA256, "score" if score else "imports"],
                          capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        return dict(passed=False, error=proc.stderr[-2000:])
    r = json.loads(proc.stdout.strip().splitlines()[-1])
    ok = (r["before"] == r["after"] and r["after"]["h1"] == H1_LAW_SHA256 and r["after"]["ids"] == H1_EXACT_IDS
          and r["scorer_bound"] and r["preh1"] == preh2_law.PREH1_LAW_SHA256)
    if score:
        ok = ok and (r["scorer_equal"] and r["guard"] == preh2_law.GUARD_VERSION
                     and r["law_sha256"] == r["declared_sha256"] == r["draw_law_sha256"])
    return dict(r, passed=bool(ok))


def semantic_controls(card, refs, scorer, oracle, law, fixture_class, *, fresh_process=True, wrong=None):
    """Controls 1-10 and power check (i) on the witness of ``law``, after the thresholds are frozen in ``card``."""
    import exact_eval
    wrong = wrong_laws() if wrong is None else wrong
    T, sha = refs["witness"]
    out = {}
    m = scorer(ID, T, sha)
    out["1_witness_passes_joint_gate"] = bool(gap_v3.joint_gate(card, m)["passed"])
    bad = T.copy()
    bad[0, 0] = np.nan
    jb = gap_v3.joint_gate(card, scorer(ID, bad, common.table_sha256(bad)))
    out["2_nan_row_fails_validity"] = (not jb["passed"]) and "validity" in jb["failed"]
    out["3_wrong_sha_refused"] = _refused(lambda: scorer(ID, T, "0" * 64))
    out["4_oracle_dict_refused"] = _refused(lambda: scorer(ID, oracle, sha))
    perm = np.random.default_rng(12345).permutation(len(T))
    Tp = np.ascontiguousarray(T[perm])
    mp = scorer(ID, Tp, common.table_sha256(Tp))
    out["5_row_order_invariant"] = all(m[g["metric"]] == mp[g["metric"]] for g in card["gates"])
    dmg = damage_control(card, refs["witness"], scorer, preh2_law.damage_x(law))
    out["6_damage_flips_joint_gate"] = dmg["passed"]
    wrong_failed = {}
    for name, w in wrong.items():
        jw = gap_v3.joint_gate(card, exact_eval.line3_exact_metrics(T.astype(np.float64), None, law=w,
                                                                    rows=common.ROWS))
        wrong_failed[name] = None if jw["passed"] else jw["failed"]
    out["7_wrong_laws_fail_joint_gate"] = all(v is not None for v in wrong_failed.values())
    out["8_forbidden_fallback_refused"] = (all(_refused(lambda i=i: scorer(i, T, sha)) for i in preh2_law.REFUSED_IDS)
                                           and _refused(lambda: exact_eval.score_table(ID, T, sha)))
    smp = sampler_control(fixture_class, law, wrong=wrong)
    smp["passed"] = bool(smp["byte_equal_declared"] and smp["differs_from_wrong"] and smp["within_4sd"]
                         and smp["wrong_streams_fail"])
    out["9_sampler_binding"] = smp["passed"]
    fresh = fresh_process_control() if fresh_process else dict(passed=None, note="not run (synthetic test)")
    if fresh_process:
        out["10_fresh_process"] = fresh["passed"]
    rb_T, rb_sha = as_table(preh2_law.rank_block(law, common.ROWS))
    rb = gap_v3.joint_gate(card, scorer(ID, rb_T, rb_sha))
    out["power_i_rank_block_fails_joint_gate"] = (not rb["passed"]) and RANK_BLOCK_GATE in rb["failed"]
    detail = dict(damage=dmg, wrong_laws_failed=wrong_failed, sampler=smp, fresh_process=fresh,
                  rank_block=dict(params=preh2_law.RANK_BLOCK, component=preh2_law.narrowest(law),
                                  table_sha256=rb_sha, failed=rb["failed"], required_gate=RANK_BLOCK_GATE,
                                  fired={g: g in rb["failed"] for g in (gap_v3.gate_key(x) for x in card["gates"])}))
    return dict(out, all_pass=all(v is True for v in out.values()), detail=detail)


def admit(card, law, scorer, fixture_class, *, capacity_steps=None, attainability=True, fresh_process=True,
          offset_lower=None, wrong=None):
    """Derive, control and freeze-ready admission of a step-B card on ``law`` with ``scorer``. Returns
    (derivation, admission, refs, metrics, fitted table or None). Nothing is written. ``offset_lower`` defaults to
    pre-H1's min delta*. The deterministic part (derivation, edge margins, power (ii), offset band) is
    preh2_law.preview, which the draw's ``admissible`` criterion also runs."""
    gap_v3.check_card(card, "exact")
    pv = preh2_law.preview(card, law, scorer, offset_lower, gating=OFFSET_BAND_GATING)
    der, refs, metrics, oracle, tmp = pv["derivation"], pv["refs"], pv["metrics"], pv["oracle"], pv["card"]
    fails = list(pv["failures"])
    ctrl, cap, fitted = None, None, None
    if der["admitted"]:
        ctrl = semantic_controls(tmp, refs, scorer, oracle, law, fixture_class, fresh_process=fresh_process,
                                 wrong=wrong)
        if not ctrl["all_pass"]:
            fails.append(f"semantic/power controls failed: {[k for k, v in ctrl.items() if v is False]}")
        if attainability:
            import capacity
            kw = {} if capacity_steps is None else dict(steps=capacity_steps)
            cap, fitted = capacity.run(ID, tmp, refs["witness"][0], scorer=scorer, tag="preh2_attainability", **kw)
            cap["declared_steps"] = capacity_steps is None
            if not cap["passed"]:
                fails.append(f"attainability control failed: {cap['failed']}")
        else:
            fails.append("attainability control not run")
    ok = bool(der["admitted"]) and not fails
    adm = dict(admitted=ok, failures=fails, semantic_controls=ctrl, attainability_control=cap, oracle=oracle,
               offset_band=pv["band"], edge_margins={n: dict(margin=mg, edge=e) for n, (mg, e) in pv["margins"].items()},
               power=dict(mix_ks_tau=pv["tau_mix"], mix_ks_bound=preh2_law.V4_MISS_MIX_KS,
                          mix_ks_bound_ok=pv["power_ii"]),
               derivation_summary=summary(der), label=None if ok else "NOT_ADMITTED")
    return der, adm, refs, metrics, fitted


def freeze(card, der, admission, step_b_card_sha, man_sha, frozen_utc):
    c = copy.deepcopy(card)
    c["thresholds"] = gap_v3.thresholds_block(der)
    if not admission["admitted"]:
        c["thresholds"]["admitted"] = False
        c["thresholds"]["admission_failures"] = list(admission["failures"])
    c["admission"] = admission
    c["frozen"] = dict(step="C", utc=frozen_utc, step_b_card_sha256=step_b_card_sha, step_b_manifest_sha256=man_sha,
                       rule="the step-B card plus thresholds (gap_v3.thresholds_block) and admission; nothing else "
                            "changed")
    return c


def main():
    common.ensure_master_on_path()
    import preh2_host
    if (type(preh2_host.PreH2Fixture.__dict__.get("exact_scorer")) is not staticmethod
            or preh2_host.PreH2Fixture.exact_scorer is not preh2_host.score_preh2_table):
        raise SystemExit("PreH2Fixture.exact_scorer is not the provenance-guarded pre-H2 scorer")
    target = PREH2 / f"{ID}.json"
    if target.exists() or (PREH2 / "manifest.json").exists():
        raise SystemExit(f"{target} or the step-C manifest exists: the pre-H2 card is frozen (never overwritten)")
    if common.PREH2_LEDGER.exists():
        raise SystemExit(f"{common.PREH2_LEDGER} exists: the identity has been observed; P3 refuses")
    man, man_sha, card = verify_step_b()
    log("step_b_verified", manifest_sha256=man_sha, files=len(man["files"]), bound_code=len(man["bound_code"]))
    ADM.mkdir(parents=True, exist_ok=True)
    der, adm, refs, metrics, fitted = admit(card, preh2_law.DECLARED(), preh2_law.score_table,
                                            preh2_host.PreH2Fixture)
    p = ADM / f"{ID}-derivation.json"
    common.write_json(p, gap_v3._jsonable(der))
    npz = ADM / f"{ID}-references.npz"
    np.savez(npz, **{n: T for n, (T, _) in refs.items()})
    common.write_json(ADM / f"{ID}-references.json", gap_v3._jsonable(dict(
        identity=ID, file=npz.name, sha256=_sha(npz),
        tables={n: dict(table_sha256=sha, shape=list(T.shape)) for n, (T, sha) in refs.items()}, metrics=metrics)))
    if fitted is not None:
        np.save(ADM / "preh2-attainability-fitted.npy", fitted)
        adm["attainability_control"]["fitted_file_sha256"] = _sha(ADM / "preh2-attainability-fitted.npy")
    adm.update(derivation=p.name, derivation_sha256=_sha(p), references=npz.name, references_sha256=_sha(npz))
    log("preh2_admission", admitted=adm["admitted"], failures=adm["failures"], summary=adm["derivation_summary"],
        offset_band=adm["offset_band"])
    frozen_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    frozen = freeze(card, der, gap_v3._jsonable(adm), _sha(STEP_B / f"{ID}.json"), man_sha, frozen_utc)
    gap_v3.check_card(frozen)
    target.write_text(json.dumps(frozen, indent=2, sort_keys=True, allow_nan=False) + "\n")
    state = gap_v3.card_state(frozen)[0]
    log("card_state", identity=ID, state=state)
    files = sorted([target, *ADM.glob("*.json"), *ADM.glob("*.npz"), *ADM.glob("*.npy")])
    man_c = dict(schema=common.PREH2_MANIFEST_SCHEMA, step="C", identity=ID, frozen_utc=frozen_utc,
                 step_b_manifest_sha256=man_sha, build=man["build"], files={_rel(f): _sha(f) for f in files},
                 bound_code=man["bound_code"], admitted={ID: state == "ADMITTED"})
    (PREH2 / "manifest.json").write_text(json.dumps(man_c, indent=2, sort_keys=True) + "\n")
    (PREH2 / "manifest.sha256").write_text(f"{_sha(PREH2 / 'manifest.json')}  manifest.json\n")
    log("done", state=state, manifest_sha256=_sha(PREH2 / "manifest.json"))
    return 0 if state == "ADMITTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

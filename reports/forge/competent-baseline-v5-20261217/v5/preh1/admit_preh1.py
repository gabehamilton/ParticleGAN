"""P3 (admit): ONE deterministic pass that derives and freezes the pre-H1 card's thresholds and admission verdict.

Binding: placement/preh1/DESIGN.md sections 3.4 and 5 (note 2), critique I4 (power controls) and I7 (sampler
differential). No candidate, recipe or data-driven training runs here; the only fit is the declared attainability
control (capacity.run, 20000 Adam steps on the witness).

    python -B preh1/admit_preh1.py            # tail -f v5/logs/preh1-admission.log

Order: verify the step-B manifest (files, bound code, build == this process's checkout) -> build the witness and 12
defects (preh1_law.build, float32) -> edge margins -> score (preh1_law.score_table) -> closed-form oracle ->
gap_v3.derive_exact -> power check (ii) tau(mix_ks<=) <= .0233 -> semantic controls 1-10 and power check (i) rank
block on the real witness (it must fail the joint gate THROUGH mix_ks<=, the metric of the v4 miss) -> attainability -> frozen card preh1/api-line1d-preh1-exact.json + step-C manifest
preh1/manifest.json (+ .sha256). Exit 0 ADMITTED, 1 NOT_ADMITTED (stop and report; DESIGN note 3). Refuses to
overwrite a frozen card. ``admit`` is law/scorer/fixture-parametric so tests run it on SYNTHETIC laws only.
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
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run", V5 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

import numpy as np  # noqa: E402

import gap_v3  # noqa: E402
import preh1_law  # noqa: E402

O = common.O
ID = common.ID_PREH1
PREH1 = common.PREH1_DIR
STEP_B = common.PREH1_STEP_B
ADM = PREH1 / "admission"
LOG = V5 / "logs" / "preh1-admission.log"
H1_LAW_SHA256 = "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4"
H1_EXACT_IDS = sorted([common.ID_R8A, common.ID_R8H, common.ID_H1])
SAMPLER_N = 4096
RANK_BLOCK_GATE = "mix_ks<="          # power (i) must fail through this gate (the metric of the v4 proxy miss)


def log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(gap_v3._jsonable(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw)), sort_keys=True)
    with LOG.open("a") as f:
        f.write(line + "\n")
    print(line[:400], flush=True)


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(O)) if p.is_relative_to(O) else str(p)


# ---------------------------------------------------------------- step-B binding
def verify_step_b(step_b=STEP_B):
    """(manifest, manifest sha, step-B card). Every file and bound-code sha must hold; build == this checkout."""
    try:
        man, sha = common.bound_manifest(step_b, common.PREH1_MANIFEST_SCHEMA)
    except common.ManifestError as e:
        raise SystemExit(f"pre-H1 step-B manifest not bound: {e}")
    if man.get("step") != "B":
        raise SystemExit(f"pre-H1 step-B manifest step {man.get('step')!r} != 'B'")
    bad = [k for sect in ("files", "bound_code") for k, v in man.get(sect, {}).items()
           if not (O / k).is_file() or _sha(O / k) != v]
    if bad:
        raise SystemExit(f"pre-H1 step-B binding broken (changed since P2): {bad}")
    if man["build"]["commit"] != common.MASTER_COMMIT_FULL:
        raise SystemExit(f"P2 declared {man['build']['commit']}, this process runs {common.MASTER_COMMIT_FULL}")
    card_path = Path(step_b) / f"{ID}.json"
    if common.manifest_entry(man, card_path) != _sha(card_path):
        raise SystemExit("the step-B card is not the one the step-B manifest binds")
    card = json.loads(card_path.read_text())
    if gap_v3.card_state(card)[0] != "NOT_FROZEN":
        raise SystemExit("the step-B pre-H1 card is not NOT_FROZEN")
    return man, sha, card


# ---------------------------------------------------------------- references (law-parametric)
def as_table(X):
    T = np.ascontiguousarray(np.asarray(X, dtype=np.float64).astype(common.TABLE_DTYPE))
    return T, common.table_sha256(T)


def build_refs(card, law):
    out = {"witness": as_table(preh1_law.build(card["witness"], law))}
    for name, spec in card["defects"].items():
        out[name] = as_table(preh1_law.build(spec, law))
    return out


def edge_margins(refs, law):
    """{name: (margin, edge)} and the names closer than line3_law.EDGE_MARGIN_MIN (INDETERMINATE)."""
    import line3_law
    margins = {n: law.edge_margin(T.astype(np.float64)) for n, (T, _) in refs.items()}
    return margins, sorted(n for n, (m, _) in margins.items() if not m >= line3_law.EDGE_MARGIN_MIN)


def score_refs(refs, scorer):
    return {name: scorer(ID, T, sha) for name, (T, sha) in refs.items()}


def summary(der):
    """Per gate: tau, L, U, binding defect, tau/L and U/tau (critique I4 report)."""
    out = {}
    for r in der["gates"]:
        tau, L, U = r.get("tau"), r.get("L"), r.get("U")
        ok = tau is not None and all(isinstance(v, (int, float)) and math.isfinite(v) for v in (tau, L, U))
        out[r["key"]] = dict(tau=tau, L=L, U=U, binding_defect=r.get("binding_defect"),
                             tau_over_L=(tau / L) if ok and L > 0 else None, U_over_tau=(U / tau) if ok and tau > 0 else None)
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


def sampler_control(fixture_class, law, n=SAMPLER_N):
    """Control 9 (critique I7 differential): the fixture's data sampler on its critic stream (Generator seed 0) is
    byte-equal to sample_line3(law=law), differs from the H1 stream, lies within 4 binomial sd of law's masses (core
    fractions); the H1 stream (a fixture wrongly bound to line3_law.DECLARED) fails that test. No fixture is built
    and no recipe is constructed."""
    import torch
    import line3_law
    gen = lambda: torch.Generator(device="cpu").manual_seed(common.SEED)  # noqa: E731
    host = fixture_class.sample(n, gen()).numpy()
    ref = line3_law.sample_line3(n, gen(), law=law).numpy()
    h1 = line3_law.sample_line3(n, gen(), law=line3_law.DECLARED).numpy()
    fr, fr_h1 = preh1_law.core_fractions(host, law), preh1_law.core_fractions(h1, law)
    return dict(byte_equal_declared=host.tobytes() == ref.tobytes(), differs_from_h1=host.tobytes() != h1.tobytes(),
                core_fractions=fr, within_4sd=preh1_law.binomial_ok(fr, law.masses, n),
                h1_core_fractions=fr_h1, h1_stream_fails=not preh1_law.binomial_ok(fr_h1, law.masses, n),
                passed=None)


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
import preh1_law, preh1_host
out = dict(before=before, after=dict(h1=line3_law.DECLARED.sha256(), ids=sorted(exact_eval.EXACT_IDENTITIES)),
           declared_sha256=preh1_law.DECLARED.sha256(),
           scorer_bound=preh1_host.PreH1Fixture.__dict__["exact_scorer"].__func__ is preh1_host.score_preh1_table)
if score == "score":    # P3 only: scores the declared witness through both paths
    T = np.ascontiguousarray(preh1_law.build(preh1_law.WITNESS).astype("<f4"))
    sha = common.table_sha256(T)
    a = preh1_host.PreH1Fixture.exact_scorer(T, sha)
    b = preh1_law.score_table(common.ID_PREH1, T, sha)
    keys = ("mass_tv", "min_mass_ratio", "comp_w1", "comp_ks", "outlier_mass", "mix_ks", "guard", "law_sha256")
    out.update(scorer_equal=all(a[k] == b[k] for k in keys), guard=a["guard"], law_sha256=a["law_sha256"])
print(json.dumps(out))
"""


def fresh_process_control(score=True):
    """Control 10 in a fresh interpreter on this process's declared checkout: import order leaves H1's law and the
    exact identity table unchanged, the fixture's scorer is the guarded one, and (``score``, P3 only) both scoring
    paths give equal metrics on the declared witness. Tests call it with score=False (no real-law scoring)."""
    proc = subprocess.run([sys.executable, "-B", "-c", FRESH, str(V5 / "lib"), str(common.MASTER),
                           common.MASTER_COMMIT_FULL, common.MASTER_SOURCE_SHA256, "score" if score else "imports"],
                          capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        return dict(passed=False, error=proc.stderr[-2000:])
    r = json.loads(proc.stdout.strip().splitlines()[-1])
    ok = (r["before"] == r["after"] and r["after"]["h1"] == H1_LAW_SHA256 and r["after"]["ids"] == H1_EXACT_IDS
          and r["scorer_bound"] and r["declared_sha256"] == preh1_law.DRAW_LAW_SHA256)
    if score:
        ok = ok and r["scorer_equal"] and r["guard"] == preh1_law.GUARD_VERSION and r["law_sha256"] == r["declared_sha256"]
    return dict(r, passed=bool(ok))


def semantic_controls(card, refs, scorer, oracle, law, fixture_class, *, fresh_process=True):
    """Controls 1-10 and power check (i) on the witness of ``law``, after the thresholds are frozen in ``card``."""
    import exact_eval
    import line3_law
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
    dmg = damage_control(card, refs["witness"], scorer, preh1_law.damage_x(law))
    out["6_damage_flips_joint_gate"] = dmg["passed"]
    wrong = exact_eval.line3_exact_metrics(T.astype(np.float64), None, law=line3_law.DECLARED, rows=common.ROWS)
    jw = gap_v3.joint_gate(card, wrong)
    out["7_wrong_law_fails_joint_gate"] = not jw["passed"]
    out["8_forbidden_fallback_refused"] = (_refused(lambda: scorer(common.ID_H1, T, sha))
                                           and _refused(lambda: scorer(common.ID_PROXY, T, sha))
                                           and _refused(lambda: exact_eval.score_table(ID, T, sha)))
    smp = sampler_control(fixture_class, law)
    smp["passed"] = bool(smp["byte_equal_declared"] and smp["differs_from_h1"] and smp["within_4sd"]
                         and smp["h1_stream_fails"])
    out["9_sampler_binding"] = smp["passed"]
    fresh = fresh_process_control() if fresh_process else dict(passed=None, note="not run (synthetic test)")
    if fresh_process:
        out["10_fresh_process"] = fresh["passed"]
    rb_T, rb_sha = as_table(preh1_law.rank_block(law, common.ROWS))
    rb = gap_v3.joint_gate(card, scorer(ID, rb_T, rb_sha))
    # Power (i) must test the v4-miss metric itself: comp_ks alone would keep this control green even if mix_ks were
    # blind to the miss (review fix), so the rank block must fail through mix_ks<= (other gates may fire too).
    out["power_i_rank_block_fails_joint_gate"] = (not rb["passed"]) and RANK_BLOCK_GATE in rb["failed"]
    detail = dict(damage=dmg, wrong_law_failed=jw["failed"], sampler=smp, fresh_process=fresh,
                  rank_block=dict(params=preh1_law.RANK_BLOCK, component=preh1_law.narrowest(law),
                                  table_sha256=rb_sha, failed=rb["failed"], required_gate=RANK_BLOCK_GATE,
                                  fired={g: g in rb["failed"] for g in (gap_v3.gate_key(x) for x in card["gates"])}))
    return dict(out, all_pass=all(v is True for v in out.values()), detail=detail)


def admit(card, law, scorer, fixture_class, *, capacity_steps=None, attainability=True, fresh_process=True):
    """Derive, control and freeze-ready admission of a step-B card on ``law`` with ``scorer``. Returns
    (derivation, admission, refs, metrics, fitted table or None). Nothing is written."""
    gap_v3.check_card(card, "exact")
    refs = build_refs(card, law)
    margins, close = edge_margins(refs, law)
    metrics = score_refs(refs, scorer)
    oracle = preh1_law.oracle_metrics(law)
    der = gap_v3.derive_exact(card, metrics["witness"], {k: v for k, v in metrics.items() if k != "witness"}, oracle)
    fails = list(der["admission"]["failures"])
    if close:
        fails.append(f"edge margin: {close} within {1e-6} of an edge (INDETERMINATE)")
    tau_mix = next((r["tau"] for r in der["gates"] if r["key"] == "mix_ks<="), None)
    power_ii = tau_mix is not None and tau_mix <= preh1_law.V4_MISS_MIX_KS
    if tau_mix is not None and not power_ii:
        fails.append(f"power (ii): tau(mix_ks<=) {tau_mix} > {preh1_law.V4_MISS_MIX_KS} (the v4 miss would pass)")
    tmp = copy.deepcopy(card)
    tmp["thresholds"] = gap_v3.thresholds_block(der)
    ctrl, cap, fitted = None, None, None
    if der["admitted"]:
        ctrl = semantic_controls(tmp, refs, scorer, oracle, law, fixture_class, fresh_process=fresh_process)
        if not ctrl["all_pass"]:
            fails.append(f"semantic/power controls failed: {[k for k, v in ctrl.items() if v is False]}")
        if attainability:
            import capacity
            kw = {} if capacity_steps is None else dict(steps=capacity_steps)
            cap, fitted = capacity.run(ID, tmp, refs["witness"][0], scorer=scorer, tag="preh1_attainability", **kw)
            cap["declared_steps"] = capacity_steps is None
            if not cap["passed"]:
                fails.append(f"attainability control failed: {cap['failed']}")
        else:
            fails.append("attainability control not run")
    ok = bool(der["admitted"]) and not fails
    adm = dict(admitted=ok, failures=fails, semantic_controls=ctrl, attainability_control=cap, oracle=oracle,
               edge_margins={n: dict(margin=mg, edge=e) for n, (mg, e) in margins.items()},
               power=dict(mix_ks_tau=tau_mix, mix_ks_bound=preh1_law.V4_MISS_MIX_KS, mix_ks_bound_ok=power_ii),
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
    import preh1_host
    if (type(preh1_host.PreH1Fixture.__dict__.get("exact_scorer")) is not staticmethod
            or preh1_host.PreH1Fixture.exact_scorer is not preh1_host.score_preh1_table):
        raise SystemExit("PreH1Fixture.exact_scorer is not the provenance-guarded pre-H1 scorer")
    target = PREH1 / f"{ID}.json"
    if target.exists() or (PREH1 / "manifest.json").exists():
        raise SystemExit(f"{target} or the step-C manifest exists: the pre-H1 card is frozen (never overwritten)")
    if common.PREH1_LEDGER.exists():
        raise SystemExit(f"{common.PREH1_LEDGER} exists: the identity has been observed; P3 refuses")
    man, man_sha, card = verify_step_b()
    log("step_b_verified", manifest_sha256=man_sha, files=len(man["files"]), bound_code=len(man["bound_code"]))
    ADM.mkdir(parents=True, exist_ok=True)
    der, adm, refs, metrics, fitted = admit(card, preh1_law.DECLARED, preh1_law.score_table, preh1_host.PreH1Fixture)
    p = ADM / f"{ID}-derivation.json"
    common.write_json(p, gap_v3._jsonable(der))
    npz = ADM / f"{ID}-references.npz"
    np.savez(npz, **{n: T for n, (T, _) in refs.items()})
    common.write_json(ADM / f"{ID}-references.json", gap_v3._jsonable(dict(
        identity=ID, file=npz.name, sha256=_sha(npz),
        tables={n: dict(table_sha256=sha, shape=list(T.shape)) for n, (T, sha) in refs.items()}, metrics=metrics)))
    if fitted is not None:
        np.save(ADM / "preh1-attainability-fitted.npy", fitted)
        adm["attainability_control"]["fitted_file_sha256"] = _sha(ADM / "preh1-attainability-fitted.npy")
    adm.update(derivation=p.name, derivation_sha256=_sha(p), references=npz.name, references_sha256=_sha(npz))
    log("preh1_admission", admitted=adm["admitted"], failures=adm["failures"], summary=adm["derivation_summary"])
    frozen_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    frozen = freeze(card, der, gap_v3._jsonable(adm), _sha(STEP_B / f"{ID}.json"), man_sha, frozen_utc)
    gap_v3.check_card(frozen)
    target.write_text(json.dumps(frozen, indent=2, sort_keys=True, allow_nan=False) + "\n")
    state = gap_v3.card_state(frozen)[0]
    log("card_state", identity=ID, state=state)
    files = sorted([target, *ADM.glob("*.json"), *ADM.glob("*.npz"), *ADM.glob("*.npy")])
    man_c = dict(schema=common.PREH1_MANIFEST_SCHEMA, step="C", identity=ID, frozen_utc=frozen_utc,
                 step_b_manifest_sha256=man_sha, build=man["build"], files={_rel(f): _sha(f) for f in files},
                 bound_code=man["bound_code"], admitted={ID: state == "ADMITTED"})
    (PREH1 / "manifest.json").write_text(json.dumps(man_c, indent=2, sort_keys=True) + "\n")
    (PREH1 / "manifest.sha256").write_text(f"{_sha(PREH1 / 'manifest.json')}  manifest.json\n")
    log("done", state=state, manifest_sha256=_sha(PREH1 / "manifest.json"))
    return 0 if state == "ADMITTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

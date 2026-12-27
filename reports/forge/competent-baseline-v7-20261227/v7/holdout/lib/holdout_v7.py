"""holdout_v7 (DESIGN-O3 option B, owner decision 5): the one thin binding of the v6 stage-P modules to a v7 holdout.

The stage-P modules are copies of v6: byte copies (``v7/holdout/lib/{preh2_law,preh2_host}.py``,
``v7/lib/common.py``) and declared diffs (``{admit,declare,receipt}_preh2.py`` + ``.v7.diff``, roots only; itests
apply each diff to the v6 bytes). They read their identity, paths and ledger from
``common``; this module is the only place those are set, once per process, for one holdout:

    common.ID_PREH2              -> api-line1d-v7-preh-exact | api-line1d-v7-h-exact   (draw_v7.IDENTITY)
    common.PREH2_DIR             -> v7/holdout/<kind>             (draw/, step-B/, admission/, card, FREEZE-RECEIPT)
    common.PREH2_STEP_B          -> v7/holdout/<kind>/step-B
    common.PREH2_LEDGER          -> v7/logs/holdout-<kind>-runs.jsonl   (the runner's run-once ledger; the law ledger
                                    v7/logs/law-<kind>-observations.jsonl is written by the queue before the runner)
    common.PREH2_MANIFEST_SCHEMA -> competent-baseline-v7-holdout-manifest-v1
    preh2_law.REFUSED_IDS        += PRE2 (both kinds) and pre-H (H): control 8's forbidden identities
    common.HOLDOUT_{KIND,V7,LIB,ADMISSION_LOG} -> read by the declared diffs (*.v7.diff) of the admit/declare/receipt
                                    copies and the runner copy: their roots come from this bound common, never from
                                    parents[1] (v7/holdout or v7/harness); they add nothing to sys.path. admit's LOG is
                                    v7/logs/holdout-<kind>-admission.log; its control 10 runs ``holdout_v7.py fresh``
                                    (bind in a fresh child, then the v6 FRESH text unchanged)

``common`` is the v7 byte copy, whose root is v7 (every v6 write path lands under v7); the binding refuses a process
that already imported another ``common`` or any stage-P module, and a second kind. Two holdouts never share a process
(module-level law cache). Wrong-law controls 7/9 get the exclusion set: H1, pre-H1, PRE2 and, for H, the pre-H law
(admit's ``wrong`` argument). The card is the v6 PRE2 card schema built here (``card``): the v6 ``declare_preh2.card``
reads the v6-shaped draw directory (beacon/owner/r4 receipt), which v7 does not have; its constants and ``fairness``
are reused. ``r4_binding`` and ``observation_plan.field`` carry the FC r4 and the draw's recipes, so the runner's
unchanged r4 and field checks apply. The runner is the v7 copy of ``run_preh2`` (declared diff) with ``FIELD`` set here.

CLI (each step needs its own owner approval; phase A/B builds run none of them):
    python -B v7/holdout/lib/holdout_v7.py run --kind preH --recipe NAME --out DIR
    python -B v7/holdout/lib/holdout_v7.py score --kind preH --recipe NAME --cell DIR   (one JSON record; records_v7)
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
HOLDOUT = HERE.parent
V7 = HOLDOUT.parent
O = V7.parent
V6 = O / "v6"
V7_COMMON = V7 / "lib" / "common.py"
RUNNER = V7 / "harness" / "run" / "run_preh2.py"
IDENTITIES = {"preH": "api-line1d-v7-preh-exact", "H": "api-line1d-v7-h-exact"}
PRE2_ID = "api-line1d-preh2-exact"
PRE2_DRAW = V6 / "preh2" / "draw" / "draw-result.json"
MANIFEST_SCHEMA = "competent-baseline-v7-holdout-manifest-v1"
FREEZE_SCHEMA = "competent-baseline-v7-holdout-freeze-receipt-v1"
OWNER_DOC = V7 / "owner" / "OWNER-DECISIONS-v7.md"     # mutable (owner appends): never bound; a snapshot is (item 5)
STREAM_REF_SCHEMA = "competent-baseline-v7-holdout-stream-ref-v1"
STAGE_P = ("preh2_law", "preh2_host", "admit_preh2", "declare_preh2", "receipt_preh2", "run_preh2")
COPIES = {"v7/holdout/lib/preh2_law.py": "v6/lib/preh2_law.py", "v7/holdout/lib/preh2_host.py": "v6/lib/preh2_host.py",
          "v7/lib/common.py": "v6/lib/common.py"}                    # byte copies
DIFFED = {"v7/holdout/lib/admit_preh2.py": "v6/preh2/admit_preh2.py",   # v6 bytes + <copy>.v7.diff (roots only)
          "v7/holdout/lib/declare_preh2.py": "v6/preh2/declare_preh2.py",
          "v7/holdout/lib/receipt_preh2.py": "v6/preh2/receipt_preh2.py",
          "v7/harness/run/run_preh2.py": "v6/run/run_preh2.py"}
_BOUND = {}


class Refused(RuntimeError):
    """The binding refuses (wrong process state, wrong kind, unbound files)."""


def anchor_path(kind, v7=V7):
    """The draw anchor a freeze receipt binds: pre-H = the floor commit, H = the selection receipt."""
    return Path(v7) / ("commit/FLOOR-COMMIT.json" if kind == "preH" else "selection/SELECTION-RECEIPT.json")


def paths(kind, v7=V7):
    d = Path(v7) / "holdout" / kind
    ident = IDENTITIES[kind]
    return dict(kind=kind, dir=d, step_b=d / "step-B", draw=d / "draw" / "draw-result.json", card=d / f"{ident}.json",
                admission=d / "admission", receipt=d / "FREEZE-RECEIPT.json",
                ledger=Path(v7) / "logs" / f"holdout-{kind}-runs.jsonl",
                law_ledger=Path(v7) / "logs" / f"law-{kind}-observations.jsonl",
                stream_ref=d / "stream-ref.json", owner_snapshot=d / "OWNER-DECISIONS-snapshot.md",
                admission_log=Path(v7) / "logs" / f"holdout-{kind}-admission.log")


def _load_common():
    c = sys.modules.get("common")
    if c is None:
        spec = importlib.util.spec_from_file_location("common", V7_COMMON)
        c = importlib.util.module_from_spec(spec)
        sys.modules["common"] = sys.modules["lib.common"] = c
        spec.loader.exec_module(c)
    elif Path(c.__file__).resolve() != V7_COMMON.resolve():
        raise Refused(f"common already imported from {c.__file__}, not the v7 byte copy")
    return c


def bind(kind, *, v7=V7, checkout=None, imports=True):
    """Bind this process to holdout ``kind`` (preH | H) under the v7 tree ``v7`` (a tmp world in itests) and return a
    namespace dict(kind, identity, paths, common, law, host, admit, declare, receipt). ``checkout`` = (worktree,
    commit) of the FC checkout configures and verifies it (HEAD, clean tree); it is required whenever the stage-P modules
    are imported (h1_host verifies the checkout at import). ``imports=False`` (control 10's child only) sets the
    common attributes and checkout and imports no stage-P module, so FRESH measures the import order itself."""
    if kind not in IDENTITIES:
        raise Refused(f"unknown holdout {kind!r}")
    v7 = Path(v7)
    if _BOUND:
        if (_BOUND["kind"], _BOUND["v7"]) != (kind, v7):
            raise Refused(f"process already bound to {_BOUND['kind']} under {_BOUND['v7']}")
        return _BOUND["ns"]
    early = [m for m in STAGE_P if m in sys.modules]
    if early:
        raise Refused(f"stage-P modules imported before the binding: {early}")
    common = _load_common()
    p = paths(kind, v7)
    common.ID_PREH2 = IDENTITIES[kind]
    common.PREH2_DIR, common.PREH2_STEP_B, common.PREH2_LEDGER = p["dir"], p["step_b"], p["ledger"]
    common.PREH2_MANIFEST_SCHEMA = MANIFEST_SCHEMA
    # read by the declared diffs of the admit/declare/receipt/run_preh2 copies (no module attribute is patched later)
    common.HOLDOUT_KIND, common.HOLDOUT_V7, common.HOLDOUT_LIB = kind, v7, HERE
    common.HOLDOUT_ADMISSION_LOG = p["admission_log"]
    if str(HERE) in sys.path:
        sys.path.remove(str(HERE))
    sys.path.insert(0, str(HERE))
    for extra in (V6 / "lib", V6 / "controls"):
        if str(extra) not in sys.path:
            sys.path.append(str(extra))
    if checkout is None and imports:
        raise Refused("the stage-P modules import h1_host, which needs the FC checkout (checkout=(worktree, commit))")
    if checkout is not None:
        try:
            common.configure(checkout[0], checkout[1], common.source_sha256(checkout[0]))
            common.ensure_master_on_path()
        except common.CheckoutError as e:
            raise Refused(f"FC checkout not verified: {e}") from None
    if not imports:
        _BOUND.update(kind=kind, v7=v7, ns=None)
        return None
    import preh2_law
    import preh2_host
    import admit_preh2
    import declare_preh2
    import receipt_preh2
    for m in (preh2_law, preh2_host, admit_preh2, declare_preh2, receipt_preh2):
        if Path(m.__file__).resolve().parent != HERE:
            raise Refused(f"{m.__name__} imported from {m.__file__}, not the v7 copy")
    refused = [PRE2_ID] + ([IDENTITIES["preH"]] if kind == "H" else [])
    preh2_law.REFUSED_IDS = tuple(preh2_law.REFUSED_IDS) + tuple(refused)
    ns = dict(kind=kind, identity=IDENTITIES[kind], paths=p, common=common, law=preh2_law, host=preh2_host,
              admit=admit_preh2, declare=declare_preh2, receipt=receipt_preh2, v7=v7, checkout=checkout)
    _BOUND.update(kind=kind, v7=v7, ns=ns)
    return ns


def runner(ns, field):
    """The v7 run_preh2 copy, imported after the binding, with ``FIELD`` = ``field`` (candidates_dir -> dict)."""
    if str(RUNNER.parent) not in sys.path:
        sys.path.insert(1, str(RUNNER.parent))
    import run_preh2
    if Path(run_preh2.__file__).resolve() != RUNNER.resolve():
        raise Refused(f"run_preh2 imported from {run_preh2.__file__}, not the v7 copy")
    run_preh2.FIELD = field
    run_preh2.BOUND_SOURCES = rebind_sources(run_preh2.BOUND_SOURCES, run_preh2.__file__)
    return run_preh2


def rebind_sources(sources, runner_file):
    """The runner's BOUND_SOURCES (resolved by the host against common.V3 = v7) rebound element-wise to v7-relative
    paths of the bytes this process executes: the runner copy, the v7 common copy and h1_host link, the holdout copies
    of preh2_host/preh2_law, else ../v6/<s>. Refuses a source with no file."""
    import os
    out = []
    for s in sources:
        name = Path(s).name
        p = Path(runner_file) if s.startswith("run/") else next(
            (q for q in (HERE / name, V7 / s, V6 / s) if q.is_file() and (q.parent != HERE or name in
                                                                            ("preh2_host.py", "preh2_law.py"))), None)
        if p is None:
            raise Refused(f"bound source {s} has no v7/v6 file")
        out.append(os.path.relpath(str(p), str(V7)))
    return tuple(out)


# ---------------------------------------------------------------- laws
def law_of_draw(ns, path):
    """(law, result) rebuilt from an accepted draw result (v7 or v6 PRE2) by the copy's law_from_spec; the law sha
    must reproduce the result's."""
    res = json.loads(Path(path).read_text())["result"]
    law = ns["law"].law_from_spec(res["spec"], res["identity"])
    if law.sha256() != res["law_sha256"]:
        raise Refused(f"{Path(path).name}: the law does not rebuild to law_sha256")
    return law, res


def wrong_laws(ns, preh_draw=None):
    """Controls 7 and 9: H1 and pre-H1 (admit_preh2.wrong_laws, unchanged) + PRE2 + (H) the pre-H law."""
    out = dict(ns["admit"].wrong_laws())
    out["pre2"] = law_of_draw(ns, PRE2_DRAW)[0]
    if ns["kind"] == "H":
        if preh_draw is None:
            raise Refused("the H wrong-law set needs the pre-H draw")
        out["preh"] = law_of_draw(ns, preh_draw)[0]
    return out


def fresh_child(kind, v7, worktree, commit, source, score):
    """Control 10's child (``holdout_v7.py fresh``, called by the admit copy's fresh_process_control): bind ``kind``
    without importing any stage-P module, then execute the v6 FRESH text of the admit copy unchanged (read as text, so
    no stage-P module precedes FRESH's "before"). FRESH's lib argument is this holdout lib."""
    bind(kind, v7=v7, checkout=(worktree, commit), imports=False)
    src = (HERE / "admit_preh2.py").read_text()
    fresh = src.split('FRESH = r\"\"\"', 1)[1].split('\"\"\"', 1)[0]
    sys.argv = ["fresh", str(HERE), worktree, commit, source, score]
    exec(compile(fresh, "admit_preh2.FRESH", "exec"), {"__name__": "__fresh__"})


# ---------------------------------------------------------------- P-steps: card, admission, freeze, receipt
def _rel(p):
    import os
    return os.path.relpath(Path(p).resolve(), O)


def _sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _json_bytes(v):
    """common.write_json's bytes (indent 1, sorted keys, no NaN, trailing newline)."""
    return (json.dumps(v, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()


def _bsha(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


def _manifest_bytes(files, step, **extra):
    """(manifest.json bytes, manifest.sha256 bytes, sha) of a manifest over {final path: bytes}."""
    man = dict(schema=MANIFEST_SCHEMA, step=step, files={_rel(f): _bsha(b) for f, b in files.items()}, **extra)
    mb = _json_bytes(man)
    return mb, f"{_bsha(mb)}  manifest.json\n".encode(), _bsha(mb)


def _staging(p):
    return p["dir"] / ".freeze-staging"


def _publish(p):
    """E28 (fix pass 7 A): publish a COMPLETE staged freeze (PLAN.json + files, written and fsynced before the
    COMPLETE marker) in plan order, the step-C manifest sidecar last (the commit point). Each file is an exclusive
    atomic create; an existing file with the same bytes is a resumed publish; different bytes refuse. Then the
    staging directory is removed. Returns (card path, step-C sha) or None when nothing complete is staged."""
    st = _staging(p)
    if not (st / "COMPLETE").is_file():
        return None
    L = _v7lib()
    plan = json.loads((st / "PLAN.json").read_text())
    for i, (dest, sha) in enumerate(plan["files"]):
        src = st / f"{i:02d}"
        if not src.is_file() and (O / dest).is_file() and _sha(O / dest) == sha:
            continue                    # E32: already published (tolerant of a staging file already gone)
        data = src.read_bytes()
        if _bsha(data) != sha:
            raise Refused(f"staged freeze file {i} does not match its plan sha (staging damaged)")
        L.write_once(O / dest, data)
    L.discard_dir(st)                   # E32: one rename, then delete (a kill leaves only a .done-* leftover)
    return p["card"], plan["step_c_sha256"]


def freeze_state(p):
    """'DONE' (step-C manifest + sidecar published), 'STAGED' (a complete staging to publish), 'PARTIAL' (a crashed
    attempt: incomplete staging, or published files without the commit point), or 'NONE'."""
    if (p["dir"] / "manifest.sha256").is_file() and (p["dir"] / "manifest.json").is_file():
        return "DONE"                   # E32: the commit point is published; any staging leftover is dead
    if (_staging(p) / "COMPLETE").is_file():
        return "STAGED"
    sb = p["step_b"] / f"{IDENTITIES[p['kind']]}.json"
    if _staging(p).exists() or p["card"].exists() or sb.exists():
        return "PARTIAL"
    return "NONE"


BOUND_CODE = tuple(sorted({*COPIES, *DIFFED, *(f"{d}.v7.diff" for d in DIFFED), "v7/holdout/lib/holdout_v7.py",
                           "v7/lib/h1_host.py", "v6/controls/capacity.py",
                           *(f"v6/lib/{n}.py" for n in ("exact_eval", "gap_v3", "tables", "served_pins", "preh2_chain",
                                                        "preh2_draw", "preh2_beacon", "preh2_bls_verify", "preh2_tsa",
                                                        "h1_host", "line3_law"))}))


def bound_code():
    """{O-relative path: sha256} of BOUND_CODE: the code behind a holdout card (the copies, this binding, the runner
    copy + its diff and the v6 modules they import). R0 binds the same files (make_declarations_v7.ADMISSION_CODE,
    ERRATA E6). Refuses a missing file."""
    missing = [r for r in BOUND_CODE if not (O / r).is_file()]
    if missing:
        raise Refused(f"holdout bound code missing: {missing}")
    return {r: _sha(O / r) for r in BOUND_CODE}


def card(ns, *, draw_path, rule_receipt, fc, fc_sha256, recipes, r4_host_sha256, law, catalog, candidate):
    """The NOT_FROZEN step-B card (v6 PRE2 schema) of this holdout. ``recipes`` = the draw's recipes (pre-H: floor
    survivors + r4; H: selected + r4) -> observation_plan.field; ``fc`` = the FC doc (r4 commit and census);
    ``candidate`` = the admission/execution checkout block (FC commit)."""
    P, H, Lw = ns["declare"], ns["host"], ns["law"]
    c = ns["common"]
    doc = json.loads(Path(draw_path).read_text())
    res = doc["result"]
    if doc.get("identity") != ns["identity"] or res.get("identity") != ns["identity"]:
        raise Refused("the draw result is not this holdout's identity")
    arch, shape = P.h1_host_shape()
    if arch != H.HOST:
        raise Refused("preh2_host.HOST differs from the H1 card's host.architecture block")
    case = H.preh2_case(law)
    if {k: case[k] for k in P.H1_SHAPE_KEYS} != shape:
        raise Refused(f"holdout case resources differ from the H1 card's host.case: {shape}")
    import exact_eval
    lib = lambda n: HERE / n  # noqa: E731
    cal = fc["calibration_reference"]
    r4 = dict(preset=cal["name"], commit=fc["checkout"]["commit"], recipe_dict_sha256=cal["recipe_dict_sha256"],
              host_resolved_recipe_sha256=r4_host_sha256)
    plan = dict(P.OBSERVATION_PLAN, field=list(recipes),
                order="FC preference order, then r4 (calibration only; cannot select or reject)",
                others="every other recipe is NOT_RUN on this holdout",
                enforced="run_preh2.run refuses a recipe outside `field`; cell_provenance marks its cell INVALID")
    barrier = dict(rule=("the designer never reads the holdout law, draw result, card, host tests or admission output; "
                         "they are read only by code (SPEC-v7 §4 Sealing); the committed field precedes the draw"),
                   guarded=["v7/logs barrier grep after every phase (control iv)",
                            "law single use: v7 law ledgers and R0 spent_laws"])
    return dict(
        schema=P.CARD_SCHEMA, id=ns["identity"], policy="competent-baseline-v7", created=doc.get("finished_utc")
        or datetime.now(timezone.utc).strftime("%Y-%m-%d"), cohort="atoms", rows=c.ROWS, dim=1,
        role=f"v7 {ns['kind']} holdout (fresh law, same family as H1/pre-H1/PRE2); never a Forge holdout",
        evidence_cohort=f"v7-{ns['kind']}-fresh-law: drawn after the timestamped anchor; FC precedes the draw",
        law=dict(case["law"], law_sha256=case["law_sha256"], law_object_sha256=law.sha256(),
                 module_law="preh2_law.DECLARED()", law_args=dict(law="preh2_law.DECLARED()", rows=c.ROWS)),
        declared_law_check={H.LAW_CHECK_KEY: law.sha256(),
                            "rule": "holdout_v7.law_of_draw: law_from_spec(draw spec) reproduces law_sha256"},
        draw=dict(rule=doc["rule"], kind=doc["kind"], result_file=_rel(draw_path), result_file_sha256=_sha(draw_path),
                  result_sha256=doc["result_sha256"], seed_sha256=doc["seed_sha256"], beacon=doc["beacon"],
                  gate=doc["gate"], rule_receipt=_rel(rule_receipt), rule_receipt_sha256=_sha(rule_receipt),
                  exclusions=doc["exclusions"], recipes=doc["recipes"]),
        field_commit=dict(path=_rel(fc_sha256[0]), sha256=fc_sha256[1]),
        references=dict(exclusions=doc["exclusions"]), r4_binding=r4,
        eligibility=dict(field=list(recipes), rule="the draw's recipes (FC order) + r4; FC census at the FC commit"),
        fairness=P.fairness(res), information_barrier=barrier, observation_plan=plan,
        host=dict(module=_rel(lib("preh2_host.py")), module_sha256=_sha(lib("preh2_host.py")),
                  host_class="preh2_host.PreH2Fixture", runner=_rel(RUNNER), runner_sha256=_sha(RUNNER),
                  architecture=H.HOST, architecture_source="equal to the H1 card host.architecture/case (asserted)",
                  case={k: case[k] for k in ("id", "kind", *P.H1_SHAPE_KEYS, "law_sha256", "role", "label_on_pass",
                                             "label_on_fail", "profile")},
                  recipe_rule="named explicitly; in observation_plan.field; FC census; executed exactly",
                  observation_ledger=_rel(c.PREH2_LEDGER)),
        checkpoints=dict(H.CHECKPOINT, note=H.CHECKPOINT_NOTE),
        sampling=dict(sampling_law="enumerated_prior_without_output_noise (256-row table, weights 1/256)",
                      host_sampling=H.SAMPLING, data_sampler="line3_law.sample_line3(n, generator, law=DECLARED())",
                      on_pin_failure="BLOCKED (no sampled fallback)", on_nonfinite="DIVERGED (numerical FAIL)"),
        evaluator=dict(function="exact_eval.line3_exact_metrics", via="preh2_law.score_table (provenance guard)",
                       version=exact_eval.EVALUATOR_VERSION, kwargs=dict(law="preh2_law.DECLARED()", rows=c.ROWS),
                       file=_rel(V6 / "lib" / "exact_eval.py"), file_sha256=_sha(V6 / "lib" / "exact_eval.py"),
                       guard_file=_rel(lib("preh2_law.py")), guard_sha256=_sha(lib("preh2_law.py")),
                       guard_version=Lw.GUARD_VERSION),
        gates=Lw.card_gates(law, catalog), structural=[], validity=["rows==256", "sum_w==1", "finite"],
        witness=dict(catalog["witness"], note="x_{k,i} = Q_k((i+.5)/a_k), component-major"),
        defects=dict(catalog["defects"]), catch_map=dict(catalog["catch_map"]),
        catch_map_source="preh2-law-draw-v1 derived block (law-relative catalog)",
        attainability_control=P.ATTAINABILITY, semantic_controls=P.SEMANTIC_CONTROLS,
        power_controls=dict(rank_block=dict(params=dict(Lw.RANK_BLOCK), component=Lw.narrowest(law)),
                            mix_ks_bound=dict(bound=Lw.V4_MISS_MIX_KS),
                            offset_band=dict(upper=Lw.OFFSET_U, gating=ns["admit"].OFFSET_BAND_GATING)),
        witness_code_sha256={_rel(p): _sha(p) for p in (V6 / "lib" / "exact_eval.py", V6 / "lib" / "line3_law.py",
                                                         V6 / "lib" / "tables.py", lib("preh2_law.py"))},
        verdict_rule="exact sustained PASS at the last 5 of 24 checks (D4)",
        claims=dict(P.CLAIMS, NOT_ADMITTED="no admitted holdout: the v7 selection is BLOCKED (no re-draw, G3)",
                    NOT_ADMITTED_R2="not applicable (no re-draw in v7-law-draw-v1)"),
        outcome_labels=P.OUTCOME_LABELS, thresholds=None, master=candidate)


def admit(ns, step_b_card, law, *, scorer=None, fixture_class=None, wrong=None, attainability=True,
          fresh_process=True, capacity_steps=None):
    """admit_preh2.admit unchanged on this holdout (wrong laws = the exclusion set). Returns its 5-tuple."""
    return ns["admit"].admit(step_b_card, law, scorer or ns["law"].score_table, fixture_class or ns["host"].PreH2Fixture,
                             attainability=attainability, fresh_process=fresh_process, wrong=wrong,
                             capacity_steps=capacity_steps)


def freeze(ns, step_b_card, der, adm, *, build, frozen_utc, extra_bound=()):
    """Write the freeze chain: step-B (NOT_FROZEN card + manifest with bound_code) -> step-C (frozen card via
    admit_preh2.freeze + derivation + manifest recording the step-B sha). Returns (card path, step-C sha).

    E28 (fix pass 7 A): every byte is computed first, staged in ``<dir>/.freeze-staging`` (fsynced, PLAN.json, then the
    COMPLETE marker) and published by _publish (step-C manifest sidecar last). A kill while staging leaves an
    incomplete staging that the next call discards; a kill while publishing is finished by the next call (or by
    ``freeze_resume``) from the staged bytes, never from a new admission. The gate reports any state but DONE as a
    retryable problem (check: ``retry: freeze incomplete``)."""
    A, p = ns["admit"], ns["paths"]
    g = __import__("gap_v3")
    state = freeze_state(p)
    if state == "STAGED":
        return _publish(p)
    if state == "DONE":
        _v7lib().discard_dir(_staging(p))             # E32: a leftover after the commit point is discarded
        raise Refused("a holdout card exists (never rewritten)")
    st = _staging(p)
    if state == "PARTIAL":
        if st.exists() and not (st / "COMPLETE").exists() and not p["card"].exists() and \
                not (p["step_b"] / f"{ns['identity']}.json").exists():
            _v7lib().discard_dir(st)                   # a crashed staging: nothing was published (E32: rename first)
        else:
            raise Refused("a partial freeze exists outside the staged protocol (owner decision)")
    L = _v7lib()
    sb = p["step_b"] / f"{ns['identity']}.json"
    sb_b = _json_bytes(step_b_card)
    code = dict(bound_code(), **{_rel(f): _sha(f) for f in extra_bound})
    bm, bs, b_sha = _manifest_bytes({sb: sb_b}, "B", bound_code=code, build=build, identity=ns["identity"])
    frozen = A.freeze(step_b_card, der, adm, _bsha(sb_b), b_sha, frozen_utc)
    frozen["admission"] = dict(g._jsonable(frozen["admission"]), derivation=f"{ns['identity']}-derivation.json")
    der_path = p["admission"] / frozen["admission"]["derivation"]
    der_b, card_b = _json_bytes(g._jsonable(der)), _json_bytes(frozen)
    cm, cs, c_sha = _manifest_bytes({p["card"]: card_b, der_path: der_b}, "C", step_b_manifest_sha256=b_sha,
                                    build=build, frozen_utc=frozen_utc, identity=ns["identity"])
    plan = [(sb, sb_b), (p["step_b"] / "manifest.json", bm), (p["step_b"] / "manifest.sha256", bs),
            (der_path, der_b), (p["card"], card_b), (p["dir"] / "manifest.json", cm),
            (p["dir"] / "manifest.sha256", cs)]
    st.mkdir(parents=True)
    for i, (_, data) in enumerate(plan):
        L.atomic_write(st / f"{i:02d}", data)
    L.atomic_write(st / "PLAN.json", json.dumps(dict(files=[(_rel(d), _bsha(b)) for d, b in plan],
                                                     step_c_sha256=c_sha), sort_keys=True))
    L.atomic_write(st / "COMPLETE", "")
    return _publish(p)


def freeze_resume(ns):
    """Finish publishing a complete staged freeze (no admission re-run); None when nothing is staged."""
    p = ns["paths"]
    if freeze_state(p) == "DONE":
        _v7lib().discard_dir(_staging(p))             # E32: discard a dead leftover; nothing to publish
        return None
    return _publish(p) if freeze_state(p) == "STAGED" else None


def freeze_receipt(ns, *, rule_receipt, anchor, field_commit, frozen_utc, owner_doc=OWNER_DOC):
    """Write FREEZE-RECEIPT.json (+ .sha256 via receipt_preh2.write): the keys receipt_preh2.verify checks (card,
    derivation, draw_result, rule_receipt, owner_doc, v5_records, v5_result, manifest shas) plus R0, the anchor, FC,
    the holdout stream reference (stream_ref, written by ``stream_ref`` after the card freeze) and the (absent) runner
    ledger. ``owner_doc`` (mutable) is bound as an immutable snapshot copy (OWNER-DECISIONS-snapshot.md, item 5).
    Refuses unless the card is ADMITTED, the stream reference exists and nothing ran on the law yet."""
    c, H, R, p = ns["common"], ns["host"], ns["receipt"], ns["paths"]
    g = __import__("gap_v3")
    if p["ledger"].exists() or p["law_ledger"].exists():
        raise Refused("a holdout ledger exists: the identity was observed before the freeze receipt")
    if not p["stream_ref"].is_file():
        raise Refused("no holdout stream reference (holdout_v7.py stream-ref) to bind")
    snap = p["owner_snapshot"]
    L = _v7lib()
    side = p["receipt"].with_suffix(".sha256")
    if p["receipt"].exists() and side.exists():
        raise Refused(f"the freeze receipt exists (never rewritten)")
    if p["receipt"].exists():        # E28: a killed attempt published the receipt (atomic) but not its sidecar
        frozen_utc = json.loads(p["receipt"].read_text()).get("frozen_utc", frozen_utc)
    man_c, c_sha, b_sha = H.freeze_chain(p["dir"])          # fix pass 4 item 8: every check before any write
    card = json.loads(p["card"].read_text())
    if g.card_state(card)[0] != "ADMITTED":
        raise Refused(f"the {ns['kind']} card is {g.card_state(card)[0]}: NOT_ADMITTED is BLOCKED (no re-draw)")
    H.validate_card(card, law_of_draw(ns, p["draw"])[0])
    der = p["admission"] / card["admission"]["derivation"]
    # E28: a snapshot written by a killed attempt is the bound one (resume); otherwise the current owner file
    owner_bytes = snap.read_bytes() if snap.exists() else Path(owner_doc).read_bytes()
    f = lambda q: dict(path=_rel(q), sha256=_sha(q))  # noqa: E731
    doc = dict(schema=FREEZE_SCHEMA, identity=ns["identity"], kind=ns["kind"], frozen_utc=frozen_utc,
               card=dict(f(p["card"]), json_sha256=c.json_sha256(card)), step_c_manifest_sha256=c_sha,
               step_b_manifest_sha256=b_sha, build_commit=(man_c.get("build") or {}).get("commit"), derivation=f(der),
               draw_result=dict(f(p["draw"]), result_sha256=card["draw"]["result_sha256"]),
               rule_receipt=f(rule_receipt), anchor=f(anchor), field_commit=f(field_commit),
               owner_doc=dict(path=_rel(snap), sha256=c.sha256_bytes(owner_bytes)),
               owner_doc_source=_rel(owner_doc), stream_ref=f(p["stream_ref"]),
               v5_records=f(R.V5_RECORDS), v5_result=f(R.V5_RESULT),
               ledger=dict(path=_rel(p["ledger"]), exists=False, lines=0), eligibility=card["eligibility"],
               note="v5_records/v5_result are bound only because receipt_preh2.verify (unchanged) checks them")
    # E28: snapshot, receipt, sidecar; each atomic and resumable (same bytes on retry; different bytes refuse)
    L.write_once(snap, owner_bytes)
    rb = (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode()     # receipt_preh2.write's bytes
    L.write_once(p["receipt"], rb)
    L.write_once(side, f"{_bsha(rb)}  {p['receipt'].name}\n")
    bad = R.verify(p["receipt"], p["dir"])
    if bad:
        raise Refused(f"the freeze receipt does not verify: {bad}")
    return doc


def _v7lib():
    lib = str(V7 / "harness" / "lib")
    if lib not in sys.path:
        sys.path.append(lib)
    import v7_layout
    return v7_layout


def stream_ref(ns, *, rule_receipt, stream_refs, checkout=None, reference_fn=None):
    """Item 2 (fix pass 3): the holdout's fixed-budget stream reference, after the card freeze and before the freeze
    receipt (which binds it). Regenerated by stream_v7.reference(line1d="spec") from the ACCEPTED draw's law
    (line1d_v7.holdout_source) at the R0 stream contract of this kind; initial_models copied from the step-B PRE2
    reference (the archived PRE2 r4 control cell; same host and family). Never in the pre-draw step-B receipt."""
    L = _v7lib()
    import line1d_v7
    import stream_v7 as S
    p = ns["paths"]
    if not p["card"].is_file():
        raise Refused("the stream reference follows the card freeze (no frozen card)")
    if p["receipt"].exists():
        raise Refused("a freeze receipt exists (the stream reference is never rewritten)")
    # E28: an existing stream-ref.json (a kill before its sidecar) is resumed: the recomputed bytes must be equal
    r0doc, r0_sha = L.read_receipt(rule_receipt, "v7-rule-receipt-v1")
    refs, refs_sha = L.read_receipt(stream_refs, "v7-stream-refs-v1")
    if refs.get("status") != "OK" or refs.get("rule_receipt_sha256") != r0_sha:
        raise Refused("step-B stream references are not OK for this R0")
    pre2 = refs["stream_references"].get(S.ID_PRE2) or {}
    if pre2.get("initial_models") is None:
        raise Refused("the step-B PRE2 reference has no initial-model digests")
    source = line1d_v7.holdout_source(p["draw"])
    if source[2] != law_of_draw(ns, p["draw"])[1]["law_sha256"]:
        raise Refused("draw law and stream source differ")
    sc = r0doc["stream_contract"][ns["kind"]]
    ref = (reference_fn or S.reference)(ns["kind"], sc["update_budget"], batch_size=sc["batch_size"], seed=sc["seed"],
                                        checkout=checkout or L.CHECKOUT, line1d="spec", source=source)
    ref = dict(ref, initial_models=pre2["initial_models"],
               initial_models_source=f"step-B PRE2 reference ({pre2.get('initial_models_source')})")
    doc = dict(schema=STREAM_REF_SCHEMA, kind=ns["kind"], identity=ns["identity"], rule_receipt_sha256=r0_sha,
               stream_refs_sha256=refs_sha, draw_result_sha256=_sha(p["draw"]), law_sha256=source[2],
               card_json_sha256=ns["common"].json_sha256(json.loads(p["card"].read_text())), reference=ref)
    sha = L.write_receipt(p["stream_ref"], doc)
    return doc, sha


class Checked(list):
    """The problems list returned by check() (status() reads ADMITTED only from a Checked, never a bare list)."""


def draw_problems(ns, *, rule_receipt, fns=None):
    """Fix pass 4 item 3: the accepted draw re-verified in this process (draw_v7.reverify_draw with the real draw
    functions and the pinned BLS verifier): BLS, randomness, previous-round link, bound inputs, exclusions, seed and
    the re-executed draw."""
    L = _v7lib()
    import draw_v7 as D
    p = ns["paths"]
    if not p["draw"].is_file():
        return [f"no {p['draw'].name}"]
    try:
        doc, _ = L.read_receipt(p["draw"])
    except L.Refused as e:
        return [f"retry: draw result incomplete: {e}"] if L.sidecar_map(p["draw"]).get(p["draw"].name) is None \
            else [f"draw: {e}"]
    try:
        r0doc, _ = L.read_receipt(rule_receipt, "v7-rule-receipt-v1")
    except L.Refused as e:
        return [f"draw: {e}"]
    if doc.get("status") != "ACCEPTED":
        return [f"draw {doc.get('status')}"]
    f = fns or D.real_draw_fns()
    preh = paths("preH", ns["v7"])["draw"] if ns["kind"] == "H" else None
    try:
        bad = D.reverify_draw(doc, kind=ns["kind"], r0doc=r0doc, pre2_draw=PRE2_DRAW, preh_draw=preh,
                              draw_fn=f["draw_fn"], base_refs_fn=f["base_refs_fn"], mirror=f["mirror"],
                              law_refs_fn=f["law_refs_fn"], bls=f["bls"])
    except L.Transient as e:          # E28 B: the verifier did not answer: retryable, never an object failure
        return [f"retry: {e}"]
    return [f"draw reverify: {b}" for b in bad]


def check(ns, *, rule_receipt):
    """Problems that keep the queue from opening this holdout's law (empty Checked = ADMITTED and frozen): the
    accepted draw re-verified first (draw_problems: BLS, seed, re-executed draw; fix pass 4 item 3), then
    receipt_preh2.verify clean (incl. the bound owner snapshot and stream reference), the freeze receipt's anchor and
    FC shas == the current floor commit / selection receipt and FC (item 9), the card ADMITTED and its law == the
    accepted draw's (law_of_draw, card law_object_sha256 and draw file sha), host.case == R0's stream contract for
    this kind, the stream reference bound by the freeze receipt and matching draw, card and contract."""
    L = _v7lib()
    p, R = ns["paths"], ns["receipt"]
    g = __import__("gap_v3")
    out = Checked(draw_problems(ns, rule_receipt=rule_receipt))
    fs = freeze_state(p)
    if fs not in ("DONE", "NONE"):
        return Checked([*out, f"retry: freeze incomplete ({fs}; finish with holdout_v7.py admit)"])
    if p["stream_ref"].is_file() and L.sidecar_map(p["stream_ref"]).get(p["stream_ref"].name) is None:
        return Checked([*out, "retry: stream reference incomplete (finish with holdout_v7.py stream-ref)"])
    if p["receipt"].is_file() and not p["receipt"].with_suffix(".sha256").is_file():
        return Checked([*out, "retry: freeze receipt incomplete (finish with holdout_v7.py freeze-receipt)"])
    for k in ("draw", "card", "stream_ref", "receipt"):
        if not p[k].is_file():
            return Checked([*out, f"no {Path(p[k]).name}"])
    out += [f"freeze receipt: {b}" for b in R.verify(p["receipt"], p["dir"])]
    rec = json.loads(p["receipt"].read_text())
    v7 = Path(ns["v7"])
    for key, cur in (("anchor", anchor_path(ns["kind"], v7)), ("field_commit", v7 / "commit" / "FIELD-COMMIT.json")):
        if not cur.is_file() or (rec.get(key) or {}).get("sha256") != _sha(cur):
            out.append(f"freeze receipt {key} is not the current {cur.name}")
    card = json.loads(p["card"].read_text())
    st = g.card_state(card)[0]
    if st != "ADMITTED":
        out.append(f"card {st}")
    try:
        _, res = law_of_draw(ns, p["draw"])
    except (Refused, KeyError, ValueError) as e:
        return Checked([*out, f"draw law: {e}"])
    law = res["law_sha256"]
    if (card.get("law") or {}).get("law_object_sha256") != law or \
            (card.get("draw") or {}).get("result_file_sha256") != _sha(p["draw"]):
        out.append("card law/draw is not the accepted draw's")
    r0doc, r0_sha = L.read_receipt(rule_receipt, "v7-rule-receipt-v1")
    if (rec.get("rule_receipt") or {}).get("sha256") != r0_sha:
        out.append("freeze receipt does not bind this R0")
    sc = r0doc["stream_contract"][ns["kind"]]
    case = (card.get("host") or {}).get("case") or {}
    if (case.get("default_steps"), case.get("batch_size"), case.get("protocol_seed", 0)) != \
            (sc["update_budget"], sc["batch_size"], sc["seed"]):
        out.append(f"host.case {case.get('default_steps'), case.get('batch_size')} != R0 stream contract {sc}")
    if (rec.get("stream_ref") or {}).get("sha256") != _sha(p["stream_ref"]):
        out.append("the stream reference is not the one the freeze receipt binds")
    try:
        sr, _ = L.read_receipt(p["stream_ref"], STREAM_REF_SCHEMA)
    except L.Refused as e:
        return Checked([*out, f"stream reference: {e}"])
    ref = sr.get("reference") or {}
    if sr.get("law_sha256") != law or sr.get("draw_result_sha256") != _sha(p["draw"]) or \
            sr.get("rule_receipt_sha256") != r0_sha:
        out.append("stream reference is not for this draw/R0")
    if (ref.get("update_budget"), ref.get("batch_size"), ref.get("seed")) != \
            (sc["update_budget"], sc["batch_size"], sc["seed"]) or ref.get("initial_models") is None:
        out.append("stream reference does not match the R0 contract or has no initial models")
    return out


def status(kind, v7, check_problems):
    """The records' holdout status from the draw file and check(): NOT_DRAWN | the draw status | NOT_ADMITTED |
    BLOCKED | ADMITTED. ADMITTED needs an empty ``Checked`` (check() ran); a bare list is never ADMITTED."""
    d = paths(kind, v7)["draw"]
    if not d.is_file():
        return "NOT_DRAWN"
    st = json.loads(d.read_text()).get("status")
    if st != "ACCEPTED":
        return str(st or "BLOCKED")
    if any(str(x).startswith("retry:") for x in check_problems):
        return "RETRY"                    # E28 B: incomplete write or a verifier that did not answer (retryable)
    if any(x.startswith("card NOT_ADMITTED") for x in check_problems):
        return "NOT_ADMITTED"
    return "ADMITTED" if isinstance(check_problems, Checked) and not check_problems else "BLOCKED"


def start_problems(ns, recipe, out, rerun_decision_sha256=None):
    """Item 1 (fix pass 3): ``holdout_v7.py run`` itself refuses unless the law ledger opened this draw's law and has a
    START for ``recipe`` whose out IS ``out`` (exact; H: the START's per-recipe map; fix pass 4 item 10) or, for
    ``<recipe>__rerun<k>``, the k-th RERUN line of the recipe names ``out`` and the given decision sha (no direct-call
    bypass)."""
    L = _v7lib()
    import ledger_v7 as LG
    p = ns["paths"]
    st = LG.state(p["law_ledger"])
    law = json.loads(p["draw"].read_text()).get("result", {}).get("law_sha256") if p["draw"].is_file() else None
    if not st["opened"] or st["law_sha256"] != law or st["closed"]:
        return [f"law ledger not open on this draw's law (opened={st['opened']}, closed={st['closed']})"]
    import os
    o = os.path.relpath(Path(out).resolve(), Path(ns["v7"]).resolve().parent)     # the queue's START/RERUN ``out``
    starts = [s for s in st["starts"] if recipe in s["recipes"]]
    if not starts:
        return [f"no ledger START for {recipe}"]
    m = re.fullmatch(r"(?P<r>.+)__rerun(?P<k>[1-9][0-9]*)", Path(out).name)
    if m is None:
        if not any(o == LG.start_out(s, recipe) for s in starts) or Path(out).name != recipe:
            return [f"{o} is not the output dir of {recipe}'s START"]
        return []
    k = int(m["k"])
    rr = [r for r in st["reruns"] if r["recipe"] == recipe]
    if m["r"] != recipe or len(rr) < k or rr[k - 1]["out"] != o or rr[k - 1]["decision_sha256"] != \
            rerun_decision_sha256:
        return [f"no RERUN line {k} of {recipe} for {o} with this decision"]
    return []


def field_of(fc_path, recipes, manifest_sha256):
    """The runner's FIELD: candidates_dir (ignored; the FC path is bound here) -> {names (the draw's recipes), census
    (FC recipe_dict_sha256), candidates_sha256 (FC file sha), manifest_sha256 (v7 step-C manifest), commit}."""
    def field(_candidates_dir=None):
        fc = json.loads(Path(fc_path).read_text())
        census = {x["name"]: x["recipe_dict_sha256"] for x in [*fc["candidates"], fc["calibration_reference"]]}
        return dict(names=list(recipes), census={n: census[n] for n in recipes},
                    candidates_sha256=_sha(fc_path), manifest_sha256=manifest_sha256, commit=fc["checkout"]["commit"])
    return field


# ---------------------------------------------------------------- scoring (records_v7.holdout_scorer runs this)
UNDERLYING = ("status", "verdict", "terminal_passes", "v1", "binding_gate")


def combine(bad, identity, recipe, rec, cell, state, why):
    """score_cells_v6.score_preh2_cell's rule after the re-score: provenance not VALID -> INVALID (never FAIL);
    re-score verdict or status != cell.json -> INVALID. ``bad`` = score_cells._bad."""
    under = {k: rec.get(k) for k in UNDERLYING} if rec else None
    if state != "VALID":
        return bad(identity, recipe, "INVALID", f"holdout provenance: {why}", underlying=under)
    if rec.get("status") == "COMPLETE" and rec.get("verdict") != cell.get("verdict"):
        return bad(identity, recipe, "INVALID", f"re-score verdict {rec.get('verdict')} != cell.json verdict "
                                                f"{cell.get('verdict')}", underlying=under)
    if rec.get("status") != "INVALID" and str(cell.get("status", "")).upper() != rec.get("status") and \
            not (cell.get("status") == "DIVERGED" and rec.get("status") == "DIVERGED"):
        return bad(identity, recipe, "INVALID", f"re-score status {rec.get('status')} != cell.json "
                                                f"{cell.get('status')}", underlying=under)
    return rec


class Scorer:
    """``scorer(identity, recipe, cell_dir) -> v6 record`` for one holdout, in a process bound to it (with the FC
    checkout): score_cells.score_cell on the frozen holdout card (bound by its step-C manifest) through
    score_cells_v6.dispatch_score_table (PRE2 = the bound identity -> the copy's guarded scorer), then the v7 runner
    copy's cell_provenance (holdout run ledger, freeze receipt, FC field), then ``combine``. No fallback: without the
    frozen card + receipt of THIS holdout nothing is scored (never the v6 PRE2 card, never another scorer)."""

    def __init__(self, ns, *, fc_path, manifest_sha256):
        p = ns["paths"]
        for f in (p["card"], p["receipt"], p["draw"]):
            if not Path(f).is_file():
                raise Refused(f"no {Path(f).name} for {ns['kind']}: nothing is scored (no fallback card or scorer)")
        self.ns, self.p, self.manifest_sha256 = ns, p, manifest_sha256
        fc = json.loads(Path(fc_path).read_text())
        self.commit = fc["checkout"]["commit"]
        draw = json.loads(p["draw"].read_text())
        self.rp = runner(ns, field_of(fc_path, draw["recipes"], manifest_sha256))
        lib = str(V6 / "harness" / "lib")
        if lib not in sys.path:
            sys.path.append(lib)
        import score_cells as SC
        import score_cells_v6 as SC6
        self.SC, self.SC6 = SC, SC6
        if SC6.PRE2 != ns["identity"]:
            raise Refused(f"score_cells_v6 was imported before the binding (PRE2 = {SC6.PRE2})")
        for m in ("preh2_law", "preh2_host", "admit_preh2", "receipt_preh2"):
            if Path(sys.modules[m].__file__).resolve().parent != HERE:
                raise Refused(f"{m} is not the v7 copy after the scorer imports")
        card, sha, _ = self.rp.load_card(p["card"], p["dir"])
        self.card = card
        self.entry = dict(card=card, path=str(p["card"]), sha256=sha, bound=True, bound_reason=None)
        self.frozen_utc = json.loads(p["receipt"].read_text())["frozen_utc"]

    def __call__(self, identity, recipe, cell_dir):
        ident, SC = self.ns["identity"], self.SC
        if identity not in (self.ns["kind"], ident):
            return SC._bad(identity, recipe, "INVALID", f"{identity} is not the bound holdout {ident}")
        cell_dir = Path(cell_dir)
        try:
            rec = SC.score_cell(ident, recipe, cell_dir, self.entry, self.SC6.dispatch_score_table,
                                label=self.commit[:9], commit=self.commit, bound_code=None)
        except (SC._Reject, *_v7lib().DETERMINISTIC) as e:      # E52: the E41 rule; anything else is transient (main)
            return SC._bad(ident, recipe, "INVALID", f"scoring error: {type(e).__name__}: {getattr(e, 'reason', e)}")
        cp = cell_dir / "cell.json"
        if not cp.is_file():
            return rec
        cell = json.loads(cp.read_text())
        try:
            state, why = self.rp.cell_provenance(cell, self.card, cell_dir=cell_dir, ledger=self.p["ledger"],
                                                 step_b_utc=self.frozen_utc,
                                                 step_b_manifest_sha256=self.manifest_sha256, preh2_dir=self.p["dir"],
                                                 receipt=self.p["receipt"])
        except (SC._Reject, *_v7lib().DETERMINISTIC) as e:      # E52
            state, why = "INVALID", f"{type(e).__name__}: {e}"
        out = combine(SC._bad, ident, recipe, rec, cell, state, why)
        if out.get("status") != "INVALID":
            sp = self._law_start(recipe, cell_dir)
            if sp:
                return SC._bad(ident, recipe, "INVALID", f"law ledger: {sp}",
                               underlying={k: out.get(k) for k in UNDERLYING})
        return out

    def _law_start(self, recipe, cell_dir):
        """No direct-call bypass: a cell counts only under its law-ledger START (or RERUN line with the decision the
        runner ledger line records)."""
        import preh2_chain as C
        lines = C.entries(self.p["ledger"]) if Path(self.p["ledger"]).is_file() else []
        o = _rel(cell_dir)
        e = next((x for x in lines if x.get("out") == o), {})
        return start_problems(self.ns, recipe, cell_dir, (e.get("rerun_decision") or {}).get("sha256"))


def _real_context(v7):
    _v7lib()
    import v7_layout as L
    fc_path = Path(v7) / "commit" / "FIELD-COMMIT.json"
    fc, _ = L.read_receipt(fc_path)
    _, man_sha = L.read_receipt(Path(v7) / "declarations" / "manifest.json")
    return L, fc_path, fc, man_sha


def _admit_real(ns, a, v7, L, fc_path, fc):    # pragma: no cover  (P-step; owner approval; never in phase A/B)
    """card -> admit_preh2.admit (attainability and control 10 run) -> freeze (step B, step C), one process."""
    p, c, Lw = ns["paths"], ns["common"], ns["law"]
    done = freeze_resume(ns)              # E28: finish a staged freeze from its bytes (no second admission)
    if done:
        return dict(card=_rel(done[0]), step_c_manifest_sha256=done[1], resumed=True)
    draw = json.loads(p["draw"].read_text())
    law, cat = Lw.DECLARED(), Lw.CATALOG()
    rp = runner(ns, field_of(fc_path, draw["recipes"], None))
    r4 = fc["calibration_reference"]["name"]
    cand = dict(commit=fc["checkout"]["commit"], worktree=_rel(c.MASTER), source_sha256=c.MASTER_SOURCE_SHA256,
                label=fc["checkout"]["commit"][:9], role="FC checkout (read only)")
    step_b = card(ns, draw_path=p["draw"], rule_receipt=Path(v7) / "rule" / "RULE-RECEIPT.json", fc=fc,
                  fc_sha256=(fc_path, _sha(fc_path)), recipes=draw["recipes"],
                  r4_host_sha256=rp.host_resolved_sha(r4, ns["host"].preh2_case(law)), law=law, catalog=cat,
                  candidate=cand)
    preh = paths("preH", v7)["draw"] if ns["kind"] == "H" else None
    der, adm, *_ = admit(ns, step_b, law, wrong=wrong_laws(ns, preh))
    path, c_sha = freeze(ns, step_b, der, adm, build=dict(commit=fc["checkout"]["commit"]), frozen_utc=a.frozen_utc)
    return dict(card=_rel(path), step_c_manifest_sha256=c_sha, state=__import__("gap_v3").card_state(
        json.loads(path.read_text()))[0])


def main(argv=None):
    """Production drivers (item 8; each P-step and run needs its own owner approval; phase A/B runs none):
      admit          card -> admission (all controls) -> freeze (step B + step C)            [P-step]
      stream-ref     the holdout stream reference (after the freeze, before the receipt)    [P-step]
      freeze-receipt FREEZE-RECEIPT.json binding the snapshot, stream ref, R0, anchor, FC   [P-step]
      check          {status, problems} for the queue gate and records (fresh process)
      run            one cell; refuses without the law-ledger START / RERUN line (start_problems)
      score          one cell -> one JSON record (records_v7.holdout_scorer)
      fresh          control 10's child (admit copy's fresh_process_control)
    ``--v7``/``--checkout``/``--commit``/``--fc``/``--manifest-sha256`` exist for synthetic itests; the real path reads
    them from v7/commit and v7/declarations."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fresh")
    for k in ("kind", "v7", "worktree", "commit", "source", "score"):
        f.add_argument(k)
    subs = {n: sub.add_parser(n) for n in ("run", "score", "check", "admit", "stream-ref", "freeze-receipt")}
    for n, s in subs.items():
        s.add_argument("--kind", required=True, choices=sorted(IDENTITIES))
        for k in ("--v7", "--checkout", "--commit", "--fc", "--manifest-sha256"):
            s.add_argument(k, default=None)
    for n in ("run", "score"):
        subs[n].add_argument("--recipe", required=True)
    subs["run"].add_argument("--out", required=True, type=Path)
    subs["run"].add_argument("--rerun-decision", default=None)
    subs["run"].add_argument("--rerun-decision-sha256", default=None)
    subs["score"].add_argument("--cell", required=True, type=Path)
    subs["score"].add_argument("--identity", default=None)
    for n in ("admit", "freeze-receipt"):
        subs[n].add_argument("--frozen-utc", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "fresh":
        fresh_child(a.kind, Path(a.v7), a.worktree, a.commit, a.source, a.score)
        return 0
    if a.cmd == "run":                                # E48: the runner's own lock, before anything else
        try:
            _v7lib().hold_run_lock(a.out)
        except _v7lib().Refused as e:
            print(json.dumps(dict(refused=str(e))))
            return 3
    v7 = Path(a.v7) if a.v7 else V7
    if a.fc:
        fc_path, man_sha = Path(a.fc), a.manifest_sha256
        fc = json.loads(fc_path.read_text())
        worktree = a.checkout
    else:
        L, fc_path, fc, man_sha = _real_context(v7)
        worktree = str(L.CHECKOUT)
    r0 = v7 / "rule" / "RULE-RECEIPT.json"
    try:
        ns = bind(a.kind, v7=v7, checkout=(worktree, a.commit or fc["checkout"]["commit"]))
        _v7lib().code_guard(r0)                       # item 10: bound code == R0, no unbound module loaded
        if a.cmd == "check":
            probs = check(ns, rule_receipt=r0)
            probs += _v7lib().loaded_code_problems(_v7lib().read_receipt(r0, "v7-rule-receipt-v1")[0])
            print(json.dumps(dict(kind=a.kind, status=status(a.kind, v7, probs), problems=probs)))
            return 0
        if a.cmd == "score":
            scorer = Scorer(ns, fc_path=fc_path, manifest_sha256=man_sha)
            try:                                      # E33: one cell; bind/import failures above stay Transient
                rec = scorer(a.identity or a.kind, a.recipe, a.cell)
            except _v7lib().Transient:
                raise
            except (_v7lib().Refused, *_v7lib().DETERMINISTIC) as e:      # E41: INVALID; anything else: transient below
                print(json.dumps(dict(refused=f"scoring raised {type(e).__name__}: {str(e)[:300]}")))
                return 3
            _v7lib().code_guard(r0)                   # after every scorer import
            print(json.dumps(__import__("gap_v3")._jsonable(rec), sort_keys=True))
            return 0
        if a.cmd == "run":
            bad = start_problems(ns, a.recipe, a.out, a.rerun_decision_sha256) + check(ns, rule_receipt=r0)
            if bad:
                raise Refused(f"holdout run refused: {bad}")
            draw = json.loads(ns["paths"]["draw"].read_text())
            rp = runner(ns, field_of(fc_path, draw["recipes"], man_sha))
            _v7lib().code_guard(r0)                   # after the runner import, before it runs
            argv_ = ["--card", str(ns["paths"]["card"]), "--candidates-dir", str(fc_path.parent), "--recipe", a.recipe,
                     "--out", str(a.out)]
            if a.rerun_decision:
                argv_ += ["--rerun-decision", a.rerun_decision, "--rerun-decision-sha256", a.rerun_decision_sha256]
            return rp.main(argv_)
        if a.cmd == "admit":       # pragma: no cover
            print(json.dumps(_admit_real(ns, a, v7, *_real_context(v7)[:3])))
            return 0
        if a.cmd == "stream-ref":  # pragma: no cover
            doc, sha = stream_ref(ns, rule_receipt=r0, stream_refs=v7 / "declarations" / "stream-refs.json",
                                  checkout=worktree)
            print(json.dumps(dict(stream_ref=_rel(ns["paths"]["stream_ref"]), sha256=sha)))
            return 0
        if a.cmd == "freeze-receipt":   # pragma: no cover
            freeze_receipt(ns, rule_receipt=r0, anchor=anchor_path(a.kind, v7), field_commit=fc_path, frozen_utc=a.frozen_utc,
                           owner_doc=v7 / "owner" / "OWNER-DECISIONS-v7.md")
            print(json.dumps(dict(receipt=_rel(ns["paths"]["receipt"]))))
            return 0
    except (_v7lib().Transient, OSError) as e:      # E33: environment / read failure: retryable, never INVALID
        print(json.dumps(dict(transient=f"{type(e).__name__}: {e}")))
        return 4
    except Refused as e:
        print(json.dumps(dict(refused=str(e))))
        return 3
    except Exception as e:  # noqa: BLE001  E41: MemoryError, RuntimeError, ...: transient, never a verdict
        print(json.dumps(dict(transient=f"{type(e).__name__}: {str(e)[:300]}")))
        return 4
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

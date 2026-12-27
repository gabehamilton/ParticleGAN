"""P2 (declare): the NOT_FROZEN step-B card of `api-line1d-preh2-exact` and the pre-H2 step-B manifest.

Binding: placement/preh2/DESIGN.md sections 3 and 5 (note 2); adapted from v5 preh1/declare_preh1.py.

    ${=PYC} preh2/declare_preh2.py --checkout $CHECKOUT --commit $R4 [--check | --draft]

Writes (P2): preh2/step-B/api-line1d-preh2-exact.json (thresholds null) and preh2/step-B/manifest.json + .sha256
(schema competent-baseline-v6-preh2-manifest-v1, step B, declared_utc, build, files, bound_code, copies, events).
--draft writes only preh2/draft/api-line1d-preh2-exact.json (no manifest). --check compares with disk (no writes).

Refuses when: --commit is not the rule receipt's r4 commit or the checkout is not clean at it; lib/toy_models.py or
particlegan/init.py differ from 38ce16c39 (the H1 host files); `preh2_draw --check` fails (sidecars, the whole
stage-P tree unchanged since P0, references, r4, owner document, beacon format and BLS, seed, external timestamp, the
draw itself); numpy or scipy differ from the draw platform; preh2_law.DECLARED()/CATALOG() differ from the draw;
preh2_host.HOST or the case resources differ from the H1 card's host block (the ONLY part of the H1 card read here);
a byte copy differs from v5 (or v5 from v4); the observation ledger or v6 step B exists; a review draft exists with
different bytes; a step-B file would be overwritten with different bytes. Nothing here scores a table or derives a
threshold.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
import common  # noqa: E402  (v7: the bound v7 common; holdout_v7.bind put it and the paths on sys.path)
if getattr(common, "HOLDOUT_LIB", None) is None:
    raise ImportError("v7 copy: import only after holdout_v7.bind (common has no holdout binding)")
V6 = common.O / "v6"   # v7: the v6 files this module describes (read only)

O = common.O
ID = common.ID_PREH2
CREATED = "2026-12-17"
CARD_SCHEMA = "competent-baseline-v6-identity-card-v1"
POLICY_ID = "competent-baseline-policy-v6"
STEP_B = common.PREH2_STEP_B
DRAFT = common.PREH2_DIR / "draft"
DRAW_DIR = common.PREH2_DIR / "draw"
H1_CARD = common.V4_ARCHIVE / "declarations" / f"{common.ID_H1}.json"   # host block only
H1_SHAPE_KEYS = ("batch_size", "default_steps", "eval_samples", "particles", "z_dim", "evaluation_observations",
                 "terminal_observations", "protocol_seed")
COPIES = ("lib/line3_law.py", "lib/tables.py", "lib/exact_eval.py", "lib/gap_v3.py", "lib/h1_host.py",
          "lib/served_pins.py", "controls/capacity.py")
BOUND_CODE = ("lib/common.py", *COPIES, "lib/preh2_draw.py", "lib/preh2_beacon.py", "lib/preh2_bls_verify.py",
              "lib/preh2_tsa.py", "lib/preh2_chain.py", "lib/preh2_law.py", "lib/preh2_host.py", "run/run_preh2.py",
              "preh2/declare_preh2.py", "preh2/admit_preh2.py", "preh2/receipt_preh2.py")
PREH1_DRAW = O / "v5" / "lib" / "preh1_draw.py"
WITNESS_CODE = ("lib/exact_eval.py", "lib/line3_law.py", "lib/tables.py", "lib/preh2_law.py")
PINNED = ("numpy", "scipy")
HOST_BYTE_EQUAL = ("lib/toy_models.py", "particlegan/init.py")
HOST_BASE = "38ce16c398dbad0b1f88e8718cdf923e853f45ae"          # the pre-H1 admission checkout (H1 host files)
EVIDENCE_COHORT = "preh2-v6-fresh-law"

BARRIER = dict(
    rule=("r4 builders, testers, dev runners and reviewers never read or import anything under v6/ or "
          "placement/preh2/, nor any file comparing pre-H1 with H1; they receive only r4 inputs"),
    guarded=["a post-draw change to r4: run_preh2 and receipt_preh2 --check-v6 require the receipt's r4 commit, "
             "resolved-recipe sha, ARMS and PREDICTIONS",
             "leakage to later candidates: only candidates bound before t(R*) (the v5 frozen set, r4) are eligible"],
    log=dict(path="placement/preh2/BARRIER-LOG.md",
             rule=("hash-chained rows (each embeds the sha256 of the previous row); P4 records the content; v6 step B "
                   "(receipt_preh2 --check-v6) requires the P4 content to be a prefix of the current file")),
    residuals=["the orchestrator sees the law after r4 is frozen (r4 is fixed: one arm, no retune); BARRIER-LOG entry 2",
               ("after P1 the law is a public function of the receipt and the beacon: anyone with the code can score "
                "tables off-ledger; the ledger counts only run_preh2 (critique I1, I10)")],
    claim=("'the law did not exist when r4 and the eligible field were bound' holds given the RFC 3161 token over the "
           "rule receipt (genTime at least 60 s before t(R*)) and the BLS-verified drand round; 'no recorded "
           "observation before the v6 selection queue' is an attestation (ledger)"))
ATTAINABILITY = dict(
    id="preh2-attainability-v1",
    role=("GATING admission control (explicit diagnostic cohort; never a candidate cell, never evidence of learned "
          "quality): can the H1 host's generator class place the canonical pre-H2 witness?"),
    when="P3, after the thresholds are derived and before the admission verdict is frozen; no candidate trainer, no "
         "recipe and no data sampler is used",
    procedure=("controls/capacity.py capacity.run(api-line1d-preh2-exact, card, witness, scorer=preh2_law.score_table) "
               "with the declared 20000-step fit (capacity.DECLARED), unchanged from H1, the proxy and pre-H1, on the "
               "r4 checkout"),
    generator=("master lib.toy_models.SimpleMLPGenerator(z_dim=4, hidden_dim=96, n_hidden=3, out_dim=1) with the "
               "public deterministic_orthogonal_(G, seed=0) (the H1 host's G and init)"),
    latents="z = 0.5 * torch.randn(256, 4, generator=torch.Generator().manual_seed(0)), float32, frozen",
    assignment="monotone: rows sorted by z[:, 0] ascending receive the witness values sorted ascending (stable)",
    pass_rule="the fitted table G(z) (256 x 1, float32) scored by preh2_law.score_table passes the frozen joint gate",
    on_fail="NOT_ADMITTED (never a candidate FAIL)",
    scope="a PASS shows the G class can represent the witness (capacity), not that any trainer can reach it")
SEMANTIC_CONTROLS = [
    "1 the real witness passes the frozen joint gate",
    "2 a NaN row fails validity (never passes)",
    "3 a wrong table sha256 is refused",
    "4 the oracle dict is refused by preh2_law.score_table",
    "5 row order does not change any gate metric",
    "6 damage: moving the first k rows of component 0 to (core 0 lower end - 1) flips the joint gate",
    "7 wrong law: the pre-H2 witness scored with H1's law and with pre-H1's law fails the pre-H2 joint gate (both)",
    ("8 forbidden fallback: preh2_law.score_table refuses the H1, proxy, pre-H1, ring8 and g1d ids; "
     "exact_eval.score_table refuses the pre-H2 id"),
    ("9 sampler binding: 4096 draws of PreH2Fixture.sample on the critic stream (Generator seed 0) are byte-equal to "
     "line3_law.sample_line3(..., law=preh2_law.DECLARED()), differ from the H1 and pre-H1 streams and lie within 4 "
     "binomial sd of the pre-H2 masses; the H1 and pre-H1 streams both fail that test"),
    ("10 fresh process: PreH2Fixture.exact_scorer is the guarded pre-H2 scorer; after the pre-H2 imports "
     "line3_law.DECLARED.sha256() is still H1's, pre-H1's law rebuilds to fed92f20... and "
     "exact_eval.EXACT_IDENTITIES is unchanged")]
CLAIMS = dict(
    PASS="exact sustained PASS at seed 0 (pre-H2)", FAIL="exact FAIL at seed 0 (pre-H2)",
    DIVERGED="exact FAIL at seed 0 (pre-H2, diverged)",
    NOT_ADMITTED=("no admitted pre-H2: the v6 selection is BLOCKED; the only pre-declared remedy is the owner-gated "
                  "r2 beacon re-draw (preh2_draw.py --r2, identity api-line1d-preh2-exact-r2, at most once)"),
    NOT_ADMITTED_R2="NOT_ADMITTED after the permitted re-draw: v6 BLOCKED, owner decision",
    NOT_RUN=("a frozen v6 candidate outside the PRE2 field (r4, then the 4 calibration references) has no pre-H2 "
             "cell: NOT_RUN, excluded by design (owner decision 5(b)); it can never be competent in v6"),
    scope=("v6 pre-registered pre-H2 gating 1-D pure-atom identity; never a Forge holdout, never the H1 "
           "confirmation. Cohort preh2-v6-fresh-law: the law did not exist when r4 and the eligible field were bound "
           "(given the external timestamp); 'no recorded observation' is an attestation. Pre-H2 is a fresh law from "
           "the family H1 and pre-H1 share, not a different family; g1d is a different task and is not part of the "
           "exclusion set"))
OUTCOME_LABELS = {
    "PASS": "numerical PASS of the declared criterion",
    "FAIL": "numerical FAIL of the declared criterion (binding gate shown)",
    "DIVERGED": ("numerical FAIL: non-finite served output at a protocol check (a NaN never passes validity; the host "
                 "stops the deterministic run, so the terminal window can never PASS)"),
    "BLOCKED": ("cell level: the served law is not the declared one (tap pin failure); not a numerical result. "
                "Selection level: a gating identity is NOT_ADMITTED, NO_LAW or DEAD_CHAIN"),
    "INELIGIBLE": "candidate level: a declared served-law configuration outside the pure-atom cohort (H1's rule)",
    "ERROR": "infrastructure or code failure with finite output; not a numerical result (undetermined)",
    "INVALID": ("provenance, sha, protocol, ledger or receipt mismatch (a synthetic host class included); never "
                "scored"),
    "INCOMPLETE": "protocol not complete (prefix or interrupted, or a ledger line without a cell); never scored",
    "TIMEOUT": ("not emitted by run_preh2 (no wall-clock budget); a run killed by its caller leaves a ledger line "
                "without a cell and is INCOMPLETE"),
    "NOT_MEASURED": "card not frozen or not admitted; cells are not scored",
    "NOT_RUN": "no pre-H2 cell by design (outside the PRE2 field); never competent, never FAIL",
    "NOT_ADMITTED": "identity card not admitted at P3 (no fallback); its cells are NOT_MEASURED, never FAIL",
    "NOT_ADMITTED_R2": "the -r2 re-draw identity was not admitted either: v6 BLOCKED, owner decision",
    "NO_LAW": "the draw exhausted MAX_ATTEMPTS: v6 BLOCKED (owner decision); not a numerical result",
    "DEAD_CHAIN": "the beacon round never became verifiable (>= 24 h): v6 BLOCKED; a new chain needs a new rule version",
    "UNDETERMINED": "selection level: some candidate's competence is not determined and none is competent"}
OBSERVATION_PLAN = dict(
    field=["t4_nash_v3_placement_r4", "t4_nash_v3_placement_v2", "t4_nash_v3_placement", "t4_nash_v3", "unified_v20"],
    order="r4 first; then the 4 references, labelled 'calibration only' (owner decision 5(b))",
    others="every other frozen v6 candidate is NOT_RUN on PRE2",
    enforced="run_preh2.run refuses a recipe outside `field`; run_preh2.cell_provenance marks its cell INVALID",
    ledger_rule=("the first ledger line per recipe counts; a later line is a labelled rerun, allowed only with an "
                 "unused owner decision file and its sha, at most 2 reruns per recipe, and only when EVERY earlier cell "
                 "of the recipe is ERROR or INCOMPLETE (a line without a cell is INCOMPLETE); COMPLETE (PASS/FAIL), "
                 "DIVERGED and BLOCKED are never rerun (critique I6; run_preh2.rerun_refusal)"))


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    return os.path.relpath(Path(p).resolve(), O)


def _dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {p.stderr.strip()[:300]}")
    return p.stdout


def host_byte_equal(worktree, commit):
    """HOST_BYTE_EQUAL is byte-equal between HOST_BASE and ``commit`` (the H1 host classes and the initializer)."""
    same = subprocess.run(["git", "-C", str(worktree), "diff", "--quiet", HOST_BASE, commit, "--", *HOST_BYTE_EQUAL],
                          capture_output=True)
    if same.returncode != 0:
        raise SystemExit(f"{', '.join(HOST_BYTE_EQUAL)} differ between {HOST_BASE[:9]} and {commit[:9]} "
                         f"(exit {same.returncode})")
    return dict(base=HOST_BASE, files=list(HOST_BYTE_EQUAL), equal=True)


def candidate_block(worktree, commit, receipt):
    """Configure and verify the read-only r4 checkout (H1's rule: clean tree, HEAD == commit, source digest)."""
    if commit != receipt["r4"]["commit"]:
        raise SystemExit(f"--commit {commit} is not the rule receipt's r4 commit {receipt['r4']['commit']}")
    host = host_byte_equal(worktree, commit)
    source = common.source_sha256(worktree)
    common.configure(worktree, commit, source)
    common.ensure_master_on_path()
    from importlib.metadata import version as _dist_version
    v = common.verified()
    return dict(commit=commit, label=commit[:9], worktree=_rel(worktree), source_sha256=source,
                source_rule="common.source_sha256 (v3 run_h1.master_source_sha256 rule)",
                version=_dist_version("particlegan"),
                particlegan_file=os.path.relpath(Path(v["particlegan_file"]).resolve(), Path(worktree).resolve()),
                clean=True, host_byte_equal_to=host,
                role="admission AND execution checkout (the receipt-bound r4 commit; DESIGN C7, owner decision 8)")


# ---------------------------------------------------------------- checks (refusals)
def environment(draw_doc):
    import platform
    from importlib.metadata import version
    import numpy
    import scipy
    env = dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__,
               torch=version("torch"), machine=platform.machine())
    plat = draw_doc["platform"]
    bad = {k: dict(running=env[k], draw=plat[k]) for k in PINNED if env[k] != plat[k]}
    if bad:
        raise SystemExit(f"environment differs from the draw platform {bad}: run with v6/py.txt")
    return dict(env, draw_platform=dict(plat), pinned=list(PINNED),
                pinned_by="v6/py.txt (P0-P4 commands) and v6/tests/pt.sh: numpy==2.5.5, scipy==1.18.1, torch==2.15.0",
                rule="P2 refuses a numpy or scipy that differs from the draw platform")


def check_draw(ctx=None):
    """(draw doc, rule receipt) after `preh2_draw --check` passes and the law module reproduces the draw."""
    import preh2_draw as PD
    import preh2_law
    ctx = ctx or PD.Ctx(launch=False)
    if PD.check(ctx) != 0:
        raise SystemExit("preh2_draw --check failed: the draw is not verified")
    doc, receipt = json.loads(ctx.result.read_text()), json.loads(ctx.receipt.read_text())
    res = doc["result"]
    if res["status"] != "ACCEPTED":
        raise SystemExit(f"the draw status is {res['status']}: no law (NO_LAW is v6 BLOCKED)")
    law = preh2_law.DECLARED()
    if law.sha256() != res["law_sha256"] or law.to_dict() != res["law"]:
        raise SystemExit("preh2_law.DECLARED() differs from the draw")
    if preh2_law.CATALOG() != preh2_law.catalog_of(res["derived"]) or \
            preh2_law.damage_x(law) != res["derived"]["damage_x"]:
        raise SystemExit("the preh2_law catalog differs from the draw's derived block")
    return doc, receipt


def check_copies():
    bad = [r for r in COPIES if _sha(V6 / r) != _sha(common.V5_ARCHIVE / r)
           or _sha(common.V5_ARCHIVE / r) != _sha(common.V4_ARCHIVE / r)]
    if bad:
        raise SystemExit(f"v6 byte copies differ from v5 (or v5 from v4): {bad}")
    return {f"v6/{r}": _sha(V6 / r) for r in COPIES}


def h1_host_shape():
    """ONLY the host block of the H1 card copy bound by the v4 step-C manifest; nothing else of H1 is read."""
    common.require_bound_file(H1_CARD, common.V4_ARCHIVE / "declarations", common.MANIFEST_SCHEMA_V4)
    host = json.loads(H1_CARD.read_text())["host"]
    return host["architecture"], {k: host["case"][k] for k in H1_SHAPE_KEYS}


# ---------------------------------------------------------------- the card
def _pair_min(values):
    """{h1|proxy|preh1|r1: min over the reference and its mirror} of a {reference name: value} map."""
    out = {}
    for name, v in values.items():
        key = name.removesuffix("_mirror")
        out[key] = min(out.get(key, v), v)
    return out


def fairness(res):
    """Generated from the draw (C12): no hand-written comparison with any reference law."""
    crit, spec = res["criteria"], res["spec"]
    ks = _pair_min(crit["ks"])
    shape = _pair_min({n: s["D"] for n, s in crit["shape"].items()})
    return dict(families=list(spec["families"]), masses_pct=list(spec["masses_pct"]),
                allocation=list(crit["allocation"]), mass_ratio=crit["mass_ratio"], width_ratio=crit["width_ratio"],
                narrowest_gap=min(crit["gaps"]), smallest_allocation=min(crit["allocation"]),
                d1_fixed_ks_min_by_pair=ks, d3_shape_min_by_pair=shape,
                binding_pair_d1=min(ks, key=ks.get), binding_pair_d3=min(shape, key=shape.get),
                component_twins_report_only=crit.get("component_twins", []),
                rule=("generated by declare_preh2.fairness from the draw's criteria; minima over each reference and "
                      "its mirror (h1, proxy, preh1); d3 is translation- and reflection-invariant, not scale-invariant"))


def draw_block(draw_dir, doc, receipt):
    import preh2_tsa as TSA
    res, b = doc["result"], doc["beacon"]
    tsr = Path(draw_dir) / "RULE-RECEIPT.tsr"
    return dict(
        rule=doc["rule"], rule_receipt=_rel(Path(draw_dir) / "RULE-RECEIPT.json"),
        rule_receipt_sha256=_sha(Path(draw_dir) / "RULE-RECEIPT.json"),
        result_file=_rel(Path(draw_dir) / "draw-result.json"), result_file_sha256=_sha(Path(draw_dir) / "draw-result.json"),
        result_sha256=doc["result_sha256"], seed_sha256=doc["seed"]["sha256"], accepted_attempt=res["accepted_attempt"],
        code={n: e["sha256"] for n, e in doc["code"].items()}, tree_sha256=doc["tree_sha256"],
        beacon=dict(chain_hash=receipt["beacon"]["chain_hash"], target_round=b["round"], t=b["t"],
                    randomness=b["randomness"], signature=b["signature"], agreed=b["agreed"],
                    bls_verified=b["bls"]["verified"], anchor_round=receipt["beacon"]["anchor"]["round"]),
        external_timestamp=dict(tsr=_rel(tsr), tsr_sha256=_sha(tsr), gen_time_unix=TSA.gen_time(tsr),
                                url=receipt["external_timestamp"]["url"], margin_seconds=TSA.MARGIN),
        order=("the rule, the stage-P tree, r4 and the eligible field were receipted before drand round R* existed: "
               "RFC 3161 genTime at least 60 s before t(R*), BLS-verified round, anchor round from below. Residuals: "
               "a pure-Python BLS library and the TSA are trusted (disclosed)"),
        redraw=receipt["redraw"])


def card(candidate, draw_dir=DRAW_DIR, law=None, catalog=None):
    """The NOT_FROZEN step-B card. ``law``/``catalog`` default to preh2_law.DECLARED()/CATALOG(); tests pass SYN."""
    import exact_eval
    import preh2_host
    import preh2_law
    import admit_preh2
    law = preh2_law.DECLARED() if law is None else law
    catalog = preh2_law.CATALOG() if catalog is None else catalog
    draw_dir = Path(draw_dir)
    doc = json.loads((draw_dir / "draw-result.json").read_text())
    receipt = json.loads((draw_dir / "RULE-RECEIPT.json").read_text())
    arch, shape = h1_host_shape()
    if arch != preh2_host.HOST:
        raise SystemExit("preh2_host.HOST differs from the H1 card's host.architecture block")
    case = preh2_host.preh2_case(law)
    if {k: case[k] for k in H1_SHAPE_KEYS} != shape:
        raise SystemExit(f"pre-H2 case resources differ from the H1 card's host.case: {shape}")
    if preh2_host.GATES != preh2_law.GATES:
        raise SystemExit("pre-H2 gates differ from H1's")
    lib = lambda n: V6 / "lib" / n  # noqa: E731
    runner = V6 / "run" / "run_preh2.py"
    res = doc["result"]
    refs = dict(receipt["references"], d1_min_by_pair=_pair_min(res["criteria"]["ks"]),
                d3_min_by_pair=_pair_min({n: s["D"] for n, s in res["criteria"]["shape"].items()}))
    return dict(
        schema=CARD_SCHEMA, id=ID, policy=POLICY_ID, created=CREATED, cohort="atoms", rows=common.ROWS, dim=1,
        role="v6 pre-registered pre-H2 gating check; never a Forge holdout; never the H1 confirmation",
        evidence_cohort=(f"{EVIDENCE_COHORT}: the law did not exist when r4 and the eligible field were bound; no "
                         "recorded observation before the v6 selection queue"),
        law=dict(case["law"], law_sha256=case["law_sha256"], law_object_sha256=law.sha256(),
                 module_law="preh2_law.DECLARED()", law_args=dict(law="preh2_law.DECLARED()", rows=common.ROWS)),
        declared_law_check={preh2_host.LAW_CHECK_KEY: law.sha256(),
                            "rule": "declare_preh2.check_draw: DECLARED() rebuilds the draw spec and reproduces the "
                                    "draw result's law and law_sha256"},
        draw=draw_block(draw_dir, doc, receipt), references=refs, r4_binding=receipt["r4"],
        eligibility=dict(receipt["eligible"], rule=("a pre-H2 cell has selection value only for a candidate bound "
                                                    "before t(R*): the v5 frozen set (this sha) or r4 (the receipt)")),
        fairness=fairness(res), information_barrier=BARRIER, observation_plan=OBSERVATION_PLAN,
        host=dict(module=_rel(lib("preh2_host.py")), module_sha256=_sha(lib("preh2_host.py")),
                  host_class="preh2_host.PreH2Fixture", runner=_rel(runner), runner_sha256=_sha(runner),
                  architecture=preh2_host.HOST,
                  architecture_source=(f"equal to {_rel(H1_CARD)} host.architecture and host.case resources "
                                       "(asserted when this card was written; nothing else of H1 read)"),
                  case={k: case[k] for k in ("id", "kind", *H1_SHAPE_KEYS, "law_sha256", "role", "label_on_pass",
                                             "label_on_fail", "profile")},
                  recipe_rule=("named explicitly with --recipe; eligible (the v5 frozen set or r4) and in the v6 "
                               "step-B frozen set; the resolved recipe is executed exactly"),
                  observation_ledger=_rel(common.PREH2_LEDGER)),
        checkpoints=dict(preh2_host.CHECKPOINT, note=preh2_host.CHECKPOINT_NOTE),
        sampling=dict(sampling_law="enumerated_prior_without_output_noise: the 256-row particle table pushed through "
                                   "the live served generator; weights 1/256 by row position",
                      host_sampling=preh2_host.SAMPLING, pins="h1_host.served_law_pins (the H1 host's pins)",
                      data_sampler="line3_law.sample_line3(n, generator, law=preh2_law.DECLARED()): u, v, g in "
                                   "float32 in that order (H1's sampler, law passed explicitly)",
                      on_pin_failure="BLOCKED (no sampled fallback)",
                      on_nonfinite="DIVERGED (numerical FAIL) when pins verify and the served table is non-finite"),
        evaluator=dict(function="exact_eval.line3_exact_metrics", via="preh2_law.score_table (sha256 provenance guard)",
                       version=exact_eval.EVALUATOR_VERSION, kwargs=dict(law="preh2_law.DECLARED()", rows=common.ROWS),
                       file=_rel(lib("exact_eval.py")), file_sha256=_sha(lib("exact_eval.py")),
                       guard_file=_rel(lib("preh2_law.py")), guard_sha256=_sha(lib("preh2_law.py")),
                       guard_version=preh2_law.GUARD_VERSION),
        gates=preh2_law.card_gates(law, catalog), structural=[], validity=["rows==256", "sum_w==1", "finite"],
        edge_margin_rule=("before the derivation every reference table's float32 rows must lie at least "
                          "line3_law.EDGE_MARGIN_MIN = 1e-06 from every cell and core edge (Line3Law.edge_margin); "
                          "any row closer makes the identity NOT_ADMITTED (INDETERMINATE)"),
        witness=dict(catalog["witness"], note="x_{k,i} = Q_k((i+.5)/a_k), component-major"),
        defects=dict(catalog["defects"]), catch_map=dict(catalog["catch_map"]),
        catch_map_source="preh2-law-draw-v1 derived block (H1's catalog with law-relative parameters)",
        reference_scoring=("each reference table (witness and every defect) is built by tables.build(spec, "
                           "law=preh2_law.DECLARED(), rows=256), cast to float32, hashed with common.table_sha256 and "
                           "scored by preh2_law.score_table: the path that scores candidate tables. Once, at P3."),
        oracle=dict(function="preh2_law.oracle_metrics", kwargs=dict(law="preh2_law.DECLARED()", grid_points=200001,
                                                                     tail=1e-17),
                    use="admission check (a) only (also at its stated error bounds)"),
        attainability_control=ATTAINABILITY, semantic_controls=SEMANTIC_CONTROLS,
        power_controls=dict(
            declared="P0 (rule receipt binds this code), before any threshold exists; none changes a tau",
            rank_block=dict(builder="preh2_law.rank_block(DECLARED(), 256)", params=dict(preh2_law.RANK_BLOCK),
                            component=f"the narrowest component (index {preh2_law.narrowest(law)})",
                            rule="witness ranks 18..28 of that component take the witness values of ranks +6",
                            pass_rule="must FAIL the frozen joint gate THROUGH mix_ks<=, else NOT_ADMITTED"),
            mix_ks_bound=dict(bound=preh2_law.V4_MISS_MIX_KS, rule="tau(mix_ks<=) <= .0233, else NOT_ADMITTED",
                              source="the observed v4 proxy miss (mix_ks .0233 against tau .0204), fixed in advance"),
            offset_band=dict(grid="OFFSET_GRID = .0005 i, i = 1..60", upper=preh2_law.OFFSET_U,
                             lower="pre-H1's min delta* (preh2_law.preh1_offset_reference on the frozen pre-H1 card)",
                             gating=admit_preh2.OFFSET_BAND_GATING,
                             rule=("delta*(k, s) = the smallest grid d for which moving every witness row of component "
                                   "k by s*d fails the frozen joint gate; ADMITTED needs lower <= min_(k,s) delta* <= "
                                   "upper (critique I4, owner decision 9); the full table is recorded"),
                             source=("upper: an owner-chosen point (decision 9) of an observed range, not a derived "
                                     "bound: .0076 is the coherent laplace offset of the scored v5 miss at update "
                                     "1200 (placement/v5-verify/diagnosis.md); the laplace mean shifts at the five "
                                     "terminal steps reach .0066-.0089 at three of them, and component shifts span "
                                     "about .003-.019 overall. On the .0005 grid the effective cap is .0075")),
            report="tau/L and U/tau for every gate in the derivation summary"),
        witness_code_sha256={_rel(V6 / r): _sha(V6 / r) for r in WITNESS_CODE},
        verdict_rule="exact sustained PASS at the last 5 of 24 checks (D4)",
        claims=CLAIMS, outcome_labels=OUTCOME_LABELS, thresholds=None, master=candidate,
        environment=environment(doc))


def build_all(candidate, ctx=None):
    """(card bytes, draw doc, receipt) of the step-B card; nothing written."""
    import gap_v3
    doc, receipt = check_draw(ctx)
    c = card(candidate, DRAW_DIR if ctx is None else ctx.dir)
    gap_v3.check_card(c, "exact")
    if gap_v3.card_state(c)[0] != "NOT_FROZEN":
        raise SystemExit("the step-B pre-H2 card must be NOT_FROZEN")
    return _dump(c).encode(), doc, receipt


def events_block(path):
    """The hash-chained events log at P2: line count and the last line's sha256 (receipt_preh2 checks the prefix)."""
    import preh2_chain as C
    count, head = C.verify_jsonl(path)
    return dict(path=_rel(path), lines=count, head_sha256=head)


def manifest(card_path, candidate, copies, declared_utc, receipt, draw_dir=DRAW_DIR, events=None):
    owner = O / receipt["owner_doc"]["path"]
    r4 = receipt["r4"]
    files = [card_path, draw_dir / "draw-result.json", draw_dir / "draw-result.sha256",
             draw_dir / "RULE-RECEIPT.json", draw_dir / "RULE-RECEIPT.sha256", draw_dir / "RULE-RECEIPT.tsr", owner,
             H1_CARD, O / r4["arms"]["path"], O / r4["predictions"]["path"]]
    if r4.get("readout"):
        files.append(O / r4["readout"]["path"])
    code = {_rel(V6 / r): _sha(V6 / r) for r in BOUND_CODE}
    code[_rel(PREH1_DRAW)] = _sha(PREH1_DRAW)
    return dict(schema=common.PREH2_MANIFEST_SCHEMA, step="B", identity=ID, policy=POLICY_ID, created=CREATED,
                declared_utc=declared_utc,
                build=dict(commit=candidate["commit"], worktree=candidate["worktree"],
                           source_sha256=candidate["source_sha256"]),
                files={_rel(p): _sha(p) for p in files}, bound_code=code, copies_of_v5=copies,
                tree_sha256=receipt["tree"]["sha256"], events=events,
                note="H1 card copy bound for its host block only (declare_preh2.h1_host_shape)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checkout", type=Path, required=True, help="read-only r4 checkout (work/wt-candidate-v6)")
    ap.add_argument("--commit", required=True, help="its 40-hex HEAD (the rule receipt's r4 commit)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare with disk; write nothing")
    mode.add_argument("--draft", action="store_true", help="write only preh2/draft/<id>.json for review")
    a = ap.parse_args(argv)
    receipt = json.loads((DRAW_DIR / "RULE-RECEIPT.json").read_text())
    candidate = candidate_block(a.checkout, a.commit, receipt)
    copies = check_copies()
    data, _, receipt = build_all(candidate)
    target, draft = STEP_B / f"{ID}.json", DRAFT / f"{ID}.json"
    if a.check:
        bad = [] if target.exists() and target.read_bytes() == data else [_rel(target)]
        try:
            man, _ = common.bound_manifest(STEP_B, common.PREH2_MANIFEST_SCHEMA)
            bad += [k for sect in ("files", "bound_code") for k, v in man[sect].items()
                    if not (O / k).is_file() or _sha(O / k) != v]
        except common.ManifestError as e:
            bad.append(str(e))
        print(json.dumps(dict(check="ok" if not bad else "MISMATCH", mismatches=bad)))
        return 1 if bad else 0
    if a.draft:
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_bytes(data)
        print(json.dumps(dict(draft=_rel(draft), sha256=_sha(draft))))
        return 0
    if common.PREH2_LEDGER.exists():
        raise SystemExit(f"{_rel(common.PREH2_LEDGER)} exists: the identity has been observed; P2 refuses")
    if common.STEP_B_DIR.exists():
        raise SystemExit(f"{_rel(common.STEP_B_DIR)} exists: v6 step B was declared before pre-H2 P2")
    if draft.exists() and draft.read_bytes() != data:
        raise SystemExit(f"{_rel(draft)} (the reviewed draft) differs from the card P2 would write; re-draft")
    if target.exists() and target.read_bytes() != data:
        raise SystemExit(f"{_rel(target)} exists with different bytes; the declaration is frozen")
    if (STEP_B / "manifest.json").exists():
        raise SystemExit(f"{_rel(STEP_B / 'manifest.json')} exists; the step-B manifest is never rewritten")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    import preh2_draw as PD
    man = manifest(target, candidate, copies, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), receipt,
                   events=events_block(PD.Ctx().events))
    (STEP_B / "manifest.json").write_text(_dump(man))
    (STEP_B / "manifest.sha256").write_text(f"{_sha(STEP_B / 'manifest.json')}  manifest.json\n")
    print(json.dumps(dict(card=_rel(target), card_sha256=_sha(target),
                          manifest_sha256=_sha(STEP_B / "manifest.json"), checkout=candidate["commit"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

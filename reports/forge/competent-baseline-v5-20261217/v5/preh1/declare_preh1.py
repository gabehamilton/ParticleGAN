"""P2 (declare): the NOT_FROZEN step-B card of `api-line1d-preh1-exact` and the pre-H1 step-B manifest.

Binding: placement/preh1/DESIGN.md sections 3 and 5 (note 1), with critique fixes I1-I4, I8, I9, I11.

    python -B preh1/declare_preh1.py --checkout $CHECKOUT --commit <40-hex> [--check | --draft]

Writes (P2): preh1/step-B/api-line1d-preh1-exact.json (thresholds null) and preh1/step-B/manifest.json + .sha256
(schema competent-baseline-v5-preh1-manifest-v1, step B, declared_utc, build, files, bound_code, copies).
--draft writes only preh1/draft/api-line1d-preh1-exact.json (the same card bytes, for review; no manifest).
--check re-derives in memory and compares with disk (no writes).

Refuses when: numpy or scipy differ from the draw's recorded platform (run with v5/py.txt, which pins them; the card
records the environment); the draw does not reproduce (preh1_draw.draw(seed) result_sha256) or its files are not the
receipted ones; preh1_law.DECLARED or the catalog differ from the draw; preh1_host.HOST or the case resources differ from the
H1 card's host block (the ONLY part of the H1 card read; the card copy is the one the v4 step-C manifest binds); a byte
copy differs from its v4 file; the observation ledger exists; a review draft exists with different bytes; a step-B file
would be overwritten with different bytes. Nothing here scores a table or derives a threshold.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run", V5 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402
from receipt_preh1 import HOST_BYTE_EQUAL  # noqa: E402  (preh1/ is this script's directory)

O = common.O
ID = common.ID_PREH1
CREATED = "2026-12-16"
CARD_SCHEMA = "competent-baseline-v5-identity-card-v1"
POLICY_ID = "competent-baseline-policy-v5"
STEP_B = common.PREH1_STEP_B
DRAFT = common.PREH1_DIR / "draft"
DRAW_DIR = common.PREH1_DIR / "draw"
H1_CARD = common.V4_ARCHIVE / "declarations" / f"{common.ID_H1}.json"   # host block only
OWNER_DOC = O / "placement" / "design" / "OWNER-DECISIONS-v4-followup-2026-12-16.md"
H1_SHAPE_KEYS = ("batch_size", "default_steps", "eval_samples", "particles", "z_dim", "evaluation_observations",
                 "terminal_observations", "protocol_seed")
COPIES = ("lib/line3_law.py", "lib/tables.py", "lib/exact_eval.py", "lib/gap_v3.py", "lib/h1_host.py",
          "lib/served_pins.py", "controls/capacity.py")
BOUND_CODE = ("lib/common.py", *COPIES, "lib/preh1_draw.py", "lib/preh1_redraw.py", "lib/preh1_law.py",
              "lib/preh1_host.py", "run/run_preh1.py", "preh1/declare_preh1.py", "preh1/admit_preh1.py",
              "preh1/receipt_preh1.py")
WITNESS_CODE = ("lib/exact_eval.py", "lib/line3_law.py", "lib/tables.py", "lib/preh1_law.py")
PINNED = ("numpy", "scipy")      # the draw's float diagnostics depend on them; v5/py.txt and tests/pt.sh pin them

DRAW_ORDER = ("fixed before the draw was recorded; the seed predates the rule, so the draw is not blind (critique I1): "
              "the seed (sha256 of the owner decisions file) existed about 14 minutes before preh1_draw.py, the rule "
              "receipt was written 1 s before the draw, and 'seed unused' and 'tested on synthetic seeds only' are "
              "self-attested. Residual accepted for this law (no re-draw for it); whether a FUTURE draw needs an "
              "unpredictable post-declaration seed element is an open owner decision.")
FAIRNESS = (
    "The law probes H1's failure modes on H1's host block: three cells with unequal masses scored on the allocation "
    "(90/51/115), two non-Gaussian shapes (hard uniform edges; a sharp heavy-tailed laplace), H1-like mixed widths "
    "(1.74:1; the 3:1 width stress stays with the v4 proxy gate), empty gaps and tails, and the whole-law CDF. Every "
    "location, the family order and the mass multiset differ from H1's (KS .249 vs H1, .316 vs mirrored H1), but the "
    "distinct criterion is not shift- or reflection-invariant: a mirrored, shifted H1 lies within KS about .15 (min "
    ".1501, mirror shifted by -0.50, over shifts in [-3, 3] at step .01), so the law "
    "is shape-similar to H1 by design and must not be called far from H1 (critique I8). Its difficulty was decided by "
    "the draw, which is reproducible but not blind (see draw.order).")
BARRIER = dict(
    rule=("Placement-v2 development code, dev hosts and notes must not import or read lib/preh1_*, preh1/draw/*, this "
          "card, the law formula or DESIGN.md section 2.3; those are not handed to v2 builders (critique I3)."),
    attestation=("the first commit of the v2 delta carries the trailers 'Preh1-Freeze-Receipt: <sha256 of "
                 "preh1/FREEZE-RECEIPT.json>' and 'Preh1-Barrier: attested'; receipt_preh1.check_v2_delta refuses a "
                 "missing trailer, a delta commit reachable from the frozen ref snapshot or dated before frozen_utc"),
    claim=("no recorded observation of this identity before the v5 selection queue (observation ledger and freeze "
           "receipt); an attestation, never 'provably untouched'"))
ATTAINABILITY = dict(
    id="preh1-attainability-v1",
    role=("GATING admission control (explicit diagnostic cohort; never a candidate cell, never evidence of learned "
          "quality): can the H1 host's generator class place the canonical pre-H1 witness?"),
    when="P3, after the thresholds are derived and before the admission verdict is frozen; no candidate trainer, no "
         "recipe and no data sampler is used",
    procedure=("controls/capacity.py capacity.run(api-line1d-preh1-exact, card, witness, scorer=preh1_law.score_table) "
               "with the declared 20000-step fit (capacity.DECLARED), unchanged from H1 and the proxy"),
    generator=("master lib.toy_models.SimpleMLPGenerator(z_dim=4, hidden_dim=96, n_hidden=3, out_dim=1) with the "
               "public deterministic_orthogonal_(G, seed=0) (the H1 host's G and init)"),
    latents="z = 0.5 * torch.randn(256, 4, generator=torch.Generator().manual_seed(0)), float32, frozen",
    assignment="monotone: rows sorted by z[:, 0] ascending receive the witness values sorted ascending (stable)",
    pass_rule="the fitted table G(z) (256 x 1, float32) scored by preh1_law.score_table passes the frozen joint gate",
    on_fail="NOT_ADMITTED (never a candidate FAIL)",
    scope="a PASS shows the G class can represent the witness (capacity), not that any trainer can reach it")
SEMANTIC_CONTROLS = [
    "1 the real witness passes the frozen joint gate",
    "2 a NaN row fails validity (never passes)",
    "3 a wrong table sha256 is refused",
    "4 the oracle dict is refused by preh1_law.score_table",
    "5 row order does not change any gate metric",
    "6 damage: moving the first k rows of component 0 to -4.07 (core 0 lower end - 1) flips the joint gate",
    "7 wrong law: the pre-H1 witness evaluated with law=line3_law.DECLARED (H1's parameters) fails the pre-H1 joint gate",
    "8 forbidden fallback: preh1_law.score_table refuses the H1 and proxy ids; exact_eval.score_table refuses the pre-H1 id",
    ("9 sampler binding (differential, critique I7): 4096 draws of PreH1Fixture.sample on the fixture's critic stream "
     "(Generator seed 0) are byte-equal to line3_law.sample_line3(..., law=preh1_law.DECLARED), differ from the H1 "
     "stream, and their core fractions lie within 4 binomial sd of .35/.20/.45; the H1 stream fails that test"),
    ("10 fresh process: PreH1Fixture.exact_scorer is the guarded pre-H1 scorer; after the pre-H1 imports "
     "line3_law.DECLARED.sha256() is still H1's 28f18016... and exact_eval.EXACT_IDENTITIES is unchanged")]
CLAIMS = dict(
    PASS="exact sustained PASS at seed 0 (pre-H1)", FAIL="exact FAIL at seed 0 (pre-H1)",
    DIVERGED="exact FAIL at seed 0 (pre-H1, diverged)",
    NOT_ADMITTED=("no admitted pre-H1: the v5 selection is BLOCKED; the only pre-declared remedy is the owner-gated "
                  "re-draw (lib/preh1_redraw.py, identity api-line1d-preh1-exact-r2, at most once)"),
    NOT_ADMITTED_R2="NOT_ADMITTED after the permitted re-draw: v5 BLOCKED, owner decision",
    scope=("v5 pre-registered pre-H1 gating 1-D pure-atom identity; never a Forge holdout, never the H1 confirmation; "
           "'untouched' means no recorded observation (information_barrier)"))
OUTCOME_LABELS = {
    "PASS": "numerical PASS of the declared criterion",
    "FAIL": "numerical FAIL of the declared criterion (binding gate shown)",
    "DIVERGED": ("numerical FAIL: non-finite served output at a protocol check (a NaN never passes validity; the host "
                 "stops the deterministic run, so the terminal window can never PASS)"),
    "BLOCKED": ("cell level: the served law is not the declared one (tap pin failure); not a numerical result. "
                "Selection level: a gating identity is NOT_ADMITTED"),
    "INELIGIBLE": "candidate level: a declared served-law configuration outside the pure-atom cohort (H1's rule)",
    "ERROR": "infrastructure or code failure with finite output; not a numerical result (undetermined)",
    "INVALID": ("provenance, sha, protocol, ledger or receipt mismatch (a synthetic host class included); never "
                "scored"),
    "INCOMPLETE": "protocol not complete (prefix or interrupted); never scored",
    "TIMEOUT": "runner exceeded its wall-clock budget; not a numerical result",
    "NOT_MEASURED": "card not frozen or not admitted; cells are not scored",
    "NOT_ADMITTED": "identity card not admitted at P3 (no fallback); its cells are NOT_MEASURED, never FAIL",
    "NOT_ADMITTED_R2": "the -r2 re-draw identity was not admitted either: v5 BLOCKED, owner decision",
    "UNDETERMINED": "selection level: some candidate's competence is not determined and none is competent"}
OBSERVATION_PLAN = ("preferred (critique I10, open decision 2(b)): the placement-v2 cell first, then the 3 references "
                    "and the 8 anchors; any other candidate's pre-H1 cell is labelled 'calibration only' on the board "
                    "and has no selection value")


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(O)) if p.is_relative_to(O) else str(p)


def _dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def candidate_block(worktree, commit):
    """Configure and verify the read-only checkout (H1's rule: clean tree, HEAD == commit, source digest)."""
    source = common.source_sha256(worktree)
    common.configure(worktree, commit, source)
    common.ensure_master_on_path()
    from importlib.metadata import version as _dist_version
    v = common.verified()
    return dict(commit=commit, label=commit[:9], worktree=str(Path(worktree).resolve()), source_sha256=source,
                source_rule="common.source_sha256 (v3 run_h1.master_source_sha256 rule)",
                version=_dist_version("particlegan"), particlegan_file=v["particlegan_file"], clean=True,
                role=("admission checkout (P3 attainability); pre-H1 cells run on the v5 candidate checkout, bound by "
                      "the v5 step-B byte-equality check (receipt_preh1 --check-v2: base == this commit; "
                      f"{' and '.join(HOST_BYTE_EQUAL)} byte-equal between this commit and the v2 commit)"))


# ---------------------------------------------------------------- checks (refusals)
def environment(draw_doc):
    """The declaring environment (recorded in the card). Refuses when a PINNED package differs from the draw's
    recorded platform: result_sha256 hashes unrounded float diagnostics, so another numpy/scipy could change the last
    digits and make P0/P2 report MISMATCH although the law (parameters only) is unchanged."""
    import platform
    from importlib.metadata import version
    import numpy
    import scipy
    env = dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__,
               torch=version("torch"), machine=platform.machine())
    plat = draw_doc["platform"]
    bad = {k: dict(running=env[k], draw=plat[k]) for k in PINNED if env[k] != plat[k]}
    if bad:
        raise SystemExit(f"environment differs from the draw platform {bad}: run with v5/py.txt")
    return dict(env, draw_platform=dict(plat), pinned=list(PINNED),
                pinned_by="v5/py.txt (P0-P4 commands) and v5/tests/pt.sh: numpy==2.5.5, scipy==1.18.1, torch==2.15.0",
                rule="P2 refuses a numpy or scipy that differs from the draw platform")


def check_draw():
    """(draw doc, rule receipt) after re-running the draw: result_sha256 and the receipted code shas reproduce."""
    import preh1_draw
    import preh1_law
    doc = json.loads((DRAW_DIR / "draw-result.json").read_text())
    receipt = json.loads((DRAW_DIR / "RULE-RECEIPT.json").read_text())
    for name in ("draw-result", "RULE-RECEIPT"):
        if (DRAW_DIR / f"{name}.sha256").read_text().split() != [_sha(DRAW_DIR / f"{name}.json"), f"{name}.json"]:
            raise SystemExit(f"{name}.sha256 does not bind {name}.json")
    if doc["rule_receipt_sha256"] != _sha(DRAW_DIR / "RULE-RECEIPT.json"):
        raise SystemExit("draw-result.json does not record the rule receipt")
    shas = lambda c: {n: e["sha256"] for n, e in c.items()}  # noqa: E731
    if shas(doc["code"]) != shas(receipt["code"]) or shas(preh1_draw._code()) != shas(receipt["code"]):
        raise SystemExit("the draw code is not the receipted code")
    result = preh1_draw.draw(preh1_draw._seed())
    if preh1_draw.json_sha256(result) != doc["result_sha256"] or doc["result_sha256"] != preh1_law.DRAW_RESULT_SHA256:
        raise SystemExit("the draw does not reproduce draw-result.json")
    law = preh1_draw.law_of(result["spec"])
    if law.to_dict() != preh1_law.DECLARED.to_dict() or preh1_law.DECLARED.sha256() != result["law_sha256"]:
        raise SystemExit("preh1_law.DECLARED differs from the draw")
    d = result["derived"]
    if (d["witness"] != preh1_law.WITNESS or d["defects"] != preh1_law.DEFECTS or d["catch_map"] != preh1_law.CATCH
            or d["damage_x"] != preh1_law.DAMAGE_X or preh1_law.damage_x() != preh1_law.DAMAGE_X
            or d["comp_ks_eps_g"] != preh1_law.COMP_KS_EPS_G):
        raise SystemExit("the preh1_law catalog differs from the draw's derived block")
    return doc, receipt


def check_copies():
    bad = [r for r in COPIES if _sha(V5 / r) != _sha(common.V4_ARCHIVE / r)]
    if bad:
        raise SystemExit(f"v5 byte copies differ from v4: {bad}")
    return {f"v5/{r}": _sha(V5 / r) for r in COPIES}


def h1_host_shape():
    """ONLY the host block of the H1 card copy bound by the v4 step-C manifest; nothing else of H1 is read."""
    common.require_bound_file(H1_CARD, common.V4_ARCHIVE / "declarations", common.MANIFEST_SCHEMA_V4)
    host = json.loads(H1_CARD.read_text())["host"]
    return host["architecture"], {k: host["case"][k] for k in H1_SHAPE_KEYS}


# ---------------------------------------------------------------- the card
def gates():
    import preh1_law
    C = preh1_law.CATCH
    m256 = {"kind": "multiples", "step": 1 / 256}

    def g(metric, op, cls, eps_g=None, lattice=None, why=None):
        out = dict(metric=metric, op=op, **{"class": cls}, badness="1-x" if op == ">=" else "x", eps_g=eps_g,
                   lattice=lattice, catches=list(C[f"{metric}{op}"]))
        if why:
            out["eps_g_reason"] = why
        return out
    return [g("mass_tv", "<=", "mass", lattice=m256),
            g("min_mass_ratio", ">=", "mass", lattice={"alloc": list(preh1_law.DECLARED.alloc), "kind": "ratios",
                                                       "rows": common.ROWS}),
            g("comp_w1", "<=", "scale", eps_g="witness", why="the witness's own constructive W1 (D2)"),
            g("comp_ks", "<=", "scale", eps_g=preh1_law.COMP_KS_EPS_G, why="1/(2n) for the 51-row component table"),
            g("outlier_mass", "<=", "mass", lattice=m256),
            g("mix_ks", "<=", "scale", eps_g=1 / 512, why="1/(2n) for the 256-row table")]


def card(candidate, draw_doc):
    import preh1_host
    import preh1_law
    arch, shape = h1_host_shape()
    if arch != preh1_host.HOST:
        raise SystemExit("preh1_host.HOST differs from the H1 card's host.architecture block")
    case = preh1_host.preh1_case()
    if {k: case[k] for k in H1_SHAPE_KEYS} != shape:
        raise SystemExit(f"pre-H1 case resources differ from the H1 card's host.case: {shape}")
    if preh1_host.GATES != preh1_law.GATES:
        raise SystemExit("pre-H1 gates differ from H1's")
    law, res = preh1_law.DECLARED, draw_doc["result"]
    lib = lambda n: V5 / "lib" / n  # noqa: E731
    runner = V5 / "run" / "run_preh1.py"
    c = dict(
        schema=CARD_SCHEMA, id=ID, policy=POLICY_ID, created=CREATED, cohort="atoms", rows=common.ROWS, dim=1,
        role=("v5 pre-registered pre-H1 gating 1-D pure-atom identity; never a Forge holdout; never the H1 "
              "confirmation"),
        evidence_cohort="preh1-v5-untouched: no recorded observation before the v5 selection queue",
        law=dict(case["law"], law_sha256=case["law_sha256"], law_object_sha256=law.sha256(), module_law="preh1_law.DECLARED",
                 law_args=dict(law="preh1_law.DECLARED", rows=common.ROWS)),
        declared_law_check={"preh1_law.DECLARED.sha256": law.sha256(),
                            "rule": "declare_preh1.check_draw: DECLARED equals preh1_draw.law_of(draw spec) and the "
                                    "draw result's law_sha256"},
        draw=dict(rule=draw_doc["rule"], rule_receipt=_rel(DRAW_DIR / "RULE-RECEIPT.json"),
                  rule_receipt_sha256=_sha(DRAW_DIR / "RULE-RECEIPT.json"),
                  result_file=_rel(DRAW_DIR / "draw-result.json"), result_file_sha256=_sha(DRAW_DIR / "draw-result.json"),
                  result_sha256=draw_doc["result_sha256"], seed=draw_doc["seed"],
                  accepted_attempt=res["accepted_attempt"], code={n: e["sha256"] for n, e in draw_doc["code"].items()},
                  order=DRAW_ORDER,
                  redraw=dict(module=_rel(lib("preh1_redraw.py")), rule="preh1-law-redraw-r2-v2",
                              identity=f"{ID}-r2", max_redraws=1,
                              rule_text=("only after this card is frozen NOT_ADMITTED and an owner decision; seed2 = "
                                         "sha256(DOMAIN | seed1 | '|' | element), element given after the r1 freeze; "
                                         "the r1 rule's criteria with the r1 law and its mirror added to the "
                                         "look-alike references (no r1-like r2 law); r1 evidence kept byte for byte; "
                                         "a second NOT_ADMITTED stops for a new owner decision"))),
        fairness=FAIRNESS, information_barrier=BARRIER, observation_plan=OBSERVATION_PLAN,
        host=dict(module=_rel(lib("preh1_host.py")), module_sha256=_sha(lib("preh1_host.py")),
                  host_class="preh1_host.PreH1Fixture", runner=_rel(runner), runner_sha256=_sha(runner),
                  architecture=preh1_host.HOST,
                  architecture_source=(f"equal to {_rel(H1_CARD)} host.architecture and host.case resources "
                                       "(asserted when this card was written; nothing else of H1 read)"),
                  case={k: case[k] for k in ("id", "kind", *H1_SHAPE_KEYS, "law_sha256", "role", "label_on_pass",
                                             "label_on_fail", "profile")},
                  recipe_rule=("named explicitly with --recipe, member of the bound v5 frozen candidate set; the "
                               "resolved recipe is executed exactly"),
                  observation_ledger=_rel(common.PREH1_LEDGER)),
        sampling=dict(sampling_law="enumerated_prior_without_output_noise: the 256-row particle table pushed through "
                                   "the live served generator; weights 1/256 by row position",
                      host_sampling=preh1_host.SAMPLING, pins="h1_host.served_law_pins (the H1 host's pins)",
                      data_sampler="line3_law.sample_line3(n, generator, law=preh1_law.DECLARED): u, v, g in float32 "
                                   "in that order (H1's sampler, law passed explicitly)",
                      on_pin_failure="BLOCKED (no sampled fallback)",
                      on_nonfinite="DIVERGED (numerical FAIL) when pins verify and the served table is non-finite"),
        evaluator=dict(function="exact_eval.line3_exact_metrics", via="preh1_law.score_table (sha256 provenance guard)",
                       version=__import__("exact_eval").EVALUATOR_VERSION,
                       kwargs=dict(law="preh1_law.DECLARED", rows=common.ROWS),
                       file=_rel(lib("exact_eval.py")), file_sha256=_sha(lib("exact_eval.py")),
                       guard_file=_rel(lib("preh1_law.py")), guard_sha256=_sha(lib("preh1_law.py")),
                       guard_version=preh1_law.GUARD_VERSION),
        gates=gates(), structural=[], validity=["rows==256", "sum_w==1", "finite"],
        edge_margin_rule=("before the derivation every reference table's float32 rows must lie at least "
                          "line3_law.EDGE_MARGIN_MIN = 1e-06 from every cell and core edge (Line3Law.edge_margin); "
                          "any row closer makes the identity NOT_ADMITTED (INDETERMINATE)"),
        witness=dict(preh1_law.WITNESS, note="x_{k,i} = Q_k((i+.5)/a_k), a = (90, 51, 115), component-major"),
        defects=dict(preh1_law.DEFECTS), catch_map=dict(preh1_law.CATCH),
        catch_map_source="preh1-law-draw-v1 derived block (H1's catalog with law-relative parameters)",
        reference_scoring=("each reference table (witness and every defect) is built by tables.build(spec, "
                           "law=preh1_law.DECLARED, rows=256), cast to float32, hashed with common.table_sha256 and "
                           "scored by preh1_law.score_table: the path that scores candidate tables. Once, at P3."),
        oracle=dict(function="preh1_law.oracle_metrics", kwargs=dict(law="preh1_law.DECLARED", grid_points=200001,
                                                                     tail=1e-17),
                    use="admission check (a) only (also at its stated error bounds)"),
        attainability_control=ATTAINABILITY, semantic_controls=SEMANTIC_CONTROLS,
        power_controls=dict(
            declared="P2, before any threshold exists; neither control changes a tau (critique I4)",
            rank_block=dict(builder="preh1_law.rank_block(DECLARED, 256)", params=dict(preh1_law.RANK_BLOCK),
                            component="the narrowest component (preh1_law.narrowest: the laplace, 115 rows)",
                            rule=("witness ranks 18..28 of that component take the witness values of ranks +6 "
                                  "(CDF error about 6/256, the size of the v4 proxy miss)"),
                            pass_rule=("must FAIL the frozen joint gate THROUGH mix_ks<= (the metric of the v4 "
                                       "miss; comp_ks may fire too, but alone it does not count), else NOT_ADMITTED; "
                                       "the gates that fired are recorded in admission.semantic_controls.detail."
                                       "rank_block")),
            mix_ks_bound=dict(bound=preh1_law.V4_MISS_MIX_KS, rule="tau(mix_ks<=) <= .0233, else NOT_ADMITTED",
                              source="the observed v4 proxy miss (mix_ks .0233 against tau .0204), fixed in advance"),
            report="tau/L and U/tau for every gate in the derivation summary"),
        witness_code_sha256={_rel(V5 / r): _sha(V5 / r) for r in WITNESS_CODE},
        verdict_rule="exact sustained PASS at the last 5 of 24 checks (D4)",
        claims=CLAIMS, outcome_labels=OUTCOME_LABELS, thresholds=None, master=candidate,
        environment=environment(draw_doc))
    return c


def build_all(candidate):
    """(card bytes, draw doc) of the step-B card; nothing written."""
    import gap_v3
    doc, _ = check_draw()
    c = card(candidate, doc)
    gap_v3.check_card(c, "exact")
    if gap_v3.card_state(c)[0] != "NOT_FROZEN":
        raise SystemExit("the step-B pre-H1 card must be NOT_FROZEN")
    return _dump(c).encode(), doc


def manifest(card_path, candidate, copies, declared_utc):
    files = [card_path, DRAW_DIR / "draw-result.json", DRAW_DIR / "draw-result.sha256",
             DRAW_DIR / "RULE-RECEIPT.json", DRAW_DIR / "RULE-RECEIPT.sha256", OWNER_DOC,
             OWNER_DOC.with_suffix(".sha256"), H1_CARD]
    return dict(schema=common.PREH1_MANIFEST_SCHEMA, step="B", identity=ID, policy=POLICY_ID, created=CREATED,
                declared_utc=declared_utc,
                build=dict(commit=candidate["commit"], worktree=candidate["worktree"],
                           source_sha256=candidate["source_sha256"]),
                files={_rel(p): _sha(p) for p in files},
                bound_code={_rel(V5 / r): _sha(V5 / r) for r in BOUND_CODE}, copies_of_v4=copies,
                note="H1 card copy bound for its host block only (declare_preh1.h1_host_shape)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checkout", type=Path, required=True, help="read-only candidate checkout (wt-candidate-v4)")
    ap.add_argument("--commit", required=True, help="its 40-hex HEAD")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare with disk; write nothing")
    mode.add_argument("--draft", action="store_true", help="write only preh1/draft/<id>.json for review")
    a = ap.parse_args(argv)
    candidate = candidate_block(a.checkout, a.commit)
    copies = check_copies()
    data, _ = build_all(candidate)
    target, draft = STEP_B / f"{ID}.json", DRAFT / f"{ID}.json"
    if a.check:
        bad = [] if target.exists() and target.read_bytes() == data else [_rel(target)]
        try:
            man, _ = common.bound_manifest(STEP_B, common.PREH1_MANIFEST_SCHEMA)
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
    if common.PREH1_LEDGER.exists():
        raise SystemExit(f"{common.PREH1_LEDGER} exists: the identity has been observed; P2 refuses")
    if draft.exists() and draft.read_bytes() != data:
        raise SystemExit(f"{draft} (the reviewed draft) differs from the card P2 would write; re-draft and re-review")
    if target.exists() and target.read_bytes() != data:
        raise SystemExit(f"{target} exists with different bytes; the declaration is frozen")
    if (STEP_B / "manifest.json").exists():
        raise SystemExit(f"{STEP_B / 'manifest.json'} exists; the step-B manifest is never rewritten")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    man = manifest(target, candidate, copies, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    (STEP_B / "manifest.json").write_text(_dump(man))
    (STEP_B / "manifest.sha256").write_text(f"{_sha(STEP_B / 'manifest.json')}  manifest.json\n")
    print(json.dumps(dict(card=_rel(target), card_sha256=_sha(target),
                          manifest_sha256=_sha(STEP_B / "manifest.json"), checkout=candidate["commit"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

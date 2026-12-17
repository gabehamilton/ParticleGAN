"""Policy v4, step B (Freeze): declare the candidate checkout, the proxy card, the candidate set, the carried cells,
the anchors and the policy, and bind them in the step-B sha256 manifest (SPEC-B section 2; FREEZE-PLAN step 1).

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT uv run --quiet --no-project --python 3.12 --with torch==2.15.0 \
        --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
        python -B declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $COMMIT [--check]

Nothing here trains, derives a threshold or runs a candidate. In order:
  1. the candidate checkout is verified (HEAD == --candidate-commit, clean tree, particlegan imported from inside it)
     and its source digest is computed; everything after this imports from it;
  2. the four v3 frozen cards are copied byte for byte into declarations/<id>.json after checking the v3 step-C
     manifest (sha256 pinned below) binds each of them;
  3. the candidate set: the 38 v3 candidates (O/v3/declarations/step-B/candidates.json) plus t4_nash_v3_placement.
     Each of the 38 must be unchanged on the candidate checkout: get_recipe(n).to_dict() restricted to the master
     0.18.1 keys equals master's dict (read in a subprocess from the carried-source worktree, read only) and hashes
     to the v3 census sha; every added key holds the Recipe dataclass default (to_dict omits the opt-in placement
     fields at their defaults, so on the capability branch there are none); the new preset records the keys it adds
     and its delta against t4_nash_v3;
  4. the proxy step-B card (thresholds null, NOT_FROZEN). Its host block equals the H1 card's host block in shape
     (only O/v3/declarations/api-line3-shapes-exact.json["host"] is read: architecture and case resources);
  5. carried.json (v3 records sha + every carried cell.json sha + every v3 record json sha) and anchors.json (the v3
     fingerprints of the 6 anchor cells);
  6. the v4 policy (O/policy/policy-calibrated-v4.json + .sha256) declaring the candidate checkout;
  7. the step-B manifest (schema competent-baseline-v4-manifest-v1, step B): files, bound_code, owner documents,
     build (candidate commit, worktree, source digest).
--check re-derives every file in memory and compares bytes with what is on disk (no writes). Refuses to overwrite a
file with different bytes.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
V4 = Path(__file__).resolve().parents[1]
for p in (V4, V4 / "lib", V4 / "run"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from lib import common  # noqa: E402

O = common.O
V3 = common.V3_ARCHIVE
DECL = V4 / "declarations"
STEP_B = DECL / "step-B"
POLICY = common.POLICY_PATH
CREATED = "2026-12-16"
CARD_SCHEMA = "competent-baseline-v4-identity-card-v1"
POLICY_ID = "competent-baseline-policy-v4"
MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"
NEW_CANDIDATE = "t4_nash_v3_placement"
CARRIED_SOURCE_WORKTREE = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/"
                               "wt-master-0181")
V3_STEP_C_MANIFEST_SHA256 = "d3de3d705e9b308eab75634538e2bf35c914dcb31f351039794017369f530ec0"
V3_CARD_IDS = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1)
CARRIED_IDS = (common.ID_R8A, common.ID_G1D, common.ID_R8H)
ANCHOR_RECIPES = ("t4_nash_v3", "minimal", "unified_v20")
ANCHOR_IDS = (common.ID_R8A, common.ID_G1D)
H1_SHAPE_KEYS = ("batch_size", "default_steps", "eval_samples", "particles", "z_dim", "evaluation_observations",
                 "terminal_observations", "protocol_seed")
OWNER_DOCS = [O / "placement" / "BRIEF.md", O / "placement" / "design" / "DESIGN-BRIEF.md",
              O / "placement" / "design" / "DECISION.md",
              O / "placement" / "design" / "OWNER-DECISIONS-placement-2026-12-16.md",
              O / "placement" / "design" / "BUILD-BRIEF.md", V4 / "SPEC-B.md", V4 / "FREEZE-PLAN.md"]
NEW_LABELS = {NEW_CANDIDATE: dict(
    selection_contaminated="ring8 (15 configs), g1d (3 configs)",
    optimizer_budget="base + 16 steps/update",
    mechanism="placement_target_table (fit mode)",
    note="labels are carried on the board and in every claim about this candidate (owner D1)")}
H1_PASS_WORDING = ("competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration "
                   "provisional, optimizer budget unequal")
FAIRNESS = (
    "Why the proxy is a fair 1-D test of the zero-sigma table path, and why it is not H1: the 256-row served table "
    "must split its rows by mass (.35/.65 -> allocation 90/166), place a narrow mode (sd .15) and a wide mode (sd .45, "
    "3:1 width ratio) at their locations, keep the gap between them and the tails outside the 4-sd cores empty, and "
    "match the whole-law CDF. Every one of these is a failure mode a candidate can exhibit on a 1-D table (mass "
    "imbalance, a dropped mode, strays, shifted or collapsed or inflated modes, a single Gaussian). The host, "
    "architecture, initialization, budget, cadence and served-law pins are the H1 card's host block, so a candidate "
    "that cannot drive this host on a 1-D law is caught before H1. The law differs from H1 in every parameter family "
    "(two Gaussian components; other locations, widths, masses, cells and cores) and was written without reading "
    "H1's law module, references, witness or derivation, so passing it carries no information about H1's thresholds.")


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(O))
    except ValueError:
        return str(p)


def _dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def bound_code():
    files = [*(V4 / "lib").glob("*.py"), *(V4 / "run").glob("*.py"), *(V4 / "controls").glob("*.py"),
             V4 / "admission" / "run_admission.py", V4 / "selection" / "run_selection.py", Path(__file__).resolve()]
    return {_rel(p): _sha(p) for p in sorted(files)}


# ---------------------------------------------------------------- 1. checkout
def candidate_block(worktree, commit):
    """Configure and verify the candidate checkout; returns the declared block (commit, worktree, source digest)."""
    source = common.source_sha256(worktree)
    common.configure(worktree, commit, source)
    common.ensure_master_on_path()
    from importlib.metadata import version as _dist_version
    from particlegan.recipes import DEFAULT_RECIPE
    if DEFAULT_RECIPE != common.DEFAULT_RECIPE_EXPECTED:
        raise SystemExit(f"DEFAULT_RECIPE {DEFAULT_RECIPE} != {common.DEFAULT_RECIPE_EXPECTED}")
    v = common.verified()
    return dict(commit=commit, label=commit[:9], worktree=str(Path(worktree).resolve()), source_sha256=source,
                source_rule="common.source_sha256: one sha over every *.py under particlegan/, benchmarks/toy_audit/, "
                            "experiments/forge/ (v3 run_h1.master_source_sha256 rule)",
                version=_dist_version("particlegan"), default_recipe=DEFAULT_RECIPE,
                particlegan_file=v["particlegan_file"], clean=True,
                role="execution checkout of every new v4 cell (anchors, proxy, the new candidate) and of H1")


# ---------------------------------------------------------------- 2. v3 cards (byte copies)
def v3_cards():
    """{identity: bytes} of the four v3 frozen cards after checking the pinned v3 step-C manifest binds them."""
    doc, sha = common.bound_manifest(V3 / "declarations", "competent-baseline-v3-manifest-v1")
    if sha != V3_STEP_C_MANIFEST_SHA256 or doc.get("step") != "C":
        raise SystemExit(f"v3 step-C manifest sha {sha} != pinned {V3_STEP_C_MANIFEST_SHA256} (or not step C)")
    out = {}
    for i in V3_CARD_IDS:
        p = V3 / "declarations" / f"{i}.json"
        if common.manifest_entry(doc, p) != _sha(p):
            raise SystemExit(f"{p} is not the card the v3 step-C manifest binds")
        out[i] = p.read_bytes()
    return out


# ---------------------------------------------------------------- 3. candidates
def master_recipe_dicts(names, worktree=CARRIED_SOURCE_WORKTREE):
    """{name: get_recipe(name).to_dict()} on the carried-source worktree, read in a fresh subprocess (no bytecode)."""
    code = ("import json,sys; from particlegan import get_recipe; "
            "print(json.dumps({n: get_recipe(n).to_dict() for n in json.loads(sys.argv[1])}, allow_nan=False))")
    env = dict(os.environ, PYTHONPATH=str(worktree), PYTHONDONTWRITEBYTECODE="1")
    res = subprocess.run([sys.executable, "-B", "-c", code, json.dumps(list(names))], capture_output=True, text=True,
                         env=env, cwd=str(worktree), check=False)
    if res.returncode:
        raise SystemExit(f"reading master recipes failed: {res.stderr[-400:]}")
    return json.loads(res.stdout.strip().splitlines()[-1])


def candidates(candidate, master_dicts=None):
    """The v4 candidate set: the 38 v3 candidates (each unchanged on the candidate checkout) + t4_nash_v3_placement."""
    from particlegan import Recipe, get_recipe
    v3c_path = V3 / "declarations" / "step-B" / "candidates.json"
    v3c = json.loads(v3c_path.read_text())
    names = list(v3c["candidates"])
    census = {r["name"]: r for r in v3c["census"]}
    master_dicts = master_dicts if master_dicts is not None else master_recipe_dicts(names)
    defaults = {f.name: f.default for f in dataclasses.fields(Recipe)}
    rows, extra_keys = [], None
    for n in names:
        d3 = master_dicts[n]
        d4 = json.loads(json.dumps(get_recipe(n).to_dict()))
        if common.json_sha256(d3) != census[n]["recipe_dict_sha256"]:
            raise SystemExit(f"{n}: master dict does not hash to the v3 census sha (carried-source worktree changed)")
        changed = sorted(k for k in d3 if d4.get(k) != d3[k])
        added = sorted(set(d4) - set(d3))
        not_default = sorted(k for k in added if d4[k] != defaults.get(k))
        if changed or not_default or set(d3) - set(d4):
            raise SystemExit(f"{n}: not unchanged on the candidate checkout (changed {changed}, added non-default "
                             f"{not_default}, removed {sorted(set(d3) - set(d4))})")
        extra_keys = added if extra_keys is None else extra_keys
        if added != extra_keys:
            raise SystemExit(f"{n}: added keys {added} differ from the other presets' {extra_keys}")
        rows.append(dict(name=n, unchanged=True, v3_recipe_dict_sha256=census[n]["recipe_dict_sha256"],
                         recipe_dict_sha256=common.json_sha256(d4)))
    try:
        new = json.loads(json.dumps(get_recipe(NEW_CANDIDATE).to_dict()))
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"{NEW_CANDIDATE} is not a preset on the candidate checkout: {e}")
    v3_keys = set().union(*(set(master_dicts[n]) for n in names))
    base = json.loads(json.dumps(get_recipe("t4_nash_v3").to_dict()))
    rows.append(dict(name=NEW_CANDIDATE, unchanged=None, recipe_dict_sha256=common.json_sha256(new),
                     placement_fields_set=sorted(set(new) - v3_keys),
                     delta_vs_t4_nash_v3=sorted(k for k in set(new) | set(base)
                                                if k != "name" and new.get(k) != base.get(k)),
                     labels=NEW_LABELS[NEW_CANDIDATE]))
    cands = names + [NEW_CANDIDATE]
    return dict(schema="competent-baseline-v4-candidates-v1", policy=POLICY_ID, created=CREATED,
                candidates=cands, count=len(cands), labels=NEW_LABELS,
                rule=("the 38 v3 candidates (unchanged on the candidate checkout: master 0.18.1 keys equal, added "
                      "keys at their Recipe defaults) plus t4_nash_v3_placement; recipes named explicitly and "
                      "executed exactly"),
                v3_candidates=dict(path=_rel(v3c_path), sha256=_sha(v3c_path), count=len(names)),
                added_recipe_keys=extra_keys or [], checkout=dict(commit=candidate["commit"]), census=rows)


# ---------------------------------------------------------------- 4. proxy card
def h1_host_shape():
    """ONLY the host block of the v3 H1 card (architecture + case resources); nothing else of H1 is read."""
    host = json.loads((V3 / "declarations" / f"{common.ID_H1}.json").read_text())["host"]
    return host["architecture"], {k: host["case"][k] for k in H1_SHAPE_KEYS}


def g(metric, cls, catches, lattice=None, eps_g=None, why=None):
    out = dict(metric=metric, op="<=", **{"class": cls}, badness="x", eps_g=eps_g, lattice=lattice,
               catches=list(catches))
    if why:
        out["eps_g_reason" if eps_g is not None else "note"] = why
    return out


def proxy_gates():
    import proxy_law
    C = proxy_law.CATCH
    m256 = {"kind": "multiples", "step": 1 / 256}
    return [
        g("cell_tv", "mass", C["cell_tv<="], lattice=m256, why="multiples of 1/256 (one row) on a 256-row table"),
        g("outside_mass", "mass", C["outside_mass<="], lattice=m256,
          why="multiples of 1/256 (one row) on a 256-row table"),
        g("comp_w1_rel", "scale", C["comp_w1_rel<="], eps_g="witness", why="the witness's own constructive W1 (D2)"),
        g("comp_log_sd", "scale", C["comp_log_sd<="], eps_g="witness",
          why="the witness's own constructive log-sd error (D2)"),
        g("mix_ks", "scale", C["mix_ks<="], eps_g=1 / 512, why="1/(2n) for the 256-row table"),
    ]


ATTAINABILITY = dict(
    id="proxy-attainability-v1",
    role=("GATING admission control (explicit diagnostic cohort; never a candidate cell, never evidence of learned "
          "quality): can the proxy host's generator class place the canonical proxy witness?"),
    when="step C, after the proxy thresholds are derived and before the admission verdict is frozen; no candidate "
         "trainer, no recipe and no proxy data sampler is used",
    procedure="controls/capacity.py capacity.run(api-line1d-proxy-exact, card, witness, scorer=proxy_law.score_table) "
              "with the declared 20000-step fit (capacity.DECLARED)",
    generator=("master lib.toy_models.SimpleMLPGenerator(z_dim=4, hidden_dim=96, n_hidden=3, out_dim=1) with the "
               "public deterministic_orthogonal_(G, seed=0) (the proxy host's G and init)"),
    latents="z = 0.5 * torch.randn(256, 4, generator=torch.Generator().manual_seed(0)), float32, frozen",
    assignment="monotone: rows sorted by z[:, 0] ascending receive the witness values sorted ascending (stable)",
    pass_rule="the fitted table G(z) (256 x 1, float32) scored by proxy_law.score_table passes the frozen joint gate",
    on_fail="proxy NOT_ADMITTED: no admitted gating proxy, the selection is BLOCKED (never a candidate FAIL)",
    scope="a PASS shows the G class can represent the witness (capacity), not that any trainer can reach it")

SEMANTIC_CONTROLS = [
    "the real witness passes the frozen joint gate", "a NaN row fails validity (never passes)",
    "a wrong table sha256 is refused", "the oracle dict is refused by score_table",
    "row order does not change any gate metric",
    "damage: moving the first k rows of component 0 to -4.0 (outside every core) flips the joint gate (smallest k)",
    "fresh process: proxy_law.score_table and proxy_host.ProxyFixture.exact_scorer resolve to the same function"]


def proxy_card(candidate):
    import proxy_host
    import proxy_law
    arch, shape = h1_host_shape()
    if arch != proxy_host.HOST:
        raise SystemExit("proxy_host.HOST differs from the H1 card's host.architecture block")
    case = proxy_host.proxy_case()
    if {k: case[k] for k in H1_SHAPE_KEYS} != shape:
        raise SystemExit(f"proxy case resources differ from the H1 card's host.case: {shape}")
    law = proxy_law.DECLARED
    rel = lambda n: _rel(V4 / "lib" / n)  # noqa: E731
    return dict(
        schema=CARD_SCHEMA, id=common.ID_PROXY, policy=POLICY_ID, created=CREATED, cohort="atoms", rows=common.ROWS,
        dim=1, role="gating selection identity (D5): proxy 1-D zero-sigma table; never H1, never a Forge holdout",
        law=dict(case["law"], law_sha256=case["law_sha256"], law_object_sha256=law.sha256(),
                 law_args=dict(law="proxy_law.DECLARED", rows=common.ROWS)),
        fairness=FAIRNESS,
        host=dict(module=rel("proxy_host.py"), module_sha256=_sha(V4 / "lib" / "proxy_host.py"),
                  host_class="proxy_host.ProxyFixture",
                  runner=_rel(V4 / "run" / "run_proxy.py"), runner_sha256=_sha(V4 / "run" / "run_proxy.py"),
                  architecture=proxy_host.HOST,
                  architecture_source=("equal to O/v3/declarations/api-line3-shapes-exact.json host.architecture "
                                       "and host.case resources (asserted when this card was written)"),
                  case={k: case[k] for k in ("id", "kind", *H1_SHAPE_KEYS, "law_sha256", "role", "label_on_pass",
                                             "label_on_fail", "profile")},
                  recipe_rule="named explicitly with --recipe; the resolved recipe is executed exactly"),
        sampling=dict(sampling_law="enumerated_prior_without_output_noise (D7): the 256-row particle table pushed "
                                   "through the live served generator; weights 1/256 by row position",
                      host_sampling=proxy_host.SAMPLING, pins="h1_host.served_law_pins (the H1 host's pins)",
                      on_pin_failure="BLOCKED (no sampled fallback)",
                      on_nonfinite="DIVERGED (numerical FAIL) when pins verify and the served table is non-finite"),
        evaluator=dict(function="proxy_law.exact_metrics", via="proxy_law.score_table (sha256 provenance guard)",
                       version=proxy_law.EVALUATOR_VERSION, kwargs=dict(law="proxy_law.DECLARED", rows=common.ROWS),
                       file=rel("proxy_law.py"), file_sha256=_sha(V4 / "lib" / "proxy_law.py")),
        gates=proxy_gates(), structural=[], validity=["rows==256", "sum_w==1", "finite"],
        witness=dict(proxy_law.WITNESS, note="x_{k,i} = Q_k((i+.5)/a_k), a = (90, 166), component-major"),
        defects=dict(proxy_law.DEFECTS), catch_map=dict(proxy_law.CATCH),
        reference_scoring=("each reference table (witness and every defect) is built by proxy_law.build(spec), cast "
                           "to float32, hashed with common.table_sha256 and scored by proxy_law.score_table: the "
                           "path that scores candidate tables. Once, in step C, before any candidate run."),
        oracle=dict(function="proxy_law.oracle_metrics", kwargs=dict(law="proxy_law.DECLARED"),
                    use="admission check (a) only (also at its stated error bounds)"),
        attainability_control=ATTAINABILITY, semantic_controls=SEMANTIC_CONTROLS,
        witness_code_sha256={rel("proxy_law.py"): _sha(V4 / "lib" / "proxy_law.py")},
        verdict_rule="exact sustained PASS at the last 5 of 24 checks (D4)",
        claims=dict(PASS="exact sustained PASS at seed 0 (proxy)", FAIL="exact FAIL at seed 0 (proxy)",
                    DIVERGED="exact FAIL at seed 0 (proxy, diverged)",
                    NOT_ADMITTED="no admitted gating proxy: the selection is BLOCKED"),
        thresholds=None, master=candidate)


# ---------------------------------------------------------------- 5. carried cells and anchors
def carried():
    """carried.json: the v3 records sha and, for every carried cell, its dir, cell.json sha and v3 record json sha."""
    rp = V3 / "selection" / "records.json"
    recs = json.loads(rp.read_text())
    names = set(json.loads((V3 / "declarations" / "step-B" / "candidates.json").read_text())["candidates"])
    cells = []
    for c in recs["cells"]:
        if c["identity"] in CARRIED_IDS and c["candidate"] in names:
            d = V3 / "runs" / c["identity"] / c["candidate"]
            cells.append(dict(identity=c["identity"], candidate=c["candidate"], dir=_rel(d),
                              cell_json_sha256=_sha(d / "cell.json"), record_json_sha256=common.json_sha256(c),
                              status=c["status"], verdict=c.get("verdict")))
    if len(cells) != len(CARRIED_IDS) * len(names):
        raise SystemExit(f"carried cells {len(cells)} != {len(CARRIED_IDS)} x {len(names)}")
    return dict(schema="competent-baseline-v4-carried-v1", created=CREATED, source_label=common.CARRIED_SOURCE_LABEL,
                source_commit=common.CARRIED_SOURCE_COMMIT,
                records=dict(path=_rel(rp), sha256=_sha(rp), schema=recs["schema"]),
                rule=("carried cells are never executed; score_cells re-scores each one read-only from O/v3 and the "
                      "re-score must equal the v3 record on status, verdict, v1, U, binding gate, terminal passes, "
                      "eligibility, robust and diverged step (else INVALID)"),
                cells=sorted(cells, key=lambda c: (c["identity"], c["candidate"])), count=len(cells))


def anchors():
    import score_cells
    rows = []
    for i in ANCHOR_IDS:
        for r in ANCHOR_RECIPES:
            d = V3 / "runs" / i / r
            fp = score_cells.fingerprint(i, d)
            if fp["status"] != "COMPLETE":
                raise SystemExit(f"anchor {i}/{r} is {fp['status']} in v3 (anchors must be COMPLETE)")
            rows.append(dict(identity=i, candidate=r, v3_dir=_rel(d), v3_cell_json_sha256=_sha(d / "cell.json"),
                             fingerprint=fp))
    return dict(schema="competent-baseline-v4-anchors-v1", created=CREATED, anchors=rows, count=len(rows),
                rule=("each anchor is re-run on the candidate checkout (selection/run_selection.py, runs/_anchors) and "
                      "must reproduce its v3 fingerprint: status, every per-check table/draws sha256, the initial "
                      "model digests, the batch sequence and the v3 recipe keys (extra keys and initial_state_sha256 "
                      "are recorded, not gating); any mismatch makes the whole selection INVALID"))


# ---------------------------------------------------------------- 6. policy
def policy(candidate, cards):
    v3p = O / "policy" / "policy-calibrated-v3.json"
    return dict(
        schema=common.POLICY_SCHEMA, id=POLICY_ID, created=CREATED,
        supersedes=dict(file=_rel(v3p), sha256=_sha(v3p),
                        note="v3 stays byte-for-byte; v4 is a new policy version, never a regrade of v3 results"),
        owner_documents={_rel(p): _sha(p) for p in OWNER_DOCS if p.exists()},
        decisions="placement owner decisions D1-D6 (placement/design/OWNER-DECISIONS-placement-2026-12-16.md)",
        checkouts=dict(candidate=candidate, carried_source=dict(
            commit=common.CARRIED_SOURCE_COMMIT, label=common.CARRIED_SOURCE_LABEL,
            worktree=str(CARRIED_SOURCE_WORKTREE), role="source of the carried v3 cells (never executed in v4)")),
        identities={c["id"]: dict(cohort=c["cohort"], role=c["role"]) for c in cards},
        gating=[common.ID_R8A, common.ID_G1D, common.ID_PROXY],
        competent=("exact sustained PASS on api-ring8-acquire-exact AND robust PASS on api-gaussian1d-acquisition-v3 "
                   "AND exact sustained PASS on api-line1d-proxy-exact"),
        selection="rank_v3 order with the gating tuple widened to three identities (lib/rank_v4.py)",
        carried="v3 ring8 acquire / gaussian1d / hold cells of the 38 unchanged presets, bound by sha (carried.json)",
        anchors="t4_nash_v3, minimal, unified_v20 x {ring8 acquire, gaussian1d} re-run; any mismatch -> INVALID",
        hold="ring8 hold runs as declared for the new candidate, non-gating (owner D6)",
        h1=dict(run_once=True, requires="a verified SELECTED record (run/run_h1.py verify_selection)",
                pass_wording=H1_PASS_WORDING, lock="v4/confirmation/H1-RUN-LOCK.json (a v3 lock also refuses)"),
        labels=NEW_LABELS,
        protocol=dict(seed=common.SEED, device="cpu", threads=1, checks=common.CHECKS, terminal=common.TERMINAL,
                      no_seed_search="one protocol seed (0); no seed-only experiments"))


# ---------------------------------------------------------------- 7. manifest
def manifest(files, candidate):
    return dict(schema=MANIFEST_SCHEMA, step="B", policy=POLICY_ID, created=CREATED,
                build=dict(commit=candidate["commit"], worktree=candidate["worktree"],
                           source_sha256=candidate["source_sha256"]),
                files={_rel(p): _sha(p) for p in files}, bound_code=bound_code(),
                owner_documents={_rel(p): _sha(p) for p in OWNER_DOCS if p.exists()})


def build_all(candidate):
    """{path: bytes} of every step-B output (nothing written)."""
    out = {DECL / f"{i}.json": b for i, b in v3_cards().items()}
    pc = proxy_card(candidate)
    import gap_v3
    gap_v3.check_card(pc, "exact")
    if gap_v3.card_state(pc)[0] != "NOT_FROZEN":
        raise SystemExit("step-B proxy card must be NOT_FROZEN")
    out[STEP_B / f"{common.ID_PROXY}.json"] = _dump(pc).encode()
    out[STEP_B / "candidates.json"] = _dump(candidates(candidate)).encode()
    out[STEP_B / "carried.json"] = _dump(carried()).encode()
    out[STEP_B / "anchors.json"] = _dump(anchors()).encode()
    cards = [json.loads(out[DECL / f"{i}.json"]) for i in V3_CARD_IDS] + [pc]
    out[POLICY] = _dump(policy(candidate, cards)).encode()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate-worktree", type=Path, required=True)
    ap.add_argument("--candidate-commit", required=True, help="40-hex commit of the capability branch")
    ap.add_argument("--check", action="store_true", help="compare with the files on disk; write nothing")
    a = ap.parse_args(argv)
    candidate = candidate_block(a.candidate_worktree, a.candidate_commit)
    out = build_all(candidate)
    if a.check:
        bad = [_rel(p) for p, b in out.items() if not p.exists() or p.read_bytes() != b]
        if (STEP_B / "manifest.json").exists():
            m = json.loads((STEP_B / "manifest.json").read_text())
            bad += [k for sect in ("files", "bound_code") for k, v in m[sect].items() if _sha(O / k) != v]
        print(json.dumps(dict(check="ok" if not bad else "MISMATCH", mismatches=bad)))
        return 1 if bad else 0
    for p, b in out.items():
        if p.exists() and p.read_bytes() != b:
            raise SystemExit(f"{p} exists with different bytes; declarations are frozen")
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    POLICY.with_suffix(".sha256").write_text(f"{_sha(POLICY)}  {POLICY.name}\n")
    man = manifest(sorted(out), candidate)
    (STEP_B / "manifest.json").write_text(_dump(man))
    (STEP_B / "manifest.sha256").write_text(f"{_sha(STEP_B / 'manifest.json')}  manifest.json\n")
    print(json.dumps(dict(written=[_rel(p) for p in sorted(out)], manifest_sha256=_sha(STEP_B / "manifest.json"),
                          candidates=json.loads(out[STEP_B / "candidates.json"])["count"],
                          checkout=candidate["commit"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

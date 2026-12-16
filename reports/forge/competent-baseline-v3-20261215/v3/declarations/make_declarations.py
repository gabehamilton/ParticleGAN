"""Policy v3, step B (Freeze): write the identity cards, candidate set, policy file, mix5 retirement record and the
sha256 manifest.

Nothing declared is computed here: no witness, defect, oracle, replicate or H1-law value is evaluated, and nothing
trains. Constructors are recorded as specs (tables.constructor_spec); master is read only for its case/recipe
declarations (contract.discover, list_cases, get_recipe(...).to_dict()). Every card leaves thresholds null
(NOT_FROZEN). Step B files live in declarations/step-B/ and stay byte-for-byte; step C writes the frozen cards to
declarations/<id>.json (the step-B card plus thresholds and admission, bound to the step-B manifest sha).

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy \
        --with matplotlib --with pillow python -B declarations/make_declarations.py [--check]
--check re-derives every file in memory and compares bytes with what is on disk (no writes).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
V3 = Path(__file__).resolve().parents[1]
for p in (V3, V3 / "lib", V3 / "run"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from lib import common  # noqa: E402

common.ensure_master_on_path()
import gap_v3  # noqa: E402
import tables  # noqa: E402
import exact_eval  # noqa: E402
import line3_law  # noqa: E402
import h1_host  # noqa: E402
import run_h1  # noqa: E402

O = common.O
DECL = V3 / "declarations" / "step-B"     # step B declarations (thresholds null); step C writes declarations/<id>.json
POLICY = O / "policy" / "policy-calibrated-v3.json"
CREATED = "2026-12-15"
SCHEMA = "competent-baseline-v3-identity-card-v1"
POLICY_ID = "competent-baseline-policy-v3"

OWNER_DOCS = [O / "design" / "OWNER-DECISIONS-v3-2026-12-15.md", O / "design" / "OWNER-RULINGS-2026-12-15.md",
              V3 / "SPEC-A.md", V3 / "BUILD-NOTES.md"]
BOUND_CODE = sorted([*(V3 / "lib").glob("*.py"), *(V3 / "run").glob("*.py"), V3 / "controls" / "run_controls.py",
                     V3 / "controls" / "capacity.py", V3 / "admission" / "run_admission.py",
                     V3 / "selection" / "run_selection.py", Path(__file__).resolve()])

RING_LAW = dict(kind="ring", modes=8, radius=3.0, phase=0.0, shift=[0.0, 0.0], sigma=0.07, masses="1/8 each",
                centers="3 (cos 2pi k/8, sin 2pi k/8), k = 0..7 (tables.ring_centers(8, 3.0) = E1 C)")

OUTCOME_LABELS = {
    "PASS": "numerical PASS of the declared criterion",
    "FAIL": "numerical FAIL of the declared criterion (v1 and binding gate shown)",
    "DIVERGED": "numerical FAIL: non-finite served output at a protocol check (a NaN never passes validity; the "
                "host stops the deterministic run, so the terminal window can never PASS)",
    "BLOCKED": "cell level: the served law is not the declared one (tap pin failure, D7); not a numerical result. "
               "Selection level: a gating identity is NOT_ADMITTED (D5 allows BLOCKED or not_measured, never FAIL)",
    "INELIGIBLE": ("candidate level: a BLOCKED gating pure-atom cell whose pin failure is a declared served-law "
                   "configuration (DV12/latent perturbation, routed row control, non-particle prior, output "
                   "postprocessing) is outside the cohort: excluded from the competence determination and listed in "
                   "the scope line, never FAIL and never undetermined. The scorer grants it only when the master "
                   "recipe declaration (get_recipe(name)) independently implies the recorded category, the block "
                   "happened before any update or observation, and provenance verifies; otherwise INVALID. Master's "
                   "build-time refusal of routed rows (exact ValueError text in the read-only master training.py, "
                   "zero updates, tap never attached) is recorded as the same config BLOCK, category 'routed' "
                   "(Fixer B-1 extension, awaiting owner ratification). A runtime pin failure (membership, served "
                   "state, serve call) or any other build error stays BLOCKED/ERROR and leaves competence "
                   "undetermined"),
    "NOT_ADMITTED": "identity card not admitted in step C (D5: no fallback); its cells are NOT_MEASURED, never FAIL",
    "PREREQ_FAIL": "hold only: the exact acquire joint gate failed at update 1200, so the hold phase is not run",
    "ERROR": "infrastructure or code failure with finite output; not a numerical result (undetermined)",
    "INVALID": "provenance, sha, protocol or receipt mismatch; never scored",
    "INCOMPLETE": "protocol not complete (prefix or interrupted); never scored",
    "TIMEOUT": "runner exceeded its wall-clock budget; not a numerical result",
    "NOT_MEASURED": "card not frozen or not admitted; cells are not scored",
    "UNDETERMINED": "selection-level: some candidate's competence is not determined and none is competent",
}

REFERENCE_SCORING = ("Each reference table (canonical witness and every declared defect) is built by tables.build(spec, "
                     "**law_args), cast to float32 (common.TABLE_DTYPE), hashed with common.table_sha256 and scored "
                     "through exact_eval.score_table(identity, table, sha) with uniform weights: the same evaluator "
                     "path that scores candidate tables. The derivation runs once, in step C, before any candidate run.")


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(O))
    except ValueError:
        return str(p)


def code_hashes():
    return {_rel(p): _sha(p) for p in BOUND_CODE}


def master_block():
    from importlib.metadata import version as _dist_version
    __version__ = _dist_version("particlegan")
    from particlegan.recipes import DEFAULT_RECIPE
    import subprocess
    head = subprocess.run(["git", "-C", str(common.MASTER), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(common.MASTER), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True, check=True).stdout.strip()
    if not head.startswith(common.MASTER_COMMIT) or dirty:
        raise SystemExit(f"master worktree is not clean at {common.MASTER_COMMIT}: head {head}, dirty {dirty!r}")
    if DEFAULT_RECIPE != common.DEFAULT_RECIPE_EXPECTED:
        raise SystemExit(f"DEFAULT_RECIPE {DEFAULT_RECIPE} != {common.DEFAULT_RECIPE_EXPECTED}")
    return dict(commit=head, version=__version__, default_recipe=DEFAULT_RECIPE, worktree=str(common.MASTER),
                master_source_sha256=run_h1.master_source_sha256(),
                master_source_rule="run_h1.master_source_sha256: one sha over every *.py under particlegan/, "
                                   "benchmarks/toy_audit/, experiments/forge/")


def master_case(case_id):
    from benchmarks.toy_audit import api_contract as contract
    c = contract.discover()[case_id]
    keep = ("id", "kind", "default_steps", "batch_size", "eval_samples", "particles", "z_dim", "default_recipe",
            "sampling", "evaluation_observations", "terminal_observations", "protocol_seed", "task_sha256", "law",
            "law_sha256", "thresholds")
    return {k: c.get(k) for k in keep if k in c}


def ring8_kwargs():
    kw = dict(shift=[0.0, 0.0], sigma=0.07, rows=common.ROWS, mass_floor=32 / 4096, quality_sigmas=3)
    actual = dict(shift=[0.0, 0.0], sigma=exact_eval.RING8_SIGMA, rows=common.ROWS,
                  mass_floor=exact_eval.RING8_MASS_FLOOR, quality_sigmas=exact_eval.RING8_QUALITY_SIGMAS)
    if kw != actual:
        raise SystemExit(f"declared ring8 evaluator kwargs {kw} != the values score_table uses {actual}")
    return kw


def evaluator_block(function, kwargs):
    return dict(function=f"exact_eval.{function}", via="exact_eval.score_table (sha256 provenance guard)",
                kwargs_binding="score_table calls the evaluator with these values (module constants); step B "
                               "asserts equality, so they are bound, not decorative",
                version=exact_eval.EVALUATOR_VERSION, kwargs=kwargs,
                file=_rel(V3 / "lib" / "exact_eval.py"), file_sha256=_sha(V3 / "lib" / "exact_eval.py"))


def witness_code():
    return {_rel(V3 / "lib" / n): _sha(V3 / "lib" / n) for n in ("tables.py", "line3_law.py", "exact_eval.py")}


def g(metric, op, cls, catches, badness="x", lattice=None, eps_g=None, why=None, original=None):
    out = dict(metric=metric, op=op, **{"class": cls}, badness=badness, eps_g=eps_g, lattice=lattice,
               catches=list(catches))
    if original is not None:
        out["original"] = original
    if why:
        out["eps_g_reason" if eps_g is not None else "note"] = why
    return out


def tap_block():
    return dict(
        sampling_law="enumerated_prior_without_output_noise (D7): the 256-row particle table pushed through the live "
                     "served generator; weights 1/256 by row position",
        serve_call=dict(n=common.ROWS, seed=0, ema=False, output_noise=False, fixed_first_n=True),
        pins=["prior: finite code_law table (particles), sigma 0 / eps 0", "output_noise False", "DV12 off",
              "served state named (live or averaged)", "no routed/feature control, no postprocessing",
              "weights uniform by row position", "4096 host draws at the check seed are members of the table "
              "(|x - row| <= 1e-5 (1 + max|x|)); display/membership only"],
        on_pin_failure="BLOCKED (no sampled fallback, D7)",
        on_nonfinite="DIVERGED (numerical FAIL) when pins verify and the served table at a check is non-finite",
        reader=_rel(V3 / "lib" / "tap.py"), reader_sha256=_sha(V3 / "lib" / "tap.py"),
        pins_module=_rel(V3 / "lib" / "served_pins.py"), pins_sha256=_sha(V3 / "lib" / "served_pins.py"))


def ring8_gates():
    lat = {"kind": "multiples", "step": 1 / 256}
    C = tables.RING8_CATCH
    return [
        g("hq", ">=", "mass", C["hq>="], badness="1-x", lattice=lat),
        g("mass_tv", "<=", "mass", C["mass_tv<="], lattice=lat),
        g("min_cov_eigen", ">=", "scale", C["min_cov_eigen>="]),
        g("max_cov_eigen", "<=", "scale", C["max_cov_eigen<="]),
        g("max_radial_ks", "<=", "scale", C["max_radial_ks<="], eps_g=1 / 64,
          why="1/(2n) for a 32-row mode table (the witness's constructive KS discretization, D2)"),
    ]


def ring8_card(identity, master, cases):
    hold = identity == common.ID_R8H
    case = cases[common.MASTER_CASE[identity]]
    card = dict(
        schema=SCHEMA, id=identity, policy=POLICY_ID, created=CREATED, cohort="atoms", rows=common.ROWS, dim=2,
        role=("stability only (non-gating); reported beside the selection" if hold else "gating selection identity"),
        law=dict(RING_LAW, law_args=dict(centers="tables.ring_centers(8, 3.0)", sigma=0.07, rows=common.ROWS)),
        host=dict(master_case=common.MASTER_CASE[identity], master_case_declaration=case,
                  runner=_rel(V3 / "run" / "run_exact_vector.py"),
                  runner_sha256=_sha(V3 / "run" / "run_exact_vector.py"),
                  protocol=dict(seed=common.SEED, checks=common.CHECKS, terminal=common.TERMINAL,
                                check_rule="24 post-update checks at ceil(default_steps * i / 24), i = 1..24",
                                eval_draw="observe(n=4096, seed=seed+10000) at every check: display and membership "
                                          "only; exact scoring reads the served table"),
                  recipe_rule="named explicitly with --recipe; the resolved recipe is executed exactly"),
        sampling=tap_block(),
        evaluator=evaluator_block("ring8_exact_metrics", ring8_kwargs()),
        gates=ring8_gates(),
        structural=[["modes", "==", 8, list(tables.RING8_CATCH["modes=="])]],
        validity=["rows==256", "sum_w==1", "finite"],
        witness=dict(tables.constructor_spec(tables.ring8_witness),
                     note="E1 R1_ATOMS construction (32 rows per mode, mode-major)"),
        defects={n: tables.constructor_spec(e) for n, e in tables.RING8_DEFECTS.items()},
        catch_map=dict(tables.RING8_CATCH), catch_map_source="v2 verbatim (P1-admission-v2/DECLARATION.json "
                                                             "catch_map.ring8)",
        reference_scoring=REFERENCE_SCORING,
        oracle=dict(function="exact_eval.ring8_oracle_metrics", kwargs=dict(shift=[0.0, 0.0], sigma=0.07,
                                                                           quality_sigmas=3, max_error=1e-12),
                    use="admission check (a) only; never a substitute for a table"),
        witness_code_sha256=witness_code(),
        attainability_diagnostic=(None if hold else dict(
            RING8_ATTAINABILITY, module="v3/controls/capacity.py (capacity.run(api-ring8-acquire-exact, ...))")),
        verdict_rule="exact sustained PASS: the exact joint gate passes at each of the last 5 of 24 checks (D4); "
                     "v1 (worst check key) and the binding gate are shown beside every verdict",
        thresholds=None,
        master=master,
        outcome_labels=OUTCOME_LABELS,
    )
    if hold:
        card.update(
            threshold_source=("the api-ring8-acquire-exact derivation, copied verbatim in step C: same law, witness, "
                              "catalog and evaluator, so the gap rule gives identical numbers"),
            prerequisite=dict(identity=common.ID_R8A, step=1200, rule=(
                "the exact acquire joint gate on the served table at update 1200 replaces master's sampled "
                "prerequisite; a failure gives PREREQ_FAIL (the hold phase does not run)")),
            claims=dict(
                PASS="exact sustained PASS on api-ring8-hold-exact at seed 0: after passing the exact acquire gate at "
                     "update 1200, the served table passes the exact joint gate at each of the last 5 of 24 checks "
                     "to update 2400",
                FAIL="exact FAIL on api-ring8-hold-exact at seed 0 (stability, non-gating)"))
    else:
        card.update(claims=dict(
            PASS="exact sustained PASS on api-ring8-acquire-exact at seed 0: under master 0.18.1 api-ring8-acquire "
                 "with the named recipe executed exactly, the 256-row pure-atom served table passes the exact joint "
                 "gate (validity, modes==8, hq, mass_tv, min/max_cov_eigen, max_radial_ks at their frozen "
                 "thresholds) at each of the last 5 of 24 post-update checks",
            FAIL="exact FAIL on api-ring8-acquire-exact at seed 0 (not competent)",
            NOT_ADMITTED="no admitted pure-atom selection identity"))
    return card


def g1d_card(master, cases):
    case = cases[common.MASTER_CASE[common.ID_G1D]]
    from benchmarks.toy_audit.api_gaussian1d import list_cases
    spec = list_cases()[0]["spec"]
    law = dict(kind="gaussian_mixture", means=[[2.0]], covariances=[[[0.25]]], masses=[1.0])
    if [spec["means"], spec["covariances"], spec["masses"]] != [law["means"], law["covariances"], law["masses"]]:
        raise SystemExit(f"master gaussian1d spec law {spec['means']} {spec['covariances']} != declared N(2, .5^2)")
    sh = .1, .2
    defects = {f"d_meanshift{d:g}": dict(constructor="mu + d*sd + sd*eps", params=dict(d=d)) for d in sh}
    defects.update({f"d_std{f:g}": dict(constructor="mu + f*sd*eps", params=dict(f=f)) for f in (.9, 1.1)})
    return dict(
        schema=SCHEMA, id=common.ID_G1D, policy=POLICY_ID, created=CREATED, cohort="continuous", dim=1,
        role="gating selection identity (continuous cohort)",
        law=law,
        host=dict(master_case=common.MASTER_CASE[common.ID_G1D], master_case_declaration=case,
                  runner=_rel(V3 / "run" / "run_g1d_v3.py"), runner_sha256=_sha(V3 / "run" / "run_g1d_v3.py"),
                  task_owned=("MoG prior sigma .025 (sigma_rel 0, standardize False), 32x2 host, Fourier 2, z_dim 2, "
                              "1000 updates: the task's architecture and prior, held fixed across candidates"),
                  protocol=dict(seed=common.SEED, checks=common.CHECKS, terminal=common.TERMINAL,
                                check_rule="24 post-update checks at ceil(1000 i / 24)"),
                  recipe_rule="named explicitly with --recipe (the case's default_recipe k3p is not substituted)"),
        sampling=dict(
            served="master VectorFixture.observe: trainer.sample(4096, generator=seed+10000, output_noise=False), "
                   "live (no EMA); the same eval seed at every check (host shared eval seed)",
            capture=("run_g1d_v3 RawTap: column 0 of the 4096 draws score_case just scored, float32, "
                     "raw-draws.npz step{S}_view0_samples"),
            evaluator="benchmarks.toy_audit.gaussian1d_quality.score_samples (master, unmodified); bootstrap via "
                      "score_cells.g1d_batch_scorer (bitwise-equal batched form)"),
        sampled=dict(
            n=4096, alpha=.05, G=4, defect_quantile=.10,
            threshold_n=8000, threshold_seeds=[600000, 607999],
            admission_n=4000, admission_seeds=[700000, 703999],
            robust_B=17000, robust_seed=110000,
            reference_stream=("replicate seed s: eps = numpy default_rng([s, 1]).standard_normal((4096, 1)) in float64, "
                              "shared by the oracle and every defect of that replicate (paired); each reference sample "
                              "is cast to float32 before scoring (the served capture dtype)"),
            oracle="mu + sd*eps, mu = 2, sd = .5",
            admission=("CP 95% (scipy.stats.beta.ppf): oracle joint pass LCB >= .95, each declared defect UCB <= .10; "
                       "a bound straddling its bar is INDETERMINATE (not admitted)"),
            robust_pass=("observed sustained PASS and CP95 LCB >= .90 over robust_B paired bootstrap replicates "
                         "(default_rng([robust_seed, b]).integers(0, n, n), the same index at all 5 checks)")),
        gates=[
            g("mean_error_sigma", "<=", "scale", ["d_meanshift0.1", "d_meanshift0.2"]),
            g("std_ratio", ">=", "scale", ["d_std0.9"]),
            g("std_ratio", "<=", "scale", ["d_std1.1"]),
            g("cdf_ks", "<=", "scale", [], original=.05,
              why=("no declared defect: keeps the original .05 verbatim from v2, so admission (c) is vacuous for "
                   "this gate (disclosed gap; the v2 catalog is kept verbatim)")),
        ],
        structural=[],
        validity=[["sample_count", ">=", 4096], ["finite_fraction", "==", 1.0]],
        witness=dict(constructor="oracle", note="continuous served law: the witness is the oracle sample (v2)"),
        defects=defects,
        catch_map={"mean_error_sigma<=": ["d_meanshift0.1", "d_meanshift0.2"], "std_ratio>=": ["d_std0.9"],
                   "std_ratio<=": ["d_std1.1"], "cdf_ks<=": []},
        catch_map_source="v2 verbatim (P1-admission-v2/p1common.py CATCH['gaussian1d'])",
        verdict_rule=("robust PASS (continuous cohort, D4; a competent-baseline rule with no Forge parity): observed "
                      "sustained PASS at the last 5 of 24 checks and bootstrap CP95 LCB >= .90; exact5 on this cohort "
                      "is INVALID"),
        cohort_key_note="served_noise=False (master sampling text says output_noise=False)",
        claims=dict(PASS="robust PASS on api-gaussian1d-acquisition-v3 at seed 0",
                    FAIL="FAIL on api-gaussian1d-acquisition-v3 at seed 0 (not competent)",
                    NOT_ADMITTED=("gaussian1d-v3 NOT_ADMITTED: no selection (selection status BLOCKED per D5; cells "
                                  "NOT_MEASURED, never FAIL)")),
        thresholds=None,
        master=master,
        outcome_labels=OUTCOME_LABELS,
    )


def h1_gates():
    C = tables.LINE3_CATCH
    m256 = {"kind": "multiples", "step": 1 / 256}
    return [
        g("mass_tv", "<=", "mass", C["mass_tv<="], lattice=m256),
        g("min_mass_ratio", ">=", "mass", C["min_mass_ratio>="], badness="1-x",
          lattice={"kind": "ratios", "rows": common.ROWS, "alloc": list(h1_host.ALLOCATION)}),
        g("comp_w1", "<=", "scale", C["comp_w1<="], eps_g="witness",
          why="the witness's own constructive W1 (D2)"),
        g("comp_ks", "<=", "scale", C["comp_ks<="], eps_g=1 / 102, why="1/(2n) for the 51-row component table"),
        g("outlier_mass", "<=", "mass", C["outlier_mass<="], lattice=m256),
        g("mix_ks", "<=", "scale", C["mix_ks<="], eps_g=1 / 512, why="1/(2n) for the 256-row table"),
    ]


RING8_ATTAINABILITY = dict(
    id="ring8-attainability-v1",
    role=("NON-GATING interpretive diagnostic (explicit separate cohort; never a candidate cell, never evidence of "
          "learned quality, never changes admission): can master's ring8 host generator class place the canonical "
          "witness table, i.e. is the exact bar attainable by the host architecture at all"),
    why=("an iid 256-row draw from the ring law has radial KS far above a witness-anchored bar, so only near-quantile "
         "placement passes; this diagnostic tells the reader whether a NO_COMPETENT result could be an architecture "
         "limit rather than a trainer limit (independent review, step B)"),
    when="step C, after the acquire thresholds are frozen",
    generator=("master lib.toy_models.SimpleMLPGenerator(z_dim=4, hidden_dim=96, n_hidden=3, out_dim=2) (the "
               "api_vectors ring host's G), public init.deterministic_orthogonal_(G, seed=0)"),
    latents="z = 0.5 * torch.randn(256, 4, generator=torch.Generator().manual_seed(0)), float32, frozen",
    assignment=("rows sorted by atan2(z[:,1], z[:,0]) receive the witness rows sorted by atan2(y, x) (stable sorts)"),
    fit=("torch.optim.Adam(G.parameters(), lr=1e-3) with CosineAnnealingLR(T_max=20000, eta_min=0), full-batch "
         "MSE, 20000 steps, float32, CPU, torch.set_num_threads(1)"),
    report="PASS/FAIL of the frozen acquire joint gate on the fitted table, every gate value, max |error|",
    procedure_calibration=("synthetic ring only (8 modes, radius 2, sigma .1; never the declared ring): max |error| "
                           ".0017, radial KS .0156 -> .0204"),
)

CAPACITY = dict(
    id="h1-capacity-v1",
    decision="D3: a stationary capacity control is pre-registered (the frozen G class must be able to place the "
             "quantile table)",
    cohort="diagnostic (explicit separate cohort): never a candidate cell, never evidence of learned quality",
    when="step C, after the H1 thresholds are derived and before the H1 admission verdict is frozen; no candidate "
         "trainer and no H1 data sampler is used",
    generator=("master lib.toy_models.SimpleMLPGenerator(z_dim=4, hidden_dim=96, n_hidden=3, out_dim=1), "
               "initialised with the public deterministic_orthogonal_(G, seed=0) (the H1 host's G and init)"),
    latents="z = 0.5 * torch.randn(256, 4, generator=torch.Generator().manual_seed(0)), float32, frozen",
    assignment=("monotone: rows sorted by z[:, 0] ascending receive the canonical witness values sorted ascending "
                "(stable sort)"),
    fit="torch.optim.Adam(G.parameters(), lr=1e-3) with CosineAnnealingLR(T_max=20000, eta_min=0), full-batch "
        "MSE(G(z), target), 20000 steps, float32, CPU, torch.set_num_threads(1)",
    pass_rule=("the fitted table G(z) (256 x 1, float32) scored by exact_eval.score_table passes the frozen H1 joint "
               "gate (gap_v3.joint_gate). Reported: max |G(z) - target|, every gate value"),
    on_fail=("H1 NOT_ADMITTED (D3 capacity): 'no independent holdout' (D5: not_measured, never FAIL, no "
             "fallback; the Fourier count and widths are never retuned)"),
    scope="a PASS shows the G class can represent the witness (capacity), not that any trainer can reach it",
    procedure_calibration=("disclosed: the schedule was chosen in step B on the synthetic test law SYN_A only "
                           "(tests/test_line3_law.py; 256 rows, allocation 128/77/51), never on the declared law: "
                           "constant lr 1e-3 left Adam's final iterate oscillating (max |error| .011); cosine "
                           "annealing gave max |error| .0025, comp_ks .00980 -> .00996, mix_ks .00196 -> .00337"),
    module="v3/controls/capacity.py (capacity.run(api-line3-shapes-exact, ...))",
)


def h1_card(master):
    law = {"line3_law.DECLARED.sha256": h1_host.check_declared_law(),
           "rule": "h1_host.check_declared_law: DECLARED parameters equal the case LAW (parameters only)"}
    case = h1_host.line3_case()
    return dict(
        schema=SCHEMA, id=common.ID_H1, policy=POLICY_ID, created=CREATED, cohort="atoms", rows=common.ROWS, dim=1,
        role="competent-baseline confirmation stage (D1), never a Forge holdout; run once in step E",
        law=dict(h1_host.LAW, law_sha256=common.json_sha256(h1_host.LAW), module_law="line3_law.DECLARED",
                 law_sha256_note=("law_sha256 = common.json_sha256(h1_host.LAW) (the case declaration); "
                                  "declared_law_check carries line3_law.DECLARED.sha256() (the evaluator's law object); "
                                  "two different hashes of two representations, bound together by "
                                  "h1_host.check_declared_law"),
                 law_args=dict(law="line3_law.DECLARED", rows=common.ROWS)),
        declared_law_check=law,
        host=dict(module=_rel(V3 / "lib" / "h1_host.py"), module_sha256=_sha(V3 / "lib" / "h1_host.py"),
                  runner=_rel(V3 / "run" / "run_h1.py"), runner_sha256=_sha(V3 / "run" / "run_h1.py"),
                  architecture=h1_host.HOST,
                  case={k: case[k] for k in ("id", "kind", "default_steps", "batch_size", "eval_samples", "particles",
                                             "z_dim", "evaluation_observations", "terminal_observations",
                                             "protocol_seed", "law_sha256", "role", "label_on_pass",
                                             "label_on_fail")},
                  run_once=dict(lock="v3/confirmation/H1-RUN-LOCK.json", retry=run_h1.RETRY_RULE,
                                max_attempts=run_h1.MAX_ATTEMPTS),
                  recipe_rule="the frozen selection's resolved recipe, executed exactly"),
        sampling=dict(tap_block(), host_sampling=h1_host.SAMPLING),
        evaluator=evaluator_block("line3_exact_metrics", dict(law="line3_law.DECLARED", rows=common.ROWS)),
        gates=h1_gates(),
        structural=[],
        validity=["rows==256", "sum_w==1", "finite"],
        witness=dict(tables.constructor_spec(tables.line3_witness),
                     note="x_{k,i} = Q_k((i+.5)/a_k), a = (128, 77, 51), component-major"),
        defects={n: tables.constructor_spec(e) for n, e in tables.LINE3_DEFECTS.items()},
        catch_map=dict(tables.LINE3_CATCH), catch_map_source="SPEC-A 3.3 (OPTIONS section 4 catalog)",
        reference_scoring=REFERENCE_SCORING,
        edge_margin_rule=("before the derivation every reference table's float32 rows must lie at least "
                          f"line3_law.EDGE_MARGIN_MIN = {line3_law.EDGE_MARGIN_MIN:g} from every cell and core edge "
                          "(Line3Law.edge_margin); any row closer makes H1 NOT ADMITTED (INDETERMINATE: a reference "
                          "verdict on the float32 edge grid)"),
        oracle=dict(function="exact_eval.line3_oracle_metrics", kwargs=dict(law="line3_law.DECLARED",
                                                                           grid_points=200001, tail=1e-17),
                    use="admission check (a) only",
                    note=("the mix_ks error bound is conservative (a Lipschitz grid bound, not the value's accuracy); "
                          "admission (a) requires a pass at the value moved by its stated bound, so the bound can only "
                          "make admission stricter")),
        capacity_control=CAPACITY,
        witness_code_sha256=witness_code(),
        verdict_rule="exact sustained PASS at the last 5 of 24 checks (D4)",
        claims=dict(PASS="confirmed at seed 0", FAIL="not confirmed at seed 0",
                    DIVERGED="not confirmed at seed 0 (diverged)",
                    NOT_ADMITTED="no independent holdout"),
        thresholds=None,
        master=master,
        outcome_labels=OUTCOME_LABELS,
    )


def candidates(master):
    from particlegan.recipes import get_recipe
    try:
        get_recipe("__v3_candidate_census__")
    except Exception as e:  # noqa: BLE001  (the master error lists every preset name)
        msg = str(e)
    names = [n.strip() for n in msg.split("choose", 1)[1].split(",") if n.strip()]
    ref = get_recipe(master["default_recipe"]).to_dict()
    rows, cands = [], []
    for n in names:
        d = get_recipe(n).to_dict()
        ndiff = sorted(k for k in d if k != "name" and d[k] != ref.get(k))
        row = dict(name=n, model=d["model"], prior_kind=d["prior_kind"], serve_average=d["serve_average"],
                   continuous_policy=d["continuous_policy"], output_noise=[d["output_noise_mode"],
                                                                            d["output_noise_std"]],
                   fields_differing_from_default=len(ndiff), recipe_dict_sha256=common.json_sha256(d))
        if n == master["default_recipe"]:
            row.update(included=True, reason="DEFAULT_RECIPE")
        elif d["model"] != "gan":
            row.update(included=False, reason=f"model family {d['model']!r}, not a GAN trainer preset")
        elif d["prior_kind"] != "particles":
            row.update(included=False, reason=f"prior_kind {d['prior_kind']!r}: not a finite served law")
        elif not ndiff:
            row.update(included=False, reason=f"duplicate of DEFAULT_RECIPE {master['default_recipe']} (0 field "
                                              "differences besides name)")
        else:
            row.update(included=True, reason="named trainer preset with a finite particle prior")
        if row["included"] and d["continuous_policy"] is not None:
            row["eligibility_note"] = (f"continuous_policy {d['continuous_policy']!r}, serve_average "
                                       f"{d['serve_average']}: expected BLOCKED by the tap pins (DV12) at run time; "
                                       "eligibility is observed, not assumed")
        rows.append(row)
        if row["included"]:
            cands.append(n)
    return dict(
        schema="competent-baseline-v3-candidates-v1", policy=POLICY_ID, created=CREATED, master=master,
        rule=("every named preset on master 0.18.1 with a finite served law, plus DEFAULT_RECIPE; recipes named "
              "explicitly (--recipe NAME) and executed exactly. Excluded: model-family presets (model != 'gan'), "
              "MoG priors (not a finite served law), exact duplicates of DEFAULT_RECIPE. DV12/averaged serving is "
              "decided by the tap pins at run time (BLOCKED), never by this list"),
        census_source="names parsed from master get_recipe's unknown-name error; fields from get_recipe(n).to_dict()",
        presets=len(names), candidates=cands, count=len(cands), census=rows)


def policy(master, cards):
    return dict(
        schema="competent-baseline-policy-v3", id=POLICY_ID, created=CREATED, supersedes=dict(
            file=_rel(O / "policy" / "policy-calibrated-v2.json"),
            sha256=_sha(O / "policy" / "policy-calibrated-v2.json"),
            note="v2 stays byte-for-byte; v3 is a new policy version (D5), never a regrade of v2 results"),
        owner_documents={_rel(p): _sha(p) for p in OWNER_DOCS},
        decisions="D1-D7 recommended options (design/OWNER-DECISIONS-v3-2026-12-15.md); rulings 1-3 "
                  "(design/OWNER-RULINGS-2026-12-15.md)",
        identities={c["id"]: dict(cohort=c["cohort"], role=c["role"]) for c in cards},
        gap_rule=dict(id=gap_v3.RULE_ID, digits=gap_v3.DIGITS, module=_rel(V3 / "lib" / "gap_v3.py"),
                      sha256=_sha(V3 / "lib" / "gap_v3.py"),
                      summary=("typed, canonical witness only (D2). Mass gates: m = (L+U)/2 placed on the declared "
                               "lattice, tau strictly between adjacent achievable values, an achievable m ties to the "
                               "stricter side. Scale gates: tau = sqrt(L*U) with L = max(witness, eps_g). Exceedance "
                               "zero = the canonical witness value. Continuous branch: L = oracle quantile at alpha/G "
                               "on the passing side, U = tightest declared defect's .10 quantile, zero = oracle "
                               "median; a gate without a defect keeps its original threshold"),
                      admission_exact=("(a) the closed-form oracle passes every gate, also at its stated error "
                                       "bound; (b) the witness passes the joint gate; (c) every declared defect fails "
                                       "its catching gate; (d) every structural defect fails its structural gate; "
                                       "L >= U for any (defect, gate) pair: not admitted"),
                      admission_continuous=("CP 95%: oracle joint pass LCB >= .95; each defect UCB <= .10; a "
                                            "straddling bound is INDETERMINATE (not admitted)")),
        ranking=dict(module=_rel(V3 / "lib" / "rank_v3.py"), sha256=_sha(V3 / "lib" / "rank_v3.py"),
                     exceedance="ln(x/tau)-type exceedance on the badness scale with the frozen zero point "
                                "(rank_v3.exceedance; 1e-9 ulp pin)",
                     competent=("exact sustained PASS on api-ring8-acquire-exact AND robust PASS on "
                                "api-gaussian1d-acquisition-v3"),
                     selection="competent -> undominated (endpoint dominance within cohort groups) -> smallest max "
                               "over gating identities of headline v1 -> DEFAULT_RECIPE -> name",
                     no_competent=("at least one eligible candidate and every eligible candidate's competence "
                                   "determined False (FAIL or DIVERGED on a gating identity): 'no competent native "
                                   "baseline on master 0.18.1 at seed 0'; INELIGIBLE candidates are listed, not "
                                   "counted; H1 is not run and stays untouched"),
                     undetermined=("no candidate competent and at least one eligible candidate undetermined "
                                   "(runtime-pin BLOCKED, ERROR, INCOMPLETE, TIMEOUT, INVALID, ...): UNDETERMINED "
                                   "(non-numerical); H1 stays untouched. SPEC-A 5.2 names only NO_COMPETENT; this "
                                   "erratum (fixer R3-1) adds UNDETERMINED"),
                     ineligible=OUTCOME_LABELS["INELIGIBLE"],
                     scope_note=("when some candidates are competent, selection is among them; undetermined "
                                 "candidates are listed in the board's scope line")),
        divergence_rule=("DIVERGED: non-finite served output at a protocol check with verified pins is a numerical "
                         "FAIL (competence determined False). In-update stop: when a recipe guard raises inside "
                         "update S+1, one pin-checked isolated read of the served law at S is taken; a non-finite "
                         "read is DIVERGED at S (stopped_by='step'), a finite read leaves the cell ERROR. An "
                         "infrastructure ERROR with finite output stays ERROR (undetermined). Declared before any "
                         "candidate run (BUILD-NOTES Amendment B-0 and its Fixer (B-0) subsection; the in-update "
                         "stop rule is an extension of SPEC-A awaiting owner ratification)"),
        protocol=dict(master=master, seed=common.SEED, device="cpu", threads=1, checks=common.CHECKS,
                      terminal=common.TERMINAL,
                      no_seed_search="one protocol seed (0); no seed-only experiments",
                      selection_runs="ring8 acquire, ring8 hold, gaussian1d-v3 for every candidate; H1 only for the "
                                     "frozen selection in step E"),
        h1=dict(no_independent_holdout_if="H1 card NOT ADMITTED (admission, edge margins or capacity control)",
                no_admitted_selection_identity_if="api-ring8-acquire-exact NOT ADMITTED"),
        outcome_labels=OUTCOME_LABELS,
    )


V2_FILES = ["P1-admission-v2/holdout-card-v2.json", "P1-admission-v2/DECLARATION-ADDENDUM-1.json",
            "P1-admission-v2/DECLARATION-ADDENDUM-1.sha256", "verify/vf5.md", "policy/policy-calibrated-v2.json",
            "P1-admission-v2/DECLARATION.json", "P1-admission-v2/gap-thresholds.json"]


def mix5_retirement():
    card = json.loads((O / "P1-admission-v2" / "holdout-card-v2.json").read_text())
    return dict(
        schema="competent-baseline-retirement-v1", created=CREATED, decision="D6",
        retired=dict(id=card.get("id"), base_case=card.get("base_case"), law_sha256=card.get("law_sha256"),
                     status_in_v2=card.get("status")),
        bound_files={p: _sha(O / p) for p in V2_FILES},
        reason=("contamination: the mix5 law and its admission were examined repeatedly in v2 (P1 admission at "
                "n=4000 and n=10000, Addendum-1 extension, VF5 re-measurement), so it can no longer serve as an "
                "untouched confirmation stage"),
        evidence=("verify/vf5.md: the mix5-gap admission was not reproduced (stray4@10sig UCB .1037 at n=10000 and "
                  ".1014 at n=30000 against the .10 bar; the P1 admission 'UCB .0973' was the favourable side of the "
                  "noise)"),
        effect=("additive record only: every v2 file listed above stays byte-for-byte and no v2 grade is rewritten. "
                "The mix5 law has no v3 role under any suffix; v3 uses api-line3-shapes-exact as its confirmation "
                "stage (D1)"),
        lineage=["B2 proposed api-mix5-aniso-unequal-cal256 (law sha256 94dc1110...)",
                 "P1-admission-v2: original gates not admitted; -gap identity admitted borderline "
                 "(holdout-card-v2.json, DECLARATION-ADDENDUM-1.json)",
                 "VF5: admission not reproduced on independent seeds",
                 "owner decision D6 (2026-12-15): retired"])


def manifest(files):
    return dict(schema="competent-baseline-v3-manifest-v1", policy=POLICY_ID, created=CREATED,
                files={_rel(p): _sha(p) for p in files},
                bound_code=code_hashes(),
                owner_documents={_rel(p): _sha(p) for p in OWNER_DOCS})


def _dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def build_all():
    master = master_block()
    from benchmarks.toy_audit import api_contract as contract
    cases = {cid: master_case(cid) for cid in set(common.MASTER_CASE.values())}
    del contract
    cards = [ring8_card(common.ID_R8A, master, cases), ring8_card(common.ID_R8H, master, cases),
             g1d_card(master, cases), h1_card(master)]
    for c in cards:
        gap_v3.check_card(c)
        state, _ = gap_v3.card_state(c)
        if state != "NOT_FROZEN":
            raise SystemExit(f"{c['id']}: step B card must be NOT_FROZEN, got {state}")
    out = {DECL / f"{c['id']}.json": c for c in cards}
    out[DECL / "candidates.json"] = candidates(master)
    out[DECL / "mix5-retirement.json"] = mix5_retirement()
    hk = out[DECL / f"{common.ID_H1}.json"]
    if hk["evaluator"]["kwargs"] != dict(law="line3_law.DECLARED", rows=common.ROWS):
        raise SystemExit("H1 evaluator kwargs differ from score_table's binding")
    out[POLICY] = policy(master, cards)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with the files on disk; write nothing")
    args = ap.parse_args(argv)
    out = build_all()
    texts = {p: _dump(v) for p, v in out.items()}
    if args.check:
        bad = [str(p) for p, t in texts.items() if not p.exists() or p.read_text() != t]
        man = DECL / "manifest.json"
        if man.exists():
            m = json.loads(man.read_text())
            bad += [k for k, v in m["files"].items() if _sha(O / k) != v]
            bad += [k for k, v in m["bound_code"].items() if _sha(O / k) != v]
        print(json.dumps(dict(check="ok" if not bad else "MISMATCH", mismatches=bad)))
        return 1 if bad else 0
    for p, t in texts.items():
        if p.exists() and p.read_text() != t:
            raise SystemExit(f"{p} exists with different bytes; declarations are frozen (D5 erratum rule)")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    POLICY.with_suffix(".sha256").write_text(f"{_sha(POLICY)}  {POLICY.name}\n")
    man = manifest(sorted(texts))
    (DECL / "manifest.json").write_text(_dump(man))
    (DECL / "manifest.sha256").write_text(f"{_sha(DECL / 'manifest.json')}  manifest.json\n")
    print(json.dumps(dict(written=[_rel(p) for p in sorted(texts)] + ["v3/declarations/step-B/manifest.json"],
                          manifest_sha256=_sha(DECL / "manifest.json"),
                          candidates=out[DECL / "candidates.json"]["count"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

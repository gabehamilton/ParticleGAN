# SPEC-B: competent-native-baseline policy v4 (the next selection)

Status: built and tested, **not frozen**. Nothing here has run on the candidate checkout. The selection and H1 have not
run either. FREEZE-PLAN.md lists the commands the main session runs after review.

Binding sources:
- placement/BRIEF.md, placement/design/DESIGN-BRIEF.md and placement/design/DECISION.md;
- placement/design/OWNER-DECISIONS-placement-2026-12-16.md (D1-D6);
- placement/design/BUILD-BRIEF.md, Track 2.

SPEC-A.md (policy v3, copied unchanged) still governs everything this file does not amend. That includes:
- the gap rule and admission (a)-(d) (lib/gap_v3.py, byte-identical to v3);
- exact sustained PASS over the last 5 of 24 checks, and the robust gaussian1d verdict;
- the served-law pins, the DIVERGED numerical FAIL and the B-1 INELIGIBLE rule;
- the rank order (lib/rank_v3.py, byte-identical).

Policy v3 results stay byte for byte as they are. Policy v4 is a new policy version, never a regrade of v3.

## 1. What changed vs v3, and why

| Area | v3 | v4 | Why |
|---|---|---|---|
| Execution checkout | `common.MASTER` hard-coded to W/wt-master-0181 | declared in the v4 policy and verified per process (section 2) | gap 1; the candidate is a capability branch, not master |
| Identities | ring8 acquire (gating), gaussian1d (gating), ring8 hold (non-gating), H1 | adds `api-line1d-proxy-exact`, **gating** (section 3) | owner D5: a scored pre-H1 check of the 1-D zero-sigma table path |
| Candidates | 38 master presets | the same 38 plus `t4_nash_v3_placement`, with labels (section 6) | owner D1 |
| Cells of the 38 | run | ring8 acquire, gaussian1d and hold are **carried** from v3, bound by sha and re-scored read only (section 4); the proxy runs for all 39 | no re-run of unchanged evidence (AGENTS.md) |
| Anchors | none | t4_nash_v3, minimal and unified_v20 on ring8 acquire and gaussian1d, re-run on the candidate checkout; any fingerprint mismatch makes the selection INVALID | carrying is valid only if the candidate checkout reproduces master |
| Card binding | not checked against the manifest | card bytes must equal the step-C manifest entry; otherwise INVALID | gap 2 |
| Receipt contract | seed and budget not checked | each receipt's case, seed, budget and check steps are checked against its card; otherwise INVALID | gap 3 |
| Digests | missing digests passed | required; missing or mismatched is INVALID | gap 4 |
| H1 lock | taken before the selection was read | taken only after a verified SELECTED record; the lock and the cell record the selection digest | gap 5 |
| Selection queue | exit 0 on NO_CELL | moves the failed attempt aside, logs it in a ledger, exits 2, and retries in a fresh directory | gap 6 |
| Competence | ring8 exact AND g1d robust | ring8 exact AND g1d robust AND proxy exact (lib/rank_v4.py) | D5 |
| Board | `leaderboard.md` (v3) | one current page (board_v4), with the v3 page copied byte for byte to `superseded/` | one current leaderboard per goal |

## 2. The execution checkout (gap 1)

The policy `O/policy/policy-calibrated-v4.json` is written by declarations/make_declarations.py at the freeze. Its
`checkouts.candidate` block holds:
- `worktree`;
- a 40-hex `commit`;
- `source_sha256`: one sha over the sorted `path sha` lines of every `*.py` under `particlegan/`, `benchmarks/toy_audit/`
  and `experiments/forge/`. This is the v3 run_h1 rule.

The path is fixed; there is no environment override (review fix). The policy has a root of trust: `lib/common.py`
uses it only if the bound step-B manifest (`declarations/step-B/manifest.json` + `manifest.sha256`) records the
policy's sha256 in `files` and its `build` block equals the policy's `checkouts.candidate` (worktree, commit,
source_sha256). Otherwise nothing is declared and `ensure_master_on_path()` raises with the reason. The tests configure
the fixture checkout with `common.configure` in `tests/conftest.py`; no policy file is involved.

`lib/common.py` reads the policy when it is imported. `ensure_master_on_path()` verifies once per process. All four
checks must pass, or the call raises CheckoutError:
1. `git rev-parse HEAD` equals the declared commit;
2. `git status --porcelain --untracked-files=normal` is empty;
3. the source digest equals the declared one;
4. `particlegan.__file__` resolves inside the worktree.

It also refuses in these cases:
- the checkout would be swapped after verification;
- no policy exists, which is the state before the freeze.

`common` and `lib.common` are one module instance, so one process has one checkout state.

Cells record `master_commit`, the first 9 characters of the declared commit. Carried cells keep `03ab6ad13`.

## 3. Proxy identity `api-line1d-proxy-exact` (D5)

**Host (task-owned).** `lib/proxy_host.py`. `proxy_host.HOST` equals the `host.architecture` block of the H1 card, and
the case resources equal its `host.case` block. make_declarations re-reads only that `host` block at the freeze and
asserts both equalities. The host is:
- master `SimpleMLPGenerator(4, 96, 3, 1)` and `SimpleMLPDiscriminator(1, 96, 3, fourier 3)`;
- `make_prior` with init_std .5, 256 rows and z_dim 4;
- the ring-branch initialization order and `GANTrainer(serial_backward)`;
- batch 128, 1200 updates, 24 checks, terminal 5, seed 0;
- the data streams seed and seed+101.

The served-law pins, the served-table read, the membership check and the exact run loop are h1_host's own functions.
Only the law and the scorer differ from H1.

**Law (`lib/proxy_law.py`, DECLARED).** `0.35 N(-1.50, 0.15^2) + 0.65 N(1.50, 0.45^2)`.
- Cell boundary at -0.60.
- 4-sd cores: [-2.10, -0.90] and [-0.30, 3.30].
- Allocation 90/166 rows.

It is a fair 1-D test because it is multimodal and asymmetric:
- unequal masses;
- a 3:1 width ratio;
- an empty gap and tails that must stay empty;
- a whole-law CDF to match.

Each of these is a failure a candidate can show on a 1-D table: mass imbalance, a dropped mode, strays, shifted,
collapsed or inflated modes, or a single Gaussian.

It differs from H1 in every parameter family. It was written without reading:
- `O/v3/lib/line3_law.py`;
- any H1 reference, witness or derivation.

The step-B card carries this argument in `fairness`.

**Metrics.** These are exact on the 256-row served table, with weights 1/256, through the sha-guarded
`proxy_law.score_table`. Every gate is `<=`.

| Gate | Definition | Lattice / eps_g |
|---|---|---|
| `cell_tv` | TV of the two cell masses against the allocation | multiples of 1/256 |
| `outside_mass` | mass outside both cores | multiples of 1/256 |
| `comp_w1_rel` | max over components k of the exact W1 between the cell-k atoms and N_k, divided by sd_k | eps_g = the witness's own value (D2) |
| `comp_log_sd` | max over components k of \|log(sd_hat_k / sd_k)\| | eps_g = the witness's own value (D2) |
| `mix_ks` | weighted KS against the allocation-weighted mixture CDF | eps_g = 1/512 |

**Witness and defects.**
- Witness: the midpoint quantiles of each component, component-major.
- Defects and the gates that catch them (catch map):

| Gate | Defects |
|---|---|
| cell_tv | `d_tv0.1`, `d_drop0` |
| outside_mass | `d_stray1_gap`, `d_stray1_far` |
| comp_w1_rel | `d_shift0_1sd`, `d_deltas` |
| comp_log_sd | `d_width0.75`, `d_width1.33` |
| mix_ks | `d_gauss_mm` |

**Thresholds** come from `gap_v3.derive_exact`, the same v3 gap rule and admission (a)-(d) that ring8 uses, on:
- the witness;
- every defect;
- the closed-form oracle `proxy_law.oracle_metrics`.

They are computed once, in step C, by admission/run_admission.py. **They have not been derived yet.**

**Controls (gating for admission).**
1. Semantic controls on the real witness after the thresholds freeze:
   - the witness passes;
   - a NaN row fails validity;
   - a wrong sha is refused;
   - the oracle dict is refused;
   - row order is invariant;
   - damage: moving the first k rows of component 0 to -4.0 flips the joint gate.
2. Attainability: `controls/capacity.py` fits the host G class to the witness. This is the declared 20000-step fit,
   with a fixed seed-0 latent table and a monotone assignment. It is an explicit diagnostic cohort, never a candidate
   cell.

If any control fails, the proxy is NOT_ADMITTED and the selection is BLOCKED ("no admitted gating proxy"). This is
never a candidate FAIL.

**Order.** No candidate preset runs on the proxy before the proxy card and the step-C manifest are frozen.
- `run/run_proxy.py` refuses a card that is unbound or not ADMITTED.
- Proxy cells record `host_class`. The scorer accepts only `proxy_host.ProxyFixture`.
- The plumbing tests use SYNTHETIC laws and a `SynProxy` subclass, whose cells the scorer refuses.

## 4. Carried cells and anchors

**Carried.** `declarations/step-B/carried.json` lists 114 cells: the 38 presets on each of R8A, G1D and R8H. For each
it records:
- its v3 dir;
- the `cell.json` sha;
- the json sha of its v3 record.

It also records the sha of `O/v3/selection/records.json`.

`score_cells.score_carried` re-scores every carried cell read only from O/v3, with the full v4 scorer:
- gap 2 card binding;
- gap 4 digests;
- gap 3 receipt contract;
- provenance with the source label `03ab6ad13` and the runner sha the card binds.

The re-score must equal the v3 record on status, verdict, v1, U, binding gate, terminal passes, eligibility, robust and
diverged step. A binding break or any difference makes that record INVALID. The summary is then PARTIAL_INVALID and
the selection is INVALID (`score_all` treats any carried status other than VALID as INVALID; review fix).

Carried cells are never executed. A v4 cell for a carried key is INVALID.

**Anchors.** `declarations/step-B/anchors.json` holds the v3 fingerprints of {R8A, G1D} x {t4_nash_v3, minimal,
unified_v20}. All six are COMPLETE in v3. A fingerprint has:
- status;
- every per-check table (ring8) or draws (g1d) sha256;
- the initial model digests;
- the batch sequence sha;
- the resolved recipe restricted to the v3 keys.

The anchors are re-run on the candidate checkout under `runs/_anchors/`. The run must also have recorded the declared
checkout label.

`score_cells.verify_anchors` runs first in `score_all`. If anchors are missing, empty or mismatched, the anchors
status is INVALID, nothing is scored and the selection is INVALID. Two things are recorded but not gating: the extra
recipe keys of the candidate checkout and `initial_state_sha256`.

**Freeze chain (review fix).** `common.freeze_chain` checks, after the freeze:
- the bound step-C manifest records `step_b_manifest_sha256` equal to the sha of the bound step-B manifest;
- every step-B `files` entry (policy, candidates, carried, anchors, card copies, step-B proxy card) still has its sha;
- every step-C `bound_code` entry (all v4 `lib/`, `run/`, `controls/` files, the admission, selection and declaration
  scripts) still has its sha, so the evaluator, scorer and runners cannot change after the thresholds are frozen.

`run_selection.preflight` refuses, `score_all` makes the selection INVALID (records `freeze_chain`), and
`run_h1.verify_selection` refuses when the chain is broken. `score_all` also requires candidates, carried and anchors to
sit beside that step-B manifest. `proxy_host.validate_card` (the proxy runner and host) refuses a card whose
`evaluator.file_sha256`, `host.module_sha256`, `host.runner_sha256` or `witness_code_sha256` does not match the file.

## 5. Scoring (gaps 2-4) and provenance

- **Gap 2 (`load_cards`).**
  - `declarations/manifest.json` must be bound by `manifest.sha256`, have schema `competent-baseline-v4-manifest-v1`,
    and be step C.
  - Each card's file sha must equal its entry.
  - An unbound card makes the identity's `card_state` INVALID, every one of its cells INVALID and the selection
    INVALID.
  - The runners refuse unbound cards (`common.require_bound_file`).
- **Gap 3 (`receipt_contract`).**
  - The receipt case id must equal the card's case (`host.master_case` or `host.case.id`).
  - Receipt seed and cell seed must be 0.
  - The receipt's `default_updates` and the cell's `default_steps` must equal the card's `default_steps`, and so must
    `updates` (COMPLETE).
  - The 24 post-update check steps must equal ceil(d i / 24).
- **Gap 4 (`required_digests`).**
  - A COMPLETE or DIVERGED cell needs a recorded, matching receipt sha and every evidence file of its cohort, recorded
    and matching:
    - atoms: `exact-tap.json` and `exact-tables.npz`;
    - continuous: `raw-draws.npz` and `raw-draws.json`.
  - A hold COMPLETE or PREREQ_FAIL cell also needs `hold-prerequisite.json`.
  - In any status:
    - every recorded sha must verify;
    - a present receipt must be recorded;
    - the receipt's artifact shas must match their files.
- **Provenance.**
  - `master_commit` must equal the expected source label: the declared checkout label for new cells, `03ab6ad13` for
    carried ones.
  - The runner sha must equal the card's `host.runner_sha256`. For H1 it must equal the step-C manifest's `bound_code`
    entry for `v4/run/run_h1.py`.
  - A proxy cell's `host_class` must be `proxy_host.ProxyFixture`.

All of these failures are INVALID, never FAIL.

## 6. Selection and labels

- `lib/rank_v4.py` is `rank_v3.select` with the gating tuple (R8A, G1D, proxy). Competence is determined in this
  order:
  1. any gating numerical FAIL or DIVERGED gives False;
  2. otherwise, ring8 acquire BLOCKED and INELIGIBLE gives INELIGIBLE;
  3. otherwise, any gating cell not COMPLETE gives None;
  4. otherwise, all PASS gives True.

  Ties then go by endpoint dominance, then the smallest max_t v1, then DEFAULT_RECIPE, then the name. Headlines name
  the declared candidate checkout.
- The field is the frozen candidate set (`declarations/step-B/candidates.json`, 39 names).
- The 38 v3 presets are verified unchanged on the candidate checkout:
  - the master 0.18.1 keys are equal to master's dict, which hashes to the v3 census sha;
  - every added key holds its Recipe default.
- `t4_nash_v3_placement` carries these labels on the board and in every claim:
  - `selection_contaminated: ring8 (15 configs), g1d (3 configs)`;
  - `optimizer_budget: base + 16 steps/update`;
  - `mechanism: placement_target_table (fit mode)`.
- Ring8 hold runs as declared for the new candidate and is shown as non-gating (D6).
- The selection record's json sha256 is `selection_digest`. records.json stores it and the board shows it.

## 7. H1 (gap 5)

`run/run_h1.py` checks, in order:
1. the v4 lock, then the v3 lock (H1 is run-once across policies);
2. the card is frozen and ADMITTED;
3. the recipe is named (a JSON recipe is refused);
4. the card is bound by the step-C manifest;
5. `verify_selection`:
   - records schema;
   - the freeze chain (`common.freeze_chain`);
   - bound step-C manifest sha equals `records.manifest.sha256`;
   - anchors and carried VALID;
   - `master_commit` is the declared checkout;
   - selection SELECTED for this recipe;
   - `selection_digest` matches;
   - `rank_v4.select` over the recorded frozen field reproduces it;
   - a fresh `score_all` re-score (CLI) gives the same digest;
6. the declared-law check, media and a fresh output dir;
7. then the lock, which records `inputs.selection` = {records sha, selection_json_sha256, manifest sha, selected}.

Only after that does construction start.

`score_all` keeps an H1 cell only if:
- the selection is SELECTED;
- the cell's candidate is the selected one;
- the cell's `inputs.selection` digest and manifest sha match.

Otherwise the cell is INELIGIBLE.

On PASS the wording is "competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration
provisional, optimizer budget unequal".

## 8. Selection queue (gap 6) and board

- `selection/run_selection.py` runs a preflight first:
  - verified checkout;
  - bound step-C manifest;
  - bound cards;
  - frozen candidate set BOUND;
  - carried and anchors bound.
- Jobs, in order:
  1. 6 anchors;
  2. 39 proxy cells;
  3. the 3 new cells of `t4_nash_v3_placement` (R8A, G1D, R8H).
- It runs at most 4 workers, one thread each.
- An existing `cell.json` is skipped.
- A leftover directory without `cell.json` is moved aside before the job starts.
- A NO_CELL attempt is moved to `runs/_failed/<identity>/<recipe>/attempt-<k>` and logged in
  `logs/selection-attempts.jsonl`, and the process exits 2.
- `lib/board_v4.py` writes the single current page (md + json). It has:
  - the proxy column;
  - the source column (carried 03ab6ad13, or the checkout it ran on);
  - the candidate labels;
  - the anchors, carried, manifest and selection-digest lines.

  It copies a current v3 page byte for byte to `superseded/leaderboard-v3.{md,json}` once, and refuses to overwrite a
  different copy.

## 9. Tests

Run `tests/pt.sh -m "not slow"` from O/v4. It uses the bit-exact v3 environment, and `tests/conftest.py` configures
the fixture checkout W/wt-master-0181 @ 03ab6ad13 directly (`common.configure`).

- `tests/test_v4.py` covers:
  - checkout verification, including a fresh-process refusal;
  - each of gaps 1-6;
  - provenance;
  - carried re-scoring and anchor fingerprints on the real v3 cells (read only);
  - the proxy law, guard, admission dry run, attainability and runner plumbing on SYNTHETIC laws;
  - rank_v4, the declarations and board_v4.
- `tests/test_board_v3.py` is ported to the v4 contract. Every synthetic cell carries its case, seed, runner and label,
  the cards are bound, anchors and carried are VALID, and a proxy cell is added.
- The v3 tests run unchanged against the byte-identical modules.

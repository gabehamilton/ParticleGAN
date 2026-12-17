# Placement r3 build, 2026-12-17

- **Branch:** `gabehamilton/placement-r3` in `work/wt-placement-r3`, created from `db0d8cd53` (the v5 candidate checkout).
  Not pushed.
- **Commits:**
  - `581bff7d0`: the preset and the docs.
  - `847a3b9db` (head): the tests.
- **Owner decision 2026-12-17:** r3 is dev arm BA as a declared preset.

## What changed

- **Preset** (`particlegan/recipes.py:3868-3875`):

  ```python
  presets["t4_nash_v3_placement_r3"] = {**presets["t4_nash_v3_placement"], "lr_floor": 0.01, "network_lr_floor": 0.01}
  ```

  - The preset comment declares the delta against `t4_nash_v3_placement`. The parent's floors are 1.0, inherited from
    `t4_nash_v3`. Under r3, the base G, D and prior lrs follow the cosine from `lr_anneal_start` .6 down to 1%.
  - The comment records the provenance: dev arm BA, proxy only, selection-contaminated, no qualification of its own.
  - It also says this is **not a placement revision**. The placement mechanism, the revision-r2 code and the fit
    schedule are the parent's. There is no hold and no radial centring.
  - No other code changed.
- **Schedule** (unchanged library code):
  - The schedule comes from `learning_rate_scales` (`recipes.py:4230`), which calls `learning_rate_scale`
    (`recipes.py:4174`). `UpdatePolicy.begin_step` applies it at `policy.py:672`.
  - `t4_nash_v3` has `network_lr_horizon_cap=None`, so G, D and the prior all anneal over the full `total_steps` and
    share one multiplier.
  - The last full-lr completed update is 720 on a 1200-update horizon and 600 on a 1000-update horizon. The multiplier
    reaches .01 exactly at `total_steps`.
- **Docs:**
  - The preset row is at `docs/api.md:1397`.
  - The declared delta and provenance paragraph is at `docs/api.md:1470-1480`, next to `t4_nash_v3_placement_v2`.
- **Test support:**
  - `tests/placement_support.py:54` adds `PRESET_R3`.
  - `tests/test_placement_preset.py:66`: the flag-off name set is now 0.18.1 + {parent, v2, r3}.
  - No Recipe fields were added, so no schema or field-count invariant moved (unlike `f335fbdd7`).

## New tests: `tests/test_placement_r3.py` (16 cases, CPU, seed 0)

| line | test | what it shows |
|---|---|---|
| 46 | `test_r3_is_the_parent_plus_the_two_floors_only` | `to_dict` differs from the parent in exactly `{name, lr_floor, network_lr_floor}`. Placement fields are the parent's (hold 0, centring off) |
| 59 | `test_r3_delta_holds_under_the_frozen_v4_task_options` | The same delta holds under the g1d and ring8 options of `fixtures/placement/v4_resolved_recipes.json`. The parent still matches its frozen v4 hashes |
| 69 | `test_parent_v2_and_every_other_preset_are_unchanged` | 48 accepted names. The other 47 packets hash to their value at `db0d8cd53` (`25f81628…`), and the parent and v2 match their pinned per-packet hashes |
| 78 | `test_recipe_validation_accepts_r3` | `get_recipe`, the `from_dict` round trip (default and v4 task options) and the `GANTrainer` build are accepted. An invalid floor is refused |
| 89 | `test_base_lr_multiplier_…` ×4 | Uses `learning_rate_scales`. The multiplier is exactly (1.0, 1.0) through 720/1200, 600/1000, 4200/7000 and 9/16, then strictly decreasing and < 1, and exactly (.01, .01) at `total_steps`. The parent is 1.0 throughout, and `placement_lr_scale` equals the parent's |
| 122 | `test_training_equals_the_parent_through_the_peak_lr_prefix_then_diverges` ×3 (particle2d, mog1d, line1d) | 16 updates, run in lockstep with the parent. Every applied base group lr (G, D, prior) is `initial * learning_rate_scale(k, 16, .6, .01)`, and the fit lr is the parent's. The state is byte-identical after updates 0-9 and differs from update 10, the first annealed update. Results are equal over 0-9 and differ later |
| 140 | `test_r3_with_parent_floors_reproduces_the_parent_bit_for_bit` | Semantic control: with the floors set back to 1.0, the per-update state, results and lrs are the parent's |
| 176 | `test_r3_exact_continuation_in_a_fresh_process_across_the_anneal_start` ×3 | The preset's own 16 fit steps. Saves at splits 0, 5, 9, 10, 11 and 15 restore in a fresh process, and the final state and results digests are exact |
| 191 | `test_checkpoint_recipe_check_binds_the_floors` | An r3 checkpoint is refused by an r3 trainer with different floors and by the parent |

## Test runs (logs in `build/logs/`)

| run | files | result |
|---|---|---|
| r3 only (`r3-tests-2.log`) | `tests/test_placement_r3.py` | **16 passed** |
| all placement (`placement-all.log`) | `test_placement.py`, `test_placement_contracts.py`, `test_placement_preset.py`, `test_placement_v2.py`, `test_placement_r3.py` | **106 passed, 0 skipped** |
| schema/registry (`schema-suites.log`, list in `schema-suites.txt`) | the 21 files `f335fbdd7` touched, plus `test_recipe_defaults`, `test_recipe_entrypoint`, `test_bispf_public_default`, `test_bcap_default_baseline` and `test_docs_links` | **494 passed, 5 failed, 8 deselected (cuda)** |

- The placement run includes the digest-pinned flag-off, flag-on and flag-on-v2 fixture tests. They ran on the recorded
  runtime and passed, so the parent and v2 numerics are unchanged.
- The 5 schema-suite failures are the known macOS environment failures in `test_forge_configuration_search`: "cannot
  determine physical host memory from /proc/meminfo". They were not fixed. `test_forge_studies` was not in this run,
  so its 4 known failures were not exercised.
- The first r3 run (`r3-tests-1.log`) had 1 failure, in the floors-1.0 control. The test helper did not seed the
  global CPU RNG, which the trainer state carries. It now calls `torch.manual_seed(0)`, as `placement_support.run`
  does. Library code was not changed.

## Not done (by design)

- No training cells, no ledger appends, no Forge idea config.
- Nothing was written under O/v3, O/v4, O/v5, O/policy or O/placement/v2.
- The barrier paths (O/v6, O/placement/preh2, H1 card and law files, O/placement/preh1) were not read.

## Fixes (review 2026-12-17, before any dev cell ran)

The findings come from `review/REVIEW-correctness.md` and `review/REVIEW-compliance.md`. No real dev cell had run.
Only the synthetic smoke outputs under `dev/smoke/` existed, so ARMS, PREDICTIONS and PREREG were regenerated. The
text above is kept as written. Its corrections are listed here.

- **New head:** `53e0c1b9da5be9492a6ffcd196ba928df1b8837c` (`53e0c1b9d`). It is a docs-only commit on top of
  `847a3b9db`. Not pushed, and the tree is clean.
- **Shas (old -> new):**
  - `ARMS.json`: `7326a43e38964d83381e7da7b53111374b93b649c693b5980c5cc4f295e676ef` ->
    `545f46605992f2a6e9e7f0d3d3345ed440d44f133b21786ac01e607d0c4c086b`.
  - `PREDICTIONS.json`: `550170918e41aeb375737e2056c6d0437263ede361738af470b9c1387db65560` ->
    `ad17d9337549af99b3729b373150cdff1a5dace032de5e99d6aa472544cb0364`.
  - `PREREG.sha256` file: `5c1d93305b4e6ffcd607b58bc5f3fab473e7539e683a4b4fc7a521f5e37738fa` ->
    `0f4cd4bf5ddcce72cf60786ac283c95605e95c21f5ac5c1f3defefeee09b4816`.
  - PREREG now has 13 lines: ARMS, PREDICTIONS, the 9 `run/*.py`, plus the new `v4-PY.txt` and
    `../../understand/dev-proto/dev_cell.py` lines. `shasum -c` passes on all 13.
  - Changed `run/` files: `devlib.py`, `preh1_child.py`, `proxy_child.py`, `score_child.py`, `score_dev.py` and
    `vec_child.py`. The three `dev_*_cell.py` launchers are unchanged.
- **Verification (logs in `build/logs/`):**
  - `fixes-tests.log`: `tests/test_placement_r3.py` and `tests/test_docs_links.py` at `53e0c1b9d`, **29 passed**.
  - `fixes-guard.log` (`dev/smoke/guard/guard-tests.json`): **49/49 passed**, up from 18.
  - `dev/smoke/s4/pipeline.log`: the full smoke on the new freeze, with K0 PASS and K1 PASS. The overall result is
    INCOMPLETE (100-update prefixes).
    - The pre-H1 fault and retry case passes (`dev/smoke/s4/retry-check.json`).
    - The v5 ledger is still at 4 lines, sha `d5771982…`.
  - The 9 known macOS `/proc/meminfo` failures (4 in `test_forge_studies`, 5 in `test_forge_configuration_search`) were
    not re-run. Nothing in those suites changed.

### Dispositions

1. **major, pre-H1 retry ledger check (`dl0`/`dl1`): applied.**
   - Ledger lines now carry the launcher's `attempt` (`--attempt` is passed to the child). Untagged lines count as
     attempt 1.
   - `devlib.ledger_check` requires these conditions:
     - no line for this attempt before the run;
     - after the run, exactly 1 line for a pre-H1 run outcome, 0 or 1 for a pre-H1 ERROR/TIMEOUT/BLOCKED/INVALID, and 0
       for the other tasks;
     - no other line for the same out path.
   - DIAGNOSTIC records this as `dev_ledger.ok`. The K item checks it.
   - v5 `cell_provenance` matches the exact entry, so the second line for the same out path is valid. The smoke
     confirms it (`provenance_valid`).
   - INVALID-RUNS.json was not written for this change. No run was INVALID, and the file logs invalid runs. The
     launcher now creates it on the first `--rerun-invalid`. The pre-round re-freeze is recorded here instead.
2. **major, scorer status handling: applied.**
   - `score_dev.nonnumeric_item` and `status_of` now report three cases separately:
     - TIMEOUT, BLOCKED, and an ERROR after its retry are `nonnumeric` and keep their own status;
     - a first ERROR or TIMEOUT is `pending`;
     - a launcher INVALID is a failed control.
   - New `decide()` returns:
     - FAIL if any gating verdict is FAIL on a cell whose own and global K0 controls pass;
     - else INVALID for a failed control;
     - else INCOMPLETE while a cell is absent or pending;
     - else the non-numeric status;
     - else PASS.
   - A FAIL masked by its own controls shows as INVALID in `valid_gating_verdicts`, and labels use those verdicts.
   - Synthetic tests cover each branch, including a ring8 FAIL next to a g1d TIMEOUT, which now gives FAIL.
3. **minor, smoke never reaches update 722 or check 750: applied.**
   - `guard_tests.offline_replay` runs v2-dev BA against C0 through `prefix_item`. Result: 15 checks equal through 700,
     first different at 750, 721 records equal, first different at 722.
   - It runs `lr_validity` on BA: 1200 updates, `max_rel_dev` 0.0.
   - Damaged-reference controls:
     - C0 fails the r3 lr rule, first bad at 722;
     - C0 against itself fails the first-diff spec;
     - BA against itself reproduces 25 checks and 1200 records.
   - The real divergence evidence is still the table hashes.
   - Found while doing this: v2-dev telemetry headers record `lr_floor`/`network_lr_floor` only inside `recipe`. The test
     reads them from there. r3 headers have them at the top level, as the s3 and s4 smokes show.
4. **minor, step-2 gate trusts K0.json: applied.**
   - The gate now also requires `K0.synthetic` to match the label (False for dev) and `K0.arms_sha256` to equal the
     current `ARMS.json` sha.
   - K0 and K1 now also carry `arms_sha256`, `predictions_sha256` and per-cell `diagnostic_sha256`.
   - Two guard tests cover the gate.
5. **minor, docs off by one: applied** in `docs/api.md` (commit `53e0c1b9d`).
   - New wording: "exactly 1.0 for the first 721 updates of a 1200-update horizon (601 of 1000), i.e. `k <= 720`
     (600) ... update 722 (602) is the first annealed one".
   - Correction to the Schedule bullet above: the multiplier is 1.0 for completed-update count k <= 720 (600). That is
     721 (601) updates, and update 722 (602) is the first annealed one.
   - ARMS `anneal.rule` now says the same.
6. **major, INVALID/TIMEOUT cells cannot be rerun: applied.**
   - `--rerun-invalid "FIX"` accepts only these cases:
     - an INVALID cell, either by launcher status or by a K0/K1 failed control bound to that exact `DIAGNOSTIC.json`
       sha;
     - a PREREG change in `run/` lines only, with ARMS and PREDICTIONS unchanged.
   - It moves the cell to `archive/<cell>__attempt<n>-<status>` and never deletes it. It appends the previous
     status/stage/exit, the source, the fix and the PREREG lines before and after to `<root>/INVALID-RUNS.json`.
   - Decision: TIMEOUT is retryable once, like ERROR (`RETRYABLE`). The limits are 30-60x the observed runtimes and a
     TIMEOUT carries no numerical outcome.
   - `--retry` now checks that the inputs are identical: recipe, overrides, steps, label, ARMS/PREDICTIONS shas and
     PREREG lines.
   - RUN.md and ARMS `rules` document both paths.
7. **major, pre-H1 retry ends INVALID; early errors mislabelled: applied** (see 1).
   - An ERROR before the ledger append is now ERROR, not INVALID.
   - Smoke-only `--inject-fault before_ledger|after_ledger` (refused for dev and for non-pre-H1 cells) and
     `smoke/retry_check.py` are wired into `pipeline.zsh`.
   - In s4, both faults gave ERROR at stage `run` with a consistent ledger. Both retries gave attempt 2 INCOMPLETE with
     their own tagged line and VALID provenance.
8. **major, barrier hygiene: applied.**
   - Children and the scoring child run with `PYTHONWARNINGS=ignore` (`devlib.CHILD_ENV`) and call
     `devlib.quiet_warnings()` first. It overrides `formatwarning`/`showwarning` so a warning prints only its category,
     even after a `simplefilter("always")` or `logging.captureWarnings`. A guard test plants a marker in a warning
     source line and checks it never appears.
   - RUN.md now says:
     - nobody (orchestrator included) opens `logs/private/*` or `*.events.log`;
     - H1 modules are imported for execution only;
     - poll only the public logs.
   - ARMS `rules.barrier_h1` explains why the H1 files cannot be in the in-process read barrier: the frozen hosts import
     them.
9. **minor, unpinned executed code and runtime: applied in part.**
   - `dev-proto/dev_cell.py` is pinned by a PREREG line. Every launcher checks it, `vec_child` checks it again (exit 2)
     and records it in `child-modules.json`.
   - `v4-PY.txt` is copied into `dev/` and frozen. RUN.md and `pipeline.zsh` use the copy.
   - numpy/scipy versions are recorded: scipy is added to the telemetry header, and the K0/K1 `runtime` item lists them
     next to BA's. Torch and threads are gated.
   - Declined:
     - Pinning `dev_score.py`: r3 never executes it. Scoring is v5 `score_cells` via `score_child`. ARMS
       `executed_code.not_executed` says so.
     - Pinning numpy/scipy versions: that would change the runtime recipe relative to the unpinned v4 recipe that
       produced BA. The drift stays visible instead.
10. **minor, tuning- and optimizer-budget labels: applied.**
    - ARMS `labels` and the SUMMARY.md "Interpretation limits" section state two things:
      - R3 is BA, selected on the proxy among at least 6 v2-dev arms;
      - R3 keeps the update budget but changes the lr schedule, so its gates cannot be compared with or fill matched
        cells of qualified constant-base-lr `t4_nash_v3`-family evidence.
11. **minor, `eligible` and DW naming: applied.**
    - `eligible` is replaced by `role` (`candidate` or `control`), defined in ARMS `roles`.
    - DW has `control_only: true`. DIAGNOSTIC and SUMMARY carry `control_only` and `recipe_label`
      (`t4_nash_v3_placement_r3 + placement_sliced_step=0.0 (DW control only)`), and the SUMMARY.md row shows it.
12. **minor, untested scoring branches and implicit seed: applied.**
    - 14 synthetic guard tests run `decide`, `status_of`, `evaluate_predictions` (CONFIRMED, FALSIFIED, NEITHER,
      UNMEASURED), `labels` (`all_pass`, `ring8_fail`, `preh1_fail_offset`/`other`) and `damaged_target_item`.
    - `common_items` gains `seed_ok` (ARMS, cell.json and DIAGNOSTIC seed == 0) and `runtime_ok`.
13. **minor, no outcome for runtime drift: applied.**
    - PREDICTIONS `stop_rule`, ARMS `rules.runtime_drift` and RUN.md now say: an irreducible exact-control mismatch
      (R3 != BA from numerical or runtime drift) is reported as INVALID (runtime) and the round stops. No tolerance is
      introduced and nothing is rerun to chase it.

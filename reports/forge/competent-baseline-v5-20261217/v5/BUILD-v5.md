# BUILD-v5: step A of policy v5 (`competent_baseline_v5`)

Status: built and tested on synthetic fixtures and read-only archived cells; review findings fixed (section "Review
fixes" at the end). **Not frozen, not run.** No policy, no
`declarations/step-B`, no `declarations/manifest.json`, no ledger, no `runs/`, no `confirmation/`. No anchor, candidate
cell, pre-H1 cell or H1 run was executed. Spec: `SPEC-v5.md` (amendments marked **[A]**). Commands: `RUN-v5.md`.

- C4 = `38ce16c398dbad0b1f88e8718cdf923e853f45ae`: wt-candidate-v4, pre-H1 admission and v4 cells.
- C5 = `db0d8cd532ef845076cd5a343724a823ad703f6a`: wt-candidate-v5, the v5 execution checkout. It was read only and
  `git status` stayed empty in both worktrees.

## Files (O-relative under `v5/`; sha256 prefix, lines)

| File | Kind | sha | Lines |
|---|---|---|---|
| `lib/score_cells.py` | changed from v4 | `44b85b93952d` | 2133 |
| `lib/rank_v5.py` | new | `358cddf813aa` | 78 |
| `lib/board_v5.py` | from board_v4; **not bound** (I4) | `f6c7b375d0f8` | 333 |
| `selection/run_selection.py` | changed from v4 | `5600a08d3ccb` | 300 |
| `declarations/make_declarations.py` | changed from v4 | `ec9ed7e76c8f` | 779 |
| `run/run_h1.py` | changed from v4 (the scope test allows these hunks) | `e306b65c6cc0` | 508 |
| `run/run_proxy_v5.py` | new (D1 wrapper and run_h1 shim) | `8a5497493b1b` | 128 |
| `py-v5.txt` | new (`py.txt` with wt-candidate-v4 → wt-candidate-v5) | `0450621b6665` | 1 |
| `itests/{conftest.py,pt.sh,v5world.py,test_v5.py,test_board_v5.py}` | new; verification only, unbound | — | 75/8/105/1077/87 |
| `SPEC-v5.md`, `FREEZE-PLAN-v5.md` | amended (**[A]**) | — | — |
| `BUILD-v5.md`, `RUN-v5.md` | new | — | — |

Several files are byte copies of v4 and equal its step-C `bound_code` (tested):
- `lib/{tap,rank_v3,proxy_law,proxy_host,board_v3}.py`;
- `run/{run_exact_vector,run_g1d_v3,run_proxy}.py`.

The stage-P bound files were not touched; `declare_preh1 --check` and `receipt_preh1 --verify` still pass.

## Tests (exact counts, this build)

| Suite | Command | Result |
|---|---|---|
| v5 itests | `itests/pt.sh -q` (log `logs/itests-review.log`; at build `logs/itests-all.log`: 94 passed, 2 skipped) | **112 passed, 3 skipped** (115 collected; 15 `slow`, 3 `frozen` skipped until step C) |
| stage-P | `tests/pt.sh -m "not slow" -q` (`logs/pytest-v5-notslow-review.log`) | **54 passed, 1 deselected** (no regression) |
| H1 parity | `h1tests/pt.sh -q` (`logs/pytest-h1-review.log`) | **217 passed**; `v5/confirmation exists: False` |
| pre-H1 card | `${=PYC} preh1/declare_preh1.py --checkout $W/wt-candidate-v4 --commit $C4 --check` | `{"check": "ok", "mismatches": []}` |
| receipt | `${=PYC} preh1/receipt_preh1.py --verify` | `{"verify": "ok", "failures": []}` |

itests by file: `test_v5.py` has 108 tests and `test_board_v5.py` has 7 (after the review fixes). A session fixture snapshots the shas of
`O/v3`, `O/v4`, `O/policy`, `O/superseded`, `v5/preh1`, `O/leaderboard.*` and the ledger, and checks that
`v5/confirmation` is absent. At teardown it asserts that all of these are unchanged and that both worktrees' `git status` is empty.
The run leaves no `__pycache__`, `.pytest_cache` or `itests/_tmp`.

Semantic controls (the test names say what each does):
- Recipe exactness: a `placement_lr_hold: 0.0` cell is INVALID, as are a missing or extra recipe key and an undeclared cell.
- Stream and initial digest damage gives INVALID. So does a prefix check that differs or is missing.
- PRE: the 4 cells must agree on their initial digests and batch sequence.
- Field refusals: 9 cases.
- Fingerprint comparisons: 9 cases. `verify_anchors` returns INVALID for a C5 commit, an altered check sha or unbound bytes.
- A carried tamper gives PARTIAL_INVALID.
- On copies of a PX cell, each of these is INVALID and never FAIL:
  - a different `manifest_sha256`;
  - a wrong commit or label;
  - one flipped byte in the npz;
  - a requested name that differs from the recorded one.
- PX damage flips the joint gate to FAIL, and a wrong sha is refused.
- PRE is dispatched only to the pre-H1 scorer. A `SynPreH1` host is INVALID, and so is another checkout or runner.
- Ledger and attempt reconciliation, with a real `run_job` crash and leftover.
- Queue phases and gates.
- Step C refuses when `bound_code` changed.
- Synthetic worlds: NO_COMPETENT, UNDETERMINED and SELECTED.
- The H1 gate: `verify_selection` is the v5 one. It refuses another recipe, a re-score mismatch, a pre-H1 chain failure,
  changed labels and C4 records. Changing a label changes the digest.
- The 3 H1 lock paths each refuse before any write.
- The shim is verbatim v4.
- `rederive` is law-parametric.
- Fresh processes: the import order, the `run_h1` import writes nothing, and a dry import under each prefix.
- Board: labels, the Execution line, refusals on dropped labels and absolute paths, and a supersede-once copy.

## Critique resolution

| # | Resolution |
|---|---|
| I1 | Anchors run first and there is no `all` phase. `preh1-v2`/`preh1-refs` gate on `verify_anchors` VALID plus the full carried re-score VALID (`anchors_carried_gate`), plus the ledger/order gate. The change from 8 to 9 anchors is disclosed (SPEC §6, §7). |
| I2 | Step B freezes `expected_resolved_recipes` from the parent v4 receipts plus DELTA. A new cell must match exactly. Hold-0.0 damage is tested. |
| I3 | `ALLOWED_DELTA` is checked on `source_delta(C4..C5)` and recorded. The `prefix_control` (engage step from the real `placement_lr_scale`) covers G1D, PX and PRE. The 4 PRE cells must agree on initial digests. The board's Execution line and the H1 cell `v5_scope` state that card master blocks are 38ce16c39 while execution ran on db0d8cd53. The board also gives the engage step per identity. |
| I4 | `board_v5.py` is excluded from `bound_code` (`UNBOUND_CODE`) and rehearsed by `test_board_v5.py`. A rehearsal of the ledger and paths is in `test_run_job_attempts_reconcile_with_the_ledger`. |
| I5 | `step_c_checks` requires the re-hashed `bound_code` to equal step B's (tested). |
| I6 | `candidate_block` configures and verifies C5 before any import that pins a checkout. Otherwise it refuses with "cannot be replaced" (both orders tested in fresh processes). |
| I7 | The ledger reconciles on resolved `out`. `moved_leftover` records `out`. The `reconcile_ledger` filter is fixed (it never matched `run_job` attempts). `relativize`/`absolute_paths` scan any leading-`/` or `~/` token. |
| I8 | `run_proxy_v5` pre-seeds `sys.modules["run_h1"]` with the verbatim v4 functions. The PX scorer ignores `runner.common_sha256` and reads `source_sha256` (tested). Importing `run_h1` writes nothing (tested). |
| I9 | "The verdict is not read before the remaining phases run" is removed. Runners print verdicts and no phase reads them. |
| I10 | FREEZE-PLAN step 0 has a `PYV` dry import (versions) and a check that the worktrees are clean. The step-B manifest records `environment` and `source_delta`. Tests run from `v5/` with `-B`, `PYTHONDONTWRITEBYTECODE` and no cache provider. |
| I11 | The phase set is stated. PRE NOT_RUN gives `None` competence (UNDETERMINED for v2) and False when PX FAILs. The `superseded/leaderboard-v3.*` precedent is cited. itests are verification only. |

Spec defects fixed:
- (a) The v4 dicts are read in a PYC subprocess.
- (b) The expected recipes come from the receipts plus DELTA.
- (c) Step 0 checks "untouched" on `declarations/step-B` and `manifest.json`, because `declarations/` holds the script.
- (d) `run_h1` rebinds `verify_selection` with one `# v5` line.
- (e) PRE agreement.
- (h) The ledger threshold is the step-C `frozen_utc`.
- `rederive` now returns a problem instead of raising when references cannot be rebuilt on the given law.

## Deviations and declined items

- **SPEC §13.8 as drafted is replaced.** The draft required "both import orders succeed". Once the checkout is
  verified, it cannot be replaced, so the built semantics are: candidate-first configures C5, and preh1-first refuses.
  This is safer, and refusal is the tested outcome.
- **PRE damage control is not duplicated.** It stays the stage-P `test_damage_control_flips_on_syn`, which uses a
  synthetic law. The task forbids the real pre-H1 law in a v5 scoring test. PX damage is new in the itests.
- **SPEC §13.7 "links resolve" is deferred** to FREEZE-PLAN step 7. `RESULT-v5.md` does not exist before the run. The
  board's no-absolute-path refusal is tested.
- **The frozen tests are skipped** until step C. They are `test_frozen_declarations`,
  `test_frozen_preflight_wires_the_gates` (review cor-C3) and `test_frozen_full_carried_rescore` (slow, about 7 min).
- The fresh `run_h1` no-side-effect snapshot covers every file under `v5/` except `itests/`, `logs/itests-*` and the
  top-level operator `*.md` (a concurrent doc edit made it flaky once); it reports the changed paths on failure.
- No critique issue was declined.

## Review fixes (2026-12-17; REVIEW-v5-correctness.md, REVIEW-v5-compliance.md)

Both reviews numbered their findings from C1, so the table names the review (cor = correctness, com = compliance).
Every finding is fixed except com-C8 (accepted trade-off) and com-C10 (an orchestrator acknowledgement); no finding
was declined without a reason. Stage-P bound files are unchanged. Amended SPEC/FREEZE-PLAN/RUN text is marked
**[R]**. **`make_declarations.py` changed after the correctness review: re-review it before step B** (cor-C1).

| Finding | Severity | Resolution | Evidence (itests unless stated) |
|---|---|---|---|
| cor-C1: the step-B PRE host-resolution cross-check omitted `num_particles`, `z_dim`, `batch_size`, so step B refused for all 4 recipes | blocking | **Fixed.** `make_declarations.preh1_host_recipe(name)` resolves through the real host, `preh1_host.build_preh1(recipe_name=name, construction_only=True).recipe`, the same code `run_preh1` uses. `lib/preh1_host.py` is stage-P bound, so no helper could be added there, and calling the host is stricter than sharing one. Construction builds G, D and the prior in memory only; it samples, trains and writes nothing. The exact comparison is `preh1_resolution_problems(expected, resolve, json_value)`, called by `build_all`. | `test_preh1_host_resolution_on_the_real_v4_receipts`: the 4 real receipts are equal, and a hold-0.0 expectation is caught. `test_preh1_host_resolution_refuses_without_a_host_resource` ×4: dropping each resource, and the pre-fix resolution, flags all 4. `test_build_all_in_memory` (slow): `build_all` runs end to end in memory and writes nothing; the pre-fix resolver refuses. A full dry run of `build_all` under PYV with the real `check_v2` and re-derivation (log in /tmp) gave `ok`, 156 s, 40 / 156 / 9, rederivation `equal`, check_v2 `ok`, 12 owner documents, nothing written. |
| cor-C2: `carried_compare` and the 4 fatal statuses in `score_all` were untested | major | **Fixed (tests).** `v5world.build` now takes the anchors, carried and pre-H1 chain statuses and the ledger lines. | `test_world_fatal_status_makes_the_selection_invalid` ×5 (anchors INVALID, carried PARTIAL_INVALID, carried INVALID, pre-H1 chain INVALID, an unmatched v2 ledger line); the same world is SELECTED without them. `test_carried_compare_flags_a_changed_rescore`: with bindings intact, each of the 9 `CARRIED_COMPARE` fields gives PARTIAL_INVALID naming that field. |
| cor-C3: PX `host_class`, the gate calls in `preflight`, the cells precondition and the retry limit were untested or unenforced | minor | **Fixed.** A PX `host_class` damage case. `preflight` wiring is tested now with stubs, and again after step C. The cells precondition and the retry limit are com-C5 and com-C6. | `test_px_cell_controls_on_a_copy[host_class]` (INVALID, reason names `host_class`). `test_preflight_wires_the_phase_gates` ×4. `test_frozen_preflight_wires_the_gates` (frozen). |
| cor-C4: FREEZE-PLAN said 93 itests (the suite had 94) and said step B takes "under 2 min" | minor | **Fixed.** The counts in FREEZE-PLAN, RUN and BUILD are the new totals. Step B and its `--check` now run in the background (about 3-4 min; the dry run took 156 s), polled with `tail -n 20`. | FREEZE-PLAN step 0/1, RUN step 0/1. |
| cor-C5: `_ABS` missed a path after a backtick, `\|`, `;` or `{` | nit | **Fixed.** The prefix is now `(^\|[^A-Za-z0-9_.~/+-])`, the step-7 grep's class with `/` and `+` also excluded so that URLs (`//host`) and `+/-` are not paths. A token ends at a quote, backtick, `\|`, `;`, `{` or `}`. The old detector missed the backticked absolute path that the current v4 page (`leaderboard.md`) carries; the new one finds it, with no new false positive on the v3/v4 records or the v4 page. | `test_relativize_and_absolute_paths`: 5 new positives and 5 negatives. |
| com-C1: stray 0-byte `v5/=3.8,` | minor | **Fixed already.** The correctness reviewer created it with an unquoted `eval` and deleted it. Verified absent. It was outside every bound directory. | `ls v5` |
| com-C2: RUN-v5 never re-verified v3/v4/policy against `SHA-v3-v4-policy.txt` | minor | **Fixed.** The `shasum -a 256 -c … \| grep -vc ': OK$'` check (expect `0`) is in step 0 and step 7 of both RUN and FREEZE-PLAN. | Run now: `0` (2192 OK). |
| com-C3: `owner_documents` were not re-verified, and a missing one was dropped silently | minor | **Fixed.** `owner_documents()` refuses if a document is missing (used by the policy and the step-B manifest). `owner_document_problems()` re-hashes them and checks the path set. It runs in `step_c_checks` (step C and `--step-c --check`) and in step B `--check`. The document freeze is now enforced, not honor-based. | `test_step_c_checks` (edited, added or dropped document refuses, in both modes); `test_owner_documents_present_and_missing_refused`. |
| com-C4: `--step-c --check` refused once the ledger was non-empty | minor | **Fixed.** Check mode skips only the empty-ledger test and reports `ledger_lines`. Step 7 runs it after the runs. | `test_step_c_checks`. |
| com-C5: the `cells` phase had no precondition | minor | **Fixed.** `preh1_order_gate` requires v2's pre-H1 `cell.json` for `cells`, and `preflight` runs `anchors_carried_gate(carried=False)`, which checks the anchors only (no 7-minute carried re-score). | `test_preh1_order_gate`, `test_anchors_carried_gate`, the preflight wiring tests. |
| com-C6: the "retry once" limit was not enforced | minor | **Fixed.** `MAX_PREH1_STARTS = 2`. A pre-H1 phase refuses if a recipe it would run has no `cell.json` and already has 2 ledger lines or 2 moved-aside attempts. SPEC §7 states that moved-aside attempts and their logs are evidence. | `test_preh1_order_gate` covers v2 and a reference, by ledger lines and by attempt dirs; finished cells are skipped. |
| com-C7: operator-sheet inconsistencies | minor | **Fixed.** The counts agree. RUN step 2 says to wait for the frozen tests before step 3. `tail -f` is replaced by `tail -n 20` polls. RUN step 7 has the AGENTS.md explanations and recommendations. | RUN-v5, FREEZE-PLAN-v5. |
| com-C8: `board_v5.py` is unbound | minor | **Accepted** (critique I4; the board renders records only and cannot change a verdict). RESULT-v5 must cite the `md_sha256` and `json_sha256` from `logs/board_v5.log` (RUN step 7, FREEZE-PLAN 7.2). | — |
| com-C9: the PX column header was a shortened label | nit | **Fixed.** `board_v5.PX_COL = score_cells.PX_LABEL` (one string). | `test_board_renders_labels_columns_and_relative_paths` asserts the equality. |
| com-C10: anchors run first, and there are 9 anchors, not 8 | nit | **No code change; needs acknowledgement.** Both changes are disclosed (SPEC §6-7, policy `decisions`), and they are safer: the identity is spent only on a checkout that reproduces v4. **The orchestrator must acknowledge them.** RESULT-v5 restates both (FREEZE-PLAN 7.2). | — |
| com-C11: synthetic test logs sit next to production logs | nit | **Fixed (disclosure).** RESULT-v5 must say that `logs/test-*.log` are synthetic (`synthetic: true`). The files stay where they are: the stage-P bound `tests/test_run_preh1.py` and `h1tests/test_h1_host.py` write them. | RUN step 7, FREEZE-PLAN 7.2. |

**Mutation re-check** (real tree, one mutation at a time, restored byte for byte and verified): all 16 are caught.
They are: `carried_compare` returning `[]`; each of the 4 fatal `score_all` branches; the PX `host_class` check; each
of the 2 gate calls in `preflight`; the cells precondition; the retry limit; dropping the step-B cross-check; a
resolver without the host resources; the owner-document re-hash; the missing-document refusal; the check-mode ledger
skip; and the old `_ABS`.

**Tests after the fixes:**

| Suite | Result |
|---|---|
| `itests/pt.sh -q` (`logs/itests-review.log`) | **112 passed, 3 skipped** (115 collected; 15 `slow`; 3 `frozen` skipped until step C) |
| `tests/pt.sh -m "not slow" -q` (`logs/pytest-v5-notslow-review.log`) | **54 passed, 1 deselected** |
| `h1tests/pt.sh -q` (`logs/pytest-h1-review.log`) | **217 passed** |
| `${=PYC} preh1/declare_preh1.py … --check` / `receipt_preh1.py --verify` | `{"check": "ok", "mismatches": []}` / `{"verify": "ok", "failures": []}` |
| v3/v4/policy `shasum -c` | `0` (2192 entries OK) |

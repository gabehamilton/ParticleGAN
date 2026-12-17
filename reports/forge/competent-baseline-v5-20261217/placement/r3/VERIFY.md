# r3 independent verification (2026-12-17)

**Verdict: READY** for the real dev run. Head `53e0c1b9da5be9492a6ffcd196ba928df1b8837c` (`gabehamilton/placement-r3`, not pushed).
Nothing under O/v3, v4, v5, policy or placement/v2 was edited by this check, and nothing in r3 was edited.
ARMS sha `545f4660...c086b`; PREDICTIONS sha `ad17d933...cb0364`.

## Checks

| check | result |
|---|---|
| Worktree at `53e0c1b9d`, `git status --porcelain` empty (before and after all runs) | OK |
| Diff vs `db0d8cd53`: `particlegan/recipes.py` (+8, the one preset `t4_nash_v3_placement_r3` = parent + `lr_floor`/`network_lr_floor` 0.01, comment says NOT a placement revision), `docs/api.md`, 3 test files. No other code. | OK |
| `shasum -a 256 -c PREREG.sha256` in `dev/` | 13/13 OK |
| Placement suites: `test_placement`, `_contracts`, `_preset`, `_r3`, `_v2`, `test_docs_links` | **119 passed** (log `build/logs/verify-placement.log`) |
| Registry/recipe/schema suites: the 25 files of `schema-suites.txt` plus `test_forge_studies`, `test_aligned_laws_v2_registry`, `test_det_init_registry`, `test_forge_laws_registry`, `test_forge_taskrecipes`, `test_recipe_schedules`, `test_recipe_schedules_unit` | **604 passed, 9 failed, 8 deselected**; all 9 are the known macOS `/proc/meminfo` ValueError (4 `test_forge_studies`, 5 `test_forge_configuration_search`), nothing else (`build/logs/verify-registry.log`) |
| Guard tests `smoke/guard_tests.py` | **49/49** (`verify-guard.log`) |
| Tamper/dirty refusals (temp copy of `dev/` + temp clone of the checkout at the same commit; only the `CK`/`DEV` constants of `devlib.py` patched and its PREREG line re-frozen in the copy) | pristine copy passes prereg, checkout and v5-ledger gates; refused: tampered ARMS (all three launchers: `PREREG.sha256 does not match ['ARMS.json']`), edited `run/` file, unlisted `run/*.py`, untracked file in checkout (all three launchers), modified tracked file, wrong HEAD, step-2 launch with no K0 PASS |
| Smoke end to end, fresh dir `dev/smoke/v1` (`pipeline.zsh v1`: 100-update prefixes, step 1, score, step 2, pre-H1 fault + retry, score, retry check) | K0 PASS, K1 PASS (`synthetic: true`, `arms_sha256` = current ARMS), failed `[]`, incomplete `[]`; `retry-check.json` ok for both `before_ledger` and `after_ledger` faults (attempt 1 ERROR not INVALID, attempt 2 own ledger line, valid provenance); smoke dev ledger 4 lines as expected (1 + 1 + 2); all synthetic cells INCOMPLETE as designed (prefix budget) |
| `v5/logs/preh1-observations.jsonl` | 4 lines, sha256 `d577198214e38bb15a1b0f94808db67b27927e34496568fd4ab586ec4e67600b`, mtime 05:20:35 (before r3), re-checked after all runs |

## Protected trees

- mtimes: the newest file in v3 is 12-16 11:29, v4 12-16 17:53, v5 12-17 05:38, policy 12-17 04:47. All are before r3 began (first r3 file 09:19:49).
- Recorded shas: all `*.sha256` / `SHA256SUMS` manifests (policy v1 to v5 and the owner ratification; the v3, v4 and v5 declaration and step-B manifests; the v5 preh1 manifest, freeze receipt, draw and rule receipts; `placement/v2/dev/SHA256SUMS` and `PREREG.sha256`) verify with 0 failures.
- `v5/logs/v4-page.sha256` points at the live O-root `leaderboard.*`, which no longer match it. Both files and the sha file share mtime 05:36:20, so this is the v5 page replacing the v4 page, not an r3 change.
- One file in the protected tree is newer than r3's start: `placement/v2/PR4-FIXES.md`, created (birth = mtime) 09:51:04, a new note about the PR 4 review fixes. It is not an r3 artifact and no r3 process writes there (devlib's write guard lists placement/v2 as read-only, and the guard tests exercise it). No existing placement/v2 file changed (the next newest is 02:31). It is outside r3 and does not affect the v5 ledger or the bound v5 files, but whoever owns the PR 4 work should know it sits under a tree this round treats as read-only.

## Notes

- The temp-copy method is needed because `devlib` hard-codes absolute `CK`/`DEV`. The tamper test therefore exercised the same code on a copy, not the real launchers with real ARMS. The real files were not touched. The v5-ledger refusal branch was not triggered (it would need a change to the real ledger); the ledger passes and the refusal path is by inspection of `v5_ledger_ok`.
- `dev/smoke/v1` is new synthetic output created by this check (labelled smoke, outside PREREG, never a selection input). The first real dev launch is unaffected (`dev/cells`, `dev/logs`, `dev/scores` do not exist yet).
- Information barrier: nothing under v6/ or placement/preh2/ was opened, and no H1 card, law or host file was read. `logs/private/*` and `*.events.log` were not opened. Manifest checks printed only OK/failed counts for the v4/v5 manifests.
- Not fixed, by instruction: the 9 macOS `/proc/meminfo` failures.
- Declined items from the fixes (no `dev_score.py` pin, no numpy/scipy pin) are unchanged and were not re-litigated here.

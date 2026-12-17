# placement-r3 correctness review

Scope: `git diff db0d8cd53..847a3b9db` in `work/wt-placement-r3` and `placement/r3/dev/run/*`. Nothing was edited, no cell was run, and nothing under the barrier paths was read. After my runs the checkout is clean at 847a3b9db, PREREG.sha256 is OK for all 13 lines, and the v5 ledger is unchanged (4 lines, sha `d5771982...`).

## Verdict
The preset, the tests and the schedule derivations are correct. The harness has two real defects in its recovery and classification paths. They do not threaten a clean first run, but they would hurt the first ERROR, TIMEOUT or INVALID. Neither needs an ARMS or PREDICTIONS change, only `run/` edits and a re-freeze of the run lines.

## Checks passed
- **Preset exactness.** `recipes.py:3868-3875` is the owner's one-liner. `to_dict()` differs from the parent in exactly `name`, `lr_floor` and `network_lr_floor`. v2 is still built from the parent, not from r3. No other library code changed.
- **Floor consumers.** The anneal reaches the preset only through `learning_rate_scales` (`recipes.py:4272`, `4280`). The placement fit lr uses `placement_lr_floor`, so it is unchanged. `t4_nash_v3` has `reg_arm=None`, so the K3P `blend_weight`, which depends on `network_lr_floor`, is not active.
- **r3 tests.** `tests/test_placement_r3.py`: 16 passed in 17 s (my run, `review/logs/r3-tests.log`).
  - A wrong floor or field fails the exact-delta and `to_dict` tests, and each of the 47 existing presets is pinned by sha.
  - A wrong anneal start fails the base-lr assertion `initial * learning_rate_scale(k, 16, .6, .01)` at every update.
  - A change to the placement fit schedule fails the fit-lr equality with the parent.
  - A schedule or host repair that leaks into the first 10 updates fails the byte-identical prefix.
  - Checkpoints are checked in a fresh process across the anneal start, and the checkpoint recipe check is bound to the floors.
  - The floors-1.0 control reproduces the parent bit for bit, so the floors are the whole behavioural delta.
- **Schedule boundaries.** `scale(k) == 1.0` exactly for `k <= .6*total`, which is 720 for 1200, 600 for 1000, 4200 for 7000 and 9 for 16.
  - Update u uses `k = u-1`, so 721 updates (601 for g1d) are at peak lr and the first annealed update is 722 (602).
  - Check grids: ring8, proxy and pre-H1 have checks every 50, so last equal 700 and first differing 750. g1d has 584 and 625.
  - I replayed the pre-registered specs on real data. v2-dev BA (annealed) against v2-dev C0 through `score_dev.prefix_item` with `prefix_vs_C0.proxy` is OK: 15 checks equal through 700, first differing table at 750, telemetry equal through 721 and first differing at 722.
  - `lr_validity(BA telemetry, 1200, .6, .01)` shows 0 bad updates and `max_rel_dev` 0.0 over 1200 records. The harness formula equals the applied lrs bit for bit.
  - `recipe_delta(BA, C0)` is exactly `[lr_floor, network_lr_floor]`, so R3 vs BA is `{name}` and R3 vs C0 is `{name, lr_floor, network_lr_floor}`.
- **BA reproduction control.** `reproduces_BA` compares 25 table hashes and all 1200 records with only `t` stripped. Its `first_diff` of None and `reached=False` handling are right. The v2 BA telemetry has the same record format as the r3 telemetry, since the r3 telemetry code was copied from v2.
- **Scorer reuse.** `score_child` imports v5 `score_cells.score_cell` read-only, with the v5 step-C cards, frozen taus and the v5 robust rule.
  - Provenance runs before the INCOMPLETE gate (`score_cells.py:787`). The pre-H1 smoke cell therefore exercised the host-class, runner, card, freeze-chain and dev-ledger-line checks and came back INCOMPLETE rather than INVALID.
  - The scorer replay pins six archived cells to exact values.
  - Offset component names (`laplace`, `normal`, `uniform`) and metric names (`mix_ks`, `max_radial_ks`) match what PREDICTIONS.json uses.
- **v2 DW control.** The v2 DW cell had no passing check, so "no passing check" will not trip INVALID falsely on r3 DW.
- **Ledger isolation from v5.**
  - The dev ledger is `<root>/logs/preh1-dev-observations.jsonl`, and `preh1_child` refuses both v5 ledger paths.
  - The write guard blocks any write or rename under v3, v4, v5, policy, placement/v2 or the checkout, and any open or listing under v6 or preh2.
  - The v5 ledger sha and 4 lines are checked by the launcher, the child and the scorer, before and after.
  - `provenance` reads only the ledger passed in.
- **Guard tests.** 18 of 18 passed (`review/logs/guard.log`). The run rewrote `smoke/guard/guard-tests.json`, which is not a frozen file.
- **Timeouts.** The v2 runs took 47 to 57 s for proxy, 42 s for g1d and 261 s for ring8. The 1800 s and 3600 s TIMEOUT limits are far above that.

## Findings
1. **major, `devlib.launch`: the ERROR retry and any rerun are broken for pre-H1.**
   - `dl0 = _ledger_lines_for(dev_ledger, cell_dir/"out")` counts lines whose `out` equals the cell's out path. `preh1_child` appends its `run_start` line before training.
   - After a pre-H1 ERROR past that point, the retry sees `dl0 == 1`, so `dl0 != 0` and `dl1 == 2` both force status INVALID. RUN.md step 8 therefore cannot yield a numerical result for pre-H1.
   - The launcher also refuses any rerun of an INVALID cell (`prev.status != "ERROR"`), although ARMS says "rerun the invalid cell only". Archiving the directory by hand does not help for pre-H1, because the stale ledger line remains.
   - Fix: require `dl1 - dl0 == 1` for pre-H1 and `0` otherwise, and add an explicit `--rerun-invalid` that archives the cell the same way. Re-freeze the run lines and log the change in INVALID-RUNS.json.
2. **major, `score_dev.cell_item` and `status_of`: non-numeric cell outcomes are reported as INVALID.**
   - A TIMEOUT, a BLOCKED cell or a second-attempt ERROR returns `ok: False` without `pending`, so K0 or K1 becomes INVALID and `overall` becomes INVALID.
   - The `nonnum` branch that would report TIMEOUT or BLOCKED is unreachable for these. The same gap hides the cell's real outcome behind INVALID, which AGENTS.md says must stay distinct. It also points the operator at the INVALID remedy (edit `run/`) instead of the right one.
   - `overall` checks `INVALID in (k0, k1)` before FAIL. A real gating FAIL (for example ring8) is therefore masked as INVALID whenever another cell has a non-numeric status. The stop rule says any gating FAIL stops r3.
   - Fix: let `status_of` treat TIMEOUT, BLOCKED and ERROR-attempt-2 as non-numeric statuses rather than control failures. Let `overall` report FAIL if any gating verdict is FAIL, otherwise the non-numeric status, and INVALID only for a control mismatch on a numerical cell.
3. **minor, smoke coverage.** All smoke cells are 100-update prefixes, so smoke never reaches update 721, check 750, or the `reached == True` branches of `prefix_item`. It also never checks `lr_validity` on an annealed update.
   - The only evidence for those paths is my offline replay on BA vs C0 above.
   - The first-diff-update check is also weak: `base_lrs` differs at update 722 by itself, so it proves only the lr schedule. The real evidence is the table hashes (equal through 700, differing at 750).
   - Fix: add my BA vs C0 replay (`prefix_item` plus `lr_validity` on the v2 BA telemetry) to `guard_tests.py` as a pure offline test.
4. **minor, `launch`: the step-2 gate trusts the K0 file.** It checks only `scores/K0.json status == PASS`. K0.json carries `arms_sha256` and `synthetic`, and neither is compared (a smoke K0.json copied to `dev/scores` would pass). Cheap fix: require `synthetic is False` and `arms_sha256 == ARMS sha`.
5. **nit, docs.** `docs/api.md:1476` and BUILD.md say the lr is 1.0 "through update 720 of 1200". The applied multiplier is 1.0 for `k = 0..720`, which is 721 updates, and the first annealed update is 722. ARMS.json and the tests are right. Reword to "completed-update count k <= 720" or "the first 721 updates".

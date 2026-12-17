# F2 verification: v2 pre-H1 FAIL is a faithful numerical FAIL

Verdict: CONFIRMED. Every sub-claim was checked and holds. Caveats are listed under Discrepancies. None change the verdict.

## Commands (all read-only; scratch in `placement/v5-verify/scratch/`)
- `shasum -a 256` on `exact-tables.npz`, `exact-tap.json` and the card for v2 and `t4_nash_v3_placement`.
- `receipt_preh1.py --verify` from `v5/preh1`, run with the pinned env: `{"verify": "ok", "failures": []}`.
- `scratch/faithful_check.py`: re-scores every recorded table with `preh1_law.score_table`, checks the frozen sha guard, applies the card's raw gates, and compares v2 and placement tables byte by byte.
- `scratch/window.py`: runs `rank_v3.terminal_window` and `window_summary` independently on both cells.
- A resolved-recipe versus preset comparison, using `get_recipe("t4_nash_v3_placement_v2")` from `work/wt-candidate-v5` (HEAD db0d8cd53, particlegan imported from that checkout).
- A hand computation of the placement-lr hold step.

## Evidence
1. **Tables are what the tap recorded.**
   - `exact-tables.npz` sha is 912c6f08...; `exact-tap.json` sha is df8d94f0.... Both equal `cell.json` `tap_files_sha256`.
   - The tap's `tables_sha256` also equals 912c6f08....
   - `preh1_law._guarded` re-hashes each step's float32 table and compares it to the tap record's `table_sha256`. It refuses on a mismatch.
   - All 25 observation steps (0, 50, ..., 1200) re-scored without refusal. So the scored tables are exactly the tap's tables.
   - All 25 records pin a pure-atom, fast-weights serve: `code_law=table`, `serve_ema=False`, `serve_average=0`, `serve_output_noise=False`, `postprocesses=False`, `routed_control_active=False`, `row_policy=independent`, weights 1/rows fixed_first_n, `prior_class=ParticlePrior`, `num_particles=256`.
   - The tap logs `nonfinite=false` and `membership_max_dev` of 3e-8 to 5e-7.
2. **Scorer and law are the frozen ones.**
   - `cell.json` `law_sha256` is 88aaca24..., equal to the card's `law.law_sha256`. `law_object_sha256` is fed92f20....
   - The `card_sha256` field is 7702dc2e..., and `shasum` of the card file gives 7702dc2e....
   - `FREEZE-RECEIPT.json` has sha edf07c7d01f9..., equal to `FREEZE-RECEIPT.sha256`. `receipt_preh1 --verify` is ok.
   - The card's `evaluator.guard_sha256` is f148580e... (`preh1_law.py`).
3. **Resolved recipe equals the preset.**
   - `cell.json` `resolved_recipe` has no keys outside the preset (the receipt records only a subset of fields). Every shared key matches the `t4_nash_v3_placement_v2` preset at db0d8cd53, except four host case overrides: `batch_size` 128, `num_particles` 256, `total_steps` 1200 and `z_dim` 4. Those equal the card's `host.case` (`batch_size=128`, `particles=256`, `default_steps=1200`, `z_dim=4`), and `preh1_host` applies them as the declared host overrides.
   - Against the `t4_nash_v3_placement` preset, the only fields that differ are `name`, `placement_lr_hold` (0.0 to 0.1) and `placement_radial_centred` (False to True). This matches the declared delta.
   - `recipes.py:3865-3866` defines v2 as placement plus those two fields. `placement_lr_scale` returns `max(cosine anneal, hold)`.
   - `ledger run_start`, `tap.recipe_sha256` and `cell.resolved_recipe_sha256` all equal fe8c0510....
   - `wt-placement-v2` is at the same HEAD, db0d8cd53.
4. **Attainability and oracle control** (card `admission`).
   - The oracle gives `comp_ks` 0 and `comp_w1` 0, with `mix_ks` 0.00156 and `mass_tv` 0.00156.
   - The attainability control fits the witness table with the same G class (`SimpleMLPGenerator` 4-96x3-1, the public orthogonal init, seed 0) at 256 rows. The fit gives `comp_ks` 0.00982 (tau 0.0209), `comp_w1` 0.0297 (tau 0.0508), `mix_ks` 0.00213 (tau 0.0221), `mass_tv` 0 and `outlier_mass` 0. All gates pass, `passed: true`, `failed: []`.
   - The card also records 10 semantic controls, all true. They include the witness passing, the damage flip, wrong-law FAIL, forbidden fallback refused and fresh-process.
   - So the gates are attainable by the host's generator class at 256 rows. The control is a capacity control: it does not show a trainer can reach the gates.
5. **Independent re-score of the verdict.** `rank_v3.window_summary` over the terminal window [1000, 1050, 1100, 1150, 1200] gives `terminal_passes=0`. The per-check max exceedance is [2.3227, 1.9636, 2.0256, 2.0158, 1.9925], with `comp_ks` binding at every check. The worst check is step 1000, v1 = (0, 2.3227), equal to `selection/records.json` and `score_cells.log`. Exceedance is about 2 on a scale where 1 is tau, so the FAIL is not marginal. `cell.json` `failed_bounds` (`comp_ks`, `comp_w1`, last-5 sustained) is consistent with the step-1200 raw metrics: `comp_ks` 0.0442 > 0.0209, `comp_w1` 0.0568 > 0.0508, `mix_ks` 0.0199 passes. Comp_ks fails at every observation from step 50 on.
6. **v2 versus `t4_nash_v3_placement` tables.** `np.array_equal` and `.tobytes()` equality hold for steps 0, 50, ..., 1100 (23 of 25 observations; max abs diff 0.0). They diverge at 1150 (max abs diff 0.0455) and 1200 (0.0470).
   - The hold schedule: the cosine anneal starts at 0.6 x 1200 = 720 over 480 steps, with floor 0.01. The scale first drops below hold 0.1 at update ~1107 (0.1008 at 1106, 0.0989 at 1107).
   - This agrees with the claimed "identical through update 1106", and the first divergent observation is 1150. The worst terminal check, step 1000, is pre-hold. At 1150 and 1200 v2's `max_e` (2.0158 and 1.9925) is not worse than step 1000 (2.3227), and the placement reference's max_e at 1200 is 2.2278.
   - The v2 hold changes only the last 2 checks and does not alter the terminal v1 or the verdict.

## Discrepancies and caveats (none refute F2)
- `cell.json` has `scored: False`, and scoring is done by `score_cells`. The FAIL verdict appears in `cell.json` and in `score_cells.log` (event `cell`, FAIL, v1 [0, 2.3227], binding `comp_ks<=`). This is consistent, not an error.
- My own sha routine (raw float32 bytes) did not match the recorded `table_sha256`, because `common.table_sha256` also hashes the shape JSON. The guard's `common.table_sha256` check passes for all 25 records, so this is only my ad hoc script.
- Information barrier. `records.json` labels the preh1 identity "no recorded observation before v5; barrier residual: the orchestrator read the law (BARRIER-LOG 1, 4)". The card's draw note says the seed predates the draw rule, so the draw is "not blind (critique I1)". These are provenance caveats on how independent the law is from design. They are not a harness or scoring error, and they are already disclosed. The gates are frozen and were not changed after the run.
- The attainability control shows capacity (G can place the witness). It does not show a trainer can reach the gates. F2 claims only that the gates are attainable at 256 rows, and that holds.
- I did not re-run training, and I did not check that `particlegan/` in `wt-candidate-v5` is byte-identical to the checkout the cell ran on. I relied on `checkout_commit`/`master_commit` db0d8cd53 in `cell.json` and the receipt's recorded `runner`/`manifest` hashes. A `git diff` attempt hung and was killed, so it gave no result.
- Board hashes: `leaderboard.md` is 12350213..., `leaderboard.json` is b14b55f9..., matching the task statement.
- The cell ledger `logs/preh1-observations.jsonl` has 4 `run_start` entries (v2 first, then placement, `t4_nash_v3`, `unified_v20`). There is no duplicate or foreign run for v2.

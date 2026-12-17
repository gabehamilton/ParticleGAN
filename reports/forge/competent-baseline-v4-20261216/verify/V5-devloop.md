# V5-devloop: official v4 vs dev loop for t4_nash_v3_placement

Claim: official v4 numbers agree with the dev-loop evidence (389cb886d); no unexplained drift.
Verdict: CONFIRMED for ring8 and g1d (bit-identical). The proxy was never measured pre-freeze, so its FAIL is new evidence, not drift.

## Checks (all read-only)
1. Byte comparison, dev `placement/dev/B-target-table/cells/389cb886d/` vs official `v4/runs/`:
   - ring8 `exact-tables.npz`: file sha256 identical (4956f467e17d...), 25/25 arrays equal.
   - g1d `raw-draws.npz`: 25/25 arrays equal.
2. Official `selection/records.json` vs dev `judge-evidence.md` / `score__*.json`:
   - ring8 per-step max_radial_ks at 1000/1050/1100/1150/1200: .0265/.0252/.0251/.0258/.0242 (dev: same). v1_e .6208122 both. 5/5 terminal. Non-terminal pattern also matches (700-950 fail on KS .042-.084; 650 passes).
   - g1d: v1_e .28581388744512 identical; robust LCB .9946037770558697 identical (dev .994604); 5/5.
3. `git log 389cb886d..38ce16c39` in wt-placement (389cb886d is an ancestor; 5 commits touch particlegan/benchmarks/experiments):
   975df08f3 placement_shift_rows declared (default 16384 = old MEAN_SHIFT_ROWS constant; stride rule unchanged), CPU stream validation, fail-closed ctor, telemetry (read-only);
   780846bec Forge blocker/named anchor stream (default stays `seed+10` generator, same draws);
   9b040938d recipe_compat.py reverted to byte-identical 0.18.1, defaults moved to recipes.py;
   dcbce6740, 38ce16c39 tests only.
   Numerics-relevant: none by inspection (`git diff` of placement.py, training.py, recipes.py); bit-identical tables confirm it empirically. `git diff --stat` for particlegan/: placement.py, recipes.py, training.py, recipe_compat.py only.
4. Proxy pre-freeze evidence:
   - Dev loop (design/DECISION.md:41, :47, :139-140, :249-251; judge-compliance.md:17, :109-112) states the zero-sigma 1-D table path is "unmeasured". Only a plumbing test existed (synthetic 1-D law, 16 fit updates, finite, no scoring).
   - Proxy admission artifacts are dated 17:23 on 2026-12-16, after DECISION.md (13:38) and the owner D5 decision (15:05, "scored proxy ... GATING"). Thresholds were frozen before any candidate ran (declarations/api-line1d-proxy-exact.json frozen step C).
   - No dev cell, log or doc under `placement/` has a scored 1-D table result (grep of `placement/` finds only design/build docs).
   - Official proxy result: placement FAIL 4/5 (v1_e 1.0575). Passing steps 1000-1150: mix_ks .0102/.0087/.0104/.0148, comp_log_sd .0105/.0081/.0097/.0168; step 1200: mix_ks .0233 > tau .0203687 (e 1.058), comp_log_sd .0329 (tau .0446571, within), comp_w1_rel .0824 (tau .119, within), outside_mass 0, cell_tv 0. Only mix_ks fails, by 14 percent, at the last check, after a roughly 1.6x jump from step 1150. Base `t4_nash_v3` fails 0/5 (v1_e 12, outside_mass/strays), so placement is a large improvement on the proxy.

## Was the proxy weakness predictable?
Partly, as a general instability flag, not as a 1-D or mixed-width failure mode:
- design/judge-evidence.md "Margin, stability, window": "Stability is the weak point: only 6/24 checks pass overall"; ring8 checks 700-950 fail; result "bound to the 1200-update budget and the cosine anneal". The proxy end-of-window excursion is the same class (check-to-check oscillation inside a passing region).
- design/B-target-table.md section 8 (Selection on ring8, Budget binding) and DECISION.md:35,41: selection-contaminated on ring8/g1d; "zero-sigma 1-D table unmeasured".
- judge-compliance.md:110: whether G reaches the 1-D sliced target in 1200 updates "relies on the 16x fit".
- Not predicted: the proxy's 3:1 mixed widths (sd .15 vs .45) were never a recorded concern; DECISION.md:177-178 only predicts a wider-kernel MoG. The g1d pass (24/24 checks) gave no warning of a 1-D table failure.

## Unexplained
Why mix_ks/comp_log_sd jump at step 1200 on the proxy (end of anneal tail?) was not diagnosed (no rerun allowed). It is a real measured numerical FAIL under a frozen gate, not drift.

## Verdict
CONFIRMED. ring8 and g1d reproduce dev bit-for-bit across 389cb886d -> 38ce16c39. No drift. The proxy FAIL has no dev-loop counterpart and is consistent in kind with the dev loop's stability warning.

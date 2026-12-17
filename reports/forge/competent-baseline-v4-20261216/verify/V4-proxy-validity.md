# V4-proxy-validity

Claim: the proxy gate is valid and attainable, and the step-1200 FAIL of t4_nash_v3_placement reflects the trained model's served law, not a mis-derived tau or an evaluation artifact.

## Verdict: CONFIRMED (the FAIL is real; the near miss is FRAGILE)

## Checks (read-only; scratch scripts in /tmp/vp1-3.py, run with the v4 python)
1. Admission (admission/api-line1d-proxy-exact-derivation.json, declarations/api-line1d-proxy-exact.json, logs/admission.log).
   - admitted=true, failures=[]; witness passes all 5 gates (checks "a", error bounds <= 1.2e-10); structural/validity "b" passed; all 9 defects fail their intended gate ("c": d_tv0.1, d_drop0, d_stray1_gap, d_stray1_far, d_shift0_1sd, d_deltas, d_width0.75, d_width1.33, d_gauss_mm); "d" empty.
   - Semantic controls all pass: damage flips the joint gate (k=1), NaN row fails validity, oracle dict refused, row-order invariant, wrong sha refused, witness passes.
   - I re-derived each tau by hand from the recorded L/U: mix_ks sqrt(.0019532*.21241)=.020369; comp_log_sd sqrt(.0070891*.28132)=.044657; comp_w1_rel sqrt(.017761*.79788)=.119044; cell_tv lattice midpoint 12.5/256=.0488281; outside_mass .5/256=.0019531. All match the card.
   - Attainability fit (G class, 20000-step fit of the 256x1 table, init seed 0): passes the joint gate with mix_ks .00318 (6.4x under tau), comp_log_sd .00709, comp_w1_rel .01777, cell_tv 0, outside 0. A recipe-owned run (placement) itself passes 17 of 24 checks, so the gate is attained by a trained model, not only by the fit.
   - Freeze order: admission done 17:23:02; first proxy cell started 17:24:33 (bispf); all 39 cells carry the same card file sha 5535d636 and manifest sha cbabe069.
2. Evaluation artifact? No.
   - Table = trainer.sample(256, fresh Generator(seed 0), output_noise=False, fixed_first_n=True): a deterministic read of the live G on the 256 prior rows, no eval RNG in the values, taken after trainer.step() returns (not mid-fit; the 16-step placement fit is inside step()). exact_loop checks state_digest before/after every observation (eval changes no state or RNG).
   - All 25 table sha256 in exact-tables.npz match exact-tap.json records; served_source 'fast' only; membership ratio <= 1 at every check.
   - Independent recompute (own numpy/scipy KS, cell sd, W1) from the stored tables at step 1200: mix_ks .02331 (record .02331), narrow-cell ln(sd ratio) .0329 (record .0329), comp_w1_rel .0824 (record .0824), outside_mass 0. Evaluator and tau are not the cause.
3. Where the step-1200 miss lives (tables).
   - Narrow cell (90 rows, sd .15): sd ratio 1.033, mean offset -.062 sd. The KS supremum is at rank 27 (x=-1.604) and only ranks 18-28 (5 rows) exceed tau; the cdf there is -.0233, i.e. rows 18-28 sit slightly left of target.
   - Margin over tau: .02331-.02037 = .0029 < one row of KS resolution (1/256 = .0039). A shift of about one row of the narrow cell flips the verdict.
   - Trajectory of mix_ks (my recompute = records): 1000 .0102, 1050 .0087, 1100 .0104, 1150 .0148, 1200 .0233. Sign flips between 1150 (-.0148, rank 50) and 1200 (-.0233 in a different region, rank 27): excursion, not a steady bias.
   - Earlier spikes at 450 (.0281), 550 (.0320), 700 (.0281) are 41-51 ranks wide (ranks 14-73) and appear while the placement-fit lr scale was 1.0, so they are not just the anneal. Spike excursions: 100, 150, 200, 450, 550, 700, 1200 (7 of 24 checks; e = 1.01-1.22; 1.06 at 1200). Checks 750-1150 (9 consecutive) all pass.
   - Late rise 1100->1200 coincides with the placement lr scale decaying (cosine to floor .01): ~.11 at 1100, .037 at 1150, .01 at 1200, while the base G/D/prior lr_floor is 1.0 (no decay). Consistent with a weakening restoring force against ongoing adversarial updates; not proven (one seed, no ablation allowed here).
   - Conclusion: a training dynamic of the served table, deterministic given the state; not an RNG/table-construction/mid-fit artifact.
4. Nearest carried candidates (records.json, proxy cells, max normalized error e over the last 5 checks; pass iff <= 1).
   - t4_nash_v3_placement: .64-1.06 (17/24 checks pass; 4/5 terminal).
   - k3p 1.41-1.52 (0/24 checks pass, binding mix_ks), ka2 1.28-1.61 (0/24, mix_ks), t1_prior 1.54-2.04, t4_arch 2.03-2.06, empf 2.0-2.16, then >= 1.7 for all other 33 (many 4-12 on cell_tv or outside_mass). Nothing else passes a single proxy check. Placement is the only candidate within an order of magnitude of the proxy taus; the second best (k3p/ka2) is 28-61% over tau at best and never passes.

## Numbers
- taus: cell_tv .0488281, outside_mass .00195312, comp_w1_rel .119044, comp_log_sd .0446571, mix_ks .0203687.
- placement step 1200: mix_ks .0233 (e 1.06), comp_log_sd .0329, comp_w1_rel .0824, cell_tv 0, outside 0. Terminal e: .64, .71, .86, 1.06 ... last-5 = steps 1000-1200, 4/5 pass.

## Plain statement
The gate is valid (frozen before any run, derived correctly, witness/defects/controls pass, attained by both the fit and a trained model) and the FAIL at step 1200 is the model's own served law. The near miss is fragile: the excess over tau is under one row of KS resolution, the same run passed 9 consecutive checks before it and fails 7 of 24 overall by 1-22%, and a 5-check window ending one observation earlier (950-1150) would have passed. It is one seed and one trajectory, so neither the pass at 1000-1150 nor the fail at 1200 estimates a pass probability. No other candidate is close to the proxy taus.

## Not checked
- Training reruns / seed variance (barred); the late-anneal explanation is inference from the schedule, not an ablation.

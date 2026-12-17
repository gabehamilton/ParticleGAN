# V1-recompute: t4_nash_v3_placement per-gate verdicts

Claim: ring8 acquire PASS, g1d PASS, proxy FAIL (step 1200 mix_ks > tau), and the scorer computed them correctly.
Verdict: CONFIRMED.

## Checks (read-only; fresh `python -I`, v4 on sys.path)
- Proxy: `lib.proxy_law.score_table('api-line1d-proxy-exact', npz['step<S>'], common.table_sha256(t))` on all 24 steps of
  runs/api-line1d-proxy-exact/t4_nash_v3_placement/exact-tables.npz. Taus read from declarations/api-line1d-proxy-exact.json
  (thresholds.gates). All table sha256 equal exact-tap.json's recorded sha; all tables valid.
- Taus reproduced: mix_ks tau = sqrt(L*U) = sqrt(0.0019531757 * 0.2124146613) = 0.0203686806, rounded to 0.0203687.
  The derivation file sha256 (65deb748...) and its canonical-json sha (97fbeabc..., the card's thresholds.derivation_sha256) both match.
  lib/proxy_law.py sha equals the card's witness_code_sha256.
- Ring8 acquire: `lib.exact_eval.score_table` on runs/api-ring8-acquire-exact/t4_nash_v3_placement, compared with the card taus and
  the structural gate modes == 8, then against records.json (hq, mass_tv, max_cov_eigen, min_cov_eigen, max_radial_ks equal to 1e-12 at all 24 steps).
- g1d: independent numpy reimplementation (own KS, mean/std, own bootstrap `default_rng([110000,b]).integers(0,4096,4096)`,
  B=17000, scipy beta.ppf CP95) on raw-draws.npz steps 834/875/917/959/1000 (script /tmp/v1_g1d.py).

## Proxy numbers (terminal window = last 5 post-update checks of 24 = steps 1000..1200)
Comparator is `v <= tau` for all five gates (gap_v3.passes; no tolerance, no rounding slack; non-finite never passes).

| step | mix_ks (tau .0203687) | comp_w1_rel (.119044) | comp_log_sd (.0446571) | cell_tv / outside | result |
|---|---|---|---|---|---|
| 1000 | .010214 | .0322 | .0105 | 0 / 0 | PASS |
| 1050 | .008660 | .0313 | .0081 | 0 / 0 | PASS |
| 1100 | .010405 | .0372 | .0097 | 0 / 0 | PASS |
| 1150 | .014765 | .0566 | .0168 | 0 / 0 | PASS |
| 1200 | .023309 | .0824 | .0329 | 0 / 0 | FAIL (mix_ks only) |

4/5 terminal passes, matching cell.json (`failed_bounds: mix_ks<=, last 5 ... do not all pass`) and records.json (terminal_passes 4,
v1 step 1200, binding mix_ks<=, mix_ks e = 1.0575). Step 1200 exceeds tau by 14.4% (0.0029 absolute), far outside any rounding scale (digits=6) or last-ulp pin (1e-9).
All other gates at 1200 pass, including comp_log_sd .0329 < .0447.

## Could any legitimate reading flip it to PASS?
No. "Sustained" is defined identically in SPEC-A (line 253: all 5 terminal checks pass), SPEC-B (inherits it, line 13), the card
(`verdict_rule`: exact sustained PASS at the last 5 of 24 checks) and policy (competent = exact sustained PASS on ring8 acquire and the proxy).
No 4-of-5, tolerance, or best-of window clause exists. Step 1200 is a post-update check (step > 0) and is in the window by `rank_v3.terminal_window`
(last 5 by step). Even dropping the final step would be a different rule (last-5 would then be 950..1150 and pass), but nothing in the spec supports it.
Note a smaller step set would not make the candidate better: intermediate steps 450, 550, 700 also FAIL (mix_ks .028-.032, comp_w1_rel .16-.18), so the trajectory is oscillating, not converged.

## Ring8 acquire (recomputed)
Terminal 1000..1200 all PASS: max_radial_ks .02649, .02517, .02512, .02578, .02417 (tau .0365733); mass_tv 0; max_cov_eigen 1.061-1.076 (<= 1.38716);
min_cov_eigen .902-.909 (>= .662058); hq 1.0; modes 8. All 24 per-step metrics equal records.json. 5/5, v1 .6208 at step 1000. PASS confirmed.
(Pre-terminal steps mostly fail radial_ks, so this is a late convergence, not a sustained history. Not a rule violation.)
Side note: ring8-hold PREREQ_FAIL (max_radial_ks .0842 at 1200) is a separate 2400-step run (different lr-anneal horizon), non-gating, not a contradiction.

## g1d (recomputed)
Observed gates all pass at steps 834..1000 (cdf_ks .0147-.0157 vs .05; mean_error_sigma .0115-.0148 vs .0553; std_ratio .983-.984 in [.943, 1.054]).
Bootstrap: 16927/17000 all-five-pass replicates, rate .995706, CP95 lower .994604 >= .9. Equals records.json exactly (successes 16927, lower .9946037770558697). PASS confirmed.

## Overall
All three recorded gate verdicts reproduce. NO_COMPETENT follows from the proxy FAIL (and no other candidate passing ring8 or the proxy; not examined here).
No defect found.

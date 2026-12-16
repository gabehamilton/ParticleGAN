# VF5: independent check of policy v2 admission (reference-only) and A0-v2 v1 re-scores

Verdict: PARTLY. Everything reproduces except the mix5-gap holdout admission, which is borderline and fails on my seeds.

Code and data: verify/vf5/ (gen5.py generators, analyze5.py, ext5.py, rescore5.py; raw/ npz; run5.log; analyze5.out/json; rescore5.json).
Independence: own generators and own RNG streams (default_rng([s,5]) eval, [s,6] atoms), seeds 100000+. Only the repo host scorer
(api_vectors.score_case, wt-master d7bc20166) plus the policy-v2 gates and holdout-card case_entry/law (the artifacts under test) were read.
No E1/B2/P1 code was imported. Counts: 5000 per cell (>= 3000), 10000 for the three borderline cells, then (disclosed, post-hoc, replicate
count only) 30000 for ring8-orig width x1.1 and stray1@5sig, ring8-gap width x1.1, mix5-gap stray4 (seeds 100000-129999).
My own gate evaluation agrees with the host `passed` flag on every replicate (0 disagreements in all cells).

## 1. Admission re-measurement (CP 95%, own gate evaluation)
| identity | mine | P1 | match |
|---|---|---|---|
| ring8 original | oracle 1.0000 [.9993,1]; witness .9958 [.9936,.9974]; width x1.1 .1006 [.0973,.1041] (n=30000; .1033 [.0974,.1094] at 10000); stray1@5sig .0681 [.0652,.0710] (n=30000); width x.9 .0236; TV .10 .0014; collapse7/deltas8/gauss_mm/width .75/1.33/stray4@10sig/arc all 0 | not admitted, width x1.1 .1015 UCB .1076 | agree: NOT admitted (c). Point estimate sits on the .10 bar, so any n gives UCB > .10 |
| ring8-gap | oracle .9998; witness .9936 [.9910,.9956]; width x1.1 .0709 [.0681,.0739] (n=30000); stray1@5sig .0216 [.0178,.0260]; width x.9 .0152; others 0 | admitted, worst width x1.1 .0709 UCB .0761 | agree (the .0709 matches to 4 digits at n=30000) |
| g1d original | oracle 1.0; mean shift .1 .7432; std x.9 .9994; std x1.1 1.0; mean shift .2 0 | not admitted | agree |
| g1d-gap | oracle .9996 [.9986,1]; mean shift .1 .0026 [.0014,.0044]; mean shift .2, std x.9, std x1.1 all 0 | admitted, shift .1 .0025 UCB .0039 | agree |
| mix5-gap (holdout) | oracle 1.0; witness .9952 [.9929,.9969]; stray4@10sig .0977 [.0919,.1037] at n=10000; .0979 [.0946,.1014] at n=30000; width x1.1 .0052; width x.9 .0010; TV .10 0; gauss_mm 0 | admitted borderline: stray4 .0915 UCB .0973 at n=10000 | NOT reproduced: UCB .1037 (10000) and .1014 (30000) both exceed .10, so criterion (c) fails on my seeds. Pooling my 30000 with P1's 10000 gives .0963 [.0935,.0993], which passes by .0007 |

Difference between my and P1's stray4 rate: .0979 vs .0915, z = 1.9 (not significant alone). The spill-metric distributions agree
(KS p = .52, means .04475 vs .04469), so the generators are equivalent. The true rate is about .096-.098, within noise of the .10 bar.
The admission therefore depends on which seed block is used. It is not a robust admission, and the P1 note "borderline" is accurate;
the clean-pass reading "UCB .0973" is the favourable side of the noise. Corollary: the spill gate window is L .0358 (mine) to U .0366,
about .0008 wide, so the holdout detects a 1.56%-mass stray only about 90% of the time at best.

Other P1-vs-mine differences (43 comparable cells): 2 have |z| > 2.
- ring8 original stray1@5sig: mine .0681 (n=30000) vs P1 .0575 (n=4000), z = 2.5. The max_cov distributions agree (KS p = .51). No decision impact (UCB .071 < .10 either way).
- ring8 original oracle: 1.0000 (5000) vs .9990 (4000), z = 2.2, no decision impact.
Every other cell agrees within 2 sigma. Controls: width x1.1 original is the only ring8 cell near the bar and it stays at .10 on 30000 reps.

## 2. Gap-rule thresholds from my own draws (not the T seeds; sanity only)
Using my 5000-rep oracle/witness/defect metrics and the declared L/U quantile rules (geometric midpoint) vs P1: g1d mean_err .05596 (P1 .05577),
std<= 1.0538 (1.054), std>= .9432 (.9433), ring8 max_cov 1.4170 (1.421), radial_ks .09763 (.09819), min_cov .6136 (.6129), mix5 spill .03621 (.03656;
my L .03581 and U .03662 are 5000-rep tail estimates, noisy at the .00625 level). All within estimation noise. No declared defect is undetectable (L < U) in my draws for these gates.

## 3. Code read: seeds and trained-candidate independence
- p1common.py: T_BASE = 80000, T_REPS = 8000; A_BASE = 90000, A_MIN 4000, A_MAX 10000 (block stays inside 90000..99999).
- Raw file seeds checked: phase T files span 80000-87999 only; phase A files span 90000-99999 only.
- gap.py reads only phase-T raw files (load("T", ...)); it asserts the seeds are the contiguous T prefix; thresholds, L and U come from oracle, witness and `d_` references only. The gap-thresholds.json and its sha are frozen before phase A.
- Mtimes: gap-thresholds.json 12:18:37, phase-A raw first written 12:18:40 (T raw 12:07:19-12:18:24); DECLARATION.json 12:06:34 precedes T draws.
- analyze.py asserts the gap-thresholds sha before reading A raw; it loads only A raw and gap-thresholds.json.
- run_p1.py, p1common.py, gap.py, analyze.py, make_declaration.py contain no reference to A0, E3, any preset or any trained-candidate output (grep). make_policy.py reads only P1's results.json, gap-thresholds.json, checks.json, DECLARATION-ADDENDUM-1.json and B2's holdout-card law (a reference-law JSON); the A0 mention is a comparison-family count (m=21, B=17000) in the ranking config.
- Not clean of designer knowledge: the catch map was written after E1 per-gate rates were seen, gaussian1d std>= .9433 sits inside empf's previously seen E3 std range, and DECLARATION-ADDENDUM-1 (rerun borderline cells to 10000) was written after the 4000-rep look (12:27:19) and is what moved mix5-gap to admitted. These are disclosed by P1; they are real researcher degrees of freedom, but not trained-candidate input to the thresholds or admission numbers.
- Note: the p1 summary says 90000+ seeds were also used for ring8 band cells, which is correct; the repeated-extension plan (plan_next.json) is stale as P1 states.

## 4. Re-score of empf, rhbi_optimized, bispf_optimized (own exceedance code vs A0-v2/records.json)
Method: last 5 stored checks (ring8: steps 1000-1200 of observations.npz view0_samples; g1d: 5 final raw-draws.npz captures), metrics from the host scorer with each identity's
thresholds, my own exceedance (hq via 1-hq; log_le; log_ge; modes = |m-8|), policy oracle medians and gate thresholds, v1 = max over checks of max over non-modes gates, verdict = all gates pass at all 5 checks.
Identities: ring8-gap, g1d-gap (admitted) and ring8 original, g1d original (screens), 12 cells.
Result: 12/12 cells identical to A0-v2 for verdict, v1, binding gate, binding raw metric, e_star (max abs diff 0), worst raw per gate (max abs diff 0), per-check keys (diff 0), modes_ok.
Values: ring8-gap empf 20.657 / rhbi_optimized 16.810 / bispf_optimized 6.443 (all FAIL, max_cov binds); g1d-gap empf FAIL 1.0090 (std_ratio .9428 < .9433), rhbi_optimized PASS .5493, bispf_optimized FAIL 3.2568;
g1d original empf PASS .5244, rhbi_optimized PASS .5041, bispf_optimized FAIL 2.0365; ring8 original 16.675 / 13.569 / 5.201 FAIL. Zero differences.
Limits of this check: metrics still come from the same host scorer and oracle medians are read from the policy (not re-derived); it does not check the interval order, robust_pass or cohort logic of A0-v2.
Not re-scored: ring8-hold-gap, gaussian2d and mix5-gap cells (A0-v2 has NOT RUN for these, no training allowed). Consequently D1 (0/7 pass ring8-gap; empf fails g1d-gap by .0005) is confirmed for the three presets I rescored.

## 5. Defects found
1. mix5-gap holdout admission is not reproducible: stray4 UCB > .10 on independent seeds (10000 and 30000 reps). Treat it as unadmitted-or-borderline unless the owner accepts an admission that holds only on one seed block.
2. ring8 original is not admitted by a hair; its width x1.1 pass rate is .10 +- .003 under any n, so the "not admitted" decision is fragile in the other direction and is decided by CP half-width, not by the pass rate.
3. P1's results.json hides sampling noise between blocks: stray1@5sig original differs 2.5 sigma between my block and P1's (no decision impact).

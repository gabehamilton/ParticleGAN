# Placement v2 dev round: hold .10 selected, 2026-12-17 (DIAGNOSTIC; selection-contaminated)

- **Candidate:** `t4_nash_v3_placement_v2` = `t4_nash_v3_placement` + `{placement_lr_hold: 0.1, placement_radial_centred: true}`.
  - Placement revision r2 (schema-2 update counter).
  - Commit `db0d8cd53` on `gabehamilton/placement-v2`; `--check-v2` ok against the pre-H1 receipt `edf07c7d…`.
- **Pre-registration:** ARMS `7cfd5e41…` and PREDICTIONS `3af28ee8…`, hashed before any arm ran. Seed 0, one run per cell.
- **Controls:** K0, K1, K2 and checkout all PASS.
  - The v4 C0/K cells reproduce 25/25 hashes on v2 code.
  - The damaged arm DW fails 5/5.
  - The CF cells reproduce V2G's hashes exactly.
- **Not evidence of competence.** Every number here was measured on a task already used for selection. The verdict
  comes from the v5 selection with the pre-H1 identity and then H1.

## Leaderboard (dev; terminal checks 1000–1200; P = pass)

| arm | fit-lr hold | ring8 (max_radial_ks, τ .0366) | g1d LCB (≥ .90) | proxy mix_ks (τ .0204) | all three |
|---|---|---|---|---|---|
| **V2G / CF** | **.10** | **PPPPP** (.025–.028) | **.994** | **PPPPP** (.0087–.0108) | **yes** |
| V2P | .22 | PPFFF (.054–.062 at 1100–1200) | .993 | PPPPP (.0087–.0168) | no |
| C0 (v4 preset) | none (cosine to .01) | PPPPP (.024–.027) | .995 | PPPPF (.0233 at 1200) | no |
| K (`t4_nash_v3`) | n/a | FAIL | .992 | FAIL | no |
| BA (ablation: base lrs annealed too) | none | — | — | PPPPP (.0036–.0054) | n/a |

## Explanation

- **The v4 proxy miss is a fit-to-base rate problem.** Holding the fit lr above its floor removes the step-1200 miss.
  BA reaches the same result from the other side: it anneals the base lrs with the fit, and the proxy passes. M4 is
  confirmed. The proxy failure depends on the ratio of fit lr to base lr.
- **The band is narrow.** At .22 the late fit is strong enough to distort ring8's radial profile, which fails from
  1100. At .10 ring8 stays at its v4 level and the proxy stays below .011.
- **The mechanism label is "PASS, mechanism unconfirmed".** M1's pre-registered residual-spread thresholds were
  falsified for both holds, although the dose ordering (C0 > V2G > V2P) held. The gates pass, but the residual
  statistic that was predicted to explain why did not behave as predicted.
- **Early-window excursions remain.** The full-lr rigid shifts at 100–700 are unchanged by design, and the ring8 dev
  pass count stays at 6/24.

## Recommendations

1. Build the v5 harness. Gating: ring8, g1d, the v4 proxy (labelled selection task) and the frozen pre-H1 identity.
   Then freeze it and run the v2 cells first. H1 runs once, and only if v5 selects.
2. Do not retune the hold after this round (K3 rule). If v5 FAILs, publish the FAIL.
3. Report the BA result as a separate base-recipe idea, not as part of v2, since it changes the base schedule.

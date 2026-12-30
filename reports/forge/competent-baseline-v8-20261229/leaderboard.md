# Leaderboard: competent native baseline, protocol v8

Attempt 1. Recipe t4_nash_v3_placement_r5 (704188484e420bf5fc3a1765cfa1d4b8c4aa3aefb5465d8ebd3962fb09e49420) on code commit 413e8037d26ab7c9db28bf396c7c4961e57d0e46 was fixed at time 2026-12-29T21:04:13Z, before any of its three holdout laws existed: the laws are seeded by the external timestamp over that commitment. At seed 0, t4_nash_v3_placement_r5 had passed all six dev tasks, which were used to choose it. Public-seed practice laws of the same rule were also used: t4_nash_v3_placement_r5 passed 19 of 20 (set A). Every practice run is listed. Practice is not confirmation. It then passed all three fresh laws under the unchanged gates. The 0 earlier attempts and all 1 dev recipes are listed.

Limits: seed 0 only, one three-component 1-D law family; not superiority, adoption or calibration (`v8/PROTOCOL.md`).

## Attempts

| Attempt | Recipe | Commit | Fixed at | Law (host api-line1d-preh2-exact) | Law sha | Cell | Outcome |
|---|---|---|---|---|---|---|---|
| 1 | t4_nash_v3_placement_r5 | 413e8037d | 2026-12-29T21:04:13Z | v8-1-1: .25 U[-3.42, -2.38] + .35 Laplace(-0.34, b=0.21) + .40 N(2.77, 0.18^2) | d548349210e759ef | PASS (5/5) | CONFIRMED |
| 1 | t4_nash_v3_placement_r5 | 413e8037d | 2026-12-29T21:04:13Z | v8-1-2: .20 U[-2.78, -2.30] + .55 Laplace(-0.16, b=0.16) + .25 N(2.01, 0.20^2) | d8026e8a31312b85 | PASS (5/5) | CONFIRMED |
| 1 | t4_nash_v3_placement_r5 | 413e8037d | 2026-12-29T21:04:13Z | v8-1-3: .25 Laplace(-1.75, b=0.25) + .30 N(0.75, 0.12^2) + .45 U[2.26, 2.95] | 7d7c9cb63cbcc326 | PASS (5/5) | CONFIRMED |

## Dev recipes (these tasks were used to choose)

| Recipe | Parent | Delta | Commit | R8A | G1D | PX | PRE1 | PRE2 | R8H |
|---|---|---|---|---|---|---|---|---|---|
| t4_nash_v3_placement_r5 | t4_nash_v3_placement_r4 | `{"placement_gap_levels": true, "placement_lr_horizon_cap": 950, "prior_lr_horizon_cap": 950}` | 413e8037d | PASS | PASS | PASS | PASS | PASS | PASS |

## Practice laws (public seeds; not confirmation)

| Set | Recipe | Commit | Result | Not passed |
|---|---|---|---|---|
| A | t4_nash_v3_placement_r4 | 413e8037d | t4_nash_v3_placement_r4 passed 10 of 20 (set A) | v8-A-2 FAIL, v8-A-3 FAIL, v8-A-5 FAIL, v8-A-7 FAIL, v8-A-9 FAIL, v8-A-10 FAIL, v8-A-12 FAIL, v8-A-14 FAIL, v8-A-15 FAIL, v8-A-19 FAIL |
| A | t4_nash_v3_placement_r5 | 413e8037d | t4_nash_v3_placement_r5 passed 19 of 20 (set A) | v8-A-7 FAIL |

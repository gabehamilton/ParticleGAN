# placement-r3 dev round: DIAGNOSTIC summary (dev)

overall **FAIL** | K0 PASS  | K1 PASS  | stop_r3 True | checkout 53e0c1b9d

ARMS 545f46605992f2a6 | PREDICTIONS ad17d9337549af99

| cell | status | verdict | terminal passes | v1_e (step) | binding | robust LCB | terminal metric |
|---|---|---|---|---|---|---|---|
| g1d__R3 | COMPLETE | PASS | 5 | 0.2869 (834) | std_ratio>= | 0.9941 | max_e 0.287/0.273/0.280/0.281/0.276 |
| preh1__R3 | COMPLETE | FAIL | 3 | 1.1927 (1050) | comp_ks<= |  | max_e 1.127/1.193/0.427/0.424/0.383 |
| proxy__DW (control only: t4_nash_v3_placement_r3 + placement_sliced_step=0.0 (DW control only)) | COMPLETE | FAIL | 0 | inf (1000) | comp_w1_rel<= |  | max_e inf/inf/inf/inf/inf |
| proxy__R3 | COMPLETE | PASS | 5 | 0.4299 (1000) | mix_ks<= |  | max_e 0.430/0.328/0.401/0.393/0.265 |
| ring8__R3 | COMPLETE | PASS | 5 | 0.6762 (1000) | max_radial_ks<= |  | max_e 0.676/0.561/0.558/0.590/0.513 |

| prediction | outcome |
|---|---|
| PX | CONFIRMED |
| R8 | CONFIRMED |
| G1D | CONFIRMED |
| PRE | FALSIFIED |
| PRE-offset | CONFIRMED |
| DW | CONFIRMED |
| overall: all four gating R3 cells PASS | FALSIFIED |

labels: ['pre-H1 fails with offsets within .0035: not the coherent offset (shape or other)']

stop rule: One arm (R3), one run per cell, seed 0. Any gating dev FAIL (proxy, ring8, g1d, pre-H1) on a cell whose own and global K0 controls pass stops r3 and is published as a numerical FAIL, even if another cell has no numerical outcome. No floor retune, no hold, no seed search. A first ERROR or TIMEOUT may be retried once with identical inputs; a final TIMEOUT/BLOCKED/ERROR is reported under its own status. INVALID harness is fixed only in run/ and the invalid cell rerun (ARMS.json rules). An irreducible exact-control mismatch (R3 != BA from numerical/runtime drift) is reported as INVALID (runtime) and the round stops; no tolerance is introduced.

## Interpretation limits

- **diagnostic**: DIAGNOSTIC only; never a selection input; one seed-0 path per cell; not adoption evidence
- **tuning_budget**: R3 is not an untuned arm: it is v2-dev arm BA, chosen on the proxy (a selection task) among at least 6 v2-dev arms (C0, K, V2P, V2G, BA, DW; CF at the CF step). Its proxy result is the selected arm's and its other tasks are selection-contaminated (B-dev, v4, v2 dev, v5)
- **optimizer_budget**: R3 keeps the update budget (1200 / 1000), batch, sampling and check cadence but changes the base lr schedule (G, D and prior lrs annealed to 1% after update 721 / 601, a smaller integrated lr than the constant-base-lr t4_nash_v3 family). Its gates are therefore not comparable to qualified t4_nash_v3-family evidence and cannot fill matched comparison cells

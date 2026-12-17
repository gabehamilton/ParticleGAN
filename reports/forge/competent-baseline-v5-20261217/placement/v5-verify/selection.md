# v5-verify: F1 (selection NO_COMPETENT follows from the cells)

**Verdict: CONFIRMED** (with scope caveats below; no refutation found).

## Commands run (all read-only; scratch in `scratch/`)
- `scratch/sel_v2.py`: loads bound cards (`score_cells.load_cards`, manifest BOUND, all cards ADMITTED), then for the 4 gating identities of `t4_nash_v3_placement_v2` runs `receipt_contract`, `score_atoms` / `score_continuous` (frozen scorers: exact_eval / proxy_law / preh1_law via `dispatch_score_table`, `g1d_scorer`, `rank_v3.exact_sustained`, `rank_v3.robust_pass`) and `rank_v5.competent`. Did not read records.json.
- `scratch/indep_ks.py`: scipy-only recomputation of comp_ks / mix_ks from `exact-tables.npz` (pre-H1), against the card's law and thresholds.
- `preh1/receipt_preh1.py --verify` -> `{"verify": "ok", "failures": []}`.
- `scratch/rescore_all.py`: full in-memory `score_cells.score_all()` (anchors, 156 carried cells, 40 candidates, nothing written), then `rank_v5.competent` per candidate from the fresh cells.

## Evidence: v2's four gating verdicts (recomputed)
| identity | verdict | detail |
|---|---|---|
| api-ring8-acquire-exact | PASS | exact sustained 5/5 (steps 1000-1200), v1 0.6770 (max_radial_ks, step 1200). Step 950 failed (1.654) but is outside the window. |
| api-gaussian1d-acquisition-v3 | PASS (robust) | observed sustained 5/5; bootstrap 16922/17000 = .9954, CP95 LCB .99428 >= .90; v1 0.2813 |
| api-line1d-proxy-exact | PASS | 5/5, v1 0.7289 (mix_ks); runner `cell.json` verdict PASS agrees |
| api-line1d-preh1-exact | FAIL | terminal 0/5, v1 2.3227 at step 1000, binding comp_ks; U = [1.9636, 2.3227]; `cell.json` verdict FAIL, failed_bounds comp_ks, comp_w1 |

`rank_v5.competent` on these -> `(False, 'FAIL on api-line1d-preh1-exact')`. All numbers equal records.json (v1, U).
Pre-H1 comp_ks e per terminal check (1000..1200): 2.323, 1.964, 2.026, 2.016, 1.993 (tau 0.0208742). Independent scipy KS on the Laplace component (115 rows) is 0.0567, 0.0453 (1100), 0.0442 (1200), i.e. >2x tau; the other two components are < tau at 1100 (0.0144/0.0192) and the allocation is [90,51,115]. Binding comp_ks is real, not a scorer artefact. (My mix_ks differs from the frozen scorer by ~4e-4 because I used raw masses, not allocation masses; not binding.)

## No other candidate competent
Fresh `score_all()` reproduces `selection_digest` f7143c48458d7daaaf2018354ab7d2b547299ce8a827d3be5a3935f1be08a6ff exactly (== recorded); anchors VALID, carried VALID (156), pre-H1 chain/ledger VALID, integrity []. Selection NO_COMPETENT, eligible 37, 40 frozen candidates, none missing/extra.
Per-candidate `rank_v5.competent` from fresh cells: 0 True, 37 False, 3 INELIGIBLE (atlas, e22, e22_routed). `t4_nash_v3_placement` FAIL on proxy + pre-H1; `t4_nash_v3` FAIL on ring8, proxy, pre-H1; `unified_v20` FAIL on ring8, proxy, pre-H1. Every other eligible candidate (36) has a COMPLETE FAIL on api-line1d-proxy-exact (and all but `t4_nash_v3_placement` also FAIL ring8 acquire); their pre-H1 cell is NOT_RUN by plan (b).

## Discrepancies / caveats (none change the verdict)
1. atlas, e22, e22_routed are INELIGIBLE (ring8 BLOCKED on declared DV12 / routed-row config; g1d ERROR; proxy BLOCKED/ERROR), not numerical FAILs. "No candidate competent" holds, but "follows from the cells" for these three means excluded-from-cohort, not failed. They are outside the 37-candidate NO_COMPETENT count.
2. The 34 non-reference candidates are non-competent via ring8/proxy FAILs (largely carried v3/v4 cells), not via pre-H1. The pre-H1 FAIL is v2's only blocker.
3. FAIL on the pre-H1 identity is wider than "comp_ks only": comp_w1 also exceeds tau in 4 of 5 terminal checks (and mix_ks at 1000); comp_ks is the binding gate at every check and 0/5 pass.
4. ring8 and gaussian1d `cell.json` carry no verdict (verdicts only from score_cells); my recompute is the only source for those two, and it matches records.json.
5. `api-ring8-hold-exact` for v2 is PREREQ_FAIL (hold prerequisite max_radial_ks at 1200); non-gating in v5, but unmentioned in F1. Also v2's PASS cells on ring8/g1d/proxy are on tasks used for tuning/selection (records `labels.selection_contaminated`), so those PASSes are not independent confirmation.
6. Not independently re-run: the training itself (no retraining by rule); the checks cover scoring from stored tables/draws given the verified receipts and card bindings.

<!-- superseded-banner: generated -->
> **Superseded — historical record.** Current status: [competent-baseline v8](../competent-baseline-v8-20261229/leaderboard.md);
> techniques: [technique-inventory.md](../technique-inventory.md). Results below are preserved as recorded; statements about
> the "current" page describe the time of writing.

# Leaderboard: competent native baseline, policy v6.1 (current page; scope-corrected, post-observation)

## Scope correction (policy v6.1; post-observation)

- **This is not the v6 outcome.** It is v6.1, post-observation (written after the v6 gating verdicts were seen), one rule: length-aware matched stream.
- **v6 stays INVALID.** `v6/selection/records.json` (sha256 `da69ba892dd0a6fda1b845f37cef54fb7018871e8478c439842aab6583ac87f7`, selection digest `ad9c31b434f4e2d14874e1484f47a5e8ceefc9afd97843268059d0458c512ba5`): r4 api-ring8-hold-exact INVALID: matched stream: batch_sequence_sha256 differs from v4/runs/api-ring8-hold-exact/t4_nash_v3_placement.
- **Owner decision.** `v6/diagnosis-r8h/OWNER-DECISION-v6.1-2026-12-19.md` (sha256 `728b493bf893cdafecfd2278415f21faa6aebe7f7aec7afdddc72c1376c22fa0`).
- **The one rule changed.** v6.1 length-aware matched stream: same length -> exact equality (v6); different lengths -> (a) identical host-stream source shas, (b) data-only regeneration at the reference length equals the frozen reference, (c) the same chain continued to the cell's length equals the cell's hash. Initial-model equality and every other v6 control are unchanged.
- **Cells re-evaluated.**
  - R8H t4_nash_v3_placement_r4: cell INVALID -> cell COMPLETE PASS (stream check PASS; lengths {'cell': 2400, 'reference': 1200}; conditions {'a_sources': True, 'b_reference_length': True, 'c_cell_length': True})
- **What it licenses.** A v6.1 SELECTED makes r4 eligible to ask for H1, nothing more: H1 still needs a reviewed v6.1 entry point and a separate owner approval file. No qualification, adoption, default-recipe or competent-baseline claim. Update: H1 has since run once under the v6.1 owner approval; see the H1 row of r4's confirmation block.
- **Statement 5 and the v6 rule.** Statement 5 (verbatim below) says H1 eligibility still needs 'a SELECTED outcome under the v6 rule and a separate owner approval'. v6 is INVALID, so that condition is not met. The owner decision (option B) lets a v6.1 SELECTED stand in for the v6 rule, for H1 eligibility only; the limits in `licenses` still apply.
- **R8H.** R8H is non-gating: it never selects or rejects. Its v6.1 COMPLETE PASS comes from the post-observation rule on one seed-0 path; it is not selection evidence.
- **`selection.competent`.** `selection.competent` is the ranking code's internal field (rank_v3/rank_v6): the candidates that pass the five gating identities. It is not a competent-baseline claim; the claim is the outcome line below (H1 eligibility only, and only when SELECTED).


Records: `v6.1/selection/records.json` (sha256 `1d43cb42a2c8089d7e07f767b85883f95c11769c97d4aa7c31e2971a17f3a5c1`). Outcome SELECTED: PRE2_CONFIRMED (v6.1, scope-corrected, post-observation): t4_nash_v3_placement_r4 passes the five gating identities on the candidate checkout 090cfb28b (the v5 field + t4_nash_v3_placement_r4) at seed 0 (H1-eligible only; not a qualified competent baseline)

Selection digest `5c0dd229c0a2ee83404191aaf851bcde390d4f968604cd0d9772c55c09ad091e`; statements sha256 `199231b7f0cc1f14493b3ad5bddb6a68ee210467d0755cb407b71cf33629df02`.

## Reading statements (owner note, verbatim)

1. **r4 is selection-contaminated.** Its one schedule knob (`network_lr_horizon_cap` 950) was set after observing r3's
   pre-H1 dev FAIL, and r4 descends from v2-dev arm BA, chosen on the proxy among ≥ 6 arms. Every dev task was used
   for selection.
2. **Its optimizer budget is not comparable.** r4 changes the base-lr schedule (G/D integrated lr .794× r3's on
   1200-update tasks). Its gates cannot fill matched comparison cells with qualified `t4_nash_v3`-family evidence.
3. **Its dev pass was DIAGNOSTIC and narrow.** Pre-H1 passed check 1000 by 2.2% (comp_ks .020417 vs τ .020874),
   on one seed-0 path.
4. **The four reference recipes are calibration only, with no selection value** (`t4_nash_v3_placement_v2`,
   `t4_nash_v3_placement`, `t4_nash_v3`, `unified_v20`). A reference PASS or FAIL never selects or rejects anything.
5. **A pre-H2 PASS is not qualification, adoption or default-recipe evidence.** It is one fresh-law confirmation on
   one seed-0 path. It can make r4 eligible for H1, which still needs a SELECTED outcome under the v6 rule and a
   separate owner approval. A pre-H2 FAIL is a faithful numerical FAIL for r4 and licenses no retune under the r4
   identity.


H1 scope: H1's law is undisclosed except the uniform-component mean and sd band reported in the pre-H2 card's fairness field.

## Confirmation block: t4_nash_v3_placement_r4

R8A, G1D, PX and PRE1 were selection tasks for r4; its v6 cells there are deterministic replays of the bound dev cells (dev replay) and add no new evidence. PRE2 is the one untouched gate.

| Identity | r4 |
|---|---|
| R8A | cell COMPLETE PASS v1=[0.0, 0.6848687675547205] |
| G1D | cell COMPLETE PASS v1=[0.0, 0.2940562050945255] |
| PX | cell COMPLETE PASS v1=[0.0, 0.44547562244417543] |
| PRE1 | cell COMPLETE PASS v1=[0.0, 0.9706819813371329] |
| PRE2 | cell COMPLETE PASS (terminal passes 5) |
| R8H | cell COMPLETE PASS v1=[0.0, 0.9228492116863901] (non-gating; v6.1 post-observation correction) |
| H1 | cell COMPLETE FAIL (terminal passes 4) v1=[0.0, 1.1429199172966547] |

H1 (v6.1): `v6.1/confirmation/h1-records.json` (sha256 `7b5a34019b4e3acf83b96374ee5e7a7aee80bd61f2c7d2b7d686d1bc4cd166c2`); owner approval `v6.1/owner/OWNER-APPROVAL-H1-v6.1-2026-12-19.md` (sha256 `99bfa4c21621f2c6ec3884e8a2b6b42e155b1b72c364d52c00f79d8ad9904bc4`); lock attempt 1 COMPLETE. not confirmed at seed 0: H1 exact FAIL (a faithful numerical FAIL for r4; no retune under the r4 identity) H1 confirmation of the v6.1 SELECTED recipe on one seed-0 path. A PASS is confirmation evidence only: not qualification, adoption, default-recipe or competent-baseline evidence. The selection's `h1` field was written before H1 ran. The run is final: no retry without a new owner decision file.

Dev replay: {"api-gaussian1d-acquisition-v3": "EQUAL", "api-line1d-preh1-exact": "EQUAL", "api-line1d-proxy-exact": "EQUAL", "api-ring8-acquire-exact": "EQUAL"}

r4 labels: {"claim": "PRE2_CONFIRMED (v6.1, scope-corrected, post-observation): r4 passed the five gating cells and is eligible for H1 only; not qualification, adoption, default-recipe or competent-baseline evidence (owner note statement 5; Grok 1)", "delta_vs_r3": {"network_lr_horizon_cap": 950}, "delta_vs_t4_nash_v3_placement": {"lr_floor": 0.01, "network_lr_floor": 0.01, "network_lr_horizon_cap": 950}, "dev_replay": "R8A, G1D, PX and PRE1 are deterministic replays of the r4 dev cells (weight zero in the claim); PRE2 is the only untouched gating cell (H4)", "diagnostic": "DIAGNOSTIC only; never a selection input; one seed-0 path per cell; not adoption evidence", "h1_scope": "H1's law is undisclosed except the uniform-component mean and sd band reported in the pre-H2 card's fairness field.", "interpretation_labels": ["consistent: r4 (G/D anneal capped at 950) passes all four dev selection tasks (DIAGNOSTIC; selection-contaminated; one seed-0 path; not adoption evidence)"], "label_source": {"placement/preh2/OWNER-DECISIONS-preh2-r4-2026-12-18.md": "1d5b69564462163539e8ec620aaff606557fb6892457b1db2ce26e8fe7a207e8", "placement/r4/RESULT-dev.md": "389eb0eea43ddde1a170833ebded0b4e56ebe9969cfccd5856ea1116f3910125", "placement/r4/dev/ARMS.json": "70b45ab01143c3cb04b763afdedcc6569354776e9faf931c6d17647aceb703ca", "placement/r4/dev/scores/SUMMARY.json": "9e4c7209c0d7cdb80ab11dad3491ee0502b3b348c750090dcfa617025b0ab5eb"}, "mechanism": "base-schedule change (G/D anneal horizon capped at 950); not a placement revision", "never_selection_input": true, "optimizer_budget": "R4 keeps the update budget (1200 / 1000), batch, sampling and check cadence but changes the base lr schedule again: G and D anneal over min(total, 950) (full lr through update 571, cosine to 1% at update 951, held at 1% after), the prior keeps r3's full-budget cosine to 1%. The integrated G/D lr is smaller than r3's (sum of multipliers 764.9 vs 962.9 on 1200-update tasks, ratio 0.794; 762.9 vs 802.5 on g1d, ratio 0.951); the prior's is r3's. Its gates are therefore not comparable to qualified t4_nash_v3-family gates and cannot fill matched comparison cells", "preh2": "untouched before v6", "scope_correction": "v6.1, post-observation (written after the v6 gating verdicts were seen), one rule: length-aware matched stream", "selection_contaminated": {"api-gaussian1d-acquisition-v3": "selection task (B-dev, v4, v2 dev, v5, r3 dev)", "api-line1d-preh1-exact": "selection task observed at the v5 readout 2026-12-17 and in the r3 dev round 2026-12-17 (r4 chosen after r3's pre-H1 dev FAIL)", "api-line1d-proxy-exact": "selection task: observed at the v4 readout 2026-12-16; BA (= r3) chosen on it; r3 dev 2026-12-17", "api-ring8-acquire-exact": "selection task (B-dev, v4, v2 dev, v5, r3 dev)"}, "statements": ["1. **r4 is selection-contaminated.** Its one schedule knob (`network_lr_horizon_cap` 950) was set after observing r3's pre-H1 dev FAIL, and r4 descends from v2-dev arm BA, chosen on the proxy among \u2265 6 arms. Every dev task was used for selection.", "2. **Its optimizer budget is not comparable.** r4 changes the base-lr schedule (G/D integrated lr .794\u00d7 r3's on 1200-update tasks). Its gates cannot fill matched comparison cells with qualified `t4_nash_v3`-family evidence.", "3. **Its dev pass was DIAGNOSTIC and narrow.** Pre-H1 passed check 1000 by 2.2% (comp_ks .020417 vs \u03c4 .020874), on one seed-0 path.", "4. **The four reference recipes are calibration only, with no selection value** (`t4_nash_v3_placement_v2`, `t4_nash_v3_placement`, `t4_nash_v3`, `unified_v20`). A reference PASS or FAIL never selects or rejects anything.", "5. **A pre-H2 PASS is not qualification, adoption or default-recipe evidence.** It is one fresh-law confirmation on one seed-0 path. It can make r4 eligible for H1, which still needs a SELECTED outcome under the v6 rule and a separate owner approval. A pre-H2 FAIL is a faithful numerical FAIL for r4 and licenses no retune under the r4 identity."], "statements_sha256": "199231b7f0cc1f14493b3ad5bddb6a68ee210467d0755cb407b71cf33629df02", "tuning_budget": "R4 is not an untuned arm: it is r3 (= v2-dev arm BA, chosen on the proxy among at least 6 v2-dev arms) plus one schedule knob, network_lr_horizon_cap 950, chosen after observing r3's pre-H1 dev FAIL (misses at the mid-anneal checks 1000/1050). One value, no search, but set with knowledge of r3's dev trajectories on all four tasks. Every task is selection-contaminated (proxy, ring8, g1d: B-dev, v4, v2 dev, v5, r3 dev; pre-H1: v5 readout and r3 dev)"}

## PRE2 calibration (verdict only; calibration only, no selection value)

| Reference | Cell | Verdict |
|---|---|---|
| t4_nash_v3_placement_v2 | cell COMPLETE | FAIL |
| t4_nash_v3_placement | cell COMPLETE | FAIL |
| t4_nash_v3 | cell COMPLETE | FAIL |
| unified_v20 | cell COMPLETE | FAIL |

Availability dependence (review M3/L-3): no reference verdict is read for r4, but r4's PRE2 prefix and cap-acted controls compare against the t4_nash_v3_placement reference cell, which runs after r4. If that cell is missing or unreadable, r4's PRE2 cell is INVALID (not a FAIL), and any INVALID reference cell makes the whole result INVALID (L9).

## Carried field (v5 records re-scored read only; not ranked against r4)

| Candidate | Competent | R8A | G1D | PX | PRE1 | PRE2 | R8H |
|---|---|---|---|---|---|---|---|
| atlas | INELIGIBLE | BLOCKED | ERROR | BLOCKED | INELIGIBLE (B-1) | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | BLOCKED |
| axiom | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| axiom_v6 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| axiom_v7 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| bcap | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| bcap_adam | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| bispf | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| bispf_optimized | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| cond_fiber | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| e22 | INELIGIBLE | BLOCKED | ERROR | BLOCKED | INELIGIBLE (B-1) | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | BLOCKED |
| e22_routed | INELIGIBLE | BLOCKED | ERROR | ERROR | INELIGIBLE (B-1) | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | BLOCKED |
| empf | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| halloween | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| k3p | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| ka2 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| minimal | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| rgdt | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| rhbi | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| rhbi_optimized | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t1_coupling | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t1_prior | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t2_secant | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t4_arch | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t4_nash | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| t4_nash_v3 | False | COMPLETE | COMPLETE | COMPLETE | COMPLETE | calibration only | PREREQ_FAIL |
| t4_nash_v3_placement | False | COMPLETE | COMPLETE | COMPLETE | COMPLETE | calibration only | PREREQ_FAIL |
| t4_nash_v3_placement_v2 | False | COMPLETE | COMPLETE | COMPLETE | COMPLETE | calibration only | PREREQ_FAIL |
| unified | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v11 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v12 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v13 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v14 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v15 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v16 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v17 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v18 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v19 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| unified_v20 | False | COMPLETE | COMPLETE | COMPLETE | COMPLETE | calibration only | PREREQ_FAIL |
| unified_v4 | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |
| wfr_core | False | COMPLETE | COMPLETE | COMPLETE | NOT_RUN (plan b): already non-competent via the v4 proxy FAIL | NOT_RUN (by design: outside the PRE2 field, owner decision 5(b)) | PREREQ_FAIL |

V3 scope note: the 3 INELIGIBLE candidates (atlas, e22, e22_routed) are not counted; counting them would turn NO_COMPETENT into UNDETERMINED.

Anchors: VALID (9; fidelity gate (harness reproduces v5 on R4), not a matched-budget comparison). Carried: VALID (164). v5 re-derivation: EQUAL. Pre-H1: VALID. Pre-H2: VALID.


# v5 result: NO_COMPETENT (placement v2 fails only the pre-registered pre-H1 identity)

Date 2026-12-17. Policy v5, candidate checkout db0d8cd53 (master 0.18.1 presets + `t4_nash_v3_placement` +
`t4_nash_v3_placement_v2`), seed 0. Board: [`../leaderboard.md`](../leaderboard.md) (sha256 `12350213fb9aebcb01158706bfb556d36ccda469a3d24e40203583b39b5c1f5a`),
[`../leaderboard.json`](../leaderboard.json) (sha256 `b14b55f95988da68d59fe51840a8f4f061fd87a868c2110e771249b4d8abde9f`).
The board is unbound (regenerable from `v5/selection/records.json`, sha256 prefix `10f5671476addcc9`). Selection digest
`f7143c48458d7daaaf2018354ab7d2b547299ce8a827d3be5a3935f1be08a6ff`. The v4 page is kept byte for byte under
[`../superseded/`](../superseded/).

**H1 (`api-line3-shapes-exact`) was not run.** Step 6 printed NO_COMPETENT, not SELECTED.

## Leaderboard (gating identities; v1 = worst terminal check key, 1 = pass line, log-scale exceedance)

| candidate | ring8 acquire | gaussian1d (robust) | proxy (selection task) | pre-H1 (pre-registered) | competent |
|---|---|---|---|---|---|
| **t4_nash_v3_placement_v2** | PASS 5/5, v1 .677 | PASS, LCB .994 | PASS 5/5, v1 .729 | **FAIL 0/5, v1 2.323 (comp_ks)** | no |
| t4_nash_v3_placement (ref) | PASS 5/5, v1 .621 | PASS, LCB .995 | FAIL 4/5, v1 1.058 (mix_ks) | FAIL 0/5, v1 2.323 (comp_ks) | no |
| t4_nash_v3 (ref) | FAIL 0/5, v1 4.156 | PASS, LCB .992 | FAIL 0/5, v1 12.0 | FAIL 0/5, v1 6.667 (outlier_mass) | no |
| unified_v20 (DEFAULT_RECIPE, ref) | FAIL 0/5, v1 10.545 | PASS, LCB .990 | FAIL 0/5, v1 4.640 | FAIL 0/5, v1 16.0 (outlier_mass) | no |
| other 33 eligible | FAIL (ring8 and proxy, carried v3/v4 cells) | mixed | FAIL | NOT_RUN (plan b) | no |
| atlas, e22, e22_routed | INELIGIBLE (BLOCKED on a declared DV12 / routed-row config; never FAIL) | | | | — |

Ring8 hold is non-gating: PREREQ_FAIL for every candidate. Totals over 40 frozen candidates: 0 competent, 37 FAIL,
3 INELIGIBLE. Pre-H1 raw values for v2 (terminal steps 1000–1200): comp_ks .044–.057 against τ .0209; comp_w1
.057–.070 against τ .0508 (4 of 5 checks); mass_tv 0, min_mass_ratio 1, outlier_mass 0.

## Explanations

- **Placement v2 is one identity away.** It passes ring8, gaussian1d and the proxy on fresh v5 cells. That repairs v4
  placement's proxy miss, as the dev round predicted. It fails pre-H1 on within-component shape. Mass allocation is
  exact.
- **The FAIL is faithful.** The tables equal the tap; the scorer, law, card and receipt are the frozen ones; the
  resolved recipe equals the preset; and the card's attainability control passes at 256 rows. No observation from 0
  to 1200 passes comp_ks: the best is .0250 at step 950, 1.2×τ.
- **The v2 delta cannot affect the binding check.** v2 and v4 placement tables are byte-identical through step 1100,
  and the worst terminal check (step 1000) comes before the hold engages (update 1107). After it engages, v2 improves
  the fit (rms miss to target .0061 vs .0153) but stays at comp_ks ~.044, 2.1×τ. `placement_radial_centred` is inert
  in 1-D.
- **Diagnosis** ([`v5-verify/diagnosis.md`](v5-verify/diagnosis.md)):
  - The placement target table T is attainable and passes the gates (step 1200: comp_ks .0074/.0131/.0072).
  - The served G(c) misses T by a coherent per-component location offset of about .004–.009 that changes sign
    between observations.
  - The Laplace cusp (peak pdf 4.55) and the narrow normal turn that offset into a KS error of 2–3×τ.
  - Headroom above the 256-row floor is small (τ = 2.13× the comp_ks floor); v2 sits 5.1 rows over on the Laplace,
    against about 1.9 allowed.
  - Measured: the base G step (lr .0135, not annealed) is about 13× the fit step and does not see T.
  - Hypothesis H-A, untested: the base step pushes G off T each update, leaving a "tracking floor" the 16 fit steps
    only partly undo.
- **Why the proxy passed and pre-H1 did not.**
  - The proxy has no per-component KS gate, smooth Gaussians only, and τ/floor ratios of 6–10.
  - On pre-H1 those ratios are 1.7–2.1, and the law has a cusp and a hard-edged uniform.
  - v2's narrow-component KS on the proxy (.025–.030) would also fail a .0209 gate.

## Verification ([`v5-verify/`](v5-verify/), one independent verifier per finding)

- **F1 selection, CONFIRMED** ([`selection.md`](v5-verify/selection.md)):
  - recomputed v2's four verdicts from cell files with the frozen scorers;
  - an in-memory re-score of all 164 cells reproduces digest `f7143c48…`.
- **F2 faithful FAIL, CONFIRMED** ([`faithful.md`](v5-verify/faithful.md)):
  - the table and tap hashes, the frozen law, card and receipt, and the recipe all match;
  - attainability holds;
  - byte-identity holds through 1100, with divergence at 1150 and 1200.
- **F3 board and step 7, CONFIRMED** ([`board.md`](v5-verify/board.md)):
  - the hashes match and there are no absolute paths;
  - one `Execution:` line;
  - `--step-c --check` ok with ledger_lines 4, and `receipt_preh1.py --verify` ok;
  - the board rows equal records.json.
  - The ring8-hold PREREQ_FAIL is consistent, not a bug. The hold run trains 2400 steps and anneals from 1440, so at
    update 1200 it is mid-schedule (max_radial_ks .0842 > τ) while the acquire run has finished (.0278).
- **Residuals, all disclosed:**
  - `v5/logs/v4-page.sha256` names the pre-supersession paths. Its hashes equal the superseded copies, but
    `shasum -c` no longer self-verifies.
  - The barrier residual (the orchestrator read the pre-H1 law before the freeze; BARRIER-LOG 1, 4) and the non-blind
    draw (critique I1) are provenance caveats on independence, not on scoring.
  - v2's ring8, g1d and proxy passes are on selection-contaminated tasks (labelled on the board).

## Run notes

- **Order (critique I1):** anchors first (9 anchor cells reproduced their reference fingerprints: g1d ×4, px ×1,
  r8a ×4), then pre-H1 v2, then the 3 pre-H1 references, then the v2 cells, then scoring. 156 carried cells were
  re-scored read only, all VALID.
- **Test logs are not evidence:**
  - `v5/logs/test-syn-run_preh1.log` comes from a synthetic plumbing test (`synthetic: true`).
  - `v5/logs/test-h1-runner-parity.log` is a 100-update runner-parity test.
- **Pre-H1 ledger:** 4 lines, in order v2, t4_nash_v3_placement, t4_nash_v3, unified_v20, all after step C.
- **Grok** cross-checks were unavailable (HTTP 403, credits).

## Recommendations ([`v5-verify/NEXT.md`](v5-verify/NEXT.md))

The pre-H1 identity is now observed, so any recipe tuned after this readout cannot count it as an untouched check
(K3). Retuning the hold is ruled out on the evidence as well: the hold only moves along a tracking trade-off.

1. **Recommended: r3 = the BA arm as a declared preset plus a fresh pre-registered pre-H2.**
   - `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` + `{lr_floor: .01, network_lr_floor: .01}`. This anneals the
     base lrs with the fit, needs no new code, and is the dev arm BA as observed.
   - On stored proxy telemetry, BA's coherent offset is ≤.0030, 3–25× below V2G's.
   - Order:
     1. freeze pre-H2 under a new draw-rule version, with a barrier and an unpredictable post-receipt seed element;
     2. hash ARMS and PREDICTIONS, with one arm;
     3. dev on R8A, G1D, PX and pre-H1 (now a labelled selection task);
     4. v6 selection gating R8A, G1D, PX, PRE1 and PRE2;
     5. run H1 once, only if SELECTED.
   - Cost: about 6 min of dev compute and about 20 min for v6, plus one stage-P cycle.
   - Risk: medium. BA never ran on ring8 or g1d, and its worst proxy offset is about equal to pre-H1's remaining
     headroom. The SPEC-v5 NO_COMPETENT row ([`../v5/SPEC-v5.md`](../v5/SPEC-v5.md) line 574) keeps BA "a separate base-recipe idea" and requires a fresh pre-registered identity for any v6, so this needs an owner decision.
2. **Fallback: a Gauss-Newton placement projection** (a new declared solver capability) plus pre-H2. Structurally
   stronger but high implementation risk. It has never run in a closed loop.
3. **Not recommended: promote pre-H1 to a selection task without a new identity.** This spends H1 with no backstop and conflicts with the SPEC-v5 NO_COMPETENT rule.

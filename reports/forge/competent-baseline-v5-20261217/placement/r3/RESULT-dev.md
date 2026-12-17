# Placement r3 dev round: numerical FAIL on pre-H1, r3 stopped, 2026-12-17 (DIAGNOSTIC; selection-contaminated)

- **Candidate:** `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` + `{lr_floor: .01, network_lr_floor: .01}`.
  - This is a base-schedule change, not a placement revision. G, D and the prior lrs stay at peak for the first 721
    updates (601 on g1d). From update 722 (602) on, they follow a cosine down to 1% of peak at update 1200 (1000).
  - Commit `53e0c1b9d` on `gabehamilton/placement-r3` (local only, not pushed).
- **Pre-registration:** ARMS `545f4660…` and PREDICTIONS `ad17d933…`. `PREREG.sha256` checks clean against the files
  that ran. Seed 0, one run per cell, one arm (R3) plus the damaged control DW.
- **Controls:** K0 PASS and K1 PASS.
  - R3 reproduces v2-dev arm BA bit for bit on the proxy.
  - The prefix-equality checks hold.
  - DW (`placement_sliced_step 0`) FAILs 0/5, as a damaged target must.
- **Verdict:** **FAIL.** Pre-H1 FAILs 3/5 with comp_ks binding; proxy, ring8 and g1d PASS. Under the frozen stop rule
  r3 stops and is published as a numerical FAIL. There is no floor retune, no hold and no seed search.
  - Under owner decision 6 ("P0 only after r3 dev passes"), pre-H2 P0 is **not run** and no pre-H2 law is drawn.
- **Not evidence of competence either way.** All four tasks were already used for selection. The current leaderboard
  (`O/leaderboard.md`, v5: NO_COMPETENT) is unchanged.

## Leaderboard (dev; terminal checks 1000/1050/1100/1150/1200; P = pass)

| cell | verdict | checks | binding metric at terminal checks | τ | v1 (log exceedance; < 1 passes) |
|---|---|---|---|---|---|
| proxy R3 | **PASS** | PPPPP | mix_ks .0054/.0042/.0050/.0049/.0036 | .0221 | .430 |
| ring8 R3 | **PASS** | PPPPP | max_radial_ks .028/.025/.025/.026/.024 | .0366 | .676 |
| g1d R3 | **PASS** | PPPPP, CP95 LCB .994 | std_ratio (≥) | — | .287 |
| **pre-H1 R3** | **FAIL** | **FFPPP** | comp_ks .0230/.0241/.0135/.0135/.0131 | .0209 | **1.193** (step 1050) |
| proxy DW (control) | FAIL, as required | FFFFF | comp_w1_rel | — | inf |

How pre-H1 compares with the earlier candidates. All three ran on the same task and checks; the first two rows come from
the v5 selection records.

| candidate | pre-H1 | comp_ks at terminal checks | comp_w1 (τ .0508) |
|---|---|---|---|
| `t4_nash_v3_placement` (v4 preset) | FAIL 0/5, v1 2.32 | .034–.057 | fails at 3/5 |
| `t4_nash_v3_placement_v2` (v5 candidate) | FAIL 0/5, v1 2.32 | .043–.057 | fails at 4/5 |
| **`t4_nash_v3_placement_r3`** | **FAIL 3/5, v1 1.19** | **.023/.024 then .013** | **passes 5/5 (≤ .0423)** |

## Predictions (frozen in PREDICTIONS.json)

| id | claim | p | outcome |
|---|---|---|---|
| PX | proxy PASS 5/5, mix_ks ≤ .0055 | .97 | CONFIRMED |
| R8 | ring8 PASS 5/5, max_radial_ks ≤ .030 | .60 | CONFIRMED |
| G1D | g1d PASS, LCB ≥ .99 | .70 | CONFIRMED (.9941) |
| PRE | pre-H1 PASS 5/5 (uncertain) | .40 | **FALSIFIED** (3/5) |
| PRE-offset | laplace and normal \|offset\| ≤ .0035 at 1000–1200 | .55 | CONFIRMED (max .0033 laplace, .0027 normal) |
| DW | damaged control FAIL 0/5 | .99 | CONFIRMED |
| overall | all four gating cells PASS | .25 | **FALSIFIED** |

The pre-registered label rule gives: *"pre-H1 fails with offsets within .0035: not the coherent offset (shape or
other)."*

## Explanation

- **The anneal removes most of the error.**
  - comp_ks falls from 2.1–2.7×τ (v5 candidate) and 1.6–2.7×τ (v4 preset) to 0.63–0.65×τ at checks 1100–1200, which is near the 256-row floor (≈ .0098).
  - comp_w1 passes at every terminal check.
  - The per-component offset falls from about .004 at 1000/1050 to ≤ .0006 at 1100–1200. The residual rms (shape)
    falls from .0006–.0016 to about .0005 or less (worst .00051).
  - The diagnosis from v5 was a coherent tracking offset kept alive by a base lr that never anneals. That diagnosis is
    largely borne out: once the lr is low, the served table is close to its target.
- **Why it still fails: a post-hoc, single-path reading (DIAGNOSTIC, not pre-registered).** The first two terminal
  checks fall in the middle of the anneal.
  - With the cosine from update 720 to 1200, the base-lr multiplier is about .38 at check 1000, .23 at 1050, .11 at
    1100, .04 at 1150 and .01 at 1200. These values are computed from `learning_rate_scale`, and the telemetry
    base_lrs match them.
  - Pre-H1 misses at 1000 (1.10×τ) and 1050 (1.16×τ), when the multiplier is .23–.38. It passes from 1100 onward
    (≤ .11).
  - lr level alone does not separate pass from fail. Steps 800–900 fail badly at a multiplier of .69–.93 (comp_ks
    .068–.110), but step 950 passes (.0173) at about .54. On this one path, the 1000 and 1050 misses look like path
    fluctuation at a mid-anneal lr. No lr threshold is established.
  - The gate requires all five terminal checks, so a single mid-anneal miss is enough to fail.
- **What the label does and does not mean.**
  - "Not the coherent offset" is exact for the two components the prediction named: laplace .0033 and normal .0027,
    both ≤ .0035.
  - The uniform component, which the prediction did not include, had offsets of .0041 and .0040 at 1000 and 1050.
  - So the misses come from small residual offsets plus shape error during the mid-anneal. They are not a large
    systematic shape defect. This reading is post hoc and DIAGNOSTIC; the frozen label stands as stated.
- **Interpretation limits** (also recorded in `scores/SUMMARY.json`):
  - R3 is v2-dev arm BA, which was chosen on the proxy from ≥ 6 arms, so every cell here is selection-contaminated.
  - It changes the integrated lr, so its gates are not comparable to qualified `t4_nash_v3`-family evidence.
  - One seed-0 path per cell.

## Verification

- K0 PASS: proxy R3 reproduces BA on all 25 checks and all 1200 telemetry rows; the recipe delta is `name` only; the
  base-lr schedule matches the header; served rows equal the scored rows at 24/24 checks.
- K1 PASS: every R3 cell matches its parent prefix up to the first anneal.
  - On ring8 and g1d, the first difference is at update 722 and 602, as expected.
  - On pre-H1, the comparison is per check: checks through 700 are equal, and the first difference is at check 750,
    as expected.
  - The recipe delta is exactly `{lr_floor, network_lr_floor, name}`.
- `PREREG.sha256` verifies.
- The scoring child re-verified 24 tables and 6 shas on pre-H1. The admitted card hashes are bound.
- The v5 pre-H1 ledger is unchanged: 4 lines, sha `d5771982…`.
- The dev observations go to `dev/logs/preh1-dev-observations.jsonl`, 1 line.
- Independent post-run check: `VERIFY-dev.md` (3 verifiers; every finding fixed here). `VERIFY.md` is the pre-run
  readiness check.

## Recommendations

The frozen stop rule rules out retuning under the r3 identity: no other floor, hold or seed. Any further schedule
change is a new candidate. It needs its own declared delta and its own pre-registered dev round, and it inherits the
selection contamination. v5 NEXT.md (line 112) pre-planned "if r3 fails a dev gate, bring option 2 to the owner".
Option 1 below is new evidence-driven input to that same decision, not a replacement for it.

1. **Hypothesis: an anneal that finishes before the terminal window.** This is to be pre-registered, not a finding.
   - On this one path, the three passing terminal checks had a multiplier of .11 or less, but 950 also passed at about
     .54.
   - A candidate whose G/D anneal finishes before check 1000, on the same budget, is a new declared recipe. The
     existing `network_lr_horizon_cap` field can express it with one global value, for example a 950 cap: G/D anneal to
     1% by update 950 and then hold there. The prior keeps its full-budget cosine. No new code is needed.
   - It moves the same schedule knob as r3 and targets a failure seen on a task already used for selection. It would
     therefore carry the selection-contaminated label, need fresh dev predictions, and be confirmed only through the
     fresh pre-H2 law and then H1.
   - Risk: ring8 and g1d have only been tested with the anneal starting at 722 (602 on g1d).
2. **Gauss-Newton projection capability (v5 NEXT.md option 2).** Make placement fit the target in one projected step
   instead of tracking it through SGD. This addresses the offset and shape error directly and does not depend on lr
   timing, but it is a larger build.
3. **Keep pre-H2 stage P built and dormant.** Its law is not drawn. It can serve whichever candidate passes its dev
   round. The DigiCert/drand commitments are recorded, and none has been spent.

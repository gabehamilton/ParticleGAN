# Placement r4 dev round: PASS on all four tasks, 2026-12-18 (DIAGNOSTIC; selection-contaminated)

- **Candidate:** `t4_nash_v3_placement_r4` = `t4_nash_v3_placement_r3` + `{network_lr_horizon_cap: 950}`.
  - This is a base-schedule change, not a placement revision. G and D anneal over min(total, 950): full lr through
    update 571, a cosine from update 572, and 1% of peak from update 951 to the end. The prior keeps r3's full-budget
    cosine (first annealed update 722, or 602 on g1d, reaching 1% at the last update).
  - One value, chosen after observing r3's pre-H1 dev FAIL. No search.
  - Commit `090cfb28b` on `gabehamilton/placement-r4` (base r3 `53e0c1b9d`; local only, not pushed).
- **Pre-registration:** ARMS `70b45ab0…` and PREDICTIONS `7a9a990d…`, frozen in `dev/PREREG.sha256` (`2ae1ee32…`)
  before any dev cell ran. Seed 0, one run per cell, one arm (R4) plus the damaged control DW4.
- **Controls:** K0 PASS and K1 PASS.
  - Every R4 cell, and DW4, equals its r3 cell bit for bit through update 571. Each first differs at update 572, and
    at check 600 (584 on g1d).
  - The per-group base lr matches the declared schedule at every update (max relative deviation 0).
  - The recipe delta vs r3 is exactly `{name, network_lr_horizon_cap}`.
  - DW4 (`placement_sliced_step 0`) FAILs 0/5, as a damaged target must.
- **Verdict:** **PASS.** Proxy, ring8, g1d and pre-H1 all PASS at 5/5 terminal checks; the g1d CP95 LCB is .994. The
  stop rule was not triggered.
- **Not evidence of competence or adoption.** All four tasks were already used for selection, and r4's knob was set
  after seeing r3's dev trajectories. The current leaderboard (`O/leaderboard.md`, v5: NO_COMPETENT) is unchanged.
  Only a fresh law (pre-H2), then H1, can confirm it.

## Leaderboard (dev; terminal checks 1000/1050/1100/1150/1200; P = pass)

| cell | verdict | checks | binding metric at terminal checks | τ | v1 (log exceedance; < 1 passes) | r3 v1 |
|---|---|---|---|---|---|---|
| proxy R4 | **PASS** | PPPPP | mix_ks .0056/.0052/.0040/.0036/.0041 | .0204 | .445 | .430 |
| ring8 R4 | **PASS** | PPPPP | max_radial_ks .028/.025/.025/.026/.024 | .0366 | .685 | .676 |
| g1d R4 | **PASS** | PPPPP, CP95 LCB .994 | std_ratio (≥) | — | .294 | .287 |
| **pre-H1 R4** | **PASS** | **PPPPP** | comp_ks .0204/.0175/.0131/.0136/.0130 | .0209 | **.971** (step 1000) | 1.193 (FAIL) |
| proxy DW4 (control) | FAIL, as required | FFFFF | comp_w1_rel | — | inf | inf |

Correction (2026-12-18, from `verify/numbers.md`): the proxy mix_ks τ is .0203687 (`v5/declarations/api-line1d-proxy-exact.json:529`). The value .0221 in r3's `RESULT-dev.md` and in the r4 PX rationale ("half of tau .0221") is the pre-H1 mix_ks τ. The PX threshold (.011) and its outcome are unaffected; both earlier files are kept as written.

How pre-H1 compares with the earlier candidates. All four ran on the same task and checks; the first two rows come
from the v5 selection records.

| candidate | pre-H1 | comp_ks at terminal checks | comp_w1 (τ .0508) |
|---|---|---|---|
| `t4_nash_v3_placement` (v4 preset) | FAIL 0/5, v1 2.32 | .034–.057 | fails at 3/5 |
| `t4_nash_v3_placement_v2` (v5 candidate) | FAIL 0/5, v1 2.32 | .043–.057 | fails at 4/5 |
| `t4_nash_v3_placement_r3` | FAIL 3/5, v1 1.19 | .023/.024 then .013 | passes 5/5 (≤ .0423) |
| **`t4_nash_v3_placement_r4`** | **PASS 5/5, v1 .971** | **.0204/.0175 then .013** | **passes 5/5 (≤ .0368)** |

## Predictions (frozen in PREDICTIONS.json)

| id | claim | p | outcome |
|---|---|---|---|
| PX | proxy PASS 5/5, mix_ks ≤ .011 | .85 | CONFIRMED (max .0056) |
| R8 | ring8 PASS 5/5, max_radial_ks ≤ .030 | .55 | CONFIRMED (max .028) |
| G1D | g1d PASS, LCB ≥ .99 | .75 | CONFIRMED (.9940) |
| PRE | pre-H1 PASS 5/5 (uncertain) | .50 | CONFIRMED |
| PRE-offset | \|offset\| ≤ .0035 for all three components at 1000–1200 | .55 | CONFIRMED (max .0020, uniform at 1000) |
| DW4 | damaged control FAIL 0/5 | .99 | CONFIRMED |
| overall | all four gating cells PASS | .20 | CONFIRMED |

The pre-registered label rule gives: *"consistent: r4 (G/D anneal capped at 950) passes all four dev selection tasks
(DIAGNOSTIC; selection-contaminated; one seed-0 path; not adoption evidence)."*

## Explanation

- **The pre-H1 pass is narrow.** At check 1000, comp_ks is .020417 against τ .020874: 2.2% below the line (v1
  .971). The other four terminal checks have margin (≤ .84×τ). The cap was chosen after seeing r3 miss checks 1000 and
  1050 on this same seed-0 path, and the paths diverge from update 572. So this shows that r3's relapse at 1000/1050
  did not recur on this path. It is not a robust margin and not a confirmation.
- **What differs at the terminal checks (post hoc, DIAGNOSTIC, not pre-registered).**
  - G/D are held at 1% of peak from update 951, so their multiplier at checks 1000–1200 is .01. Under r3 it was
    .38/.23/.11/.04/.01. The prior's multiplier is the same in both (.38/.23/.11/.04/.01). The values come from
    `learning_rate_scales` (a check's last update uses k = check − 1), and the telemetry base lrs match at all 1200
    updates.
  - Pre-H1 comp_ks at 1000/1050 fell from .0230/.0241 (r3) to .0204/.0175. At 1100–1200 it is unchanged (.013–.014,
    above the 256-row floor of about .0098).
  - At 1000, the per-component offsets fell from .0033/.0019/.0041 (laplace/normal/uniform, r3) to .0006/.0015/.0020;
    at 1050 they are ≤ .0011 and have flipped sign. The residual rms at 1000 is .0010–.0017, and ≤ .0004 from 1100.
  - This is not a clean mechanism. At 600–950, r4's offsets are not smaller than r3's: the worst component is .0086
    at 650, .0111 at 700 and .0130 at 750, against r3's .0016, .0057 and .0057. comp_ks fails at every check from 600
    to 900 in both runs, and r4 is worse than r3 at 650 and 750. On one seed the 1000/1050 difference cannot be
    separated from path noise, and no arm varies the prior lr with G/D fixed. Which lr drives the remaining error is
    unknown, as the frozen PRE rationale said.
- **The other tasks.**
  - Proxy: r4 passes every check from 600; r3 failed 700 and 900. Terminal mix_ks is similar.
  - ring8: terminal values match r3's to about .0001 (.0278/.0252/.0251/.0258/.0242 vs .0280/.0253/.0252/.0259/.0242)
    after different paths: r4 fails 600–700, passes 750–850 and fails 900/950; r3 passed 650 and failed 700–950. On
    this path, when G/D reach the floor does not show up in the terminal metric. What sets the terminal level is not
    identified: the prior and the placement-fit schedules are both common to r3 and r4.
  - g1d: every check from 625 passes in both. Per-check max_e differs from r3 by .043 at check 667 and by ≤ .0072 at
    every other check from 625 (largest at 834); the LCB is .9940 vs .9941.
- **Interpretation limits** (also recorded in `scores/SUMMARY.json`):
  - R4 is r3 (= v2-dev arm BA, chosen on the proxy among ≥ 6 arms) plus one knob set after seeing r3's dev FAIL.
    Every cell here is selection-contaminated, and the pre-H1 pass is on the very task that motivated the knob.
  - The integrated G/D lr is smaller than r3's (multiplier sum 764.9 vs 962.9 on 1200-update tasks, ratio .794;
    .951 on g1d). Its gates are not comparable to qualified `t4_nash_v3`-family evidence and cannot fill matched
    comparison cells.
  - One seed-0 path per cell.

## Verification

- K0 PASS: proxy R4 and DW4 equal r3 `proxy__R3` and `proxy__DW` through update 571 and check 550, first different at
  572 and 600; base lr exact on every update; served rows equal scored rows; the scorer replay reproduces r3's
  SUMMARY and archived score records exactly; 34 reference files bound by sha256.
- K1 PASS: ring8, g1d and pre-H1 R4 equal their r3 cells through update 571, first different at update 572 and check
  600 (g1d 584). Pre-H1 is compared per update as well as per check, which is stricter than r3's check-only
  comparison (HARNESS.md Q1; kept as recommended).
- `PREREG.sha256` verified before every launch.
- The v5 pre-H1 ledger is unchanged: 4 lines, sha `d5771982…`. The r3 dev ledger is unchanged: 1 line, `357e418f…`.
  The r4 dev observation went to `dev/logs/preh1-dev-observations.jsonl`, 1 line.
- Build and harness review: `build/BUILD.md`, `HARNESS.md`, `review/FIX.md` (14 findings; 13 fixed, 1 reworded).
  Independent post-run check: `verify/{numbers,explanation,faithful}.md` (3 Claude verifiers) plus a Grok cross-check of the reading. Their corrections are applied here: the proxy τ, the headroom figure, the g1d difference, and two overstated causal readings.

## Recommendations

1. **Rebind pre-H2 stage P to r4 and run P0 (approved by the owner 2026-12-18; in progress).** Stage P was built
   dormant to serve whichever candidate passes its dev round; its law is not drawn and its commitments are unspent. P0 would bind r4 `090cfb28b`, ARMS `70b45ab0…` and PREDICTIONS `7a9a990d…`; then
   the P1 draw, P2–P4, the v6 harness and run. H1 stays behind a SELECTED and separate owner approval.
2. **Expect a real chance of failure on the fresh law.** The pre-H1 margin at check 1000 is 2.2%. A fresh-law FAIL
   would be a faithful numerical result for r4; it would not license another cap value under the r4 identity.
3. **Gauss-Newton projection capability (v5 NEXT.md option 2; a new capability, needs owner approval)** stays the structural alternative. It is insurance, not a finding of this round: it targets the
   offset and shape error directly and would not depend on lr timing. It can be designed in parallel without touching
   r4's evidence.
4. **No further schedule knobs under r4.** Any other cap or floor is a new candidate with its own pre-registered dev
   round and the same contamination labels.

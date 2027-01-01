# Goal condition 4 (Forge calibration): BLOCKED (2026-12-31)

Status: chosen by the owner in chat, 2026-12-31; recorded by Claude, not owner-signed. Written after v8 attempt 1 was
CONFIRMED, so it is post-observation. It changes no condition, gate, claim or earlier file. Nothing was run for it.

**Condition 4 is BLOCKED: not met, not failed, not waived. The goal stays open with conditions 1-3 met.**

## Why it cannot be met for `t4_nash_v3_placement_r5`

1. **No screen.** Forge calibration tests whether a cheap screen predicts an independent, more expensive reference. v8 has
   no such screen. Its six dev tasks took r5 1,982 s and the three fresh laws 183 s; `criteria-v1` allows a screen at
   most 10% of the reference cost and at most 900 s.
2. **Wrong prior for the criteria.** `criteria-v1` accepts only a learned MoG prior (`require_new_mog_cohort`, checked in
   `experiments/forge/calibration.py`). r5 resolves to `prior_kind: particles`. With a MoG prior it is another recipe.
3. **No Forge receipts.** The v8 hosts are not Forge tasks, and the reducer reads only Forge attempts.

The dev tasks would also be a poor screen: r4 passed all six, then failed H1 and 10 of 20 practice laws.

## Error rates from saved runs (context, not calibration)

Source: `v8/practice/A/scores-*.json`, 20 public-seed laws, seed 0.

| Recipe | Practice laws passed | 95% interval (Clopper-Pearson) | Chance that 3 laws drawn from these 20 all pass |
|---|---|---|---|
| `t4_nash_v3_placement_r4` | 10 of 20 | 27% to 73% | 10.5% |
| `t4_nash_v3_placement_r5` | 19 of 20 | 75% to 99.9% | 85% |

Averaged over check timing r5 would pass about 17.4 of 20, which gives about 66% for three laws. These are two related
recipes on one law family. They are not a population error rate, and no threshold was set before they were seen, so they
carry no PASS or FAIL.

## What would unblock it

A separate, pre-registered study: a declared cheap screen, an independent reference, new criteria that admit a particle
prior, at least three recipes (one reference-positive, two negative), and the v8 tasks registered in Forge. It would
calibrate that screen. It would not change attempt 1 or certify r5.

# What closes the competent-baseline goal (2026-12-28)

Status: APPROVED by the owner as written, 2026-12-28 (answered in chat; recorded by Claude, not owner-signed). Written before v7's R0 receipt, so before any v7 candidate or result exists.
It changes no v7 file, outcome name or claim ceiling. It is a separate rule, read after v7.

## The goal closes only if one recipe meets all four

1. **v7:** the v7-selected candidate reaches `H_CONFIRMED` (pre-H and H both COMPLETE PASS).
2. **Current master:** the same declared recipe delta, as one preset on an upstream master commit named before its first
   run, passes all five v6.1 gating tasks (ring8 acquire, gaussian1d, line1d proxy, pre-H1, pre-H2). Same task, data,
   initialization, budget and gates; sustained pass; gaussian1d also robust (95% lower bound >= .90); seed 0; one run
   per cell. Merging upstream is not required.
3. **New holdout on master:** drawn after that port is committed (commit, then draw, as v7), run once, PASS. v7's laws
   are spent and do not count.
4. **Calibration:** accepted calibration for the gates used, as EXPERIMENTATION.md defines it (verified report, frozen
   criteria, compatible evidence).

## Limits

- `t4_nash_v3_placement_r4` cannot close the goal. It failed H1; its v7 cells are calibration only.
- A numerical FAIL at any step ends that recipe's attempt: no retune or rerun under the same identity.
- BLOCKED, INVALID, ERROR or unmeasured is neither a pass nor a fail; the goal stays open.
- Changing these conditions needs a new dated note written before the results it would affect.

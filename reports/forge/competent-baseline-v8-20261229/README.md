# Competent baseline: protocol v8, attempt 1 (snapshot 2026-12-29)

**CONFIRMED.** `t4_nash_v3_placement_r5` passed six of six dev tasks, then three of three fresh laws whose seeds did not
exist when the recipe was fixed (timestamp 2026-12-29T21:04:13Z). Goal conditions 1-3 are met.
**Condition 4, Forge calibration, is BLOCKED (not met, not failed, not waived), so the goal is not closed:**
[why, and the error rates from saved runs](goal/GOAL-CONDITION-4-BLOCKED-2026-12-31.md).

Recipe: branch `gabehamilton/placement-on-master`, commit `413e8037d` (upstream 0.20.1 plus the placement port).
r5 = r4 plus gap levels, with the prior and placement-fit learning-rate horizons capped at 950.

| Evidence | Result |
|---|---|
| Dev, 6 tasks | 6 PASS (1 of at most 12 dev recipes used) |
| Practice laws, set A (public seeds, not confirmation) | r5 19 of 20; r4 10 of 20 |
| Attempt 1, fresh laws 1 / 2 / 3 | PASS 5/5 each; worst `comp_ks` .484 / .565 / .549 of the limit |

Limits: seed 0 only, one three-component 1-D law family. Not superiority over another recipe, default adoption or a known
error rate. Averaged over check timing, r5 would pass about 17.4 of the 20 practice laws: its late updates still jitter.
One planning agent opened a sealed file; see "Seal disclosure" in the protocol.

- [leaderboard.md](leaderboard.md): the one current board. [v8/PROTOCOL.md](v8/PROTOCOL.md): claim, steps, labels.
- [v8/attempts/1/](v8/attempts/1/): commitment, timestamp token, laws, cards, per-check scores, run receipts.
- [v8/practice/A/](v8/practice/A/), [v8/dev/](v8/dev/): practice laws and scores; dev scores; the r4 replay on the port.
- [goal/](goal/): the goal-closing rule, its token, its amendment and the condition 4 note.

Check the timestamp from this folder:

```
openssl ts -verify -data v8/attempts/1/commit.json -in v8/attempts/1/commit.tsr -CAfile goal/tsa-ca-digicert-trusted-root-g4.pem
```

Each law's seed is `sha256(sha256(commit.json) || sha256(commit.tsr) || byte i)`, for i = 1, 2, 3.

Left out: score tables, checkpoints, GIFs, practice and dev run folders, logs, and the older harness files that `v8/bench.py`
imports. `commit.json` lists the sha256 of each harness file. The driver therefore does not run from this copy.

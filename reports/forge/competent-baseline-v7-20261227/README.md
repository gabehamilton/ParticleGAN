# Competent baseline: v7 workstream (snapshot 2026-12-27)

**Superseded by [v8](../competent-baseline-v8-20261229/README.md) on 2026-12-29; v7 was never run.** The text below is as written.

State: **no competent baseline yet.** `t4_nash_v3_placement_r4` passed the five selection gates and failed the H1
confirmation (4/5). v7 is built (460 itests) and **nothing has been run**.

The live v7 files are outside Git, in a local `outputs/competent-baseline/` folder (local paths in this copy are shortened to `/path/to`).
The harness runs from there; `v7/` here is a copy without logs. This branch sits on r4 (`090cfb28b`), the checkout v7 binds.

- [leaderboard.md](leaderboard.md): copy of the one current board (v6.1 plus the H1 row).
- [results/](results/): r4 dev, v6.1 selection and H1 reports.
- [v7/SPEC-v7.md](v7/SPEC-v7.md), [v7/ERRATA-v7.md](v7/ERRATA-v7.md), [v7/BUILD-v7.md](v7/BUILD-v7.md): design, owner sign-off, build.

Before R0: owner acceptance of ERRATA E1-E76. The H-host check is done ([v7/H-HOST-CHECK-item10.md](v7/H-HOST-CHECK-item10.md)).

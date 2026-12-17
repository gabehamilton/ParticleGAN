# Build-phase brief (read after ../BRIEF.md, DESIGN-BRIEF.md, DECISION.md, OWNER-DECISIONS-placement-2026-12-16.md)

Owner decisions: D1 accept fit mode (labelled); D2 accept the radial step and mean shift (declared); D3 build on the
03ab6ad13 lineage (from 389cb886d) with a PR to develop; D4 exact verdicts in the next-selection runners, Forge
idea + study as declaration and screen; D5 a NEW scored proxy 1-D table identity, GATING for every candidate, frozen
before any candidate runs; D6 run ring8-hold as non-gating.

## Track 1: capability branch
Worktree W/wt-placement, branch gabehamilton/placement-target-table at 389cb886d. Implement DECISION.md section 2
(fields incl. placement_shift_rows, construction-time guard, telemetry, state/RNG, tests 2.6 incl. the 1-D zero-sigma
table plumbing test, docs 2.7) and the Forge declaration in section 3 (idea + study JSON under configs/forge/,
validated by the repo's own Forge commands/tests). Add the proto-A durable finding to reports/forge/problems.md if
the repo's process says so.
NUMERICS FREEZE: t4_nash_v3_placement on the final commit must reproduce dev/B-target-table/cells/389cb886d/ 25/25
ring8 table_sha256 and 25/25 g1d draws_sha256, and t4_nash_v3, minimal and unified_v20 must reproduce the v3 hashes.
Use the dev loop (DESIGN-BRIEF.md) with outputs under O/placement/dev/build/. No other configuration may be measured.
If a required change breaks the freeze, STOP and report it; do not tune to recover.

## Track 2: next-selection harness + proxy identity (O/v4, new directory)
Port O/v3 (lib, run, selection, declarations, admission, controls, tests, SPEC-A) to O/v4 without editing O/v3.
- MASTER becomes a declared, verified checkout. Read it from the policy, check `git rev-parse HEAD`, a clean tree,
  and that `particlegan.__file__` resolves inside it. The candidate checkout is the capability-branch commit, which
  contains all 38 master presets unchanged plus t4_nash_v3_placement.
- Fix the six PR #2 gaps (README "Known gaps" of reports/forge/competent-baseline-v3-20261215 in W/wt-v3-report):
  - check card bytes against the frozen manifest;
  - check each receipt's case, seed, budget and steps against its card;
  - require digests, and make a mismatch INVALID;
  - take the H1 lock only after a verified SELECTED record, and record the selection digest;
  - exit nonzero on NO_CELL, using a fresh attempt dir.
- Candidates: the 38 v3 presets plus t4_nash_v3_placement.
  - v3 ring8/g1d/hold cells for the 38 are CARRIED, bound by sha to O/v3/selection/records.json and the cell files.
  - Anchors t4_nash_v3, minimal and unified_v20 are re-run on the candidate checkout and must match v3 hashes, or
    the set is INVALID.
- Proxy identity (new id, e.g. `api-line1d-proxy-exact`):
  - Host shape: match the H1 card's host block, read ONLY O/v3/declarations/api-line3-shapes-exact.json `host`:
    1-D, zero-sigma 256-row particle table, task-owned arch/init/budget/cadence. Reuse O/v3/lib/h1_host.py structure.
  - Law: DELIBERATELY DIFFERENT from H1. Do not read O/v3/lib/line3_law.py or any H1 reference/witness/derivation.
    Declare why it is a fair 1-D test: multimodal with unequal widths, or asymmetric.
  - Thresholds: from a witness plus defect constructions, using the v3 admission machinery (gap_v3, admission), as
    for ring8.
  - Controls: semantic controls, and an attainability fit of the host generator to the witness.
  - No candidate preset may be run on it before its card and manifest are frozen. Plumbing tests use fixtures only.
- Selection rule: competent means passing every gating identity (ring8 exact sustained, g1d robust, proxy exact
  sustained). Keep the v3 rank and selection logic otherwise. H1 stays run-once.
- Deliver: O/v4 with code, tests (all passing), SPEC-B.md (what changed vs v3 and why), and a FREEZE-PLAN.md with
  the exact commands to freeze declarations, run proxy admission, run the selection queue and score. Do NOT freeze,
  do NOT run the selection, do NOT run H1. The main session does that after review.

## Shared rules
AGENTS.md boundaries. Seed 0. No seed searches. Never modify O/v3, W/wt-master-0181, W/wt-develop or the
proto worktrees. Never block more than 4 min in one Bash call (use run_in_background and poll). At most 4 concurrent
CPU cells per track.

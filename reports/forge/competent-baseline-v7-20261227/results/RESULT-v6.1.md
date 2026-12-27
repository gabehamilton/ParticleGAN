# RESULT-v6.1: SELECTED `t4_nash_v3_placement_r4` (scope-corrected, post-observation)

**Outcome:** PRE2_CONFIRMED (v6.1, scope-corrected, post-observation). r4 passes the five gating identities on
checkout 090cfb28b at seed 0. This makes r4 **eligible to ask for H1, nothing more**. It is not a qualified competent
baseline and is not qualification, adoption or default-recipe evidence.

- **v6.1 records:** [`v6.1/selection/records.json`](../v6.1/selection/records.json), sha256 `1d43cb42…`, selection
  digest `5c0dd229…`. They are byte-identical to the copy the 34 tests checked.
- **v6 stays INVALID**, byte for byte: [RESULT-v6.md](RESULT-v6.md), records sha256 `da69ba89…`, digest `ad9c31b4…`.
  The run is archived by `v6/archive/MANIFEST-v6-INVALID.sha256` (`8ba5c9b4…`), and the archive check still prints 0.
- **Owner decision:** option B, [OWNER-DECISION-v6.1-2026-12-19.md](../v6/diagnosis-r8h/OWNER-DECISION-v6.1-2026-12-19.md)
  (sha256 `728b493b…`, DigiCert timestamp 2026-12-19 05:42:39 UTC).

## What v6.1 changed (one rule)

v6 required r4's R8H `batch_sequence_sha256` to equal the parent's. The parent's R8H cell stopped at the hold
prerequisite at update 1200, as did all 37 R8H cells in v3–v5. r4 is the first to complete the hold, at 2400 updates.
The hash is a running chain over consumed batches, so any successful run was certain to mismatch.

The new rule:
- **Same length:** exact equality, as in v6.
- **Different lengths:** all three conditions must hold.
  - (a) The host-stream source shas are identical.
  - (b) A data-only regeneration to the reference length reproduces the frozen reference (`07e514b7…` at 1200).
  - (c) The same chain continued to r4's length reproduces r4's hash (`4ae73096…` at 2400).

r4's R8H meets (a), (b) and (c), and both `final-state.pt` RNG states agree. Every other v6 control and record is
carried unchanged. Controls that must FAIL, and do (BREACH):
- a seed-1 stream;
- swapped batches before update 1200 and in updates 1201–2400;
- a foreign batch at update 1200 and at update 1201;
- a source-sha mismatch;
- the same length with a different hash;
- a changed reference together with its receipt.

With no correction applied, the code reproduces the v6 selection exactly.

## Leaderboard (v6.1 page; preview only, not yet current)

| r4 identity | Gating | v6.1 cell | v1 |
|---|---|---|---|
| R8A ring8 acquire | yes | COMPLETE PASS (dev replay EQUAL) | .685 |
| G1D gaussian1d | yes | COMPLETE PASS (dev replay EQUAL) | .294 |
| PX line1d proxy | yes | COMPLETE PASS (dev replay EQUAL) | .445 |
| PRE1 pre-H1 | yes | COMPLETE PASS (dev replay EQUAL) | .971 |
| PRE2 pre-H2 | yes | COMPLETE PASS, 5 terminal passes | withheld |
| R8H ring8 hold | no | COMPLETE PASS (v6: INVALID; corrected by the v6.1 rule) | .923 |

- **PRE2 calibration (verdict only, no selection value):** `t4_nash_v3_placement_v2` FAIL, `t4_nash_v3_placement`
  FAIL, `t4_nash_v3` FAIL, `unified_v20` FAIL. The pre-registered reading for "r4 PASS × references all FAIL" is:
  r4's PRE2 PASS stands, and on this one path the law separates r4 from the references.
- **Carried field:** the 40 v5 candidates are re-scored read only and not ranked against r4. None is competent, and 3
  are INELIGIBLE.
- **Current page:** the v5 page (`leaderboard.md` `12350213…`) stays current until you accept v6.1. The v6.1 page
  preview is at `/tmp/v61-board.md`, sha `c770634f…`. The page states that R8H is non-gating and that
  `selection.competent` is the ranking code's internal field (the candidates that pass the five gating
  identities), not a competent-baseline claim. These presentation notes were added after Grok's second opinion
  (`v6.1/GROK-RESULT-v6.1.md`); the records are unchanged.

## Why it passed, and how far that goes

- **Replays, not new evidence:** R8A, G1D, PX and PRE1 are deterministic replays of r4's dev cells (all four EQUAL).
  They were selection tasks for r4 and add no new evidence.
- **PRE2 is the only untouched gate.** It was drawn from a drand beacon, admitted, frozen before r4 ran, and run
  exactly once.
- **The 950 cap took effect** in every r4 cell, by a check declared before step C and DigiCert-stamped: the first
  difference from the parent is at check 600, or 584 on G1D. The negative control (the parent against itself) reads
  NOT_ACTED.
- **The pre-H1 margin is thin:** 2.2% on one seed-0 path (statement 3).

## Disclosures

- **Post-observation:** the v6.1 rule was written after every v6 gating verdict was seen. That is weaker than a
  pre-registered rule. The change is narrow: one non-gating integrity check, and no numerical verdict changed.
- **Values seen early:**
  - The orchestrator printed the R8H v1 (.92) while locating the breach.
  - Agents that ran the v6.1 tests saw the v6.1 outcome before the real run, because the tests score the real v6
    records.
- **Barrier incident:** the subagent that wrote RESULT-v6 printed r4's PRE2 v1 into its own tool output while
  inspecting records. Source: that agent's own report in workflow `wf_ffe7e9b4-950` (session journal, outside this
  tree). It is in no file, page or report, and the orchestrator has not seen it. Treat the "PRE2 v1
  withheld" rule as touched at that one point.
- **H1 scope:** H1's law is undisclosed except the uniform-component mean and sd band reported in the pre-H2 card's
  fairness field.
- **Carried over from v6:** the step-B review notes (availability, PRE2 sidecar gap, plumbing residuals, barrier
  scope) carry over unchanged. See [RESULT-v6.md](RESULT-v6.md).

## The five statements (owner note lines 35-47, verbatim)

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

Under the owner decision, a v6.1 SELECTED stands in for "the v6 rule" in statement 5, for H1 eligibility only.

## Recommendations

1. **Accept v6.1 as the current page** with an acceptance file that names the records sha `1d43cb42…`. Then run
   RUN-v6.1 step 4, which moves the v5 page byte for byte to `superseded/`.
2. **H1:** first build and review a v6.1 H1 entry point (the v6 gate refuses v6.1 records), then run it with a
   separate owner approval file that names r4 and `1d43cb42…`. H1 is the next untouched evidence for r4.
3. **Future rounds:** pin stream references to a value that does not depend on where a run stops (the chain at a
   fixed update), and add a step-B control showing that a COMPLETE run can satisfy its reference.
4. **Do not retune or adopt r4** on this evidence (statements 1–5). The R8H PASS is non-gating, one path, and admitted
   by a post-observation rule.

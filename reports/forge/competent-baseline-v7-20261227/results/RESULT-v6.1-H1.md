# RESULT-v6.1-H1: r4 H1 confirmation — COMPLETE FAIL (2026-12-19)

**Outcome:** `t4_nash_v3_placement_r4` was not confirmed on H1 (`api-line3-shapes-exact`) at seed 0. The cell is COMPLETE
with verdict FAIL: 4 of 5 terminal checks passed, v1 `[0.0, 1.143]`, and the scorer reported no validity problems. This
is a scorer-valid, faithful numerical FAIL. It licenses no retune under the r4 identity. There is no retry without a new
owner decision file (the approval's terms), and none is recommended. The competent-baseline goal is still open.

This file adds to [RESULT-v6.1.md](RESULT-v6.1.md) and does not change it. That report is pinned at sha256 `9b2a0b9b…` by
the stamped owner accept file, so it stays byte for byte. Its "preview only, not yet current" heading and its
recommendations 1–2 are now historical: the v6.1 page was accepted, and H1 has run.

## Provenance

| Item | Value |
|---|---|
| Owner approval | `v6.1/owner/OWNER-APPROVAL-H1-v6.1-2026-12-19.md`, sha256 `99bfa4c2…`; DigiCert `.tsr` 06:40:37 UTC |
| Entry point readiness | `v6.1/h1/VERIFY-h1.md`: PASS. In the BUILD-h1 "Review fixes" table, every finding from the three reviews (correctness, compliance, Grok) is fixed or declined with a reason. F10 is declined; correctness id 3 is fixed as a recorded residual risk. |
| Pre-run checks (orchestrator) | file shas equal VERIFY-h1's; H1 suite 85/85, v6.1 suite 35/35; v6 archive check 0; preflight ok. The preflight wrote only its two wrapper-log lines. |
| Executed path | The v6 runner `v6/harness/run/run_h1.py` (`fad57531…`, bound by step C; the file is unchanged). It was invoked through the reviewed v6.1 wrapper `h1/h1_v61.py` (`ddbccf58…`). The wrapper rebinds run_h1's selection gate, cell writer, lock schema, retry rule (no retry) and approval record. |
| Scorer | `h1/score_h1_v61.py` (`d4e5f9cc…`), which calls the v6 cell scorer with the bound runner sha |
| Recipe | resolved on the clean checkout `090cfb28b`; `resolved_recipe_sha256` `45a9c2c6…` is cited in `h1-records.json` for later audit (there is no frozen reference for it) |
| Timing | launched 07:56:29Z; preflight about 20 s; lock `started_utc` 07:56:49Z; wrapper `done` 07:57:20Z (about 31 s of run); 25 checks recorded |
| Lock | `v6.1/confirmation/H1-RUN-LOCK.json`, schema `v6.1-h1-run-lock-v1`, 1 attempt, COMPLETE |
| Cell | `v6.1/runs/api-line3-shapes-exact/t4_nash_v3_placement_r4/cell.json`, sha256 `f1b81af9…` |
| H1 records | `v6.1/confirmation/h1-records.json`, sha256 `7b5a3401…`. The withheld full scorer record is bound as `016ab98f…`. |
| Selection | `v6.1/selection/records.json` still `1d43cb42…` |
| Current page | `leaderboard.md` `50912dd6…`, `leaderboard.json` `9d3a71f0…` (the v6.1 page plus the H1 row, its citation and a licenses-line update) |

Post checks: v6 archive check 0; one H1 row on the page; no H1 lock in the v6, v5, v4 or v3 `confirmation/` dirs; v5
pre-H1 ledger still 4 lines (`d5771982…`).

## Leaderboard (current page, r4 confirmation block)

| r4 identity | Gating | Cell | v1 |
|---|---|---|---|
| R8A ring8 acquire | yes | COMPLETE PASS | .685 |
| G1D gaussian1d | yes | COMPLETE PASS | .294 |
| PX line1d proxy | yes | COMPLETE PASS | .445 |
| PRE1 pre-H1 | yes | COMPLETE PASS | .971 |
| PRE2 pre-H2 | yes | COMPLETE PASS, 5 terminal passes | withheld |
| R8H ring8 hold | no | COMPLETE PASS (v6.1 post-observation correction) | .923 |
| **H1 line3 shapes** | **confirmation** | **COMPLETE FAIL, 4 terminal passes** | **1.143** |

**PRE2 calibration references.** `t4_nash_v3_placement_v2`, `t4_nash_v3_placement`, `t4_nash_v3` and `unified_v20`
all FAIL in the v6.1 records (see RESULT-v6.1). These are calibration only, not a comparison with r4. Their optimizer
budgets are not comparable to r4's, and they carry no selection value (statements 2 and 4).

**How to read v1.** v1 is the worst of the last five post-update checks.
- Its first element is 0 when the check is valid and passes its structural (`==`) gates.
- Its second element is the largest class-aware gate exceedance: 0 at the gate's zero point, 1 at its threshold τ.
  The scale depends on the gate class.
- A check passes its joint gate when the key is `(0, e)` with `e ≤ 1`. Under the exact rule, PASS needs all five
  terminal checks to pass.

H1's worst terminal check is valid and structurally right, but its largest exceedance is 1.143 > 1, so it fails at
least one gate. The number of failing gates, which gates they are, and their class are not published.

**Withheld.** The full scorer record holds the binding gate, the per-check metrics and U. `h1-records.json` binds that
record by sha256 and does not publish it. The H1 law, card and host files are unread. The only thing known about the
H1 law is the uniform-component mean and sd band already disclosed in the pre-H2 card's fairness field.

## What it means

- **The SELECTED → H1 chain ended in FAIL.** The PRE2_CONFIRMED label is now historical: it records that r4 passed
  the five gating cells. r4's H1 eligibility is used up, and r4 is not eligible for anything further. It is not
  confirmed on H1 and not a competent baseline. It was never qualification, adoption or default-recipe evidence.
- **Stale by design on the page and records.** These were written before H1 ran:
  - the outcome headline ("SELECTED … H1-eligible only");
  - `selection.competent` = [r4], the ranking code's internal field;
  - the `selection.h1` text.

  They are carried byte for byte. Only the licenses line, the H1 row and the H1 citation record the run.
- **One path, one miss.** On the held-out line3 law, the worst of five terminal checks fails its joint gate. r4's
  pre-H1 dev margin was flagged as narrow beforehand (statement 3: 2.2% at check 1000). But PRE2, also a fresh law,
  passed 5 of 5, and this FAIL does not show that the narrow margin caused it. One seed-0 path cannot separate a near
  miss from a systematic gap. A seed sweep to find out is ruled out (no seed experiments).
- **What the FAIL rests on.** It rests on scorer validity: the cell is COMPLETE, there are no validity problems, the
  lock and cell are bound into `h1-records.json`, and the board re-derived that file byte for byte before publishing.
  The run took one attempt under a run-once lock. Preflight checked the stamped approval and its `.tsr` before the
  lock, as RUN-h1 step 2 lists. Nothing was repaired, retried or re-labelled.

## Disclosures

- **Read before publication:** only status, verdict and terminal passes, as the approval allows: the wrapper log, the
  lock's status and check count, and the scorer summary fields. v1 was first read on the published page.
- **After publication:** `h1-run.stdout` (3 lines) was grepped, not read in full. It had no
  error/traceback/exception matches. Its two "warn" lines are a `torch.jit.script` FutureWarning. The runner log was
  not opened.
- **Untested before the one shot (VERIFY-h1 residuals):**
  - the real `h1_host`, H1 law and card admission, and `exact_run`;
  - the scorer's served-pins and receipt checks on a real H1 receipt;
  - `run_h1.run` itself, whose use of the rebound names was checked from its code only;
  - the board's H1 rebuild on the real law.

  The run then completed and scored with no validity problems.
- **Pre-H1 page overwritten:** RUN-h1 step 5 rewrote `leaderboard.*` in place. RESULT-v6.1 cites the pre-H1 v6.1 page
  (`c770634f…`), which is no longer a file. It is reproducible: `board_v61.py` without `--h1-records` gives it byte for
  byte (tested).
- **Verifier slip (build workflow):** the final readiness agent ran `ls v6/h1tests`, which printed one file name
  (`conftest.py`). It opened no file there, as recorded in VERIFY-h1.md.
- **Preflight log lines:** the orchestrator's step-2 preflight wrote `start` and `preflight` to
  `h1/logs/h1-confirmation.log` ahead of the real run's lines. The verifier's earlier preflight lines were moved to
  `h1/logs/verify-preflight.log`.
- **F10 (owner may veto):** one line in `v6.1/tests/test_board_v61.py` now copies the v5 page from
  `superseded/leaderboard-v5.*`, because the v6.1 page is current. The `V5_PAGE` pin is unchanged.
- **Page wording nit:** the generated H1 citation runs the label into the scope sentence without a full stop ("…no
  retune under the r4 identity) H1 confirmation of…"). It is cosmetic. The fix would change the sha-pinned
  `board_v61.py`, so it is left as is.
- **Report verification:** this report was checked against the published evidence by a Claude verifier and Grok
  (`v6.1/h1/result-verify/{claude,grok}.md`). Both found it accurate with fixes, and the fixes are applied here.

## Recommendations

1. **Treat r4 as closed.** Do not retune r4 or run seeds to soften the FAIL. A rerun of H1 would need a new owner
   decision file, and none is recommended. Statements 1–5 still apply.
2. **Treat H1 as spent for the r4 family.** Its outcome is now known, so any recipe designed after this result (an r5,
   or any r4 descendant) is contaminated with respect to H1, even with the law sealed. A future confirmation needs a
   new untouched holdout, drawn and frozen before that candidate exists.
3. **Keep the H1 diagnostics sealed by default.** The binding gate would show which property failed, but reading it
   uses more of H1. Unseal it only by an explicit owner decision, and record it as a diagnostic outside selection.
4. **Next round:** a new pre-registered cycle (v7), with:
   - a fresh holdout pair (pre-H and H), drawn and frozen at step C;
   - stream references pinned to a fixed update rather than wherever the run stops, plus a step-B control showing
     that a COMPLETE run can satisfy its reference (both carried from RESULT-v6.1, recommendation 3);
   - optionally, a hypothesis worth testing rather than a lesson from H1: a margin-aware selection rule. Pre-register
     it with its tuning budget on tasks not used to design the candidate, because the dev tasks are already
     selection-contaminated.
5. **Leaderboard:** the current page is the v6.1 page with the H1 row; the v5 page is in `superseded/`.

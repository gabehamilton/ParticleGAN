# PREREG-PLAN-v7 addendum (2026-12-20, fix passes 6-15): the clock and stop rules as built (ERRATA-v7 E13-E76)

PREREG-PLAN-v7.md (draft 2) and SPEC-v7.md stay byte for byte. Where they disagree with this page, this page and
ERRATA-v7.md apply. The owner accepts it with the ERRATA lines (E19-E76).

## Superseded sentences (not edited)

- SPEC-v7 §2 item 3: "R*1 = first drand round >= genTime(FC-with-floor-results) + 600 s" and "R*2 = first round >=
  genTime(selection receipt) + 600 s". Replaced by the clock below (E13, E19, E27).
- PREREG-PLAN-v7 rows D1 and D2: "(>= genTime(FC+floor results)+600 s)" and "(>= genTime(selection receipt)+600 s)".
  Replaced by the clock below.
- PREREG-PLAN-v7 row 0 and the "ATTEST line in OWNER-DECISIONS-v7.md" rule (E7): each owner decision is its own
  TSA-stamped file under `v7/owner/decisions/` (E14).
- PREREG-PLAN-v7 row Q2 `logs/preh-observations.jsonl`: the real ledgers are listed below.
- PREREG-PLAN-v7 rows D1/D2 "any refusal -> BLOCKED": only the refusals listed as final below are final.

## Clock (R0 `draw`)

| Symbol | Value | Where |
|---|---|---|
| D1, D2 | 86400 s (24 h) | R0 `draw.delays_seconds` |
| W | 3600 s (owner attestation window) | R0 `draw.attest_window_seconds` |
| cap | 7 x 86400 s | R0 `draw.floor_deadline_cap_seconds` |
| MARGIN | 60 s (v6 `preh2_tsa.MARGIN`) | owner tokens before t(R*) |

1. **FC** declares `floor_deadline_unix`. Before the token: now < deadline <= now + cap - 60 s. After the token:
   genTime(FC) < deadline <= genTime(FC) + cap, else BLOCKED.
2. **R*1** = the first drand round with t >= max(genTime(FC) + D1, `floor_deadline_unix` + W). It is anchored on the FC
   token, never the floor-commit token.
3. **Floor commit** declares `selection_deadline_unix` with t(R*1) + R0 `run_prep_slack_seconds` + lead.preH <
   deadline <= t(R*1) + cap (E40). This is checked before
   the token (also now < deadline, with the FC floor deadline at least 60 s away) and after it. Its token must be <=
   the FC floor deadline and < its own selection deadline, else BLOCKED.
4. **R*2** = the first round with t >= max(genTime(floor commit) + D2, `selection_deadline_unix` + W). The time the
   selection receipt is stamped does not move R*2.
5. **Selection receipt** declares `h_run_deadline_unix` with t(R*2) + `run_prep_slack_seconds` + lead.H < deadline <=
   t(R*2) + cap (E40), checked before the
   token (the selection deadline at least 60 s away). It is stamped only when the recomputed selection is SELECTED_PRE_H or PREH_FAIL. Its token must be <= the
   selection deadline, else BLOCKED.
6. **Owner files** (attestations, APPROVE H, H_NOT_RUN): the token must be at least MARGIN before t(R*). An
   attestation must also be strictly after its anchor's token. A RERUN token must be before the attempt it permits.
7. **H run**: no H OPEN, lock, START or RERUN at or after `h_run_deadline_unix` - lead.H (E34). The clock is checked
   where the H START line (one line for both recipes) or a RERUN line is written, before anything is written; a
   relaunch under an existing START is not re-checked (E39). H is late (H_LAPSED) if the **selected** candidate's H
   START/RERUN line, or the completion time of one of its cells, is at or after `h_run_deadline_unix`. The completion
   time is the cell's own `finished` if finite and not before that attempt's START/RERUN, else the queue's
   `run_end` line for that cell; a cell with neither counts as late (E54, E62). r4's lines and file mtimes never count (E29).
8. **pre-H run**: no pre-H OPEN, new START or RERUN at or after the floor commit's `selection_deadline_unix` -
   lead.preH (E34), checked once where each START or RERUN line is written; a relaunch under an existing START is not
   re-checked (E39).

A missing or unstamped anchor (floor commit / selection receipt) is a retryable refusal before t(R*) and BLOCKED at or
after it. Every token step refuses before writing when there is no TSA transport. `make_declarations_v7.py stamp
--receipt P` recovers a kill between the `.tsr` write and the sidecar bind, without network. It dispatches on the receipt
schema and re-runs that step's pre-token check (only if no verifying token exists) and its post-token checks (lateness is
BLOCKED, logged); on an owner file (published or staged) it completes the staged publish (E28 D).

Every protocol write is atomic and resumable (E28 A): re-running the same step with the same bytes completes a killed
write (missing sidecar, token or sibling file); different bytes are refused. Owner files are stamped in
`owner/decisions/.staging/` and published only after the token verifies; only stamped files count. A killed holdout
freeze is finished by the next `holdout_v7.py admit` from its staged bytes (never re-admitted).

## Outcomes: retryable vs final

| Kind | Examples | Effect |
|---|---|---|
| Retryable refusal (nothing written) | any token check without a definitive `Verification: FAILED` verdict (signal, other exit, unreadable CAfile; ERRATA E31); a pre-H / H start inside the R0 run lead (E34); a token step re-run with a different `--created` (E35: re-run without it); preflight: R0 inputs, CA, interpreter / numeric-stack files, stage order, approval file / sha, one H decision; `_common`: git scope, census, bound code, RECIPE/PREDICTIONS; a crashed or unreadable holdout check child; a missing file; Blocked raised inside a gate; no TSA transport; a deadline pre-check; every **transient** failure of ERRATA E28(B) (TSA / openssl / BLS verifier that cannot run or times out, beacon fetch, holdout check or scorer child crash, RETRY status, incomplete write; printed `(transient, retry)`) | fix the cause, retry |
| INCOMPLETE attempt | a `run_start` line in the runner ledger and no cell.json; ERROR/INCOMPLETE with no terminal number | owner RERUN file (at most 2 reruns) |
| Never launched | START or RERUN with no `run_start` and no cell, or a queue `run_start` but no runner `run_start` (the runner refused; E33) | relaunched under the same line, not counted as an attempt |
| Running | the runner process holds its own `.<out>.run.lock`, or the launch lock `.<out>.child.lock` is still held (E48) | skipped; RERUN refused until it exits |
| BLOCKED (written, final for that draw; NOT_ADMITTED: the records' label) | NOT_ADMITTED (E71); draw failures (a beacon round or token that does not verify, NO_LAW, mutual criteria), deadline failures after a token, a late anchor | owner decision; no re-draw |
| **ABANDONED** (final) | after an ACCEPTED draw: `verify_draw` / `reverify_draw` failure, a bad card or freeze receipt (all check problems are holdout-object problems) | published `selection/ABANDONED-<kind>.json`; non-confirmation; no rerun, no re-draw |
| **H_PENDING** | selection receipt, no H cell, no H_NOT_RUN, before `h_run_deadline_unix` | not final; stage H records refuse to freeze |
| **H_LAPSED** (final) | the H run is late, or no H run was started, by the H run deadline (item 7); the label is rank_v7's (E72); pre-H run but the selection receipt can no longer be stamped (E34): BLOCKED if an H draw was attempted (E73), else H_LAPSED | non-confirmation; never H_CONFIRMED/H_FAIL |
| Unanswered check after a stage deadline | any check, cell or stream reference that gives no answer (E60, E64) | retryable refusal, nothing written; the owner may end it with `records --stage S --freeze-unanswered` |
| UNDETERMINED (stage frozen after its deadline with `--freeze-unanswered`) | any check, cell or holdout stream reference, r4's included, never answered and the outcome is not already INVALID, ABANDONED, H_FAIL, PREH_FAIL, H_NOT_RUN, NO_CANDIDATE or a parsed BLOCKED (E37, E60, E64 `unanswered`) | non-confirmation |
| H_NOT_RUN | a stamped owner file naming H_NOT_RUN, before the H draw, with a SELECTED_PRE_H selection receipt | H retired; stands even if its re-check does not answer after the deadline (E53) |

Stage records (`records_v7.py records --stage floor|preH|H`) refuse to freeze while the stage clock is open (before the FC
floor deadline / selection deadline / H run deadline) and a cell of that stage is open (below), the floor has a
FLOOR_UNDETERMINED candidate (floor stage), or the selection is UNDETERMINED / H_PENDING / BLOCKED (pre-H and H stages)
or SELECTED_PRE_H (H stage) (E50). Without a selection receipt the H stage closes at the selection deadline - 60 s. After
the deadline the stage freezes as it stands, but a check that does not answer is still a retryable refusal: only
`--freeze-unanswered` (owner action, recorded in the stage record) freezes the stage without it (E60, E64). The
first records file written for a stage is the frozen record, without exception: later calls reuse its bytes and only
complete selection.json, RESULT and the sidecar (E51). One call uses one clock reading (E55). The label after the H window lives in the H-stage record. The
pre-H RESULT therefore advises APPROVE H only while `selection-receipt` still succeeds, and otherwise `records --stage H`.

A cell is open while its runner lives and the stage clock is open. Otherwise it is open only while a START or RERUN may
still be written (until the deadline - run lead; the floor uses lead.preH) and it was never started, its RERUN is not
launched yet, or its last attempt has no cell.json or is ERROR/INCOMPLETE without a number, with fewer than 3 attempts.
The cells are every recipe in the law ledger's OPEN line, and on the floor every candidate that has not already failed;
r4 is waited for on the floor only while its runner lives (E55, E61). The pre-H and H stages take the floor cells from
the floor records the floor commit binds (E68); if that file cannot be read, the check is unanswered (E75). A cell.json that does not read or parse is an unanswered check (E70). Record and stamp in the lead time after the window.

Run lead (E34, R0 `draw.run_lead_seconds`, default 7200 s each, at least 120 s, E61): pre-H may write a START or RERUN only before
`selection_deadline_unix` - lead.preH, H only before `h_run_deadline_unix` - lead.H (items 7-8). R0's
`run_prep_slack_seconds` (default 3600 s: draw, admit, freeze, receipt) makes those windows non-empty (E40).

## Real ledger paths (all under `v7/logs/`, hash-chained JSONL, `tail -f`-able)

| File | Written by | Lines |
|---|---|---|
| `law-preH-observations.jsonl`, `law-H-observations.jsonl` | queue (`ledger_v7`) | OPEN, START, RERUN, CLOSE |
| `queue-preH-runs.jsonl`, `queue-H-runs.jsonl`, `queue-floor-runs.jsonl` | queue (`_launch` under the queue lock `.queue.lock`, `_run_child`) | `run_start` (with pid) immediately before each subprocess, `run_end` (child pid, start) after the child exits, under the queue lock; bookkeeping, never recovered; the completion time only of a cell without `finished` (E54) |
| `holdout-preH-runs.jsonl`, `holdout-H-runs.jsonl` | holdout runner (`run_preh2`) | `run_start` (runner's run-once ledger) |
| `floor-runs.jsonl` | floor wrapper (`floor_v7`) | `run_start` (pid) before each floor runner, `run_end` (pid, returncode) after the cell sidecar (E46) |
| `holdout-preH-admission.log`, `holdout-H-admission.log` | bound `admit_preh2` copy | admission events (exempt from the barrier scan, E36) |
| `selection/<phase>__<identity>__<recipe>.stdout` | queue (`_run_child`, appended) | child stdout (exempt from the barrier scan: it records holdout objects by design, E44) |
| `selection-queue.log`, `declarations.log` | queue, declarations | every gate, plan, start, finish, refusal |

The H lock is `v7/confirmation/H-RUN-LOCK.json`. An H lock without an H START is resumed only if it names the same
recipes, selection.json sha and approval sha.

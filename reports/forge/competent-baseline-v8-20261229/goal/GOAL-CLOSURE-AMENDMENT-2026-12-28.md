# Amendment to GOAL-CLOSURE-RULE-2026-12-28.md (2026-12-28)

Status: APPROVED by the owner in chat, 2026-12-28; recorded by Claude, not owner-signed. Written before any v7 or v8
candidate, commitment, law or candidate run existed. The original file and its timestamp are unchanged.

v7 is replaced by v8 (`v8/PROTOCOL.md`). Conditions 1 to 3 become one:

- **1-3.** One recipe reaches CONFIRMED in one v8 attempt, on upstream master `fc2311d77` (0.20.1) plus the placement
  port: all six dev tasks (the five gating tasks and ring8-hold) pass, then all three fresh laws pass. The laws are
  seeded by the timestamp over that recipe's commitment. This keeps three fresh-law passes in total.
- **4. Calibration** is unchanged and still open.

The limits are unchanged: r4 cannot close the goal; a FAIL ends that recipe; BLOCKED, INVALID or unmeasured is neither.

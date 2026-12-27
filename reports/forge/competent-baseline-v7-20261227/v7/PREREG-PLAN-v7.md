# PREREG-PLAN-v7 (DRAFT 2): phases, gates, stop rules. No step has been run. Spec: `SPEC-v7.md`.

Every phase needs its own owner approval. A refusal or unexpected output stops the plan; report it, do not tune past it. Long steps
use `run_in_background` and a `tail`able JSONL log (`v7/logs/*.log`); no foreground call blocks more than 4 minutes. One pinned
python/torch/numpy/scipy for all steps (recorded at step A).

| Phase | What | Needs | Writes | Stop if |
|---|---|---|---|---|
| 0 | Owner approves SPEC-v7 and Decisions 1–5 | owner | `v7/owner/OWNER-DECISIONS-v7.md` (+ `.sha256`, `.tsr`) | no approval |
| A | Build `v7/harness` + itests; review: Claude + Grok | 0 | `v7/harness`, `BUILD-v7.md`, `REVIEW-v7-*.md` | any itest or review blocker |
| R0 | Rule receipt (TSA): draw rule, exclusions, admission controls, `update_budget` per identity, labels. No round named | A, decision 5 | `v7/rule/RULE-RECEIPT.{json,sha256,tsr}` | refusal; TSA failure |
| B0 | Fixed-budget stream references; COMPLETE-run control on every spent identity | R0 | `v7/declarations/stream-refs.json` | a COMPLETE run ≠ its reference → BLOCKED |
| S3 | Candidate generation on dev tasks under the approved budget and frozen entry/stop rule | B0, decision 3 | `v7/candidates/<name>/{ARMS,PREDICTIONS}.json` | budget exhausted; a holdout artifact read; seed-only arm |
| FC | Field commitment (TSA): preference order, `recipe_dict_sha256`s, deltas, arm counts, stop rule | S3 | `v7/commit/FIELD-COMMIT.{json,sha256,tsr}` | census or delta mismatch |
| Q1 | Step B/C for the field, anchors, then dev floor (candidates, r4) | FC | `v7/declarations`, `v7/runs`, `logs/selection-queue.log` | floor INVALID stops all; floor FAIL drops that candidate |
| D1 | pre-H draw at R*₁ (≥ genTime(FC+floor results)+600 s), declare, admit, freeze | Q1, TSA token verifies | `v7/holdout/preH/*` (sealed) | any refusal; NOT_ADMITTED → BLOCKED (no re-draw) |
| Q2 | pre-H once per surviving candidate + r4 (calibration, same ledger) | D1 | `logs/preh-observations.jsonl` | rerun only per §7 rules |
| S | Score; selection receipt (TSA); board (one leaderboard); `RESULT-v7.md` with explanations and recommendations | Q2 | `v7/selection/{records,selection}.json`, `leaderboard.*` | any validity breach → INVALID |
| D2 | H draw at R*₂ (≥ genTime(selection receipt)+600 s), declare, admit, freeze | S SELECTED, owner approval file naming recipe + `selection.json` sha | `v7/holdout/H/*` (sealed) | owner declines → H_NOT_RUN; any refusal → BLOCKED |
| H | H once (selected candidate + r4 together under one lock) | D2 | `v7/confirmation/H-RUN-LOCK.json` | any v6.1/v7 lock exists |

## Decisions (owner)

1. **Direction:** approve SPEC-v7 and a harness build (phase A) with no draw.
2. **Commit-then-draw** (recommended) vs the handoff's draw-first: draw-first leaves the laws computable by the designer; v7 keeps the rule pre-registered (R0) and draws after the field is committed.
3. **Candidate budget:** K and dev-arm cap (recommended K = 2, ≤ 12 dev arms in total, one global trainer configuration per arm, entry/stop rule frozen before arm 1).
4. **Family:** same family as H1/pre-H1/PRE2 (recommended; reuses tested draw/admission code; scope disclosed) vs a wider family (new law code, larger build).
5. **External contact:** DigiCert TSA and drand relays, as v6 (recommended yes).

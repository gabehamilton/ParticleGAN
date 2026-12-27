# SPEC-v7 (DRAFT 2, 2026-12-19): competent native baseline, commit-then-draw holdouts. Design only; nothing run, drawn or built.

Status: draft for owner approval. Owner start: "Design v7" (2026-12-19). Every draw, build, run and selection still needs its own
approval. Draft 2 folds in a Grok design review (`v7/REVIEW-v7-grok-1.md`); changes vs draft 1 are marked **[G#]**.
Templates: `v6/SPEC-v6.md`, `v6/FREEZE-PLAN-v6.md`, `v6.1/lib/stream_v61.py`, `placement/preh2/DESIGN.md` §2.1.
Paths relative to `O = outputs/competent-baseline`. Rules carried: seed 0 only, no seed search, no tau change, FAIL stays distinct
from BLOCKED/ERROR/INVALID/INCOMPLETE/TIMEOUT/NOT_RUN; never edit or execute `v3`–`v6.1`, `policy`, or stage-P files.

## 1. Question and claim ceiling

Does a frozen candidate recipe (one global trainer configuration, declared delta) pass laws that did not exist when it was
designed and that were drawn only after it was committed? A v7 PASS on pre-H and H is **confirmation evidence on one seed-0
path**; it is not qualification, adoption or default-recipe evidence without accepted calibration and independent confirmation.
Outcome names never say "competent baseline". pre-H and H are **two independent trials** drawn in separate beacon rounds **[G5]**.

## 2. Key change: commit, then draw **[G1, G2]**

A law drawn *before* the candidate is a public function of receipt and beacon: the designer could compute and fit it, so draw-first
does not give an unseen law. v7 inverts the order and keeps the pre-registered rule:

1. **Rule receipt (R0)**, timestamped before any candidate exists: draw rule, exclusion set, admission controls, update budgets, labels.
   No beacon round is named yet.
2. Candidates are generated on dev tasks (S3), then **committed (FC)**: a field manifest (declared preference order, each
   `recipe_dict_sha256`, delta, frozen stop/entry rule, arm counts), RFC 3161-timestamped. After FC nothing about a candidate changes.
3. **pre-H law**: round R*₁ = first drand round ≥ genTime(FC-with-floor-results)+600 s. The law exists only after FC; no designer
   can know it. **H law**: round R*₂ = first round ≥ genTime(selection receipt)+600 s, so H is drawn only after the pre-H selection
   is final. pre-H cannot inform H, and H cannot inform anything.
4. **Binding clock = a timestamp over `recipe_dict_sha256`**, never git committer time. A candidate whose commitment is not
   strictly earlier than the draw anchor round is refused. (Git dates are recorded, not trusted.)

This differs from the handoff wording ("drawn at step C before any candidate exists"); the purpose (candidate not fit to the holdout,
holdout not chosen after the candidate) is met more strongly. Owner may veto (Decision 2).

## 3. What changes vs v6 / v6.1

| Item | v6 / v6.1 | v7 |
|---|---|---|
| Holdouts | PRE2 drawn after r3 froze then bound to r4; H1 earlier | commit-then-draw; pre-H and H in separate rounds (§2) |
| Gating evidence | R8A, G1D, PX, PRE1 (spent) + PRE2 | dev tasks = **floor only** (weight zero); selection evidence = pre-H; confirmation = H |
| Stream reference | harvested from a parent cell, wherever it stopped (INVALID at R8H) | **regenerated at a frozen `update_budget`**, with a COMPLETE-run control (§6) |
| Margin | none | recorded for every runner; never a gate or tie-break (§7) |
| Candidates | r4 | committed field (≤ K) + r4 as calibration reference (§5) |

## 4. Identities and the draw

| Short | Identity | Role |
|---|---|---|
| R8A, G1D, PX, PRE1, PRE2, R8H | existing cards, in place, byte-bound | **dev floor**: all spent; labelled "selection-contaminated"; floor FAIL/DIVERGED stops the candidate (DEV_FLOOR_FAIL); never evidence |
| PRE-H | fresh law, round R*₁ | selection gate, one start per committed candidate |
| H | fresh law, round R*₂ | confirmation, one start, owner approval, one lock |
| H1, PRE2-as-holdout | spent | exclusion references only |

- **Rule `v7-law-draw-v1`** = `preh2-law-draw-v1` (v6 `lib/preh2_{draw,law,beacon,tsa,bls_verify}.py`, unchanged where possible),
  exclusion set extended by the PRE2 law (+ mirror) for pre-H, and by the pre-H law (+ mirror) for H. Seeds: `sha256(receipt ‖
  randomness ‖ b"v7-preH"|b"v7-H")`. One owner-attested family: the one H1, pre-H1 and PRE2 share (disclosed: H1 failing says it
  is hard for r4; v7 does not test a new family).
- **P-steps per holdout:** declare → drand draw (BLS-verified, mirrors agree) → declare cards → admit (controls; NOT_ADMITTED is
  not a candidate FAIL) → freeze receipt.
- **No re-draw** in this rule **[G3]**: NO_LAW, NOT_ADMITTED, mutual-criteria failure, TSA/beacon failure are BLOCKED. A new law needs
  a new rule version, a new owner decision and (for a holdout already observed by any candidate) is not available.
- **Sealing.** Law, draw-result, card, host and tests are read only by code; the barrier covers the designer (no S3 after R*₁ exists).
  Because the committed field precedes the draw, sealing is defence in depth, not the guarantee.
- **Single use [G3].** Any observation of a candidate on a law, or SELECTED, retires that law for every later recipe. An owner
  decision not to run H writes `H_NOT_RUN` and retires H. The run-once ledger is per law (hash-chained as `preh2_chain`); one
  ledger line set lists the selected candidate and r4 together, not two independent starts. H's lock chain includes the v6.1 H1 lock
  and requires an owner approval file naming the recipe and the `selection.json` sha.

## 5. Candidate field and budget

- **S3 happens after R0, on the dev tasks only**, under a budget the owner approves first (Decision 3). Before proposing ideas:
  `python -m experiments.forge recall`, `reports/forge/problems.md`, `technique-inventory.md`.
- **Entry and stop rule frozen before the first arm [G7]**: the first K recipes that meet the entry rule are the field, not the best K;
  the dev-arm count (and arms discarded) is recorded in FC and printed beside every cell and label.
- **Field:** ≤ K candidates (recommended K = 2) in a declared preference order + `t4_nash_v3_placement_r4` as calibration reference.
  Each candidate: commit, `recipe_dict_sha256`, declared delta vs parent, one global trainer configuration for every task,
  `PREDICTIONS.json` (frozen expectations on the dev floor). Unequal tuning budgets are printed.
- r4 cannot select or reject, and `H_FAIL` does not rank the candidate against r4 **[G7]**. Task hosts add no repairs.

## 6. Stream references **[G4]**

- One `update_budget` per identity is frozen in R0 (including holdouts; the v6 R8H split 1200 vs 2400 cannot recur: the budget is
  a card field, not "wherever a run stops").
- `plan.json stream_references[identity]` = `{update_budget, batch_sequence_sha256}` from the host's own iterator (`_target`,
  `state_digest`; v6.1 `regenerate`+`fold`) at the full budget; **never harvested from a run, and `stream_v61.check` is not called**
  (no length-aware branch).
- **Step-B control:** a COMPLETE run of each spent identity must equal its reference, before any holdout cell is scored. For holdouts
  the first scored cell is checked against its regenerated reference at scoring (mismatch = INVALID, not scored).
- Labels: `completed_updates != update_budget` → INCOMPLETE; equal length and unequal or missing hash → INVALID; a recipe that
  changes batch consumption → BLOCKED at step C. Initial-model digests keep v6 exact equality.

## 7. Selection and margin **[G6, G7]**

- Order: dev floor → pre-H → H. pre-H: 5/5 terminal passes, one start per surviving candidate. If more than one passes, the
  **declared preference order of FC** decides; no margin tie-break. H runs once for the selected candidate only.
- **Margin** (v1 second element, the largest class-aware exceedance, and 1−e) is recorded for every pre-H and H cell. It does not
  gate, order or select. The hypothesis "smaller e predicts H pass" is not estimable from the winner of a selection and is not
  claimed.
- Rerun: one COMPLETE cell is binding; a second COMPLETE cell with a different hash is INVALID; a rerun needs an owner decision file and
  is allowed only after ERROR/INCOMPLETE with no terminal number written, and must reproduce the consumed-prefix hash.

## 8. Outcome labels

| Label | Condition | What follows |
|---|---|---|
| H_CONFIRMED | selected candidate COMPLETE PASS on pre-H and H, all validity checks pass (selected candidate's two cells only; r4 is calibration) | publish with the §1 ceiling; H spent |
| H_FAIL | pre-H PASS, H COMPLETE FAIL | publish; no retune; H spent; does not rank candidate vs r4 |
| H_NOT_RUN | owner declines H | publish SELECTED_PRE_H; H retired |
| PREH_FAIL / NO_CANDIDATE | no candidate passes pre-H | publish; pre-H spent; new candidate needs new holdouts |
| DEV_FLOOR_FAIL | floor FAIL or DIVERGED before pre-H | candidate dropped, no holdout touched |
| UNDETERMINED / BLOCKED / INVALID | v6 definitions (SPEC-v6 §14) | owner decision only; nothing repaired |

## 9. Harness (reuse, no new derivation)

`v7/harness/` modeled on `v6/harness` + `v6.1`: byte copies of tested runners and scorers; new `rank_v7`, `score_cells_v7`,
`board_v7` (the one current `leaderboard.{md,json}`; the v6.1 page moves byte-for-byte to `superseded/`), `make_declarations_v7`
(R0, FC, steps B and C), `run_selection_v7`, a `commit_v7` module (TSA over the field and selection receipts). v6 layout rule D1
applies (stage-P tree not extended). All v6 controls carry over. Added controls: (i) COMPLETE run satisfies its fixed-budget
reference, short run is INCOMPLETE; (ii) a candidate whose commitment is not strictly earlier than the draw anchor is refused;
(iii) pre-H/H laws are drawn only after FC/selection timestamps verify (a draw with a missing or later token refuses);
(iv) barrier grep over orchestrator logs for law files; (v) H lock chain refuses with any existing H1 or v7 lock; (vi) a retired law
refuses a second recipe.

## 10. Open owner decisions: see `PREREG-PLAN-v7.md`

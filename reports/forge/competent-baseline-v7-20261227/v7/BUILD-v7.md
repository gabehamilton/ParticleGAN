# BUILD-v7 (phase A, 2026-12-19): harness and itests for SPEC-v7 draft 2

Phase A only (owner decision 4). Nothing was drawn, timestamped by a real TSA, contacted over the network, trained or
run on a candidate. R0, FC, every draw, run, selection and H still need their own approval. The Claude + Grok reviews
found the first build not ready for R0; the fix pass is recorded under "Review fixes". SPEC corrections are published in
`ERRATA-v7.md`; the holdout host is a pending design decision (`DESIGN-O3-holdout-host.md`). **R0 stays blocked on O1
and O3.**

## Files (all new, all under `v7/`)

| File | Role |
|---|---|
| `harness/lib/v7_layout.py` | paths; import rule; canonical receipts + `.sha256` sidecars (no overwrite); tailable `JLog`; O-relative paths; protected-tree guard; barrier and reuse checks |
| `harness/lib/commit_v7.py` | R0 / FC / floor-commit / selection-receipt builders and verifiers; RFC 3161 tokens via v6 `preh2_tsa.timestamp` with a **required injected `post`**; `anchor_round`; `draw_gate` (control iii); `commitment_gate` (control ii); `chain_problems` (R0 → FC → floor → selection, strictly later tokens) |
| `harness/lib/draw_v7.py` | `v7-law-draw-v1`: seed `sha256(R0 sha ‖ randomness ‖ b"v7-preH"/b"v7-H")`, exclusions extended by PRE2 (+mirror) and, for H, pre-H (+mirror); gates before any fetch; NO_LAW / beacon failure → BLOCKED; no re-draw. The real `preh2_draw` is imported lazily only in `real_draw_fns` |
| `harness/lib/ledger_v7.py` | per-law hash-chained run-once ledger (v6 `preh2_chain`): OPEN / START / RERUN / CLOSE; retirement on first observation or close; `H_NOT_RUN`; H lock (one lock, selected + r4, chain over the v6.1 H1 lock, owner approval with `.sha256` + verified `.tsr` naming recipe and `selection.json` sha) |
| `harness/lib/recipe_v7.py` | `recipe_dict_sha256` by the v5/v6 census rule in a fresh process on the FC checkout (HEAD == commit, clean); git facts recorded, not trusted; host-owned keys and `recipe_core_sha256`; consumption keys |
| `harness/lib/stream_v7.py` | R0 stream contract (budget, batch_size, seed) from the cards; fixed-budget references (`stream_v61.regenerate`+`fold`; line1d hosts via `regenerate_sampler`); labels INCOMPLETE / INVALID / BLOCKED; step-B COMPLETE-run control |
| `harness/lib/rank_v7.py` | floor → pre-H → H; declared preference order; no margin input; §8 outcome labels |
| `harness/lib/score_cells_v7.py` | stream labels on cells (INVALID keeps `underlying`), attempts/rerun rules, margins recorded only, r4 `calibration` block, FC label carry-through, relative paths |
| `harness/lib/board_v7.py` | the one current `leaderboard.{md,json}`; v6.1 page copied byte for byte to `superseded/leaderboard-v6.1.*` (pinned shas 50912dd6…, 9d3a71f0…); refusals; unbound |
| `declarations/make_declarations_v7.py` | `r0`, `fc`, `step-b`, `step-c` (CLI; `--contact-tsa` is the only path to the network) |
| `selection/run_selection_v7.py` | queue: anchors, floor, preH, H; gates read no verdicts; ledger START before a holdout runner; argv children; JSONL `logs/selection-queue.log`; barrier grep (control iv). Default runner refuses |
| `itests/{pt.sh,conftest.py,v7help.py,test_*.py}` | itests (below) |
| `ERRATA-v7.md`, `DESIGN-O3-holdout-host.md` | SPEC/PREREG corrections E1–E6; O3 design proposal (not built) |

Reused by import, not copied (sha-pinned in `v7_layout.REUSED_SHA256`; itest `test_reuse_shas…`): `v6/lib/preh2_tsa.py`
c4d97bf7…, `preh2_beacon.py` ff0e47df…, `preh2_chain.py` d367aa2e…, `v6.1/lib/stream_v61.py` 387a62eb… (`regenerate`,
`fold`, `host` only; `check` is monkeypatched to raise in the stream tests). All four are stdlib-only at import. No byte
copies were needed, so there is no copy-equality test.

## Tests

`v7/itests/pt.sh` (py.txt interpreter + pytest, `uv --offline`, `python -B`). Last run: **90 passed** (incl. 4 `slow`),
log `v7/logs/v7-itests.log`, guard line `v7-itests-guard: ok`.

| SPEC control | Test |
|---|---|
| (i) COMPLETE run = fixed-budget reference; short run INCOMPLETE | `test_stream_v7`: label truth table; synthetic host COMPLETE vs short vs damaged batch; **slow, read only:** regenerated R8A (1200), G1D (1000) and R8H (2400) references equal the archived v6 COMPLETE r4 cells (the v6 R8H 1200/2400 split is gone); R8H at 1200 → INCOMPLETE |
| (ii) commitment not strictly earlier than t(R*) refused | `test_commit_v7::test_control_ii…` (also: wrong sha, uncommitted name); queue `test_preh_refuses_uncommitted_survivor` |
| (iii) draw only after verified anchor token at exactly R* | `test_control_iii_draw_gate` (missing token, R*±1, wrong schema), token over another receipt, `test_draw_once_and_blocked_paths` |
| (iv) barrier grep over orchestrator logs | `test_control_iv_barrier_grep`; `test_queue_preh_and_h` (law sha absent from logs) |
| (v) H lock chain | `test_control_v_h_lock_chain` + 6 refusals (extra H1 lock, v6.1 lock missing/changed, approval sha, not selected, approval names); real v6.1 lock sha pinned |
| (vi) retired law refuses a second recipe | `test_control_vi…` (later recipe, second start, re-open, spent/observed law in another ledger, closed) |
| v6: forbidden fallback | no TSA transport → refused; FC refuses an untimestamped R0; queue default runner refuses before any ledger/log start; step C refuses BLOCKED refs / existing law ledger / changed recipe; unwired line1d stream refuses (slow: step B BLOCKED, never a silent pass) |
| v6: deliberate damage | flipped receipt byte, tampered ledger line, perturbed batch, wrong stream hash (INVALID with `underlying`), rerun prefix mismatch, second COMPLETE with another hash |
| v6: fresh-process import order | two orders: only v7 modules + the 4 reused files load; no `common`, `line3_law`, `h1_host`, `preh2_draw`, nothing from v3/v4/v5 |
| v6: label carry-through, relative paths | FC labels, r4/floor labels, ceiling, margin note reach records, md and json; dropping one → board refuses; absolute path → refused |
| v6: ledgers untouched | session guard (stat of every file under v3–v6.1, policy, placement; sha of spent ledgers; leaderboard + superseded; no real v7 output) — `ok`; AST check: no import of v6 runners/scorers/`common`/H1 modules |
| §7/§8 | rank truth table (preference order not margin, DIVERGED = FAIL, earlier-preferred undetermined, H outcomes, BLOCKED, INVALID incl. r4); margins recorded for every runner incl. r4 and changing them or r4's verdict leaves selection and digest byte-identical |

## Deviations and ambiguities in SPEC-v7 (decided provisionally; owner/review to confirm)

1. **Control (v) as written is infeasible.** "H lock chain refuses with any existing H1 … lock" would always refuse: the
   v6.1 H1 lock exists (901e3071…). Implemented: the v6.1 H1 lock must exist with its pinned bytes (chain predecessor);
   refuse on any v7 H lock or any other `H1-RUN-LOCK*` in v3–v6 `confirmation/`.
2. **Seed "receipt"** (§4) is unnamed. Used the R0 rule receipt sha (as preh2). Alternative: the anchor receipt.
3. **"FC-with-floor-results"** (§2.3) implemented as a separate timestamped `FLOOR-COMMIT.json` binding FC sha, floor
   records sha and survivors; it is the pre-H anchor.
4. **Floor not COMPLETE** (ERROR, INCOMPLETE, BLOCKED, PREREQ_FAIL incl. R8H) is not defined. Implemented: whole
   selection UNDETERMINED (owner decision), never skipped, so availability cannot pick the candidate.
5. **NO_CANDIDATE vs PREH_FAIL**: NO_CANDIDATE = no candidate survived the floor; PREH_FAIL = survivors ran pre-H and
   none passed. Earlier-preferred pre-H cell undetermined → UNDETERMINED.
6. A COMPLETE "PASS" without 5/5 terminal passes is treated as an inconsistent score → INVALID.
7. **`stream_v61.regenerate` covers only VectorFixture hosts** (R8A, G1D, R8H). Line1d hosts (PX, PRE1, PRE2, pre-H, H)
   draw from their own `sample(n, generator)`. Added `regenerate_sampler` (same two-generator loop and chain; an itest
   proves it equals `regenerate` on an api_vectors case) — but see O1.
8. **Batch-consumption change** is undefined; implemented per (recipe incl. r4, identity) on the census-resolved recipe:
   a delta touching a batch/seed/iterator/sampling key, such a key (not host-owned) differing from r4's, or a card whose
   batch_size/seed differ from the R0 stream contract (review fix 8).
9. **Holdout budgets** cannot come from holdout cards at R0 (none exist); R0 freezes pre-H = H = the PRE2 card budget
   (1200; same family). The holdout card must later equal it.
10. **`recipe_dict_sha256`**: superseded by review fix 1 (v6 census rule; ERRATA E4).
11. Board shows holdout cells as status/verdict/terminal passes only; margins stay in records (conservative).
12. `spent_laws` in R0: H1, PRE1, PRE2 and now the proxy law (ERRATA E5), each pinned to its source constant.
13. The selection status used to gate H is `SELECTED_PRE_H`.

## Declined / open items (block later phases, not phase A)

- **O1 Line1d stream samplers** for PX, PRE1, PRE2 are not wired (building them imports v6 hosts that load `h1_host`).
  Today `step-b` is honestly BLOCKED for those three (slow itest). Wire at B0 and verify against the archived v6
  COMPLETE cells.
- **O2 Floor runners and scorer binding.** No v7 runner wrappers or byte copies: the v6 PRE1/PRE2 runners append to
  v6 ledgers (forbidden), and the exact-vector/proxy runners need the D2/D3 path rebinding v6 did. `score_cells_v7`
  takes scored attempts; the loader from `runs/` (v6 scorers via v7 wrappers), the anchor fingerprint check
  (v6 `verify_anchors`), `selection.json`/records writer and `RESULT-v7.md` are not written.
- **O3 Holdout host, cards, admission, freeze for pre-H/H.** Design proposal in `DESIGN-O3-holdout-host.md`
  (recommended: byte copies of the v6 stage-P modules under v7 plus a thin per-identity binding). Owner decision, then
  build; R0 must bind that code (ERRATA E6), so R0 waits for it.
- **O4 Real draw path** (`draw_v7.real_draw_fns` → v6 `preh2_draw`, which executes the bound v5 `preh1_draw` and
  `line3_law`) is deliberately not exercised in phase A.
- **O5** Re-review of the fix pass (Claude + Grok) before R0.

## Review fixes (2026-12-19; Claude + Grok reviews, both "not ready for R0")

All 13 MUST-FIX items: **fixed**; each has a test that fails on the old code. Mutants named by the review are killed
(verified by applying each to the source and running the suite, then restoring): `<`→`<=` at the strictly-earlier
check (`test_control_ii_gen_time_equal_to_t_r_star_refused`), `>`→`>=` in the chain (`test_chain_equal_gen_time_refused`),
dropping the law-sha pattern from the barrier (`test_control_iv_law_sha_only[*]`). Edge tests: genTime == t(R*)
refused and genTime = t(R*) − 1 accepted; equal genTime in the chain refused; genTime + 600 == t(R) exactly gives R.

| # | Finding | Status | Change (tests) |
|---|---|---|---|
| 1 | Control (ii) tautological; recipe binding | fixed | `recipe_v7.resolve` (v6 census rule, fresh process, HEAD == FC commit, clean); `fc` computes the shas and refuses a RECIPE.json that is not the resolved dict; every queue gate re-hashes RECIPE.json/PREDICTIONS.json and re-resolves the census (`census_problems`); scoring requires the host receipt recipe name + core sha == FC, else INVALID. Tests: `test_census_rule_fresh_process_on_checkout`, `test_gate_rechecks_recipe_code_and_census[*]` (RECIPE edited after step C, PREDICTIONS edited, dirty, moved HEAD), `test_gate_census_value_mismatch`, `test_scoring_binds_recipe_and_consumption`, `test_fc_refuses_recipe_not_census_or_split_commits` |
| 2 | Bound code not verified | fixed | `v7_layout.bound_code` (now incl. board_v7) + `code_changes`; every gate compares current code with the manifest and with R0 `code_sha256`; step C refuses any change since R0 except R0's declared `post_r0_allowlist` (empty in the real R0). Tests: gate `code`, step C `changed since R0`, `test_step_c_allowlist_and_consumption_blocked` |
| 3 | draw() error handling and verification | fixed | NotYet → Refused, nothing written; only BeaconError → BLOCKED; other exceptions propagate unwritten; beacon round ≠ R* → BLOCKED; `verify_draw` (round, 32-byte randomness, seed, hex law, not spent, PRE2/pre-H exclusion, H ≠ pre-H) used by draw() and by every holdout gate; commitment gates before the beacon. Tests: `test_draw_not_yet_refuses_and_writes_nothing`, `test_draw_once_blocked_paths_and_verify`, `test_draw_gates_run_before_the_beacon`, `test_tampered_draw_result_refused_at_gate` |
| 4 | Floor commit / selection receipt not recomputed | fixed | both builders recompute with `rank_v7.select` (via `score_cells_v7.reselect`) from the bound records and refuse a mismatch; survivors in FC order; chain checks the selection receipt's FC sha and pre-H law against the accepted pre-H draw; no survivors → no pre-H draw, no START, not even r4. Tests: `test_floor_commit_recomputed_from_records`, `test_selection_receipt_recomputed_and_keeps_no_margin`, `test_selection_receipt_must_bind_accepted_preh_law`, `test_no_survivor_no_draw`, `test_no_survivor_no_preh` |
| 5 | H draw approval | fixed | H draw requires a SELECTED_PRE_H receipt, selection.json == the receipt's digest (token verified) and `owner_file` with `APPROVE H`, the recipe and the selection.json sha, all before any beacon fetch; `acquire_h_lock` checks selection.json against the timestamped receipt. Tests: `test_h_draw_needs_selected_receipt_and_approval_before_beacon`, `test_h_draw_refused_unless_selected`, `test_control_v_refusals[no_approve_token, selection_json_changed]` |
| 6 | initial_models optional | fixed | a reference without initial-model digests labels every cell INVALID; step B copies them from the archived COMPLETE r4 control (source recorded) and is BLOCKED without them. Tests: `test_initial_models_required_exact_and_consumption_blocked`, step B `noinit`, slow archived test (INVALID before, OK after) |
| 7 | DIVERGED unchecked | fixed | reference stores the running prefix chain; a DIVERGED cell must match it at `completed_updates`; label always runs; BLOCKED/INVALID beat DIVERGED; holdout `allowed` required. Tests: `test_diverged_prefix_checked_invalid_beats_diverged[*]`, `test_attempt_rules`, synthetic-host prefix check |
| 8 | Batch consumption too narrow | fixed | see deviation 8; scoring compares the host receipt recipe batch_size and seed with the frozen contract (BLOCKED; missing → INVALID). Tests: `test_consumption_per_identity_on_resolved_recipe`, `test_step_c_allowlist_and_consumption_blocked`, `test_scoring_binds_recipe_and_consumption` |
| 9 | Spent laws / single use | fixed | queue passes R0 `spent_laws`; proxy law added (ERRATA E5); `test_spent_law_shas_pinned_to_sources`; a law sha in any other v7 ledger (any line) or R0 spent_laws is refused at open, start and draw; START written before `job_cmd`; a holdout cell without START refused (before the law is opened); H_NOT_RUN records the law sha and is refused after an H START. Tests: `test_single_use_any_appearance_and_at_start`, `test_queue_preh_and_h` (START precedes command), `test_prewritten_holdout_cell_without_start_refused`, `test_h_not_run_retires_records_law_and_blocks_draw` |
| 10 | Barrier scope | fixed | every file under v7/logs incl. `logs/selection/*.stdout` (excepted: the law ledgers, which record the law by design, and `v7-itests.log`, synthetic-world test output); laws = given + every accepted draw's; non-hex law is a breach. Tests: `test_control_iv_law_sha_only[*]`, `test_barrier_finds_accepted_law_without_being_told` |
| 11 | rerun() trusted caller | fixed | status and terminal_written read from the prior cell.json (v7 cell contract: `status`, `terminal_passes`/`terminal_checks`); decision must name `RERUN`, the recipe and the law sha as whole tokens. Test: `test_rerun_rules_from_prior_cell_on_disk` |
| 12 | rank_v7 gaps | fixed | an H cell is always ranked (H_NOT_RUN only with no H cell and no START; after START → INVALID); missing holdout status with a pre-H/H cell → BLOCKED; pre-H cell of a floor-dropped candidate or H cell of a non-selected one → INVALID; r4 INVALID exception documented (ERRATA E2). Tests: rank truth table (+6 rows), `test_floor_paths` |
| 13 | FC git facts, admission code, errata | fixed | FC `checkout` block (commit, tree, committer/author dates, "recorded, not trusted"); R0 `admission_code_sha256` (v6 `preh2_draw.py`, `preh2_law.py`; O3 files to be added); `ERRATA-v7.md` E1–E6 |
| O3 | Holdout host/cards/admission | deferred (design) | `DESIGN-O3-holdout-host.md`: options A/B/C, recommendation B, what R0 must bind. Not built |

Declined: none. Deferred: O1 (line1d samplers), O2 (runners/scorer binding), O3 (owner decision), O4 (real draw path).
Note on fix 1: the host receipt `recipe` is the host-resolved dict (batch_size, num_particles, total_steps, z_dim, and
for G1D prior_kind, standardize set by the host, observed on all archived r4 receipts), so a cell is bound to FC by
`recipe_core_sha256` (dict minus those keys), not by the full census sha.

## O1/O2/O3 build (2026-12-20; owner decisions 5-6: O3 option B + build O1, O2, O3)

Supersedes the O1-O3 entries under "Declined / open items" above. No draw, no R0/FC, no timestamp, no candidate run,
no v3-v6.1 edit. Admission/draw paths are exercised only with synthetic laws, without a beacon or TSA.

**O1: line1d stream samplers.**
- `harness/lib/line1d_v7.py` regenerates the PX/PRE1/PRE2 (and holdout) data streams in a fresh child process.
  - PX: `proxy_law.DECLARED.sample`.
  - PRE1: `line3_law.sample_line3` with `preh1_law.DECLARED`.
  - PRE2: the v6 draw spec checked against the card.
  - Holdouts: the v7 draw spec.
  - The parent process loads no law module.
- `stream_v7.SOURCES` routes these identities through it, so step B is now OK for all six identities.
- Slow itests: `test_control_i_line1d_archived_complete_runs[PX|PRE1|PRE2]` show each reference equals the archived
  v6/v6.1 COMPLETE cell, a wrong seed gives BLOCKED and tampering gives INVALID. `test_step_b_real_streams_all_six_ok`
  checks step B.

**O2: floor runners, scorer binding, records, result.** Built by o2-floor; full report in its files.
- `harness/run/floor_v7.py` is the wrapper. It writes only v7 ledgers and dirs.
- `harness/run/run_preh2.py` is the v6 PRE2 runner plus the declared diff `run_preh2.py.v7.diff`:
  - a `FIELD` hook supplies the FC field;
  - a `_plan` helper uses the field values when given and the card's otherwise;
  - runner provenance is the copy's own sha.
- `harness/lib/records_v7.py` holds the V6Scorer, the attempts loader, `verify_anchors` and `rebind_sources`.
- `harness/lib/result_v7.py` writes the records/selection receipts and RESULT-v7.md.
- `run_selection_v7 --runner floor` runs the floor wrapper.

**O3: holdout host (DESIGN-O3 option B).**
- `holdout/lib/` holds byte copies of v6 `preh2_law.py`, `preh2_host.py`, `admit_preh2.py`, `declare_preh2.py` and
  `receipt_preh2.py`.
- `holdout/lib/holdout_v7.py` is the one binding. Per process and per kind it sets:
  - the `common` attributes: ID_PREH2 = the v7 identity, PREH2_DIR = v7/holdout/<kind>, step-B, ledger
    v7/logs/holdout-<kind>-runs.jsonl, and the manifest schema;
  - `REFUSED_IDS`: adds PRE2, and also pre-H for H;
  - the admission log path.
- The binding also provides:
  - control 10 run through the binding: the FRESH text is unchanged and runs before any stage-P import;
  - the wrong-law set for H1, pre-H1 and PRE2 (plus pre-H for H);
  - the v6-schema card builder;
  - the admit, freeze and manifest-chain steps;
  - a freeze receipt that the unchanged `receipt_preh2.verify` accepts;
  - `FIELD` for the shared runner copy, BOUND_SOURCES rebound to the executed bytes, and a `run` CLI.
- The binding refuses:
  - a process where a stage-P module or another `common` was imported first;
  - a second kind in the same process;
  - a missing checkout.
- `run_selection_v7 --runner holdout` runs `make_holdout_job_cmd`.
- There is no separate holdout runner copy. It shares o2's copy, so "v7 runner copy with only ledger/identity
  constants changed" holds: the identity and ledger come from the binding, and the copy's diff is the FIELD hook.

**Shared changes.**
- `v7/lib/common.py` is a byte copy of v6 common rooted at v7, so every v6 write path lands under v7.
- `v7/lib/h1_host.py` is a symlink to the v6 bytes. `test_v7_lib_links_are_v6_bytes` checks it.
- The holdout draw dir moved to `v7/holdout/<kind>/draw`. The draw doc now carries top-level `identity` and
  `result_sha256`, both checked by `verify_draw`.
- The forbidden-import AST test has an explicit allowlist: `harness/run/floor_v7.py`, `harness/lib/records_v7.py`,
  `harness/run/run_preh2.py`. `test_forbidden_import_allowlist_is_exact` checks that any other importer still fails.
- R0 binding (ERRATA E6):
  - `make_declarations_v7.ADMISSION_CODE` = v6 `preh2_draw`/`preh2_law` + `holdout_v7.BOUND_CODE`.
  - `v7_layout.bound_code` (R0 `code_sha256`) now also covers v7/lib, v7/holdout/lib, `*.v7.diff` and every v6
    module the runners and scorers execute (`V6_EXECUTED_DIRS`).
  - `POST_R0_ALLOWLIST` stays empty.
- The conftest guard also covers holdout/preH, holdout/H, v7/preh2, the holdout and floor ledgers, the admission
  logs and RESULT-v7.md.

**O3 tests (`itests/test_holdout_v7.py`).**
- Copies equal v6, and the runner is shared.
- Identities and paths equal `draw_v7`.
- `rebind_sources` gives the same bytes.
- Fresh-process binding for each kind, the second-kind refusal, and the refusal after an early import.
- `test_admission_code_binds_holdout`, `test_bound_code_covers_v6_executed_modules`, `test_holdout_job_cmd`.
- Slow `test_synthetic_admission_freeze_receipt_runner[preH|H]` runs in a fresh child on the FC checkout:
  - a synthetic law is drawn by the unchanged rule into the bound draw path, and DECLARED/CATALOG load it;
  - wrong laws, card, `check_card` and the real guarded scorer through `admit` (admission forced, TEST ONLY);
  - freeze chain, re-freeze refused, receipt verifies, a damaged card breaks it;
  - runner `load_card`;
  - run refusals: gan is outside the FC, and r3/r4 fail on the census before any training or ledger line;
  - control 10 passes with score.

**Deviations.**
1. The holdout card is built by `holdout_v7.card` because v6 `declare_preh2.card` reads a v6-shaped draw dir. It
   reuses the copy's constants, `fairness` and the host shape check.
2. The freeze receipt binds `v5_records`/`v5_result` only because the unchanged `verify` requires them.
3. The FIELD omits `observation_field`/`r4_binding`, so the card's field and r4 checks run unchanged.
4. `bound_code` keys resolve symlinks, so v7/lib/h1_host.py is listed as v6/lib/h1_host.py.

**Blockers 1-3 closed (same day, coordinator follow-up within the approved scope).**
1. **Holdout cell scorer.**
   - `holdout_v7.Scorer`, run through `holdout_v7.py score`, scores in a fresh process bound to the holdout:
     - `score_cells.score_cell` runs on the frozen holdout card, which is loaded through the runner copy's
       `load_card` (step-C bound);
     - `score_cells_v6.dispatch_score_table` routes PRE2 (= the bound identity) to the copy's guarded scorer;
     - then the copy's `cell_provenance` runs against the holdout run ledger, the freeze receipt and the FC field;
     - finally `combine` applies the v6 `score_preh2_cell` rule.
   - The scorer refuses if `score_cells_v6` was imported before the binding, or if any stage-P module is not the
     copy.
   - `records_v7.holdout_scorer(kind)` calls the CLI once per cell. A refusal or crash gives an INVALID record.
   - Tests, run on the 2-update synthetic cell in `test_synthetic_admission_freeze_receipt_runner`:
     - the synthetic host gives INVALID (host_class);
     - with the host class and ledger line made to look real, the cell scores INCOMPLETE with no number;
     - a flipped cell.json (COMPLETE/PASS) gives INVALID;
     - another identity gives INVALID;
     - forbidden fallback: the other holdout has no frozen card, so "nothing is scored". There is no v6 PRE2 card
       and no other scorer.
   - `test_combine_rule` checks that a verdict or status flip gives INVALID, and that provenance INVALID never gives
     FAIL.
2. **`exact_run` accepts the rebound sources.** A 2-update SYNTHETIC plumbing cell runs in the tmp world in a fresh
   process, through the real runner copy and `h1_host.exact_run`. It uses a fixture subclass (never the real host), a
   synthetic ledger and the `minimal` recipe, as v6 test_run_preh2 did. h1_host was not read.
   - The host receipt's `v3_source` records all 9 rebound sources, including `../v6/lib/*` and `holdout/lib/*`.
   - Every sha equals the executed bytes and the v6 file.
   - The runner's real ledger is untouched.
   - The floor wrappers use the same `../v6/...` mechanism (records_v7.rebind_sources).
3. **Floor gate and reruns.**
   - Anchors gate:
     - `run_selection_v7.gate("floor")` now requires `w.anchors_fn(w)` to be VALID;
     - the default `real_anchors` runs `records_v7.py anchors` (`verify_anchors_real`) in a fresh process;
     - the result is logged as `anchors_check`;
     - test: `test_floor_gate_requires_valid_anchors`. Itest worlds inject a VALID stub.
   - Reruns (SPEC §7):
     - `floor_v7` accepts `--out .../<recipe>__rerun<k>` with `--rerun-decision`/`--rerun-decision-sha256`;
     - `rerun_check` requires:
       - k <= 2 and exactly k earlier attempts with cell.json;
       - a decision file under O with a matching sha, naming RERUN, the identity and the recipe as whole tokens;
       - a decision not used by an earlier attempt (v7-wrapper.json `rerun`);
       - every earlier cell.json ERROR/INCOMPLETE with no terminal number;
     - PRE1/PRE2 also require v7 ledger lines == k;
     - PRE2 passes the decision on to the copy, whose v6 `rerun_refusal` applies unchanged;
     - prefix consistency is checked by `score_cells_v7.rerun_problems`.
   - Tests in `itests/test_floor_rerun_v7.py`: the rule table, and the fresh-process ledger rule for PRE1/PRE2.
   - Reruns are manual wrapper calls, not queue jobs. The queue skips existing cells.

**Still blocking R0.**
1. **O5 re-review** of the fix pass plus this build (Claude + Grok).
2. **Owner steps.** R0 issuance, the FC and the TSA contact each need owner approval.
3. **Holdout reruns not wired.** The pre-H/H `run` CLI passes no rerun decision, and the queue does not call
   `ledger_v7.rerun`. A holdout ERROR/INCOMPLETE therefore stays unrerunnable. Either wire it before R0, or the owner
   accepts that as the rule.
4. **One untested real-path wrapper.** The `real_anchors` subprocess is only exercised by stub injection.

## Review fixes 3 (2026-12-20; Claude + Grok re-reviews, both "not ready for R0")

The 12 earlier fixes held (mutation-confirmed by the reviewers). Each item below has a test that fails on the old code.
SPEC-affecting changes are in ERRATA-v7.md E7-E12. Owner acceptance lines E1-E12 are blank there; they are for the
owner to sign.

| # | Finding | Status | Change (tests) |
|---|---|---|---|
| 1 | Holdout gate before open_law/START | fixed | `holdout_v7.check` covers several conditions: `receipt_preh2.verify` clean; card ADMITTED; card law == the draw's; `host.case` == the R0 stream contract; stream-ref bound by the freeze receipt. `status()` gives ADMITTED only then. The queue calls the `holdout_v7.py check` child (`_holdout_admitted`) before any `open_law`. `holdout_v7.py run` itself refuses without a law-ledger START covering its `--out` (`start_problems`). The scorer marks such a cell INVALID. Tests: `test_preh_not_admitted_refuses_before_open_law`, `test_real_holdout_check_refuses_without_card` (real child, no card => refused, no ledger line); `_run_cli` controls in the synthetic flow (no ledger, wrong out, unstarted recipe); "law ledger" INVALID in `_scoring_controls` |
| 2 | Holdout stream references | fixed | `holdout_v7 stream-ref` is a post-freeze step. It regenerates the line1d_v7 holdout_source reference from the accepted draw and copies initial models from the PRE2 control. The receipt is bound by the freeze receipt (`freeze_receipt` refuses without it), not by step B. `records_v7.holdout_ref` returns it only when bound. A None reference => INVALID. Tests: synthetic flow (`receipt_without_ref`, `check_before`, budget/n/init/law, `damaged_ref_check`); `test_attempt_rules_on_disk_rerun_rule_and_content_hash` (None ref); `build_records` `norefs` |
| 3 | build_records trusted caller facts | fixed | Holdout status comes from the check child per drawn holdout. `allowed` (START + RERUN), `h_started` and `h_decision` come from `ledger_v7.state`. A disagreeing kwarg is refused. Test: `test_floor_queue_loader_selection_result_end_to_end` (2 disagreeing kwargs refused, NOT_ADMITTED => BLOCKED) |
| 4 | Draw timing | fixed (design, ERRATA E7) | R*1 is anchored on FC + D1. A floor commit after FC's `floor_deadline_unix`, or a deadline that is not < t(R*1), is BLOCKED. R*2 = selection receipt + D2. D1/D2 come from R0. Each anchor needs exactly one owner `ATTEST` line. The queue refuses a draw that recorded another floor commit. Tests: `test_control_iii_draw_gate`, `test_floor_deadline_must_precede_r_star1`, `test_floor_commit_after_deadline_is_blocked`, `test_reissued_floor_commit_or_missing_attestation_cannot_anchor`, `test_reissued_floor_commit_refused_at_gate`, `test_fc_refusals[floor_deadline*]` |
| 5 | Freeze receipt bound a mutable file | fixed (E11) | The freeze receipt binds `OWNER-DECISIONS-snapshot.md` (sha) and records the source path. Test: synthetic flow (`snapshot_bound`; the owner file is edited afterwards and check stays clean) |
| 6 | Queue / holdout reruns / attempt hashing | fixed | A START without a cell is skipped and logged `needs_rerun`; the others and r4 run. `run_selection_v7.py rerun` writes `ledger_v7.rerun`, then runs `holdout_v7 run --out <recipe>__rerun<k> --rerun-decision ...`. Holdout attempts always hash `cell.json` + host receipt. `resolve` makes these INVALID: a COMPLETE attempt without a hash, an earlier attempt that is not ERROR/INCOMPLETE or has a terminal number, and more than 1 + 2 attempts. Tests: `test_start_without_cell_is_skipped_and_rerun_wired`, `test_attempt_rules_on_disk_rerun_rule_and_content_hash`, `test_close_h_not_run_needs_decision` |
| 7 | draw() inputs and re-verification | fixed (E8) | The PRE2 / pre-H laws are read from the bound draw results; `exclusions_sha256` is stored. The manifest check and chain_problems run before the beacon fetch. The BLS material is stored. `reverify_draw` runs at every holdout gate: randomness == sha256(sig), previous-round link, BLS, seed, re-executed draw, same law. Tests: `test_reverify_detects_tampered_beacon_law_and_inputs`, `test_pre2_and_manifest_checked_before_the_beacon`, H draw `_reverify` |
| 8 | Production drivers | fixed | `run_selection_v7.py draw preH\|H`, `rerun`, `close-h-not-run`; `holdout_v7.py admit` (card, admit, freeze), `stream-ref`, `freeze-receipt`, `check`, `run`, `score`; `records_v7.py records --stage floor\|preH\|H` and `anchors --v7 --worktree`. These are all bound code. The real-network paths (draw, admit) are not executed in phase A |
| 9 | R0 binds data inputs | fixed (E9) | `make_declarations_v7.r0_inputs` binds: `INPUT_FILES` (dev cards, CONTROL_CELLS cell + host receipt, step-B anchors + manifest, v4/v5 manifests, PRE2 draw + card, v6.1 H1 lock, v6/py.txt, v6/preh2 code); the TSA CA; the checkout source digest; python/torch/numpy/scipy. Tests: `test_r0_fc_from_real_cards`, `test_r0_binds_inputs_environment_and_delays[*]` |
| 10 | Children refuse unbound code | fixed | `v7_layout.code_guard` checks that bound code == R0 and that every loaded module under O is bound (R0 code, admission code, input `.py`, `V6_PINNED`, which is empty). It runs in the floor wrapper (before each runner), in V6Scorer, and in `holdout_v7` main after bind, after the scorer and after the runner import. Tests: `test_loaded_modules_are_all_bound[*]` (fresh bound child; negative control: v7help), `test_code_guard_refuses_changed_or_unbound`. These replace the hand-picked coverage test |
| 11 | Byte-copy root bug | fixed | admit/declare/receipt/run_preh2 now take their roots from the bound common: `V6 = common.V6`, declare `common.O/"v6"`, `LOG = common.HOLDOUT_ADMISSION_LOG`, control 10 via `holdout_v7.py fresh`. There are no sys.path inserts, and each copy has a declared `.v7.diff`. bind() patches none of these. Test: `test_copy_roots_fresh_process[*]` |
| 12 | Vacuous tests | fixed | wrong-law set is now exact; `assert ident` was replaced; there is a real `records_v7.py anchors` child on a one-anchor fixture (archived R8A/minimal copied in). It is fingerprint-equal; a damaged per-check sha gives "per-check sha256 differ" for that anchor. Test: `test_real_anchors_cli_detects_wrong_fingerprint`. `real_anchors` now passes `--v7`/`--worktree` (it used to ignore a tmp world) |
| 13 | Hygiene | fixed | The stray `v7/=3.8,` and `holdout/lib/__pycache__` are deleted. Causes: `=3.8,` came from a shell `eval` of the py.txt line (zsh read `>=3.8,<4` as a redirection); `__pycache__` came from one `python3` run without `-B`. The conftest guard now stat-guards the v7 code dirs, flags any `__pycache__` under them, and flags any new top-level v7 entry |
| S3 | Arms ledger (Claude finding 11) | deferred (design) | `DESIGN-S3-arms.md`: hash-chained, timestamped, owner-attested arms ledger bound by FC. Not built |

Also fixed while testing: `loaded_code_problems` skipped modules with a relative `__file__` (torch `_ops`), which made the
anchors child crash. `holdout_v7.check` reports a damaged stream-ref sidecar as a problem instead of raising.

Full suite after fix pass 3: **201 passed, guard ok** (`v7/logs/v7-itests.log`). The new tests target the new
behaviour, and several call APIs the old code did not have. They were not re-run against a reverted copy of the
old code, so this pass has no mutation check.

**Deviations.**
1. A holdout run that is killed before it writes cell.json cannot be rerun. The SPEC rerun rule reads status and the
   terminal number from the prior cell.json. Such a recipe stays START-without-cell, which is logged as `needs_rerun`
   and scored NOT_RUN/INVALID, until an owner decision. This is recorded as ERRATA E12.
2. `holdout_v7.check` does not itself re-verify the beacon. The BLS/seed/re-draw re-verification runs in the queue gate
   (`_accepted_draw`) before every START. The runner's own refusal depends on that START.

**Still blocking R0.** Re-review of fix pass 3; owner acceptance of ERRATA E1-E12; owner decision on S3 (build the arms
ledger or accept FC's self-reported counts); then the owner steps (R0 issuance, TSA contact).

## Review fixes 4 (2026-12-20; Claude re-review 3: 12 of 31 mutants survived; Grok: E7 gates do not stop the attacks they name)

SPEC-affecting changes are in ERRATA-v7.md E13-E18 (E16 proposes rejecting E12's last sentence). Owner acceptance lines
E1-E18 are blank; they are for the owner to sign.

| # | Finding | Status | Change (tests) |
|---|---|---|---|
| 1 | D1 deadlock (600/600 can never meet deadline < t(R*1)) | fixed (E13) | R*1 = first round with t >= max(genTime(FC) + D1, `floor_deadline_unix` + 600). The R0 `floor_deadline_cap_seconds` (7 d) caps the deadline. R*1 stays anchored on the FC token. Tests: `test_control_iii_draw_gate`, `test_floor_deadline_cap_and_late_floor`, `test_r_star1_anchored_on_fc_not_floor_token` (FC and floor tokens straddle a period; kills 4a) |
| 2 | Attestations time-bound, not mutable-file based | fixed (E14) | Each ATTEST, H approval, H_NOT_RUN and RERUN decision is its own owner file in `v7/owner/decisions/` with `.sha256` + `.tsr` (`commit_v7.owner_file`). Timing: attestation token after the anchor token and before t(R*); approval/H_NOT_RUN before t(R*2); RERUN before its attempt. The draw records the snapshots, and gates after an ACCEPTED draw verify those snapshots, not the live dir. A duplicate attestation, or a missing/late one once R* has passed, gives a written BLOCKED. A gate refusal after an ACCEPTED draw writes `selection/ABANDONED-<kind>.json` (final, non-confirmation; shown in records). The ERRATA documents pre-arming draw -> admit -> freeze -> run. Tests: `test_attestation_files_recorded_snapshot_and_late`, `test_h_draw_selection_attestation_missing_or_duplicate`, `test_reissued_*`, `test_tampered_draw_result_refused_at_gate` (ABANDONED, final), `test_h_gate_refuses_approval_stamped_at_or_after_r_star2`, `test_close_h_not_run_needs_stamped_decision`, `test_rerun_rules_from_prior_cell_on_disk`, `test_rerun_check_rules` (floor) |
| 3 | draw() accepted unverified beacons; check() and queue did not reverify | fixed | Before ACCEPTED, draw() runs `beacon_problems`: randomness == sha256(sig), previous-round link, BLS through `bls`. The old "bad signature ACCEPTED" test now expects BLOCKED. `holdout_v7.check` calls `draw_problems` (reverify_draw) first. `status()` is ADMITTED only for an empty `Checked`. The queue `_accepted_draw` runs reverify_draw, including the inputs compare. Tests: `test_draw_verifies_beacon_before_accepting`, `test_reverify_detects_tampered_beacon_law_and_inputs`, `test_status_needs_checked_result` (1c), `test_gate_reverifies_bls_and_recorded_inputs` (6e, 6f), synthetic flow `forged_draw_check` |
| 4 | E12 (killed run cannot be rerun) | fixed (E16, REJECT E12 proposed) | START without cell.json + `run_start` in the run ledger = INCOMPLETE, no number, rerunnable. `ledger_v7.rerun`, the queue and `records_v7.attempt_dirs` count started dirs; a gap in k is refused. Tests: `test_rerun_after_start_without_cell_is_incomplete`, `test_rerun_after_start_without_cell_run_start`, `test_attempt_dirs_count_started_dirs_and_refuse_gaps` |
| 5 | R0 inputs, TSA CA, environment, checkout | fixed (E15) | `v7_layout.inputs_problems` re-hashes every `inputs_sha256` entry and compares the pinned CA (`declarations/tsa-ca-digicert-trusted-root-g4.pem`) and python/torch/numpy/scipy. It runs in `_common` before any token read, in `draw`, and in every child's `code_guard`. Children run `v7_layout.interpreter()` (v6/py.txt), never `sys.executable`. R0 binds `checkout_commit` (clean tree). FC must descend from it, and FC records the v6-style `scope` (outside-allowlist files disclosed). Tests: `test_gate_reverifies_r0_inputs_ca_and_environment` (8b, 8c), `test_code_guard_rehashes_inputs_ca_and_environment`, `test_pinned_tsa_ca_and_interpreter`, `test_r0_refuses_dirty_checkout`, `test_fc_refuses_commit_not_descending_from_r0`, `test_fc_binds_scope_entry_rule_and_pin`, `test_gate_refuses_fc_scope_base_or_entry_rule[scope]` |
| 6 | r4 pin | fixed (E17) | R0 `r4_pin` = v6 r4 recipe_dict_sha256 (a4b7500d...). FC refuses another r4, and every gate re-checks it. Tests: `test_r0_fc_from_real_cards`, `test_gate_refuses_fc_scope_base_or_entry_rule[r4]` |
| 7 | Surviving mutants 1b, 1c, 3b, 3c, 4e, 4g, 6e, 6f, 8b, 8c | fixed | `test_h_gate_refuses_when_h_not_admitted` (1b), `test_status_needs_checked_result` (1c), `test_ledger_facts_derive_h_started_and_rerun_allowed` (3b, 3c), `test_h_draw_selection_attestation_missing_or_duplicate` (4g), `test_gate_recorded_floor_commit_and_live_attestations` (4e), `test_gate_reverifies_bls_and_recorded_inputs` (6e, 6f), `test_gate_reverifies_r0_inputs_ca_and_environment` (8b, 8c) |
| 8 | freeze_receipt stuck state | fixed | All checks run before any write, and the owner snapshot is written last. Test: `test_freeze_receipt_refusal_writes_nothing` (NOT_ADMITTED and broken chain leave no snapshot) |
| 9 | check() vs current anchor/FC | fixed | check() compares the freeze receipt's anchor and field_commit shas with the current floor commit / selection receipt and FC. Test: synthetic flow `moved_anchor_check` |
| 10 | start_problems prefix match | fixed | Exact out equality (both kinds, incl. `.../minimal`). Test: synthetic flow `_run_cli` controls |
| 11 | H rerun gate / real_holdout_status | fixed | The rerun gate re-verifies the stamped approval file. `real_holdout_status` / check children use the pinned interpreter. Tests: `test_start_without_cell_is_skipped_and_rerun_wired`, `test_pinned_tsa_ca_and_interpreter` |
| 12 | S3 arms ledger | fixed (cheap subset, E18); full ledger deferred | `make_declarations_v7.py entry` writes and stamps `candidates/ENTRY-STOP-RULE.json` before arm 1. FC binds its sha. Gates check that it is the stamped receipt and that its token is before FC's. Arm counts are labelled "self-reported (not verifiable)" in FC, RESULT and the board. The full arms ledger (`DESIGN-S3-arms.md`) is deferred. Tests: `test_fc_refuses_unstamped_entry_rule`, `test_gate_refuses_fc_scope_base_or_entry_rule[entry, late_entry]` |

**Bug found while testing:** `draw_v7.exclusions_sha256` called `float()` on real line3_law `Component` objects. The real
draw() and reverify_draw would have crashed. It now encodes components with their own `to_dict()`. The synthetic flow
uses the real exclusion references; mutant `bug-exclusions-component` is killed.

**Mutation check (own; `/tmp` APFS clones of O; driver `/tmp/v7fix/mut.py`, not kept in O).** Each fix was reverted in a
clone and its tests were run. There were 41 mutants. 35 were killed on the first run. 5 survived:
- the H approval `before=t(R*2)` at the queue gate;
- the gate scope-base check;
- the gate entry-rule call;
- the entry token < FC token check;
- the gate r4 pin check.

1 more (`start_problems` exact) was run on the wrong test selection. Four tests were added: `test_h_gate_refuses_approval_stamped_at_or_after_r_star2` and `test_gate_refuses_fc_scope_base_or_entry_rule[scope|entry|late_entry|r4]`. On re-run all 41 were killed, and the start-exact mutant was killed by the synthetic flow. The mutants cover:
- the D1 deadline term, cap and 4a floor anchor;
- the recorded snapshot, late and duplicate attestation, ABANDONED, approval/H_NOT_RUN/RERUN/floor-rerun stamping;
- the draw beacon check, randomness, previous link and BLS call;
- the check() draw_problems call, `Checked` status, gate reverify and inputs compare, the H admitted check;
- E16 run_start, attempt gaps and dirs without a cell;
- the inputs re-hash, CA and environment compares, the gate inputs call, scope ancestry and base, dirty checkout, pinned interpreter;
- the r4 pin in FC and at the gate;
- ledger_facts h_started and RERUN-allowed;
- freeze order, check anchor compare, start exact, entry rule;
- exclusions encoding.

`run_selection_v7.draw` (network, `pragma: no cover`) also calls `inputs_problems`. Its own call is not exercised.

Full suite after fix pass 4: **234 passed, guard ok** (`v7/logs/v7-itests.log`, 16.6 min).

**Still blocking R0.** Re-review of fix pass 4; owner acceptance of ERRATA E1-E18 (incl. the E16 rejection of E12's last
sentence); then the owner steps (`entry` before arm 1, R0 issuance from a clean checkout, TSA contact).

## Review fixes 5 (2026-12-20; round 4: Claude 24 mutants, 20 killed fast; Grok adversarial-designer attacks; owner addendum 2)

Threat model (owner addendum 2): a fallible, honest designer. Pre-stamping several FCs, or both APPROVE H and H_NOT_RUN,
is a disclosed residual risk and is not defended. There are no signatures and no public log. D1 = D2 = 24 h.
SPEC-affecting changes are in ERRATA-v7.md E19-E25. E12's last clause is marked superseded by E16, so every line can be
ACCEPTED. Owner acceptance lines E1-E25 are blank.

| # | Finding | Status | Change (tests) |
|---|---|---|---|
| 1 | BLOCKER: v5/lib/preh1_draw.py (loaded by v6 preh2_draw via real_draw_fns) unbound, so real check/run refuse and pre-H ABANDONs | fixed (E23) | Bound in `ADMISSION_CODE` (R0). The LOADED child now also runs `draw_v7.real_draw_fns()` and imports run_selection/result/rank. It asserts `loaded_code_problems == []`, that preh1_draw is loaded, and that dropping its binding is reported. Positive end-to-end: in the synthetic flow, the real `check` CLI (fresh process, code_guard, real draw functions) returns ADMITTED with no problems, and `run` on the START's out dir passes start_problems + check + code_guard and reaches the runner, which refuses only because the cell exists. Tests: `test_loaded_modules_are_all_bound` (fast), `test_synthetic_admission_freeze_receipt_runner` (slow: a fast version is not possible because admission + the real draw take minutes) |
| 2 | ABANDONED only for holdout-object failures; preflight outside it | fixed (E20) | `run_selection_v7.preflight` runs before the gate as a plain, retryable refusal. It covers R0 inputs, CA, interpreter + numeric-stack files, stage order (FC, floor commit, freeze receipt; H: opened pre-H ledger, selection receipt, selection.json, H freeze receipt), the approval file and its given sha (typo guard), and one H decision. No `ABANDONED-preH` once a selection receipt exists. Added `v7/py.sh` (pinned interpreter; How to run). Tests: `test_preflight_is_retryable_never_abandoned`, `test_no_abandoned_preh_after_selection_receipt`, `test_h_preflight_one_decision_and_approval_sha` |
| 3 | D1 = D2 = 24 h; R*2 anchored like R*1; FC deadline checked right after the token | fixed (E19) | `DRAW_DELAYS` = 86400/86400 and `ATTEST_WINDOW` = 3600 in R0. R*2 = first round >= max(genTime(floor commit) + D2, floor-commit `selection_deadline_unix` + W). `MD.fc` validates the deadline against its token and cap at once (BLOCKED, logged). Tests: `test_r0_declares_24h_delays_and_window`, `test_control_iii_draw_gate` (R*2 formula), `test_fc_deadline_checked_right_after_token`, `test_h_draw_needs_selected_receipt_and_approval_before_beacon` (anchor = FLOOR-COMMIT) |
| 4 | Bound production drivers | fixed | `make_declarations_v7.py floor-commit --selection-deadline-unix`, `selection-receipt --h-run-deadline-unix`, `owner-file --name N (--text/--text-file/--attest ANCHOR)` (never overwrites; .sha256 + .tsr). Test: `test_bound_drivers_floor_selection_owner_file` |
| 5 | E12/E16 contradiction | fixed (ERRATA) | E12's last clause is marked "[superseded by E16]". The sign-off rule states that supersessions let every line be ACCEPTED |
| 6 | Floor killed-run deadlock | fixed (E22) | `floor_v7` appends a hash-chained `run_start` line (`v7/logs/floor-runs.jsonl`) before the runner. `rerun_check` uses `LG.prior_cell(cell, run_ledger)`. Tests: `test_killed_floor_run_is_rerunnable_with_run_start`, `test_floor_queue_loader_selection_result_end_to_end` (run_start line) |
| 7 | close_h_not_run | fixed (E21) | Refused once an H draw result exists. Exactly one H decision file. Runs inputs_problems. The CLOSE line records the decision path, sha, tsr sha and genTime, and `records_v7.ledger_facts` re-verifies them. Tests: `test_close_h_not_run_one_decision_before_draw_and_reverified`, `test_h_not_run_retires_records_law_and_blocks_draw` |
| 8 | Missing anchor after t(R*) = BLOCKED; H_PENDING / H_LAPSED | fixed (E19, E22) | `commit_v7._anchor_token`: a missing or unstamped floor commit / selection receipt is Refused before t(R*) and Blocked at or after it. The selection receipt declares `h_run_deadline_unix`; rank gives H_PENDING before it and H_LAPSED (non-confirmation) after it. Tests: `test_control_iii_draw_gate`, `test_h_pending_then_lapsed_from_selection_deadline`, `test_rank_truth_table` (4 rows) |
| 9 | Gate recomputes FC scope; 60 s margin | fixed (E23, E19) | `_common` compares `CM.scope(repo, R0 commit, FC commit)` with the FC's recorded scope. `owner_file(margin=60)` applies to attestations, the H approval (gate and `draw_v7.draw`) and H_NOT_RUN. Tests: `test_gate_recomputes_fc_scope`, `test_scope_needs_descent_from_r0_commit`, `test_attestation_files_recorded_snapshot_and_late` (gt + 59 refused, gt + 60 accepted), `test_h_draw_approval_needs_margin_before_r_star2` |
| 10 | Interpreter + numeric-stack file hashes | fixed (E23) | R0 `environment_files` (interpreter binary; torch/numpy/scipy RECORD + `__init__.py`), re-hashed by `inputs_problems` (gates, children, preflight). The floor sidecar records them, and `records_v7.sidecar_env_problems` makes a differing cell INVALID (V6Scorer, anchors). Tests: `test_preflight_is_retryable_never_abandoned`, `test_code_guard_refuses_changed_or_unbound`, `test_sidecar_env_problems`, `test_real_anchors_cli_detects_wrong_fingerprint` |
| 11 | Fast unit tests for check_reverify, check_anchor, start_exact; h_appr_draw | fixed | `test_check_reverifies_draw_first`, `test_check_anchor_and_fc_are_current`, `test_start_problems_exact_out`, `test_h_draw_approval_needs_margin_before_r_star2` |
| 12 | Claim wording and residuals | fixed (E24, E25) | The CEILING and H_CONFIRMED headline say "two post-commitment draws from one family, host and initialization, not independent trials" and point to E25 (residuals R1-R8). SPEC is unedited: E24 states the reading. Test: `test_claim_wording_e24` |
| - | Owner signatures, public append-only log, E7 uniqueness commitment, runner-stamped cell.json (Grok 7) | deferred | Listed as residuals in E25 |

Mutation check (fix pass 5): each fix was reverted in a /tmp clone (`cp -cR`) and its named test run with `pt.sh -x -k`.
All 25 were **KILLED**: P5-1 preh1_draw unbound (by the LOADED child alone), P5-2 preflight call, P5-2 ABANDONED-preH after
the selection receipt, P5-3 FC deadline after token, P5-3 R*2 anchor, P5-4 floor-commit deadline, P5-4 owner file never
rewritten, P5-6 floor run_start, P5-7 close after draw / one decision / CLOSE re-verify, P5-8 H_LAPSED, P5-8 missing anchor
BLOCKED, P5-9 scope recompute / owner-file margin / draw approval margin, P5-10 environment_files / sidecar env / anchor
sidecar env, P5-11 check_reverify / check_anchor / start_exact / h_appr_draw, P5-12 wording, and 5-scope-ancestry
re-targeted to `commit_v7.scope`. The fix pass 4 mutants were not re-run.

Full suite after fix pass 5: **257 passed, guard ok** (`v7/logs/v7-itests.log`, 27.2 min; includes the slow synthetic flow with the positive `check` -> ADMITTED and `run` -> runner controls).

**Still blocking R0.** Re-review of fix pass 5. Owner acceptance of ERRATA E1-E25. Then the owner steps: `entry` before arm 1,
R0 issuance from a clean checkout, and TSA contact.

## Review fixes 6 (2026-12-20; round 5: Claude + Grok, fallible-honest-designer model; E25 residuals not re-reported)

SPEC-affecting changes are in ERRATA-v7.md E26 (queue, decisions, stage records) and E27 (timing, transport, offline).
`PREREG-PLAN-v7-ADDENDUM.md` restates the E19-E27 clock (24 h D1/D2, R*2 anchoring, retryable vs final refusals, real
ledger paths, H_PENDING/H_LAPSED) and lists the SPEC §2.3 and PREREG draft-2 sentences it supersedes; SPEC and PREREG
are unedited. Owner acceptance lines E1-E27 are blank.

| # | Finding | Status | Change (tests) |
|---|---|---|---|
| 1 | Law/run loss from ordering | fixed (E26) | `run_phase`: gate, then every argv built and checked (`_check_argv`: a non-empty list, absolute .py scripts exist) and logged `plan`, before the law is opened or any START / H lock / RERUN is written. `--runner` is derived per phase (`runner_for`: anchors/floor -> floor, preH/H/rerun -> holdout); a mismatch, a `--runner` for draw/close, or rerun of floor is refused in `main` before `World()`. A queue `run_start` line (`v7/logs/queue-<kind>-runs.jsonl`) is appended immediately before each subprocess (`run_end` after). START without cell and without run_start (queue died before launch) is relaunched under the same START (`resume`); with a run_start it is INCOMPLETE (`needs_rerun`). An H lock without START resumes only if it is this run's lock (`ledger_v7.resume_h_lock`: recipes, selection.json sha, approval sha). A RERUN line never launched is relaunched with its own decision (no second line); another decision is refused. Tests: `test_runner_derived_and_no_runner_writes_nothing`, `test_h_lock_without_start_resumes_only_its_own`, `test_rerun_line_never_launched_is_relaunched`, `test_start_without_cell_is_skipped_and_rerun_wired`, `test_queue_preh_and_h` |
| 2 | ABANDONED only for named holdout-object failures | fixed (E26) | `HoldoutFailure` is raised only by verify_draw / reverify_draw failures and by a check result that is NOT_ADMITTED or whose problems are all holdout-object problems (card, freeze receipt, draw law/reverify, host.case, stream reference). `_gate` writes ABANDONED only on `HoldoutFailure`; `_common` (git scope, census, inputs), a crashed check child, a missing file, mixed problems and a Blocked are retryable. Tests: `test_only_holdout_object_failures_abandon` (8 cases), `test_h_gate_refuses_when_h_not_admitted` |
| 3 | Selection receipt only for a closed selection | fixed (E26) | `build_selection_receipt` refuses unless the recomputed status is SELECTED_PRE_H or PREH_FAIL. `close_h_not_run` requires a SELECTED_PRE_H selection receipt and no H draw result. Tests: `test_bound_drivers_floor_selection_owner_file` (UNDETERMINED refused), `test_close_h_not_run_needs_selected_pre_h_receipt` |
| 4 | Stage records froze early | fixed (E26) | `records_v7.stage_open_problems`: before the stage deadline (FC floor deadline / selection deadline / H run deadline), `records --stage` refuses while an attempt of that stage is open (started, no cell; or ERROR/INCOMPLETE with no number and reruns left), the floor has FLOOR_UNDETERMINED, or the selection is UNDETERMINED / H_PENDING. After the deadline it freezes as it stands. Test: `test_stage_records_do_not_freeze_early` |
| 5 | One-decision deadlock | fixed (E21 corrected, E26) | `h_decision_files` counts only stamped H_NOT_RUN files and stamped APPROVE H files naming the selected recipe and the current selection.json sha; a wrong-sha or unstamped file is ignored; a stamped `WITHDRAW <sha>` file retires a file. Tests: `test_h_preflight_one_decision_and_approval_sha`, `test_close_h_not_run_one_decision_before_draw_and_reverified` |
| 6 | H run deadline; ABANDONED / H_LAPSED labels | fixed (E26, E27) | `selection-receipt` pre-checks t(R*2) < h_run_deadline <= t(R*2) + cap. `h_deadline_check` refuses H (preflight, lock/START, every launch, rerun) at or after it. An H START/RERUN or cell completion at or after it sets `h_late` -> H_LAPSED (final). ABANDONED is its own final non-confirmation in rank, RESULT and R0 `outcome_labels`; R0 attestation text says the 60 s margin. Tests: `test_h_run_deadline_refuses_and_late_h_is_lapsed`, `test_rank_truth_table`, `test_r0_*` labels |
| 7 | Deadlines before the token; clean timestamp retry | fixed (E27) | `fc` pre-checks floor_deadline in (now, now + cap - 60]; `floor-commit` pre-checks the selection deadline in (t(R*1), t(R*1) + cap] (anchor moved from the floor-commit token to t(R*1) in `commit_v7.r_star_for` too) and > now, and refuses within 60 s of the FC floor deadline; `selection-receipt` refuses within 60 s of the selection deadline. Every token step refuses before writing when no transport is given. New `stamp --receipt`. `commit_v7.timestamp` binds an existing .tsr that verifies (kill between .tsr and sidecar) and refuses a foreign one. Tests: `test_fc_deadline_checked_right_after_token`, `test_bound_drivers_floor_selection_owner_file`, `test_post_token_deadline_checks`, `test_timestamp_recovers_kill_between_tsr_and_sidecar`, entry/r0 no-transport tests |
| 8 | ERRATA supersession and addendum | fixed | E6 Today list, E7 (R*2 by E19, deadline anchor by E27), E14 (ABANDONED scope by E20/E26) marked; E20/E21/E22 texts match code; `PREREG-PLAN-v7-ADDENDUM.md` written |
| 9 | 7 surviving mutants | fixed | `test_r_star_formulas_with_declared_window` (W = 3600; D2 7200 with a late floor commit, D2 600), `test_margin_boundary_close_and_gate_approval` (59 s refused / 60 s accepted, close and gate), `test_close_line_refuses_a_restamped_decision`, `test_post_token_deadline_checks` |
| 10 | Offline children; media pins | fixed (E27) | `v7_layout.interpreter` inserts `UV_OFFLINE=1` and `--offline` into the v6 line (py.txt untouched); every child goes through it (admit's `fresh` child uses its own already-offline interpreter). `environment_files` adds matplotlib and Pillow (range-pinned in py.txt) RECORD + `__init__.py`. Test: `test_pinned_tsa_ca_and_interpreter` |
| 11 | How to run completeness | fixed | See "How to run": runner derivation, floor reruns, approval flags, stamp, recipe-json, board, S3 schemas |

Mutation check (fix pass 6): each fix was reverted in a /tmp clone (`cp -cR`) and its named tests run with `pt.sh -x -k`
(`/tmp/v7fix/mut.py <clone> p6`). All **35 KILLED**: P6-1 plan before law / check_argv / runner mismatch / run_start
line / resume-lock check / pending RERUN / pending RERUN decision; P6-2 abandon on any refusal / object-only / NOT_ADMITTED;
P6-3 selection status / close needs SELECTED_PRE_H; P6-4 stage open attempt / undetermined / deadline; P6-5 wrong sha /
WITHDRAW / unstamped; P6-6 H deadline (> vs >=) / h_late / rank H_LAPSED / rank ABANDONED / R0 labels; P6-7 FC pre-check
/ selection-deadline anchor / H-deadline anchor / `r_star_for` R*1 anchor / tsr recovery / transport first; P6-9 R*1 W
hard-coded 600 / R*2 floor term / post-token floor check; P6-10 `--offline` / Pillow env file; and 5-pinned-interpreter
re-targeted. Three survived the first pass (a no-op plan mutant, a NOT_ADMITTED case whose problem text was also an
object problem, no Pillow assertion); tests were tightened and all three were then killed.

Full suite after fix pass 6: **283 passed, guard ok** (`v7/logs/v7-itests.log`, 23.6 min). The first full run had one
failure, a stale expectation in `test_start_without_cell_is_skipped_and_rerun_wired`: the argv is now built before the
decision-sha refusal. The test now asserts that the refusal wrote no RERUN line.

**Still blocking R0.** Re-review of fix pass 6. Owner acceptance of ERRATA E1-E27. Then the owner steps: `entry` before
arm 1, R0 issuance from a clean checkout, and TSA contact.

## Review fixes 7 (2026-12-20; round 6, Claude + Grok: one defect class, crash/transient-failure windows)

The SPEC-affecting changes are in ERRATA-v7.md: E28 (atomic resumable writes, the failure classification table, the
overlap lock, `stamp` dispatch, the pre-H deadline guard, redaction), E29 (H lateness from the selected candidate's
lines only, no mtime) and E30 (floor UNDETERMINED residual). The acceptance paragraph's citations were corrected:
E7's and E19's deadline anchors are superseded by E27(a), not E26, and the superseding list is now E13/E19/E26/E27.
E14, E20, E26(b) and E27(b, d) carry amendment notes. `PREREG-PLAN-v7-ADDENDUM.md` now covers E28-E30. SPEC and PREREG
are unedited. Owner acceptance lines E1-E30 are blank.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| A | Atomic, idempotent-resumable writes | fixed (E28 A) | `v7_layout.atomic_write` is the one writer: temp file, fsync, `os.replace`, or `os.link` for an exclusive create, then a directory fsync. `write_once` handles idempotent creates. Every writer in the table below uses them. Tests (crash injection between each pair of writes, then retry): `test_atomic_write_never_publishes_partial`, `test_write_receipt_kill_before_sidecar_resumes`, `test_timestamp_crash_windows`, `test_owner_decision_kill_at_each_publish_step[0-3]`, `test_owner_decision_tsa_down_is_transient_and_unstamped_never_counts`, `test_freeze_kill_at_each_publish_step[0-6]`, `test_freeze_kill_while_staging_is_discarded`, `test_freeze_receipt_kill_between_snapshot_receipt_sidecar[0-2]`, `test_draw_result_kill_before_sidecar_completed`, `test_abandoned_label_kill_before_sidecar_completed`, `test_torn_h_lock_without_start_is_replaced`, `test_live_launch_is_skipped_dead_one_relaunched`, `test_timestamp_recovers_kill_between_tsr_and_sidecar` (torn token set aside; a bound non-verifying token refused) |
| B | Failure classification | fixed (E28 B; E14/E20/E26(b) amended) | New `v7_layout.Transient(Refused)`: always retryable and never turned into a label. `commit_v7.tsa_check`: "does not verify" or no granted time is about the token; openssl that cannot run is Transient. `draw_v7.beacon_problems`: only a BLS verifier that answers "does not verify" is an object problem; could not run, timeout, uv cache, environment or exit != answer are Transient. A beacon fetch failure is Transient (R* is fixed, so a re-fetch is not a re-draw) and writes nothing. `records_v7.real_holdout_status` and `holdout_scorer`: cannot run, timeout, crash, no parsable status or record, and RETRY are Transient; only a parsed answer is final (scorer refusal -> INVALID; check NOT_ADMITTED / object problems -> ABANDONED). `holdout_v7.check` reports partial writes as `retry:`, and `status` maps them to RETRY. `run_selection_v7._child` makes the anchors/holdout check children Transient on OSError/timeout. `main` prints `(transient, retry)`. Tests: `test_bls_classification`, `test_holdout_children_crash_is_transient`, `test_draw_once_blocked_paths_and_verify` (fetch failure: Transient, nothing written), `test_only_holdout_object_failures_abandon` |
| C | Overlapping calls | fixed (E28 C) | `World.lock()` (flock on `v7/logs/.queue.lock`) covers the re-read, the cell-without-START check, OPEN, the H lock, START, RERUN, the exclusive out-dir mkdir and the `run_start` line (`_launch`, with pid). It is released before each child. A second caller sees the lines: holdout jobs are skipped when launched; anchors/floor are skipped when a `run_start` without `run_end` has a live pid (`v7/logs/queue-floor-runs.jsonl`). `rerun`, `close_h_not_run` and `draw` decide under the same lock. Tests: `test_overlapping_queues_launch_each_job_once` (two threads, widened decision window; 9 launches, not 18), `test_live_launch_is_skipped_dead_one_relaunched` |
| D | `stamp --receipt` dispatch | fixed (E28 D) | `stamp` dispatches on the schema. FC, the floor commit and the selection receipt run their own step's pre-token check (`_fc_checks`, `_floor_checks`, `_selection_checks`, shared with the original steps), but only when no verifying token exists (`_has_token`). They always run the post-token checks; lateness is logged and raised BLOCKED. An owner file, published or under `.staging`, resumes `owner_decision`. The original steps also skip the now-dependent pre-check when a token already exists (a resumed step). Tests: `test_stamp_dispatch_runs_the_steps_deadline_checks`, `test_owner_decision_kill_at_each_publish_step[1,3]` |
| E | H completion time | fixed (E29; E27(b) amended) | `records_v7.h_times(v7, st, selected)` uses the selected candidate's START/RERUN lines and the chained queue `run_end` lines of its attempts. There is no mtime fallback, and r4 is ignored. `ledger_facts` passes `selection.selected`. Test: `test_h_times_selected_only_no_mtime` |
| F | pre-H deadline guard | fixed (E28 F) | `preh_deadline_check`: pre-H OPEN, START, each launch and RERUN refuse at or after floor-commit `selection_deadline_unix` - 60 s. Test: `test_preh_deadline_guard_start_launch_rerun` (-60 refused and nothing written; window closing after the first launch; rerun) |
| G | Redaction | fixed (E28 G) | `World.redact` maps draw-result names to "draw result", `holdout/<kind>/` to `holdout[<kind>]:` and accepted law shas to `<law sha>`. `qlog = JLog(clean=redact)`, and the ABANDONED reason and `main`'s refusal message are redacted. Tests: `test_refusal_text_is_redacted_and_never_breaches` (a later phase still runs), `test_control_iv_barrier_grep` (an unredacted writer is still caught) |
| H | Floor UNDETERMINED without an owner mechanism | declined, documented (E30) | Recommendation: no `DROP <recipe>` file. A DROP would be an owner choice made after seeing floor results that changes which candidate can be selected. After the FC floor deadline the floor stage freezes, `floor_outcome` refuses the floor commit, and the outcome is UNDETERMINED (final for this R0; a new field needs a new FC). There is no deadlock: stage records freeze after the deadline (E26 d) |
| I | ERRATA / ADDENDUM text | fixed | Acceptance citations are corrected (E27(a); the list now includes E27). E14's second-attestation rule counts stamped files only. E14, E20 and E26(b) point to the E28(B) table. E27(b) is amended by E29 and E27(d) by E28. The addendum covers H lateness, the pre-H guard, stamp dispatch, resumable writes, transient refusals and the queue-floor ledger |
| J | Surviving mutants M10, M16; crash tests | fixed | M10: `test_h_deadline_checked_per_launch_and_rerun_m10`. The deadline falls after the first H child, so the r4 launch refuses; it also falls right after the rerun's gate, so rerun's own check refuses. M16: `test_selection_deadline_slack_boundary_m16` (-59 refused and nothing written; -60 passes) and the floor equivalent in `test_stamp_dispatch_runs_the_steps_deadline_checks`. Crash tests: see A |

**Writer table** (protocol path; every writer is atomic, and a retry with the same bytes completes it):

| Writer | Writes, in order | Crash windows | Recovery |
|---|---|---|---|
| `make_declarations_v7` r0 / entry / fc / floor-commit / selection-receipt | receipt (`write_once`), sidecar line, token (temp file, verify, `os.link`), sidecar `.tsr` line | after the receipt; after its sidecar line; after the token link | Re-run the step with the same inputs (same bytes), or `stamp --receipt P`. The pre-check is skipped once a verifying token exists; the post-checks always run (BLOCKED if late). A torn, unbound `.tsr` is set aside |
| step-b `stream-refs.json`, step-c `manifest.json` | receipt, sidecar line | between | Re-run the step (same bytes) |
| `recipe-json` | `RECIPE.json` (`write_once`) | none (atomic) | Re-run; an equal dict is kept |
| `owner-file` | staging: file, sidecar, token (temp + link); publish: `.tsr`, `.sha256`, file; remove the staging | any step | Re-run with the same text, or `stamp --receipt` on the staged or published file. An unpublished or unstamped file never counts; a different text is refused |
| `draw_v7.draw` draw-result | receipt, sidecar line | between | The next draw call binds the sidecar and refuses a re-draw; `check` reports `retry: draw result incomplete` |
| ABANDONED label (`_gate`) | receipt, sidecar line | between | The next gate binds the sidecar (still final) |
| `holdout_v7.freeze` (step-B card, manifest, .sha256, derivation, card, step-C manifest, .sha256) | staging 00-06, PLAN.json, COMPLETE; publish 7 files (step-C sidecar last); remove the staging | while staging: discarded by the next freeze; while publishing: STAGED | The next `admit` (`freeze_resume`) publishes the staged bytes and never re-admits; `check` = RETRY |
| `holdout_v7.stream_ref` | receipt, sidecar line | between | Re-run stream-ref (same recomputed bytes) |
| `holdout_v7.freeze_receipt` | owner snapshot, receipt, sidecar | after each | Re-run freeze-receipt; the snapshot and `frozen_utc` already on disk are bound; `check` = RETRY until the sidecar exists |
| H lock (`acquire_h_lock`) | exclusive atomic create, then chmod 0444 | none torn (atomic) | Resume (same run); a pre-E28 unreadable lock with no START is replaced |
| law ledgers OPEN/START/RERUN/CLOSE; queue and floor `run_start`/`run_end` | v6 `preh2_chain.append_jsonl`: flock, verify, one `write` + fsync per line, under the queue lock | between lines (each line is one decision) | START without run_start: relaunched; run_start without cell: INCOMPLETE (owner RERUN); RERUN without run_start: relaunched |
| stage records (`result_v7.write_stage`) | records, sidecar, selection.json, sidecar, RESULT.md (atomic replace) | between files | Re-run `records --stage` (same records bytes); RESULT is re-rendered |
| board, RESULT, floor wrapper sidecar | `atomic_write` (derived files, replaced) | none | Re-run |
| cell.json (runner byte copies) | v6/v7 `common.write_json` (temp + `os.replace`) | none for a process kill | - |
| logs (`selection-queue.log`, `declarations.log`, child stdout) | appended text (not evidence; redacted) | a torn tail line | None needed |

Residual (deferred, disclosed): a hash-chained ledger line torn by an OS crash or power loss mid-`write` (a process kill
cannot split one `write(2)`) fails chain verification loudly (`ChainError`) and needs an owner decision. Lines are never
auto-truncated, because truncation could delete a line. The v6 chain module is read-only.

Mutation check (fix pass 7; `/tmp/v7fix/mut.py <clone> p7`, each fix reverted in a `cp -cR` clone with `pt.sh -x -k`):
**31 of 31 P7 mutants KILLED**. Two survived the first pass and were killed after the tests were tightened:
`P7-B-status-retry` (the RETRY child crashed for a different reason) and `P7-A-protocol-files` (no stale temp file was
present). The three P6 mutants whose code moved (plan before law, run_start line, h_late) were re-targeted and KILLED.
The mutants cover receipt resume, protocol_files, torn and bound `.tsr`, TSA transient, owner publish order, stamped-only
attestations, freeze staged-wins and state, freeze-receipt snapshot and utc, torn H lock, draw-result completion, BLS,
check RETRY, scorer crash, queue lock, live launch, stamp pre and post, owner stamp target, H selected-only and no-mtime,
the pre-H margin, launch and rerun, M10 launch and rerun, M16 selection and floor, and redaction.

Full suite after fix pass 7: **315 passed, guard ok** (`v7/logs/v7-itests.log`, 23.9 min). The first full run had 2 failures, both in the slow `test_synthetic_admission_freeze_receipt_runner[preH/H]`. Its forged-draw step rewrote `draw-result.json` under an existing sidecar line, which `_sidecar_add` now refuses. The test now removes the sidecar first; both pass (rerun 5.4 min), and the clean rerun above is the recorded one.

**Still blocking R0.** Re-review of fix pass 7. Owner acceptance of ERRATA E1-E30. Then the owner steps: `entry`
before arm 1, R0 issuance from a clean checkout, and TSA contact.

## Review fixes 8 (2026-12-20; round 7, Claude + Grok: classification, staging removal, terminal records, liveness, run lead, retries)

The SPEC-affecting changes are in ERRATA-v7.md: E31 (one token-classification rule), E32 (staging removal), E33
(liveness, attempts, terminal records), E34 (R0 run lead; selection window closed), E35 (token-step retries reuse
`created`), E36 (writer table: admission log, stdout, sidecars under the lock). E29 carries an E33 amendment; the E28(B)
table is updated. `PREREG-PLAN-v7-ADDENDUM.md` covers E31-E36. SPEC and PREREG are unedited. Owner acceptance lines
E1-E36 are blank. All new tests are in `itests/test_fix8_v7.py` unless named otherwise.

| # | Item (review ids) | Status | Change (tests) |
|---|---|---|---|
| A | Classification of openssl / TSA / BLS (C2, G7, G8, G1) | fixed (E31) | `commit_v7.tsa_verdict` is the one rule: bad = exit 1 + `Verification: FAILED` with a loadable CAfile (`openssl x509`); everything else (signal, other exit, no verdict, unreadable token/CAfile, timeout) is Transient. openssl itself prints FAILED with rc 1 for a missing or junk CAfile, hence the separate CA check; token bytes go on stdin. `tsa_check` uses it and parses genTime itself. `stamp_file` never moves a token aside on a Transient; `_anchor_token`, `_attestation`, the H approval in `draw_v7.draw` raise Transient after t(R*) and write nothing; `chain_problems`, `entry_rule_problems`, `records_v7.ledger_facts`, `run_selection_v7._stamped` re-raise; `records` prints `(transient, retry)`; a given H decision file counts only if it verifies. BLS: prefix match. Tests: `test_tsa_verdict_one_rule`, `test_stamp_file_never_quarantines_on_a_signal`, `test_anchor_and_attestation_transient_on_a_signal_after_rstar`, `test_anchor_incomplete_write_is_transient_after_rstar_m16`, `test_h_draw_approval_signal_after_rstar_writes_nothing`, `test_bls_prefix_rule`, `test_h_decision_given_must_verify_and_signal_is_transient`, `test_chain_entry_and_ledger_facts_reraise_transient`, `test_holdout_retry_status_real_path_m03` (real `holdout_v7.status`, real paths) |
| B | Freeze / owner-file staging removal (C1) | fixed (E32) | `v7_layout.discard_dir`: rename to `.done-<name>-<ns>`, fsync the parent, delete; `sweep_done` removes leftovers. `freeze_state` is DONE once the step-C manifest and sidecar exist; `freeze`/`freeze_resume` discard leftovers; `_publish` skips a staged file already published with the planned sha. `owner_decision` returns the published file when a staging or `.done-*` leftover exists. Tests: `test_freeze_kill_while_removing_staging[rename, rmtree-complete-first, rmtree-file-first]`, `test_publish_tolerates_a_missing_staged_file`, `test_owner_file_kill_while_removing_staging[rename, rmtree]` |
| C | Deadline / terminal records (C4, G6, C3) | fixed (E33) | `records_stage` checks attempts (`stage_open_problems(rec=None)`) before any child. `build_records_frozen`: after the stage deadline a check or scorer that never answers is recorded in `unanswered` (status UNANSWERED / cell INCOMPLETE) and `rank_v7.select` returns UNDETERMINED with the reason. The score child turns an exception while scoring one cell into a refusal (INVALID); Transient and OSError stay transient (exit 4). `h_pending` is stored only when it decides the selection; `result_v7._killed_write` binds an existing unsidecar'd records file that differs only in clock keys and whose selection recomputes. Tests: `test_records_after_deadline_freeze_unanswered_as_undetermined`, `test_records_stage_checks_attempts_before_any_child`, `test_score_child_cell_exception_invalid_io_transient`, `test_h_pending_stored_only_when_it_decides`, `test_killed_records_write_binds_first_bytes` |
| D | Run liveness / attempts (G3, C7, G4, G5) | fixed (E33; E29 amended) | Child lock `.<out>.child.lock`: taken LOCK_EX by `_launch` under the queue lock, passed to the child (`pass_fds`), probed with LOCK_NB (`child_live`). Held: skipped, RERUN refused. Queue `run_end` records child pid and start; `floor_v7` writes its own chained `run_end`. A START with no runner `run_start` is relaunched and not counted (attempts/reruns count runner ledger lines only). `_end_unended` appends a recovered `run_end` (utc now) under the lock before anything else; until then `h_unended` -> UNDETERMINED; a late or missing line -> H_LAPSED. Tests: `test_runner_refusal_is_not_an_attempt_and_relaunches`, `test_child_lock_liveness_rerun_refused_while_held`, `test_cell_without_run_end_gets_one_on_resume`, `test_live_launch_is_skipped_dead_one_relaunched` (rewritten for the child lock) |
| E | Run lead (G2, C8) | fixed (E34) | R0 `draw.run_lead_seconds` = {preH: 7200, H: 7200} (required, 60 < v < cap). Default justification: measured v6 pre-H2 cells take about 30 s; 2 h covers a slow host, one owner RERUN and the selection-receipt stamp with a wide margin, and is far below the 7-day cap. `preh_deadline_check` / `h_deadline_check` refuse at deadline - lead. pre-H cells, no selection receipt and now >= selection deadline - 60 s: `h_pending` False -> H_LAPSED (final), never SELECTED_PRE_H, so RESULT never advises APPROVE H. Tests: `test_run_lead_declared_in_r0`, `test_selection_window_closed_is_final_non_confirmation`, `test_preh_deadline_guard_start_launch_rerun`, `test_h_deadline_checked_per_launch_and_rerun_m10` (both now at deadline - lead) |
| F | Token step retry (C6) | fixed (E35) | `make_declarations_v7._created`: a receipt on disk keeps its `created` (step C: `frozen_utc`); a different explicit value is refused with a pointer to `stamp --receipt`. r0, entry, fc, floor-commit, selection-receipt, step-c. Tests: `test_token_step_retry_reuses_created` (r0, entry, fc), `test_floor_and_selection_receipt_retry_reuse_created`, `test_step_c_frozen_utc_reused` |
| G | Writer table (C9) | fixed (E36) | Staging removals and the admission log are in the table below. `holdout-<kind>-admission.log` is exempt from the barrier scan (it is written by the bound admission copy before the law exists and names holdout objects by design; redacting would need editing bound code). Child stdout is appended with a `--- launch` header. ABANDONED and queue-side sidecar updates run under the queue lock. Runner checkpoint saves: documented as harmless. Test: `test_admission_log_exempt_from_barrier`, `test_child_stdout_is_appended` |
| - | Runner-written `run_end` for the holdout runner | declined | `harness/run/run_preh2.py` is a bound DIFFED copy of the v6 runner; changing it changes the bound admission code. The queue writes the `run_end` with the child pid and start instead, and the child lock gives liveness |

**Writer table additions (fix pass 8; the fix pass 7 table still applies):**

| Writer | Writes, in order | Crash windows | Recovery |
|---|---|---|---|
| staging removal (`holdout_v7` `.freeze-staging`, `owner/decisions/.staging/<name>`) | after publishing: rename to `.done-<name>-<ns>` (one step), parent fsync, delete | before the rename: staging still present beside a DONE / published state; during the delete: a `.done-*` leftover | DONE / published state wins; the next call discards the staging and sweeps `.done-*` (never read) |
| child lock `.<out>.child.lock` | created and flocked by the queue; the lock is held by the child | none (a lock dies with its holders) | dead lock: probe succeeds; INCOMPLETE / relaunch rules apply |
| queue `run_end` recovery (`_end_unended`) | one chained line, under the queue lock | none (one line) | - |
| `floor_v7` `run_end` | one chained line after the runner | before it: the queue's `run_end` still exists | - |
| `holdout-<kind>-admission.log` | appended by the bound `admit_preh2` copy | a torn tail line | not evidence; exempt from the barrier scan |
| child stdout `<out>.stdout` (and floor/anchors) | appended, one `--- launch <utc>` header per launch | a torn tail | none needed (not evidence; nothing lost on relaunch) |
| ABANDONED label, queue-side sidecar lines | under the queue lock | as before | as before |
| runner checkpoint saves | runner-internal (`torch.save` in the runner's out dir) | a torn checkpoint | harmless: no protocol reader opens it; a resumed runner re-reads its own checkpoint or restarts the attempt (INCOMPLETE rules) |

**Failure classification (fix pass 8; the ERRATA E28(B) table is authoritative):**

| Failure | Class | Effect |
|---|---|---|
| openssl `ts -verify` exit 1 + `Verification: FAILED`, CAfile loads | final (bad token) | refused; after t(R*) BLOCKED (draw) |
| signal death, other exit, no verdict line, CAfile does not load or unreadable, read error, timeout | Transient | nothing written; token never moved aside |
| BLS error starting `BLS signature does not verify` | final | BLOCKED / ABANDONED |
| any other BLS verifier failure | Transient | nothing written |
| runner refused before its own `run_start` | not an observation | relaunched under the same START, not counted |
| runner `run_start`, no cell, child lock free | INCOMPLETE | owner RERUN |
| child lock held | running | skipped, RERUN refused |
| cell, no queue `run_end` | recovered by the next queue call | UNDETERMINED until the line exists; late -> H_LAPSED |
| one cell's scoring exception | final | cell INVALID |
| scorer/check import, bind, environment, OSError reading the cell | Transient | retry; after the stage deadline frozen as `unanswered` -> UNDETERMINED |
| pre-H / H start inside the run lead | refused | nothing written; H_LAPSED once the deadline passes |
| token step re-run after a TSA failure | resumed | same `created`, same bytes; different `--created` refused |

Mutation check (fix pass 8; `/tmp/v7fix/mut.py <clone> p8|p7|p6`, each fix reverted in a `cp -cR` clone, `pt.sh -x -k`):
**39 of 39 P8 mutants KILLED** (one or more per fix: verdict rc and CA check, M02, stamp_file, M16, attestation,
H approval, BLS prefix, `_stamped`, given-file verify, entry rule, chain, ledger_facts, M03, staging rename, freeze DONE,
publish tolerance, owner leftover, frozen records (builder and closed-stage switch), unanswered rank, attempts first,
cell INVALID, cell OSError Transient, h_pending storage, killed write, non-observation relaunch, child lock in run_phase
and rerun, `_end_unended`, h_unended rank, stdout append, preH/H lead, R0 lead, window closed, created reuse,
admission exemption). Two survived the first pass and were killed after the tests were tightened: `P8-A-attestation`
(the SIGSEGV hit the listing before the selected file's own check) and `P8-C-frozen` (`records_stage` was only tested
while open). **P7: 30 of 30 KILLED** (P7-B-bls, P7-C-live-launch and P7-E-selected re-targeted to the moved code;
P7-F-preh-margin retired, superseded by P8-E-preh-lead). **P6: 35 of 35 KILLED** (P6-4-stage-deadline, P6-6-h-deadline,
P6-6-h-late re-targeted). The reviewer's `/tmp/rr7mut.py` M02, M03 and M16 are the same text mutations as P8-A-M02,
P8-A-M03-retry and P8-A-M16-anchor and are killed by `test_fix8_v7.py` (with the reviewer's own `-k` selectors, which do
not include the new file, they survive). The reviewer's probes `test_rr7_probe.py` P1, P1b, P2, P2b, P2c, which
asserted the defects, now all fail: the freeze is DONE, no token is moved aside, and the anchor and attestation are
Transient rather than BLOCKED.

Existing tests updated for the new rules (expectations only): `test_ledger_facts_derive_h_started_and_rerun_allowed`
(`h_unended` key), `test_queue_anchors_floor_tailable_and_skip` (stdout header), `test_start_without_cell_is_skipped_and_rerun_wired`
(a killed child now needs the runner's `run_start` to be INCOMPLETE, E33 D.2), `test_h_run_deadline_refuses_and_late_h_is_lapsed`,
`test_preh_deadline_guard_start_launch_rerun`, `test_h_deadline_checked_per_launch_and_rerun_m10` (deadline - lead),
`close_h_not_run` refusal text, `test_overlapping_queues_launch_each_job_once` and `test_live_launch_is_skipped_dead_one_relaunched`
(child lock). itests use a 300 s lead (`v7help.LEAD`).

Full suite after fix pass 8 (slow tests included): **345 passed, guard ok** (`v7/logs/v7-itests.log`, 26.7 min). The first full run had 4 failures, all expectations that the new rules change (listed above); they were updated and the clean rerun is the recorded one.

**Still blocking R0.** Re-review of fix pass 8. Owner acceptance of ERRATA E1-E36. Then the owner steps: `entry`
before arm 1, R0 issuance from a clean checkout, and TSA contact.

## Review fixes 9 (2026-12-20; round 8, Claude + Grok: interactions between the fix pass 8 rules)

Principle: where two rules interacted badly, one was deleted rather than a special case added. The SPEC-affecting
changes are ERRATA-v7 E37-E46. E29, E33, E34, E35 and E36 carry bracketed amendments, the E28(B) table is updated, and
`PREREG-PLAN-v7-ADDENDUM.md` (items 3, 5, 7, 8, the outcome table, stage records, run lead, ledger paths) covers
E37-E46. SPEC and PREREG are unedited. Owner acceptance lines E1-E46 are blank. New tests are in
`itests/test_fix9_v7.py` unless named otherwise. The reviewer probes `/tmp/v7rr8b/v7/itests/test_rr8_probe.py` P1-P3
pass on a clone of the fixed tree.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| 1 | Recovered / missing H `run_end` vs the run lead | fixed (E39) | `recover_run_ends` replaces `_end_unended`: first in `run_phase` and `rerun`, under the queue lock, for every queue runs ledger, before preflight/gate/clock. utc = the cell's `finished`; nothing appended when a `run_end` with a cell exists; `h_times` prefers real over recovered lines; the real `run_end` is written under the queue lock. Missing `finished` and no `run_end`: unended as before (UNDETERMINED, H_LAPSED after the deadline). Tests: `test_run_end_recovered_first_with_the_cells_finished_time`, `test_real_run_end_always_wins_over_a_recovered_one`, `test_real_run_end_written_under_the_queue_lock` |
| 2 | Deadline feasibility; lead checked once per START | fixed (E39, E40) | R0 `draw.run_prep_slack_seconds` (default 3600). `floor_commit` / `selection_receipt` refuse before the token unless deadline > t(R*) + slack + lead. The lead is checked before OPEN when no START exists, where each new pre-H START is written, and where a RERUN line is written; removed from preflight, the gate and per-launch. The FC floor deadline has no run window (unchanged). Tests: `test_run_deadlines_must_leave_prep_slack_and_lead`, `test_run_lead_checked_once_where_the_start_is_written` |
| 3 | Stage records bind/resume | fixed (E38) | `result_v7._frozen`: an existing records file is THE record (reused bytes; selection.json, RESULT, sidecar completed from it). Exception: unsidecar'd + non-final selection (H_PENDING, SELECTED_PRE_H, UNDETERMINED with `unanswered`) + stage deadline passed: replaced by the terminal rebuild before the sidecar. Deleted: `_killed_write`, `CLOCK_KEYS`, the `h_pending`-only-when-it-decides rule in `score_cells_v7`, and `test_fix8_v7.py`'s `test_h_pending_stored_only_when_it_decides` and `test_killed_records_write_binds_first_bytes` (they asserted the deleted special cases; the frozen-file rule makes them moot). Tests: `test_records_file_is_the_frozen_record`, `test_unbound_non_final_record_is_replaced_after_the_deadline` (3 cases) |
| 4 | `unanswered` | fixed (E37) | One helper `records_v7.answered` (Transient before the deadline; recorded after). Deciding items only (candidates up to the selected one, never r4; the H_NOT_RUN decision check in `ledger_facts`). `rank_v7.select` never overrides a parsed final label (`PARSED_FINAL`). Tests: `test_unanswered_never_overrides_a_final_outcome`, `test_only_deciding_checks_count_and_one_helper`, `test_ledger_facts_h_not_run_check_uses_the_helper` |
| 4b | `_anchor_token` transient after t(R*) (commit_v7) | covered by E37, no commit_v7 change | `_anchor_token` stays Transient inside commit_v7 (a token check that does not answer is never a verdict, E31). After the stage deadline the frozen stage build reaches it only through the holdout check child, which `answered` records as `unanswered`, so the stage freezes (UNDETERMINED / H_LAPSED) instead of retrying forever. Writing BLOCKED from a transient would turn a non-answer into a verdict |
| 5 | Score child resource errors | fixed (E41) | Whitelist `holdout_v7.DETERMINISTIC` (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, AssertionError, AttributeError) + Refused = INVALID; anything else Transient (exit 4). Whitelist chosen over a second fresh child: no extra child, and after the deadline a Transient is `unanswered` anyway. Test: `test_score_child_resource_errors_are_transient` |
| 6 | Child lock and grandchildren | fixed (E42) | `CHILD_WRAP` takes a POSIX `lockf` on `.<out>.run.lock` in the child itself, closes the handed-over launch flock, execs the runner. POSIX locks are not inherited by fork; the fd must stay open across exec (CLOEXEC would release it). `child_live` = either lock held. Test: `test_grandchild_never_holds_the_child_lock` (a grandchild outlives the runner; the attempt is not live) |
| 7 | `created` reuse | fixed (E43) | Different body or `--created`: refused, "a receipt is never rewritten", no `stamp` pointer. Test: `test_created_reuse_never_points_at_stamp_for_a_different_body` |
| 8 | Barrier and child stdout | fixed (E44) | `logs/selection/*.stdout` exempt. Test: `test_child_stdout_exempt_from_the_barrier`; `test_control_iv_law_sha_only` and `test_barrier_finds_accepted_law_without_being_told` now plant the law in a scanned non-stdout file |
| 9 | openssl pin | fixed (E45) | `environment_files` pins the resolved openssl binary and its libcrypto/libssl. Chosen over a control token (one existing mechanism, checked at every gate and child). Test: `test_openssl_and_its_libraries_are_pinned` |
| 10 | Floor sidecar before `run_end` | fixed (E46) | Test: `test_floor_sidecar_written_before_run_end` |

**Writer table changes (fix pass 9; the fix pass 7-8 tables still apply otherwise):**

| Writer | Writes, in order | Crash windows | Recovery |
|---|---|---|---|
| queue real `run_end` (`_run_child`) | one chained line, now under the queue lock | child done, line missing | `recover_run_ends` (next call, first, under the lock) |
| `recover_run_ends` (replaces `_end_unended`) | one chained `recovered` line per unended cell, utc = cell `finished` | none (one line) | never written when a real `run_end` exists; a real one wins in `h_times` |
| child run lock `.<out>.run.lock` | created and `lockf`-locked by the child wrapper before exec | none (dies with the child; not inherited by grandchildren) | free lock: INCOMPLETE / relaunch rules |
| `floor_v7` | cell sidecar, then `run_end` (E46) | between them: sidecar bound, no `run_end` | the queue's recovery / floor rerun rules |
| stage records (`result_v7._frozen`) | records file once; then selection.json, RESULT, sidecar from it | before the sidecar | next call reuses the bytes; a non-final unbound file is rebuilt once after the deadline |

**Failure classification changes (fix pass 9):**

| Failure | Class | Effect |
|---|---|---|
| scoring exception outside the E41 whitelist (MemoryError, RuntimeError, ...) | Transient | retry; after the deadline `unanswered` if deciding |
| whitelisted deterministic scoring exception | final | cell INVALID |
| non-deciding check (r4, lower-preference candidate) never answers after the deadline | ignored | no `unanswered` |
| deciding check never answers after the deadline, outcome already parsed final | ignored | final label stands |
| openssl binary or libcrypto/libssl changed | refused (environment) | retryable; never a token verdict |
| cell, no `run_end`, numeric `finished` | recovered first | lateness from `finished` |

Mutation check (fix pass 9; `/tmp/v7fix/mut.py <clone> p9`, each fix reverted in a `cp -cR` clone, `pt.sh -x -k`):
**23 of 23 P9 mutants KILLED** (recover-first, finished time, real wins, no duplicate, run_end under lock, lead once per
START, pre-H check before OPEN, floor and H feasibility, R0 slack, frozen reuse, frozen call, late replace, final stands,
deciding filter, ledger_facts helper, resource Transient, generic Transient, own run lock, no stamp pointer, stdout
exemption, openssl pin, floor order). Two survived the first pass and were killed after the tests were tightened:
`P9-1-finished-time` (the fake cell's `finished` was within a second of now; the test now back-dates it) and
`P9-1-runend-lock` (new `test_real_run_end_written_under_the_queue_lock`). Earlier sets re-run on the fixed tree:
**P8 34/34, P7 30/30, P6 35/35 KILLED**. Re-targeted to the moved code: P5-7-reverify-close, P6-7-sel-dl-anchor,
P6-7-h-dl-anchor, P7-C-live-launch, P7-F-preh-launch, P7-F-preh-rerun, P7-M10-launch, P7-M10-rerun, P8-A-ledger-facts,
P8-C-frozen-closed, P8-C-unanswered-rank, P8-C-cell-invalid. Retired (the code they mutated was deleted by a simpler
rule): P8-C-h-pending-decides and P8-C-killed-write (E38; covered by P9-3-*), P8-D-end-unended (E39; P9-1-recover-first),
P8-C-cell-io-transient (equivalent after E41: an OSError reaches the same transient answer through the generic handler;
P9-5-generic-transient covers it).

Existing tests updated for the new rules: `test_h_deadline_checked_per_launch_and_rerun_m10` (no per-launch H check:
the window closing after the first launch still launches r4 under the one START; a new RERUN is refused),
`test_control_iv_law_sha_only`, `test_barrier_finds_accepted_law_without_being_told` (E44), `test_fix8_v7.py` created
tests (message), itests R0 now declares `run_prep_slack_seconds` (`v7help.SLACK = 100`), and the fake runner writes
`finished`. A stray `v7/logs/declarations.log` written by a first draft of the E43 test (three `entry_rule_written`
lines from a tmp world) was deleted; the test now redirects the log.

Full suite after fix pass 9 (slow tests included, run alone): **361 passed, guard ok** (`v7/logs/v7-itests.log`, 27.6 min).

**Still blocking R0.** Re-review of fix pass 9. Owner acceptance of ERRATA E1-E46. Then the owner steps: `entry`
before arm 1, R0 issuance from a clean checkout, and TSA contact.

## Review fixes 10 (2026-12-25; round 9, Claude + Grok: rules deleted, not special-cased)

SPEC-affecting changes are ERRATA-v7 E47-E53. E25, E29, E33, E37-E39, E41-E43 and E45 carry amendments, and the E28(B)
table and `PREREG-PLAN-v7-ADDENDUM.md` (item 7, outcome table, stage records, ledger paths) are updated. SPEC and PREREG
are unedited. Owner acceptance lines E1-E53 are blank. New tests: `itests/test_fix10_v7.py`. Statements in Review fixes
8-9 above about `CHILD_WRAP`, `recover_run_ends`, `h_unended`, the frozen-record exception and the openssl pin are history.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| 1 | Run lock held by `uv`, not the runner | fixed (E48) | Deleted `CHILD_WRAP`. `v7_layout.hold_run_lock` is the first action of `holdout_v7 run` and `floor_v7.main`; the launch flock is handed over by `V7_LAUNCH_FD` and closed by the runner. `child_live` unchanged. Tests: `test_attempt_stays_live_when_the_parent_of_the_runner_is_killed` (a uv-like parent and the real pinned `uv run` argv, each SIGKILLed; also a grandchild and a second runner), `test_holdout_run_takes_the_run_lock_first`, `test_floor_main_takes_the_run_lock_first` |
| 2 | On-time H cell became H_LAPSED | fixed (E49) | Deleted `recover_run_ends`, `h_unended_outs`, `h_unended` (records, scores, rank). `h_times`: real `run_end`, else `finished`. The "at or after" boundary is kept (the coordinator's note said "after"; R0 text, ERRATA, ADDENDUM and tests all say "at or after"). Tests: `test_on_time_h_cell_without_run_end_counts_after_the_deadline`, `test_real_run_end_wins_over_finished` |
| 3 | Premature frozen BLOCKED | fixed (E50) | `OPEN_STATUS`: BLOCKED refused before the deadline (pre-H, H), SELECTED_PRE_H at stage H. H clock without a selection receipt. Tests: `test_open_statuses_are_refused_before_the_stage_deadline`, `test_h_stage_closes_when_the_receipt_can_no_longer_be_stamped` |
| 4 | E38 exception | deleted (E51) | `_frozen(path, records)`; no clock argument. Conditional pre-H advice. Tests: `test_records_file_is_the_frozen_record` (bound and unbound), `test_pre_h_result_never_advises_an_unconditional_approval` |
| 5 | openssl pin | deleted (E47) | Residual R9 in E25. Test: `test_openssl_is_not_an_environment_file` |
| 6 | E41 inside the scorers | fixed (E52) | `v7_layout.DETERMINISTIC` everywhere. Beyond the finding: the runner-ledger read in `_law_start`, the floor scorer and the sidecar read had the same defect. Tests: `test_holdout_scorer_only_data_errors_are_invalid`, `test_unreadable_runner_ledger_is_not_an_invalid_cell`, `test_floor_scorer_only_data_errors_are_invalid`, `test_sidecar_read_failure_is_transient` |
| 7 | Decline published as a lapse | fixed (E53) | `answered(known=)`. Tests: `test_a_decline_stays_a_decline_when_its_re_check_does_not_answer`, `test_ledger_facts_h_not_run_check_uses_the_helper` |
| 8, 9 | Text | fixed | E43 matches the code; E29, E33, E38, E39, E41, E42, E45 amended |

**Writer table changes (fix pass 10):**

| Writer | Writes, in order | Crash windows | Recovery |
|---|---|---|---|
| queue `run_end` (`_run_child`) | one chained line under the queue lock | cell written, line missing | none needed: lateness falls back to `finished` |
| run lock `.<out>.run.lock` | created and locked by the runner, before anything else | before it: the inherited launch flock still covers the runner | freed when the runner exits |
| stage records (`result_v7._frozen`) | records file once, then selection.json, RESULT, sidecar | before the sidecar | the next call reuses the bytes, always |

**Failure classification changes (fix pass 10):**

| Failure | Class | Effect |
|---|---|---|
| OSError / resource error inside `score_cell`, `cell_provenance`, the runner-ledger or sidecar read | Transient | retry; after the deadline `unanswered` if deciding |
| BLOCKED before the stage deadline | refused | re-run `records` after the step or the deadline |
| openssl upgraded | none | accepted (E25 R9) |
| H_NOT_RUN re-check without an answer after the deadline | recorded | H_NOT_RUN stands |

Known remainder, not changed: `records_v7.raw_attempt` still treats an unreadable host receipt as "no facts" (in practice a
missing receipt of an ERROR cell), and an unanswered pre-H holdout check after the deadline still gives UNDETERMINED (E37).

The reviewer probes assert the defects, so they invert: `test_rr9_probe.py` P2 and P3 pass on the old tree and fail on the
fixed one; their inverted forms are the tests of items 2 and 3. P1 (environment drift is a refusal, exit 3) already failed on the old tree: the child answers `transient` (exit 4), which is the wanted behaviour; no change. `uvlock.py` reads `CHILD_WRAP` from the source and
cannot run after its deletion; the real-uv case of the item 1 test is the same experiment.

Mutation check (fix pass 10; `/tmp/v7fix/mut.py <clone> p10|p9|p8|p7|p6`): **24 of 24 P10 mutants KILLED** (6 run lock, 4
H completion time, 4 open statuses and H clock, 1 advice, 1 openssl, 6 scorer classification, 2 known fact). Earlier sets
that still apply, re-run on the fixed tree: **P9 16/16, P8 33/33, P7 30/30, P6 35/35 KILLED**. Retired with the code they
mutated: P9-1-recover-first, P9-1-finished-time, P9-1-real-wins, P9-1-no-dup (E49; P10-2-*), P9-3-replace-late (E51),
P9-6-own-lock (E48; P10-1-*), P9-9-openssl-pin (E47), P8-D-h-unended-rank (E49). Re-targeted to the moved code:
P6-1-run-start-line, P6-4-stage-undetermined, P6-6-h-late, P7-C-live-launch, P7-E-no-mtime, P8-A-ledger-facts,
P8-C-cell-invalid, P8-E-window-closed, P9-1-runend-lock, P9-3-frozen-reuse, P9-3-frozen-call, P9-4-helper-ledger,
P9-5-resource-transient.

Tests removed with the deleted rules: `test_run_end_recovered_first_with_the_cells_finished_time`,
`test_real_run_end_always_wins_over_a_recovered_one`, `test_unbound_non_final_record_is_replaced_after_the_deadline`,
`test_grandchild_never_holds_the_child_lock` (now part of the item 1 test), `test_openssl_and_its_libraries_are_pinned`,
`test_cell_without_run_end_gets_one_on_resume`. `test_wrapper_refuses_nothing_created` ignores the empty run-lock file.

Full suite after fix pass 10 (slow tests included, run alone): **374 passed, guard ok** (`v7/logs/v7-itests.log`, 27.2 min).

## Review fixes 11 (2026-12-25; round 10, Claude + Grok: one freeze rule in records_v7)

SPEC-affecting changes are ERRATA-v7 E54-E58. E2, E16, E26, E49, E50 and E52 carry amendments, and
`PREREG-PLAN-v7-ADDENDUM.md` (item 7, outcome table, stage records, ledger paths) is updated. SPEC and PREREG are unedited.
Owner acceptance lines E1-E58 are blank. New tests: `itests/test_fix11_v7.py`. The sentences "real `run_end`, else
`finished`" and "Known remainder" (`raw_attempt`) in Review fixes 10 are history.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| 1 | Late bookkeeping made an on-time H cell late | fixed (E54) | `h_times`: finite `finished`, else `run_end`, else late. Test: `test_finished_wins_over_the_queue_run_end` |
| 2 | Several clock readings per `records` call | fixed (E55 a) | `now` is read once in `records_stage` and passed to both open checks, `build_records_frozen`, `build_records` and `ledger_facts`. Test: `test_deadline_passing_during_the_build_freezes_nothing` |
| 3 | A crashed r4 or lower-preference cell blocked, or changed, the outcome | fixed (E55 b, E56) | `_open_attempt(dirs, window)`. Beyond the finding: a killed attempt without a host receipt was scored INVALID, and an INVALID r4 voids the selection, so closing the cell alone was not enough. Tests: `test_a_crashed_lower_cell_never_changes_the_outcome`, `test_three_killed_floor_attempts_close_the_cell`, `test_killed_attempt_is_not_invalid_only_without_any_evidence` |
| 4 | `records` from a second terminal froze while the queue worked | fixed (E55 c) | cells = the ledger's `allowed`; on the floor every FC recipe. Tests: `test_every_allowed_recipe_is_closed_before_the_window_ends`, `test_floor_waits_for_every_recipe_except_a_failed_candidate` |
| 5 | Read failures as "no facts" / "no reference" | fixed (E57) | `_fact`, `holdout_ref`; `load_attempts` applies `answered` to the scorer and the reads together, which replaces the `tolerant` wrapper. Tests: `test_raw_attempt_reads_only_missing_or_malformed_as_no_fact`, `test_holdout_ref_read_failure_is_transient`, `test_a_cell_read_failure_after_the_deadline_is_a_non_answer`, `test_unanswered_h_holdout_check_is_never_a_confirmation` |
| 6 | Selection receipt without its sidecar | fixed (E58) | Test: `test_records_complete_a_selection_receipt_without_its_sidecar` |
| 7 | "queue or runner ledger" | fixed | ADDENDUM outcome table, `run_selection_v7` docstrings |
| 8 | Dead `- {CM.R4}` | deleted | - |

`child_lock` / `child_live` moved to `v7_layout` and the run-lead check to `commit_v7.run_lead`, so records and the queue use
the same code.

**Consequences.** (a) A final outcome known early (e.g. ABANDONED) with recipes not started is recorded only from deadline -
run lead on. (b) `records` probes the run lock: a runner starting at that instant refuses before its `run_start` and is
relaunched, uncounted. (c) E30 is unchanged: a *candidate* with 3 floor attempts and no number is FLOOR_UNDETERMINED, and
the floor commit is refused. r4 stopped stalling the floor only in fix pass 12 (E61). (d) Superseded by E60 (an unreadable
stream reference is `unanswered` after the deadline).

**Failure classification changes (fix pass 11):**

| Failure | Class | Effect |
|---|---|---|
| read error (not "missing") on a host receipt, fingerprint or content file | Transient | retry; after the deadline `unanswered` if deciding |
| read error on the holdout stream reference | Transient | retry |
| attempt killed before its host receipt | INCOMPLETE | counts as an attempt; never voids the selection |

Mutation check (fix pass 11; `/tmp/v7fix/mut.py <clone> p11|p10|p9|p8|p7|p6`): **28 of 28 P11 mutants KILLED** (3 completion
time, 4 clock incl. R3 and R5, 6 open-cell rule and killed attempts, 5 cells, 9 read failures incl. R12, 1 sidecar). Earlier
sets re-run on the fixed tree: **P10 23/23, P9 16/16, P8 33/33, P7 30/30, P6 35/35 KILLED**. Retired: P10-2-real-wins (its
rule is deleted, E54). Re-targeted to the moved code: P6-4-stage-open, P7-C-live-launch, P7-E-no-mtime,
P10-1-probe-run-lock, P10-2-finished, P10-2-no-evidence-late, P10-2-cell-false.

Test replaced with its rule: `test_real_run_end_wins_over_finished`. Adapted: `test_h_run_deadline_refuses_and_late_h_is_lapsed`,
`test_h_times_selected_only_no_mtime`, `test_stage_records_do_not_freeze_early`,
`test_records_after_deadline_freeze_unanswered_as_undetermined`, `test_only_deciding_checks_count_and_one_helper`.

Full suite after fix pass 11 (slow tests included, run alone): **387 passed, guard ok, 28.1 min** (`v7/logs/v7-itests.log`).

## Review fixes 12 (2026-12-25; round 11, Claude + Grok: pass 11's extra rules deleted)

SPEC-affecting changes are ERRATA-v7 E59-E62. E2, E34, E37, E54-E57 and the E28(B) table carry amendments, and
`PREREG-PLAN-v7-ADDENDUM.md` (item 7, outcome table, stage records, run lead) is updated. SPEC and PREREG are unedited.
Owner acceptance lines E1-E62 are blank. New tests: `itests/test_fix12_v7.py`. Statements above about deciding checks
only, the `known=INCOMPLETE` placeholder and "no lead on the floor" are history.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| 1 | A killed or unread rerun made the selection INVALID | fixed (E59, E60) | `rerun_problems`: an ERROR/INCOMPLETE rerun is compared on what it wrote; `resolve` compares all pairs. The reviewer's fix, re-derived: a kill cannot be a mismatch, and equality with the *nearest* attempt proves nothing if that one is empty. Tests: `test_a_partial_rerun_is_compared_on_what_it_wrote` (6 cases x r4/candB), `test_an_unread_rerun_is_neither_invalid_nor_a_selection` |
| 2 | Build-failure receipt | fixed (E59) | condition: no recipe name and no initial models. Test: `test_a_build_failure_receipt_does_not_void_the_selection` |
| 3 | r4 made the floor commit unstampable | fixed (E61) | r4 leaves the floor's waiting list; the floor window ends at deadline - lead.preH; least run lead 120 s. **Kept:** a *live* r4 runner still blocks. Tests: `test_r4_never_holds_the_floor_open`, `test_a_live_floor_runner_blocks_r4_too`, `test_floor_candidates_are_open_until_the_deadline_minus_lead`, `test_the_window_ends_before_the_next_tokens_cutoff` |
| 4 | Unread cell scored as a clean INCOMPLETE; r4's dropped | fixed (E60) | `load_attempts` gives None, `score_all` gives UNANSWERED. Deleted: the placeholder, the deciding-set filter and the second `reselect` in `build_records_frozen`. Tests: `test_an_unread_h_cell_is_never_a_confirmation`, `test_unanswered_never_overrides_a_final_outcome` |
| 5 | Unreadable stream reference | fixed (E60, E57 note) | through `answered`. Test: `test_an_unreadable_stream_reference_is_a_non_answer` |
| 6 | `finished` | fixed (E62) | Test: `test_finished_must_be_readable_and_after_its_start` |
| 7 | "always" | text | E55, ADDENDUM, docstrings |
| 8 | Third attempt not launched yet | fixed (E61) | Test: `test_a_third_attempt_not_launched_yet_is_open` |
| 9 | `_Reject` in `V6Scorer.fingerprint` | test added | `test_a_v6_fingerprint_reject_is_no_fingerprint` |

Beyond the findings: a torn floor cell.json crashed the open-cell check before the deadline (now left to the scorer, which
makes it INVALID); H_LAPSED no longer stands over an unanswered check, because its RESULT publishes SELECTED_PRE_H.

**Where items 1 and 4 disagree.** The item 1 table wants SELECTED_PRE_H when r4's or a lower candidate's rerun is never read
after the deadline; item 4 forbids it. Item 4 is implemented (UNDETERMINED). On pre-H this costs nothing: after the
selection deadline the receipt cannot be stamped anyway.

**Consequences** ((a), (b) corrected in fix pass 13, (b), (d) in fix pass 14). (a) An unanswered check, even r4's, is a retry before and after the
stage deadline; only `--freeze-unanswered` ends it, as UNDETERMINED for good (E64). (b) A hung runner blocks the records of
its stage until that stage's deadline. Kill it, at the H stage **before** the H run
deadline: its attempt is INCOMPLETE and can be rerun only until deadline - lead.H. (c) The lock probe of `records` can collide with the queue: if it holds an attempt's
launch lock when the queue takes it, that queue call aborts and is run again; if it holds the run lock when a runner
starts, the runner refuses before its `run_start` and is relaunched, uncounted. Do not poll `records` while the queue runs. (d) The floor records can freeze before r4's floor cells
exist; they then show r4 as NOT_RUN, and so do the pre-H and H records, which use that file (E68).

Mutation check (fix pass 12; `/tmp/v7fix/mut.py <clone> p12|p11|p10|p9|p8|p7|p6`): **26 of 26 P12 mutants
KILLED** (4 partial reruns, 3 run identity, 8 floor window and lead, 5 unread cells, 3 stream reference, 2 completion time,
1 fingerprint reject; the not-launched attempt is in the window group). Earlier sets re-run on the fixed tree: **P11 25/25,
P10 23/23, P9 15/15, P8 33/33, P7 30/30, P6 35/35 KILLED**. Retired with the code they
mutated: P9-4-deciding, P11-5-R12-reselect, P11-5-R12-unanswered (deciding set and second reselect, E60; now
P12-4-confirmed-final and P12-4-label-dropped), P11-4-r4-never-exempt (E61; now P12-3-r4-holds). Re-targeted:
P6-4-stage-open, P7-E-selected, P8-C-frozen, P8-C-frozen-closed, P8-C-unanswered-rank, P9-4-helper-ledger, P10-2-finished,
P10-2-cell-false, and P11: 1-finite, 3-max-attempts, 3-window, 3-lead, 3-killed-invalid, 3-number-no-receipt,
4-floor-not-started, 4-floor-r4, 4-failed-exempt, 5-other-default, 5-holdout-ref.

Tests removed with their rules: `test_only_deciding_checks_count_and_one_helper`,
`test_three_killed_floor_attempts_close_the_cell`, `test_floor_waits_for_every_recipe_except_a_failed_candidate`;
`test_records_after_deadline_freeze_unanswered_as_undetermined` is replaced by the E60 tests on the real builder.

Full suite after fix pass 12 (slow tests included, run alone): **410 passed, guard ok, 33.0 min** (`v7/logs/v7-itests.log`).

## Review fixes 13 (2026-12-26; round 12, Claude + Grok)

SPEC-affecting changes are ERRATA-v7 E63-E67. E51, E56, E57 and E59-E62 carry amendments, and
`PREREG-PLAN-v7-ADDENDUM.md` (outcome table, stage records) is updated. SPEC and PREREG are unedited. Owner acceptance
lines E1-E67 are blank. New tests: `itests/test_fix13_v7.py`.

| # | Item | Status | Change (tests) |
|---|---|---|---|
| 1 | Torn cell.json closed its cell as INVALID | fixed (E63) | one reader, `cell_doc`; the malformed branch and `_raw_fail` are deleted. Also: a torn H cell without a `run_end` counted as late and could freeze H_LAPSED before the deadline. Tests: `test_a_torn_cell_is_no_cell`, `test_a_torn_floor_cell_keeps_the_floor_open`, `test_a_torn_h_cell_is_not_a_late_one` |
| 2 | Stream evidence without an identity was not bound | fixed (E59) | `score_cells_v7.CLAIMS` (recipe block, initial models, batch sequence, completed updates): every fact absent or 0. Test: `test_a_build_failure_receipt_does_not_void_the_selection` (7 receipts) |
| 3 | Live floor r4 runner at the holdout stages | fixed (E65) | the floor cells are added with no window. Derived for every FC recipe, not r4 only: a candidate's cell read before its sidecar voids the selection the same way. Test: `test_a_live_floor_runner_blocks_the_holdout_records` |
| 4 | One blip after the deadline was permanent | fixed (E64) | `--freeze-unanswered`. Tests: `test_an_unanswered_check_is_frozen_only_by_the_owner`, `test_the_flag_changes_nothing_when_every_check_answers`, `test_records_cli_passes_the_flag` |
| 5 | v6 fingerprint hid an I/O error | fixed (E66) | Test: `test_an_unreadable_file_is_no_v6_fingerprint_reject`; also checked once against the real v6 `_load_json` and `fingerprint` source |
| 6, 7 | R0 labels and texts | fixed (E67) | Test: `test_r0_declares_every_label_and_the_completion_time` |
| 8 | E59 wording | text | the fake tap of `test_fix12_v7` now needs a cell.json, as v6 does |
| 9 | Two untested rules | tests added | `test_an_unread_preh_cell_never_selects`, `test_each_stage_uses_its_own_run_lead` |
| 10 | Receipt with a recipe but no initial models | open check, below | - |

R0 strings changed: `cell_labels` (+ COMPLETE, NOT_MEASURED, UNANSWERED, FLOOR_PASS, FLOOR_UNDETERMINED),
`draw.anchors.h_run`, `draw.anchors.run_lead`, `draw.redraw`.

**Open check (item 10).** Under E59 a receipt that names the recipe but has no initial models is INVALID, and for r4 or any
candidate that voids the selection. The shared runner (`benchmarks/toy_audit/api_run.py`) sets the initial models before the
recipe, so it does not write such a receipt. Someone cleared to read the H host (information barrier) must confirm that the
H host cannot either, for instance when it fails while building the run.

**Limits.** (a) A torn cell.json cannot be rerun: the bound runner refuses it (UNREADABLE). Restore the bytes, or the stage
ends with `--freeze-unanswered`. (b) The v6 scorer still turns some of its own read errors into INVALID (E52, E57).

Mutation check (fix pass 13; `/tmp/v7fix/mut.py <clone> p13|p12|...|p6`): **28 of 28 P13 mutants KILLED** (7 torn
cell, 3 stream evidence, 3 live floor runner, 6 freeze flag, 2 fingerprint, 4 R0 text, 3 coverage). Earlier sets re-run on
the fixed tree: **P12 24/24, P11 25/25, P10 23/23, P9 15/15, P8 33/33, P7 30/30, P6 35/35 KILLED**. Retired with the
branches they mutated (E63): P12-3-raw-fail-torn, P12-3-prior-torn. Re-targeted: P11-3-killed-invalid,
P11-3-number-no-receipt, P11-4-failed-exempt, P11-4-floor-r4, P12-2-not-facts, P12-2-recipe-named, P12-2-models,
P12-6-oserror, P12-9-reject. P7-C-lock first survived 3 of 6 runs because its test
(`test_overlapping_queues_launch_each_job_once`) raced; the two calls now meet at a barrier and it is killed 6 of 6.

Adapted tests: `test_on_time_h_cell_without_run_end_counts_after_the_deadline` (a torn H cell is no longer late, E63), and
the E60 tests, which now pass the freeze flag. Full suite after fix pass 13 (slow tests included, run alone): **436 passed,
guard ok, 43.6 min** (`v7/logs/v7-itests.log`).

## Review fixes 14 (2026-12-26; round 13, Claude + Grok: deletions and minimal R0 text only)

SPEC-affecting changes are ERRATA-v7 E68-E72; E65 is withdrawn; E2, E14, E26, E59, E61-E63 and E67 are amended, and
`PREREG-PLAN-v7-ADDENDUM.md` follows. SPEC and PREREG are unedited. Owner acceptance lines E1-E72 are blank. New tests:
`itests/test_fix14_v7.py`.

| # | Item | Deleted | Tests |
|---|---|---|---|
| 1 | Floor runners at the holdout stages (E68) | the E65 wait, and the re-scoring of floor cells at pre-H and H | `test_the_holdout_stages_never_read_the_floor_runs` |
| 2 | NOT_ADMITTED (E71) | the ABANDONED branch in `_holdout_admitted` and its text | `test_preh_not_admitted_refuses_before_open_law`, `test_only_holdout_object_failures_abandon`, `test_r0_draw_strings_are_minimal` |
| 3 | `anchors.h_run` (E72) | the restated completion-time and precedence lists | `test_r0_draw_strings_are_minimal` |
| 4 | Unreadable `finished` (E70) | `_finished` and its two exception branches | `test_a_read_error_is_no_completion_time` |
| 5 | Torn cell.json (E70) | the INCOMPLETE branch and the clock condition | `test_a_torn_cell_is_no_answer`, `test_a_torn_floor_cell_is_no_answer`, `test_a_torn_h_cell_is_not_a_late_one` |
| 6 | `anchors.run_lead`, `redraw` (E72) | the floor window; the selection-deadline bound (it is in `anchors.H`); "never a label" | `test_r0_draw_strings_are_minimal` |
| 7 | Batch sequence sha (E69) | one entry of `CLAIMS` | `test_a_build_failure_receipt_does_not_void_the_selection` |
| 8 | E2 amendment | the restated receipt rule; it points to E59 | text |
| 9 | Untested rules | - | `test_a_killed_attempt_is_answered`, `test_a_late_h_rerun_line_counts`, `test_the_floor_needs_the_flag_too`, `test_any_read_error_is_no_v6_fingerprint_answer` |
| 10 | Flag also in the logs | skipped: no one-line place | - |

**Item 1 needed more than the deletion.** The review text says that pre-H and H already use the floor records the floor
commit binds. They did not: they scored the floor runs again. Deleting only the wait would have let r4's cell, read before
its sidecar, score INVALID and void the holdout. So the re-scoring is deleted too, and `frozen_floor` reads the bound file
(sha checked). This adds one 8-line reader. Consequence: an r4 floor cell found broken after the floor commit no longer
voids the selection, and one that ends later stays NOT_RUN.

**H completion time after the deadline.** `h_late` runs through `answered`. Without it, an unreadable H cell would refuse
forever, `--freeze-unanswered` included.

### Every R0 string against the code

| R0 field | Matches because |
|---|---|
| `draw.seed_rule` | `draw_v7` derives the law seed with this formula and the two tags; unchanged (SPEC §4) |
| `draw.delays_seconds`, `attest_window_seconds`, `floor_deadline_cap_seconds` | numbers read back by `r_star_for` (D1, D2, W, cap); ADDENDUM clock table |
| `draw.chain_hash`, `period`, `genesis` | the constants of the beacon module that `round_time` and `beacon_problems` use |
| `draw.run_lead_seconds`, `run_prep_slack_seconds` | numbers read back by `run_lead` and the deadline pre-checks (E34, E40) |
| `draw.anchors.preH` | `r_star_for("preH")`: max(genTime(FC) + D1, floor deadline + W), `_deadline` for the cap; `draw_gate`: floor-commit token <= deadline, else Blocked; the floor-commit token does not enter R*1 |
| `draw.anchors.H` | `r_star_for("H")`: max(genTime(floor commit) + D2, selection deadline + W); slack + lead in `make_declarations_v7.floor_commit` (`_precheck`, `_prep`); `draw_gate`: selection-receipt token <= deadline, else Blocked |
| `draw.anchors.h_run` | bounds: `make_declarations_v7.selection_receipt` (`_precheck`, `_prep`) before the token. Label: `rank_v7._select` returns H_LAPSED for a missing or late H cell after INVALID, ABANDONED and the other earlier returns, and `select` turns it into UNDETERMINED when a check is unanswered. A started attempt without cell.json is an INCOMPLETE cell (E16): UNDETERMINED. `rank_v7.py` is in `bound_code` |
| `draw.anchors.run_lead` | `preh_deadline_check` and `h_deadline_check` refuse at `now >= deadline - lead`, called only where a START, RERUN or H lock line is written (E34, E39, E40) |
| `draw.attestation` | `_attestation`: exactly one stamped file, `after=` the anchor token, `before=t(R*)`, `margin=MARGIN`; approval in `draw_v7.draw` and H_NOT_RUN in `close_h_not_run` use the same `before` and `margin`; the draw records both |
| `draw.target` | "see anchors": no second statement |
| `draw.commitment` | `commitment_gate` refuses FC genTime >= t(R*) |
| `draw.redraw` | BLOCKED: `draw_v7.draw` writes it for each listed failure; for NOT_ADMITTED `freeze_receipt` refuses and the records say BLOCKED (E71). ABANDONED: only `HoldoutFailure` in `_gate`, after the freeze (`preflight`) and an ACCEPTED draw. Retried: `Transient` in `draw` and in the check child (E28 B, E31) |
| `cell_labels` | a superset of every status the scorers, `score_cells_v7` and `rank_v7` floor labels emit (TIMEOUT and PREREQ_FAIL are declared, not emitted) |
| `outcome_labels` | contains every `rank_v7.HEADLINES` and `result_v7.RECOMMEND` key (`test_r0_declares_every_label`) |
| `admission_controls` | the criteria of `preh2_draw.evaluate`, bound in `admission_code_sha256`; "NOT_ADMITTED is BLOCKED" now agrees with the queue |
| `notes` | the stream and spent-law sources, printed from the constants in use |

R0 strings changed in this pass: `draw.anchors.h_run`, `draw.anchors.run_lead`, `draw.redraw`, all shorter.

**Limits.** (a) A torn or unreadable cell.json cannot be rerun: restore the bytes, or the stage ends with
`--freeze-unanswered`. This covers r4 on the floor too: a torn r4 floor cell refuses the floor records until the floor
deadline; then `--freeze-unanswered` writes UNDETERMINED, which cannot be committed (E76), so there is no pre-H. (b) The v6 scorer still turns some of its own read errors into INVALID (E52, E57).

Mutation check (`/tmp/v7fix/mut.py <clone> p14|p13|...|p6`): **21 of 21 P14 mutants KILLED** (5 frozen floor,
1 NOT_ADMITTED, 4 R0 text, 3 finish time, 3 torn cell, 1 batch sequence, 4 coverage). Earlier
sets re-run: **P13 15/15, P12 23/23, P11 25/25, P10 23/23, P9 15/15, P8 33/33, P7 30/30, P6 34/34 KILLED**.
P14-4-known-late first survived (the outcome is UNDETERMINED either way); the test now reads `h_late` in the record.
Retired with the code they mutated: P13-1-scored, P13-1-after-deadline, P13-1-before-deadline, P13-1-not-object,
P13-1-open, P13-1-late, P13-1-late-list, P13-2-batch-hash, P13-3-floor-live, P13-3-r4-only, P13-3-window, P13-7-h-run,
P13-7-redraw, P12-6-oserror, P6-2-not-admitted. Re-targeted: P6-2-object-only, P6-6-h-late, P7-E-no-mtime,
P10-2-finished, P11-1-run-end-wins, P11-1-finite, P11-4-floor-r4, P12-2-models, P12-6-before-start.

Reviewer probes on a clone: `test_walk` gives H_CONFIRMED twice. rr13 p2: a torn r4 floor cell changes nothing at H, a torn
pre-H or H cell writes nothing without the flag; p4, p4b: BLOCKED; p4c: no ABANDONED file; p5: SELECTED_PRE_H. p1 patches
the deleted `_finished`, so it no longer injects a fault; `test_a_read_error_is_no_completion_time` does.

Full suite after fix pass 14 (slow tests included, run alone): **442 passed, guard ok, 31.8 min** (`v7/logs/v7-itests.log`).

## Review fixes 15 (2026-12-26; round 14, Claude + Grok: small signing blockers)

SPEC-affecting changes are ERRATA-v7 E73-E76; E14, E54, E68, E71 and E72 are amended, and the ADDENDUM follows. SPEC and
PREREG are unedited. Owner acceptance lines E1-E76 are blank. New tests: `itests/test_fix15_v7.py`.

| # | Item | Change | Tests |
|---|---|---|---|
| 1 | Missing anchor after t(R*) never wrote BLOCKED (E73) | the manifest and chain block moved below the draw gate, unchanged | `test_a_missing_floor_anchor_after_r_star_is_written_blocked`, `test_a_missing_selection_receipt_after_r_star2_is_written_blocked`, `test_the_chain_and_manifest_are_still_checked` |
| 2 | `card NOT_ADMITTED` could write ABANDONED (E74) | one condition in `_holdout_admitted` | `test_only_holdout_object_failures_abandon` (`not_admitted` with the real problem text, `check_empty`) |
| 3 | Unreadable floor records (E75) | every failure in `frozen_floor` is Transient; called through `answered` with `known={}` | `test_unread_floor_records_are_no_answer` |
| 4 | Flagged floor record at the floor commit (E76) | `floor_outcome` refuses without `survivors` (this replaces the INVALID test, which has none either) | `test_a_flagged_floor_record_has_no_outcome_to_commit` |
| 5 | `anchors.h_run` | ends at "the label is rank_v7's, bound in code_sha256" | `test_r0_draw_strings_are_minimal` |
| 6, 7 | Limit (a) of Review fixes 14; E14, E54, E71 | text | - |

R0 string changed in this pass: `draw.anchors.h_run` only.

**Every R0 string, checked again.** The table in Review fixes 14 holds for each field, with these rows restated:

| R0 field | Matches because |
|---|---|
| `draw.anchors.preH`, `draw.anchors.H` ("else BLOCKED") | `draw` now reaches `draw_gate` before any chain check, so a late or missing anchor after t(R*) is written BLOCKED (E73) |
| `draw.anchors.h_run` | bounds: `make_declarations_v7.selection_receipt` before the token; label: `rank_v7.select`, in `bound_code` |
| `draw.redraw` | BLOCKED "a missing or late anchor": E73; NOT_ADMITTED: refused by `freeze_receipt`, never ABANDONED in the queue (E74), BLOCKED in the records; ABANDONED and the retried failures as before |
| `seed_rule`, `delays_seconds`, `chain_hash`, `period`, `genesis`, `floor_deadline_cap_seconds`, `attest_window_seconds`, `run_lead_seconds`, `run_prep_slack_seconds`, `anchors.run_lead`, `attestation`, `target`, `commitment`, `cell_labels`, `outcome_labels`, `admission_controls`, `notes` | string and code unchanged since the table |

Mutation check (`/tmp/v7fix/mut.py <clone> p15|p14|...|p6`): **10 of 10 P15 mutants KILLED** (2 draw order,
2 NOT_ADMITTED, 4 floor records, 1 floor outcome, 1 R0 text). Earlier sets re-run: **P14 20/20, P13 15/15, P12 23/23,
P11 25/25, P10 23/23, P9 15/15, P8 33/33, P7 30/30, P6 34/34 KILLED**. Retired with the text it mutated: P14-3-r0 (now
P15-5-h-run). Re-targeted: P14-1-no-floor, P14-1-unbound, P14-2-status-abandons, P6-2-object-only.

Full suite after fix pass 15 (slow tests included, run alone): **458 passed, guard ok, 35.2 min** (`v7/logs/v7-itests.log`).

## Review fixes 16 (2026-12-27; tests and text only)

The check of fix pass 15 says READY with four residuals. No code or R0 string changed. New tests
(`itests/test_fix16_v7.py`): after t(R*), a floor commit bound to another FC, and an H draw without its pre-H draw, are
refused as retryable with no beacon call and no file changed. Text: E73 and "How to run" (check the anchors before `draw`),
E75 (no floor commit, no pre-H or H records), ADDENDUM H_LAPSED row (BLOCKED if an H draw was attempted).

Mutation check: **2 of 2 P16 mutants KILLED** (`chain_problems` removed from `draw`; its H arguments removed). Spot-check of
older sets: **P15 10/10, P14 20/20, P13 15/15, P12 23/23 KILLED**; P11-P6 were not re-run (no code changed). Full suite
(slow tests included, run alone): **460 passed, guard ok, 36.0 min** (`v7/logs/v7-itests.log`).

**Still blocking R0.** The H-host check of Review fixes 13, item 10. Owner acceptance of ERRATA E1-E76. Then the owner
steps: `entry` before arm 1, R0 issuance from a clean checkout, and TSA contact.

## How to run

```
O=outputs/competent-baseline
$O/v7/itests/pt.sh -q -m "not slow"            # fast (~3 min: each synthetic token waits 1 s for strict genTime order)
$O/v7/itests/pt.sh -q 2>&1 | tee $O/v7/logs/v7-itests.log   # all, incl. slow read-only stream controls (~24-32 min; last run 2026-12-20, fix pass 7: 315 passed, guard ok)
```
Later phases (each needs its own owner approval; see the module docstrings). Run every driver with the pinned
interpreter, `v7/py.sh` (the v6/py.txt line, never eval'd; preflight refuses any other interpreter or numeric stack):
`v7/py.sh v7/declarations/make_declarations_v7.py r0 --created <utc> --contact-tsa`, then `entry --entry-rule-file F` (before arm 1), `fc`, `step-b`, `step-c`;
after the floor: `floor-commit --selection-deadline-unix T --contact-tsa`; after pre-H: `selection-receipt --h-run-deadline-unix T --contact-tsa`;
owner files (attestations, H approval, H_NOT_RUN, RERUN): `owner-file --name N --attest FIELD-COMMIT|FLOOR-COMMIT|SELECTION-RECEIPT` or `--text-file F`, `--contact-tsa`;
`v7/py.sh v7/selection/run_selection_v7.py <anchors|floor|preH|H>` (the runner is derived: anchors/floor -> floor_v7, preH/H -> holdout_v7 run; `--runner` is optional and refused if it does not match), `... draw preH`, `... draw H --owner-approval F --owner-approval-sha256 S`, `... H --owner-approval F --owner-approval-sha256 S` (before the selection receipt's `h_run_deadline_unix`), `... rerun preH|H --recipe R --decision F --decision-sha256 S` (H also `--owner-approval/--owner-approval-sha256`), `... close-h-not-run --decision F --decision-sha256 S`; `v7/py.sh v7/holdout/lib/holdout_v7.py admit|stream-ref|freeze-receipt|check --kind preH|H`; `v7/py.sh v7/harness/lib/records_v7.py records --stage floor|preH|H` (refused while the stage is open before its deadline; after it, a check without an answer is refused as retryable, and `--freeze-unanswered` ends that for good, owner action); `v7/py.sh v7/harness/lib/board_v7.py --records v7/selection/final/records.json` (after H; default is the pre-H `v7/selection/records.json`); logs: `tail -f v7/logs/selection-queue.log v7/logs/declarations.log`.

Floor reruns (SPEC §7; owner RERUN file first): `v7/py.sh v7/harness/run/floor_v7.py --identity ID --recipe R --out v7/runs/floor/ID/R__rerun<k> --rerun-decision F --rerun-decision-sha256 S`.
Token retry: if a token step was killed after its receipt was written, `make_declarations_v7.py stamp --receipt PATH` binds a .tsr already on disk (no network) or requests one with `--contact-tsa`. It runs that receipt's own deadline checks, and lateness is BLOCKED. Every token step refuses before writing without `--contact-tsa`.
Before `draw` after t(R*): check the anchors (floor commit, its token, selection receipt). A damaged floor commit then writes a final BLOCKED (E19, E73).
Crash recovery (E28): re-run the killed step with the same inputs. Same bytes complete it; different bytes are refused. Owner files: re-run `owner-file` with the same text, or `stamp --receipt v7/owner/decisions/[.staging/N/]N`. Holdout: `holdout_v7.py admit` finishes a staged freeze; `stream-ref` and `freeze-receipt` resume. A `(transient, retry)` refusal (TSA, BLS verifier, beacon fetch, check/scorer child) writes nothing: retry it.

S3 inputs under `v7/candidates/` (read by `fc`):
- `FIELD.json`: `preference_order` (candidate names), `calibration_reference.name` (r4), `floor_deadline_unix` (int, in (now, now + cap - 60]), `arm_counts` (`total`, `discarded`).
- `<name>/ARMS.json`: `parent`, `delta`, `commit` (one FC commit for all), `arms`.
- `<name>/RECIPE.json`: written by `make_declarations_v7.py recipe-json --recipe NAME` (= `get_recipe(NAME).to_dict()` resolved in a fresh process at the checkout; never overwrites a different file).
- `<name>/PREDICTIONS.json`: any bytes; FC binds its sha256 and step C re-checks it.
- `ENTRY-STOP-RULE.json`: `make_declarations_v7.py entry --entry-rule-file F --contact-tsa` before arm 1.

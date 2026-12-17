# SPEC-v5: competent-native-baseline policy v5 (`competent_baseline_v5`)

Status: built (step A, BUILD-v5.md); not frozen, not run. Amended at build for critique I1-I11 (marked **[A]**) and
for the 2026-12-17 correctness and compliance reviews (marked **[R]**; BUILD-v5.md "Review fixes").
FREEZE-PLAN-v5.md lists the commands, in order; RUN-v5.md is the operator sheet.

Binding sources:
- `placement/design/OWNER-DECISIONS-placement-2026-12-16.md` (D1-D6, sha `7a74cb3a…`);
- `placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md` (sha `82173df1…`), decision 1;
- `placement/preh1/DESIGN.md` section 6 (sha `3168c358…`), amended by section 11 below;
- orchestrator decision (proceeding): pre-H1 observation plan (b), from DESIGN open decision 2 and critique I10;
- `placement/RESULT-v4.md` (sha `b7c90346…`), which records the v4 result NO_COMPETENT.

SPEC-A.md and SPEC-B.md (in `v4/`, read only) still govern everything this file does not amend. That includes:
- gap rule v3 and admission;
- exact sustained PASS over the last 5 of 24 checks;
- the robust g1d verdict (LCB >= .90);
- served-law pins, DIVERGED as a numerical FAIL, and the B-1 INELIGIBLE rule;
- the rank_v3 order;
- gaps 1-6.

Policy v4 results stay byte for byte. v5 is a new policy version, never a regrade of v4.

Path conventions: `O` = `outputs/competent-baseline`, `W` = `work`. Every path written by v5 into records, the board or
a report is relative to `O` (section 9).

## 1. What changes vs v4

| Area | v4 | v5 | Why |
|---|---|---|---|
| Checkout | wt-candidate-v4 @ 38ce16c39 | **wt-candidate-v5 @ db0d8cd53** (detached, clean, never edited), declared by `policy-calibrated-v5.json` | v2 preset lives there |
| Python prefix | `py.txt` (PYTHONPATH and editable install = wt-candidate-v4) | new `v5/py-v5.txt` = `py.txt` with both `wt-candidate-v4` → `wt-candidate-v5`. `py.txt` stays for stage-P checks only | v5 cells must import the v5 checkout |
| Gating | R8A exact, G1D robust, proxy exact | + **`api-line1d-preh1-exact` exact** (pre-registered, receipt `edf07c7d…`). The proxy is now labelled "selection task: observed at the v4 readout 2026-12-16" | owner decision 1 |
| Field | 39 | the same 39 (verified unchanged) + **`t4_nash_v3_placement_v2`** = 40 | owner decision 1 |
| Carried | 114 v3 cells | **156**: the 114 v3 cells (via v4) + the 42 v4 cells. Re-scored read only; each must equal its v4 record | AGENTS.md: no rerun of unchanged evidence |
| Anchors | 6 | **9**: v4's 6 + `t4_nash_v3_placement` on R8A, G1D and the proxy | carried placement cells need their code path anchored (section 6) |
| Pre-H1 cells | n/a | plan (b): **4** (v2 first, then 3 references) | critique I10, orchestrator |
| Labels | dropped by the scorer (`labels: null`) | carried from step B into records, the selection digest, the board and the H1 lock | v4 gap (1) |
| Paths | absolute paths in records and board | relative to `O` everywhere v5 writes a report | v4 gap (2) |
| H1 lock | v4 → v3 | **v5 → v4 → v3**, with explicit archive paths | H1 is run once across policies |

## 2. Execution checkout and Python prefix

- `lib/common.py` is the stage-P file, bound by the pre-H1 manifests (sha `ef2cc9fa…`). **It is not edited.** It already
  reads `O/policy/policy-calibrated-v5.json` (schema `competent-baseline-policy-v5`). Its root of trust is the bound
  v5 step-B manifest at `v5/declarations/step-B` (schema `competent-baseline-v5-manifest-v1`), whose `build` block must
  equal the policy's `checkouts.candidate`. `ensure_master_on_path()` verifies, once per process:
  - HEAD == db0d8cd53;
  - the tree is clean;
  - the source digest matches;
  - `particlegan.__file__` lies inside wt-candidate-v5.
- **[A] Configure first (I6).** `make_declarations.candidate_block` calls `common.configure(wt-candidate-v5, db0d8cd53)`
  and `ensure_master_on_path()` before anything imports `preh1_host`, `h1_host`, `tap`, `run_preh1` or `run_h1`
  (each verifies the checkout at import). If one of them was imported first, the stage-P checkout is already verified
  and `configure` raises, so step B refuses ("cannot be replaced"); it never runs on 38ce16c39. Both orders are tested
  in fresh processes.
- **Stage-P fallback hazard (defect, section 11 D5).** With no v5 policy, `common` configures the pre-H1 build
  checkout (wt-candidate-v4) at import. So a byte-copied runner started before step B would run on 38ce16c39. Three
  guards close this:
  - `run_selection.preflight` and `run_proxy_v5` require `common.bound_policy_checkout()` to succeed and its commit to be
    db0d8cd53;
  - the scorer marks INVALID any new cell whose `checkout_commit` is not db0d8cd53;
  - every v5 command in FREEZE-PLAN-v5 uses `PYV`.
- **Import-root preflight.** `run_selection.preflight` refuses unless:
  - every `sys.path` entry that contains `particlegan/__init__.py` is the declared worktree;
  - `importlib.metadata.distribution("particlegan")` resolves into it;
  - **[A]** the imported `particlegan.__file__` lies inside it.

  Under `PYC`, the editable install is wt-candidate-v4, so the queue refuses. Children inherit the parent's
  environment.
- **Stage-P checks keep `PYC`.** `preh1/declare_preh1.py --check` configures wt-candidate-v4 explicitly; it is the
  admission checkout. `receipt_preh1.py --verify` and `--check-v2` do not depend on the checkout.

## 3. Identities and gating tuple

| Identity | Role in v5 | Card (bound by the v5 step-C manifest) | Verdict |
|---|---|---|---|
| `api-ring8-acquire-exact` (R8A) | gating | `v5/declarations/` byte copy of the v4 card `379a0b39…` | exact sustained |
| `api-gaussian1d-acquisition-v3` (G1D) | gating | copy of `1d3acd79…` | robust, LCB >= .90 |
| `api-line1d-proxy-exact` (PX) | gating; **"selection task: observed at the v4 readout 2026-12-16"** | copy of `5535d636…` (the v4 frozen, admitted card) | exact sustained |
| `api-line1d-preh1-exact` (PRE) | gating; **pre-registered, receipt `edf07c7d…`, untouched before v5** | `v5/preh1/api-line1d-preh1-exact.json` `7702dc2e…`, bound in place (also by the pre-H1 step-C manifest `f648c67e…`) | exact sustained |
| `api-ring8-hold-exact` (R8H) | stability, **non-gating** (D6) | copy of `8f20b213…` | PREREQ_FAIL is not FAIL |
| `api-line3-shapes-exact` (H1) | confirmation, run once only after SELECTED | copy of `28401dfb…` | exact sustained |

Competent means R8A PASS, G1D PASS, PX PASS and PRE PASS. No tau changes, no new derivation and no seed other than 0.

## 4. The field (40 frozen candidates)

**The 39 v4 candidates** come from `v4/declarations/step-B/candidates.json` (sha `40e0889c…`, bound by the v4 step-B
manifest `4c6780db…`). They are verified unchanged on db0d8cd53 at step B as follows:
1. Each preset's `get_recipe(n).to_dict()` is read on wt-candidate-v4 in a fresh read-only subprocess (`PYC`, run by
   `v4_recipe_dicts`; **[A] defect a**: an in-process import cannot load a second checkout). It must hash to its v4
   census `recipe_dict_sha256`.
2. The same dict is read in-process on wt-candidate-v5.
   - Every v4 key must have an equal value.
   - No key may be removed.
   - The added keys must be exactly `{placement_lr_hold, placement_radial_centred}`, at their Recipe defaults
     (`0.0`, `False`), for all 39.
3. The checkout's recipe registry must equal the receipt's `recipe_registry.names` plus exactly
   `t4_nash_v3_placement_v2`.

Any failure stops step B.

**[A] Source delta (I3).** `source_delta(wt-candidate-v5, 38ce16c39, db0d8cd53)` (`git diff --name-only`, read only)
must be a subset of `ALLOWED_DELTA` = `particlegan/{placement,recipes,training}.py` and
`experiments/forge/{adapters,api,boundaries,planning}.py`; `benchmarks/toy_audit/` and `lib/` must be byte-equal. The
list is recorded in the step-B manifest (`source_delta`). Any other changed path stops step B.

**The new slot `t4_nash_v3_placement_v2`.**
- Its resolved dict must equal `t4_nash_v3_placement`'s on db0d8cd53, except for exactly the declared delta
  `{placement_lr_hold: 0.1, placement_radial_centred: true}`. Placement revision r2 is the schema-2 table packet.
- Any other difference stops step B. Its `recipe_dict_sha256` is recorded.
- Before step B, `receipt_preh1.check_v2_delta(W/wt-placement-v2, 38ce16c39, db0d8cd53)` must return `[]`:
  trailers, precedence, and host byte-equality of `lib/toy_models.py` and `particlegan/init.py`.

**Labels.** They are copied verbatim in `candidates.json` `labels` and in the policy. They are never a selection input.
- `t4_nash_v3_placement`: the v4 labels verbatim, plus `preh1_role: reference`.
- `t4_nash_v3_placement_v2`: the `selected_hold_labels` block of `placement/v2/dev/scores/SUMMARY.json` (sha
  `12fcbda7…`) verbatim:
  - `selection_contaminated` for R8A (B-dev 15 configs, v4, V2P, V2G, CF), G1D (B-dev 3 configs, v4, V2P, V2G, CF) and
    PX (v4, V2P, V2G, BA, DW, CF);
  - `optimizer_budget: base + 16/update`;
  - `tuning: 2 hold values chosen near nominal parity estimates`;
  - `placement_revision: r2`, `placement_schema: 2`, `hold: 0.1`.

  Step B adds:
  - `mechanism: placement_target_table (fit mode), r2: fit-lr hold + centred radial step`;
  - `mechanism_status: dev gates passed, mechanism unconfirmed (M1 falsified), diagnostic`;
  - `delta_vs_t4_nash_v3_placement` (the dict above);
  - `preh1: no recorded observation before v5; barrier residual: the orchestrator read the law (BARRIER-LOG 1, 4)`;
  - `label_source` (path + sha; "diagnostic, never a selection input").

  The dev record is a label source only.

**Eligibility, carried from v4 unchanged.**
- B-1: R8A BLOCKED on a declared served-law configuration gives INELIGIBLE. It is excluded from the competence
  determination and is never FAIL. atlas, e22 and e22_routed stay INELIGIBLE through their carried records.
- Served-law pins: a pin failure is BLOCKED.
- DIVERGED is a numerical FAIL.
- The board keeps the V3 scope note: counting the 3 INELIGIBLE would change v4's NO_COMPETENT to UNDETERMINED.

## 5. Carried evidence (156 cells, never executed)

`v5/declarations/step-B/carried.json` (schema `competent-baseline-v5-carried-v1`) binds:
- the v4 records `2dfb2eba…`;
- the v4 step-C manifest `cbabe069…`;
- the v4 step-B manifest `4c6780db…`;
- the v4 `carried.json` `e164211c…`;
- the v3 records `dd0423ea…`;
- the v4 selection digest `feb35369…`;
- the v4 status `NO_COMPETENT`.

At step B, the v4 freeze chain (every v4 step-B and step-C `files`/`bound_code` sha) is re-hashed read only. A
mismatch stops step B.

| Set | Cells | Dir (O-relative) | Source label |
|---|---|---|---|
| v3 cells carried by v4 | 114 (38 presets × R8A, G1D, R8H) | `v3/runs/<id>/<name>` | `03ab6ad13` |
| v4 proxy cells | 39 | `v4/runs/api-line1d-proxy-exact/<name>` | `38ce16c39` |
| v4 placement cells | 3 (R8A PASS, G1D PASS, R8H PREREQ_FAIL) | `v4/runs/<id>/t4_nash_v3_placement` | `38ce16c39` |

Each entry records:
- identity, candidate and dir;
- the `cell.json` sha;
- the source label and commit;
- the json sha of its **v4 record** (from v4 `records.json` `cells`);
- its status and verdict.

**Re-score.** `score_cells.score_carried` re-scores every entry read only, with the full v5 scorer:
- gap 2 card binding against the v5 step-C manifest (byte copies, so the shas are the same);
- gap 3 receipt contract;
- gap 4 digests;
- provenance with that entry's source label and the runner sha its card binds;
- for PX cells, the recorded `manifest_sha256` must equal `cbabe069…`.

It must equal the v4 record on status, verdict, v1, U, binding gate, terminal passes, eligibility, robust and diverged
step (`carried_compare`). Any binding break or difference makes the record INVALID, the carried status
PARTIAL_INVALID and the selection INVALID. A v5 cell for a carried key (identity, candidate) is INVALID. Carried dirs
are read in place; nothing is copied.

## 6. Anchors (9, re-run on db0d8cd53 under `v5/runs/_anchors/<id>/<name>`)

| Anchor | Reference fingerprint |
|---|---|
| R8A × {t4_nash_v3, minimal, unified_v20}; G1D × the same | v4 `anchors.json` (`aaa23f31…`) fingerprints, the v3 values v4 reproduced |
| R8A, G1D, PX × `t4_nash_v3_placement` | computed at step B from `v4/runs/<id>/t4_nash_v3_placement` (cell.json sha recorded) |

A fingerprint holds (v4 definition):
- the status;
- every per-check table sha (atoms) or draws sha (continuous);
- the initial G/D/prior digests;
- the batch-sequence sha;
- the resolved recipe restricted to the reference's keys.

Extra keys must equal the Recipe defaults of section 4. `initial_state_sha256` is recorded, not gating.

`verify_anchors` runs first in `score_all`. If anchors are missing or mismatched, the anchors status is INVALID,
nothing is scored and the selection is INVALID.

Deviation from DESIGN section 6 (8 anchors): a G1D placement anchor is added. v2 changed `particlegan/placement.py`
and `training.py`, and the carried placement G1D cell runs the continuous-prior placement path, which no other anchor
covers. It costs one run of about 30 s.

## 7. New runs (17), in queue order

All runs use seed 0, the full card budget and one thread. They run on db0d8cd53 under `PYV`, and the recipe is always
named explicitly.

| Phase | Job | Runner | Out (under `v5/runs/`) |
|---|---|---|---|
| `anchors` | the 9 of section 6 (**[A] first, I1**) | `run_exact_vector.py`, `run_g1d_v3.py`, `run_proxy_v5.py` | `_anchors/<id>/<name>` |
| `preh1-v2` | PRE × `t4_nash_v3_placement_v2` (**first pre-H1 cell, alone**) | `run/run_preh1.py` (bound, CLI unchanged) | `api-line1d-preh1-exact/t4_nash_v3_placement_v2` |
| `preh1-refs` | PRE × {t4_nash_v3_placement, t4_nash_v3, unified_v20} | `run_preh1.py` | `api-line1d-preh1-exact/<name>` |
| `cells` | v2 × R8A, G1D, R8H, PX | `run_exact_vector.py` (R8H with `--card` = the R8A copy), `run_g1d_v3.py`, `run_proxy_v5.py` | `<id>/t4_nash_v3_placement_v2` |

**[A] Phase set (I1, I11).** Exactly these 4 phases, one per command, in this order. There is no `all` phase.
`preh1-v2` and `preh1-refs` run a gate before queueing: `verify_anchors` VALID and the full 156-cell carried re-score
VALID (read only, about 7 min). `preh1-v2` also refuses if the ledger holds a line for another recipe; `preh1-refs`
refuses until v2's pre-H1 `cell.json` exists. **[R] (review C5)** `cells` also refuses until v2's pre-H1 `cell.json`
exists and `verify_anchors` is VALID (no carried re-score), so the order anchors → v2 → refs → cells is enforced in
code, not by the operator. **[R] (review C6) One retry.** A pre-H1 phase refuses if a recipe it would run has no
`cell.json` and was already started twice (2 ledger lines, or 2 moved-aside attempts under
`runs/_failed/api-line1d-preh1-exact/<recipe>/`): the first observation plus one NO_CELL retry, never a third.
Moved-aside attempt directories and their per-job logs (`logs/selection/preh1__…`) are evidence: kept, never deleted,
copied or renamed. No phase reads a verdict.

**Plan (b).** The 3 references (the parent, the base preset and DEFAULT_RECIPE) are labelled "reference: calibration
only, no selection value". The other 36 candidates get no pre-H1 cell. The board shows "NOT_RUN (plan b): already
non-competent via the v4 proxy FAIL" (33 eligible) or "INELIGIBLE (B-1)" (3). Under the rank_v3 order this cannot
make them undetermined, because a numerical FAIL is checked before NOT_RUN. Only v2 can be competent, so only v2's
cells can make the result UNDETERMINED.

**[A] Order (I1).** The draft ran pre-H1 first and disclosed the risk of spending the identity on an INVALID selection.
The build runs anchors first and gates both pre-H1 phases on anchors + carried VALID, so the pristine identity is
observed only on a checkout that reproduces v4. Anchors went from DESIGN's 8 to 9 (section 6, disclosed).

**Matched host, budget and stream (INVALID if broken).**
- Every new cell's `batch_sequence_sha256` must equal its identity's reference: the carried v4/v3 cells and anchors
  for R8A, G1D and PX; for PRE, all 4 cells must agree.
- v2's initial G/D/prior digests must equal `t4_nash_v3_placement`'s on R8A, G1D and PX. **[A] (I3)** The 4 PRE cells'
  initial digests must all agree. The delta is training-time only.
- `steps == default_steps`, the 24 check steps, seed 0 (gap 3).
- **[A] Recipe exactness (I2; defect b).** Step B freezes `expected_resolved_recipes[identity][name]`: v2 = the parent's
  carried v4 `receipt.recipe` with the name and `DELTA` replaced; PRE × r = r's carried v4 PX `receipt.recipe` (v2 =
  parent + DELTA). Every new cell's `receipt.recipe` must equal it exactly (no extra or missing key). A cell with
  `placement_lr_hold: 0.0` is INVALID (tested damage). A cell for an undeclared (identity, name) is INVALID.
- **[A] Prefix-equality control (I3).** For G1D, PX and PRE, step B records `prefix_control[i]` = the hold's engage
  step k (from `particlegan.recipes.placement_lr_scale` on the resolved dicts) and the check steps before k. v2's
  per-check table/draw shas at those steps must equal the parent's (G1D, PX: the carried v4 cell; PRE: the new
  parent pre-H1 cell). A difference or a missing check is INVALID. R8A has no prefix (the centred radial step acts in
  2-D from step 0); it is a diagnostic note only.

**Pre-H1 cell validity.**
- The scorer calls `run_preh1.cell_provenance(cell, card, step_b_utc=<v5 step-C frozen_utc>)`, which covers:
  - host class `preh1_host.PreH1Fixture`;
  - runner sha equal to the card's;
  - card json sha;
  - the pre-H1 freeze chain;
  - a ledger line later than the threshold. Passing the step-C time closes the B→C gap (section 11 D7).
- Ledger reconciliation: every line of `logs/preh1-observations.jsonl` must match either a scored cell or a moved-aside
  attempt in `logs/selection-attempts.jsonl` (same recipe and resolved `out`). **[A] (I7)** Attempts are `event:
  attempt, status: NO_CELL` or `event: moved_leftover`; both record the resolved `out`. Lines dated before the step-C
  `frozen_utc` are INVALID. The first line must be v2's.
- If v2 has an unmatched line, a second scored cell, or is not first, the selection is INVALID. An anomaly on any other
  recipe is shown on the board.

## 8. Scoring changes (`lib/score_cells.py`, from v4)

- **Gating.** `GATING = (R8A, G1D, PX, PRE)`. Records schema `competent_baseline_v5_records`, `policy_id`
  `competent_baseline_v5`.
- **PRE cells.**
  - Scored through the sha-guarded `preh1_law.score_table` with the frozen card's taus: exact sustained, last 5 of 24.
  - Gaps 2-4 apply: card bound by the v5 step-C manifest and the pre-H1 manifest; the receipt contract; digests
    `exact-tap.json` and `exact-tables.npz`.
  - Then the validity rules of section 7.
  - A missing PRE cell is NOT_RUN. It never falls back to the PX or H1 scorer.
- **PX cells (new).** `host_class` must be `proxy_host.ProxyFixture`, and `manifest_sha256` must be `cbabe069…`.
- **Provenance.** The expected source label is per cell: `db0d8cd53` for new cells, and the label recorded in
  `carried.json` for carried cells. The H1 runner sha must equal the v5 step-C `bound_code` entry for
  `v5/run/run_h1.py`.
- **Labels fix.** `load_frozen_candidates` returns `labels`. It checks that the keys are a subset of `candidates` and
  that each value is a non-empty dict. `labels` is copied verbatim into `candidates[n].labels`. When SELECTED, the
  selection record carries `selected_labels`, so the digest binds them.
- **Records blocks.**
  - `preh1`: receipt sha and verify result, pre-H1 chain shas, the step-B `check_v2` result, ledger lines and order,
    anomalies, the plan (b) list.
  - `carried`: 156 entries, split 114 + 42.
  - `anchors`: 9.
  - `freeze_chain`: v5.
  - `v4_archive`: shas.
  - **[A]** `v5_controls`: `prefix_engage_step` per identity and `expected_recipes` (identities), read by the board.
- **[A] Carried PX cells (I8).** v5 PX cells differ from the carried v4 PX cells only in `checkout_commit` and
  `runner.common_sha256`; the scorer never reads `common_sha256` and does read `runner.source_sha256` (tested).
- **Relative paths.** All path fields are O-relative. The checkout appears as commit, label and source sha (the policy
  holds the worktree path).

## 9. `rank_v5` and `board_v5`

**`lib/rank_v5.py` (new).**
- It is `rank_v4` with `GATING` widened to 4, built on `rank_v3.select(..., gating=GATING)`.
- The competence order is unchanged:
  1. a gating numerical FAIL or DIVERGED gives False;
  2. otherwise, R8A BLOCKED and INELIGIBLE gives INELIGIBLE;
  3. otherwise, any gating cell not COMPLETE gives None;
  4. otherwise, all PASS gives True.
- Then ties: endpoint dominance, the smallest max_t v1, DEFAULT_RECIPE, the name.
- `POLICY_ID = "competent_baseline_v5"`.
- Headlines name "the candidate checkout db0d8cd53 (master 0.18.1 presets + t4_nash_v3_placement +
  t4_nash_v3_placement_v2)".
- Pareto layers use complete 4-vectors only. Plan-(b) candidates show "—" (display only; ties matter only among
  competent candidates).

**`lib/board_v5.py` (from board_v4).** It writes the single current page, `O/leaderboard.{md,json}`, from
`records.json` only.
- Columns: candidate, labels, source, R8A, G1D, PX (`score_cells.PX_LABEL`, "selection task: observed at the v4
  readout 2026-12-16"; **[R] review C9**: one string), PRE
  ("pre-registered, receipt edf07c7d"), R8H (non-gating), competent, Pareto.
- Header lines:
  - checkout and source sha;
  - the 6 card shas;
  - the step-C manifest;
  - the pre-H1 receipt and chain, `check_v2`, and the ledger (lines, order, anomalies);
  - anchors 9;
  - carried 156;
  - the candidate set;
  - integrity;
  - the plan (b) note;
  - the scope note;
  - the selection digest.
- Every label of every labelled candidate is rendered. If a labelled candidate's labels are missing from the records,
  the board refuses.
- It copies the current v4 page byte for byte to `O/superseded/leaderboard-v4.{md,json}` once. It refuses to overwrite
  a different copy. Archived v4 bytes, with their absolute paths, are never rewritten.
- It refuses to write if any output string holds an absolute path.
- **[A] Execution note (I3).** A header line states that the card master blocks are the v4/pre-H1 declarations
  (38ce16c39), that new cells executed on db0d8cd53, and v2's fit-lr hold engage step per identity: v2 differs from its
  parent only from that step on, so its effect shows only in the late terminal checks.
- **[A] Not bound (I4).** `lib/board_v5.py` is excluded from `bound_code` (`UNBOUND_CODE`). It reads records only and
  cannot change a verdict; itests rehearse it on synthetic records. A board fix after step C needs no re-freeze.
- **[A] Superseded precedent (I11).** `O/superseded/leaderboard-v3.{md,json}` was written the same way by v4.

## 10. H1 lock chain and `run/run_h1.py` (from v4)

The diff against v4 is limited to the `ALLOWED_RUN_H1_HUNKS` of the stage-P `test_copies.test_run_h1_scope` (lock,
`verify_selection`, `V4_`, `V5`, `v5`; `rank_v4` → `rank_v5`).

**[A] defect d.** The v4 `verify_selection` body stays in place; one appended `# v5` line rebinds `verify_selection` and
`SelectionRefused` to `score_cells.verify_selection_v5` / `SelectionRefused` (tested identical objects).

**[A] I8.** `run_proxy.py` (byte copy) imports `run_h1` for `media_dependencies` and `diverged_evidence`. `run_proxy_v5`
pre-seeds `sys.modules["run_h1"]` with a shim holding `run_preh1`'s verbatim copies of the v4 functions (tested equal
to the `v4/run/run_h1.py` source), so the v5 H1 runner is never imported by a proxy cell. Importing `run_h1` has no
side effect (no file written, tested in a fresh process).

**Locks.**
- `LOCK_DIR = common.V5 / "confirmation"`, schema `v5-h1-run-lock-v1`.
- `V4_LOCK = common.V4_ARCHIVE / "confirmation" / LOCK_NAME`.
- `V3_LOCK = common.V3_ARCHIVE / "confirmation" / LOCK_NAME`.

Defect D2: `common.V4` and `common.V3` alias the v5 root, so a plain copy would check v5 three times.

**Order, all refusals exit 3 before any lock.**
1. v5, v4 or v3 lock exists.
2. Card frozen and ADMITTED.
3. Named recipe.
4. Card bound by the v5 step-C manifest.
5. `verify_selection`:
   - the records schema;
   - the v5 freeze chain, the pre-H1 chain and `receipt_preh1.verify() == []`;
   - the step-C sha equals `records.manifest.sha256`;
   - anchors and carried VALID;
   - `master_commit` is db0d8cd53;
   - SELECTED for this recipe;
   - the digest;
   - `rank_v5.select` over the recorded field reproduces it;
   - a fresh `score_all` gives the same digest;
   - the records' labels equal `candidates.json` labels.
6. Declared-law check, media and a fresh output directory.
7. The lock, recording `inputs.selection` = {records sha, selection json sha, manifest sha, selected, labels}.

**PASS wording:** "competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration
provisional, optimizer budget unequal", followed by the selected candidate's labels.

H1 is not part of this build's execution.

## 11. Defects in the DESIGN section 6 sketch, and their fixes

| # | Defect | Fix |
|---|---|---|
| D1 | `run_proxy.py` hard-codes `MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"` and reads `<own root>/declarations`. A byte copy refuses every v5-bound card. Editing it breaks the card's `host.runner_sha256`. | New `run/run_proxy_v5.py`. It checks the v5 chain binds the v4 step-C sha, then calls the byte-identical `run_proxy.run(card=O/v4/declarations/api-line1d-proxy-exact.json, manifest_dir=O/v4/declarations, …)`. That is the genuine manifest binding these card bytes. The cells' provenance then has the same form as the carried v4 PX cells. |
| D2 | The `V4`/`V3` aliases would collapse the H1 lock chain onto v5. | Explicit archive lock paths, plus a test (section 10). |
| D3 | 40 pre-H1 cells. | Plan (b): 4 cells, with the NOT_RUN semantics of section 7. |
| D4 | No anchor on the carried placement G1D path. | A 9th anchor. |
| D5 | The stage-P checkout fallback could run v5 cells on 38ce16c39. | Policy-required preflight, plus the INVALID provenance rule (section 2). |
| D6 | `py.txt` pins wt-candidate-v4. | `py-v5.txt`, bound at step B, plus the import-root preflight. |
| D7 | `run_preh1` unlocks at step B, not step C. | Step C refuses a non-empty ledger. The scorer's ledger threshold is the step-C `frozen_utc`. |
| D8 | Plan-(b) NOT_RUN gives incomplete Pareto vectors. | Display "—". |
| D9 | The stage-P suite asserts the ledger is absent. | It is a pre-queue gate only. Post-freeze checks live in `itests -m frozen`. |
| D10 | v4 gaps: labels null, absolute paths. | Sections 8 and 9. |
| D11 **[A]** | `rederive` raised on a law whose references cannot be rebuilt. | Returns a problem (step B refuses). |

## 12. Steps A/B/C (what is declared, bound and hashed)

**Step A (build).**
- Writes the files of section 13 and passes the tests.
- Creates no policy, no `v5/declarations/`, no runs and no ledger.
- The stage-P bound files stay byte-identical (`declare_preh1 --check`, `receipt_preh1 --verify`).

**Step B: `declarations/make_declarations.py` (PYV; no training).**
- **Checks.** It refuses on any failure, writing nothing:
  - the checkout verifies at db0d8cd53;
  - `py-v5.txt` equals the `py.txt` substitution;
  - the pre-H1 chain holds and `receipt_preh1.verify() == []`;
  - `check_v2_delta(...) == []`;
  - the ledger is absent;
  - **[A]** the source delta is allow-listed (section 4); PX and PRE host cases agree on resources and
    architecture, and each PRE expected recipe equals its host resolution on db0d8cd53 (cross-check); the `PYV`
    environment versions are recorded (the dry import itself is FREEZE-PLAN step 0). **[R] (review C1)** The host
    resolution is the real pre-H1 host's own code: `preh1_host.build_preh1(recipe_name=r, construction_only=True)
    .recipe` (`num_particles`, `z_dim`, `batch_size` from the case, plus `total_steps` when `continuous_policy` is
    None), exactly as `run_preh1` builds it; construction samples, trains and writes nothing. The comparison is
    exact (`make_declarations.preh1_resolution_problems`);
  - **[R] (review C3)** every owner document exists (a missing one refuses; none is dropped);
  - re-derivation: the 13 references rebuilt with `admit_preh1.build_refs`, `score_refs` and `gap_v3.derive_exact`
    on `preh1_law.DECLARED` must give table shas equal to `admission/…-references.json`, and a result equal to the
    frozen derivation's `rule`, `branch` and `gates`. There is no attainability re-fit; the host byte-equality binds
    it;
  - the v4 chain holds;
  - the section 4 field checks pass;
  - the 5 v4 cards are byte-equal to the v4 step-C entries.
- **Writes.**
  - `v5/declarations/<5 v4 card ids>.json`: byte copies.
  - `v5/declarations/step-B/`:
    - `candidates.json` (40; labels, delta, census, `added_recipe_keys`, `preh1_cells` in order, `preh1_no_cell`);
    - `carried.json` (156);
    - `anchors.json` (9);
    - `preh1.json`: the receipt sha, pre-H1 step-B `073f41ae…` and step-C `f648c67e…`, the card `7702dc2e…`, the
      `check_v2` result, the re-derivation result, and the ledger state at B;
    - `manifest.json` + `.sha256`.
  - `O/policy/policy-calibrated-v5.json` + `.sha256`.
- **The step-B manifest** (schema `competent-baseline-v5-manifest-v1`, step B) records:
  - `files`: the policy, the four step-B jsons, the 5 card copies and `v5/py-v5.txt`;
  - `bound_code`: every `v5/{lib,run,controls,selection,declarations,preh1}/*.py` except `unbound_code` =
    `v5/lib/board_v5.py` **[A] (I4)**;
  - **[A] (I10)** `environment`: python, torch, numpy, scipy, matplotlib, Pillow and particlegan versions;
    `source_delta`: the changed paths C4→C5;
  - `owner_documents`: both OWNER-DECISIONS files with their sidecars, SPEC-v5.md, FREEZE-PLAN-v5.md, BUILD-v5.md,
    RUN-v5.md, preh1
    DESIGN.md, RESULT-v4.md, v2 RESULT-dev.md and SUMMARY.json. **[R] (review C3)** Re-hashed by step C and by
    step B `--check` and `--step-c --check` (the document freeze is enforced, not honor-based);
  - `build`: the worktree, commit and source sha, equal to the policy;
  - `v4_archive`: shas;
  - `declared_utc`.

**Policy `policy-calibrated-v5.json`** (v4 shape):
- `schema`/`id`: `competent-baseline-policy-v5`;
- `supersedes`: v4 `e1a08376…`, "v4 stays byte for byte";
- `checkouts`:
  - `candidate`: worktree wt-candidate-v5, commit db0d8cd53…, label, clean, source_sha256, version,
    particlegan_file, `default_recipe unified_v20`, `python_prefix v5/py-v5.txt` + sha, role "every new v5 cell
    (pre-H1, anchors, v2) and H1";
  - `v4_source` 38ce16c39 (carried v4 cells and the pre-H1 admission);
  - `carried_source` 03ab6ad13;
  - `v2_repo` (wt-placement-v2, base 38ce16c39, head db0d8cd53);
- `gating`: the 4 ids;
- `competent`: the 4-way AND;
- `identities`: roles as in section 3;
- `preh1`: receipt, manifests, card, plan `b`, ordered cells, `no_cell_rule`;
- `labels`;
- `carried` and `anchors` rules;
- `protocol`: seed 0, 24 checks, terminal 5, cpu, 1 thread, no seed search;
- `selection`: "rank_v3 order, 4-identity gating tuple (lib/rank_v5.py)";
- `h1`: the lock chain v5→v4→v3, requires a verified SELECTED, run once, pass wording;
- `owner_documents`;
- `decisions`: plan (b) (orchestrator).

**Step C: `make_declarations.py --step-c` (no derivation).**
- Checks, in order (`step_c_checks`): step B is bound and its files unchanged; **[A] (I5)** the re-hashed
  `bound_code` equals the step-B `bound_code` (any edit between B and C refuses); **[R] (review C3)** the owner
  documents equal their step-B shas; the ledger is absent or empty; the 6 cards are ADMITTED.
- **[R] (review C4)** `--step-c --check` repeats every check except the empty ledger, so the chains can be
  re-verified after the runs (it reports `ledger_lines`).
- Writes `v5/declarations/manifest.json` + `.sha256` (step C):
  - `files`: the 5 copies, `v5/preh1/api-line1d-preh1-exact.json` and `v5/preh1/manifest.json`;
  - `bound_code`, re-hashed;
  - `admitted`;
  - `step_b_manifest_sha256`;
  - `frozen_utc`: **[A] defect h** the ledger threshold of section 7 (not the step-B time).
- After step C, `common.freeze_chain()` and `preh1_host.freeze_chain()` hold. The queue, the scorer and `run_h1`
  refuse on any break.

**How `run_preh1`'s refusal lifts.** After step B:
- `frozen_candidates()` finds `v5/declarations/step-B/candidates.json` bound by the v5 step-B manifest;
- `common` configures wt-candidate-v5 from the now-bound policy.

From then on, a recipe in the 40 passes. The queue still waits for step C. A ledger line dated before step C is
INVALID (D7).

## 13. Files

| Kind | Files |
|---|---|
| **Stage-P, unchanged** (bound by the pre-H1 manifests) | `lib/{common,exact_eval,line3_law,tables,gap_v3,h1_host,served_pins,preh1_draw,preh1_host,preh1_law,preh1_redraw}.py`, `controls/capacity.py`, `run/run_preh1.py`, `preh1/*`, `tests/*`, `h1tests/*`, `py.txt`, `PREREG-PLAN.md` |
| **Byte copies of v4** (sha equal to the v4 step-C `bound_code`) | `lib/{tap,rank_v3,proxy_law,proxy_host,board_v3}.py`, `run/{run_exact_vector,run_g1d_v3,run_proxy}.py`. The 5 cards are copied at step B. |
| **Changed from v4** | `lib/score_cells.py`, `selection/run_selection.py`, `declarations/make_declarations.py`, `run/run_h1.py`, `lib/board_v5.py` (from board_v4) |
| **New** | `lib/rank_v5.py`, `run/run_proxy_v5.py`, `py-v5.txt`, `itests/{conftest.py,pt.sh,v5world.py,test_v5.py,test_board_v5.py}` |

`itests/conftest.py` configures wt-candidate-v5 @ db0d8cd53 (read only). Marker `frozen` means a test needs the real
step-C state (skipped before it); `slow` marks re-scores of archived cells and fresh processes. Everything else uses
tmp fixtures, the synthetic selection world `v5world.py` (real `score_all` with card, anchor and carried loaders
stubbed) or SYNTHETIC laws. **[A] (I11)** itests are verification only: they are not in `bound_code`, never write
under `v3/`, `v4/`, `policy/`, `superseded/` or `preh1/` (session sha snapshot), and leave both worktrees'
`git status` empty. BUILD-v5.md lists the tests with counts.

**Tests and semantic controls (`itests`).**
1. **Copies.** The 8 copies equal the v4 shas. The stage-P chain holds. The v3, v4 and policy trees are unchanged
   (sha snapshot before and after the session).
2. **`run_h1`.**
   - The diff scope passes.
   - The 3 lock paths are distinct and resolve to `v5/`, `v4/` and `v3/` `confirmation/`.
   - With the archive roots monkeypatched to tmp, a lock in each gives exit 3 before any lock write.
   - `verify_selection` refuses NO_COMPETENT records and records whose labels differ from `candidates.json`.
3. **Forbidden fallback.**
   - No bound v5 policy: preflight and `run_proxy_v5` refuse (no stage-P checkout).
   - A missing PRE cell stays NOT_RUN and never falls to the PX or H1 scorer.
   - A PRE table through the PX/H1 scorer is refused by the sha guard.
   - `auto` is refused.
   - A requested name that differs from the resolved name is INVALID.
   - A PX cell with another `manifest_sha256` is INVALID.
   - A new cell whose `checkout_commit` is not db0d8cd53 is INVALID.
4. **Damage.**
   - Displacing k narrow-component rows in a synthetic PRE and PX table flips the verdict to FAIL.
   - One flipped byte in `exact-tables.npz` gives INVALID, not FAIL.
   - A tampered tmp copy of a carried cell gives PARTIAL_INVALID and a selection INVALID.
   - One altered anchor check sha gives anchors INVALID.
   - An extra key on the v2 dict, or a changed value on any of the 39, stops step B.
   - A changed batch sequence or v2 initial digest gives INVALID.
5. **Plan (b) and competence.**
   - PX FAIL with PRE NOT_RUN gives False, so NO_COMPETENT.
   - v2 with 3 PASS and PRE NOT_RUN or ERROR gives UNDETERMINED.
   - 4 PASS gives SELECTED.
   - INELIGIBLE is unchanged.
   - Ledger: a line before step C, an unmatched v2 line, or v2 not first gives INVALID.
   - A `SynPreH1` cell gives INVALID.
6. **Label carry-through.** `candidates.json` labels appear in `records.candidates[n].labels` (deep-equal) and in
   `selection.selected_labels`. The digest changes when a label changes. The board md and json render every value. A
   dropped label makes the board refuse.
7. **Relative paths.**
   - A regex scan of `records.json`, `leaderboard.{md,json}` and `RESULT-v5.md` finds no absolute path: no leading
     `/`, no `~`, no `str(O)`, no `/Users/`.
   - Links resolve from the file's own directory.
8. **Fresh-process import order. [A]** The draft asked both orders to succeed; once the checkout is verified it
   cannot be replaced, so the built semantics are:
   - `candidate_block` first: `common` configures db0d8cd53 (before it, the stage-P fallback is 38ce16c39, the I6
     hazard, asserted);
   - `preh1_host` imported first: `candidate_block` refuses ("cannot be replaced");
   - importing `run_h1` writes nothing; `run_proxy_v5` installs the shim;
   - `PYV` imports torch 2.15.0, numpy 2.5.5, scipy 1.18.1 and particlegan from wt-candidate-v5 with no import-root
     problem; under `PYC` particlegan is wt-candidate-v4 and the import root refuses.
9. **Frozen (`-m frozen`, after step C).**
   - **[R] (review C3)** the real `preflight` of each phase calls the order gate and the anchors(/carried) gate;
   - step-C `bound_code` equals step B's and excludes the board; the policy commit is db0d8cd53;
   - carried 156 with the split; anchors 9, the first 6 equal to v4's; the candidate set (40);
   - the full carried re-score (156 equal to v4, slow);
   - `v5/confirmation` absent (session snapshot).

## 14. Outcome labels and what follows

FAIL stays distinct from BLOCKED, ERROR, INVALID, INCOMPLETE, TIMEOUT, PREREQ_FAIL and INELIGIBLE everywhere.

| Selection | Meaning | Then |
|---|---|---|
| **SELECTED** | Exactly the competent set's top. Realistically only v2 can be competent: the other 39 are determined by carried evidence. | Verify: recompute from the tables, execution fidelity, policy and both chains, pre-H1 provenance and ledger, labels and paths. Then **H1 once** in a separate, approved session (FREEZE-PLAN-v5 step 8). H1 PASS gives the wording plus labels; H1 FAIL is published as a faithful FAIL. No retune. |
| **NO_COMPETENT** | Every frozen candidate is determined and none passes all 4. | Publish the board and `placement/RESULT-v5.md` with v2's failing gate(s). No hold retune (K3), no tau change, no seed search. H1 stays untouched. The pre-H1 identity is now observed, so any v6 needs a fresh pre-registered identity. BA stays a separate base-recipe idea. |
| **UNDETERMINED** | No competent candidate, and a frozen candidate (v2) has a gating cell not COMPLETE without a gating FAIL. | NO_CELL: one queue retry of that phase (a pre-H1 third start is refused in code). ERROR, TIMEOUT and INCOMPLETE cells stay as recorded. Report; owner decision; no H1. |
| **BLOCKED** | A gating card not ADMITTED, or the frozen set unbound. Step B refuses before this if v2 is missing. | Stop before or after the queue as recorded; owner decision. |
| **INVALID** | A broken v5 or pre-H1 chain, an unbound card or manifest, anchors INVALID, carried PARTIAL_INVALID, a provenance, stream or ledger breach, or a receipt verify failure. | Report the `integrity`, `anchors`, `carried`, `freeze_chain` and `preh1` blocks. Never edit records. No H1. A fix needs a new policy version and evidence identity; the v5 records stay as receipts. |

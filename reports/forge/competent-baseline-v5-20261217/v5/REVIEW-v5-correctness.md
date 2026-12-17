# REVIEW-v5-correctness (independent reviewer, 2026-12-17; correctness lens)

Verdict: **BLOCKING** (one defect: step B cannot complete as built). Everything else is sound. The defect is fail-safe: step B
computes all of its output in memory and refuses before writing, so nothing was or would be contaminated. `make_declarations.py` is
bound at step B, so it must be fixed and re-reviewed before step B runs.

Read only. No cell, anchor, step A/B/C, queue phase or H1 was run. No file under `v5/` was edited. See "What I executed" at the end.

## Findings

### 1. BLOCKING: the step-B pre-H1 host-resolution cross-check omits the host resources, so step B refuses for all four recipes

`make_declarations.build_all` (the loop under "host resolution on C5 (cross-check)") compares each frozen PRE expected recipe with
`api_run.json_value(get_recipe(r, **opts).to_dict())`, where `opts` is `{}` or `{total_steps: 1200}` only. The real host
(`lib/preh1_host.py` lines 215-229) builds `get_recipe(r, num_particles=case["particles"], z_dim=case["z_dim"],
batch_size=case["batch_size"], total_steps=...)`, and the carried v4 PX receipts the expectation is built from record exactly that.

Reproduced on the real data under PYV, using the code's own `expected_recipes(...)`:

| recipe | differences between the code's resolution and the frozen expectation |
|---|---|
| `t4_nash_v3_placement_v2`, `t4_nash_v3_placement`, `t4_nash_v3`, `unified_v20` (all four) | `num_particles` 20000 vs 256, `batch_size` 2048 vs 128, `z_dim` 2 vs 4 |

Adding the three resource options (taken from the card case) makes all four equal. As built, the first recipe raises
`Refused("t4_nash_v3_placement_v2: the C5 host-resolved recipe differs from the frozen expectation")` and step B stops. The FREEZE-PLAN
"expected output" can never be produced.

Why the tests missed it: no itest runs `build_all`, `step_b`, `candidates_doc`, `policy_doc` or `manifest_b` (grep of `itests/test_v5.py`:
only `field_rows`, `anchors_doc`, `carried_doc`, `candidate_block` are called). The cross-check loop is inline code in `build_all`.

Fix: build the host resolution with the same options the host uses (best: one shared helper, e.g. `preh1_host.resolve_recipe`-style, or
`options = dict(num_particles=case["particles"], z_dim=case["z_dim"], batch_size=case["batch_size"])` plus `total_steps` when
`continuous_policy is None`). Move the loop into a function and add an itest that runs it on the real v4 receipts (no training), with
a damage case (drop one resource option, expect a refusal). Re-run this review's probe afterwards. Do not loosen the comparison.

### 2. MAJOR (test gap): five selection-critical lines survive deletion

I mutated a copy of `v5/` (outside the real tree) and ran the itests. Mutations that no test catches:

| Mutation (deleted or neutralised) | Effect if it were real |
|---|---|
| `carried_compare` returns `[]` (`lib/score_cells.py`) | A carried re-score that differs from its v4 record is accepted as VALID. The tamper test only breaks the sha bindings, never the score. The frozen full re-score also asserts VALID, so it cannot see this either. |
| `score_all`: anchors INVALID no longer appends to `invalid` | Anchor failure no longer makes the selection INVALID (SPEC section 6). |
| `score_all`: carried `PARTIAL_INVALID` no longer fatal | A carried mismatch does not invalidate the selection (SPEC section 5). |
| `score_all`: ledger INVALID no longer fatal | A bad or reordered pre-H1 ledger does not invalidate the selection. |
| `score_all`: pre-H1 chain or receipt INVALID no longer fatal | Same for the receipt chain. |

`reconcile_ledger`, `verify_anchors` and `score_carried` are each tested alone, but the world tests stub anchors and carried as VALID and
never pass an INVALID anchor, ledger, carried or pre-H1 status through `score_all`. The code, read line by line, is correct today; the
tests would not notice a regression.

Fix: add world tests asserting `selection.status == "INVALID"` for each of the four, and a `carried_compare` negative (monkeypatch
`score_cell` to flip a verdict while the v4 record sha still matches, expect `PARTIAL_INVALID`).

### 3. MINOR: other untested wiring

- `provenance`: neutralising the PX `host_class == proxy_host.ProxyFixture` check survives (the PRE host class is tested, the PX one is not).
- `run_selection.preflight`: removing the call to `anchors_carried_gate()` or to `preh1_order_gate()` survives. Both functions are tested
  alone, and by reading `preflight` the calls are correct. A policy-present test is impossible before step B, so add the call-wiring check
  to the frozen test set.
- The `cells` phase has no precondition (anchors, v2's pre-H1 cell), so the stated order is operator-enforced (also in REVIEW-v5-compliance, item 5).
- The "retry once" rule for a pre-H1 NO_CELL is not enforced: `preh1_order_gate` allows any number of v2-only ledger lines, and each is
  another observation of the pristine law (also compliance item 6). The scorer reconciles every line, so it is disclosed, not hidden.

### 4. MINOR: operator-sheet numbers

- FREEZE-PLAN step 0 expects `93 passed, 2 skipped` for the itests. The suite gives 94 (BUILD and RUN say 94). I got 94 passed, 2 skipped.
- FREEZE-PLAN says step B takes "under 2 min". `preh1_checks` alone (mostly `check_v2_delta`) took 140 s here, and the rest adds more.
  Run step B in the background with the other long steps; the 4-minute foreground limit is close.

### 5. NIT: absolute-path detector

`score_cells._ABS` only matches an absolute path after whitespace, a quote, `(`, `=`, `:`, `,` or `[`. After a backtick, `|`, `;` or `{` it does not match
(`absolute_paths("see `/Users/x/y`") == []`). `relativize` already rewrites every `O`-prefixed path regardless of context, so only non-`O`
absolute paths are exposed. The FREEZE-PLAN step-7 external grep uses a broader prefix class and does catch backticks. Widen the class or add the characters.

## What is correct (checked against SPEC-v5, read in code and exercised)

| Item | Result |
|---|---|
| Gating tuple and rank | `rank_v5.GATING` is R8A, G1D, PX, PRE; the order is rank_v3's (numerical FAIL or DIVERGED, then R8A INELIGIBLE, then any gating cell not COMPLETE, then all PASS). PRE NOT_RUN gives None (UNDETERMINED for v2) and a PX FAIL still gives False. Removing PRE from the tuple is caught by 3 tests. |
| Field | 40 candidates. Real `field()` run: 39 v4 presets unchanged on C5 (v4 keys equal, none added or removed, new attributes at defaults), v2 equals parent plus exactly `{placement_lr_hold: .1, placement_radial_centred: true}`, registry delta is exactly the one slot. |
| Source delta C4 to C5 | All changed `.py` under the source dirs are in `ALLOWED_DELTA`; `benchmarks/toy_audit/` and `lib/` unchanged. |
| Stage P identity | `declare_preh1 --check` ok, `receipt_preh1 --verify` ok, `--check-v2` ok. Real `rederivation()`: `equal` (13 tables). Real `preh1_checks`: ok. |
| Carried | Real `carried_doc`: 156 cells, split 114 / 39 / 3. Re-score equality is implemented as `CARRIED_COMPARE` on nine fields (but see finding 2). A v5 cell for a carried key is INVALID. |
| Anchors | Real `anchors_doc`: 9 (v4's 6 reproduced from their v3 dirs plus the parent on R8A, G1D, PX). `verify_anchors` checks status, per-check shas, initial digests, batch sequence, recipe keys, extra keys at defaults, and the checkout commit (mutation caught). |
| Expected recipes | Real `expected_recipes`: v2 = parent receipt recipe plus DELTA for R8A, G1D, PX, R8H. The dev V2G receipts (hold .1) equal exactly that on all three tasks (hold .22 arm differs only in the hold, as expected). R8A initial digests and batch sequence equal the v4 parent's in dev. |
| Prefix control | Real `prefix_control`: the hold engages at update 923 (G1D) and 1107 (PX, PRE), so v2 differs from its parent only in the last checks (PX 1150, 1200). The board's Execution line says so. Mutations on recipe exactness, stream digests, prefix equality and PRE agreement are all caught. |
| Labels | Carried through `load_frozen_candidates`, `candidates[n].labels`, `selected_labels`, the digest, the board refusal and `verify_selection_v5` (mutations caught). Real `candidates_doc`: labels for the parent, the two references and v2; v2's block has the `selected_hold_labels` keys plus the step-B additions. |
| Provenance | Runner sha, `checkout_commit`, PX manifest sha, PRE routing through `preh1_law` only, each caught by mutation. PX and PRE card runner shas equal the files. PX and PRE host cases agree. All six cards are ADMITTED. |
| Ledger | `reconcile_ledger` matches on resolved `out`; unmatched, late and not-first lines are each caught. Real `run_preh1` writes `out` as `str(out.resolve())`, `_utc()` is tz-aware, and step C's `frozen_utc` is tz-aware, so the comparison cannot raise. |
| Relative paths | The real policy, candidates, carried and anchors docs hold no absolute path except the policy's worktree fields (the policy is not a report). Records and the board are relativized and refuse on a leak. |
| Step A/B/C binding | `bound_code` excludes only `board_v5.py`; step C requires equality with step B's and an empty ledger; `freeze_chain` re-hashes both. The root of trust for the policy checkout is the step-B manifest `build` block. Mutations caught. |
| `run_preh1` refusal | Stage-P `frozen_candidates` needs the bound v5 step-B candidates file; with no policy `common` falls back to the pre-H1 build checkout only, and `run_selection`, `run_proxy_v5` and the scorer refuse that fallback. |
| H1 lock chain | `run_h1` is v4 plus the allowed hunks; `verify_selection` is rebound to `verify_selection_v5`; v5, v4 and v3 locks each refuse before any write (mutation on the v4 lock caught). |
| Test suite | `itests/pt.sh -q`: 94 passed, 2 skipped (the 2 frozen tests). |

## Mutation table (copy of `v5/` in `/tmp`, symlinked archives; failures compared with an unmutated baseline)

Caught: drop PRE from GATING; labels dropped in candidates; `selected_labels` dropped; recipe exactness off; matched-stream off; prefix off; PRE
agreement off; ledger unmatched ok; ledger first not checked; ledger lateness not checked; anchor checks ignored; anchor commit ignored;
`verify_selection_v5` labels off, re-score off, commit off; PX manifest off; runner sha off; commit check off; PRE routed to the exact scorer;
INVALID new cell not fatal; step C `bound_code` check off; step C ledger check off; H1 v4 lock off.

Survived (findings 2 and 3): `carried_compare` neutralised; anchors, carried, ledger and pre-H1 chain INVALID not fatal in `score_all`; PX host class;
`anchors_carried_gate` and `preh1_order_gate` calls removed from `preflight`. Also survived, redundant by design: `verify_selection_v5` digest check, rank re-derivation
and the `anchors/carried/preh1 VALID` part loop (each is backed by another check).

## What I executed

- `itests/pt.sh -q` in the real tree (94 passed, 2 skipped); the stage-P `declare_preh1 --check`, `receipt_preh1 --verify` and `--check-v2` under PYC.
- In-memory helper calls under PYV (no writes; `make_declarations.LOG` redirected to `/tmp`): `candidate_block` (configure and verify C5), `prefix_problems`,
  `preh1_checks`, `rederivation`, `source_delta`, `environment`, `v4_archive`, `field`, `expected_recipes`, `prefix_control`, `candidates_doc`, `carried_doc`,
  `anchors_doc`, `policy_doc`. I did not call `build_all`, `step_b`, `step_c` or `main`.
- Mutation runs and a full stage-P and H1-parity run in a `/tmp` copy. That copy fails 1 stage-P test and 6 H1-parity tests that spawn fresh processes (a missing
  `references` module and a ROOT comparison), a sandbox artefact; the real-tree results (54 and 217 passed) are in BUILD-v5 and were not re-run.

## Housekeeping disclosure

Early in the review I ran an unquoted `eval "$PYV ..."` from `v5/`; the unquoted `<4` redirected stdout to a 0-byte file `v5/=3.8,`. The compliance
review (item 1) reported it as a stray file; it was created by this reviewer, outside every bound directory, and I deleted it. Nothing else under `v5/`
was created by me, and `git status` is empty in `wt-candidate-v5`, `wt-candidate-v4` and `wt-placement-v2`. No policy v5, step-B manifest, ledger, `runs/` or
`confirmation/` exists.

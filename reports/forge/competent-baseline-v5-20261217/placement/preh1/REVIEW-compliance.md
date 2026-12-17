# Pre-H1 review: compliance and contamination (2026-12-16)

Scope: `api-line1d-preh1-exact`, v5 stage P. Everything below was reproduced or read, not taken from the build summary.

## Verdict

No contamination found. Two minor evidence gaps and one major planning gap (the v2 base) need fixing before P2/P4.

## Checks

| Check | Result | Evidence |
|---|---|---|
| ${O}/v4 bound code and files unmodified | PASS | Re-hashed every `bound_code` (23) and `files` (9) entry of `v4/declarations/manifest.json` (step C) and `step-B/manifest.json` (plus 7 `owner_documents`, which include `policy-calibrated-v4.json`): 0 mismatches, 0 missing. Both manifest sidecars match (`cbabe069…`, `4c6780db…`). |
| Nothing else in v4 or policy changed | PASS | Non-log files newer than the step-C manifest are the v4 selection runs and `selection/records.json` (17:48). Newest mtime in v4 is `logs/board_v4.log` (17:53). Nothing in v4, policy or v3 is newer than `RESULT-v4.md` (17:54). The build began about 22:00. The 5 `policy/*.json` shas match their sidecars. No `__pycache__` or `.pyc` in v4 or policy. |
| No wt-* worktree edited by this build | PASS (with a caveat) | `wt-candidate-v4`: HEAD `38ce16c39`, clean (porcelain empty, untracked included), nothing modified after 17:23. Other worktrees are clean except `wt-develop`, which has an untracked `uv.lock` only. `wt-placement`, `wt-pr3-check` and `wt-v3-report` have files changed after 17:54, but they are committed by other sessions (`912cbf71b`, `fd660d325`, `295307006`; PR #3 and v3-report work). No `preh1` or law text in any of the 14 worktrees (`git grep`). See finding 1 for the consequence. |
| No candidate recipe touched the new law | PASS | v5 has no `runs/`, no cells, no `confirmation/`, no `logs/preh1-observations.jsonl`, no `__pycache__`. The only recipe run on the new identity is `minimal` (an anchor, not a candidate), 2 updates, on SYN laws (`tests/synhelp.py` asserts `law.sha256() != DECLARED`). H1-parity tests train `unified_v20` on ring8 prefixes only. `no_h1_training` guards `Line3Fixture.step`. `test_preh1_host` binds the real law to `construction_only` or to sampler and scorer controls, with no training. |
| Nothing ran on H1 | PASS | v4 has no `api-line3-shapes-exact` run directory. v5 has no `run_h1.py`, and `test_run_h1_scope` asserts it is absent. Parity log: `modules from v5: True; v5/confirmation exists: False`. |
| v5 copies equal v4 | PASS | `exact_eval`, `gap_v3`, `h1_host`, `line3_law`, `served_pins`, `tables`, `controls/capacity.py` and the 6 `h1tests` files are byte-identical to v4. Only `common.py` differs (paths, ids, `configure_from_preh1`), and the diff matches its docstring. |
| Law distinct from H1 and proxy | PASS | Recomputed (scipy): KS to H1 `.2502`, to the v4 proxy `.3500`. Different families per cell, masses `.35/.20/.45` against H1's `.50/.30/.20` and the proxy's `.35/.65`. A mirrored, shifted H1 reaches KS `.151` (at shift -0.5), and the card already says "shape-similar, not far from H1". |
| Draw rule precedes the draw | PASS (self-attested, disclosed) | `RULE-RECEIPT` `05:12:50Z`, `draw_start` `05:12:50Z`, `draw_done` `05:12:51Z`. `run_draw` refuses without the receipt, refuses if the code differs from the receipt, and refuses a second draw. The receipt's `preh1_draw.py`, `tables.py`, `line3_law.py` and `test_preh1_draw.py` shas all match the current files. `--check` re-run: `{"check":"ok"}` with no file written. Card `draw.order` discloses the seed predating the rule, the 1 s gap and the self-attestation. |
| PREREG-PLAN orders freeze before any v2 run | PASS | P0 to P4, then v2. The v2 first commit must carry `Preh1-Freeze-Receipt: <sha of the P4 receipt>`, so a truthful commit cannot predate P4. `run_preh1` refuses all recipes until the v5 step-B candidate set exists. `receipt build` refuses if the ledger or v5 step B exists. |
| Draft card sha | PASS | `fe7091cf…bd87b` matches PREREG-PLAN P2. |

## Findings

1. **MAJOR: the v2 base is now stale, so `--check-v2` would fail on the obvious v2 branch.** PREREG-PLAN and DESIGN fix `--base 38ce16c39` and require every commit in `base..head` to be committed after `frozen_utc` and unreachable from any snapshot ref.
   - The live placement branch `gabehamilton/placement-target-table` is at `fd660d325`, two commits past the base (`912cbf71b` at 22:25 and `fd660d325` at 22:56, both touching `training.py` or `api.py`). Both predate the freeze.
   - If the v2 delta is built on that branch, base..head contains them, so `check_v2` reports "not after frozen_utc" and "reachable from snapshot ref". The plan says any failure makes v5 INVALID.
   - The plan never says which base v2 must use or what happens to the PR #3 fixes.
   - Fix: before P4, add one sentence to PREREG-PLAN and DESIGN section 5 note 4. Either (a) v2 branches from `38ce16c39` and the PR #3 fixes are re-committed as new post-receipt commits, or (b) the owner rebinds the candidate checkout to `fd660d325`, which means a new `build` block and source sha, regenerating the draft and re-reviewing. Option (a) is simpler.

2. **MINOR: the claim "v3, v4 and policy byte-unchanged (sha listing before and after)" is not reproducible.** BUILD.md cites a before/after listing, but no such file exists under `v5/` or `placement/preh1/`.
   - I re-verified through the step-B and step-C manifests, which cover bound code and cards only. `v4/selection/records.json` (`2dfb2eba…`) and `placement/RESULT-v4.md` (`b7c90346…`) are in neither manifest. The P4 receipt records the records sha but only at P4.
   - Fix: write `placement/preh1/SHA-v3-v4-policy.txt` now (sha256 of every file under v3, v4 and policy) and cite it in BUILD.md. `receipt_preh1 --verify` could also bind `RESULT-v4.md`.

3. **MINOR: SYN plumbing runs leave records under the real identity in the production log directory.** `v5/logs/test-syn-run_preh1.log` has `cell_start`, `start` and `cell_done` events with `identity: api-line1d-preh1-exact` and `recipe: minimal`, and nothing in the lines marks them synthetic.
   - The synthetic marker lives only in the tmp `cell.json`. The log sits next to the real `run_preh1__NAME.log` files.
   - The ledger is correctly redirected to tmp, so the ledger check is unaffected. A later audit grepping logs by identity could read these as observations of the real law.
   - Fix: add `synthetic: true` and `host_class` to the `cell_start` and `cell_done` events when `fixture_class` is given. Or write test logs under pytest tmp. Or add a BUILD.md line naming this log as synthetic.

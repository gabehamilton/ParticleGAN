# REVIEW-v5-compliance (reviewer, 2026-12-17; read only, nothing edited, no cell, step A/B/C or H1 run)

Verdict: **PASS_WITH_MINOR**. No contamination, no frozen-file change, no observation of the pre-H1 identity or H1 by the build.
Eight minor findings and three nits; none blocks step 0. Items 1-3 and 7 are cheapest to fix before step B, because step B binds
`RUN-v5.md`, `BUILD-v5.md`, `SPEC-v5.md`, `FREEZE-PLAN-v5.md` and every bound `*.py`.

## Checks (reproduced, not taken from the build summary)

| Check | Result | Evidence |
|---|---|---|
| Stage-P bound files unchanged | PASS | `declare_preh1 --check` gives `{"check": "ok", "mismatches": []}` and `receipt_preh1 --verify` gives `{"verify": "ok", "failures": []}`, both under PYC. `FREEZE-RECEIPT.json` sha is `edf07c7d…`. |
| v3/v4/policy untouched | PASS | `shasum -a 256 -c` over all 2192 entries of `placement/preh1/SHA-v3-v4-policy.txt`: 0 failures. `find v3 v4 policy` equals the listed set. `leaderboard.*` and `superseded/leaderboard-v3.*` are still dated 2026-12-16 17:53. |
| No pre-H1 or H1 observation | PASS | There is no `logs/preh1-observations.jsonl`, `runs/`, `confirmation/`, `declarations/step-B`, `declarations/manifest.json` or `policy-calibrated-v5.json`. Only synthetic-marked logs exist: `logs/test-syn-run_preh1.log` has 28 lines, all `synthetic: true`. The itests only touch the PX witness and read cards; none run `run_preh1` on the real law. |
| Worktrees | PASS | `git status --porcelain --untracked-files=normal` is empty in wt-candidate-v5 (HEAD `db0d8cd53`), wt-candidate-v4 and wt-placement-v2. |
| C4 to C5 delta | PASS | `git diff --name-only` shows source `.py` changes only in `particlegan/{placement,recipes,training}.py` and `experiments/forge/{adapters,api,boundaries,planning}.py`, all in `ALLOWED_DELTA`. `benchmarks/toy_audit/` and `lib/` are unchanged. |
| Byte copies | PASS | `tap`, `rank_v3`, `proxy_law`, `proxy_host`, `board_v3`, `run_exact_vector`, `run_g1d_v3` and `run_proxy` are `cmp`-equal to v4. The BUILD sha table (8 files) matches the files. |
| Tests re-run | PASS | `itests/pt.sh -q` gave 94 passed, 2 skipped (54 s, output to /tmp). A before/after stat of every non-itests file under v5 was identical. No `__pycache__`, `.pytest_cache` or `_tmp`. |
| RUN-v5 step 0 on macOS/zsh | PASS | I ran the read-only items: HEAD is `$C5`, `prefix-ok`, the `${=PYV}` import prints `2.15.0 2.5.5 1.18.1 …/wt-candidate-v5/particlegan/__init__.py`, `preh1_draw --check` is ok, `--check-v2` is ok, `pre-freeze-ok`. `${=VAR}` handles `>=3.8,<4` without a redirect. |
| FAIL vs INVALID/BLOCKED/INELIGIBLE | PASS | Code review of `score_all`, `rank_v5.competent`, `reconcile_ledger`. A broken recipe, stream, prefix, provenance or ledger control gives an INVALID new cell, and any INVALID new cell makes the selection INVALID. Only a COMPLETE FAIL or DIVERGED gives competent False. A missing or incomplete gating cell gives None (UNDETERMINED). R8A BLOCKED with an INELIGIBLE rule is excluded (B-1). PREREQ_FAIL on R8H is non-gating. |
| Plan (b) semantics | PASS | Against `v4/selection/records.json`: 36 candidates are `competent: False` and 3 are INELIGIBLE, with 0 lacking a numerical FAIL. So "NOT_RUN gives no UNDETERMINED" holds for the 36 others. |
| Labels | PASS | v2 labels come from `SUMMARY.json` `selected_hold_labels` (sha pinned as `v2_summary`): selection_contaminated for R8A, G1D and PX, optimizer_budget, tuning, r2. Step B adds mechanism status and the barrier residual. The scorer carries labels into `candidates[n].labels`, `selected_labels` and the digest. The board refuses if a labelled candidate loses them. |
| No seed search, matched streams | PASS | Seed 0 comes from gap 3. New cells must equal the frozen resolved recipe, initial digests and batch sequence. The 4 PRE cells must agree. Carried keys re-run are INVALID. |
| Bulk logs out of git | PASS | v5 is not in any git repo (`git rev-parse` fails). Logs are one JSON line per event under `logs/`. |
| Supersede target | PASS | The current `leaderboard.json` schema is exactly the `V4_SCHEMA` that `board_v5.supersede` tests for, so the v4 page will be archived byte for byte. |

## Findings

1. **MINOR: stray 0-byte file `v5/=3.8,`** (mtime 03:57, after BUILD-v5's "clean state" claim). It is the redirect artefact the RUN-v5 header warns about (an unquoted or `eval`'d `$PYV`: `>=3.8,<4`). It is outside the bound directories, so no hash is affected, but it contradicts "clean state". The `<4` redirect would have failed the command, so nothing ran. Fix: delete it before step 0 (I did not).
2. **MINOR: RUN-v5 never re-verifies v3/v4/policy byte identity.** Only the itests' before/after snapshot covers it. Fix: add to step 0 `(cd $O && shasum -a 256 -c <(grep -v '^#' placement/preh1/SHA-v3-v4-policy.txt) | grep -vc ': OK$')`, expecting a printed 0 (grep exits 1 on a zero count; I ran it and it prints 0). Re-run it after step 7. After step B it still passes, because `policy-calibrated-v5.*` is simply not listed.
3. **MINOR: `owner_documents` are recorded at step B but never re-verified.** `make_declarations.py` lines 548 and 611 write them, and nothing in `step_c_checks`, `--check`, `run_selection` or `run_h1` re-hashes them. Only `files` and `bound_code` are checked. SPEC and FREEZE-PLAN say `SPEC/FREEZE-PLAN/BUILD/RUN-v5.md` and the owner documents are "bound; do not edit". The comprehension `... if p.exists()` also drops a missing document silently. Fix: have `step_c_checks` and `--check` re-hash `owner_documents` and require each `OWNER_DOCS` entry to exist, or say the document freeze is honor-based.
4. **MINOR: `--step-c --check` refuses once the ledger is non-empty.** `step_c(check=True)` calls `step_c_checks`, which includes the "ledger not empty" refusal. After the first pre-H1 cell the documented chain check cannot be repeated, yet FREEZE-PLAN step 7 asks the verification workflow to confirm both chains. Fix: skip the ledger test in check mode, or tell the verifiers to use `common.freeze_chain()` and `receipt_preh1 --verify` after the runs.
5. **MINOR: the `cells` phase has no precondition** (`preflight` gates only the `preh1*` phases). The order anchors, v2, refs, cells is operator-enforced only, so the v2 R8A/G1D/PX/R8H cells can run before anchors or the pre-H1 observation. The scorer would still mark a bad run INVALID, so this is not a contamination path, but the stated order is not enforced. Fix: in `preflight("cells")`, require v2's pre-H1 `cell.json` (as `preh1-refs` does) and `verify_anchors` VALID.
6. **MINOR: the "retry once" limit for the single-shot pre-H1 identity is not enforced.** `preh1_order_gate` allows any number of v2-only ledger lines, and FREEZE-PLAN step 5 only says "rerun once". Each retry is another observation of the pristine law, and a crashed attempt's `logs/selection/preh1__…log` may hold per-check metrics. The scorer reconciles every line, so this is disclosed rather than hidden. Fix: refuse a phase if `runs/_failed/api-line1d-preh1-exact/<recipe>/` already has an attempt and one retry was used, and state in SPEC that the moved-aside attempt log is evidence (kept, not deleted).
7. **MINOR: operator-sheet inconsistencies.**
   - FREEZE-PLAN step 0 says the itests give "93 passed, 2 skipped"; RUN-v5, BUILD-v5 and the log say 94.
   - RUN step 2 starts the 7-minute frozen tests in the background but does not say to wait for them before step 3.
   - `tail -f` lines are shown as plain commands; a pasted `tail -f` blocks the shell past the 4-minute rule. Use `tail -n 20` for polling.
   - RUN step 7 omits the AGENTS.md "explanations and recommendations" for `RESULT-v5.md` (FREEZE-PLAN step 7.2 has it).
8. **MINOR: `board_v5.py` is unbound (I4).** The published page is therefore not tamper-evident by hash, only by rehearsal. This is a disclosed trade-off and the board cannot change a verdict. Optional: record its sha in `logs/board_v5.log` (already done: `md_sha256` and `json_sha256`) and in RESULT-v5.
9. **NIT: the PX column header is shortened.** `board_v5.PX_COL` says "selection task: observed v4 readout 2026-12-16"; the required label (and `score_cells.PX_LABEL`) says "observed at the v4 readout". Use one string.
10. **NIT: run order differs from the orchestrator wording.** The decision said "v2 cell first, then references and anchors". v5 runs anchors first (critique I1), then v2's pre-H1 cell, then the references. The anchors are 9, not DESIGN's 8. Both changes are disclosed in SPEC-v5 sections 6 and 7 and in the policy `decisions`; they are safer, because the pristine identity is spent only on a checkout that reproduces v4. The orchestrator should acknowledge them explicitly.
11. **NIT: `logs/test-*` files live next to production logs.** They are marked `synthetic: true` and the scorer ignores them. If a log audit by identity matters, note them in RESULT-v5.

## What I did not do

I did not run step B or any queue phase. Items needing the frozen state are untested by me: the two frozen tests, `step_c`, `anchors_doc`, `candidates_doc` and the real `v4_recipe_dicts` subprocess. I read them in code and trust the build's itest coverage for them.

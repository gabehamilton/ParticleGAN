# v5 design critique (workflow wf_1ec693fd-ea8, persisted by the orchestrator)

Verdict: BLOCKING

The v5 structure is sound. Gating, carried-by-sha, the plan (b) NOT_RUN semantics, the D1-D10 fixes and the outcome table all hold up against the v4 code and records. One defect, I1, must be specified before step B because step B and C are irreversible. Three majors (I2-I4) should go in the same amendment. Nothing found makes the plan non-executable on macOS: there is no Linux-only code, uv 0.6.11 is present, and the v4 tree is clean after a PYC import. I checked that 36 of the 36 eligible v4 candidates FAIL the proxy, so the plan-(b) claim is correct. I found no step that leaks or tunes on the pre-H1 identity or H1. The weak point is the order of observations, not information flow. On Decision 1, I recommend option 2 (anchors first). I did not write CRITIQUE-v5.md because the subagent rules forbid report .md files. This structured result is the full critique; the orchestrator can persist it to outputs/competent-baseline/v5/CRITIQUE-v5.md.

## I1 (blocking)

Decision 1: the single-shot pre-H1 identity is observed before anything checks that db0d8cd53 reproduces v4, and the plan has no gate between the two. The db0d8cd53 diff is not only a new slot. It changes the t4_nash_v3_placement path that v4 carried, and an anchor mismatch makes the selection INVALID with no repair. Recommend option 2: anchors first, plus a preflight gate.

Evidence: git diff 38ce16c39..db0d8cd53 touches particlegan/training.py (+66) and placement.py (+51). In _placement_fit the lr horizon changes from max_steps-or-total_steps to recipe.total_steps. _placement_batches now dedupes a reused batch by data_ptr rather than `is`. A fit-parameter binding check is new. Commits 1a46ca815 and 6cd36d516 (PR #3 fixes) are in the range. Hosts set total_steps = default_steps, so equality is likely, but the anchors are the only proof. score_all (v4 score_cells.py:1482) marks anchors INVALID and scores nothing, and that is only seen at step 6, after the PRE ledger line exists. run_preh1.py:187 appends the ledger line before construction, so an aborted attempt still counts. Rerunning v5 on an INVALID selection would not give a pristine identity again. The frozen card's observation_plan says 'preferred' (not binding) and names 8 anchors, while v5 has 9. The v4 queue (run_selection.py docstring) ran anchors first.

Fix: Reorder to anchors, then PRE v2, then PRE refs, then v2 cells, and disclose the deviation from the card's 'preferred' text. Add a queue preflight: phases preh1-v2 and preh1-refs refuse unless verify_anchors is VALID and the 156-cell carried re-score is VALID (both read-only). Remove or refuse `--phase all`. No information flows from anchors to PRE, so the order cannot create tuning freedom.

## I2 (major)

No control proves a cell executed the exact frozen recipe dict. The v4 scorer checks recipe names only. The v5 spec adds checks on initial digests, batch sequences and anchors, but nothing compares a new cell's resolved recipe to the frozen dict. Separately, the proxy and PRE anchors compare no recipe at all.

Evidence: score_cells.py:686-697 (_recorded_recipe_names) compares names only. No code reads the candidates.json census recipe_dict_sha256 when scoring. Proxy and PRE cells write `resolved_recipe` and have no `recipe` key (run_proxy.py write_cell, run_preh1.py write_cell; confirmed in the v4 PX cell). fingerprint() reads cell.get('recipe') (score_cells.py:1396), so the t4_nash_v3_placement x PX anchor fingerprint has recipe=None on both sides and the recipe comparison in compare_fingerprints is vacuous. This conflicts with AGENTS.md 'execute the exact resolved recipe' and 'record the resolved recipe'.

Fix: In score_cell, for every new cell (v2 and the 3 PRE references), require receipt.recipe and cell.resolved_recipe/recipe to equal the frozen candidates.json dict. For v2 that means t4_nash_v3_placement plus exactly {placement_lr_hold: 0.1, placement_radial_centred: true}, with total_steps and the other fields equal. Make fingerprint() fall back to resolved_recipe or receipt.recipe. Add a damage test: a cell whose recipe has hold 0.0 must be INVALID.

## I3 (major)

The matched-host proof across the two checkouts is thinner than the spec states. check_v2_delta byte-checks only two files. The anchors reproduce v1, t4_nash_v3, minimal and unified_v20, not v2's path with the new flags. PRE has no cross-checkout counterpart. The cards' master blocks still name 38ce16c39.

Evidence: receipt_preh1.py:46 HOST_BYTE_EQUAL = (lib/toy_models.py, particlegan/init.py). The diff also changes experiments/forge/*, docs and configs. benchmarks/toy_audit/** and lib/** are unchanged, but no step asserts that. The proxy card master block (and by the same freeze, the H1 card) says 'execution checkout of every new v4 cell and of H1' = 38ce16c39. A grep of score_cells.py, run_h1.py, the two runners, h1_host.py, proxy_host.py and gap_v3.py found no code comparing card master to the executed commit. H1 would run on db0d8cd53 under a card that names 38ce16c39. For t4_nash_v3_placement, learning_rate_scale <= 0.10 first holds at step 1107 of 1200 (computed with the PYC prefix), so the hold touches only the last two of the five terminal checks (1150 and 1200).

Fix: At step B, freeze in the manifest an allow-list diff 38ce16c39..db0d8cd53. Changed source files must be in {particlegan/placement.py, recipes.py, training.py, experiments/forge/{adapters,api,boundaries,planning}.py}. benchmarks/toy_audit/** and lib/** must be byte-equal. Add a prefix-equality control: v2's per-check table or draw shas must equal t4_nash_v3_placement's for every check before the hold engages (checks up to 1100 of 1200 on the 1-D identities PX, PRE and G1D; use the 1000-step budget for G1D). For R8A, compare only until the centred radial step can act. This ties v2 to the 38ce16c39 v1 cells per identity. Also require equal initial G, D and prior digests across the 4 PRE cells. State on the board and in the H1 wording that card master blocks are the v4 declaration and the executed commit is db0d8cd53. Say that v2's effect lies entirely in the last two terminal checks.

## I4 (major)

The board and report code is bound into the freeze chain, so a rendering or path bug found after the queue cannot be repaired without breaking the chain (selection INVALID and H1 refused). v4's two gaps, null labels and absolute paths, were exactly this kind and were only found after the run.

Evidence: v4 step-C bound_code includes v4/lib/board_v3.py and board_v4.py. SPEC section 12 binds v5/lib/*.py including board_v5.py. common.freeze_chain (v5 lib/common.py:331-348) re-hashes bound_code and the scorer and H1 refuse on any change. The step-7 verification workflow runs after the queue.

Fix: Keep score_cells, rank, runners and make_declarations in bound_code. Exclude board_v5.py and report generation (display-only, read records.json by sha), or rehearse the board on carried-plus-anchor records before the PRE phases. Add a ledger/path rehearsal on synthetic fixtures with a real PRE-shaped ledger line before the first real observation.

## I5 (minor)

Step-B manifest bound_code is not verified by any existing chain function. Code could change between step B and step C undetected.

Evidence: common.freeze_chain (lib/common.py:345) checks step-B `files` and step-C `bound_code` only. SPEC section 12 says step B records bound_code, but nothing reads it back.

Fix: Have make_declarations --step-c refuse unless the code hashes it is about to bind equal the step-B bound_code, and add that as a test.

## I6 (minor)

Import-order trap at step B. With no v5 policy, common configures the pre-H1 build (wt-candidate-v4) at import. receipt_preh1.verify() imports preh1_host, which imports h1_host, which calls ensure_master_on_path at import. That inserts wt-candidate-v4 at sys.path[0], verifies the v4 commit under a PYV process, and later configure(v5) is refused.

Evidence: common.py:205-222 and 374-375 (configure_from_preh1 fallback). h1_host.py:51. receipt_preh1.py verify() does `import preh1_host`. SPEC test 8 covers import orders only after the policy exists.

Fix: make_declarations must call common.configure(v5 worktree, C5, source) and ensure_master_on_path() before importing receipt_preh1, preh1_host, h1_host or admit_preh1. Add a fresh-process step-B-shaped test under PYV with no policy that asserts commit db0d8cd53.

## I7 (minor)

Ledger reconciliation and the relative-path scan have gaps. Path problems would surface only at step 7, after the queue.

Evidence: The ledger `out` is str(out.resolve()) (run_preh1.py:187). The queue's attempt record uses str(out). moved_leftover events (run_selection.py:122) carry no `out`. cell.ledger_entry embeds the absolute `out`. If records.json embeds ledger lines they fail the scan. The scan regex covers only /Users/, /home/, /private/ and /tmp/. Home-relative and other roots (/var/, /Volumes/, /opt/, ~) are not covered.

Fix: Reconcile on resolved paths, add `out` to moved_leftover, relativize ledger entries when copying them into records, and widen the scan to any leading-slash absolute path token and `~/`.

## I8 (minor)

The proxy wrapper pulls in the H1 runner module and PX cells record different common.py provenance than the carried v4 PX cells. The claim 'same form as the carried v4 PX cells' is imprecise.

Evidence: run_proxy.run() does `import run_h1` for media_dependencies and diverged_evidence (v4 run_proxy.py:57,101). In v5 that resolves to the unbuilt, changed v5/run/run_h1.py. The PRE runner avoided this on purpose (run_preh1.py docstring). cell.runner.common_sha256 is hashed from common.V4/lib/common.py, which under the alias is the v5 file.

Fix: Pin `run_h1.__file__` and its sha in run_proxy_v5, or pre-seed it with the byte copy of v4's functions. Assert the PX scorer ignores common_sha256, and test that importing run_h1 has no side effect on locks or records.

## I9 (minor)

Stated and executed behaviour disagree. 'The verdict is not read before the remaining phases run' cannot be enforced, because the bound runner prints and logs the verdict.

Evidence: run_preh1.py:208 logs cell_done with verdict, and :298 prints status and verdict to stdout. FREEZE-PLAN step 3 tails exactly that log. v2 is frozen and seed 0 is deterministic, so there is no selection effect.

Fix: Drop the claim, or say only that nothing downstream is conditioned on the verdict.

## I10 (minor)

Step 0 lacks environment and checkout-test preconditions that the v5 evidence depends on.

Evidence: py-v5.txt creates a new uv env keyed on the wt-candidate-v5 editable path, with no dry import. v4 cells ran with unpinned `--with numpy --with scipy` (v4 FREEZE-PLAN.md:35) and receipts record only torch, so numpy and scipy versions are unrecorded. Carried equality is exact float comparison (CARRIED_COMPARE), which depends on the scoring stack. AGENTS.md asks for continuation checks across mechanism activation boundaries. The checkout has tests/test_placement_v2.py and test_placement_contracts.py, but no step records that they pass on db0d8cd53.

Fix: Step 0 should run `${=PYV} -c 'import particlegan,torch,numpy,scipy'` and print the versions, and run the checkout's r2 tests from outside the tree with -p no:cacheprovider and PYTHONDONTWRITEBYTECODE. Afterwards `git status --porcelain` must be empty. Record the numpy and scipy versions in the step-B manifest. Do the carried re-score as a read-only rehearsal before step B if feasible.

## I11 (nit)

Smaller points in the spec and plan.

Evidence: (a) Because phases are separate commands, the `--phase` choices must be exactly the new set. (b) rank_v3.select needs U, v1 and cohort for the 4 identities, so plan-(b) rows only work if PRE NOT_RUN rows carry None. The spec's '—' display handles it. (c) The board keeps superseded/leaderboard-v4.* beside the current page. This follows the v3 precedent in superseded/, but AGENTS.md says only one generated leaderboard, the current one. (d) tests/, itests/ and h1tests/ are not bound.

Fix: State the phase set. Confirm the PRE NOT_RUN rows carry None. Note the superseded-copy precedent in RESULT-v5. Accept that unbound tests are verification, not evidence.

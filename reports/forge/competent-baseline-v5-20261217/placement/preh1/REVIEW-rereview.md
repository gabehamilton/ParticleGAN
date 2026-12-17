# Re-review of the regenerated pre-H1 step-B draft (2026-12-16)

Verdict: **PASS_WITH_MINOR.** No blocking or major defect. The draft is sound to declare at P2. Three minor and two
nit items below; M1 is a documentation fix that touches no bound file.

## Task 1: sha and reproduction

- `v5/preh1/draft/api-line1d-preh1-exact.json` sha256 = `23186a9ab00044b14bb04aa384fda83ec188b1f896232d573de6c50ba9c4ac16` (matches).
- `declare_preh1.py --draft` read first: it writes only `preh1/draft/<id>.json` (`--draft` returns before any
  step-B, ledger or manifest write; `common.configure`/`source_sha256`/`verify_checkout` only read the checkout).
  Ran it with the given checkout and commit. Output sha equals the expected one and `cmp` against a backup is
  identical. A before/after sha listing of every non-log file in `v5/` is identical (nothing else written); no
  `__pycache__`, no `preh1-observations.jsonl`, no `v5/confirmation`.
- `tests/pt.sh -m "not slow" -q`: 54 passed (writes only `v5/logs`, again confirmed by the listing).
- `SHA-v3-v4-policy.txt` (`ba9ace5f…`): re-checked with `shasum -c`, all 2191 files plus `RESULT-v4.md` still OK;
  nothing under v3/v4/policy is newer than the listing. (23 `__pycache__` entries in it under v3 date from
  11:29, before the build.)

## Task 2: R1-R8 against the code

| # | Result | Evidence |
|---|---|---|
| R1 | implemented | `run_preh1.run`: `preh1_host.freeze_chain(manifest_dir)` after all other refusals and immediately before `append_ledger`; `ManifestError` becomes `PreH1RunRefused`; refuses if the card's step-C sha is not the chain's; the ledger line and cell carry `step_b_manifest_sha256`. `cell_provenance` re-runs `freeze_chain(preh1_dir)` and compares both shas. `freeze_chain` re-hashes every step-B `files`/`bound_code` and step-C `files` entry. Test `test_freeze_chain_break_refuses_before_the_ledger` passes (no ledger, log or out dir). |
| R2 | implemented | `admit_preh1.RANK_BLOCK_GATE = "mix_ks<="`; power (i) is `(not rb["passed"]) and RANK_BLOCK_GATE in rb["failed"]`; `detail.rank_block` records `required_gate` and `fired`. Card `power_controls.rank_block.pass_rule` and DESIGN 3.4 agree. Test `test_power_rank_block_must_fail_through_mix_ks` passes. |
| R3 | implemented | `py.txt` and `tests/pt.sh` pin numpy 2.5.5 and scipy 1.18.1 (and torch 2.15.0); `declare_preh1.environment` refuses a differing PINNED package with a message naming `v5/py.txt`; the card records `environment` incl. `draw_platform`. `test_environment_is_pinned_to_the_draw_platform` checks both files and each refusal. `preh1_draw.py` unchanged (`aac8648f…` in the card's `draw.code`). |
| R4 | implemented | card `master.role` text as claimed; `receipt_preh1.HOST_BYTE_EQUAL` (`lib/toy_models.py`, `particlegan/init.py`, both tracked at the checkout, so `git diff --quiet -- paths` is not vacuous) is shared with `declare_preh1`; `check_v2_delta` enforces it. `preh1_redraw` is rule `-r2-v2`, adds `r1` and `r1_mirror` to the references; test shows an r1-like law passes the r1 references and fails `distinct` (KS 0). `preh1_redraw.py` is in `BOUND_CODE`. |
| R5 | implemented, re-measured | KS of mirrored H1 shifted over [-3, 3] step .01 against the declared law: min .150086 at shift -0.50; unmirrored min .24818 at +0.12. Card text "about .15 (min .1501 …)" is correct. |
| R6 | implemented | `check_v2_delta` requires `rev-parse base == receipt.build_commit`, `build_commit` is read from the step-C `build` block and P4 refuses a chain without one. PREREG-PLAN text matches. See M1 for the stale DESIGN text. |
| R7 | implemented | listing exists and verifies (above); the receipt records and `--verify` re-checks `v4_result`. |
| R8 | implemented | every runner log line carries `host_class` and `synthetic` through the `log` wrapper; `logs/test-syn-run_preh1.log` has 21 lines (3 runs), all `synthetic: true`, `host_class: synhelp.SynPreH1` (the old 28 unmarked lines are gone). The test asserts it. |

## Task 3: card consistency

- `power_controls`: rank block (11 ranks from 18, shift 6, narrowest component = Laplace, 115 rows) must FAIL through
  `mix_ks<=`; `mix_ks_bound` .0233. Consistent with DESIGN 3.4 and `admit_preh1`. Structurally the rank-block mix_ks is
  about 6/256 plus the witness offset (about .0254, seen on SYN), above .0233, so given power (ii) (tau <= .0233) the
  rank block must fire through `mix_ks<=` on any admitted law. Costs nothing, as DESIGN says. I did not score the real
  law (P3 territory).
- `environment`: numpy 2.5.5, scipy 1.18.1, torch 2.15.0, python 3.12.0, arm64; `draw_platform` equals the DESIGN
  platform table (py 3.12.0, numpy 2.5.5, scipy 1.18.1, arm64).
- `information_barrier`, `observation_plan` (2(b) preferred, others "calibration only"), `claims` (`NOT_ADMITTED_R2`),
  `draw.redraw` (rule `-r2-v2`, max 1), `fairness`: match DESIGN and PREREG-PLAN. `thresholds` is null, state NOT_FROZEN.
- `master`: commit `38ce16c39…`, clean, worktree and source sha as configured; `role` matches the R4/R6 plan.
- Defect and catch maps follow the H1 rules (as the first correctness review found); gates and eps_g unchanged.

## Task 4: what could make P2-P4 fail or the freeze unsound

None blocking. Items:

- **M1 (minor, docs only): stale v2-base text.** DESIGN section 5 "The v2 base" (and BUILD R6) say the live branch is
  at `fd660d325`, two commits past the base. The branch is now at `3ca4ab4d4` (a third commit, 2026-12-16T23:20:43-07:00,
  "PR #3 refix", touching `training.py` and `experiments/forge`; neither it nor the others touch the two host files:
  `git diff --stat 38ce16c39 3ca4ab4d4 -- lib/toy_models.py particlegan/init.py` is empty). PREREG-PLAN has the correct
  three-commit cherry-pick list. DESIGN is not in `bound_code`, so this does not affect P2. Fix: update DESIGN to
  "all commits of `38ce16c39..<branch tip at v2 start>`". The plan's fixed list also goes stale if the branch moves
  again; say "every commit of the range".
- **M2 (minor): the card bytes contain `python` 3.12.0 and torch/machine, but `py.txt` asks for `--python 3.12`.** If uv
  later resolves another 3.12.x, `declare_preh1` writes different bytes and P2 refuses the reviewed draft (fail-closed;
  costs a regenerate and re-review, not soundness). Optional: pin `--python 3.12.0` in `py.txt` and `pt.sh` (neither is
  bound; the card does not change).
- **M3 (minor, owner call): the P3 fresh-process control with `score=True` has never run** (BUILD deviation 5). A bug
  there makes control 10 fail and gives an irreversible NOT_ADMITTED (and burns the single re-draw path). I read the
  `FRESH` script, `preh1_law._guarded` and `preh1_host.score_preh1_table`: the keys it compares (`guard`, `law_sha256`,
  the six gate metrics) are all returned, the table is built `<f4` (256, 1), both scorer paths are the same guard. I
  found no defect. `admit_preh1.py` is bound at P2, so any fix must precede P2. A one-off dry run of
  `fresh_process_control(score=True)` before P2 would score only the declared witness (no threshold, no write) but it is
  a look at the real law, so I did not run it.
- **Open risk (not a defect): power (ii).** tau(`mix_ks`) <= .0233 had margin under 4% on the SYN laws with the real
  allocation (.0224 for SYN 9, .0215 for SYN 7); 1 of 12 SYN laws was NOT_ADMITTED on it. P3's outcome is unknown.
- **Nit N1:** BUILD R4 says `preh1_redraw.py` is "not yet bound or receipted"; the card binds it in `BOUND_CODE` (the
  receipt does not). Wording only.
- **Nit N2 (residual, disclosed):** barrier residual (orchestrator saw the formula), draw not blind (I1), numpy/scipy
  pins protect only the P0/P2 float hash; P3's derived taus depend on the P3 environment, which `py.txt` fixes by
  plan. P1-P3 should all use `py.txt`.

Files: draft `/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5/preh1/draft/api-line1d-preh1-exact.json`;
code `…/v5/run/run_preh1.py`, `…/v5/preh1/{declare,admit,receipt}_preh1.py`, `…/v5/lib/preh1_{host,law,redraw}.py`.

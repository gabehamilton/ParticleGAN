# Review (correctness lens): pre-H1 identity `api-line1d-preh1-exact`, v5 stage P, 2026-12-16

Verdict: **no blocking defect.** The law draw, gate, witness and defect logic, the H1 parity and the runner refusals
hold. Five minor/nit issues remain. Issues 1, 3 and 4 change bound files, so fix them before P2 binds those files (the
draft card then needs a new review).

## What was checked and held (re-run by this review)

| Check | Result |
|---|---|
| `tests/pt.sh -q` (not slow + slow) | 49 passed, 38 s |
| `h1tests/pt.sh -q` (H1 parity, 6 byte-copied v4 files) | 217 passed; `modules from v5: True`; `v5/confirmation exists: False`; v4-loaded modules only `lib.served_pins`, `tap` (read-only) |
| `preh1_draw.py --check` | `{"check":"ok"}` |
| Draw, independent recompute | `sha256(DOMAIN\|seed\|i)` stream for attempt 0 re-derived in plain Python: order (uniform, normal, laplace), masses 35/20/45, target sd 27/18/16, gaps 47/117 all equal `draw-result.json`. Formula, alloc 90/51/115, cells and cores equal the task text. Cores follow the rule (U pad .02, N +-4 sd, Laplace +-6 b); boundaries use floor. |
| Draft card | `declare_preh1.build_all` re-run: bytes equal the draft, sha `fe7091cf...bd87b`, `check_draw` and `check_copies` pass, thresholds null |
| Byte copies | `cmp` of `line3_law`, `tables`, `exact_eval`, `gap_v3`, `h1_host`, `served_pins`, `capacity` against v4: identical. `common.py` differs only as listed (AST test, fresh-process values test). |
| Catalog vs H1 rules | stray targets (-5.29, 3.21), bridge targets (-1.98, 0.69), edge_blur s .094 (= .1 x .94), tv masses (.30/.15/.55: big +.10, others -.05; H1 .60/.25/.15), shape_swap [0, 2], collapse_k1 and comp_ks eps 1/102 all follow H1's rules (H1: -5.0, 4.3, -.55, 1.7, .08, [1,2], collapse_k2, 1/102) |
| Host vs gap_v3 joint gate | 313 tables (witness, 12 defects, 300 random perturbations incl. NaN rows) on SYN 7: `preh1_host.joint_gate` and `gap_v3.joint_gate` disagree on 0 |
| Runner refusals | CLI with a draft card, a missing card and `--recipe auto`: refuses at import (`CheckoutError`, no step-B manifest). No out dir, no ledger, no log was created. On the real law: `build_preh1` with the draft card, and with no card, raises `PreH1RefusedError` (NOT_FROZEN; no card). |
| Synthetic admission dry run (SYN 0-11, derive + 10 controls + both power controls, no attainability) | derive admitted 12/12; controls 1-9 and power (i) all true on every admitted law; power (ii) failed on SYN 10 only (tau(mix_ks) .02476 > .0233 gives NOT_ADMITTED, as designed) |
| Synthetic attainability, declared 20000 steps, SYN 1, 2, 3, 7, 9, 11 (SYN 7 and 9 share the real allocation 90/51/115) | all admitted, attainability passed, about 7-13 s each |
| tau(mix_ks) on the 11 laws that pass (ii) | .0188-.0226; the two laws with the real allocation: .0215 (SYN 7), .0224 (SYN 9). The real law has less than 4% margin to .0233 if it resembles SYN 9, so open risk 1 is real but not a defect. |
| Isolation | no file under v3/v4/policy is newer than `draw-result.json`; both checkouts clean at 38ce16c3 and 03ab6ad1; no `__pycache__` or `.pyc` in v5; no `preh1-observations.jsonl`; no `v5/confirmation` |

Side effect of this review: re-running the suites appended to `v5/logs/test-syn-run_preh1.log` and rewrote
`v5/logs/test-h1-runner-parity.log`. Neither is bound.

## Confirmed issues

| # | Sev | Where | Issue | Fix |
|---|---|---|---|---|
| 1 | minor | `run/run_preh1.py` `run()`, `cell_provenance()`; DESIGN section 4 scorer list | The runner appends the irreversible ledger line without checking the pre-H1 freeze chain. `validate_card` re-hashes only the card's own code bindings (evaluator, guard, host, runner, witness code). `common.py`, `h1_host.py`, `gap_v3.py`, `served_pins.py`, `capacity.py` and the `preh1_draw`/`preh1_redraw` files, all in the step-B `bound_code`, are not re-hashed at run time. `preh1_host.freeze_chain` exists but only `receipt_preh1` calls it. `exact_run` re-checks `v3_source` only against its own start. A post-freeze edit to `h1_host.py` or `common.py` would still produce a VALID cell. (v4's `run_proxy` has the same gap and relies on `score_cells.freeze_chain_status`, which v5 must carry for pre-H1.) | In `run()`, before `append_ledger`, call `preh1_host.freeze_chain(manifest_dir)` and raise `PreH1RunRefused` on `ManifestError`. Add a test: edit a bound file in a tmp chain, expect a refusal and no ledger line. Also list `freeze_chain` in the DESIGN scorer conditions so the v5 scorer checks it too. |
| 2 | minor | `admit_preh1.semantic_controls`, card `power_controls.rank_block` | Power control (i) does not test `mix_ks`, the metric of the v4 miss. On SYN 0, 7, 9 and 10 the rank block fails `comp_ks` by 2-6x (.046-.127 against tau .018-.021), while its `mix_ks` is .02539 against tau .0188-.0248. The rule "fail through mix_ks or comp_ks" is always met by `comp_ks`. Only (ii), tau <= .0233, covers `mix_ks`. Control (i) would stay green even if `mix_ks` could not see the miss. | Require `"mix_ks<="` in the rank block's `failed` list as well (rank-block `mix_ks` .0254 > .0233 >= tau, so it costs nothing on admitted laws). Record which gates fired in `detail.rank_block`. |
| 3 | minor | `preh1_draw.check()`, `declare_preh1.check_draw` | `result_sha256` hashes unrounded float diagnostics (`ks`, `leak_mass`, `tail_mass`, `edge_margin_min`, `sd`; for example `ks.h1 = 0.24938936489227492`). These come from numpy `exp` and scipy `ndtr`/`ndtri`. The draw ran on arm64 with numpy 2.5.5 and scipy 1.18.1. The envs (`/tmp/v4-PY.txt`, `pt.sh`) pin only torch (`--with numpy --with scipy`). A different numpy or scipy release, CPU or SIMD path can change last digits. P0 and P2 would then report MISMATCH and refuse (fail-closed) although the law is unchanged. The law hash itself is parameters only and is robust. | Pin numpy and scipy in the declared environment and record the versions in the card. Or compare the discrete fields exactly (spec, decisions, `law_sha256`, derived catalog) and the float diagnostics to 1e-9. That needs the rule file changed, so it can only be done before P2 as a new receipted check, not by editing `preh1_draw.py`, which is receipted. Pinning is the least invasive. |
| 4 | nit | card `fairness` text in `declare_preh1.FAIRNESS` | "a mirrored, shifted H1 lies within KS .15". Measured minimum over shifts [-3, 3] step .01: **.15009** (mirror, shift -0.50); unmirrored .2482 (shift +.12). The claim is off by 1e-4. | Write "about .15 (min .1501)". This changes the card bytes (the sha `fe7091cf` changes), so do it before P2 and regenerate the draft. |
| 5 | minor | card `master.role`, `preh1_redraw.py` | (a) `master.role` says the checkout is the "execution checkout ... of every pre-H1 cell", but the v2 cell runs on the v2 commit (DESIGN section 6 plans a byte-equality check on `lib/toy_models.py` and `particlegan/init.py` at v5 step B; `run_preh1` has none). (b) The r2 re-draw reuses `preh1_draw.draw` with the same look-alike references (H1 and proxy), so it has no distinctness test against the r1 law and could return an r1-like law. | (a) Say "admission checkout; cells run on the v5 candidate checkout, bound by the step-B byte-equality check" and put that check in PREREG-PLAN. (b) Document it as a known limit in the owner decision, or add the r1 law to the r2 reference set (a new r2 rule file, since r1 is receipted). |

## Not issues, for the record

- Draw is not blind (I1) and the barrier is an attestation: accepted and disclosed in the card.
- Open risk 1 (tau(mix_ks) <= .0233): 1 of 12 synthetic laws would be NOT_ADMITTED on this alone. The P3 outcome is unknown until P3.
- P2 binds `lib/common.py` (`BOUND_CODE`), so the later v5 integration cannot edit it without breaking the chain. Every constant the integration needs must already be in it (`ID_PROXY`, `STEP_B_DIR`, `MANIFEST_SCHEMA` are present).

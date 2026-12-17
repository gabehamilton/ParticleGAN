# Pre-H1 stage P build record (`api-line1d-preh1-exact`), 2026-12-16

Built in `v5/` from `DESIGN.md` (updated in place). Not run: P2 declare, P3 admission and freeze, P4 receipt. No
candidate, preset or recipe ran on the law; nothing ran on H1. No `__pycache__` was written to v5. v3, v4 and policy:
see review fix R7 (the earlier "before and after" listing was never written; it is replaced by
`SHA-v3-v4-policy.txt`).

## Critique fixes

| # | Status | Where |
|---|---|---|
| I1 | applied | card `draw.order` and `fairness`; DESIGN 2.1. No re-draw. The seed-element decision stays open (DESIGN open decision 4). |
| I2 | applied | `lib/preh1_redraw.py` (rule `preh1-law-redraw-r2-v1`): imports `preh1_draw` unchanged, bound in the step-B manifest, at most one re-draw, `seed2 = sha256(DOMAIN, seed1, element)` with the element given after the r1 freeze, r1 kept byte for byte; card `draw.redraw`; `tests/test_preh1_redraw.py`. |
| I3 | applied | card `information_barrier`; trailers `Preh1-Freeze-Receipt: <sha>` and `Preh1-Barrier: attested` checked by `receipt_preh1.py --check-v2`; claim scope "no recorded observation"; DESIGN 2.3 and 3.6. |
| I4 | applied | card `power_controls`: (i) the rank block (11 ranks, shift 6, narrowest component) must FAIL the joint gate; (ii) tau(`mix_ks`) <= .0233. Either failure gives NOT_ADMITTED. tau/L and U/tau are reported per gate in the derivation summary. |
| I5 | applied | `tests/test_copies.py`: an AST diff of common; a v4-vs-v5 H1 scoring battery differential; the run_h1 check (no v5 `run_h1` exists, and its absence is asserted); the H1 card validates; the v3/v4 trees are untouched. Also `h1tests/` (below). |
| I6 | applied | `tests/test_preh1_host.py`: `Line3Fixture` vs `PreH1Fixture` construction parity on SYN (G, D, prior and trainer digests). |
| I7 | applied, changed | control 9 is a differential (byte-equal to the declared sampler, differs from H1's) with an H1-bound negative control. See deviation 4. |
| I8 | applied | card `fairness`; DESIGN 2.3: a mirrored, shifted H1 lies within KS .15. |
| I9 | applied | "H1-like mixed widths (1.74:1); the 3:1 stress stays with the proxy gate". |
| I10 | applied | card `observation_plan`: open decision 2(b) preferred, v2 first; the other cells "calibration only". |
| I11 | applied | claim and outcome label `NOT_ADMITTED_R2`: "NOT_ADMITTED after the permitted re-draw: v5 BLOCKED, owner decision". |

## Deviations and declined items (with reasons)

1. **Copies deferred: `proxy_law`, `proxy_host`, `tap`.** Stage P does not use them. They are copied in the v5
   integration (DESIGN 6). The h1tests harness appends v4/lib (read-only, lowest priority) so `test_h1_host` can
   still cross-check v4 `tap` against the v5 `h1_host`.
2. **No `v5/run/run_h1.py` (I5 part 3 is conditional).** A stage-P copy would create a second H1 lock path. The
   integration builds it. `test_copies.test_run_h1_scope` asserts that it is absent now, and limits a future diff to
   the lock chain and `verify_selection`.
3. **The `-r2` card, law module and P2–P4 are not built.** The re-draw is owner-gated (I2). Only the receipted draw
   step and its preconditions exist. The r2 identity needs its own build and review.
4. **Control 9 uses core fractions, not cell fractions.** H1's draws land in the pre-H1 cells at nearly the pre-H1
   masses, so a cell test has no power against an H1 fallback. Core fractions separate them (measured on SYN and as
   the H1-bound negative control).
5. **The fresh-process control scores only at P3.** `fresh_process_control(score=False)` (imports only) runs in tests,
   so no test scores the real witness. P3 runs `score=True`.
6. **H1 parity uses byte-copied v4 tests in `v5/h1tests/`.** Run in place, the v4 tests would write logs into v4 and
   import v4/lib. The copies resolve `parents[1]` to v5. Their conftest only adds a redirect: `test_h1_host` loads
   `V3/run/run_h1.py`, which is redirected to the read-only v4 file (preflight and refusal paths only). It also adds a
   session check that every module under test loaded from v5 and that `v5/confirmation` was never created.
7. **P2 refuses a differing reviewed draft.** If any bound file changes before P2, the draft must be regenerated and
   re-reviewed.
8. **`tests/pt.sh` collects `tests/` only**, so the two suites keep their own fixture checkouts.

## Review fixes (`REVIEW-correctness.md`, `REVIEW-compliance.md`), 2026-12-16

All eight findings are fixed; none is declined. The step-B card changed, so the draft was regenerated (below) and
needs a re-review before P2.

| # | Sev. | Status | Fix |
|---|---|---|---|
| R1 | minor | fixed | `run_preh1.run` calls `preh1_host.freeze_chain(manifest_dir)` last, immediately before the ledger line, and raises `PreH1RunRefused` on `ManifestError`. It also refuses a card whose step-C sha is not the chain's. The ledger line and the cell record the step-B sha. `cell_provenance` re-runs `freeze_chain` (`preh1_dir`) and requires the cell's step-C and step-B shas to be the chain's, else INVALID. DESIGN 4 lists both. Tests: a post-freeze edit to a step-B bound copy of `h1_host.py` in a tmp chain refuses with no ledger line, log or output dir; `cell_provenance` is INVALID for a broken chain or a wrong step-B sha. |
| R2 | minor | fixed | `admit_preh1`: power (i) passes only if `mix_ks<=` is in the rank block's failed gates (`RANK_BLOCK_GATE`); `detail.rank_block` records `required_gate` and `fired` per gate. Card `power_controls.rank_block.pass_rule` and DESIGN 3.4 say so. Test: a mix_ks-blind scorer (reports the witness's mix_ks for the rank-block table) still fails it through comp_ks but gives NOT_ADMITTED. |
| R3 | minor | fixed (pinning) | `v5/py.txt` (the v4 command with `numpy==2.5.5`, `scipy==1.18.1`) for P0–P4, and `tests/pt.sh` pinned alike. The card records `environment` (python, numpy, scipy, torch, machine, and the draw platform); `declare_preh1.environment` refuses a numpy or scipy that differs from the draw platform, so P2 fails closed with a named cause before any MISMATCH. `preh1_draw.py` is unchanged (`aac8648f…`). Python and machine are recorded, not enforced; `h1tests/pt.sh` stays v4's environment (it hashes no draw diagnostics). Test: the pins in both files equal the draw platform, and each differing version is refused. |
| R4 | minor | fixed | `master.role`: "admission checkout (P3 attainability); pre-H1 cells run on the v5 candidate checkout, bound by the v5 step-B byte-equality check (…)". The check is code, not only text: `receipt_preh1.check_v2_delta` requires `lib/toy_models.py` and `particlegan/init.py` byte-equal between base and head (`HOST_BYTE_EQUAL`, shared with `declare_preh1`); PREREG-PLAN and DESIGN 5 note 4 item 0. r2: `lib/preh1_redraw.py` (bound in the card's BOUND_CODE; not covered by the receipt) is now rule `preh1-law-redraw-r2-v2`; it adds the r1 law (read from the r1 draw result, sha re-checked) and its mirror to `preh1_draw.references()`, so `distinct` (KS >= .20, no twin) rejects an r1-like r2 law. `preh1_draw.py` is untouched; the rule file is edited in place, with a new id, instead of adding a second file. Test: with a SYN stand-in r1, the SYN spec passes the r1 references and fails `distinct` once r1 is added (KS 0). |
| R5 | nit | fixed | Card `fairness` and DESIGN 2.3: "within KS about .15 (min .1501, mirror shifted by -0.50, over shifts in [-3, 3] at step .01)". Re-measured: .150086 at mirror, shift -0.50. |
| R6 | major | fixed (option a) | PREREG-PLAN ("Placement v2", Base) and DESIGN 5 note 4: v2 branches from 38ce16c39; every commit of `38ce16c39..<branch tip at v2 start>` (at the re-review: `912cbf71b` 22:25, `fd660d325` 22:56 and `3ca4ab4d4` 23:20 -07:00, all pre-freeze and after the r1 draw) is cherry-picked after the trailer commit as a new commit. None touches the two host files (`git diff --stat`). Enforced: the receipt records `build_commit` (from the step-C build block; it refuses a chain without one), and `--check-v2` fails unless `--base` resolves to it. Tests: wrong base; no build commit. |
| R7 | minor | fixed | `placement/preh1/SHA-v3-v4-policy.txt` (sha `ba9ace5f…`): sha256 of all 2191 files under v3, v4 and policy, taken after these fixes, plus `placement/RESULT-v4.md` (`b7c90346…`); `v4/selection/records.json` is `2dfb2eba…`. It is a current listing, not a before/after pair. The v4 step-B/C and v3 manifests still verify (`test_copies`). The receipt now also binds `RESULT-v4.md` (`v4_result`), and `--verify` re-checks it. |
| R8 | minor | fixed | Every runner log line (`cell_start`, `exact_run`'s `start`, checks and `end`, `cell_done`) carries `host_class` and `synthetic` (true for any test fixture class) through a wrapper around the log. The pre-fix `v5/logs/test-syn-run_preh1.log` (28 unmarked lines) was deleted; the rerun wrote 7 lines, all `synthetic: true`, `host_class: synhelp.SynPreH1`. The test asserts the markers. |

## Verification

| Check | Result | Log (`v5/logs/`) |
|---|---|---|
| `lib/preh1_draw.py --check` (pinned `py.txt`), after the review fixes | `{"check":"ok"}` | `preh1-draw-check.log` |
| v5 tests, not slow, after the review fixes | 54 passed (48 + 6 new) | `pytest-v5-notslow.log` |
| v5 tests, slow (declared 20000-step attainability on SYN 0), after the review fixes | 1 passed | `pytest-v5-slow.log` |
| H1 parity: v4 H1-path suite (6 files, byte copies) on the v5 modules, after the review fixes | 217 passed, exit 0; `h1-parity: modules from v5: True`; `v5/confirmation exists: False` | `pytest-h1-parity-all.log` |
| step-B card draft, after the review fixes | `v5/preh1/draft/api-line1d-preh1-exact.json`, sha `23186a9ab00044b14bb04aa384fda83ec188b1f896232d573de6c50ba9c4ac16`, reproduced twice; replaces the reviewed `fe7091cf…`, so it needs a re-review | `preh1-declare-draft.log` |
| real observation ledger `v5/logs/preh1-observations.jsonl` | absent | - |

Superseded logs from the first build: `pytest-v5-all.log` (49 passed) and `pytest-h1-parity-{notslow,slow}.log`
(211 + 6 slow passed).

## Re-review (`REVIEW-rereview.md`), 2026-12-17

PASS_WITH_MINOR. Draft `23186a9a…` reproduced byte for byte; R1–R8 confirmed. Actions before P2:
- M1: the v2 base note (DESIGN 5, R6 above) now covers every commit past the base (three at the re-review).
- M2: `py.txt` and `tests/pt.sh` pin `--python 3.12.0`, the draw platform recorded in the card (neither file is bound).
- M3: the P3 fresh-process control with `score=True` was run once before P2 to exercise the code path. Only `passed`
  and `error` were read; the witness metrics were not printed. See `v5/logs/preh1-fresh-control-precheck.log`.
- N1: the R4 wording above is corrected.

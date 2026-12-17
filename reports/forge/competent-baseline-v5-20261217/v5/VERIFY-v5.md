# VERIFY-v5: independent check of the v5 harness (2026-12-17)

Verdict: PASS_WITH_MINOR. No real cell, step A/B/C or H1 was run. Nothing was written except this file (test runs left no residue).

| Check | Result |
|---|---|
| stage-P tests (`tests/pt.sh -m "not slow" -q`) | 54 passed, 1 deselected |
| H1 parity (`h1tests/pt.sh -q`) | 217 passed |
| v5 itests (`itests/pt.sh -q`) | 112 passed, 3 skipped (the 3 `frozen`, until step C) |
| `lib/preh1_draw.py --check` | ok |
| `declare_preh1 --check` | `{"check": "ok", "mismatches": []}` |
| `receipt_preh1 --verify` | `{"verify": "ok", "failures": []}` |
| `receipt_preh1 --check-v2` (C4 -> C5) | `{"check_v2": "ok", "failures": []}` |
| observation ledger / `declarations/step-B` / `manifest.json` / `confirmation` / `runs` / `policy-calibrated-v5.json` | all absent |
| v3, v4, policy vs `placement/preh1/SHA-v3-v4-policy.txt` | 0 mismatches; same file list (plus `placement/RESULT-v4.md`, also OK) |
| wt-candidate-v5 | detached, HEAD db0d8cd53, clean (also after the tests); wt-candidate-v4 clean |
| `py-v5.txt` | equals `py.txt` with wt-candidate-v4 -> v5; imports `particlegan` from wt-candidate-v5 (torch 2.15.0, numpy 2.5.5, scipy 1.18.1) |
| RUN-v5.md referenced scripts | all 10 exist; 7 CLI scripts answer `--help` (rc 0) |
| labels fix | `score_cells` carries candidate labels into records and `selected_labels`; board refuses dropped labels (`test_board_refuses_dropped_labels`, `test_labels_text_renders_every_key`); `make_declarations` builds v2 labels from `SUMMARY.json` `selected_hold_labels` (hold 0.1, base + 16/update, r2, selection_contaminated, tuning), matching it exactly |
| relative-path fix | `test_board_renders_labels_columns_and_relative_paths`, `test_board_refuses_absolute_paths`, `test_relativize_and_absolute_paths` |
| checkout selection | runtime from the frozen policy `checkouts.candidate` (`common.configure_from_policy`), refusing a mismatch with the step-B build block; `py-v5.txt` pins v5; stage P stays on v4 |

## Issues

- minor: the zsh blocks of RUN-v5.md parse (`zsh -n`) except the step 8 placeholder `<selected>`, which zsh reads as a redirect. Substitute the name by hand (documented as a placeholder).
- nit: `run/run_h1.py --help` still says "policy v4" in its description. H1 does not run in this build.
- nit: `h1tests/pt.sh` runs against `wt-master-0181`, not wt-candidate-v5. It is a parity suite against the v4 runner source, so this is by design.

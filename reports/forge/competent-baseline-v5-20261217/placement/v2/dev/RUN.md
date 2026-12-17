# placement-v2 dev round: exact commands (DESIGN 6.1-6.6; every cell is DIAGNOSTIC)

Pre-registration: `ARMS.json` 7cfd5e41b6094c1a540c479d524dc9c514f0b549d32d07722ceca9b4d9c75706,
`PREDICTIONS.json` 3af28ee8193a7118381e3dc59b1d918e2c506d955174f578494019ee6b4e01ed (`PREREG.sha256` = `SHA256SUMS`).
Never edit either file. Every launcher refuses to run if they do not match.

Rules:
- One run per cell, seed 0, full budget.
- Each cell is a single-threaded subprocess. Its stdout and stderr go to `logs/private/<cell>.log`, which only the
  orchestrator reads.
- A cell that exits ERROR may be retried once with `--retry` and identical inputs. Never re-run a numerical outcome.
- Exit code 2 or 3 is INVALID harness. Exit code 4 is BLOCKED: recipe validation refused the arm's override (checked
  once before the run; DESIGN 6.3). TIMEOUT, ERROR, BLOCKED and INVALID are not FAIL.
- Every cell must run on its expected commit (`SUMMARY.json` `checkout`; K0 `commit_ok`, K1 `h_checkout_commit`).
  Phase 0 runs on ARMS `checkout.commit` (3a0742f38) or a K1 sole-fix commit listed in `INVALID-RUNS.json`
  (`fix_commit`). Phase 1 and R1 share one commit: the latest fix commit, else 3a0742f38. CF runs on the commit in
  `CF-RECEIPT.json`. Any other commit, or a dirty tree, is INVALID.
- K0 reads INVALID as soon as any finished item fails, even while others are pending (`K0.json` `failed`,
  `incomplete`). Only a missing cell, or an ERROR with its one retry left, counts as incomplete.

## Setup (every shell)
```zsh
CK=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-placement-v2
DEV=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/placement/v2/dev
PYC=$(sed "s#PYTHONPATH=[^ ]*#PYTHONPATH=$CK#; s#--with-editable [^ ]*#--with-editable $CK#" /tmp/v4-PY.txt)
cd $DEV && shasum -a 256 -c PREREG.sha256 && git -C $CK status --porcelain | wc -l   # OK, OK, 0
```

## Phase 0: C0 and K, then K0 (6 cells; run_in_background; about 5 min)
```zsh
cd $DEV
for t in ring8 g1d; do for a in C0 K; do ${=PYC} run/dev_cell_v2.py --task $t --arm $a & done; done
for a in C0 K; do ${=PYC} run/dev_proxy_cell.py --task proxy --arm $a & done
wait
${=PYC} run/score_dev.py score          # writes scores/K0.json; Phase 1 runs only if its status is PASS
```

## Phase 1: all remaining arms in one batch (8 cells, 8 concurrent; run_in_background; about 5 min)
Phase 1 needs `scores/K0.json` status PASS and gate F OPEN. The launchers check both.
```zsh
cd $DEV
for t in ring8 g1d; do for a in V2P V2G; do ${=PYC} run/dev_cell_v2.py --task $t --arm $a & done; done
for a in V2P V2G BA DW; do ${=PYC} run/dev_proxy_cell.py --task proxy --arm $a & done
wait
```

## Scoring and controls (after Phase 1, and again after any conditional cell)
```zsh
cd $DEV
${=PYC} run/score_dev.py controls-v4    # K2 on the stored v4 tables -> scores/K2-v4.json (already run; re-run is idempotent)
${=PYC} run/score_dev.py score          # scores/cells/*.json, K0.json, SUMMARY.json, SUMMARY.md
```
`SUMMARY.json` holds the following:
- K0, K1 and K2, including the Phase-1 controls: DW, the V2P rigid shift, the transplant and the permutations.
- BA validity.
- The PREDICTIONS outcomes.
- The M2 failure kinds, the M3 label and the interpretation labels. A BA cell that fails base-lr validity is shown as
  BLOCKED and gives no failure kinds.
- The checkout block: each cell's commit and any mismatch.
- The 6.6 selection, `selection_notes` (absent K2 controls, BA BLOCKED) and, when a hold value is selected,
  `selected_hold_labels` (the 6.6 label block, also in `SUMMARY.md`).
- K2 lists an absent control (its cell missing or not scorable) with `ok: null` under `K2.absent`. It does not
  block the selection; the note does.

## Conditional cells
These run only when `score` reports the trigger.
- **R1.** Triggered when `SUMMARY.json` `K1.R1_triggered_by` is non-empty; K1 then reports `PENDING_R1`.
  ```zsh
  cd $DEV && ${=PYC} run/dev_cell_v2.py --task ring8 --arm R1 && ${=PYC} run/score_dev.py score
  ```
- **CF.** Triggered when the selection is `hold 0.10`.
  1. Make one commit in `$CK`, on top of the Phase-1 commit. It sets the preset `t4_nash_v3_placement_v2` to
     `placement_lr_hold=0.10` and updates only the pins that encode 0.22:
     - `tests/test_placement_v2.py` `V2_DELTA`;
     - `tests/fixtures/placement/flag_on_v2.json`, regenerated with `tests/placement_support.py on_v2`;
     - `docs/api.md`, the preset row and the v2 delta section.

     The declared delta becomes `{name, placement_lr_hold: 0.1, placement_radial_centred: true}`. Run the placement
     suite and `forge compile --check` before committing. ARMS `checkout.commit` is not edited: the CF receipt
     binds the CF cells to the new commit.
  2. Record the commit (the tree must be clean):
     ```zsh
     cd $DEV && ${=PYC} run/score_dev.py cf-receipt   # CF-RECEIPT.json; must print "ok": true
     ```
     The receipt records the commit, its parent (must be the Phase-1 commit), the changed files and the
     `to_dict()` delta (must equal the declared delta).
  3. Run:
     ```zsh
     cd $DEV
     for t in ring8 g1d; do ${=PYC} run/dev_cell_v2.py --task $t --arm CF & done
     ${=PYC} run/dev_proxy_cell.py --task proxy --arm CF &
     wait
     ${=PYC} run/score_dev.py score     # K1: CF check hashes and telemetry must equal V2G
     ```

## ERROR retry (once, identical inputs; archives the failed attempt to archive/)
```zsh
cd $DEV && ${=PYC} run/dev_proxy_cell.py --task proxy --arm <ARM> --retry     # or run/dev_cell_v2.py --task <T>
```

## Watching
```zsh
tail -f $DEV/logs/*.log
```
Each cell writes one JSON line every 10 updates, one per update from 1050 (g1d: from 875), and `cell_start`/`cell_done` events. Each launcher also prints one JSON line when it finishes.

Never `tail` `logs/private/`: it is for the orchestrator only.

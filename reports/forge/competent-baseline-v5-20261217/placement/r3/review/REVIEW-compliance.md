# r3 dev round: compliance review (AGENTS.md evidence rules + owner decision 2026-12-17)

Reviewed: preset/docs/tests at `847a3b9db` (worktree `wt-placement-r3`), `placement/r3/dev/{ARMS.json,PREDICTIONS.json,RUN.md,PREREG.sha256,run/*.py}`, smoke outputs. Read-only; nothing run except `tests/test_placement_r3.py` (16 passed, tree still clean). Barrier paths not opened.

## Verdict
The preset and the declared arm are compliant. The harness is sound on the core rules (one arm, exact recipe, seed 0, FAIL separate from INVALID/ERROR/BLOCKED/TIMEOUT, write guard, logs outside git). Two operability gaps (F1, F2) and one barrier-hygiene gap (F3) should be fixed in `run/` and re-frozen before any real cell is launched. The rest are labels/pins.

## Passes
- Preset (`recipes.py:3868-3875`): parent + `{lr_floor .01, network_lr_floor .01}` only; comment/docs state "not a placement revision", no hold, no centring, BA provenance, selection-contaminated, no qualification. Test `delta == {name, lr_floor, network_lr_floor}` and floors-1.0 == parent bit-for-bit are the right semantic controls. Prior lr annealing is declared in docs/ARMS (AGENTS: prior update policy changes must be declared).
- One declared arm R3 (no overrides); DW is a declared damage control (`eligible: false`, must FAIL, any pass = INVALID). R3 on pre-H1 refuses overrides ("host executes the named recipe exactly"). Override path validates through public `get_recipe` and checks `overrides_observed == requested` from the trainer's own recipe.
- Observed (not requested) recipe: telemetry header stores `recipe.to_dict()` + sha; K0/K1 compare the observed dict to references (delta sets exact).
- No seed search: launchers have no seed flag; ARMS `seed: 0`, cells record `seed 0`; one run per cell, retry only for ERROR, once.
- Outcome taxonomy: ERROR/INVALID/BLOCKED/TIMEOUT/INCOMPLETE never scored as FAIL; control mismatch = INVALID; scorer crash = INVALID/ERROR.
- Bound files: children install an audit-hook write guard over v3/v4/v5/policy/placement-v2/checkout (+torch.save); parents write only under `<root>`; roots restricted to `dev/` or `dev/smoke/*`; v5 ledger (4 lines, sha d5771982...) checked before/after by launcher, child, scorer; pre-H1 goes to a separate dev ledger. PREREG covers ARMS, PREDICTIONS and all 9 `run/*.py` (verified `shasum -c` OK; unlisted run files refused).
- Logs: one public JSONL per cell, 1 line/10 updates and every update from 1050/875, `cell_start`..`cell_done`; `tail -f logs/<cell>.log` works. `<root>` is outside any git repo (checked: not a repo), checkout is clean-checked and write-guarded.
- Labels: `selection_contaminated` per task in ARMS/PREDICTIONS/DIAGNOSTIC/SUMMARY; `DEV:<sha>` commit labels; `diagnostic` + `never_selection_input`; synthetic flag on smoke.
- Runtimes are short (v2 dev: 31-280 s per cell), so the 1800/3600 s timeouts are ample.

## Findings

### F1 (major) INVALID and TIMEOUT cells cannot be rerun with the documented procedure
RUN.md/ARMS say an INVALID cell is fixed in `run/`, re-frozen, logged in `INVALID-RUNS.json`, "rerun only that cell". `devlib.launch` refuses any existing non-empty cell dir unless `--retry` and previous status == ERROR attempt 1. K0/K1 INVALID (scorer-side, cell status COMPLETE) and TIMEOUT therefore have no sanctioned path; nothing creates `INVALID-RUNS.json`. A manual `mv` by the orchestrator would be an undeclared step.
Fix: either document the exact manual step (move `cells/<cell>` to `archive/<cell>__invalid-<n>`, never delete; append the INVALID-RUNS.json entry) or add a pre-freeze `--rerun-invalid` that does it and records the entry. Decide whether TIMEOUT is retryable like ERROR (it carries no numerical outcome).

### F2 (major) pre-H1 `--retry` always ends INVALID; early pre-H1 ERRORs are mislabelled INVALID
`_ledger_lines_for` counts dev-ledger lines whose `out` equals the cell's out path. On retry the attempt-1 `run_start` line (same path) is still there, so `dl0 == 1` (`dl0 != 0` -> INVALID) and `dl1 == 2`; `cell_provenance` may also object to two lines. Separately, an ERROR before the ledger append (imports, checkout) gives `dl1 == 0 != 1` -> status INVALID instead of ERROR, which then cannot be retried (F1). The smoke never exercises a pre-H1 retry or early crash.
Fix in `run/`: expected lines = `dl0 + 1` when the child reached the ledger, tolerate 0 for status ERROR/TIMEOUT before `run`, tag ledger entries with `attempt`, and add a smoke case (inject an early failure, then `--retry`).

### F3 (major, barrier hygiene) private logs can carry source lines; guard does not cover the H1 files
- `sys.tracebacklimit = 0` removes traceback source, but Python warnings print the offending source line to stderr (seen in this review's pytest output: `warnings.warn(`). A warning raised inside `line3_law.py`/`tables.py`/`h1_host.py` (the pre-H1 and proxy hosts import them at run time: `preh1_host` imports `line3_law`, children import `h1_host`) would land in `logs/private/<cell>.log`, which RUN.md calls "for the orchestrator only" - the orchestrator is bound by the same barrier.
- The in-process read barrier lists only `v6` and `placement/preh2`; the H1 card/law files are executed, not guarded. Execution is a necessary part of the allowed pre-H1/proxy runs, but this should be stated.
Fix: set `PYTHONWARNINGS=ignore` (or `-W ignore`) in the child env in `launch`/`run_score_child`; reword RUN.md: "never open `logs/private/*` or `*.events.log`; H1 modules are imported for execution only"; poll public logs only (already the documented commands).

### F4 (minor) executed code not pinned: `placement/understand/dev-proto/dev_cell.py`, `dev_score.py`
`vec_child` runs `dev-proto/dev_cell.py` (ring8/g1d) but it is in neither PREREG nor `child-modules.json` (only the child's own sha is recorded). K1 prefix equality to v2-dev C0 catches drift only through check 700/584. Fix: record its sha256 in `child-modules.json` and in ARMS (`checked at launch`), as `preh1_child` already does for the v5 modules. Also numpy/scipy are unpinned in the runtime recipe (`/tmp/v4-PY.txt`, outside the freeze); ARMS pins only torch 2.15.0. Record versions in K0 (they are in the header) and copy `v4-PY.txt` into `dev/` before freezing.

### F5 (minor) tuning-budget and optimizer-budget labels are missing
AGENTS requires unequal tuning budgets and selection tasks to stay visible. ARMS/PREDICTIONS label contaminated tasks, but not: (a) BA was chosen on the proxy among at least 6 v2-dev arms (C0, K, V2P, V2G, BA, DW; CF at the CF step) and r3 is that selected arm; (b) r3 keeps the update budget (1200/1000) and cadence but changes the lr schedule (smaller integrated lr after update 720/600), so its gates are not comparable to qualified `t4_nash_v3`-family evidence (constant base lr) and cannot fill matched cells. Add both to ARMS `labels` and `SUMMARY.md` interpretation text.

### F6 (minor) arm labelling
- `eligible: true` on R3 sits beside `never_selection_input: true`; define it in ARMS (e.g. "eligible to be run", not "eligible to be selected") or rename.
- DW cells are recorded under recipe name `t4_nash_v3_placement_r3` while the resolved recipe differs (`placement_sliced_step 0.0`). The DIAGNOSTIC records the override and resolved sha, but a downstream reader of `cell.json` sees the r3 name. Add `control_only: true` / name suffix in DIAGNOSTIC and SUMMARY.

### F7 (minor) untested scoring branches and implicit controls
Smoke cells are INCOMPLETE, so the full-budget paths (`overall` PASS/FAIL, `stop_r3`, `evaluate_predictions`, `labels`, DW FAIL rule, offsets) run only on archived-cell replays or not at all. Add a guard test with synthetic score records through `score()` logic. Seed 0 is not an explicit K0/K1 item (only implied by hash equality); add `seed == 0` to `common_items`.

### F8 (minor) no path for runtime-drift mismatch
K0 demands bit equality with BA (run at checkout `3a0742f`, possibly another environment) and the only sanctioned fix is editing `run/`, which cannot repair numerical drift. State in PREDICTIONS/RUN.md that an irreducible R3 != BA mismatch is reported as INVALID (harness/runtime), the round stops, and no tolerance is introduced.

### Notes (no action needed for the round)
- Preh1 child replaces `run_preh1.run`'s guards (real ledger, frozen-candidate set) with a dev ledger and arm recipe; the 6 declared differences are listed in `preh1_child.py` and stay within "observed selection task, run allowed". Fine.
- "r3" next to "placement revision r2" invites confusion; docs disambiguate. If the preset is merged toward develop it needs a technique-inventory entry (not part of this round).
- `PX` is near-deterministic (K0 forces equality with BA); prediction is declared as such.

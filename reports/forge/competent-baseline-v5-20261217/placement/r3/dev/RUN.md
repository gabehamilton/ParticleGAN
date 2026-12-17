# placement-r3 dev round: how to run (DIAGNOSTIC, never a selection input)

One arm, R3 = `t4_nash_v3_placement_r3` (no overrides, role candidate), seed 0, on checkout `work/wt-placement-r3` at
`53e0c1b9da5be9492a6ffcd196ba928df1b8837c` (847a3b9db plus a docs-only wording fix). Four selection tasks: proxy, ring8,
g1d and pre-H1 (`api-line1d-preh1-exact`, "selection task observed at the v5 readout 2026-12-17"). DW is the
damaged-target control (proxy only, role control, `control_only: true`). The arms, references, exact controls, roles
and interpretation limits are in `ARMS.json`. Predictions and the stop rule are in `PREDICTIONS.json`. Both files,
every `run/*.py`, the runtime recipe `v4-PY.txt` and the executed `placement/understand/dev-proto/dev_cell.py` are
frozen in `PREREG.sha256`.

## Stop rule and outcomes

- One arm, one run per cell, seed 0.
- Any gating dev FAIL (proxy, ring8, g1d or pre-H1) on a cell whose own and global K0 controls pass stops r3 and is
  published as a numerical FAIL, even if another cell has no numerical outcome.
- No floor retune, no hold, no seed search.
- A first ERROR or TIMEOUT may be retried once with identical inputs (`--retry`, below).
- A final TIMEOUT, BLOCKED or ERROR (after its retry) is reported under its own status. It is never FAIL and never
  INVALID.
- An INVALID harness is never a FAIL. It is fixed only in `run/`, then:
  1. re-freeze only the `run/` lines of `PREREG.sha256`;
  2. rerun only that cell with `--rerun-invalid "<what changed in run/>"`. The launcher logs the run and the fix in
     `INVALID-RUNS.json` (below).
- A global control failure (prereg, scorer replay or scoring child) needs a `run/` fix and a rescore only.
- **Runtime drift.** An exact-control mismatch that no `run/` fix can repair is reported as INVALID (runtime), for
  example R3 != BA bit for bit from numerical or runtime drift. The round stops there. No tolerance is introduced and
  nothing is rerun to chase it.

## Setup (zsh)

```zsh
DEV=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/placement/r3/dev
CK=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-placement-r3
PYC=$(sed "s#PYTHONPATH=[^ ]*#PYTHONPATH=$CK#; s#--with-editable [^ ]*#--with-editable $CK#" $DEV/v4-PY.txt)
cd $DEV && mkdir -p logs
shasum -a 256 -c PREREG.sha256                                # every line OK
git -C $CK rev-parse HEAD; git -C $CK status --porcelain       # 53e0c1b9da5be9492a6ffcd196ba928df1b8837c, empty
```

Each launcher refuses to run in any of these cases:

- `PREREG.sha256` does not match;
- the checkout is dirty or not at the declared commit;
- the v5 ledger `v5/logs/preh1-observations.jsonl` is not at 4 lines and sha256 `d5771982…`;
- the cell already exists (except `--retry` and `--rerun-invalid`, below);
- a step-2 cell is launched while `scores/K0.json` is not PASS, has the wrong `synthetic` flag, or carries a different
  `arms_sha256` than the current `ARMS.json`.

Run every launcher below with the Bash tool's `run_in_background: true`. Cells in the same step may run in parallel.

## Information barrier

- Nobody opens `logs/private/*` or `*.events.log`. This includes the orchestrator.
- The proxy and pre-H1 hosts import the H1 modules for execution only. Never read them.
- Children run with `PYTHONWARNINGS=ignore`, `devlib.quiet_warnings()` and `tracebacklimit 0`, so a warning or
  traceback never prints a source line.
- Poll only the public `logs/<cell>.log`, the `launch-*.out` files and the `score-*.out` files.

## Step 1: proxy R3 and the DW control

```zsh
${=PYC} run/dev_proxy_cell.py --task proxy --arm R3 > logs/launch-proxy__R3.out 2>&1
${=PYC} run/dev_proxy_cell.py --task proxy --arm DW > logs/launch-proxy__DW.out 2>&1
```

Poll:

```zsh
tail -n 3 logs/proxy__R3.log logs/proxy__DW.log
```

There is one public line per 10 updates, every update from 1050, then `cell_done`. To watch live, use `tail -f logs/proxy__R3.log`.

Score:

```zsh
${=PYC} run/score_dev.py score > logs/score-step1.out 2>&1; cat logs/score-step1.out
```

`scores/K0.json` must show status PASS before step 2. K0 checks the following:

- scorer replay of the archived cells;
- R3 equals v2-dev BA on 25 hashes and 1200 telemetry records;
- R3 equals C0 through check 700 and update 721, and first differs at 750 and 722;
- base-lr validity;
- seed 0 and the declared torch and thread count (`runtime`: numpy and scipy are recorded next to BA's, not gated);
- DW FAILs with no passing check.

## Step 2: ring8, g1d and pre-H1 R3 (refused unless K0 PASS)

```zsh
${=PYC} run/dev_cell.py --task ring8 --arm R3 > logs/launch-ring8__R3.out 2>&1
${=PYC} run/dev_cell.py --task g1d --arm R3 > logs/launch-g1d__R3.out 2>&1
${=PYC} run/dev_preh1_cell.py --task preh1 --arm R3 > logs/launch-preh1__R3.out 2>&1
```

The pre-H1 cell appends one line, tagged with its attempt, to `logs/preh1-dev-observations.jsonl`. It never writes to
the v5 ledger.

Poll:

```zsh
tail -n 3 logs/ring8__R3.log logs/g1d__R3.log logs/preh1__R3.log
```

Score:

```zsh
${=PYC} run/score_dev.py score > logs/score-step2.out 2>&1; cat logs/score-step2.out; cat scores/SUMMARY.md
```

The scorer writes these outputs:

- `scores/SUMMARY.{json,md}`: the overall verdict, `stop_r3`, predictions, labels, the non-numeric outcomes and the
  interpretation limits (tuning and optimizer budget);
- `scores/K1.json`: prefix controls, recipe deltas, base lr, rows, seed, runtime, checkout and the dev ledger;
- `scores/cells/*.json`.

## ERROR or TIMEOUT retry (once, identical inputs)

Use this only when the cell's `DIAGNOSTIC.json` status is ERROR or TIMEOUT and `retries_used` is 0. The launcher
checks that the recipe, overrides, steps, label and PREREG lines are identical. It then moves the first attempt to
`archive/<cell>__attempt1-<status>`. A pre-H1 retry appends its own ledger line, tagged `attempt: 2`.

```zsh
${=PYC} run/dev_cell.py --task ring8 --arm R3 --retry > logs/launch-ring8__R3.retry.out 2>&1
```

## INVALID rerun (after a run/ fix)

1. Fix `run/` only.
2. Re-freeze only the `run/` lines of `PREREG.sha256`.
3. Rerun:

   ```zsh
   ${=PYC} run/dev_cell.py --task ring8 --arm R3 --rerun-invalid "<what changed in run/>" > logs/launch-ring8__R3.rerun.out 2>&1
   ```

The launcher accepts the rerun only in these cases:

- the cell is INVALID: either its launcher status, or a failed K0/K1 control computed on that exact `DIAGNOSTIC.json`;
- `PREREG.sha256` changed in `run/` lines only, with ARMS and PREDICTIONS unchanged.

It then moves the cell to `archive/<cell>__attempt<n>-<status>`, never deleting it, and appends an entry to
`INVALID-RUNS.json`. The entry holds the previous status, stage and exit, the source of the INVALID, the fix text and the
PREREG lines before and after.

## Checks after the round

```zsh
wc -l < $DEV/../../../v5/logs/preh1-observations.jsonl          # 4
shasum -a 256 $DEV/../../../v5/logs/preh1-observations.jsonl    # d577198214e38bb15a1b0f94808db67b27927e34496568fd4ab586ec4e67600b
```

## Smoke (synthetic: true, 100-update prefixes, under smoke/ only)

```zsh
${=PYC} smoke/guard_tests.py           # refusals, guards, warnings, offline BA/C0 replay, synthetic scoring -> smoke/guard/guard-tests.json
mkdir -p smoke/s4 && zsh smoke/pipeline.zsh s4 > smoke/s4/pipeline.log 2>&1
grep -v '"step"' smoke/s4/pipeline.log
```

The pipeline runs step 1, score and step 2 with the same launchers and `--label smoke --steps 100 --root smoke/<run>`.
It then runs the pre-H1 fault and `--retry` case: `--inject-fault` before and after the dev-ledger append, smoke only.
Finally it scores again and runs `smoke/retry_check.py`.

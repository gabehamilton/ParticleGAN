# FREEZE-PLAN: policy v4 (run by the main session after review)

None of these steps has been run. Run them in order. Every step refuses to overwrite a frozen file. A refusal or an
unexpected outcome stops the plan; report it, and do not tune anything to get past it (AGENTS.md).

Each step writes a log you can tail:
- `v4/logs/admission.log`;
- `v4/logs/selection-queue.log`;
- `v4/logs/selection-attempts.jsonl`;
- `v4/logs/selection/*.log`;
- `v4/logs/score_cells.log`;
- `v4/logs/board_v4.log`;
- `v4/logs/h1-confirmation.log`.

## 0. Preconditions and environment

1. The O/v4 tests pass:
   ```
   cd $O/v4 && tests/pt.sh -m "not slow" -q
   ```
2. Track 1 has delivered the capability-branch commit `$C` (40-hex). That commit has:
   - the 38 master presets unchanged and `t4_nash_v3_placement`;
   - all its tests passing.
3. Pin the commit in a dedicated detached worktree that is never edited. W/wt-placement keeps moving, and the policy
   binds one commit and a clean tree.

```
O=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
W=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work
C=<40-hex capability commit>
git -C $W/wt-placement worktree add --detach $W/wt-candidate-v4 $C
CHECKOUT=$W/wt-candidate-v4
test -z "$(git -C $CHECKOUT status --porcelain)" && git -C $CHECKOUT rev-parse HEAD   # == $C
PY="env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT uv run --quiet --no-project --python 3.12 \
  --with-editable $CHECKOUT --with torch==2.15.0 --with numpy --with scipy --with matplotlib>=3.8,<4 --with Pillow>=13.0.0,<14 python -B"
cd $O/v4
```

`--with-editable` gives `particlegan` its package metadata (version), as in v3. Without it, step 1 stops with
`PackageNotFoundError` before writing anything (observed 2026-12-16).

The policy does not exist before step 1, so every runner refuses with "no declared execution checkout". That refusal is
the intended guard.

## 1. Step B: declarations (no training, no thresholds)

```
$PY declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C
$PY declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C --check   # {"check": "ok"}
```

This writes:
- `declarations/<4 v3 card ids>.json`: byte copies, checked against the pinned v3 step-C manifest;
- `declarations/step-B/`:
  - `api-line1d-proxy-exact.json` (NOT_FROZEN);
  - `candidates.json` (39);
  - `carried.json` (114);
  - `anchors.json` (6);
  - `manifest.json` and `.sha256`;
- `O/policy/policy-calibrated-v4.json` and `.sha256`.

It stops on any of these:
- the checkout does not verify;
- any of the 38 presets is not unchanged;
- `t4_nash_v3_placement` is missing;
- the proxy host differs from the H1 card host block.

After this step, `lib/`, `run/`, `controls/`, `admission/`, `selection/`, SPEC-B.md, FREEZE-PLAN.md and the owner
documents are bound. Do not edit them. Admission refuses a changed file; after step C the selection queue,
the scorer (selection INVALID) and the H1 gate refuse one too (`common.freeze_chain`).

## 2. Step C: proxy admission and the frozen manifest (no candidate runs)

```
$PY admission/run_admission.py          # tail -f logs/admission.log ; about a minute (20000-step capacity fit)
```

This runs on the declared proxy law:
1. builds the witness and the 9 defects;
2. scores them through `proxy_law.score_table`;
3. derives the thresholds with `gap_v3.derive_exact`;
4. runs the semantic controls;
5. runs the attainability fit.

It writes:
- `admission/api-line1d-proxy-exact-{derivation.json,references.npz,references.json}` and
  `proxy-attainability-fitted.npy`;
- the frozen `declarations/api-line1d-proxy-exact.json`;
- `declarations/manifest.json` and `.sha256` (step C), binding the 5 cards and the admission artifacts.

Exit code:
- 0: the proxy is admitted;
- 1: NOT_ADMITTED. **Stop.** The selection would be BLOCKED ("no admitted gating proxy"). Report the derivation and
  the failures. Do not tune the law or the thresholds.

## 3. Selection queue: anchors first

```
$PY selection/run_selection.py --phase anchors --workers 4      # 6 jobs; tail -f logs/selection-queue.log
$PY -c "import sys; sys.path.insert(0, 'lib'); import score_cells as S; r = S.verify_anchors(); \
print(r['status'], r['reason'])"
```

If the anchors are INVALID, **stop**. The candidate checkout does not reproduce master 0.18.1 on t4_nash_v3, minimal
or unified_v20. Carried cells cannot be used, and the selection is INVALID.

## 4. Selection queue: proxy and new-candidate cells

```
$PY selection/run_selection.py --phase cells --workers 4        # 39 proxy + 3 new cells; ~10-15 min
```

- Exit 2 means at least one NO_CELL. The failed attempt is under `runs/_failed/<id>/<recipe>/attempt-<k>` and in
  `logs/selection-attempts.jsonl`. Rerun the same command once: finished cells are skipped and the retry starts in a
  fresh directory.
- If a cell still has no cell.json, report it (it stays NOT_RUN or ERROR). Never copy or rename a failed attempt.

## 5. Score

```
$PY lib/score_cells.py          # -> selection/records.json ; prints selection status, selected, selection_digest
```

Possible outcomes:
- SELECTED: one competent candidate. Go to step 7.
- NO_COMPETENT: no candidate passes all three gating identities.
- UNDETERMINED: a frozen candidate has a gating cell not COMPLETE.
- BLOCKED: a gating card is not admitted, or the candidate set is unbound.
- INVALID: an unbound card or manifest, a broken freeze chain (any v4 code, step-B file or step-B manifest changed
  after the freeze), INVALID anchors, or a PARTIAL_INVALID carried set. Report the
  `records.integrity`, `anchors` and `carried` blocks.

## 6. Board (the one current page)

```
$PY lib/board_v4.py --records selection/records.json --md $O/leaderboard.md --json $O/leaderboard.json \
    --supersede-dir $O/superseded
```

The current v3 page (`leaderboard_competent_native_baseline_v3`) is copied byte for byte to
`$O/superseded/leaderboard-v3.{md,json}` before it is replaced.

## 7. H1 (only if step 5 printed SELECTED; run once)

```
$PY run/run_h1.py --recipe <selected> --out runs/api-line3-shapes-exact/<selected>   # tail -f logs/h1-confirmation.log
$PY lib/score_cells.py && (re-run step 6)
```

`run_h1` refuses with exit 3, before any lock, in these cases:
- the records do not verify (gap 5);
- a v4 or v3 H1 lock exists;
- the card is unbound.

If it refuses, report the reason. Do not edit the records.

On PASS, the wording is exactly: "competent native baseline at seed 0, confirmed once on H1; screen-level evidence,
calibration provisional, optimizer budget unequal".

## 8. After

1. Report the leaderboard, explanations and recommendations from `leaderboard.md`, not from images.
2. Keep bulk logs, runs and npz files out of Git.
3. Commit only compact reports, records.json, manifests and receipts.
4. Remove `$W/wt-candidate-v4` only after the evidence is archived. The policy names its path.

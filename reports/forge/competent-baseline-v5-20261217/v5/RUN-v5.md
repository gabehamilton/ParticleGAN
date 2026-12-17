# RUN-v5: operator sheet for policy v5 (exact commands, in order)

This sheet follows FREEZE-PLAN-v5.md (the authority for refusals and outcomes) and SPEC-v5.md. Nothing here has been
run yet.

Ground rules:
- Run from `$O/v5` in zsh.
- Any command that can take more than 4 minutes runs in the background (`run_in_background`): steps 1, 2 (frozen
  tests), 3, 4 and 5. Poll with `tail -n 20 <log>`; never paste a foreground `tail -f`.
- On a refusal or an unexpected output: stop and report it. Do not tune anything and do not rerun with a different seed.

```zsh
O=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
W=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work
C4=38ce16c398dbad0b1f88e8718cdf923e853f45ae
C5=db0d8cd532ef845076cd5a343724a823ad703f6a
CHECKOUT=$W/wt-candidate-v5
PYC=$(cat $O/v5/py.txt)      # stage-P checks only
PYV=$(cat $O/v5/py-v5.txt)   # everything v5
cd $O/v5
```

Use `${=PYV}` (zsh word splitting). Do not use `eval "$PYV"`: the unquoted `<4` in the prefix becomes a redirect.

## Logs (one JSON line per event; poll with `tail -n 20`)

| Log | Contents |
|---|---|
| `logs/declarations.log` | steps B and C |
| `logs/selection-queue.log` | job start and finish, `gate_start`/`gate_ok` |
| `logs/selection-attempts.jsonl` | every attempt, with the resolved `out` |
| `logs/selection/<kind>__<id>__<recipe>.log` | each runner |
| `logs/preh1-observations.jsonl` | pre-H1 ledger (single-shot identity) |
| `logs/score_cells.log` | scorer |
| `logs/board_v5.log` | board |

## 0. Preconditions (read only)

```zsh
git -C $CHECKOUT rev-parse HEAD; git -C $CHECKOUT status --porcelain          # $C5, then nothing
git -C $W/wt-candidate-v4 status --porcelain                                   # nothing
diff <(sed 's#/wt-candidate-v4#/wt-candidate-v5#g' py.txt) py-v5.txt && echo prefix-ok      # prefix-ok
${=PYV} -c 'import torch,numpy,scipy,particlegan;print(torch.__version__,numpy.__version__,scipy.__version__,particlegan.__file__)'
#   2.15.0 2.5.5 1.18.1 $W/wt-candidate-v5/particlegan/__init__.py
${=PYC} lib/preh1_draw.py --check                                              # {"check":"ok"}
${=PYC} preh1/declare_preh1.py --checkout $W/wt-candidate-v4 --commit $C4 --check   # {"check": "ok", "mismatches": []}
${=PYC} preh1/receipt_preh1.py --verify                                        # {"verify": "ok", "failures": []}
${=PYC} preh1/receipt_preh1.py --check-v2 --repo $W/wt-placement-v2 --base $C4 --head $C5   # {"check_v2":"ok","failures":[]}
test ! -e logs/preh1-observations.jsonl && test ! -e declarations/step-B && test ! -e declarations/manifest.json \
  && test ! -e $O/policy/policy-calibrated-v5.json && test ! -e confirmation && echo pre-freeze-ok   # pre-freeze-ok
tests/pt.sh -m "not slow" -q 2>&1 | tee logs/v5-step0-stageP.log | tail -1     # 54 passed, 1 deselected
h1tests/pt.sh -q 2>&1 | tee logs/v5-step0-h1parity.log | tail -1               # 217 passed (~65 s)
itests/pt.sh -q 2>&1 | tee logs/v5-step0-itests.log | tail -1                  # 112 passed, 3 skipped (~90 s)
(cd $O && shasum -a 256 -c <(grep -v '^#' placement/preh1/SHA-v3-v4-policy.txt) | grep -vc ': OK$')   # 0
```

## 1. Step B: declarations (no training)

Re-review `declarations/make_declarations.py` first (it changed after the correctness review, finding C1).

```zsh
${=PYV} declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C5 \
  --v2-repo $W/wt-placement-v2 --v2-base $C4            # background, ~3-4 min; poll: tail -n 20 logs/declarations.log
#   {"step":"B","candidates":40,"carried":156,"anchors":9,"preh1_cells":[v2, parent, t4_nash_v3, unified_v20],
#    "check_v2":"ok","rederivation":"equal","policy_sha256":…,"manifest_sha256":…}
${=PYV} declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C5 \
  --v2-repo $W/wt-placement-v2 --v2-base $C4 --check    # background, ~3-4 min: {"check":"ok","step":"B","mismatches":[]}
```

## 2. Step C: freeze

```zsh
${=PYV} declarations/make_declarations.py --step-c          # {"step":"C","cards":6,"manifest_sha256":…,"frozen_utc":…}
${=PYV} declarations/make_declarations.py --step-c --check  # {"check":"ok","step":"C","freeze_chain":"VALID","preh1_chain":"VALID",…,"ledger_lines":0}
${=PYC} preh1/declare_preh1.py --checkout $W/wt-candidate-v4 --commit $C4 --check   # {"check": "ok", ...}
${=PYV} preh1/receipt_preh1.py --verify                     # {"verify": "ok", "failures": []}
itests/pt.sh -m frozen -q 2>&1 | tee logs/v5-stepC-itests-frozen.log | tail -1   # background (~7 min): 3 passed
```

Wait for the frozen tests to finish (`3 passed`) before step 3.

Step C refuses in these cases. Each one is a breach: report it.
- `bound_code` changed since step B.
- An owner document (SPEC/FREEZE-PLAN/BUILD/RUN-v5, the OWNER-DECISIONS files, DESIGN, RESULT-v4, RESULT-dev,
  SUMMARY.json) changed since step B.
- The ledger is not empty. (`--step-c --check` skips only this test, so it can be repeated after the runs.)

## 3. Anchors first (background)

```zsh
${=PYV} selection/run_selection.py --phase anchors --workers 4    # ~5 min; exit 0; 9 x COMPLETE (rc=0)
tail -n 20 logs/selection-queue.log                                # poll
```

## 4. Pre-H1: v2 alone (background)

The phase first runs a gate: anchors VALID and carried 156 VALID, which takes about 7 minutes. Then it runs the v2 cell (about 40 s).

```zsh
${=PYV} selection/run_selection.py --phase preh1-v2 --workers 1
grep -E '"gate_(start|ok)"' logs/selection-queue.log | tail -2  # gate_ok with anchors 9, carried 156
wc -l < logs/preh1-observations.jsonl                           # 1
head -1 logs/preh1-observations.jsonl | grep -c '"t4_nash_v3_placement_v2"'   # 1
```

- Exit 3 at the gate means the identity stays unobserved. Report it and stop.
- The runner's printed verdict is information only. No phase reads it.

## 5. Pre-H1 references, then the v2 cells (background)

```zsh
${=PYV} selection/run_selection.py --phase preh1-refs --workers 3   # gate ~7 min, then ~1 min
wc -l < logs/preh1-observations.jsonl                               # 4
${=PYV} selection/run_selection.py --phase cells --workers 4        # anchors gate ~1 min, then ~5 min; R8H may be PREREQ_FAIL (rc=0)
```

- `cells` refuses (exit 3) until v2's pre-H1 `cell.json` exists and the anchors verify.
- Exit 2 (NO_CELL): rerun the same phase once. The attempt is moved to `runs/_failed/...` and logged in `logs/selection-attempts.jsonl`.
- A third start of a pre-H1 recipe is refused (exit 3, "the one retry is used"): report it.
- Never copy, rename or delete a failed attempt; it is evidence.

## 6. Score

```zsh
${=PYV} lib/score_cells.py        # writes selection/records.json; poll: tail -n 20 logs/score_cells.log
#   {"selection":"<SELECTED|NO_COMPETENT|UNDETERMINED|BLOCKED|INVALID>","selected":…,"selection_digest":…,
#    "anchors":"VALID","carried":"VALID (156)","preh1":"VALID","integrity":0,"cells":…}
```

## 7. Board and report

```zsh
shasum -a 256 $O/leaderboard.md $O/leaderboard.json | tee logs/v4-page.sha256
${=PYV} lib/board_v5.py --records selection/records.json --md $O/leaderboard.md --json $O/leaderboard.json \
  --supersede-dir $O/superseded                                      # tail -n 5 logs/board_v5.log
(cd $O/superseded && shasum -a 256 leaderboard-v4.md leaderboard-v4.json)   # equal to logs/v4-page.sha256
grep -nE '(^|[^A-Za-z0-9_.~-])(/Users/|/home/|/private/|/tmp/)' $O/leaderboard.md $O/leaderboard.json \
  selection/records.json; echo "abs-paths exit $?"                   # exit 1 (none)
grep -c 'Execution:' $O/leaderboard.md                               # 1 (card blocks 38ce16c39; executed db0d8cd53; engage steps)
(cd $O && shasum -a 256 -c <(grep -v '^#' placement/preh1/SHA-v3-v4-policy.txt) | grep -vc ': OK$')   # 0
${=PYV} declarations/make_declarations.py --step-c --check         # {"check":"ok",…,"ledger_lines": <ledger line count>}
${=PYV} preh1/receipt_preh1.py --verify                            # {"verify": "ok", "failures": []}
tail -n 1 logs/board_v5.log                                        # md_sha256, json_sha256 (cite in RESULT-v5)
```

Then:
- Run the verification workflow (one verifier per finding).
- Write `placement/RESULT-v5.md`, using O-relative links only. It contains the leaderboard, plus explanations and
  recommendations taken from the board (AGENTS.md). It also cites:
  - the board `md_sha256` and `json_sha256` (the board is unbound);
  - that `logs/test-*.log` are synthetic test logs (`synthetic: true`);
  - the anchors-first order and the 9 anchors.

## 8. H1: only if step 6 printed SELECTED and step 7 verified; run once, in a separately approved session

```zsh
${=PYV} run/run_h1.py --recipe <selected> --out runs/api-line3-shapes-exact/<selected>   # poll: tail -n 20 logs/h1-confirmation.log
```

Exit 3 means a refusal (a lock exists, the card is unbound, or the selection does not verify). Report the reason.

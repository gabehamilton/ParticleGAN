# FREEZE-PLAN-v5: policy v5 (run by the main session after the build and its review)

None of these steps has been run. Run them in order. The design is in `SPEC-v5.md`; the build is in `BUILD-v5.md`;
`RUN-v5.md` is the operator sheet. Amended at build for critique I1-I11 (marked **[A]**) and for the 2026-12-17
reviews (marked **[R]**; BUILD-v5.md "Review fixes"). **[R] (review C1)** `make_declarations.py` changed after the
correctness review: re-review it before step B.

- Every step refuses to overwrite a frozen file.
- A refusal or an unexpected output stops the plan. Report it, and do not tune anything to get past it (AGENTS.md).
- Seed 0 only. No seed search. No tau changes.
- Never edit or commit in `wt-candidate-v5` or in any git repo. v5 lives outside git.

**Long steps.** Step B (and its `--check`), the queue phases and the frozen tests take minutes. Run them with
`run_in_background` and poll with `tail -n 20 <log>` (never a foreground `tail -f`). No single foreground call may
block for more than 4 minutes.

**Logs.** Each log has one JSON line per event:

| Log | Written by |
|---|---|
| `logs/declarations.log` | steps B and C |
| `logs/selection-queue.log` | job start and finish |
| `logs/selection-attempts.jsonl` | every attempt (NO_CELL and leftovers moved aside, with the resolved `out`) |
| `logs/selection/<kind>__<identity>__<recipe>.log` | each runner |
| `logs/preh1-observations.jsonl` | the pre-H1 ledger |
| `logs/score_cells.log` | the scorer |
| `logs/board_v5.log` | the board |
| `logs/h1-confirmation.log` | H1 |

Test output is tee'd to `logs/v5-*.log`.

```zsh
O=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
W=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work
C4=38ce16c398dbad0b1f88e8718cdf923e853f45ae      # pre-H1 admission and v4 checkout (wt-candidate-v4)
C5=db0d8cd532ef845076cd5a343724a823ad703f6a      # v5 execution checkout (wt-candidate-v5, detached, read only)
CHECKOUT=$W/wt-candidate-v5
PYC=$(cat $O/v5/py.txt)        # wt-candidate-v4: stage-P integrity checks only
PYV=$(cat $O/v5/py-v5.txt)     # wt-candidate-v5: every v5 declaration, run, score, board and H1
cd $O/v5
```

## 0. Preconditions (read only; before step B)

| Check | Command | Expect |
|---|---|---|
| checkout | `git -C $CHECKOUT rev-parse HEAD; git -C $CHECKOUT status --porcelain --untracked-files=normal` | `$C5`, then nothing |
| prefix | `diff <(sed 's#/wt-candidate-v4#/wt-candidate-v5#g' py.txt) py-v5.txt && echo prefix-ok` | `prefix-ok` |
| draw | `${=PYC} lib/preh1_draw.py --check` | `{"check":"ok"}` |
| pre-H1 card | `${=PYC} preh1/declare_preh1.py --checkout $W/wt-candidate-v4 --commit $C4 --check` | `{"check":"ok", ...}` |
| receipt | `${=PYC} preh1/receipt_preh1.py --verify` | `{"verify":"ok","failures":[]}` |
| v2 precedence | `${=PYC} preh1/receipt_preh1.py --check-v2 --repo $W/wt-placement-v2 --base $C4 --head $C5` | `{"check_v2":"ok","failures":[]}` |
| v5 prefix **[A] I10** | `${=PYV} -c 'import torch,numpy,scipy,particlegan;print(torch.__version__,numpy.__version__,scipy.__version__,particlegan.__file__)'` | `2.15.0 2.5.5 1.18.1 $W/wt-candidate-v5/particlegan/__init__.py` |
| untouched **[A] defect c** | `test ! -e logs/preh1-observations.jsonl && test ! -e declarations/step-B && test ! -e declarations/manifest.json && test ! -e $O/policy/policy-calibrated-v5.json && test ! -e confirmation && echo pre-freeze-ok` | `pre-freeze-ok` (`declarations/` holds `make_declarations.py`) |
| stage-P tests | `tests/pt.sh -m "not slow" -q 2>&1 \| tee logs/v5-step0-stageP.log \| tail -1` | `54 passed, 1 deselected` |
| H1 parity | `h1tests/pt.sh -q 2>&1 \| tee logs/v5-step0-h1parity.log \| tail -3` (about 80 s) | all passed (217); the test now loads `v5/run/run_h1.py`; `v5/confirmation exists: False` |
| v5 tests | `itests/pt.sh -q 2>&1 \| tee logs/v5-step0-itests.log \| tail -1` (about 90 s) | `112 passed, 3 skipped` (the `frozen` tests) |
| worktrees | `git -C $CHECKOUT status --porcelain; git -C $W/wt-candidate-v4 status --porcelain` | nothing |
| v3/v4/policy bytes **[R]** | `(cd $O && shasum -a 256 -c <(grep -v '^#' placement/preh1/SHA-v3-v4-policy.txt) \| grep -vc ': OK$')` | `0` (all 2192 entries OK; grep exits 1) |

The stage-P suite is a pre-queue gate only. `test_run_preh1` asserts that the ledger does not exist, so after the
first pre-H1 observation it fails by design. Do not "fix" it. The post-freeze checks are `itests -m frozen`.

## 1. Step B: declarations (no training, no thresholds)

```zsh
${=PYV} declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C5 \
  --v2-repo $W/wt-placement-v2 --v2-base $C4            # background [R]: about 3-4 min (check_v2 alone ~140 s)
tail -n 20 logs/declarations.log                         # poll
${=PYV} declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C5 \
  --v2-repo $W/wt-placement-v2 --v2-base $C4 --check    # background, same duration: {"check":"ok","step":"B"}
```

**Expected output:**

```
{"step":"B","candidates":40,"carried":156,"anchors":9,
 "preh1_cells":["t4_nash_v3_placement_v2","t4_nash_v3_placement","t4_nash_v3","unified_v20"],
 "check_v2":"ok","rederivation":"equal","policy_sha256":…,"manifest_sha256":…}
```

**Writes:**
- `declarations/<5 v4 card ids>.json` (byte copies);
- `declarations/step-B/{candidates,carried,anchors,preh1}.json` and `manifest.{json,sha256}`;
- `$O/policy/policy-calibrated-v5.json` and `.sha256`.

**It refuses, writing nothing, on any of these:**
- the checkout does not verify;
- `py-v5.txt` differs;
- the pre-H1 chain, the receipt or `check_v2` fails;
- the ledger exists;
- the re-derivation differs;
- the v4 chain is broken;
- a v4 preset changed, or the added keys are not at their defaults;
- the v2 dict is not the parent plus exactly `{placement_lr_hold: 0.1, placement_radial_centred: true}`;
- the registry delta is not exactly the one new slot;
- a card copy differs from the v4 step-C entry;
- **[A]** the C4→C5 source delta leaves `ALLOWED_DELTA`, or a PRE expected recipe differs from its host resolution
  (**[R] C1**: the real `preh1_host.build_preh1(construction_only=True)` recipe, with the case resources);
- **[R] C3** an owner document is missing;
- **[A] I6** anything imported `preh1_host`/`h1_host`/`run_preh1` before `candidate_block` ("cannot be replaced").

From here on, `lib/`, `run/`, `controls/`, `selection/`, `declarations/`, `preh1/`, `py-v5.txt`, SPEC-v5.md,
FREEZE-PLAN-v5.md, BUILD-v5.md, RUN-v5.md and the owner documents are bound. Do not edit them. **[R] C3:** the owner
documents are re-hashed by step C, step B `--check` and `--step-c --check`; an edit refuses. **[A] I4:**
`lib/board_v5.py` is the one unbound code file (records-only renderer); `itests/` is verification only.

## 2. Step C: freeze (binds the 6 cards and the code; no derivation)

```zsh
${=PYV} declarations/make_declarations.py --step-c            # {"step":"C","cards":6,"manifest_sha256":…,"frozen_utc":…}
${=PYV} declarations/make_declarations.py --step-c --check    # {"check":"ok","step":"C","freeze_chain":"VALID","preh1_chain":"VALID"}
${=PYC} preh1/declare_preh1.py --checkout $W/wt-candidate-v4 --commit $C4 --check   # still {"check":"ok", ...}
${=PYV} preh1/receipt_preh1.py --verify                       # still {"verify":"ok","failures":[]}
itests/pt.sh -m frozen -q 2>&1 | tee logs/v5-stepC-itests-frozen.log | tail -1   # background (~7 min): 3 passed
```

**[R]** Wait for the frozen tests to finish (`3 passed`) before step 3.

The frozen tests (3; **[A]** the list as built) check:
- step-C `bound_code` equal to step B's, without the board; the policy commit $C5;
- carried 156 with the split 114/39/3; anchors 9 with the first 6 equal to v4's; the candidate set of 40;
- the full carried re-score: 156 equal to their v4 records (about 7 min);
- **[R] C3** the real `preflight` of each phase calls the order gate and the anchors(/carried) gate;
- the session snapshot: v3/v4/policy/superseded/preh1 unchanged, `v5/confirmation` absent, worktrees clean.

**[A] I5:** step C also refuses if any bound code file changed since step B (`bound_code` must equal step B's).
**[R] C3:** it refuses if an owner document changed since step B. Step C refuses if the ledger is non-empty.
**[R] C4:** `--step-c --check` skips only the ledger test, so it can be repeated after the runs (step 7); it
prints `ledger_lines`. That would mean `run_preh1` was started between B and C, which is a
breach: report it. Any failure here stops the plan. The selection would be INVALID.

## 3. Queue: anchors first **[A] I1** (background; poll)

```zsh
${=PYV} selection/run_selection.py --phase anchors --workers 4   # 9 jobs; about 5 min (placement R8A ~270 s)
tail -n 20 logs/selection-queue.log                               # poll
```

- **Preflight** (every phase; refuses before any job, exit 3):
  - the bound v5 policy at $C5, verified by this process;
  - the import root, the distribution and `particlegan.__file__` in wt-candidate-v5;
  - the v5 and pre-H1 chains; the receipt verifies;
  - the cards, the frozen set, carried, anchors and preh1 bound.
- **Expect** exit 0, 9 × `COMPLETE (rc=0)`. There is no `--phase all`.

## 4. Queue, plan (b): the v2 pre-H1 cell, alone

```zsh
${=PYV} selection/run_selection.py --phase preh1-v2 --workers 1   # gate ~7 min, then ~40 s; background
tail -n 20 logs/selection-queue.log logs/selection/preh1__api-line1d-preh1-exact__t4_nash_v3_placement_v2.log  # poll
wc -l < logs/preh1-observations.jsonl              # 1
head -1 logs/preh1-observations.jsonl | grep -c '"t4_nash_v3_placement_v2"'   # 1
```

- **Gate [A] I1:** before queueing, `verify_anchors` must be VALID and the 156 carried cells must re-score VALID
  (`gate_start`/`gate_ok` in `logs/selection-queue.log`). A refusal (exit 3) means the pre-H1 identity stays unobserved:
  report it, do not continue.
- The phase also refuses if the ledger already holds a line for another recipe, or (**[R] C6**) if v2 has no
  `cell.json` and was already started twice (the one retry is used).
- **Expect** `finish … COMPLETE (rc=0)`. **[A] I9:** the runner prints its verdict; it is not a control input. No later
  phase depends on it.

## 5. Queue: the 3 pre-H1 references, then the v2 cells (background; poll)

```zsh
${=PYV} selection/run_selection.py --phase preh1-refs --workers 3     # gate ~7 min, then 3 jobs ~1 min
wc -l < logs/preh1-observations.jsonl                                 # 4
${=PYV} selection/run_selection.py --phase cells --workers 4          # 4 v2 jobs (R8A, G1D, R8H, PX); about 5 min
```

- `preh1-refs` runs the same gate and refuses until v2's pre-H1 `cell.json` exists. **[R] C5:** `cells` refuses until
  v2's pre-H1 `cell.json` exists and the anchors verify (anchors only; about 1 min).
- **Expect:** exit 0. Every job ends `COMPLETE (rc=0)`; R8H may end `PREREQ_FAIL (rc=0)`.
- **Exit 2 (NO_CELL).** The attempt is under `runs/_failed/<id>/<recipe>/attempt-<k>` and in
  `logs/selection-attempts.jsonl` with its resolved `out`. Rerun the same phase once; finished cells are skipped. A
  pre-H1 NO_CELL retry is a disclosed second ledger line that the scorer reconciles with the attempt record.
  **[R] C6:** a third start of a pre-H1 recipe is refused in code (exit 3). Moved-aside attempts and their
  `logs/selection/preh1__…` logs are evidence: keep them.
- If a cell still has no `cell.json`, report it. Never copy or rename a failed attempt.

## 6. Score

```zsh
${=PYV} lib/score_cells.py        # writes selection/records.json; poll: tail -n 20 logs/score_cells.log
```

**Expected output:**

```
{"selection":"<SELECTED|NO_COMPETENT|UNDETERMINED|BLOCKED|INVALID>","selected":…,"selection_digest":…,
 "anchors":"VALID","carried":"VALID (156)","preh1":"VALID","integrity":0}
```

If the result is INVALID, report the `records.integrity`, `anchors`, `carried`, `freeze_chain` and `preh1` blocks.

## 7. Board (the one current page) and report

```zsh
shasum -a 256 $O/leaderboard.md $O/leaderboard.json | tee logs/v4-page.sha256      # the current v4 page
${=PYV} lib/board_v5.py --records selection/records.json --md $O/leaderboard.md --json $O/leaderboard.json \
  --supersede-dir $O/superseded                                                     # tail -n 5 logs/board_v5.log
(cd $O/superseded && shasum -a 256 leaderboard-v4.md leaderboard-v4.json)          # same hashes as logs/v4-page.sha256
grep -nE '(^|[^A-Za-z0-9_.~-])(/Users/|/home/|/private/|/tmp/)' $O/leaderboard.md $O/leaderboard.json selection/records.json; echo "abs-paths exit $?"   # exit 1 (none)
(cd $O && shasum -a 256 -c <(grep -v '^#' placement/preh1/SHA-v3-v4-policy.txt) | grep -vc ': OK$')                 # [R] 0
${=PYV} declarations/make_declarations.py --step-c --check                                                          # [R] C4: {"check":"ok",…,"ledger_lines": <the ledger's line count>}
```

0. **[A] I3:** the page's Execution line names the card master blocks (38ce16c39), the executed commit and v2's
   engage step per identity; `superseded/leaderboard-v3.*` is the precedent for the v4 copy (I11).
1. Run the verification workflow: recompute from the tables, execution fidelity, policy and both chains, pre-H1
   provenance and ledger, labels and relative paths. Use one verifier per finding.
2. Write `placement/RESULT-v5.md` in the RESULT-v4 shape: the leaderboard, explanations and recommendations taken from
   the board, with O-relative links only. Do not use images. **[R]** Also cite:
   - the board output shas (`md_sha256`, `json_sha256` from the last `logs/board_v5.log` line): `board_v5.py` is
     unbound (I4, review C8), so these shas make the published page tamper-evident;
   - that `logs/test-*.log` lines are synthetic test plumbing (`synthetic: true`), not observations (review C11);
   - that anchors ran before the v2 pre-H1 cell and that there are 9 anchors, not 8 (review C10; SPEC §6-7).

## 8. H1 (only if step 6 printed SELECTED and step 7 verified; run once; not part of this build)

```zsh
${=PYV} run/run_h1.py --recipe <selected> --out runs/api-line3-shapes-exact/<selected>   # poll: tail -n 20 logs/h1-confirmation.log
${=PYV} lib/score_cells.py && (re-run step 7's board command)
```

`run_h1` exits 3 before any lock when:
- a v5, v4 or v3 lock exists;
- the card is unbound;
- the records do not verify. This covers the chains, the receipt, anchors, carried, digest, rank_v5 reproduction, a
  fresh re-score, and labels equal to `candidates.json`.

Report the reason; do not edit the records.

On PASS, the wording is exactly: "competent native baseline at seed 0, confirmed once on H1; screen-level evidence,
calibration provisional, optimizer budget unequal", followed by the selected candidate's labels.

## 9. After each outcome

| Outcome | Next |
|---|---|
| SELECTED | Steps 7 and 8. Report H1 PASS or FAIL faithfully. No retune. |
| NO_COMPETENT | Publish the board and RESULT-v5. No hold retune (K3), no tau change, no seed search. H1 stays untouched. The pre-H1 identity is spent: a v6 needs a fresh pre-registered identity. |
| UNDETERMINED | Retry a NO_CELL phase once. Otherwise report; owner decision. No H1. |
| BLOCKED | Report the gating card or candidate-set reason; owner decision. |
| INVALID | Report the blocks. Nothing is rerun to repair it. Any fix is a new policy version with a new evidence identity. |

Then:
- Keep `runs/`, `logs/` and the npz files out of git.
- Compact artifacts (records, manifests, policy, receipt, board, RESULT-v5) go to fork PR #2 only with owner approval.
- Remove `$W/wt-candidate-v5` only after the evidence is archived. The policy names its path.

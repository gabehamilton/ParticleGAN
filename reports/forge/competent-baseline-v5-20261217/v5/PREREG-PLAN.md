# Pre-H1 pre-registration: commands for the main session

Identity `api-line1d-preh1-exact`. Design: `placement/preh1/DESIGN.md`; build record: `placement/preh1/BUILD.md`.
Run these steps in order, after review, before any placement-v2 run. Stop at the first failure. Do not edit any bound
file between steps: P2 binds them by sha. Never run a candidate, preset or recipe on this law before v5 step B. Never
run anything on H1.

```zsh
O=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
CHECKOUT=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-candidate-v4
PYC=$(cat $O/v5/py.txt); cd $O/v5    # the v4 command with numpy==2.5.5 and scipy==1.18.1 pinned (the draw platform)
git -C $CHECKOUT status --short; git -C $CHECKOUT rev-parse HEAD    # must be clean at 38ce16c398dbad0b1f88e8718cdf923e853f45ae
```

| Step | Command | Expect | Writes |
|---|---|---|---|
| P0 draw check | `${=PYC} lib/preh1_draw.py --check` | `{"check":"ok"}` | nothing |
| P1 tests | `tests/pt.sh -m "not slow" -q` | 54 passed | `logs/` only |
| | `tests/pt.sh -m slow -q` | 1 passed | `logs/` only |
| | `h1tests/pt.sh -q` (H1 parity, about 80 s) | 217 passed; `h1-parity: modules from v5: True`; `v5/confirmation exists: False` | `logs/test-h1-runner-parity.log` |
| P2 draft check | `${=PYC} preh1/declare_preh1.py --draft --checkout $CHECKOUT --commit 38ce16c398dbad0b1f88e8718cdf923e853f45ae` | sha `23186a9ab00044b14bb04aa384fda83ec188b1f896232d573de6c50ba9c4ac16` (the draft after the review fixes; it needs a re-review); if it differs, re-review before P2 | `preh1/draft/` |
| P2 declare | `${=PYC} preh1/declare_preh1.py --checkout $CHECKOUT --commit 38ce16c398dbad0b1f88e8718cdf923e853f45ae` | JSON with `card_sha256`, `manifest_sha256` | `preh1/step-B/{api-line1d-preh1-exact.json, manifest.json, manifest.sha256}` |
| | `${=PYC} preh1/declare_preh1.py --checkout $CHECKOUT --commit 38ce16c398dbad0b1f88e8718cdf923e853f45ae --check` | `{"check":"ok", ...}` | nothing |
| P3 admit and freeze | `${=PYC} preh1/admit_preh1.py` (`tail -f logs/preh1-admission.log`; under 2 min) | exit 0 = ADMITTED. Exit 1 = NOT_ADMITTED: stop and report (below) | `preh1/admission/*`, frozen `preh1/api-line1d-preh1-exact.json`, `preh1/manifest.{json,sha256}` |
| P4 receipt | `${=PYC} preh1/receipt_preh1.py --candidate-repo $CHECKOUT` | JSON with the receipt sha256 | `preh1/FREEZE-RECEIPT.{json,sha256}` |
| | `${=PYC} preh1/receipt_preh1.py --verify` | `{"verify":"ok", ...}` | nothing |

After P3, report from `logs/preh1-admission.log`: the admission verdict, the failures, and tau, tau/L and U/tau per
gate. Two power controls are checked: the rank block must FAIL the joint gate, and tau(`mix_ks`) must be <= .0233.

## Placement v2 (after P4)

- **Base.** Branch the v2 delta from `38ce16c398dbad0b1f88e8718cdf923e853f45ae`, not from
  `gabehamilton/placement-target-table` (now at `3ca4ab4d4`). Its three commits past the base, `912cbf71b`,
  `fd660d325` and `3ca4ab4d4` (the PR #3 fixes), predate the freeze, so as delta commits they would fail `--check-v2`.
  Re-commit them after the receipt: make the trailer commit first, then `git cherry-pick 912cbf71b fd660d325
  3ca4ab4d4` (new objects, new committer dates). None of the three touches `lib/toy_models.py` or
  `particlegan/init.py` (`git diff --stat 38ce16c39 3ca4ab4d4`, checked 2026-12-16).
- **Barrier residual (disclosed).** The main session that orchestrates v2 read the drawn law's formula in the stage-P
  build summary before the freeze. v2 builders and reviewers are not given it. v2's design inputs are limited to the
  v4 failure record (ring8, g1d and the v4 proxy). The `Preh1-Barrier: attested` trailer covers the builders, not the
  orchestrator.
- **Cells run on the v2 checkout.** The pre-H1 admission ran on 38ce16c39. `--check-v2` binds the cells' host to it:
  `lib/toy_models.py` and `particlegan/init.py` must be byte-equal between the base and the v2 head.
- Do not hand v2 builders `lib/preh1_*`, `preh1/draw/*`, the card, the law formula or DESIGN section 2.3.
- The first commit of the v2 delta carries both trailers:
  ```
  Preh1-Freeze-Receipt: <sha256 printed by P4>
  Preh1-Barrier: attested
  ```
- At v5 step B, run
  `${=PYC} preh1/receipt_preh1.py --check-v2 --repo <v2 repo> --base 38ce16c398dbad0b1f88e8718cdf923e853f45ae --head <v2 commit>`.
  Expect `{"check_v2":"ok", ...}`. Any failure makes v5 INVALID. It checks that the base is the receipt's
  `build_commit`, the host byte-equality above, the trailers, and that no delta commit was reachable at the freeze or
  committed before `frozen_utc`.
- Observations go only through `run/run_preh1.py --card preh1/api-line1d-preh1-exact.json --recipe NAME --out DIR`
  (`tail -f logs/run_preh1__NAME.log`). It refuses every recipe until the v5 step-B frozen candidate set exists.
  Run v2's cell first (open decision 2(b)).

## If P3 is NOT_ADMITTED

Do not tune the rule, the law or the thresholds. The v5 selection is BLOCKED until the owner decides. The only
pre-declared remedy, if the owner allows it, is one receipted re-draw. It requires the owner decision file and an
element supplied after `frozen_utc`:

```zsh
${=PYC} lib/preh1_redraw.py --decision <owner decision file> --decision-sha256 <its sha256> \
  --element <post-freeze element> --element-utc <YYYY-MM-DDTHH:MM:SSZ>    # tail -f logs/preh1-redraw.log
${=PYC} lib/preh1_redraw.py --check
```

This writes `preh1-r2/draw/` (identity `api-line1d-preh1-exact-r2`) and keeps the r1 files byte for byte. The r2 law
module, card and P2–P4 are a new build that needs review. A second NOT_ADMITTED is `NOT_ADMITTED_R2`: v5 BLOCKED,
owner decision.

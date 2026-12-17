# r3 dev RESULT-dev.md: independent post-run verification, 2026-12-17

Workflow `wf_7a6148ed-edc` ran 3 verifiers at high effort: numbers, explanation and faithfulness. None of them read
O/v6 or O/placement/preh2. The full returns are in the session's workflow journal.

## Confirmed

- **Header and leaderboard:**
  - commit 53e0c1b9d, ARMS 545f4660…, PREDICTIONS ad17d933…;
  - all verdicts and check strings;
  - all binding metrics at the five terminal checks;
  - every τ (proxy .0221, ring8 .0366, pre-H1 .0209, comp_w1 .0508);
  - every v1 (.430, .676, .287, 1.193 at 1050, inf).
- **K0 and K1 details:** 25 checks and 1200 telemetry rows equal to BA; served rows 24/24; first differences at 722, 602
  and check 750; recipe deltas; the scoring child's 24 tables and 6 shas.
- **Predictions:**
  - every probability and outcome;
  - PRE-offset maxima of .00334 (laplace) and .00272 (normal);
  - the label follows `preh1_fail_other`, as score_dev.py derives it.
- **lr multipliers:** .377/.230/.112/.036/.010, from `learning_rate_scale(step, 1200, .6, .01)`. The
  network horizon is min(1200, 1600). The telemetry base_lrs are .380/.233/.114/.037/.010, identical for G, D and the
  prior. The first reduced update is 722.
- `PREREG.sha256` verifies. The v5 ledger has 4 lines, sha d5771982….
- **Stop rule:** applied as frozen. The FAIL is reported as numerical. The current leaderboard is unchanged.

## Findings (all fixed in RESULT-dev.md)

| # | finding | fix |
|---|---|---|
| 1 | The v4-preset row said comp_ks .044–.057 and comp_w1 fails 4/5, but those are v2's numbers. The v4 preset is .034–.057 and fails 3/5. | Row corrected. |
| 2 | "2.1–2.7×τ (v4/v5)": the v4 preset is 1.6–2.7×τ. | Split by candidate. |
| 3 | The v5 lower comp_ks bound is .0432, not .044. | Now .043–.057. |
| 4 | The residual rms lower bound at 1000/1050 is .00064, and the worst at 1100 is .00051. | Now .0006–.0016 → about .0005 or less (worst .00051). |
| 5 | "Above about a quarter of peak", but .23 is below .25. | Now the multiplier range .23–.38. |
| 6 | The lr-timing explanation was presented as a finding. It is post hoc and single-path: 800–900 fail at .69–.93 and 950 passes at .54. | The bullet is labelled post-hoc DIAGNOSTIC, the 800–950 evidence is added, and the report states that no lr threshold is established. |
| 7 | Rec 1 stated a causal threshold of lr ≤ .1 and did not say that it targets a failure seen on a selection task. | Reworded as a hypothesis, with the selection-contamination label and a fresh pre-H2 law then H1 required. |
| 8 | The report cited VERIFY-dev.md, which did not exist yet; VERIFY.md is the pre-run readiness check. | This file; the citation clarified. |
| 9 | The header said the anneal ran "from update 721", but 721 is the last full-lr update. | Header now says first annealed update 722 (602). |

## Not checked

- The "v5 NEXT.md option 2" reference is outside the numbers verifier's allowed set. It was checked inline:
  O/placement/v5-verify/NEXT.md lists the Gauss-Newton projection capability as option 2.

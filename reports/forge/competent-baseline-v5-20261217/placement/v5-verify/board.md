# F3 board / step-7 verification (independent, read-only)

Verdict: CONFIRMED, with one minor discrepancy (v4-page.sha256 is path-keyed) and one unchecked point (cause of differing host initial_state_sha256 between R8A and R8H).

## Commands and results (O = outputs/competent-baseline)
- `shasum -a 256 O/leaderboard.md O/leaderboard.json`: 12350213fb9a... / b14b55f95988... (match).
- `shasum -a 256 O/superseded/leaderboard-v4.{md,json}`: cb41fa283b2f... / 7921c17cfc1a... ; equal to the two hashes in v5/logs/v4-page.sha256 (match).
- Absolute-path grep (`/Users|/home|/private|/tmp|/var|/opt|/Volumes`, drive letters) over leaderboard.md, leaderboard.json, v5/selection/records.json: 0 hits.
- `grep -c 'Execution:'`: leaderboard.md = 1 (line 6). leaderboard.json has 0 literal matches but carries it as `execution_text` (expected).
- `${=PYV} declarations/make_declarations.py --step-c --check`: `check ok`, freeze_chain VALID, preh1_chain VALID, mismatches [], ledger_lines 4.
- `${=PYV} preh1/receipt_preh1.py --verify`: `{"verify":"ok","failures":[]}`.
- Row comparison script: for the 4 pre-H1 candidates x 4 gating identities (16 cells) board v1 and U [min,max] equal records.json (tolerance 6e-4, 3-dp rounding); `competent` = no / False and Pareto (G0-L0: v2, parent; G0-L1: t4_nash_v3, unified_v20) equal records for all 4. Also board json `records_sha256` 10f5671476addcc9 equals sha of records.json; selection NO_COMPETENT, digest f7143c48458d7daa.
- Competent reasons in records: v2 = FAIL on preh1 only; parent = FAIL on proxy + preh1; t4_nash_v3 and unified_v20 = FAIL on ring8, proxy, preh1.

## ring8 acquire PASS vs ring8-hold PREREQ_FAIL: consistent, not a bug
Different runs. R8A (`api-ring8-acquire-exact`) trains 1200 steps (recipe total_steps 1200, lr anneal from 0.6*1200 = 720). R8H (`api-ring8-hold-exact`) trains 2400 steps (total_steps 2400, anneal from 1440). Its hold prerequisite re-applies the acquire card's exact joint gate (same card file sha 379a0b39...) at update 1200, which is mid-schedule at un-annealed lr. Same batch-sequence sha in both.

I recomputed max_radial_ks from exact-tables.npz with `lib/exact_eval.ring8_exact_metrics` (scratch/r8ks.py):
- Steps 0..700 are bit-identical in both runs (e.g. 0.0879, 0.0764, 0.0924, 0.2244, 0.2768, 0.0943, 0.0429 at 100..700), so same init and data; divergence starts after the R8A anneal begins (720).
- R8A: 0.0429 (800), 0.0420 (900), 0.0265 (1000), 0.0251 (1100), 0.0278 (1200); all at or below tau 0.0365733 by 1000. v1 0.677 is the log-scale exceedance (0 at oracle w, 1 at tau) of the worst of the last 5 checks, consistent.
- R8H: 0.0855 (800), 0.0641 (900), 0.0385 (1000), 0.0558 (1100), 0.0842 (1200) > 0.0365733. hold-prerequisite.json: failed_bounds ['max_radial_ks <= 0.0365733'], other gates pass (mass_tv 0, cov eig 0.908..1.085, hq ok). Status PREREQ_FAIL (not FAIL), cell execution_status ERROR with no hold verdict scored; R8H is non-gating (SPEC-v5 line 82).
- Same threshold and check key; the difference is the training horizon/lr-schedule. The parent in v4 shows the same R8H PREREQ_FAIL pattern, and the board shows it for all four pre-H1 candidates. Consequence: R8H says the 2400-step schedule is not yet at the acquisition gate at update 1200, which is a property of the hold identity's design, not evidence against the 1200-step acquire PASS.

## Discrepancies / caveats
1. `v5/logs/v4-page.sha256` is keyed to the old paths O/leaderboard.{md,json}. `shasum -c` against it now reports FAILED because those paths hold the v5 page. The hash values themselves match the superseded copies, so this is expected after supersession, but the file cannot self-verify without path rewriting. Minor; do not edit it.
2. Host receipt `initial_state_sha256` differs between R8A (a7e9b023...) and R8H (1754f092...) for v2, and likewise in v4 for the parent (53ed56eb... vs 9dfd36aa...). Step-0 and steps 100..700 tables are identical, so the initial state/data evidently match; I did not trace why the digest differs (likely it covers recipe/total_steps). Not verified.
3. Execution line is a single very long line (about 700 chars) containing the hold-engage statement (g1d 923, pre 1107, px 1107); I did not independently re-derive those engage updates here.
4. Scope: no retraining, no scorer re-run; verification is of artifacts, receipts, and recomputed ring8 metrics only.

Files: scratch script /Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/placement/v5-verify/scratch/r8ks.py

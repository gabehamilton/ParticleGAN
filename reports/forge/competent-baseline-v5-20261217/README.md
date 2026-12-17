# Competent native baseline: placement v2 and the pre-registered pre-H1 identity (NO_COMPETENT)

**Result:** no competent native baseline at seed 0 under policy v5, on checkout `db0d8cd53` (the master 0.18.1 presets
plus `t4_nash_v3_placement` and the new `t4_nash_v3_placement_v2`).
- Placement v2 passes ring8 acquire, the 1-D Gaussian gate and the 1-D proxy, which repairs the v4 placement proxy miss.
- It fails only the pre-registered pre-H1 identity `api-line1d-preh1-exact`: comp_ks at 0 of 5 terminal checks.
- The held-out confirmation H1 (`api-line3-shapes-exact`) was not run. The selection printed NO_COMPETENT, not
  SELECTED.

The current page is [leaderboard.md](leaderboard.md) (sha256 `12350213…`, [leaderboard.json](leaderboard.json)
`b14b55f9…`), byte copies of the generated board. It supersedes
[../competent-baseline-v4-20261216/leaderboard.md](../competent-baseline-v4-20261216/leaderboard.md), sha256
`cb41fa283b2fe39044674570301c81e6b118f9c305fd1fa02d24ec5060c52bee`, whose bytes are kept unchanged and pinned by
[retention.json](retention.json). The generated page says the v4 page is kept "under `superseded/`"; that is the
author's local output root. In this tree, the v4 page is the path above.

The next candidate (an r3 base-lr anneal preset plus a fresh pre-registered pre-H2 identity) is in progress. It is not
part of this report, and nothing from it is included here.

## What was tested

- **Policy v5** ([v5/SPEC-v5.md](v5/SPEC-v5.md)) adds one gating identity to v4 and keeps everything else:
  - **Competent** means exact sustained PASS on `api-ring8-acquire-exact`, robust PASS on
    `api-gaussian1d-acquisition-v3` (LCB ≥ .90), exact sustained PASS on `api-line1d-proxy-exact`, and exact
    sustained PASS on `api-line1d-preh1-exact`. "Exact sustained" means every frozen threshold passes at all of the
    last 5 of 24 checks.
  - The proxy is now labelled "selection task: observed at the v4 readout 2026-12-16".
- **Pre-H1** is the 1-D law `.35 U[-3.05, -2.11] + .20 N(-0.90, .18²) + .45 Laplace(1.65, b=.11)` on the H1 host
  block (256-row zero-sigma table, z_dim 4, 1200 updates). It was drawn by rule `preh1-law-draw-v1`, admitted (witness,
  defects, controls, attainability) and frozen before any v2 run: pre-H1 step B `073f41ae…`, step C `f648c67e…`,
  receipt `edf07c7d…` ([v5/preh1/FREEZE-RECEIPT.json](v5/preh1/FREEZE-RECEIPT.json)). Design and reviews:
  [placement/preh1/](placement/preh1/DESIGN.md).
- **Candidates:** 40 = the 39 v4 candidates (verified unchanged) + `t4_nash_v3_placement_v2`.
  - v2 = `t4_nash_v3_placement` + `{placement_lr_hold: .1, placement_radial_centred: true}`, chosen in a pre-registered
    dev round ([placement/v2/RESULT-dev.md](placement/v2/RESULT-dev.md); ARMS `7cfd5e41…` and PREDICTIONS `3af28ee8…`
    hashed before any arm ran).
  - Its declared labels are carried into the records and the board: optimizer budget base + 16 Adam steps per
    update; selection-contaminated on ring8, g1d and the proxy; dev labels diagnostic only.
  - 156 v3/v4 cells were carried and re-scored read only. 9 anchor cells reproduced their reference fingerprints on
    the v5 checkout.
  - Plan (b): pre-H1 ran for v2 first, then 3 references (`t4_nash_v3_placement`, `t4_nash_v3`, `unified_v20`). The
    other 36 were already non-competent via the v4 proxy FAIL or INELIGIBLE, so they show NOT_RUN.
- **Freeze order:** pre-H1 frozen (07:18Z), v2 dev round, v5 step B (manifest `53d679d3…`, 11:47Z), step C (manifest
  `a8ee62ce…`, 11:49Z), then the runs. The selection digest is `f7143c48…`.

## Leaderboard (gating identities; v1 = worst terminal check key, ≤ 1 passes)

| candidate | ring8 acquire | g1d (robust) | proxy (selection task) | pre-H1 (pre-registered) | competent |
|---|---|---|---|---|---|
| **t4_nash_v3_placement_v2** | PASS 5/5, v1 .677 | PASS, LCB .994 | PASS 5/5, v1 .729 | **FAIL 0/5, v1 2.323 (comp_ks)** | no |
| t4_nash_v3_placement (ref) | PASS 5/5, v1 .621 | PASS, LCB .995 | FAIL 4/5, v1 1.058 | FAIL 0/5, v1 2.323 (comp_ks) | no |
| t4_nash_v3 (ref) | FAIL, v1 4.156 | PASS, LCB .992 | FAIL, v1 12.0 | FAIL, v1 6.667 (outlier_mass) | no |
| unified_v20 (default, ref) | FAIL, v1 10.545 | PASS, LCB .990 | FAIL, v1 4.640 | FAIL, v1 16.0 (outlier_mass) | no |
| other 33 eligible | FAIL | mixed | FAIL | NOT_RUN (plan b) | no |
| atlas, e22, e22_routed | INELIGIBLE (BLOCKED on a declared config; never FAIL) | | | | — |

- Totals over 40 frozen candidates: 0 competent, 37 FAIL, 3 INELIGIBLE. Ring8 hold is non-gating: PREREQ_FAIL for
  every candidate.
- v2 pre-H1 raw values at updates 1000–1200: comp_ks .044–.057 against τ .0209; comp_w1 .057–.070 against τ .0508 (4
  of 5 checks); mass_tv 0, min_mass_ratio 1, outlier_mass 0.

## Explanations

- **Placement v2 is one identity away.** It passes ring8, g1d and the proxy on fresh v5 cells, as the dev round
  predicted. It fails pre-H1 on within-component shape; mass allocation is exact.
- **The FAIL is faithful.** The tables equal the tap; the scorer, law, card and receipt are the frozen ones; the
  resolved recipe equals the preset; the card's attainability control passes at 256 rows. No observation from update 0
  to 1200 passes comp_ks: the best is .0250 at update 950, 1.2×τ
  ([placement/v5-diag/preh1-trajectory.json](placement/v5-diag/preh1-trajectory.json)).
- **The v2 delta cannot affect the binding check.** v2 and v4 placement tables are byte-identical through update 1100.
  The worst terminal check (1000) comes before the hold engages (update 1107). After it engages, v2 fits the target
  better (rms miss .0061 vs .0153) but stays at comp_ks ~.044. The centred radial step is inert in 1-D.
- **Diagnosis** ([placement/v5-verify/diagnosis.md](placement/v5-verify/diagnosis.md)):
  - The placement target table T is attainable and passes the gates (update 1200: comp_ks .0074/.0131/.0072).
  - The served G(c) misses T by a coherent per-component location offset of about .004–.009 that changes sign
    between checks. The Laplace cusp and the narrow normal turn that offset into a KS error of 2–3×τ.
  - Headroom is small: τ is 2.13× the 256-row comp_ks floor.
  - Measured: the base G step (lr .0135, not annealed) is about 13× the fit step and does not see T. Hypothesis,
    untested: the base step pushes G off T each update, leaving a tracking floor the 16 fit steps only partly undo.
- **Why the proxy passed and pre-H1 did not.** The proxy has no per-component KS gate, smooth Gaussians only, and
  τ/floor ratios of 6–10. Pre-H1's ratios are 1.7–2.1, and its law has a cusp and a hard-edged uniform. v2's
  narrow-component KS on the proxy (.025–.030) would also fail a .0209 gate.

## Verification

One independent verifier per finding; all CONFIRMED:

| finding | report |
|---|---|
| F1 selection: v2's four verdicts recomputed with the frozen scorers; an in-memory re-score of all 164 cells reproduces digest `f7143c48…` | [placement/v5-verify/selection.md](placement/v5-verify/selection.md) |
| F2 faithful FAIL: table and tap hashes, law, card, receipt and recipe match; attainability holds | [placement/v5-verify/faithful.md](placement/v5-verify/faithful.md) |
| F3 board and step 7: hashes match, `--step-c --check` ok (ledger 4 lines), `receipt_preh1.py --verify` ok, board rows equal records | [placement/v5-verify/board.md](placement/v5-verify/board.md) |

- The harness check before the freeze ([v5/VERIFY-v5.md](v5/VERIFY-v5.md)): 54 stage-P (not slow), 217 H1-parity and
  112 v5 tests passed (3 skipped until step C).
- In this tree, every file named by the four v5 manifests (135 entries) and by the pre-H1 freeze receipt verifies by
  sha256, as do the manifest, receipt, draw, policy and dev pre-registration `.sha256` sidecars. Paths starting `v4/`
  resolve against `../competent-baseline-v4-20261216/`.
- Residuals, all disclosed in [placement/RESULT-v5.md](placement/RESULT-v5.md): the orchestrator read the pre-H1 law
  before the freeze ([placement/v2/BARRIER-LOG.md](placement/v2/BARRIER-LOG.md) 1, 4); the draw was not blind
  (critique I1); v2's ring8, g1d and proxy passes are on selection-contaminated tasks. The local
  `v5/logs/v4-page.sha256` names pre-supersession paths. `v5/logs/test-*.log` come from synthetic or 100-update
  tests, not evidence.

## Scope and limits

- Seed 0, a single trajectory. Uncertainty is within-window movement, not a pass probability.
- Pre-H1 is now observed for v2 and the three references. From here on it is a labelled selection task, not an
  untouched check.
- H1 stays unrun and is run once, only after a verified SELECTED.
- Barrier: [placement/preh1/DESIGN.md](placement/preh1/DESIGN.md) section 2, [v5/lib/preh1_draw.py](v5/lib/preh1_draw.py)
  and [v5/preh1/draw/draw-result.json](v5/preh1/draw/draw-result.json) compare pre-H1 with H1. Anyone building a
  candidate for a later selection should not read them.

## Recommendations ([placement/v5-verify/NEXT.md](placement/v5-verify/NEXT.md))

1. **Recommended: r3 plus a fresh pre-registered pre-H2.** `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` +
   `{lr_floor: .01, network_lr_floor: .01}` anneals the base lrs with the fit (the dev arm BA, no new code). On stored
   proxy telemetry, BA's coherent offset is ≤ .0030, 3–25× below v2's. Freeze pre-H2 first, then dev, then a v6
   selection gating ring8, g1d, the proxy, pre-H1 and pre-H2, then H1 once if SELECTED. Risk: medium; BA never ran on
   ring8 or g1d. This needs an owner decision because SPEC-v5 keeps BA a separate base-recipe idea.
2. **Fallback:** a Gauss-Newton placement projection (a new declared solver capability) plus pre-H2. Structurally
   stronger, high implementation risk.
3. **Not recommended:** promoting pre-H1 to a selection task without a new identity. It spends H1 with no backstop.

Option 1 is the candidate now in progress (see above).

## Reproduce

- `v5/` holds the harness, declarations and receipts. Read [v5/FREEZE-PLAN-v5.md](v5/FREEZE-PLAN-v5.md) and
  [v5/RUN-v5.md](v5/RUN-v5.md). Policy: [policy/policy-calibrated-v5.json](policy/policy-calibrated-v5.json).
- The candidate checkout is commit `db0d8cd532ef845076cd5a343724a823ad703f6a` on branch `gabehamilton/placement-v2`
  of the fork `gabehamilton/ParticleGAN`.
- Owner documents sit at the paths the step-B manifest names (`placement/`, `policy/`, `v5/`). Files under `v4/` are
  in [../competent-baseline-v4-20261216/](../competent-baseline-v4-20261216/README.md), byte-identical.
- [placement/RESULT-v5.md](placement/RESULT-v5.md) is the author's readout, copied byte for byte. Its `../superseded/`
  link means the v4 page above; its other links resolve in this tree.
- **Paths.** These copies are byte-identical and keep author-local absolute roots (`…/outputs/competent-baseline`, the
  output root; `…/work/wt-candidate-v4`, `wt-candidate-v5`, `wt-master-0181`, `wt-placement-v2`, checkouts; and a dummy
  home-directory root in a test fixture and a review). To relocate, map those roots; the files are not edited.
  - `policy/policy-calibrated-v5.json`, `v5/py-v5.txt`
  - `v5/{SPEC-v5,FREEZE-PLAN-v5,RUN-v5,PREREG-PLAN,CRITIQUE-v5,REVIEW-v5-correctness}.md`
  - `v5/declarations/api-{gaussian1d-acquisition-v3,line1d-proxy-exact,line3-shapes-exact,ring8-acquire-exact,ring8-hold-exact}.json`,
    `v5/declarations/step-B/{manifest,preh1}.json`
  - `v5/preh1/{FREEZE-RECEIPT,api-line1d-preh1-exact,manifest}.json`, `v5/preh1/step-B/{api-line1d-preh1-exact,manifest}.json`
  - `v5/{tests,h1tests}/{conftest.py,pt.sh}`, `v5/itests/{pt.sh,test_v5.py}`
  - `placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.sha256`, `placement/preh1/{DESIGN,REVIEW-rereview}.md`,
    `placement/v2/dev/RUN.md`, `placement/v2/dev/scores/SUMMARY.json`, `placement/v5-verify/board.md`,
    `placement/v5-verify/scratch/{indep_ks,r8ks,rescore_all,sel_v2}.py`
- Bulk runs and logs are not in Git. [bulk-archive.json](bulk-archive.json) lists 683 files (264 MB) by path, bytes
  and sha256: `v5/logs/` (including the pre-H1 observation ledger), `v5/runs/` (the inputs of F1–F3),
  `v5/selection/records.json` (2.0 MB; the board regenerates from it), the placement v2 dev cells, logs, smoke runs,
  scores and harness, and the v5-verify scratch outputs. The files are held locally by the author; request them by
  path and verify each sha256.

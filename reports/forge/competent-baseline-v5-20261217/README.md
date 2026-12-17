# Competent native baseline: placement v2 and the pre-registered pre-H1 identity (NO_COMPETENT)

**Result:** no competent native baseline at seed 0 under policy v5, on checkout `db0d8cd53` (the master 0.18.1 presets
plus `t4_nash_v3_placement` and the new `t4_nash_v3_placement_v2`).
- Placement v2 passes ring8 acquire, the 1-D Gaussian gate and the 1-D proxy, which repairs the v4 placement proxy miss.
- It fails only the pre-registered pre-H1 identity `api-line1d-preh1-exact`: comp_ks at 0 of 5 terminal checks.
- The held-out confirmation H1 (`api-line3-shapes-exact`) was not run. The selection printed NO_COMPETENT, not
  SELECTED.

The current page is [leaderboard.md](leaderboard.md) (sha256 `12350213…`, [leaderboard.json](leaderboard.json)
`b14b55f9…`), byte copies of the generated board. Two generated sentences on it are wrong (the scope line says H1
executed; the candidate-set line says manifest entry `None`). The bytes stay, and the corrections are in
[Errata and scope corrections](#errata-and-scope-corrections). It supersedes
[../competent-baseline-v4-20261216/leaderboard.md](../competent-baseline-v4-20261216/leaderboard.md), sha256
`cb41fa283b2fe39044674570301c81e6b118f9c305fd1fa02d24ec5060c52bee`, whose bytes are kept unchanged and pinned by
[retention.json](retention.json). The generated page says the v4 page is kept "under `superseded/`"; that is the
author's local output root. In this tree, the v4 page is the path above.

**Addendum 2026-12-17: the next candidate, r3, failed its dev round.** r3 is a base-lr anneal preset, and it got a
numerical FAIL in its pre-registered DIAGNOSTIC dev round ([below](#addendum-r3-dev-round-numerical-fail)). Under its
frozen stop rule it was not carried to a pre-H2 identity. The v5 board, its verdict and every file listed above are
unchanged.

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
    other 36 got no pre-H1 cell: 33 show `NOT_RUN (plan b)` (already non-competent via the v4 proxy FAIL), and atlas,
    e22 and e22_routed show `INELIGIBLE (B-1)`.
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
| atlas, e22, e22_routed | BLOCKED on a declared DV12 / routed-row config | ERROR (not counted) | BLOCKED; e22_routed ERROR (not counted) | INELIGIBLE (B-1) | INELIGIBLE, never FAIL |

- Totals over 40 frozen candidates: 0 competent, 37 FAIL, 3 INELIGIBLE. Ring8 hold is non-gating: 37 PREREQ_FAIL and
  3 BLOCKED on the declared ineligible configurations (atlas, e22, e22_routed).
- v2 pre-H1 raw values at updates 1000–1200
  ([placement/v5-diag/preh1-trajectory.json](placement/v5-diag/preh1-trajectory.json)):
  - comp_ks .0432–.0567 exceeded τ .0209 at all five checks.
  - comp_w1 .0498–.0703 exceeded τ .0508 at four checks; it passed at update 1050 (.0498).
  - mix_ks .0255 exceeded τ .0221 at update 1000 only.
  - At all five checks mass_tv was 0, min_mass_ratio was 1 and outlier_mass was 0.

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
  - Against T, which the saved host state holds only at update 1200: G(c) has component mean offsets of −.0028
    (uniform), −.0040 (normal) and −.0076 (Laplace). Removing the Laplace offset leaves its KS at .0152, inside τ.
  - Against the frozen witness, at all five terminal checks: the Laplace mean shift is −.0089, +.0021, −.0071,
    −.0006 and −.0066, so the offset changes sign between checks; the uniform and normal shifts change sign too.
  - The Laplace cusp and the narrow normal make these location errors costly under the component KS gate (Laplace
    up to .0567, 2.7×τ).
  - Headroom is small: τ is 2.13× the 256-row comp_ks floor.
  - Measured: the base G step (lr .0135, not annealed) is about 13× the fit step and does not see T. Hypothesis,
    untested: the base step pushes G off T each update, leaving a tracking floor the 16 fit steps only partly undo.
- **Why the proxy passed and pre-H1 did not.** The proxy has no per-component KS gate, smooth Gaussians only, and
  τ/floor ratios of 6.3–10.4 (comp_log_sd, comp_w1_rel, mix_ks). Pre-H1's component gates have ratios of 1.71
  (comp_w1) and 2.13 (comp_ks); its mixture KS gate has 11.3. Its law also has a cusp and a hard-edged uniform. v2's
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

- Seed 0 gives one training trajectory. For exact cells, uncertainty is movement within the terminal window. The
  Gaussian gate's LCB is a Clopper–Pearson 95% bound over 17,000 paired bootstrap resamples of the 4,096 stored
  evaluation draws from this trajectory, so it does not estimate a pass probability across training seeds.
- Pre-H1 is now observed for v2 and the three references. From here on it is a labelled selection task, not an
  untouched check.
- H1 stays unrun and is run once, only after a verified SELECTED.
- Barrier: [placement/preh1/DESIGN.md](placement/preh1/DESIGN.md) section 2, [v5/lib/preh1_draw.py](v5/lib/preh1_draw.py)
  and [v5/preh1/draw/draw-result.json](v5/preh1/draw/draw-result.json) compare pre-H1 with H1. Anyone building a
  candidate for a later selection should not read them.

## Recommendations ([placement/v5-verify/NEXT.md](placement/v5-verify/NEXT.md))

1. **Recommended: r3 plus a fresh pre-registered pre-H2.** `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` +
   `{lr_floor: .01, network_lr_floor: .01}` anneals the base lrs with the fit (the dev arm BA, no new code). On stored
   proxy telemetry, the terminal narrow-component offset is ≤ .0030 for BA and ≤ .0050 for V2G. BA's RMS tracking
   residual, rms(G−T), is 3–25× smaller (.0004–.0026 against .0060–.0104). Freeze pre-H2 first, then dev, then a v6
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
- **Restoring the output root.** The harness resolves every path from one root R, laid out like the author's
  `outputs/competent-baseline/`. In `v5/lib/common.py`, `O` is the parent of `v5/`, `V4_ARCHIVE` is `O/v4` and
  `V3_ARCHIVE` is `O/v3`. Restore:
  - `R/v5/`: this report's `v5/`, plus the `v5/` entries of [bulk-archive.json](bulk-archive.json) (`v5/logs`,
    `v5/runs`, `v5/selection/records.json`).
  - `R/v4/`: [../competent-baseline-v4-20261216/v4/](../competent-baseline-v4-20261216/v4/SPEC-B.md), plus the `v4/`
    entries of its bulk-archive.json. It holds `v4/selection/records.json`, which `preh1/receipt_preh1.py --verify`
    opens.
  - `R/v3/`: [../competent-baseline-v3-20261215/v3/](../competent-baseline-v3-20261215/README.md), plus the `v3/`
    entries of its bulk-archive.json (the carried cells the full scorer re-scores).
  - `R/policy/`: the `policy/` directories of the v3, v4 and v5 reports.
  - `R/placement/`: this report's `placement/`, plus its `placement/` bulk entries.
  - The two pre-freeze inputs of the operator sheet:
    - [v5/py.txt](v5/py.txt), the stage-P interpreter prefix, now committed byte for byte. The pre-H1 card's
      `pinned_by` field cites it.
    - `placement/preh1/SHA-v3-v4-policy.txt` (sha256 `ba9ace5f38d5060a5aa4ab2ac533b7b0dad1c562e5805c5127d6481294b061b0`,
      273,938 bytes), listed in bulk-archive.json. It lists 2,192 files under `v3/`, `v4/` and `policy/`. Of these,
      120 are committed in the three report directories and 2,044 are in the v3 and v4 bulk inventories. The other
      28 are now in this report's bulk-archive.json: 23 `v3/{lib,run,tests}/__pycache__` files,
      `policy/policy-calibrated-v1.{json,sha256}`, `policy/policy-calibrated-v2.sha256`, `v3/FINAL-v3.md` and
      `v4/SPEC-A.md`.
  - Map the checkout roots in `v5/py.txt` and `v5/py-v5.txt` (`…/work/wt-candidate-v4`, `…/work/wt-candidate-v5`) to
    checkouts of `38ce16c39` and `db0d8cd53`.
- **Post-freeze entry point.** Section 0 of RUN-v5.md is the pre-freeze check: after the freeze, its
  `test ! -e declarations/step-B …` probe fails by design. Start from the read-only checks in section 7: the
  `SHA-v3-v4-policy.txt` check, `declarations/make_declarations.py --step-c --check` and
  `preh1/receipt_preh1.py --verify`. Write any regenerated board to scratch paths, not over the restored pages.
- **Paths.** These copies are byte-identical and keep author-local absolute roots (`…/outputs/competent-baseline`, the
  output root; `…/work/wt-candidate-v4`, `wt-candidate-v5`, `wt-master-0181`, `wt-placement-v2`, checkouts; a dummy
  home-directory root in a test fixture and a review; and temporary `/tmp/…` scratch paths, which are not archived).
  To relocate, map those roots; the files are not edited.
  - `policy/policy-calibrated-v5.json`, `v5/py.txt`, `v5/py-v5.txt`
  - `v5/{SPEC-v5,FREEZE-PLAN-v5,RUN-v5,PREREG-PLAN,CRITIQUE-v5,REVIEW-v5-correctness}.md`
  - `v5/declarations/api-{gaussian1d-acquisition-v3,line1d-proxy-exact,line3-shapes-exact,ring8-acquire-exact,ring8-hold-exact}.json`,
    `v5/declarations/step-B/{manifest,preh1}.json`
  - `v5/preh1/{FREEZE-RECEIPT,api-line1d-preh1-exact,manifest}.json`, `v5/preh1/step-B/{api-line1d-preh1-exact,manifest}.json`
  - `v5/{tests,h1tests}/{conftest.py,pt.sh}`, `v5/itests/{pt.sh,test_v5.py}`
  - `placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.sha256`,
    `placement/preh1/{CRITIQUE,DESIGN,REVIEW-correctness,REVIEW-rereview}.md`,
    `placement/v2/{BARRIER-LOG,design/DESIGN}.md`, `placement/v2/dev/RUN.md`, `placement/v2/dev/scores/SUMMARY.json`,
    `placement/v5-verify/board.md`, `placement/v5-verify/scratch/{indep_ks,r8ks,rescore_all,sel_v2}.py`
  - [v5/preh1/FREEZE-RECEIPT.json](v5/preh1/FREEZE-RECEIPT.json) also records internal Git ref labels
    (`refs/conductor-checkpoints/…`) of the author's checkout.
- **Owner checksums.** `placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.sha256` names its document by an
  absolute path. Map that path to
  [placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md](placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md)
  (sha256 `82173df1…`, verifies). `placement/design/OWNER-DECISIONS-placement-2026-12-16.sha256` is relative to
  `placement/`: its `design/OWNER-DECISIONS-placement-2026-12-16.md` is here, and its `design/DECISION.md` is
  [../competent-baseline-v4-20261216/placement/design/DECISION.md](../competent-baseline-v4-20261216/placement/design/DECISION.md)
  (both verify).
- Bulk runs and logs are not in Git. [bulk-archive.json](bulk-archive.json) lists 712 files (266 MB) by path, bytes
  and sha256: `v5/logs/` (including the pre-H1 observation ledger), `v5/runs/` (the inputs of F1–F3),
  `v5/selection/records.json` (2.0 MB; the board regenerates from it), the placement v2 dev cells, logs, smoke runs,
  scores and harness, the v5-verify scratch outputs, and the pre-freeze integrity inputs above. The files are held
  locally by the author; request them by path and verify each sha256.

## Addendum: r3 dev round (numerical FAIL)

[placement/r3/RESULT-dev.md](placement/r3/RESULT-dev.md) is the report and
[placement/r3/VERIFY-dev.md](placement/r3/VERIFY-dev.md) is its post-run verification (9 findings, all fixed).

- **Candidate:** `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` + `{lr_floor: .01, network_lr_floor: .01}`.
  - G, D and prior lrs are at peak for 721 updates (601 on g1d), then follow a cosine to 1%.
  - Branch `gabehamilton/placement-r3` at `53e0c1b9d` on the fork.
  - It is v2-dev arm BA and is selection-contaminated.
- **Pre-registration:** [ARMS](placement/r3/dev/ARMS.json) `545f4660…`,
  [PREDICTIONS](placement/r3/dev/PREDICTIONS.json) `ad17d933…`. [PREREG.sha256](placement/r3/dev/PREREG.sha256)
  verifies from this tree.
- **Controls:**
  - K0 PASS: R3 reproduces BA on 25/25 checks and 1200/1200 telemetry rows.
  - K1 PASS: prefixes are equal up to the first annealed update.
  - The damaged control DW FAILs, as required.
- **Result:**
  - proxy PASS (v1 .430), ring8 PASS (.676), g1d PASS (LCB .994).
  - **pre-H1 FAIL 3/5:** comp_ks .0230/.0241/.0135/.0135/.0131 against τ .0209, and v1 1.193 at step 1050. v2 was
    0/5 at .043–.057.
  - The misses come at checks 1000 and 1050, in the middle of the anneal. The post-hoc single-path reading is in the
    report.
- **Scores:** [placement/r3/dev/scores/](placement/r3/dev/scores/SUMMARY.md). The harness is
  [placement/r3/dev/run/](placement/r3/dev/run/), and the executed proto cell is
  [placement/understand/dev-proto/dev_cell.py](placement/understand/dev-proto/dev_cell.py). Build and reviews:
  [placement/r3/build/BUILD.md](placement/r3/build/BUILD.md) and [placement/r3/review/](placement/r3/review/).
- **Bulk files** (cells, smoke runs, logs including the dev observation ledger, and scratch) are not in Git.
  [placement/r3/bulk-archive.json](placement/r3/bulk-archive.json) lists them: 502 files, 126 MB, each with path,
  bytes and sha256.
- **Paths.** As above, the copies are byte-identical. `placement/r3/dev/{RUN.md,v4-PY.txt}` and
  `placement/r3/dev/run/devlib.py` keep author-local absolute roots.
- **Next**, chosen by the owner: a new declared candidate r4 = r3 + `network_lr_horizon_cap` 950. It gets its own
  pre-registered dev round, then the fresh pre-H2 identity, then H1 once.

## Errata and scope corrections

[leaderboard.md](leaderboard.md) and [leaderboard.json](leaderboard.json) are byte copies of the generated board.
[placement/RESULT-v5.md](placement/RESULT-v5.md) and this PR cite their sha256 (`12350213…`, `b14b55f9…`), and the
readout itself is frozen. None of them is edited. These corrections are bound to their sources:

- **Board scope line** (leaderboard.md line 15; leaderboard.json `scope`):
  - Generated text: "every new v5 cell and H1 executed on db0d8cd53".
  - Correction: every new v5 cell executed on `db0d8cd53`. **H1 was not run**, and the run-once confirmation is
    unspent. The board itself says so in its confirmation section (leaderboard.md line 70), and leaderboard.json has
    `"confirmation": []`, `"selected": null` and `"h1": "not run: no selection (H1 stays untouched)"`.
  - Source: the sentence is the fixed `SCOPE` constant in
    [v5/lib/score_cells.py](v5/lib/score_cells.py) (line 193), which [v5/lib/board_v5.py](v5/lib/board_v5.py)
    (line 213) renders verbatim. It was written before any run, and it describes the checkout where H1 *would*
    execute after a verified SELECTED.
- **Board candidate-set line** (leaderboard.md line 12; leaderboard.json `candidate_set_text`):
  - Generated text: "(manifest entry `None` verified)".
  - Correction: the candidate census is bound by the step-B manifest
    [v5/declarations/step-B/manifest.json](v5/declarations/step-B/manifest.json) (sha256 `53d679d3…`) under
    `files["v5/declarations/step-B/candidates.json"]` =
    `dddeea6f79495a09c1ad40898398011e1c5596834e94108f260356c303b65ab8`, which equals the sha256 of
    [candidates.json](v5/declarations/step-B/candidates.json).
  - Source: `candidate_set_text` in [v5/lib/board_v3.py](v5/lib/board_v3.py) (line 171) prints `manifest.entry`, but
    `score_cells.py` (line 1347) records the manifest as `{path, sha256}` only, so the key prints as `None`. The
    check itself (`common.require_bound_file`, which compares the file with that manifest key) ran and passed.
- **Frozen readout** [placement/RESULT-v5.md](placement/RESULT-v5.md). Read these lines with the corrections from
  the sections above:

| line | frozen text | correction |
|---|---|---|
| 8 | link to `../superseded/` | the v4 page is [../competent-baseline-v4-20261216/leaderboard.md](../competent-baseline-v4-20261216/leaderboard.md) |
| 23 | ring8 hold "PREREQ_FAIL for every candidate" | 37 PREREQ_FAIL; 3 BLOCKED (atlas, e22, e22_routed) |
| 24–25 | comp_ks .044–.057; comp_w1 .057–.070 (4 of 5 checks) | comp_ks .0432–.0567 (fails 5 of 5); comp_w1 .0498–.0703 (fails 4 of 5, passes at 1050); mix_ks .0255 > τ .0221 at 1000 |
| 41–42 | "misses T by … about .004–.009 that changes sign" | T-relative offsets exist only at update 1200 (−.0028, −.0040, −.0076); the sign changes are relative to the frozen witness |
| 50–51 | τ/floor ratios 6–10 (proxy) and 1.7–2.1 (pre-H1) | proxy 6.3–10.4; pre-H1 comp_w1 1.71 and comp_ks 2.13; pre-H1 mix_ks 11.3 |
| 96 | "BA's coherent offset is ≤.0030, 3–25× below V2G's" | offsets ≤ .0030 (BA) and ≤ .0050 (V2G); 3–25× is the RMS residual rms(G−T) |

- **Pre-H1 cards.** The `observation_plan` of the admitted card
  ([v5/preh1/api-line1d-preh1-exact.json](v5/preh1/api-line1d-preh1-exact.json), line 797) and of the step-B card
  (line 439) keeps a draft phrase: "the 3 references and the 8 anchors". The executed plan is the final v5 one.
  Nine replay anchors ran first, on ring8, Gaussian1d and the proxy
  ([v5/declarations/step-B/anchors.json](v5/declarations/step-B/anchors.json), count 9;
  [v5/SPEC-v5.md](v5/SPEC-v5.md) adds the G1D placement anchor). The four recorded pre-H1 cells followed (ledger
  4 lines).
- **Diagnostic trajectory.** [placement/v5-diag/preh1-trajectory.json](placement/v5-diag/preh1-trajectory.json) is a
  read-only diagnostic. No manifest or receipt hashes it. Its three update-0 `comp_w1` values, one per recipe, were
  written as bare `Infinity`, which strict JSON readers reject. They are now `null`, here and in the author's copy.
  At update 0, a component cell has no rows (min_mass_ratio 0), and `exact_eval` returns W1 = inf for an empty
  cell. The original file had sha256 `4e94e2193099ffd72aa700eebc9130460bb2f9f6c5adfeda24013b4489980d9d`. Rerunning
  [preh1_trajectory.py](placement/v5-diag/preh1_trajectory.py) writes `Infinity` again. Every terminal value is
  finite.

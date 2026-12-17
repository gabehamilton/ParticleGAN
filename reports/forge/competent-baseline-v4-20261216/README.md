# Competent native baseline: placement candidate (NO_COMPETENT, near miss)

> Superseded as the current page by [../competent-baseline-v5-20261217/](../competent-baseline-v5-20261217/README.md), which adds placement v2 and the pre-registered pre-H1 identity. The v4 leaderboard and records are unchanged; only this note was added to the README.

**Result:** no competent native baseline at seed 0 on checkout `38ce16c39`, which is the master 0.18.1 presets plus
the new recipe `t4_nash_v3_placement`.
- The placement recipe is the first to pass the exact ring8 bar. It also passes the 1-D Gaussian gate.
- It misses the gating 1-D mixture proxy. In the scored terminal window (updates 1000-1200), only update 1200 fails.
  It also failed 6 earlier, non-terminal checks (updates 100, 150, 200, 450, 550 and 700).
- The held-out confirmation H1 (`api-line3-shapes-exact`) was not run.

The current page is [leaderboard.md](leaderboard.md). It supersedes
[../competent-baseline-v3-20261215/leaderboard.md](../competent-baseline-v3-20261215/leaderboard.md), sha256
`5924acae15d281a77d291d75c3300e57e6bb2d3cc5059a5e08a11069e77a257e`, whose bytes are kept unchanged and pinned by
[retention.json](retention.json). The generated page says the previous page is kept "under `superseded/`"; that is
the author's local output root. In this tree, the previous page is the v3 path above.

## What was tested

- **Candidates:** 39.
  - The 38 master 0.18.1 presets: their ring8 and g1d cells are carried from the v3 run, bound by sha256 and
    re-scored read-only.
  - `t4_nash_v3_placement`: `t4_nash_v3` plus a recipe-owned placement target table (default off, opt-in). It is
    built from all seen data with sliced quantiles and a mean-shift radial quantile step. Each update runs an annealed
    16-step Adam fit toward that table.
  - **Declared labels (owner D1)**, which apply to every claim about this candidate:
    - mechanism: placement_target_table (fit mode);
    - optimizer budget: base + 16 extra Adam steps per update, so it is not equal to the other candidates';
    - selection-contaminated on ring8 (15 configs) and g1d (3 configs).
    The declaration carries these labels (`v4/declarations/step-B/candidates.json`), but the bound scorer does not
    copy them into `records.json` or the generated board, where `labels` is null. This README is the correction.
- **Competent** means all three of:
  - exact sustained PASS on `api-ring8-acquire-exact`;
  - robust PASS on `api-gaussian1d-acquisition-v3` (LCB ≥ .9);
  - exact sustained PASS on the new gating proxy `api-line1d-proxy-exact`.
  - "Exact sustained" means every frozen threshold passes at all of the last 5 of 24 checks.
- **The proxy** is the 1-D law `0.35 N(-1.5, .15²) + 0.65 N(1.5, .45²)`. It runs on the H1 host block: a 256-row
  zero-sigma table, z_dim 4, 1200 updates.
  - Its thresholds were derived and admitted before any candidate ran: a witness, 9 defects, semantic controls and an
    attainability fit.
- **Freeze order:** step B (manifest `4c6780db…`), then step C (manifest `cbabe069…`), then the runs. The selection
  digest is `feb35369…`.

## Leaderboard (v1 = worst terminal check; ≤ 1 passes)

| candidate | ring8 acquire | g1d | 1-D proxy | competent |
|---|---|---|---|---|
| **t4_nash_v3_placement** | **PASS** 5/5, v1 .621 | **PASS**, LCB .995 | FAIL 4/5, v1 1.058 | no |
| k3p | FAIL, v1 20.1 | FAIL | FAIL, v1 1.52 | no |
| ka2 | FAIL, v1 20.2 | FAIL | FAIL, v1 1.61 | no |
| t4_nash_v3 | FAIL, v1 4.16 | PASS, LCB .992 | FAIL, v1 12.0 | no |
| unified_v20 (default) | FAIL, v1 10.5 | PASS, LCB .990 | FAIL | no |

- Ring8 PASS: 1/36. g1d PASS: 18/36. Proxy PASS: 0/36.
- 3 candidates (atlas, e22, e22_routed) are outside the pure-atom cohort under a rule declared before the runs.
  Counting them would change the label to UNDETERMINED, but the competent set would still be empty.

## Why the placement recipe falls short

- **Ring8:** max radial KS is .024–.026 against τ .0366 at all 5 terminal checks. The cells are bit-identical to the
  development runs.
- **Proxy:** checks at updates 1000–1150 pass, with mix_ks .0087–.0148.
  - At update 1200, mix_ks is .0233 against τ .0204: the raw value is 14% over τ. The board's v1 of 1.058 is the
    scorer's log-normalised score of the same check (≤ 1 passes). The raw margin, .0029, is smaller than one KS row
    (1/256).
  - Every other proxy metric passes. The error sits in ranks 18–28 of the narrow (sd .15) component.
  - The rise coincides with the placement-fit learning-rate multiplier reaching its floor of .01 (base rate 1e-2, so
    about 1e-4 at the end), while the base optimizer's multiplier stays at 1.0.
    This is consistent with a weakening restoring force, but it has not been ablated.
  - Earlier excursions at updates 450, 550 and 700 happened at the full multiplier, so the recipe's late-window stability is
    the weak point.
- **Placement was active.** Its store holds exactly the 307,200 seen rows. The host, the update budget (1200), the
  check cadence and the batch stream are identical to `t4_nash_v3`'s. The optimizer budget is not: placement adds 16
  Adam steps per update (see the labels above). No host-side repair took place.

## Verification

Five independent checks all confirmed the result:

| check | report |
|---|---|
| recompute from the tables | [verify/V1-recompute.md](verify/V1-recompute.md) |
| execution fidelity | [verify/V2-execution.md](verify/V2-execution.md) |
| policy, digests and freeze chain | [verify/V3-policy.md](verify/V3-policy.md) |
| proxy validity | [verify/V4-proxy-validity.md](verify/V4-proxy-validity.md) |
| consistency with the development runs | [verify/V5-devloop.md](verify/V5-devloop.md) |

## Scope and limits

- Seed 0, a single trajectory. Uncertainty is within-window movement, not a pass probability.
- The placement recipe was selected on ring8 and g1d. Only the proxy and H1 were out of sample for it.
- The Forge screen of `placement-target-table-v1-study` is BLOCKED, not FAIL: the Forge coordinator needs Linux
  `/proc/meminfo` ([placement/build/forge-screen.md](placement/build/forge-screen.md)).
- The ring8 hold identity (non-gating) is PREREQ_FAIL for placement.

## Next step (owner decision, [placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md](placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md))

- A declared placement v2 delta for end-of-window stability.
- This proxy becomes a labelled selection task.
- A new pre-H1 1-D identity is pre-registered and frozen before any v2 run.
- Then a new selection, and H1 once if a candidate is selected.

## Reproduce

- `v4/` holds the harness and declarations. Read `v4/FREEZE-PLAN.md` and `v4/SPEC-B.md`; the records are in
  `v4/selection/records.json`.
- The candidate checkout is commit `38ce16c398dbad0b1f88e8718cdf923e853f45ae` on branch
  `gabehamilton/placement-target-table` of the fork `gabehamilton/ParticleGAN`. The branch also holds the Forge
  study definitions named in `placement/build/forge-screen.md`.
- Owner and design documents sit at the paths the step-B manifest names: `placement/`, `policy/` and `v4/`.
- **Paths.** The records, the generated board and the manifests are digest-bound. They keep the author-local roots
  `…/outputs/competent-baseline` (this directory's layout) and `…/work/wt-candidate-v4` (the candidate checkout).
  To relocate, map those roots. The bound files are not edited.
- Bulk runs and logs are not in Git. [bulk-archive.json](bulk-archive.json) lists all 558 files (127 MB) by path,
  bytes and sha256, including the inputs of V1, V2 and V5 (`v4/runs/<identity>/<candidate>/`). The carried v3 cells
  are listed in `../competent-baseline-v3-20261215/bulk-archive.json`. The files are held locally by the author;
  request them by path and verify each sha256.

# Competent native baseline on ParticleGAN master 0.18.1

> Superseded as the current page by [../competent-baseline-v4-20261216/](../competent-baseline-v4-20261216/README.md), which adds the placement candidate and a gating 1-D proxy. The v3 leaderboard and records are unchanged; only this note was added to the README.

Is any named recipe preset on master a competent native baseline at seed 0? An identity is a named task with a
pass/fail gate. A preset is competent if, run unmodified on master's own task hosts, it passes both gating identities:
the exact ring8 acquire gate at each of the last 5 checks, and the robust gaussian1d gate. Master 0.18.1 is upstream
`HyperGAN/ParticleGAN` commit `03ab6ad137bbc519f9ebe3217d55690718a15888`, with `DEFAULT_RECIPE = unified_v20`.

**Result: NO_COMPETENT.** No preset passes both gating identities, so the H1 confirmation identity was not run and
remains an untouched holdout. Leaderboard: [leaderboard.md](leaderboard.md), generated from
[v3/selection/records.json](v3/selection/records.json). Rules: [v3/SPEC-A.md](v3/SPEC-A.md), the policy
[policy/policy-calibrated-v3.json](policy/policy-calibrated-v3.json) and owner documents in [design/](design/), [policy/](policy/).

| Identity | Role | Result |
|---|---|---|
| `api-ring8-acquire-exact` | gating, exact sustained PASS | 0/35 pass |
| `api-gaussian1d-acquisition-v3` | gating, robust PASS: 95% Clopper-Pearson lower confidence bound (LCB) >= .90 | 17/35 pass |
| `api-ring8-hold-exact` | stability, non-gating | PREREQ_FAIL 35/35 (unmeasured) |
| `api-line3-shapes-exact` (H1) | confirmation | not run (no selection) |

**Field.** 38 of master's 45 named presets. Excluded: gan (duplicate of unified_v20), mog, ae_gan and vae_gan (MoG
priors) and the three ddgan-family presets.

- 35 eligible.
- 3 INELIGIBLE and excluded from the decision, because the exact evaluator cannot serve them. atlas and e22 use DV12
  latent perturbation (`continuous_policy='dv12'`), so their served draws are not the particle rows the gate scores.
  Master refuses to build e22_routed (routed rows). Their gaussian1d cells are ERROR.
- INELIGIBLE, ERROR and PREREQ_FAIL are not FAILs. The headline depends on e22_routed being INELIGIBLE: counted as an
  ERROR, it would leave the selection UNDETERMINED.

## Leaderboard digest

- **ring8 acquire: 0/35.** Nearest by worst-gate exceedance over the last 5 checks (0 = reference value, 1 = threshold):
  t4_nash_v3 4.16, unified_v19 4.34, unified_v14 4.48, t4_arch 4.49; unified_v20 10.5 (8 balanced modes, under-dispersed
  at about 55-70% of σ, one stray row). At update 1200 `max_radial_ks` fails 35/35, `min_cov_eigen` 34/35 and
  `max_cov_eigen` 30/35.
- **gaussian1d: 17/35**, including unified_v20 (LCB .990). unified_v18 and rgdt pass observed but fail the LCB.
- **ring8 hold: PREREQ_FAIL 35/35.** The hold run trains to update 1200, checks the exact acquire joint gate once,
  and stops if it fails. It failed for all 35, so no hold phase was measured.

## What the result means

- **The ring8 bar measures near-quantile placement of 256 particle rows.** An ideal iid sampler of the true law passes
  it in 0 of 1000 trials (median radial KS .217 vs threshold .0366); the ring8 host's generator fitted to the reference
  table passes (.0264). The result means "no preset places its rows near quantile positions", not "no preset learns
  the ring law". Master's looser sampled ring8 gate, and the exact tables at its bounds, also pass 0/35.
- **Scope.** Seed 0, CPU, live clean serving, task-owned hosts; 1200 updates on ring8 acquire, 1000 on gaussian1d.
  atlas, master's ring8 default recipe, is INELIGIBLE and not covered. The ring8 identities and the robust gaussian1d
  pass are outside the Forge board, H1 is never a Forge holdout, and `DEFAULT_RECIPE` is unchanged.

## Verification

- All four identity cards in [v3/declarations/](v3/declarations/) are admitted, with thresholds set from reference and
  defect samples, not preset runs. On the three exact cards a known-good reference table passes, a NaN row fails, a
  wrong checksum or a hand-built answer dictionary is refused, scores ignore row order, and one moved row flips the gate.
- An independent re-implementation of the ring8 gates matches the records to 4.5e-13 over 35 × 24 checks, and the
  target law equals master's training law. For unified_v18, unified_v20 and t4_arch the gaussian1d robust-pass counts
  and LCBs recompute exactly from raw draws.
- **Open issue.** Presets k3p and ka2 give different ring8 trajectories from update 100 onward when observed every 50
  updates (acquire run) versus every 100 (hold run); the other 33 eligible presets are bit-identical. Observation
  appears to consume training state or RNG in these two recipes (an RNG-isolation defect in master). Neither verdict
  changes: the acquire run FAILs, and the hold run trains to update 1200 and stops at its prerequisite (PREREQ_FAIL).

## Provenance and reproduction

The declarations manifest `v3/declarations/step-B/manifest.json` (sha256 `62e06d75…`; policy, cards, candidates, code,
owner documents) and the frozen-card manifest `v3/declarations/manifest.json` (`d3de3d70…`) bind the inputs:

```
python3 -c "import json,hashlib as h,pathlib as P;bad=[k for m in ('v3/declarations/step-B/manifest.json','v3/declarations/manifest.json') for s in ('files','bound_code','owner_documents') for k,v in (json.load(open(m)).get(s) or {}).items() if h.sha256(P.Path(k).read_bytes()).hexdigest()!=v];print(bad or 'ok')"
```

Bulk evidence (1486 files, 266 MB: served tables, raw draws, checkpoints, logs, `cell.json` and receipts) is not
committed; [bulk-archive.json](bulk-archive.json) lists each sha256. To reproduce, copy this directory outside the
repository (runners write `v3/runs/` and `v3/logs/`) and put a clean checkout of `03ab6ad13` at the `MASTER` path in
`v3/lib/common.py`; the code never edits it. Four `v3/tests/test_tables.py` parity tests import code outside this
report, so they error in a clean copy.

```
export MASTER=<MASTER path in v3/lib/common.py>; export PYTHONPATH=$MASTER PYTHONDONTWRITEBYTECODE=1
P="uv run --no-project --with-editable $MASTER --with scipy --with pytest --with matplotlib --with pillow python -B"
$P v3/declarations/make_declarations.py --check  # ok
$P -m pytest -p no:cacheprovider v3/tests -q      # 402 pass in the original tree; 398 + 4 errors in a clean copy
$P v3/controls/run_controls.py --tests
$P v3/selection/run_selection.py --workers 6      # all 114 cells
$P v3/lib/score_cells.py && $P v3/lib/board_v3.py --records v3/selection/records.json --md leaderboard.md --json leaderboard.json
```

## Known gaps in the archived code

The hash-bound code is published as it ran. No gap affected the result (`cell.json` and receipt checks use bulk files):

| Gap | Check against the records |
|---|---|
| `v3/lib/common.py` hard-codes the master path | all 114 `cell.json` record `master_commit` `03ab6ad13` |
| scorer does not check cards against the frozen-card manifest | all 16 manifest entries match |
| scorer does not check receipt seed or update budget | all 114 cells: seed 0, budget r8a 1200 / g1d 1000 / hold 2400 |
| missing digests pass | all 70 scored cells `shas_verified=3`; `receipt_metric_mismatches` empty in all 114 |
| `run_h1.py` takes its lock before reading the selection | H1 never ran; no lock exists |
| selection exits 0 on NO_CELL | all 114 cells present |

# Placement target table: capability build receipts (2026-12-16)

Capability: `t4_nash_v3_placement` = `t4_nash_v3` + the opt-in recipe-owned placement target table
(fit mode). Fields, the declared delta and the measured scope are in
[docs/api.md](../../../docs/api.md#placement-target-table). Forge declaration:
[idea](../../../configs/forge/ideas/placement-target-table-v1.json) and
[study](../../../configs/forge/studies/placement-target-table-v1-study.json).

Status: **declared, not qualified.** The Tier-1 screen of the study has not run. Nothing here is
qualification evidence or a board entry.

## Numerics-freeze anchors (diagnostic, CPU, seed 0, torch 2.15.0, final code commit `9b040938d`)

All 8 cells reproduce their references hash-for-hash, 25/25 checks each ([anchors.json](anchors.json)). An
earlier run at `5e53bb235` was also 8/8 equal:

| Task | Recipe | Reference | Hashes equal | Dev-loop verdict |
| --- | --- | --- | --- | --- |
| ring8 exact | `t4_nash_v3_placement` | design B dev cell `389cb886d` | 25/25 `table_sha256` | PASS 5/5, worst e .621 |
| g1d | `t4_nash_v3_placement` | design B dev cell `389cb886d` | 25/25 `draws_sha256` | PASS 5/5, robust LCB .9946 |
| ring8 exact | `t4_nash_v3`, `minimal`, `unified_v20` | v3 cells, master 0.18.1 `03ab6ad13` | 25/25 each | FAIL (unchanged) |
| g1d | `t4_nash_v3`, `unified_v20` / `minimal` | v3 cells, master 0.18.1 `03ab6ad13` | 25/25 each | PASS / FAIL (unchanged) |

The verdicts are dev-loop diagnostics on tasks the configuration was selected on (15 ring8 + 3 g1d
configurations, seed 0). They are not v4 selection evidence and do not replace any recorded result.
Receipts and actual-training GIFs of the two placement cells:
[ring8 receipt](ring8-receipt.json), [ring8 GIF](../../../docs/media/placement-target-table/ring8-goal.gif),
[g1d receipt](g1d-receipt.json), [g1d GIF](../../../docs/media/placement-target-table/g1d-goal.gif)
(GIFs live under `docs/media`: `reports/` bans new binaries). [manifest.json](manifest.json) binds every file by
sha256.

## Known weaknesses (declared, not tuned away)

- Selection-contaminated on ring8 and g1d; the 1-D line host (H1) is the only untouched check.
- Unequal optimizer-step budget: 16 extra Adam steps on G and prior rows per update.
- Passes only in the annealed tail; the anneal is bound to `total_steps` and `lr_anneal_start=.6`.
- The radial step assumes isotropic modes; recipe-owned mean shift finds the modes.
- On MoG priors the table places kernel centres; unmeasured above sigma .025 (the study's prediction).
- CPU only. FIFO wrap, d > 2, CUDA bf16 and the zero-sigma 1-D table host are unmeasured as tasks
  (the 1-D zero-sigma path is covered by a plumbing test only).

## Durable finding from the archived pullback design (A)

The `unified_v14`..`unified_v20` pullback predicate is false on zero-sigma and 1-D table hosts, so those
presets never ran their pullback on ring8 or g1d. Any v3 ring8/g1d result for these presets measures the
recipe without its pullback. Design A is archived byte for byte outside Git (branch
`gabehamilton/placement-proto-a`, `dev/A-pullback/`). [problems.md](../problems.md) is generated from
`problem-definitions.json`, which accepts only full-suite Forge tasks, so the finding is recorded here.

## Prior evidence

[evidence.json](evidence.json) summarizes the source-bound motivation (v3 NO_COMPETENT selection,
free-atom feasibility, design B dev cells) with the sha256 of each original. It is
`motivation_only` input to the study.

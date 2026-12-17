# DECISION: placement capability to build (2026-12-16)

Inputs read: `../BRIEF.md`, `DESIGN-BRIEF.md`, `../understand/*.md`, `A-pullback.md`, `B-target-table.md`,
`judge-evidence.md`, `judge-compliance.md`; branch code at A `78ea47af0`, B `389cb886d`. Nothing was run or modified.
O = `outputs/competent-baseline`, W = `work`.

## 1. Decision

**Build design B (`t4_nash_v3_placement`, recipe-owned seen-data target table, fit mode) as the declared capability.
No merge with A. The build is conditional on owner decision D1 (fit-mode adjudication); H1 must not run before D1 is
recorded.**

| | A `unified_v19_quantile` | B `t4_nash_v3_placement` |
|---|---|---|
| ring8 exact (5 terminal checks) | FAIL 3/5, KS .0468/.0367 at 1000/1050, steady .032 vs .0366 | PASS 5/5, worst e .621, KS .0242-.0265 |
| g1d robust | PASS, LCB .9337 (base .9812) | PASS, LCB .9946 (base .9921) |
| flag-off anchors vs v3 | 25/25 both tasks | 25/25 both tasks |
| re-scored by judge | confirmed (as a FAIL) | confirmed |
| structure | v19-only, needs v19 ledger, silent fall-through paths | freestanding module, generic G path only |

Reasons:
1. B is the only candidate that meets both gating identities. A is a clean faithful FAIL and its own analysis says
   passing needs an LR anneal/settle phase, i.e. another mechanism and another ring8 tuning round.
2. B's pass is a neighbourhood, not a point: fit steps 4 and 16, lr 3e-3 and 1e-2 all pass (KS .0265-.0274); K=1 fails.
3. B is the simpler capability: one new module (242 lines) and one hook, no dependence on the 30k-line unified family.
4. A merge (A's affine/elliptical targets inside B's table) would change the measured table numerics. That voids
   the pass and adds a further ring8-selected configuration. It is deferred to a possible v2 idea, to be opened only
   if H1 or an anisotropic task shows the isotropic radial step is the limit.

What the claim may say if v4 passes: "a declared recipe mechanism places the served rows at seen-data quantile
targets; within-mode placement is determined by the recipe's own annealed regression fit, not by the adversarial
loss." It may not say the GAN loss learned the placement (loss mode is a faithful FAIL, configs #2-#7).

Known weaknesses carried into the build (must appear in the idea, readout and board, not be fixed by tuning):
- Selection-contaminated on ring8 (15 configs, seed 0) and g1d (3 configs). H1 is the only untouched evidence.
- Unequal optimizer-step budget: 16 extra Adam steps on G and prior rows per update (19,200 in 1200 updates).
- Passes only in the annealed tail: 6/24 checks pass; anneal is bound to `total_steps` and base `lr_anneal_start=.6`.
- Radial step assumes isotropic modes and matches the gate's own statistic; mean shift is recipe-owned mode finding.
- On MoG priors the table places kernel CENTRES at data quantiles; the served law is that plus the pushed kernel.
  Fine at g1d-v3 sigma .025; unmeasured at larger sigma (used as the Forge study prediction, section 6).
- CPU only. FIFO wrap, d > 2, CUDA bf16, zero-sigma 1-D table (the H1 host shape) are unmeasured.
- ring8-hold (2400 updates): the host sets `total_steps=2400`, so the anneal starts at 1440 and the update-1200
  prerequisite will probably be PREREQ_FAIL (unmeasured, non-gating). The FIFO also wraps at update 2048 there.

A is archived as diagnostic evidence, byte for byte, under `dev/A-pullback/` and branch `gabehamilton/placement-proto-a`.
Its durable finding goes to `reports/forge/problems.md`: the unified_v14..v20 pullback predicate is false on
zero-sigma and 1-D table hosts, so those presets never ran their pullback on ring8 or g1d.

## 2. BUILD SPEC

### 2.1 Branch
- New branch `gabehamilton/placement-target-table` from `389cb886d` (proto-b; base master 0.18.1 `03ab6ad13`). Keeps
  the history that records the continuation bug and its fix. PR from fork `gabehamilton/ParticleGAN` (see D3).
- Invariants for every build commit: `git diff 03ab6ad13 -- benchmarks/ configs/forge/tasks particlegan/init.py` empty.
- **Numerics freeze.** `t4_nash_v3_placement` on the build commit must reproduce the dev cell
  `dev/B-target-table/cells/389cb886d/`: 25/25 ring8 `table_sha256`, 25/25 g1d `draws_sha256`. `t4_nash_v3`,
  `minimal`, `unified_v20` must reproduce the v3 hashes. If a required fix breaks the first anchor, stop and report;
  do not adjust anything to recover it. The only dev-loop runs allowed in the build are these anchors. No new
  configuration is measured on ring8 or g1d.

### 2.2 Recipe fields (defaults = inert; all default-omitted in `to_dict` via `recipe_compat.SEARCH_RECIPE_DEFAULTS`)
| field | default | preset value |
|---|---|---|
| `placement_weight` | 0.0 (off) | 1000.0 |
| `placement_rows` | 0 (all) | 0 |
| `placement_memory` | 524288 | same |
| `placement_directions` | 128 | same |
| `placement_bins` | 8192 | same |
| `placement_inner_steps` | 2 | same |
| `placement_sliced_step` | 1.0 | same |
| `placement_radial_step` | 1.0 | same |
| `placement_anchors` | 64 | same |
| `placement_radial_scale` | 2.0 | same |
| `placement_shifts` | 5 | same |
| `placement_shift_rows` (NEW, replaces module constant `MEAN_SHIFT_ROWS`) | 16384 | same |
| `placement_lr` | 0.0 (loss mode) | 1e-2 (fit mode) |
| `placement_lr_floor` | 1.0 | .01 |
| `placement_fit_steps` | 1 | 16 |

- `placement_shift_rows` keeps the formula `stride = max(1, count // placement_shift_rows)`; positive int.
- Existing validation stays (`recipes.py:873-890`). Add: placement rejected at `Recipe.__post_init__` for any recipe
  whose generator phase is not the generic path (builder derives the static predicate the trainer branches on:
  unified_*/axiom/simplex/wfr families); `ValueError`, not a mid-run `RuntimeError`. Keep the runtime guard
  (`training.py:1673`) as a backstop.
- Keep loss mode (`placement_lr == 0`). It is the measured faithful FAIL and the ablation control; no preset for it.
- No other new field. The fit anneal keeps reading the base `lr_anneal_start` and the run budget; this coupling is
  declared in the delta and pinned by a test.

### 2.3 Preset and declared delta
`t4_nash_v3_placement` = `t4_nash_v3` + `{placement_weight: 1000.0, placement_lr: 1e-2, placement_lr_floor: .01,
placement_fit_steps: 16}`. Declared delta vs `t4_nash_v3` (goes verbatim into `docs/api.md`, the idea's
`changed_factors` and the board cohort label):
1. Recipe-owned seen-data store (all-seen directional histograms, FIFO of the last 524288 real rows, moments) fed
   only by each update's critic batch and, when distinct, generator batch.
2. Recipe-owned target table T, one row per prior row (MoG: per kernel centre), moved twice per update by sliced
   midpoint-quantile matching and, for output dim >= 2, a local radial quantile step around mean-shifted anchors.
3. After the base generator step: 16 Adam(.9, .999) iterations on `1000 * mean_k |G(c_k) - T_k|^2 / s^2` over all G
   parameters and trainable prior rows, lr 1e-2, cosine to .01 after `lr_anneal_start` (.6) of `total_steps`.
4. The fit is outside the base thermal, trust-band and peak-RMS controllers, evaluates `G.forward` on the clean
   fp32 map (the served function; no training autocast, no top-level G hooks), and does not report its row moves to
   `policy.observe_sampled_rows`.
5. One new RNG stream (anchor draws, `seed + 10`). Optimizer-step budget per update: base + 16.
Nothing else differs (test: `to_dict` diff equals exactly these four fields plus `name`).

### 2.4 Hook points (as on `389cb886d`; keep)
- `particlegan/placement.py`: `PlacementTable` (store, table moves, `variance`, checkpoint).
- `particlegan/training.py`: construction `:816-829`; helpers `:831-879`; loss-mode term in the generic G phase
  `:1572-1575`; fit-mode call after `opt_g.step()` / `after_generator_step()` and before `finish_step()` `:1671-1672`;
  guard `:1673`; result key `placement` `:1690`; checkpoint `:1791`, `:1947`, `:1999`.
- Add to the step result (and so to receipts): `placement_rows` (rows placed), `placement_anchors_used`,
  `placement_wrapped` (count > memory). These feed the semantic controls; they must not change numerics.
- Forge: `boundaries.py` ownership (add `placement_shift_rows`), `techniques.py` mechanism `placement_target_table`,
  `planning.py` `without_default_additions` call sites, `tests/conftest.py` archived-scope dict, and
  `api.py:task_policy_blockers`: any task whose host is not a public-trainer vector host with a plain
  ParticlePrior/MoGParticlePrior, or that sets `continuous_policy`, returns BLOCKED with the reason.
- `benchmarks/` stays untouched. Caller-owned loops are covered by the Recipe validation and the Forge blocker.

### 2.5 State, RNG, checkpoint
- Trainer keys, present only when `placement_weight > 0`: `placement` (schema, generator state, count, cursor,
  table, memory[:count], frame, lo, width, hist, moments) and `placement_optimizer` (Adam state; fit mode only).
- Validate before any mutation; reject a checkpoint missing either key, with a schema/capacity/shape mismatch, or
  carrying the keys when the flag is off. Never reconstruct the table or store.
- RNG: one `torch.Generator` at `seed + 10` (trainer streams use +6/+7/+8), consumed only by anchor draws,
  checkpointed in `placement`. Bind it as a named Forge stream only when placement is active; flag-off Forge stream
  options and state digests must be unchanged.
- Flag off: no module import side effects, no state keys, no RNG draws, no optimizer, no result keys.

### 2.6 Required tests (`tests/test_placement.py`, `tests/test_placement_preset.py`; all CPU, seed 0)
1. **Flag-off bit identity, all presets.** For every name in the v3 38-candidate set: `get_recipe(name).to_dict()`
   equals the 0.18.1 value (frozen JSON fixture), and trainer state digests over >= 12 updates on a particle host
   and a MoG host equal those of the `03ab6ad13` checkout (fixture digests generated once from `W/wt-master-0181`).
   Plus the dev anchors of 2.1.
2. **Preset delta.** Only the four declared fields and `name` differ from `t4_nash_v3`; `lr_anneal_start == .6`.
3. **Exact continuation in a fresh process** (save, new interpreter, load, continue; compare G, prior, table, store,
   optimizer and losses bit for bit) for 2-D ParticlePrior, 1-D MoG and 1-D zero-sigma ParticlePrior with z_dim 4, in
   loss and fit mode, each split placed across: first activation (step 0/1), the anneal start (`.6 * total_steps`),
   a FIFO wrap (small `placement_memory`), and a histogram range doubling. Old checkpoints without the keys rejected.
4. **MoG / 1-D behaviour.** 1-D: table reaches the seen midpoint quantiles (existing test); radial step is inactive
   and draws no RNG in 1-D; MoG codes are `means()`; served sampling path untouched. A synthetic 1-D law on a
   zero-sigma table (NOT line3) runs 16 fit-mode updates finite with `placement_rows == 256`. Plumbing only: no gate
   is scored and nothing is tuned on it.
5. **Forbidden fallback / fail-closed.** Non-generic-path recipe + placement raises at `Recipe` construction;
   `continuous_policy` + placement raises; manipulated prior raises at trainer construction; Forge blocker returns
   BLOCKED (not ERROR) for unsupported hosts; the preset's receipt shows `ema_decay 0`, `serve_average 0`,
   birth/death off, `continuous_policy` null, and field values equal to the declared delta.
6. **Semantic controls.** (a) Wrong-target control: replacing the store's data with a shifted/scaled law moves T and
   the served rows to that law (the term follows seen data, not a constant). (b) Damage control: perturbing the
   fitted G or permuting table rows after training worsens the ring8-style synthetic gate. (c) RNG isolation:
   changing `placement_anchors` does not change the critic batch-sequence digest or any trainer stream.
   (d) `G.forward(codes)` equals `policy.generate(codes, sigma=0)` outside a training step for both prior kinds
   on CPU (the fit targets the served function). (e) Target-law blindness: no centre, K, sigma or radius literal in
   `placement.py` (grep test) and the module's only data input is `update(real_batches, generated)`.
7. **Public-API toy test + GIF** per `reports/toy_audit/api_contract/README.md`: `python -m
   benchmarks.toy_audit.api_run --case api-ring8-acquire --recipe t4_nash_v3_placement` and `--case
   api-gaussian1d-acquisition`, full budget, 24 checks, the cases' own pre-declared sampled gates, host `goal.gif`
   rendered from saved observation arrays. Commit compact receipts, final metrics and the two GIFs under
   `reports/forge/placement-target-table-20261216/`; bulk logs, tables and checkpoints stay out of Git.
   Existing historical receipts unchanged byte for byte (hash check in the test).
8. Forge suite: `forge validate`, `test_forge_boundaries`, `test_forge_studies`, `test_forge_api`, tuple-invariance
   tests, `test_leaderboard_index`. The 4 `/proc/meminfo` failures on macOS are environmental; record them as such.

### 2.7 Docs
`docs/api.md`: field paragraph, the declared delta of 2.3, and the scope statement (CPU-measured, vector table
hosts, stationary data law, memory >= rows seen in the measured budget).

## 3. Forge declaration
- Idea `configs/forge/ideas/placement-target-table-v1.json` (schema 3): `parent: "t4-nash-v3"`, `prior_art:
  ["t4-nash-v3"]`, `mechanism_class: "structural"`, `recipe_preset: "t4_nash_v3_placement"`, `recipe_overrides: {}`,
  `execution_path: "public_trainer"`, `requires_capabilities: ["learned_locations", "named_rng", "checkpoint"]`,
  `claim_contract: {sampling_law: "task_declared", schedule: "scheduled", scoring_weights: "live"}`, `api_changes`:
  the files of 2.4, `changed_factors`: the five delta items of 2.3 verbatim, `mechanism_rationale`: the v3
  NO_COMPETENT result, the free-atom feasibility result, loss-mode FAIL, fit-mode dev PASS, with the tuning budget
  (15 ring8 + 3 g1d configs for B; A's 12 cells) and "selected on ring8/g1d seed 0" stated.
- Study `configs/forge/studies/placement-target-table-v1-study.json` (schema 1): `candidate` as above, `control:
  {candidate_id: "t4-nash-v3", task_map: {}}`, `scope: {view: "discriminator_stability", through_tier: 1,
  execution_backend: "cpu"}`, `max_rounds: 1`, standard `terminal_rules`.
  - Hypothesis: adding the placement table to t4_nash_v3 does not break a MoG host with a wider kernel than g1d-v3.
  - Prediction: `{task_id: "gaussian1d_smoke", metric: "cdf_ks", op: "<=", phase: "final", threshold: 0.05}`;
    falsifier: the same with `>`.
  - Competing explanation: the table places kernel centres at data quantiles, so with sigma .1 the served law is
    over-dispersed and the task fails where the control passes; that would bound the capability to atom/narrow-kernel
    hosts rather than refute placement on tables.
  - `prior_evidence` (`use: "motivation_only"`): v3 `selection/records.json`, B dev cells `389cb886d`, feasibility sim.
- Builder confirms the task id and resolved recipe with `forge plan placement-target-table-v1 --study
  placement-target-table-v1-study --show-boundaries` (must show READY and the BLOCKED tasks by name), then `forge
  run ... --gpus cpu`, `forge logs --follow`, and a `forge readout` whatever the outcome, then `forge compile
  --summaries-only`, `forge compile --check`, `forge validate`.
- Scope of the Forge result: screen only (calibration is provisional). BLOCKED Tier-1 tasks are not FAILs and are
  not filled from other cohorts. The exact ring8/g1d/H1 verdicts come from v4 (section 4) and are cited in the
  readout as research-diagnostic scope. Update `reports/forge/technique-inventory.md` and the single current
  leaderboard for this goal (`O/leaderboard.md`, regenerated from v4 records; v3 board preserved as superseded).

## 4. Official selection plan (v4)
Order is fixed: build + tests -> D1 recorded -> v4 freeze -> v4 selection -> H1 once.

1. **Freeze (`O/v4/declarations/`, before any official cell).**
   - The four v3 cards copied byte for byte (sha equal to the v3 step-C manifest). Thresholds, evaluators, witness
     and admission are not re-derived. Task identity ids are unchanged; the new evidence identity set is the v4
     manifest: build commit, source digest of `particlegan/`, `benchmarks/toy_audit/`, `experiments/forge/`, card shas,
     candidate set, policy.
   - Candidate field: the 38 v3 candidates plus `t4_nash_v3_placement` (39). The v3 cells of the 38 are carried by
     reference with their original source label (`03ab6ad13`), not rerun and not rewritten. Their validity on the
     build source is bound by test 2.6-1 and the anchors.
   - Cohort labels on the new candidate: `selection_contaminated: ring8 (15 configs), g1d (3 configs)`,
     `optimizer_budget: base + 16 steps/update`, `mechanism: placement_target_table (fit mode)`.
   - Selection rule unchanged from `v3/SPEC-A.md` 5.2 (competent iff ring8-acquire exact sustained PASS and g1d-v3
     robust PASS; then undominated, smallest max v1, DEFAULT_RECIPE, name).
   - Runners: `v3/run/*.py` and `v3/lib/*` copied to `O/v4` with one change, the source root (the dev harness
     already shows this swap is bit-exact). v3 stays read-only.
2. **Selection (seed 0, CPU, one run per cell, logs one JSON line per event under `O/v4/logs/`).**
   - New cells: `t4_nash_v3_placement` x {ring8-acquire-exact, gaussian1d-v3, ring8-hold-exact (non-gating)}.
   - Anchor cells on the build commit: `t4_nash_v3`, `minimal`, `unified_v20` x {ring8 acquire, g1d}; all hashes
     must equal v3, else the v4 set is INVALID and nothing is scored.
   - Outcome vocabulary kept separate: PASS, numerical FAIL, PREREQ_FAIL, BLOCKED, ERROR, INVALID. No rerun of a
     numerical outcome; a FAIL here is published as the result ("NO_COMPETENT stands; dev pass did not reproduce").
3. **H1 confirmation (`api-line3-shapes-exact`), run once.**
   - Only if exactly the selection rule selects a candidate. Inputs frozen in the v4 manifest before the run: card
     sha, recipe name, build commit, seed 0, CPU. Run through the `run_h1.py` lock.
   - Nobody reads the H1 witness/references or trains on the H1 law before this run. Whatever the outcome
     (PASS, numerical FAIL, ERROR) it is published. An ERROR may be retried only with identical inputs (v3 retry
     rule). No retune-and-rerun: after a FAIL, H1 is spent and a later candidate needs a new holdout.
   - Claim wording on PASS: "competent native baseline at seed 0, confirmed once on H1; screen-level evidence,
     calibration provisional, optimizer budget unequal". Default adoption is not claimed.

## 5. Open owner decisions

**Decision D1 — waiting:** Is B's fit mode (the recipe's own annealed Adam, 16 extra G/prior steps per update,
outside the base controllers) an acceptable declared recipe mechanism for the "competent native baseline" claim?
1. Accept as a declared capability with the unequal-budget and selection labels of section 4 (Recommended) — AGENTS
   forbids hosts adding solvers and requires a public capability, declared delta and own evidence identity; this
   spec provides all three, and H1 is the independent check.
2. Reject fit mode — v3 NO_COMPETENT stands; loss mode and A are the faithful FAILs; a new design round is needed
   (A plus an LR-settle delta is the nearest).

**Decision D2 — waiting:** Are the radial step (isotropy assumption, same statistic as the ring8 gate) and recipe-owned
mean-shift mode finding acceptable inside the capability?
1. Accept, declared (Recommended) — precedent is the streaming quantizer in the t1/unified presets; uses seen data only.
2. Require the affine/elliptical variant from A first — new numerics, new ring8 measurements, pass not guaranteed.

**Decision D3 — waiting:** Branch base and PR target.
1. Build on the `03ab6ad13` lineage, run v4 on that commit, PR from the fork to `develop` (Recommended) — keeps all
   v3 anchors exact; develop differs only by a `_unified_v20/loss.py` fix.
2. Rebase onto `develop` `d2e487676` first — the unified_v20 anchor and carried v3 cell would no longer match.

**Decision D4 — waiting:** Where the exact verdicts live.
1. v4 runners for ring8/g1d/H1, Forge study as declaration plus Tier-1 screen (Recommended).
2. Also create Forge task ids and adapters for ring8-exact and g1d-v3 — more work, changes a view denominator.

**Decision D5 — waiting:** Pre-H1 check of the 1-D zero-sigma table path.
1. Plumbing test only on a synthetic 1-D law, no scoring (Recommended, test 2.6-4).
2. Add one pre-declared scored proxy 1-D table host before H1 — more information, but it becomes a selection task.
3. No pre-check.

**Decision D6 — waiting:** ring8-hold for the new candidate (probable PREREQ_FAIL because the anneal follows the
2400-step budget; FIFO wraps at update 2048).
1. Run it as declared and display the outcome as non-gating (Recommended).
2. Exclude it from v4 for this candidate with a stated reason.

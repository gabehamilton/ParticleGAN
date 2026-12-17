# Placement v2: design (revision r1, 2026-12-17)

Status: design only. Nothing was trained and no code was edited. Revision r0 (the synthesis of attempts A, B and C)
is kept byte for byte as `DESIGN-r0.md` (sha256 `4c78dc14...`). r1 resolves `CRITIQUE.md` C1-C12 and encodes the
orchestrator decisions D1-D4. Section 10 maps every item to the text that resolves it. Scores and grafts: `JUDGE.md`.
Code base: `CK = work/wt-placement-v2`, branch `gabehamilton/placement-v2` @ 6cd36d516. Its tree is identical to
3ca4ab4d4, so the code anchors below hold at both. Paths without a prefix are relative to
`B = outputs/competent-baseline`. Policy: `competent_baseline_v4`. Seed 0 only.
**Barrier log:** `placement/v2/BARRIER-LOG.md` records every barrier disclosure. Append to it; never edit an entry.
A disclosure is not a waiver.

## 0. Do NOT read (information barrier; applies to every v2 builder, tester and dev agent)

Do not read, list, grep, glob, open or import-to-inspect any of these:
- anything under `outputs/competent-baseline/v5/`;
- anything under `outputs/competent-baseline/placement/preh1/`, and any path whose name contains `preh1`;
- any H1 confirmation law or card: files named `line3_law*`, `*h1*`, `run_h1*`, and the v3 confirmation cards;
- the `.context` handoff files;
- the sources of `h1_host`, `run_h1`, `proxy_host`, `exact_eval` and `v4/lib/tables.py`. The proxy runner imports
  some of these; they may execute as frozen code but are never opened. `tables.py` is listed because its docstring
  names the H1 identity (attempt B's disclosure).

Do not search for or infer any held-out 1-D law. Exclude these paths from every search
(`grep --exclude-dir`, explicit file lists). If a step cannot be done without opening one of them, the step is
**BLOCKED**: stop and hand it to the orchestrator.

Allowed inputs: the placement code, the v4 records for ring8, g1d and the v4 1-D proxy, `v4/lib/proxy_law.py`, the
v4 proxy card, `MAP.md`, this file, and the prior design and understand docs. r1 names these control references
explicitly (hashes only): `v4/declarations/step-B/anchors.json`, the v3 control cells
`v3/runs/{api-ring8-acquire-exact,api-gaussian1d-acquisition-v3}/t4_nash_v3/`, `v4/selection/records.json`,
`v4/run/run_proxy.py` (already read by MAP) and `placement/understand/dev-proto/`.

Runtime rule (D4). Barrier-named modules execute only inside the proxy child process in 6.2. That process writes
its stdout and stderr to `placement/v2/dev/logs/private/`. Dev agents never read that directory. Only the
orchestrator does, and it records anything barrier-relevant in the barrier log.

## 1. Hypothesis and labels

- **Hypothesis.** The step-1200 proxy miss is fit residual (G(c) != T), caused by the fit lr falling below what is
  needed to cancel the base's per-update push. Evidence:
  - In 1-D, the replayed target T_t scores mix_ks .0033-.0037 in the terminal window, while the served rows score
    .0233 (attempt B, `scripts/b_replay_proxy.*`).
  - The proxy is U-shaped in the fit scale: best at .1-.5, rigid shifts at 1, drift below about .04 (MAP b).
  - The residual first appears as a wider spread of the narrow-row residual. Its spread S (6.5) is .016 at 1000
    and 1050, then .025, .052 and .117 at 1100-1200. The residual rms stays at .0072-.0091 through 1150
    (`scripts/r1_m1_table.*`).
- **Not established.** The cause is a correlation on one trajectory (Spearman -.83, n = 6), and the base lr was not
  ablated. Arm BA and the telemetry address this (section 6).
  - The hold changes only the G and prior updates. In both 1-D and 2-D, T depends only on the seen rows, the
    activation table and the anchor stream (`placement.py:195-212`). G does not enter after activation.
  - So T_t is identical across C0, V2P, V2G and BA (K1(c)), and any change in the served rows is a change in fit
    residual.
- **Labels.** `api-ring8-acquire-exact`, `api-gaussian1d-acquisition-v3` and `api-line1d-proxy-exact` are all
  `selection_contaminated` for v2. The only clean checks are the owner's fresh pre-registered 1-D identity and H1.
  This design never runs on either.
- **Power (C3).** A V2P proxy pass is labelled "consistent, low power". Suppose the v4 1200 miss were path noise:
  a perturbed path would still pass the three changed checks with probability about .7, so a pass has a likelihood
  ratio near 1.4. The stronger pre-registered evidence is the dose response M1-dose (6.5). Adoption rests on the
  fresh identity.
- **Out of scope, declared.** The early window is not targeted: ring8 checks 700-950 and the proxy's full-lr
  excursions stay. The ring8 dev pass count is expected to stay near 6/24.

## 2. Declared delta

Preset **`t4_nash_v3_placement_v2`** = `t4_nash_v3_placement` + `{placement_lr_hold: 0.22, placement_radial_centred: true}`.
The `to_dict()` difference from the v4 preset is exactly
`{name, placement_lr_hold: 0.22, placement_radial_centred: true}` (D2).

| item | v4 (`t4_nash_v3_placement`) | v2 (`t4_nash_v3_placement_v2`) | kind |
|---|---|---|---|
| fit Adam lr at completed update k | `1e-2 * cos(k)` | `1e-2 * max(cos(k), placement_lr_hold)` | recipe field |
| `cos(k)` | `learning_rate_scale(k, total_steps, lr_anneal_start=.6, placement_lr_floor=.01)` | unchanged | |
| `placement_lr_hold` (new) | 0.0 (default, omitted from `to_dict`) | **0.22** (.10 only by the rule in 6.6) | recipe field |
| `placement_radial_centred` (new) | False (default, omitted from `to_dict`); the v4 `_radial` runs byte for byte | **True** | recipe field |
| radial distance arithmetic (2-D and up) | float32 expanded form on raw coordinates | the same form on coordinates centred at the quantized seen-data origin `o` (3.2). `o = 0` on ring8 (predicted), which gives the v4 path | consequence of the field |
| table packet | schema 1, no update count | schema 2 with `updates`; schema 1 refused | capability revision **r2** (code level, every placement recipe) |
| lowest fit lr | 1.001e-4 at update 1199 | 2.2e-3 from update 1054 of 1200 (879 of 1000) | consequence |
| fit budget | base + 16 Adam steps per update | identical (19,200 fit steps per 1200 updates) | |
| other placement fields, base lrs, architecture, data law, batch stream, update budget, eval cadence, RNG streams | v4 | identical | |

**Placement revision r2** names this code revision: the schema-2 packet for every placement recipe, plus the two
new fields, which are inert at their defaults. Every cell receipt and the Forge idea record
`placement_revision: "r2"` and `placement_schema: 2`. That way no receipt can be read as v1 evidence by name
alone (C8).

Why .22 (C9). The value is chosen near a nominal parity estimate. It is not derived as a threshold.
- The fit moves each reached parameter by about `16 * 1e-2 * scale` per update. The base moves G at about .0135 and
  the prior rows at about .0351 (`prior_lr_mult` 2.6). Nominal parity with the faster group is scale .219; with G
  only it is .084, so the dose arm uses .10.
- The estimate ignores Adam normalisation. Base betas are (0, .999). The fit Adam uses (.9, .999) and keeps its
  second moment, so its effective step shrinks with the residual.
- v4 itself passed at scales .114 and .037 (mix_ks .0104 and .0148), so .219 and .084 are not thresholds. v4 passed
  ring8 (.0252) and the proxy (.0087) at scale .233. The value remains labelled as selected on contaminated tasks.

Prefix identity (verified arithmetic; obs step s uses the scale of update s-1):
- Hold .22: v2 equals v4 for update indices k <= 1053, i.e. post-update steps <= 1054 (total 1000: k <= 878, steps
  <= 879). Checks 1000 and 1050 (g1d 834, 875) are unchanged. Checks 1100, 1150 and 1200 (g1d 917, 959, 1000) can
  change.
- Hold .10: k <= 1106, i.e. steps <= 1107 (g1d k <= 922, steps <= 923). Checks up to 1100 (g1d 917) are unchanged.
- On ring8 these identities also require a zero origin (3.2, K1).

Rejected:
- Raising `placement_lr_floor`. It diverges at update 721 and puts ring8's check 1000 at scale .44-.51, next to its
  fail zone at .54.
- A separate anneal start.
- Annealing the base lrs as the candidate (a base-recipe change).
- A lower peak fit lr.
- EMA serving (a different serving contract).
- Gauss-Newton projection (attempt B). It is a different mechanism that needs its own owner decision.
- Unconditional centring (r0). Gating it (D2) leaves the v4 preset untouched by construction.

## 3. Implementation plan

The branch `gabehamilton/placement-v2` already exists in worktree `work/wt-placement-v2` at 6cd36d516, whose tree
is identical to 3ca4ab4d4. Its first delta commit 669b164f1 carries the pre-H1 freeze trailers
(`Preh1-Freeze-Receipt`, `Preh1-Barrier: attested`).
- Never rewrite, amend, rebase or squash existing commits. Add new commits on top.
- Before the first build commit, record HEAD and a clean `git status --porcelain`.
- Do not push.
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

### 3.1 Recipe fields (hold and centring)
- `particlegan/recipes.py:63-67`: register `placement_lr_hold=0.0` and `placement_radial_centred=False` in the
  default-additions registry. Both are omitted from `to_dict()` at their defaults.
- `recipes.py:231-236`: add both fields after `placement_lr_floor`. Comment each with its rule: the clamp formula,
  and "centre `_radial` on the quantized seen-data origin".
- `recipes.py:891-911`: validate. Each of these raises `ValueError`:
  - hold not a finite float in [0, 1];
  - hold > 0 with `placement_lr == 0` (loss mode has no fit lr);
  - `0 < hold <= placement_lr_floor` (the hold would never engage);
  - `placement_radial_centred` not a `bool`;
  - `placement_radial_centred` True with `placement_weight == 0`. Centring needs placement mode. It is inert in
    1-D, which is allowed.
- `recipes.py`, after `learning_rate_scale` (:4140-4150): add the pure function

  ```python
  def placement_lr_scale(recipe, completed_steps):
      return max(learning_rate_scale(completed_steps, recipe.total_steps, recipe.lr_anneal_start,
                                     recipe.placement_lr_floor), recipe.placement_lr_hold)
  ```
- `particlegan/training.py:892-893`: `scale = placement_lr_scale(self.recipe, self.completed_steps)`.
- `training.py:833-838`: pass `centred=recipe.placement_radial_centred` to `PlacementTable`.
- `recipes.py` after :3841: add the preset
  `{**presets["t4_nash_v3_placement"], "placement_lr_hold": 0.22, "placement_radial_centred": True}`.
  Comment it with the delta and the selection label.
- Registries (add both names): `experiments/forge/boundaries.py:67-71`; `experiments/forge/planning.py:335, 519, 690`;
  `tests/conftest.py:108-121`; the addition tuples at `tests/test_forge_configuration_search.py:542`,
  `test_atlas_prior_swap.py:327`, `test_swappable_priors.py:212`, `test_forge_hostprofiles.py:39`,
  `test_loss_surprise.py:157`. `techniques.py:382` already covers the `placement_` prefix.
- `docs/api.md:1395, 1424-1446`: preset row, both fields, amended delta item 3, and revision r2.
- No new trainer result keys. Telemetry stays in the dev wrapper, so results digests do not move.

### 3.2 Radial centring, gated (finding 4957764114; D2)
When `placement_radial_centred` is True, centre the radial step on the quantized seen-data origin
`o = s * round(m / s)`, per coordinate. `m` is the seen mean and `s = sqrt(variance())`, both from the checkpointed
float64 `moments`. There is no new state and no RNG draw.
- `particlegan/placement.py`: `PlacementTable(..., centred: bool = False)`. Add `_origin()` (near :127-132),
  returning a float64 `(dim,)` tensor.
- `placement.py:143-161`, at the top of `_radial`:
  - only if `self.centred`: compute `o32 = self._origin().to(torch.float32)` and `shift = bool(o32.any())`;
  - if `shift`, set `Y = Y - o32`. The anchors, `y_sq`, the mean shift and the histogram distances then run
    unchanged on the centred rows.
  - With `centred` False no origin is computed, and the v4 code runs byte for byte.
- `placement.py:166`: if `shift`, add `o32.double()` back to the anchors before the float64 table distances.
- Binding. The flag is a recipe field, so the trainer checkpoint's recipe check (`training.py:1884-1890`) binds it.
  The packet gets no key for it, so v4-preset state digests move only through schema 2.
- Property. `o` is exactly zero whenever `|m_j| < s/2` on every coordinate, and the v4 path is then taken
  structurally.
  - On ring8, the stored v4 memory gives max `|m|/s` = .071 over all 1200 updates (`critique-scripts/crit_origin.py`).
    The v2 ring8 path is therefore predicted identical to the hold-only path.
  - The same is predicted for `particle2d`. This is unmeasured before build (C12) and covered by test 10.
  - Under a translation t, the rounding error is bounded by `eps32 * (extent + s/2)^2` instead of `eps32 * |t|^2`.
- Inactive in 1-D (`:208`), so the proxy and g1d are untouched.
- The v4 preset is untouched by construction:
  - its resolved-recipe sha256 stays `a935fcc2...` on the 1200-step tasks and `ce816c59...` on g1d;
  - every flag-on results digest stays fixed, and state digests move only through schema 2 (tests 1, 11 and 13).
  - If any of this fails, the implementation is INVALID; fix it before any dev cell.
- Runtime check, which replaces r0's build-time fallback. K1 asserts that the ring8 origin is zero at every update
  of V2P and V2G. If it is not, the path is not re-rolled silently:
  - the conditional isolation arm R1 (v4 + `placement_radial_centred=True`, ring8) runs;
  - the V2P and V2G ring8 cells are labelled `centring_active` and referenced to R1 (6.3).
  - The fix is never dropped to rescue ring8.

### 3.3 Update counter in the table packet (capability revision r2, every placement recipe)
- `placement.py:37`: `SCHEMA = 2`. `:79`: `self.updates = 0`. `update()` (:195-212): `self.updates += 1`.
- `state_dict` (:215-221): add `"updates"` to the always-present keys. `load_state_dict` (:254-265) restores it.
- `check_state(state, *, rows=None, updates=None)` (:223-252):
  - require the key, as a non-negative `int`;
  - the table is present iff `updates > 0`;
  - refuse `state["updates"] != updates` ("placement table packet is from another update");
  - refuse schema 1 ("schema 1 predates the update counter; incompatible"). There is no migration.
- `training.py:1991`: pass `updates=steps`.
- `experiments/forge/adapters.py:782-787`: the hook asserts `trainer._placement.updates == completed_steps`.
- All schema-1 checkpoints, including the v4 `final-state.pt` files, are refused on the v2 checkout by design.
  `pr3/repro/load_v4_final_states.py` stays bound to 3ca4ab4d4; note this in its README.

### 3.4 Forge source revision of `mixed_derivative_r1r2` (D3)
The edit moves the sha256 of `particlegan/training.py` off the task pin `9cb66908ab38e7c7b85ed8c94c8b05668bcab05d1f5b4fe7ad4bbe8474aa41c5`
(`configs/forge/tasks/mixed_derivative_r1r2.json:89`). In the commit that changes `training.py`:
- set the pin to the new sha256;
- write `reports/forge/mixed-derivative-fidelity/SOURCE-REVISION-20261217.md`, modeled on
  `SOURCE-REVISION-20261216.md` (which stays byte for byte). It must:
  - name the old pin `9cb66908...` and the new pin;
  - name the cause: the placement v2 fields and the schema-2 packet;
  - say this is a new source revision of the task, not new evidence;
  - say `receipt.json` and `README.md` are unchanged and remain bound to source `b9aa2691c`;
  - say the R1/R2 fidelity of the new source is unmeasured until the task is rerun, and that flag-off identity does
    not substitute for it;
- then run `python -m experiments.forge compile --summaries-only` and `python -m experiments.forge compile --check`.

## 4. Tests (CPU, seed 0)

Preset and schedule:
1. v2 `to_dict()` minus v4 = `{name, placement_lr_hold: .22, placement_radial_centred: True}`. The v4 preset test
   (`test_placement_preset.py:24`) is unchanged. The v4 preset dict equals a frozen JSON, so recipe sha `a935fcc2...`
   holds (and `ce816c59...` at total 1000).
2. Validation fails closed for the five cases in 3.1.
3. `placement_lr_scale(v2, k) == placement_lr_scale(v4, k)` exactly for k <= 1053 (878), and `== .22` after.
   Wrong-formula control: a monkeypatched floor-rescaled schedule (`placement_lr_floor=.22`) must fail this test.
4. On a host with total 16, the applied Adam lr equals `1e-2 * placement_lr_scale(recipe, k)` at every update,
   `lrs[14] > 2.2e-3` and `lrs[15] == 1e-2 * .22`. The base optimizer group lrs are identical between v4 and v2.
5. v2 and v4 state digests are equal after updates 0-14 and differ after update 15 (`particle2d`, total 16).

Packet and continuation:
6. `state["placement"]["updates"] == completed_steps` at every save.
   - A same-activation packet from another update is refused (pairs (2,1) and (1,2)), and so is a schema-1 packet.
     Refusal happens before mutation (the trainer state digest is unchanged).
   - Trainer state keys equal v4's plus `updates`.
   - The recipe check refuses a v2 (centred) checkpoint in a trainer with `placement_radial_centred=False`, and the
     reverse.
7. Fresh-process continuation with the v2 preset. Spec `{updates 16, total_steps 16, memory 150, scale_from 6,
   splits (0, 2, 5, 9, 14, 15)}`.
   - Hosts: `particle2d`, `line1d`, `mog1d`, and **`particle2d_shift`** (C6). `particle2d_shift` is the `particle2d`
     batches plus an offset that is (0, 0) for updates 0-5 and `(3*s0, 3*s0)` from update 6, where `s0` is the
     pooled sd of the untranslated `particle2d` data.
   - Arithmetic: cumulative `m/s` crosses .5 near update 8-9 and stays below 1.5 through 16. The test asserts that
     `_origin()` is zero at split 5 and non-zero at split 14, so a flip and the `shift` branch are both crossed
     between splits. If the assertion fails, the builder moves the offset's start update. That is a fixture choice
     made before any dev cell.
   - The run crosses activation, FIFO wrap, range doubling, anneal start (10), hold engagement (15) and, on
     `particle2d_shift`, the origin flip.
   - A new interpreter must reproduce the state and results digests. The existing v4 continuation test stays.
8. Import order: a fresh process that imports `particlegan.placement` before `particlegan.training` gives the same
   v2 digest.

Radial:
9. Translated narrow mode (the f6 probe) with `centred=True`: `max|radial(x+t) - t - radial(x)| <= 2e-3` for
   t in {10, 1000}. Record that 3ca4ab4d4 (and `centred=False`) gives .020 at t = 1000.
   - The 2e-3 tolerance is a pre-build prediction and is unmeasured (C12). It is fixed now and never relaxed.
   - A failure stops the build as an INVALID implementation and is reported to the orchestrator. The tolerance is
     not retuned.
10. With `centred=True` on the ring law and the `particle2d` batches, `_origin()` is all zeros at every update, and
    `_radial` is bit-identical to a frozen copy of the v4 `_radial` kept in the test.
11. With `centred=False`, `_radial` is bit-identical to the frozen v4 copy on every input, including the translated
    probe (.020 at t = 1000). This shows the gate is real.
12. Damage control: a wrong centring that does not un-centre the anchors must fail test 9 and still pass test 10.

Pins: tests 13-14 in section 7. Then run `test_placement*.py` and the Forge suite (`forge validate`,
`forge compile --check`). The 4 macOS `/proc/meminfo` failures in `test_forge_studies` are environmental (they
also fail on base).

## 5. Checkpoint and continuation

- New behaviour-changing state: `updates` only.
  - The hold is a pure function of `completed_steps` and the recipe horizon.
  - The origin is a pure function of the checkpointed `moments`.
  - The centring flag is a recipe field bound by the trainer's recipe check.
  - Test 6 asserts the key set.
- Continuation is verified in a fresh process across every activation boundary (test 7). That includes hold
  engagement and, on `particle2d_shift`, an origin flip.
- Old (schema 1) checkpoints are rejected, not reconstructed.
- The cell receipts still record `exact_continuation: False, resume: False` at host level. v2 claims trainer-level
  continuation only.

## 6. Dev protocol (fixed before any v2 run; every dev cell is diagnostic)

### 6.1 Order
1. Build and tests (sections 3, 4 and 7). No training beyond unit tests.
2. Write `placement/v2/dev/ARMS.json` (6.8) and `placement/v2/dev/PREDICTIONS.json` (6.9). Fill only the `<FILL...>`
   fields. Write their sha256 to `placement/v2/dev/SHA256SUMS` and into every `DIAGNOSTIC.json`. Never edit either
   file after that.
3. Phase 0: arms C0 and K.
4. **Gate F (orchestrator).** The owner's fresh pre-registered 1-D identity is frozen and admitted. Status:
   **OPEN** since 2026-12-17T07:18:08Z (the orchestrator holds the receipt). No v2-preset or override cell runs
   unless gate F is open.
5. Phase 1 starts only after K0 passes. It runs all remaining arms in one batch. Then come controls, verdicts,
   mechanism labels and the selection rule. Every arm is scored, even if another fails.

### 6.2 Harness (under `placement/v2/dev/`, outside Git)
Layout:
- `ARMS.json`, `PREDICTIONS.json`, `SHA256SUMS`;
- `run/`;
- `cells/<cell>/`;
- `logs/<cell>.log` (public, tail-able);
- `logs/private/<cell>.log` (orchestrator only);
- `archive/`.

`<cell>` is `<task>__<arm>`, for example `proxy__V2P`. Every cell runs single-threaded on the pinned runtime: the
command in `/tmp/v4-PY.txt` with the dev checkout substituted (Python 3.12, torch 2.15.0). Cells are launched with
`run_in_background`, at most 8 at a time.

- **Write guard (all cells).** The cell process installs a `sys.addaudithook` that refuses any write-mode `open`
  under `v3/`, `v4/` or `v5/`, and exits with code 3. Nothing is ever written under `v4/`.
- **ring8, g1d.** Use the new `run/dev_cell_v2.py`. It applies the same in-memory patches as
  `placement/understand/dev-proto/dev_cell.py`: `common.MASTER`, `MASTER_COMMIT = DEV:<sha>`, and the runners'
  `log_path`, pointed at `cells/<cell>/`. It adds `--set k=v` overrides, applied through the public recipe API so
  recipe validation runs, and installs the telemetry. Scoring uses `dev-proto/dev_score.py`, unchanged. K0
  validates the wrapper.
- **proxy (D4, C2).** The parent `run/dev_proxy_cell.py` launches `python -B run/proxy_child.py <cell> <recipe>
  [--set k=v]` as a **subprocess**, with stdout and stderr redirected to `logs/private/<cell>.log`. The child, in
  order:
  1. sets `sys.tracebacklimit = 0` before any other import;
  2. installs the write guard;
  3. puts the dev checkout first on `sys.path` and asserts that `particlegan.__file__` is inside it (exit code 2 if
     not);
  4. patches in memory `common.MASTER`, `MASTER_COMMIT(_FULL)` (`DEV:<sha>`), the `BOUND_SOURCES` check
     (`run_proxy.py:35`), the log root and the output root (to `cells/<cell>/`);
  5. installs the telemetry;
  6. calls `run_proxy.run(card, out, recipe)` with the frozen card and manifest;
  7. writes `cells/<cell>/child-status.json = {exit, stage}`. `stage` comes from the fixed list
     `[start, guard, checkout, patch, telemetry, run, write, done]`. The file contains no exception text.

  The parent returns only the exit status and the paths of the cell JSON and tables under `cells/<cell>/`.
  - Dev agents never open `logs/private/`.
  - Any other non-zero exit is ERROR, which may be retried once with identical inputs.
  - Exit code 2 or 3 is INVALID harness.
  - If the frozen runner cannot run this way, the proxy cells are BLOCKED (not FAIL), and the orchestrator builds
    the wrapper.
- **Overrides.** Each cell records the requested overrides and the sha256 of the observed `trainer.recipe.to_dict()`.
- **Telemetry.** It is wrapper-side and read-only: `no_grad`, no RNG, no result keys, written by wrapper code only.
  Per update, it records:
  - the step;
  - the applied fit lr and every base group lr, after any gain;
  - per-group displacement (G and prior separately) from the base step and from the fit;
  - `_placement.updates`;
  - on 2-D tasks, `_origin()` and `origin_nonzero`;
  - `T_sha256`: sha256 of T as contiguous float64 bytes;
  - `rows_sha256`: sha256 of the post-fit placed rows `_postprocess(prior, G.forward(codes)).flatten(1)` as
    contiguous float32 bytes;
  - on the proxy, S of the post-fit rows (6.5).

  The proxy telemetry `.npz` stores T and the post-fit rows at every update (about 4.9 MB, local only). Each cell
  log `logs/<cell>.log` gets one JSON line per 10 updates and one per update from 1050
  (`tail -f placement/v2/dev/logs/*.log`).
- **Scorer** `run/score_dev.py`:
  - proxy metrics from `understand/proxy_anatomy.py`, which equals the stored v4 records;
  - the frozen tau read from the v4 proxy card (6.9 `proxy_tau`) and the last-5-of-24 rule;
  - the statistics S, L, m and Smed of 6.5, computed exactly as `design/scripts/r1_m1_table.py`.
  - It imports neither `exact_eval` nor any barrier module. Only the 24 official checks gate.
- **Receipt.** Every cell writes `DIAGNOSTIC.json`: `{diagnostic: true, never_selection_input: true,
  selection_contaminated: [the three task ids], arm, task, overrides_requested, resolved_recipe_sha256, checkout,
  placement_revision: "r2", placement_schema: 2, arms_sha256, predictions_sha256, runtime}`.

### 6.3 Arms (fixed grid; seed 0; one run each; full budget)

| id | recipe (+ overrides) | tasks | check hashes equal to reference through | telemetry equal to C0 through step | purpose | eligible |
|---|---|---|---|---|---|---|
| C0 | `t4_nash_v3_placement` | ring8, g1d, proxy | all 25 vs the v4 cells | (is the reference) | fidelity anchor; v4 telemetry trace | no |
| K | `t4_nash_v3` | ring8, g1d, proxy | all 25 vs K refs (C7): ring8 and g1d are the **v3** cells `v3/runs/<id>/t4_nash_v3/` (fingerprints in `v4/declarations/step-B/anchors.json`); proxy is `v4/runs/api-line1d-proxy-exact/t4_nash_v3/` | n/a | flag-off anchor | no |
| V2P | `t4_nash_v3_placement_v2` (hold .22, centring on) | ring8, g1d, proxy | 1050 (g1d 875) | 1054 (g1d 879) | candidate | yes |
| V2G | v2 + `placement_lr_hold=0.10` | ring8, g1d, proxy | 1100 (g1d 917) | 1107 (g1d 923) | dose arm and fallback | yes |
| BA | v4 + `lr_floor=.01`, `network_lr_floor=.01` | proxy | 700 | 721 | ablation: is the late drift relative to the base lr? | no |
| DW | v2 + `placement_sliced_step=0` | proxy | 0 (init only) | none | damaged target; must FAIL | no |
| R1 (conditional) | v4 + `placement_radial_centred=True` | ring8 | the last check before the first non-zero-origin update | the step before it | isolates centring on ring8 (D2) | no |
| CF (conditional) | v2 preset edited to hold .10 | ring8, g1d, proxy | all 25 vs the V2G dev cells | all, vs V2G | confirms the edited preset (6.6) | n/a |

There are 14 unconditional cells: C0, K, V2P and V2G on all three tasks, plus BA and DW on the proxy (4 ring8,
4 g1d, 6 proxy). Expect about 20 CPU-minutes. R1 adds 1 cell, and only if
triggered. CF adds 3 cells, and only if 6.6 selects .10.
- No other arm, value or seed. An ERROR may be retried once with identical inputs. A numerical outcome is never
  re-run.
- Arm AF (v4 + `placement_lr_floor=1.0`) is **dropped** (C5). In v4, rigid shifts with |m| >= .10 occurred at 5 of
  the 15 full-lr checks. With p = 1/3, "at least 2 of 10" holds by chance with probability .90 (.70 for at least 3,
  .44 for at least 4). AF could not discriminate, and full-lr behaviour is already known from v4.
- R1 runs only if a V2P or V2G ring8 update has a non-zero origin (K1). V2P and V2G ring8 are then compared with
  R1, not C0, through their hold divergence steps (1054 and 1107).
- BA is valid only if telemetry shows that every applied base group lr anneals exactly (6.5 M4). Otherwise it is
  BLOCKED, with no substitute arm.
- If recipe validation refuses DW's override, DW is BLOCKED and the scorer controls in 6.4 stand alone.

### 6.4 Kill criteria and controls
- **K0 INVALID harness.** Stop if, with telemetry on, any of these fails:
  - C0 reproduces the v4 hashes: 25/25 `table_sha256` for ring8 and the proxy, 25/25 `draws_sha256` for g1d.
  - K reproduces its references (C7).
  - C0's telemetry T at the 24 proxy checks equals the offline replay (`scripts/r1_m1_table.py`) exactly.
- **K1 INVALID implementation.** Any of these:
  - (a) An arm's official check hash differs from its reference at a check at or before its "equal through" check
    (6.3).
  - (b) An arm's `rows_sha256` or `T_sha256` differs from C0's at a step at or before its "telemetry equal" step.
  - (c) For V2P, V2G and BA (proxy and g1d), and for ring8 V2P and V2G while the origin is zero, `T_sha256` differs
    from C0's at any update. T does not depend on G after activation (section 1).
  - (d) The applied fit lr is not exactly `1e-2 * placement_lr_scale(recipe, k)` at some update.
  - (e) `_placement.updates != completed_steps` after some update.
  - (f) At some proxy check, `mix_ks(served) <= mix_ks(T) + 0.935 * max_i|served_i - T_i| + 1e-9` fails. Here .935
    is the maximum density of the proxy law. This bound is a theorem, so a violation means the scorer or T is wrong.
    It holds at all 24 v4 checks (`r1_m1_table.out`).

  A non-zero ring8 origin is **not** K1. It triggers R1 (3.2, 6.3) and waives (c) for ring8 from that update on.

  **Re-run rule (C10).** After K1, the fix must be the sole change, made as one commit whose diff is limited to the
  defect. Archive the discarded run with its hashes under `dev/archive/<run-id>/` and list it in
  `dev/INVALID-RUNS.json` (`{run_id, cells, hashes, reason, fix_commit}`). Re-run the whole of Phase 1 (and Phase 0
  if the harness changed). ARMS.json and PREDICTIONS.json are not edited.
- **K2 INVALID controls.** Any of these fails:
  - DW passes all five proxy gates at any of the 24 checks.
  - Re-scoring the v4 tables reproduces the stored verdicts: proxy FAIL with terminal P, P, P, P, F and mix_ks(1200)
    = .0233; ring8 PASS 5/5; g1d LCB .9946.
  - The replayed T_t passes all five proxy gates at all 24 checks, with the **official** split x < -.6 (C11; as in
    `critique-scripts/crit_T.py`). Expected: max mix_ks .0106 (step 50), .0033-.0037 at 1000-1200. The `w1n`
    columns of `scripts/b_replay_proxy.*` use `[:90]` and are not the official w1.
  - `score_dev.py` run on the v4 C0 tables and the replayed T reproduces S, L and m in `scripts/r1_m1_table.json`
    to within 1e-9 at all 24 checks.
  - A +.17 narrow-sd (+.0255) rigid shift of the official narrow rows (x < -.6) of the V2P 1200 table FAILs
    (`comp_w1_rel` or `mix_ks`).
  - Transplanting the v4 1150 and 1200 tables into the V2P cell's last 5 gives FAIL.
  - The v4 ring8 950 table FAILs `max_radial_ks` (.0638).
  - A +.06 sigma shift of the g1d draws FAILs.
  - A row permutation changes no metric (proxy, ring8).
- **K3 numerical FAIL.** Neither V2P nor V2G passes all three tasks. Publish a faithful FAIL with the telemetry. No
  further hold values, schedules or variants in this round.
- BLOCKED, ERROR, TIMEOUT and INVALID are recorded separately from FAIL.

### 6.5 Pre-registered predictions and mechanism statistics (labels only, never gates)
The exact machine form is PREDICTIONS.json (6.9).

**Statistics** (C1). Notation: x is the scored rows, T the target at the same step, `r = x - T` per row and
`sd0 = .15`. N is the official narrow split `{i : x_i < -.6}`.
- `S = std(r[N], ddof=0) / sd0`: the spread of the narrow-row residual.
- `L = (mean r over T-ranks 18..28 - mean r[N]) / sd0`: the rank 18-28 local residual. T-ranks are 0-based in
  ascending T, stable sort, and 11 rows are averaged.
- `m = mean(sort(x[N]) - (-1.5 + sd0 * Phi^-1((i + .5)/|N|))) / sd0`: the rigid narrow shift.
- At the official checks, x is the served table. `Smed` is the median of S over post-update steps 1151-1200, with x
  the telemetry post-fit rows.

The definitions are those of `design/scripts/r1_m1_table.py`.

**Derivation from the v4 proxy (C0) checks** (`r1_m1_table.json`):
- S at 1000-1200 is .016, .016, .025, .052 and .117. At the 7 checks with fit scale .114-.934 (800-1100), S <= .025.
  At the 15 full-lr checks S is .007-.043; the rigid excursions at 150, 450, 550 and 700 give .043, .019, .028 and
  .020.
- The residual rms cannot separate the two failure kinds: it is .0165-.0203 at the excursions and .0200 at 1200.
- |L| <= .020 at all 23 checks from 50 to 1150, and L(1200) = -.087.

Thresholds:
- **θ_S = .040.** It is 1.6x the maximum at scales .114-.934, above 21 of the 22 checks at scale >= .114 (only the
  full-lr excursion at 150, .043, exceeds it), and below both floor checks (.052 and .117).
- **θ_L = .040.** It is 2x the largest |L| from 50 to 1150, and below |L(1200)| = .087.
- **Flat** on a set of checks means S <= .040 and |L| <= .040 at every check in the set. **Rising** means
  otherwise.

C0 facts, used as a K2 control and not as predictions: C0 is rising at {1150, 1200}, with S = .0516 and .1170 and
L(1200) = -.0867.

**M1 (residual shape; replaces r0's rms-ratio M1).**
- V2P is flat at {1100, 1150, 1200}.
- V2G is flat at {1150, 1200}; its 1100 check equals C0's (S .025, L -.005).
- Falsifier: rising at any of these checks.
- r0's rule "a flat residual with rising mix_ks is INVALID" is withdrawn, because it would have flagged v4's own
  1150 check. K1(f) replaces it.

**M1-dose (C3).** `Smed(C0) > Smed(V2G) > Smed(V2P)`, strictly. If the three medians were exchangeable, this order
would arise with probability 1/6. A no-effect world does not predict it.

Per-group fit and base displacements are reported descriptively. They get no threshold, because v4 stored no
per-update displacement and Adam normalisation makes nominal parity a heuristic (C9).

**M2 (morphology and failure kind; C5).**
- Base rate of |m| >= .10 in v4: 5/15 full-lr checks (100, 150, 450, 550, 700), 0/7 at scales .114-.934, and 0/2 at
  the floor.
- Prediction: |m| < .10 at 1100-1200 for V2P and at 1150-1200 for V2G.
- Failure kind of any failing proxy check of V2P, V2G or BA:
  - `rigid` if |m| >= .10 and S <= .040;
  - `shape` if S > .040 or |L| > .040;
  - `other` otherwise.

**M3 (nominal estimate; low power).** Labels from the proxy verdicts:
- V2P PASS and V2G FAIL (at 1150 or 1200): "consistent with the prior-rate estimate (.219)".
- Both PASS: "the G-rate estimate (.084) suffices on this path".
- V2G PASS and V2P FAIL: "non-monotone in hold; neither estimate supported".
- Both FAIL: K3.

**M4 (arm BA; C4).** Predicted PASS under the ratio reading. Only a FAIL is informative.
- A BA FAIL of kind `shape` means "late drift not explained by the fit/base lr ratio".
- A BA PASS is "ambiguous (ratio, lower absolute base noise, or critic lr)". BA anneals the G, D and prior lrs
  together, so the nominal ratio stays at 11.9 against G and 4.6 against the prior.
- Validity, else BLOCKED: at every update, every applied base group lr equals its initial lr times
  `learning_rate_scale(k, 1200, .6, .01)`.
- Coupling check. In `t4_nash_v3` (`lr_control` "mobility", no continuous policy), the schedule at
  `policy.py:671-676` is the only writer of base lrs:
  - `StationarityLR` is off (`policy.py:419-421`);
  - `nash_v3.py` has no lr reference;
  - the KA2, K3P and `GradientPenalty` lr readers belong to other formulations (`recipes.py:2161-2168`).
  - Telemetry records any lr-proportional gain (`training.py:1065-1082`) if it is active.

**Per-task predictions.**
- **Proxy.**
  - V2P: checks 1000 and 1050 equal v4; mix_ks <= .013 at 1100-1200; PASS. Falsifier: any terminal mix_ks above
    .0203687.
  - V2G: PASS. Falsifier: the same.
- **Ring8.** V2P and V2G: `max_radial_ks` <= .030 at 1100-1200, and PASS. Falsifier: any terminal check fails its
  `max_radial_ks` gate. The origin is zero at every update (else R1).
- **g1d.** V2P and V2G: robust LCB >= .99. Falsifier: LCB < .90.

**Interpretation labels.**
- V2P proxy PASS: "consistent, low power".
- With M1 confirmed and M1-dose confirmed: "consistent, dose response shown".
- A gate PASS with M1 falsified: "PASS, mechanism unconfirmed".
- V2P FAIL of kind `shape`: "floor hypothesis refuted at hold .22".
- V2P FAIL of kind `rigid`: "hold too strong on this path (rigid excursion)".

### 6.6 Selection rule (mechanical; D1)
- Hold **.22** if V2P passes all three: ring8 exact sustained 5/5, g1d observed sustained PASS with robust LCB
  >= .90, and proxy exact sustained 5/5.
- Otherwise **.10**, if V2G passes all three. Edit the preset value to .10 in one commit; the delta becomes
  `{name, placement_lr_hold: 0.1, placement_radial_centred: true}`. The 3 CF cells must then reproduce V2G's hashes
  exactly.
- Otherwise none (K3).

The selected value goes forward with these labels:
- `selection_contaminated` for ring8 (B-dev 15 configs, v4, V2P, V2G), g1d (3, v4, V2P, V2G) and the proxy (v4, V2P,
  V2G, BA, DW);
- `optimizer_budget: base + 16/update`;
- `tuning: 2 hold values chosen near nominal parity estimates`;
- `placement_revision: r2`.

### 6.7 After the outcome
- **PASS.**
  - Declare the Forge idea `configs/forge/ideas/placement-target-table-v2.json`, with parent
    `placement-target-table-v1`.
  - Its `changed_factors` are the section 2 delta table verbatim plus `placement_revision: "r2"` and
    `placement_schema: 2` (C8).
  - The rationale carries the v4 FAIL and the labels.
  - Declare a study with v1 as control.
  - Official verdicts come from the next selection, then the fresh 1-D identity, then H1 once.
  - Update `reports/forge/technique-inventory.md`.
  - Dev cells never reach a board; there is one current leaderboard.
- **FAIL.** Publish it with the telemetry reading and the M2 failure kinds. Do not retune.

### 6.8 `placement/v2/dev/ARMS.json` (write exactly this; fill only `<FILL...>`)

```json
{
  "schema": "placement-v2-dev-arms-v1",
  "root": "outputs/competent-baseline",
  "design": {"file": "placement/v2/design/DESIGN.md", "revision": "r1", "sha256": "<FILL: sha256 of DESIGN.md>"},
  "checkout": {"worktree": "work/wt-placement-v2", "branch": "gabehamilton/placement-v2", "commit": "<FILL: full sha of the build HEAD>"},
  "placement_revision": "r2",
  "placement_schema": 2,
  "seed": 0,
  "runtime": {"python": "3.12", "torch": "2.15.0", "device": "cpu", "threads": 1, "max_concurrent": 8, "launcher": "run_in_background"},
  "gate_f": {"status": "OPEN", "at": "2026-12-17T07:18:08Z"},
  "cell_name": "<task>__<arm>",
  "tasks": {
    "ring8": {"identity": "api-ring8-acquire-exact", "total_steps": 1200,
      "checks": [0,50,100,150,200,250,300,350,400,450,500,550,600,650,700,750,800,850,900,950,1000,1050,1100,1150,1200],
      "terminal": [1000,1050,1100,1150,1200], "hash_key": "table_sha256",
      "runner": "placement/v2/dev/run/dev_cell_v2.py", "scorer": "placement/understand/dev-proto/dev_score.py"},
    "g1d": {"identity": "api-gaussian1d-acquisition-v3", "total_steps": 1000,
      "checks": [0,42,84,125,167,209,250,292,334,375,417,459,500,542,584,625,667,709,750,792,834,875,917,959,1000],
      "terminal": [834,875,917,959,1000], "hash_key": "draws_sha256",
      "runner": "placement/v2/dev/run/dev_cell_v2.py", "scorer": "placement/understand/dev-proto/dev_score.py"},
    "proxy": {"identity": "api-line1d-proxy-exact", "total_steps": 1200,
      "checks": [0,50,100,150,200,250,300,350,400,450,500,550,600,650,700,750,800,850,900,950,1000,1050,1100,1150,1200],
      "terminal": [1000,1050,1100,1150,1200], "hash_key": "table_sha256",
      "runner": "placement/v2/dev/run/dev_proxy_cell.py", "scorer": "placement/v2/dev/run/score_dev.py",
      "card": {"path": "v4/declarations/api-line1d-proxy-exact.json", "sha256": "5535d6364131df8754cf3c0343bc17ce641df234892b251b787e32740df8f6f9"},
      "private_log_dir": "placement/v2/dev/logs/private"}
  },
  "references": {
    "C0": {
      "ring8": {"dir": "v4/runs/api-ring8-acquire-exact/t4_nash_v3_placement", "cell_json_sha256": "4f7e6e09126aaac3dd41777b6ee859ef92afed0d86237789d04a7540c533ec1a",
        "hash_file": "exact-tap.json", "hash_file_sha256": "fce271b1ca1b65efddde77fe380afa089467b2c661608d1fec32f2d8f3b072d2", "hash_path": "checks[].table_sha256",
        "data_file_sha256": "4956f467e17db73562acc484a79dddf3eecbda84db6923b2c5891819f1f2b7e8", "resolved_recipe_sha256": "a935fcc23d2c20079a4dfce3f6727bd28c9afa4c774f8fe993ada8d2abe56652"},
      "g1d": {"dir": "v4/runs/api-gaussian1d-acquisition-v3/t4_nash_v3_placement", "cell_json_sha256": "6f8d508b5b507df050bb5941bc1099d4dacfc6ef163dd6557fd6e1314b1c7eb0",
        "hash_file": "raw-draws.json", "hash_file_sha256": "809f68ff30eb0d0de967761b7da4f06011481016233c9ce04aeb6a72ecac455b", "hash_path": "checks[].draws_sha256",
        "data_file_sha256": "55101f809b3397b97a2217ac1f08a5f9d2b7f4f693fff05458b14e581ee0f362", "resolved_recipe_sha256": "ce816c59fa3078963ff5b63295f59d21217640bace4c3a9f5eba0c560f5c838e"},
      "proxy": {"dir": "v4/runs/api-line1d-proxy-exact/t4_nash_v3_placement", "cell_json_sha256": "174158b1c0632e1eb14d1b70eeffcc7d804487d08d569821d15f6f78fa42caf3",
        "hash_file": "exact-tap.json", "hash_file_sha256": "c6bc79acc62432eb1b64625277126a8e6dfb40b044cbe681f1560cc3533e9136", "hash_path": "records[].table_sha256",
        "data_file_sha256": "14252d13ccd0224a2beb8b3ab5bb180e64565fe0898f25179dc65f9f989f2424", "resolved_recipe_sha256": "a935fcc23d2c20079a4dfce3f6727bd28c9afa4c774f8fe993ada8d2abe56652"}
    },
    "K": {
      "ring8": {"dir": "v3/runs/api-ring8-acquire-exact/t4_nash_v3", "cell_json_sha256": "ef579b9d6c3a38161063adef332597aefa397418bc4d090bcccabf6dc0e2451c",
        "fingerprint": {"file": "v4/declarations/step-B/anchors.json", "sha256": "aaa23f314980af04cbb63770204230730a3dcddec0d1334ce162f84cebaaa8a2",
          "select": {"identity": "api-ring8-acquire-exact", "candidate": "t4_nash_v3"}, "hash_path": "fingerprint.checks"},
        "resolved_recipe_sha256": "efffa024fbaa1242d7ccdfef4eecca67775f35e4175d4a546b41c10b17838249"},
      "g1d": {"dir": "v3/runs/api-gaussian1d-acquisition-v3/t4_nash_v3", "cell_json_sha256": "0fc2dce14dd4d67372ac079fdc63f35e3047e071d87cbc5bad73ba9d9bfdf9b8",
        "fingerprint": {"file": "v4/declarations/step-B/anchors.json", "sha256": "aaa23f314980af04cbb63770204230730a3dcddec0d1334ce162f84cebaaa8a2",
          "select": {"identity": "api-gaussian1d-acquisition-v3", "candidate": "t4_nash_v3"}, "hash_path": "fingerprint.checks"},
        "resolved_recipe_sha256": "72893370b6f02c482b8ec85235802c3e678932f18d73c548971baa2bf6795697"},
      "proxy": {"dir": "v4/runs/api-line1d-proxy-exact/t4_nash_v3", "cell_json_sha256": "a385a5b02564141cefe03c3322d484da4ed5ec3533ac3bac5d2c94caaa782c42",
        "hash_file": "exact-tap.json", "hash_file_sha256": "34fe86b4e2390bcac01702a542fbc15c4895dd63ba283d3c615cc8735003f3ca", "hash_path": "records[].table_sha256",
        "data_file_sha256": "d325dcef1f23f1efcc8b91cd6024a77c83ac2f6327c187c2b884d55defe9ce11", "resolved_recipe_sha256": "efffa024fbaa1242d7ccdfef4eecca67775f35e4175d4a546b41c10b17838249"}
    }
  },
  "arms": [
    {"id": "C0", "phase": 0, "recipe": "t4_nash_v3_placement", "overrides": {}, "tasks": ["ring8", "g1d", "proxy"],
     "reference": "C0", "ref_equal_checks_through": {"ring8": 1200, "g1d": 1000, "proxy": 1200},
     "telemetry_equal_C0_through_step": null, "T_chain_equal_C0": null, "eligible": false, "purpose": "fidelity anchor; v4 telemetry trace"},
    {"id": "K", "phase": 0, "recipe": "t4_nash_v3", "overrides": {}, "tasks": ["ring8", "g1d", "proxy"],
     "reference": "K", "ref_equal_checks_through": {"ring8": 1200, "g1d": 1000, "proxy": 1200},
     "telemetry_equal_C0_through_step": null, "T_chain_equal_C0": null, "eligible": false, "purpose": "flag-off anchor"},
    {"id": "V2P", "phase": 1, "recipe": "t4_nash_v3_placement_v2", "overrides": {}, "tasks": ["ring8", "g1d", "proxy"],
     "reference": "C0", "ref_equal_checks_through": {"ring8": 1050, "g1d": 875, "proxy": 1050},
     "telemetry_equal_C0_through_step": {"ring8": 1054, "g1d": 879, "proxy": 1054},
     "T_chain_equal_C0": {"ring8": "while_origin_zero", "g1d": true, "proxy": true}, "eligible": true, "purpose": "candidate: hold 0.22, centring on"},
    {"id": "V2G", "phase": 1, "recipe": "t4_nash_v3_placement_v2", "overrides": {"placement_lr_hold": 0.10}, "tasks": ["ring8", "g1d", "proxy"],
     "reference": "C0", "ref_equal_checks_through": {"ring8": 1100, "g1d": 917, "proxy": 1100},
     "telemetry_equal_C0_through_step": {"ring8": 1107, "g1d": 923, "proxy": 1107},
     "T_chain_equal_C0": {"ring8": "while_origin_zero", "g1d": true, "proxy": true}, "eligible": true, "purpose": "dose arm and fallback: hold 0.10"},
    {"id": "BA", "phase": 1, "recipe": "t4_nash_v3_placement", "overrides": {"lr_floor": 0.01, "network_lr_floor": 0.01}, "tasks": ["proxy"],
     "reference": "C0", "ref_equal_checks_through": {"proxy": 700}, "telemetry_equal_C0_through_step": {"proxy": 721},
     "T_chain_equal_C0": {"proxy": true}, "eligible": false, "purpose": "ablation: base lrs annealed with the fit",
     "validity": "every applied base group lr == initial lr * learning_rate_scale(k, 1200, 0.6, 0.01) at every update, else BLOCKED"},
    {"id": "DW", "phase": 1, "recipe": "t4_nash_v3_placement_v2", "overrides": {"placement_sliced_step": 0.0}, "tasks": ["proxy"],
     "reference": "C0", "ref_equal_checks_through": {"proxy": 0}, "telemetry_equal_C0_through_step": null,
     "T_chain_equal_C0": {"proxy": false}, "eligible": false, "purpose": "damaged target; must FAIL",
     "on_override_refused": "BLOCKED"}
  ],
  "conditional_arms": [
    {"id": "R1", "recipe": "t4_nash_v3_placement", "overrides": {"placement_radial_centred": true}, "tasks": ["ring8"],
     "trigger": "origin_nonzero at any ring8 update of V2P or V2G",
     "reference": "C0", "ref_equal_checks_through": {"ring8": "last check before the first origin_nonzero update"},
     "effect": "V2P and V2G ring8 are labelled centring_active and their K1 (a)-(c) reference becomes R1 through steps 1054 and 1107",
     "eligible": false, "purpose": "isolate the centring on ring8"},
    {"id": "CF", "recipe": "t4_nash_v3_placement_v2", "overrides": {}, "preset_edit": {"placement_lr_hold": 0.10}, "tasks": ["ring8", "g1d", "proxy"],
     "trigger": "6.6 selects 0.10", "reference": "V2G", "ref_equal_checks_through": {"ring8": 1200, "g1d": 1000, "proxy": 1200},
     "telemetry_equal_reference": "all steps", "eligible": false, "purpose": "confirm the edited preset reproduces V2G"}
  ],
  "dropped_arms": [{"id": "AF", "reason": "C5: |m|>=0.10 base rate 5/15 at full lr; P(>=2 of 10)=0.90 by chance"}],
  "rules": {"unconditional_cells": 14, "one_run_per_cell": true, "error_retries": 1, "numerical_reruns": 0,
            "phase1_requires": ["K0 passed", "gate F open"], "no_other_arms_values_or_seeds": true,
            "invalid_rerun": "sole-fix commit; archive under dev/archive/<run-id>/; list in dev/INVALID-RUNS.json; rerun all of Phase 1"}
}
```

### 6.9 `placement/v2/dev/PREDICTIONS.json` (write exactly this; fill only `<FILL...>`)

Condition semantics:
- A prediction is **CONFIRMED** if every `confirm` condition holds at every listed check.
- It is **FALSIFIED** if any `falsify` condition holds at any listed check.
- Otherwise it is **NEITHER**.
- A prediction on an arm that is BLOCKED, ERROR or INVALID is **UNMEASURED**.

`metric` names come from `score_dev.py`, or from `dev_score.py` for ring8 and g1d. `abs_L` and `abs_m` are |L| and
|m|.

```json
{
  "schema": "placement-v2-dev-predictions-v1",
  "design": {"file": "placement/v2/design/DESIGN.md", "revision": "r1", "sha256": "<FILL: sha256 of DESIGN.md>"},
  "arms_sha256": "<FILL: sha256 of ARMS.json>",
  "labels_only": true,
  "gates": "official verdicts and the selection rule (DESIGN 6.6) only; predictions never gate",
  "outcomes": ["CONFIRMED", "FALSIFIED", "NEITHER", "UNMEASURED"],
  "proxy_tau": {"cell_tv": 0.0488281, "outside_mass": 0.00195312, "comp_w1_rel": 0.119044, "comp_log_sd": 0.0446571, "mix_ks": 0.0203687,
                "source": "v4/declarations/api-line1d-proxy-exact.json thresholds.gates.*.tau", "source_sha256": "5535d6364131df8754cf3c0343bc17ce641df234892b251b787e32740df8f6f9"},
  "statistics": {
    "sd0": 0.15, "narrow_split": "N = {i : x_i < -0.6}", "residual": "r = x - T per row",
    "S": "std(r[N], ddof=0) / sd0",
    "L": "(mean(r[o[18:29]]) - mean(r[N])) / sd0, o = argsort(T) ascending, stable",
    "m": "mean(sort(x[N]) - (-1.5 + sd0 * Phi^-1((i + 0.5) / |N|))) / sd0, i = 0..|N|-1",
    "at_checks": "x = served table of the official check; T = telemetry T at that step",
    "Smed": "median of S over post-update steps 1151..1200; x = telemetry post-fit rows; T = telemetry T",
    "reference_impl": {"file": "placement/v2/design/scripts/r1_m1_table.py", "sha256": "c90d5c25b40c17637cfb0f058699b052a1d2243d8d8512e350662df1f3a0d671",
                       "output": "placement/v2/design/scripts/r1_m1_table.json", "output_sha256": "3bf744d498a18c83d943bbbdfee6df0c95c4a0ff48af539e951ae22ee47f2d13"}
  },
  "thresholds": {"S_flat_max": 0.040, "L_flat_abs_max": 0.040, "m_rigid_abs_min": 0.10, "ks_bound_fmax": 0.935},
  "c0_reference": {
    "role": "K2 control (exact values in r1_m1_table.json, tolerance 1e-9); not a prediction",
    "1000": {"S": 0.0156, "L": 0.0000, "m": -0.0240, "mix_ks": 0.0102},
    "1050": {"S": 0.0156, "L": -0.0038, "m": -0.0188, "mix_ks": 0.0087},
    "1100": {"S": 0.0248, "L": -0.0050, "m": 0.0295, "mix_ks": 0.0104},
    "1150": {"S": 0.0516, "L": 0.0000, "m": -0.0451, "mix_ks": 0.0148},
    "1200": {"S": 0.1170, "L": -0.0867, "m": -0.0623, "mix_ks": 0.0233}
  },
  "predictions": [
    {"id": "P1", "arm": "V2P", "task": "proxy",
     "confirm": [{"metric": "mix_ks", "checks": [1100, 1150, 1200], "op": "<=", "value": 0.013}, {"metric": "verdict", "op": "==", "value": "PASS"}],
     "falsify": [{"metric": "mix_ks", "checks": [1000, 1050, 1100, 1150, 1200], "op": ">", "value": 0.0203687}]},
    {"id": "P2", "arm": "V2G", "task": "proxy",
     "confirm": [{"metric": "verdict", "op": "==", "value": "PASS"}],
     "falsify": [{"metric": "mix_ks", "checks": [1000, 1050, 1100, 1150, 1200], "op": ">", "value": 0.0203687}]},
    {"id": "P3", "arm": "V2P", "task": "ring8",
     "confirm": [{"metric": "max_radial_ks", "checks": [1100, 1150, 1200], "op": "<=", "value": 0.030}, {"metric": "verdict", "op": "==", "value": "PASS"}],
     "falsify": [{"metric": "gate_pass:max_radial_ks", "checks": [1000, 1050, 1100, 1150, 1200], "op": "==", "value": false}]},
    {"id": "P4", "arm": "V2G", "task": "ring8",
     "confirm": [{"metric": "max_radial_ks", "checks": [1100, 1150, 1200], "op": "<=", "value": 0.030}, {"metric": "verdict", "op": "==", "value": "PASS"}],
     "falsify": [{"metric": "gate_pass:max_radial_ks", "checks": [1000, 1050, 1100, 1150, 1200], "op": "==", "value": false}]},
    {"id": "P5", "arm": "V2P", "task": "g1d",
     "confirm": [{"metric": "robust_lcb", "op": ">=", "value": 0.99}], "falsify": [{"metric": "robust_lcb", "op": "<", "value": 0.90}]},
    {"id": "P6", "arm": "V2G", "task": "g1d",
     "confirm": [{"metric": "robust_lcb", "op": ">=", "value": 0.99}], "falsify": [{"metric": "robust_lcb", "op": "<", "value": 0.90}]},
    {"id": "P7", "arm": ["V2P", "V2G"], "task": "ring8",
     "confirm": [{"metric": "origin_nonzero_updates", "op": "==", "value": 0}],
     "falsify": [{"metric": "origin_nonzero_updates", "op": ">", "value": 0}], "on_falsify": "run conditional arm R1"},
    {"id": "M1-V2P", "arm": "V2P", "task": "proxy",
     "confirm": [{"metric": "S", "checks": [1100, 1150, 1200], "op": "<=", "value": 0.040}, {"metric": "abs_L", "checks": [1100, 1150, 1200], "op": "<=", "value": 0.040}],
     "falsify": [{"metric": "S", "checks": [1100, 1150, 1200], "op": ">", "value": 0.040}, {"metric": "abs_L", "checks": [1100, 1150, 1200], "op": ">", "value": 0.040}]},
    {"id": "M1-V2G", "arm": "V2G", "task": "proxy",
     "confirm": [{"metric": "S", "checks": [1150, 1200], "op": "<=", "value": 0.040}, {"metric": "abs_L", "checks": [1150, 1200], "op": "<=", "value": 0.040}],
     "falsify": [{"metric": "S", "checks": [1150, 1200], "op": ">", "value": 0.040}, {"metric": "abs_L", "checks": [1150, 1200], "op": ">", "value": 0.040}]},
    {"id": "M1-dose", "arms": ["C0", "V2G", "V2P"], "task": "proxy",
     "confirm": [{"metric": "Smed", "order": "strictly_decreasing", "arms": ["C0", "V2G", "V2P"]}],
     "falsify": [{"metric": "Smed", "order": "not_strictly_decreasing", "arms": ["C0", "V2G", "V2P"]}],
     "chance_under_exchangeable_medians": 0.1667},
    {"id": "M2-V2P", "arm": "V2P", "task": "proxy",
     "confirm": [{"metric": "abs_m", "checks": [1100, 1150, 1200], "op": "<", "value": 0.10}],
     "falsify": [{"metric": "abs_m", "checks": [1100, 1150, 1200], "op": ">=", "value": 0.10}]},
    {"id": "M2-V2G", "arm": "V2G", "task": "proxy",
     "confirm": [{"metric": "abs_m", "checks": [1150, 1200], "op": "<", "value": 0.10}],
     "falsify": [{"metric": "abs_m", "checks": [1150, 1200], "op": ">=", "value": 0.10}]},
    {"id": "M4-BA", "arm": "BA", "task": "proxy",
     "confirm": [{"metric": "verdict", "op": "==", "value": "PASS"}], "falsify": [{"metric": "verdict", "op": "==", "value": "FAIL"}],
     "informative_only_if": "FALSIFIED", "on_confirm_label": "ambiguous (ratio, lower absolute base noise, or critic lr)",
     "on_falsify_label_if_kind_shape": "late drift not explained by the fit/base lr ratio"}
  ],
  "failure_kind": {"applies_to": ["V2P", "V2G", "BA"], "task": "proxy", "per_failing_check": [
    {"kind": "rigid", "when": "abs_m >= 0.10 and S <= 0.040"},
    {"kind": "shape", "when": "S > 0.040 or abs_L > 0.040"},
    {"kind": "other", "when": "otherwise"}]},
  "group_labels_M3": {
    "V2P PASS, V2G FAIL at 1150 or 1200": "consistent with the prior-rate estimate (0.219)",
    "V2P PASS, V2G PASS": "the G-rate estimate (0.084) suffices on this path",
    "V2P FAIL, V2G PASS": "non-monotone in hold; neither estimate supported",
    "V2P FAIL, V2G FAIL": "K3"},
  "interpretation_labels": {
    "V2P proxy PASS": "consistent, low power",
    "V2P proxy PASS and M1-V2P CONFIRMED and M1-dose CONFIRMED": "consistent, dose response shown",
    "gate PASS and M1 FALSIFIED": "PASS, mechanism unconfirmed",
    "V2P proxy FAIL, kind shape": "floor hypothesis refuted at hold 0.22",
    "V2P proxy FAIL, kind rigid": "hold too strong on this path (rigid excursion)"}
}
```

## 7. Digest pins

| pin | v4 value | moves? | cause |
|---|---|---|---|
| `tests/fixtures/placement/flag_on.json` state: particle2d, mog1d, line1d | `4a09e33c...`, `30f667d4...`, `d8135f39...` | yes | schema 2 `updates` only |
| `flag_on.json` Forge state: `gaussian1d_smoke_v2`, `ring16_acquisition_v2` | `43c0e961...`, `6920dedd...` | yes | schema 2 `updates` only |
| `flag_on.json` results: particle2d, mog1d, line1d; stream manifests | `ba8101b8...`, `a6c65bac...`, `db492c09...` | **no** | centring off by default (byte-identical `_radial`); 1-D untouched |
| `flag_off_0181.json` | `28023766...` | no | placement code not reached |
| v4 preset resolved-recipe sha | `a935fcc2...` (1200 steps), `ce816c59...` (g1d, 1000) | no | new fields default-omitted |
| Forge `mixed_derivative_r1r2` source pin of `training.py` | `9cb66908...` | yes | `training.py` edited. Declared task revision `SOURCE-REVISION-20261217.md`, then `forge compile --summaries-only` and `--check` (3.4) |
| new `flag_on_v2.json` (v2 preset, updates 16, total 16; particle2d, line1d, mog1d, particle2d_shift) | none | new | hold engages at update 15; centring active on particle2d_shift |
| v4 `final-state.pt` files | | no longer load | schema 1 refused |

13. Regenerate `flag_on.json` on the recorded runtime (arm64/Darwin/torch 2.15.0) in the same PR, keeping the old
    state digests in a `superseded` block with the reason.
    - A test asserts that every results digest equals the old value.
    - A second test, for every flag-on host, takes the saved state, removes `placement.updates`, sets
      `placement.schema` to 1, and recomputes the digest with the fixture's own function. The result must equal the
      superseded digest. This shows the state moves only through schema 2.
    - If a results digest moves, or that equality fails, the implementation is INVALID (3.2). If the digest function
      cannot take a modified state, that sub-assertion is BLOCKED and handed to the orchestrator. It is not dropped.
14. Add the `flag_on_v2.json` test. `flag_off_0181.json` stays byte-identical, and
    `test_no_historical_report_is_modified` passes.

The v4 evidence stays bound to its original commit, byte for byte.

## 8. Risks

- **Wrong hypothesis.** The drift may be driven by the base or by time. V2P and V2G would then fail at 1150/1200 on
  a path identical to v4's through 1054 (kind `shape`). That is a clean refutation (K3).
- **Long hold window.** The hold runs for 146 updates at .22, where v4 spent about 50 updates near that scale. Small
  rigid excursions there are classified by M2 but were not measured in v4.
- **Thin M1 margins.** The thresholds come from one trajectory (24 checks). θ_S = .040 sits between the v4 mid-band
  maximum (.025) and the first floor check (.052). A full-lr excursion reached .043, but no arm is at full lr in the
  scored window.
- **Contamination.** Every v2 number is selection-contaminated, and two hold values are tried.
- **Centring evidence.** On ring8 the centring is inert by prediction (max `|m|/s` .071), so the fix is exercised
  end to end only by unit tests 9-12 and `particle2d_shift`. Off-origin 2-D laws remain unmeasured end to end.
- **Unequal budget.** The late fit is stronger at the same step count; the unequal-budget label stays.
- **Unmeasured settings.** CPU only. The ring8-hold (2400 updates) FIFO wrap and dim > 2 are unmeasured.

## 9. Decisions (resolved by the orchestrator, binding; 2026-12-17)

- **D1** (r0 Decision 1, option 1). Run both hold values, .22 (V2P) and .10 (V2G), with the mechanical rule in 6.6.
- **D2** (r0 Decision 2, a variant of option 2). Gate the centring behind `placement_radial_centred`, default False
  and default-omitted, True in the v2 preset.
  - The centre is the **quantized** origin, not the exact mean, so ring8 keeps the hold-only path.
  - R1 runs only if the ring8 origin is non-zero.
  - Schema 2 is code revision r2 for all placement recipes.
- **D3.** Handle the moved Forge pin as a declared task revision (3.4).
- **D4.** Run the proxy dev runner in a subprocess with private logs (6.2).

No owner decision is open in this design.

## 10. Revision log (r0 -> r1)

| item | resolution | where |
|---|---|---|
| C1 M1 mis-specified | M1 is now on the narrow-row residual spread S and the rank 18-28 local residual L, with θ_S = θ_L = .040 and a numeric "flat". Thresholds come from `scripts/r1_m1_table.*` (new, read-only replay). The INVALID rule is replaced by the K1(f) bound theorem | 1, 6.4, 6.5, 6.9 |
| C2 barrier hygiene | `understand/MAP.md` has an appended correction note; 6.2 defines the subprocess wrapper (D4); barrier log pointer and runtime rule added; BARRIER-LOG entry 3 resolved | 0, 6.2 |
| C3 low power | V2P pass labelled "consistent, low power"; M1-dose ordering pre-registered | 1, 6.5, 6.9 |
| C4 BA over-read | only a BA FAIL is informative; lr-coupling check recorded | 6.5 M4 |
| C5 AF near base rate | AF dropped (base rate 5/15, chance .90); M2 recast as morphology plus failure kind | 6.3, 6.5 |
| C6 continuation misses centring | `particle2d_shift` host with an asserted origin flip | 4 test 7, 5 |
| C7 K references | ring8 and g1d use the v3 cells plus anchors.json fingerprints, with hashes | 6.3, 6.8 |
| C8 r2 invisible | `placement_revision: "r2"` and `placement_schema: 2` in receipts, ARMS.json and the Forge idea | 2, 6.2, 6.7 |
| C9 parity wording | "chosen near a nominal parity estimate"; Adam caveat | 2, 6.6 |
| C10 K1 forking path | sole-fix commit, archived discarded run, INVALID-RUNS.json | 6.4 |
| C11 replay split | K2 T-control on the official split; `b_replay_proxy` w1n flagged | 6.4 |
| C12 unmeasured fix | test 9 tolerance and the particle2d identity declared unmeasured; never relaxed | 3.2, 4 |
| D1-D4 | see section 9 | 2, 3.2, 3.4, 6.2, 6.3, 6.6 |
| branch line | the branch exists at 6cd36d516; add commits only | 3 |

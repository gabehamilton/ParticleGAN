# Policy v3, step A (Build): binding build spec

Binding sources, in order: `design/OWNER-RULINGS-2026-12-15.md`, `design/OWNER-DECISIONS-v3-2026-12-15.md`
(D1-D7 + binding details), this file. Background only: `holdout/D-opus.md` sections 1-2 and the H1 card,
`holdout/OPTIONS.md` section 4, `design/REVISION-2.md`. All paths below are relative to
`O = /Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline`
unless absolute. Shared constants and helpers: `v3/lib/common.py` (import it; do not redeclare).

## 0. Hard rules for step A
1. **No declared reference value may be computed in step A.** Do not evaluate the declared ring8 witness, the
   declared ring8 defect tables, the declared H1 witness/defects, or the gaussian1d oracle/defect replicates with
   the declared evaluators, and do not print or store such values. Constructors are code only. Tests use
   SYNTHETIC laws (different centers/radii/sigmas/masses/rows) or hand-computable toy tables.
2. **No training on the H1 law** (`api-line3-shapes-exact`) by anything, ever, before step E. H1 tests may build
   the host (construction only, zero `step()` calls) and score synthetic tables.
3. **No candidate terminal outcome before step B.** Training runs in step A are allowed only as short prefixes
   (`steps <= 100` updates) on the master ring8/gaussian1d cases, for tap/control plumbing. Do not score prefixes
   with any threshold.
4. **No master edits.** Master 0.18.1 worktree: `W/work/wt-master-0181` (detached 03ab6ad13). Import it via
   `common.ensure_master_on_path()`. Never write inside it (pytest cache too: run pytest with `-p no:cacheprovider`
   and from `O/v3`). Do not monkeypatch master functions/classes/registries; subclass or wrap instances only.
5. Python env (run from `O/v3`):
   `PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy --with pytest python ...`
   with `MASTER=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-master-0181`.
   Set `torch.set_num_threads(1)` in every run entry point. CPU only.
6. Logs go to `O/v3/logs/<name>.log`, one JSON line per event, flushed, so `tail -f` works.
7. Every file you create starts with a docstring naming its binding decision(s) (D1..D7, rulings 1..3).
8. Each builder owns only the files listed for it in section 7. Read other builders' interfaces from this spec,
   not from their (possibly unfinished) files.

## 1. Identities (declared in step B; their structure is fixed here)
| id | cohort | scoring | role |
|---|---|---|---|
| `api-ring8-acquire-exact` | atoms | exact, tap on master `api-ring8-acquire` | gating selection |
| `api-ring8-hold-exact` | atoms | exact, tap on master `api-ring8-hold` | stability only, non-gating |
| `api-gaussian1d-acquisition-v3` | continuous | sampled 4096 draws/check (host shared eval seed) | gating selection |
| `api-line3-shapes-exact` | atoms | exact, new H1 host | confirmation stage (D1), run once in step E |

Each identity is described by an **identity card** (JSON, written in step B) with at least:
```
{"id", "cohort": "atoms"|"continuous", "rows": 256 (atoms only), "dim": 2|1,
 "gates": [{"metric", "op": "<="|">=", "class": "mass"|"scale", "badness": "x"|"1-x",
            "eps_g": float|null, "lattice": {...}|null, "catches": [defect names]}],
 "structural": [["modes","==",8]] or [], "validity": ["rows==256","sum_w==1","finite"],
 "defects": {name: {"constructor": "...", "params": {...}}}, "witness": {"constructor": "...", "params": {...}},
 "thresholds": null until step C}
```
`badness: "1-x"` means the gate is scored on 1-x (used for `hq >=`, which becomes `1-hq <=`); exceedance and
lattice then work on the badness scale with op `<=`.

## 2. Exact evaluators (`v3/lib/exact_eval.py`, `v3/lib/line3_law.py`)
Inputs are a served table `X` (P x d) and weights `w` (P,), default `1/P` each. Evaluate in float64.
Identical rows may be coalesced (sum weights); results must not depend on coalescing or row order (test it).

**Validity** (every exact identity): `P == rows`, all finite, every `w > 0`, `|sum(w) - 1| <= 1e-12`. Invalid input
returns metrics with `valid=False` and the joint gate fails; it never raises for non-finite values (mirror
`score_case`'s non-finite handling: a NaN can never pass).

### 2.1 `ring8_exact_metrics(X, w=None, *, shift=(0,0))` (D7; weighted form of master `definition_quality.ring_metrics`)
Centers `c_k = 3(cos(2πk/8), sin(2πk/8)) + shift`, sigma `.07`.
- `ids = argmin_k ||x - c_k||` (numpy argmin: ties to the lower index); `quality = dist_to_assigned <= 3*.07`.
- `hq = sum w * quality`; `modes = #{k : sum_{ids=k, quality} w > 0}`; `m_k = sum_{ids=k} w`;
  `mass_tv = sum_k |m_k - 1/8| / 2`.
- Per mode, **mass floor** replaces the count floor (D-opus 1.1): compute only if `m_k >= 32/4096 - 1e-12`;
  else eigenvalues `[0,0]` and KS `1`. With `z = (x - c_k)/.07` and `ŵ = w/m_k` over the mode's rows:
  biased weighted covariance `Σ ŵ (z-μ)(z-μ)^T` (`μ = Σ ŵ z`), `eigvalsh`; radial KS of `s = |z|^2` against
  `F(s) = 1 - exp(-s/2)` using the weighted ECDF (check both sides of every jump).
- Output dict: `valid, rows, sum_w, hq, modes, mass_tv, mode_masses[8], covariance_eigenvalues[8][2],
  min_cov_eigen, max_cov_eigen, radial_ks[8], max_radial_ks`.
- **Parity control (required test):** with equal weights, no duplicate rows and every mode holding >= 32 rows,
  the result equals master `ring_metrics(points)` on the same points to 1e-12 (except `sample_count`/`passed`).
  Use a synthetic random 2-D point set (not the declared witness).

### 2.2 H1 law and `line3_exact_metrics(X, w=None)` (D1, D3)
Law: `.50 N(-2.00, .30^2) + .30 U[0.20, 1.00] + .20 Laplace(2.60, b=.12)`.
- Allocation `a = allocate([.5,.3,.2], 256) = (128, 77, 51)` (largest remainder; see 3.1). Masses are scored against
  the **allocation** `p_k = a_k/256` (D1 binding), never against .5/.3/.2.
- Cells: `c0 = (-inf, -0.30)`, `c1 = [-0.30, 1.46)`, `c2 = [1.46, inf)`. Cores (closed): `k0 [-3.20,-0.80]`,
  `k1 [0.18, 1.02]`, `k2 [1.88, 3.32]`. Component sd: `sd0 = .30`, `sd1 = .80/sqrt(12)`, `sd2 = sqrt(2)*.12`.
- `line3_law.py` provides closed forms, float64: `cdf_k(x)`, `quantile_k(u)`, `partial_mean_k(u0,u1) = ∫_{u0}^{u1} Q_k(u) du`,
  `mixture_cdf(x)` with allocation weights `p_k`, and a torch sampler
  `sample_line3(n, generator) -> FloatTensor (n,1)` that ALWAYS draws, in this order, `u = rand(n)`, `v = rand(n)`,
  `g = randn(n)` from `generator`; component `0` if `u < .5`, `1` if `.5 <= u < .8`, else `2`;
  `x0 = -2 + .3 g`; `x1 = .2 + .8 v`; `x2 = 2.6 - .12 * sign(v-.5) * log(max(1 - 2|v-.5|, 2**-24))`.
  (Sampler is data for training; it is declared, not tuned.)
- Gates (class in brackets):
  - G1 `mass_tv = sum_k |m_k - p_k| / 2` over cells [mass, `<=`]
  - G2 `min_mass_ratio = min_k m_k / p_k` [mass, `>=`]
  - G3 `comp_w1 = max_k W1(cell-k conditional table, law_k) / sd_k` [scale, `<=`]; W1 computed exactly via
    `∫_0^1 |Q_tab(u) - Q_k(u)| du` with the closed-form partial means (no grids, no sampling).
  - G4 `comp_ks = max_k KS(cell-k conditional table, law_k)` [scale, `<=`]
  - G5 `outlier_mass = sum of w outside all three cores` [mass, `<=`]
  - G6 `mix_ks = KS(table, mixture_cdf)` [scale, `<=`]
  - A cell with zero mass gives that cell `W1 = inf`, `KS = 1`. No count/mass floor otherwise (H1 is new; nothing
    to translate).
- Output dict: `valid, rows, sum_w, cell_masses[3], mass_tv, min_mass_ratio, comp_w1, comp_w1_by_k[3], comp_ks,
  comp_ks_by_k[3], outlier_mass, mix_ks`.

### 2.3 Oracle closed forms (admission check (a) only; never a substitute for a table)
`ring8_oracle_metrics()` and `line3_oracle_metrics()` return the gate values of the continuous law itself, by
closed form or 1-D quadrature with a stated error bound (ring8: hq = 1-exp(-4.5) per mode ignoring cross-mode tails
< 1e-30, masses 1/8, whitened eigenvalues 1, radial KS 0; line3: masses .5/.3/.2 vs allocation, W1 = KS = 0,
outlier mass from the tails, mix_ks = sup |F_law - F_alloc|). Return a dict flagged `{"source": "oracle_closed_form"}`.
The table scorers must refuse such a dict (wrong-evaluator control, section 6).

### 2.4 Provenance guard
`score_table(identity_id, table, table_sha256, w=None)` checks `common.table_sha256(table) == table_sha256` and the
shape, then dispatches to 2.1/2.2. It raises `ValueError` on a sha mismatch, on a non-ndarray input, or on an
oracle dict. All step-D scoring goes through `score_table`.

## 3. Witness and defect constructors (`v3/lib/tables.py`; code only, D2/D7/D1)
### 3.1 Shared
- `allocate(masses, rows)`: copy of `P1-admission-v2/p1common.py:allocate` (floor, largest remainder, ties to the
  lower index). Test it equals that function on synthetic inputs (import p1common read-only).
- `stratified_unit(k)` and `stratified_table(means, covs, masses, rows)`: copies of p1common's (golden angle,
  chi2(2) radius midpoints, mode-major order).
### 3.2 ring8 (REVISION-2 list verbatim; every defect is ONE deterministic 256-row table)
`ring8_witness()` = E1 `R1_ATOMS` (import `E1-nulls/references.py` read-only; it equals stratified_table of the ring
law, 32 rows/mode). Defects (names exactly):
`d_collapse7` = stratified_table(first 7 centers, cov, [1/7]*7, 256); `d_deltas8` = each center repeated 32 times
(mode-major); `d_gauss_mm` = sqrt(4.5+.07^2) * stratified_unit(256); `d_tv0.1` = stratified_table(C, cov,
E1.mass_vec(.1), 256); `d_width0.75`, `d_width0.9`, `d_width1.1`, `d_width1.33` = stratified_table(C, cov*w^2, 1/8,
256); `d_stray1_5sig` = E1.moved_atoms(1,"5"); `d_stray4_10sig` = E1.moved_atoms(4,"10"); `d_stray1_arc` =
E1.moved_atoms(1,"arc"). Constructors take the law as parameters (centers, sigma, rows) so tests can call them on
synthetic laws; the declared parameters are bound in step B.
Catch map (v2 verbatim, `P1-admission-v2/DECLARATION.json` `catch_map.ring8`): `modes==`: collapse7 (structural);
`hq>=`: gauss_mm; `mass_tv<=`: tv0.1; `min_cov_eigen>=`: deltas8, width0.75; `max_cov_eigen<=`: width1.33,
stray1_5sig, stray4_10sig, stray1_arc; `max_radial_ks<=`: width0.9, width1.1.
### 3.3 H1 (OPTIONS section 4 catalog; each a deterministic 256-row table)
`line3_witness()`: `x_{k,i} = Q_k((i+.5)/a_k)`, component-major. Defects (applied to the witness unless stated):
`collapse_k2` (component 2's 51 rows reassigned to components 0 and 1 by re-allocating 256 rows over masses
[.5,.3]/.8 and building their quantile tables) [G2]; `deltas3` (every atom at its component median) [G3];
`gauss_mm` (256-row quantile table of the moment-matched normal of the allocation-weighted law) [G6];
`tv0.10` (quantile tables at allocation of masses .60/.25/.15) [G1]; `width0.75/0.9/1.1/1.33` (each atom moved to
`median_k + f (x - median_k)`) [G3]; `shape_swap` (components 1 and 2 replaced by moment-matched normals' quantile
tables, same rows) [G4]; `edge_blur` (component 1 rows = quantile table of U[.2,1] convolved with N(0,.08^2), exact
CDF inverted by bisection to 1e-12) [G4]; `stray4` (the two component-0 atoms at `median_ranks(128, 2)` moved to
-5.00 and the two component-2 atoms at `median_ranks(51, 2)` moved to 4.30) [G5]; `bridge6` (three
component-0 atoms at the median ranks moved to -0.55 and three component-2 atoms at the median ranks moved to 1.70;
cell masses unchanged because -0.55 is in c0 and 1.70 is in c2) [G5].
Note on "median ranks": for a component with n rows, the j moved atoms are the j indices closest to (n-1)/2,
lower index first on ties (n=128, j=2 -> {63,64}; j=3 -> {63,64,62}; n=51, j=2 -> {25,24}; j=3 -> {25,24,26}).
Implement `median_ranks(n, j)` and test it on the stated cases.
Catch map: `mass_tv<=`: tv0.10; `min_mass_ratio>=`: collapse_k2; `comp_w1<=`: deltas3, width0.75, width0.9,
width1.1, width1.33; `comp_ks<=`: shape_swap, edge_blur; `outlier_mass<=`: stray4, bridge6; `mix_ks<=`: gauss_mm.

## 4. Tap and hosts (D7, D3)
### 4.1 `v3/lib/tap.py`: output-only exact tap for master vector fixtures
`ExactTap(rows=256, dim, out_dir, log)`; `tap.attach(fixture)` is passed as `run_case(..., audit_fixture=...)`.
It wraps the **instance's** `observe` (bound-method wrapper on the instance, never the class): call the original
`observe(n, seed)` unchanged, then, still inside the host's `isolated_evaluation()` context:
1. `d0 = state_digest(fixture.state_dict())` (`experiments.forge.state.state_digest`).
2. Pin checks (all must hold, else raise `TapPinError(reason)`; the runner turns it into status BLOCKED, never a
   sampled fallback): exact class methods `type(prior).sample is ParticlePrior.sample` and
   `type(prior).sample_indices is ParticlePrior.sample_indices`; `prior.code_law == "table"`;
   `recipe.prior_kind == "particles"`; `prior.num_particles == rows`; no DV12 / latent perturbation and no routed
   control on the trainer's policy (find the actual attribute names in `particlegan/policy.py` / `training.py`;
   if an attribute you need does not exist, raise TapPinError("unknown served-law mechanism: ...")); trainer
   `_postprocesses` is False; serve call uses `ema=False, output_noise=False`.
3. `table = trainer.sample(rows, generator=torch.Generator(device).manual_seed(0), output_noise=False,
   fixed_first_n=True)` -> float32 numpy (rows x dim).
4. **Membership:** every row of the host's just-scored served draws (`observe` result `views[0]["samples"]`, the
   4096 draws; for gaussian1d this is not used) lies within `1e-5 * (1 + |x|)` (max-abs) of some table row; record
   the max deviation; violation -> TapPinError("served draw not a table row").
5. `d1 = state_digest(...)`; `d1 != d0` -> raise RuntimeError (ERROR, not BLOCKED).
6. Record per check: `step, table_sha256 (common.table_sha256), served_source ("averaged" if recipe.serve_average>0
   and the trainer reports the average as settled, else "fast"; find the real accessor), pins (dict of every pin
   value), membership_max_dev, state_digest`. Tables go to `out_dir/exact-tables.npz` (keys `step{S}`), records
   to `out_dir/exact-tap.json` (written after every check, so a crash keeps prior checks). `exact-tap.json` also
   records the tap source sha256, the resolved recipe dict and the master commit.
The tap computes no thresholds and no verdicts.

### 4.2 `v3/run/run_exact_vector.py` (ring8 acquire/hold) and `v3/run/run_g1d_v3.py`
- `run_exact_vector.py --identity api-ring8-acquire-exact|api-ring8-hold-exact --recipe NAME --out DIR
  [--steps N (prefix, controls only)] [--no-tap (control only)]`: `case = contract.discover()[MASTER_CASE[id]]`;
  `run_case(case, DIR/"host", device="cpu", recipe_name=NAME, seed=0, audit_fixture=tap.attach)`; `--recipe` is
  REQUIRED (no "auto": D7 "the recipe is named explicitly"). Writes `DIR/cell.json` with status
  (COMPLETE/BLOCKED/ERROR/...), the host receipt sha, the resolved recipe and the tap file shas. A TapPinError at
  any check -> status BLOCKED with the reason; any other exception -> ERROR; no retry, no fallback.
- **Hold prerequisite (declared here):** master `api-ring8-hold` calls `observe(n=4096, seed=92431+1200)` at update
  1200 and raises if the ORIGINAL sampled gates fail. For `api-ring8-hold-exact` that sampled prerequisite is not
  the identity's law. Implement the hold identity with a fixture-instance wrapper that leaves training untouched
  but evaluates the prerequisite as the exact acquisition joint gate on the tap table at update 1200 (thresholds
  from the frozen acquire-exact card, loaded from a path passed on the CLI); if it fails, the cell status is
  `PREREQ_FAIL` (non-gating, displayed) and the run stops, as the host does. The prerequisite reads consume no
  training RNG (assert with the state digest).
  If wrapping cannot replace the prerequisite without touching master classes, report that and implement
  `--identity api-ring8-hold-exact` as BLOCKED with the reason instead (do not monkeypatch master).
- `run_g1d_v3.py --recipe NAME --out DIR`: port `A0/g1d_tap_run.py` (raw-draw capture of the 4096 scored draws at
  every check, class swap via audit_fixture exactly as A0 did) to 0.18.1, `--recipe` required. Record the observed
  served-law kind (prior class, sigma, DV12 on/off) in `cell.json`. Continuous cohort: no exact tap.

### 4.3 `v3/lib/h1_host.py` and `v3/run/run_h1.py` (D3, D1; new module outside master)
- `line3_case()` returns the H1 case dict: id `api-line3-shapes-exact`, kind `"vector"` is NOT reused; use kind
  `"line3"`; `default_steps 1200, batch_size 128, particles 256, z_dim 4, eval_samples 4096,
  evaluation_observations 24, terminal_observations 5, protocol_seed 0, profile {init_std .5}`, law dict + law sha,
  host dict `{G: SimpleMLPGenerator(z_dim=4, width 96, depth 3, out 1), D: SimpleMLPDiscriminator(in 1, width 96,
  depth 3, fourier 3)}`, sampling text (pure atoms, sigma 0, output_noise False, DV12 off, live, fixed_first_n tap).
- `class Line3Fixture(VectorFixture)` overrides `__init__`, `step`, `observe` and nothing else (inherit
  `state_dict`/`load_state_dict`). `__init__` must mirror master's ring-branch construction order exactly
  (api_vectors.py VectorFixture.__init__: recipe options num_particles/z_dim/batch_size and total_steps when
  `continuous_policy is None`; data streams `seed` and `seed+101`; `fork_rng`, `default_generator.manual_seed(seed)`,
  `make_prior(generator=Generator.manual_seed(seed), init_std=.5)`, then G, D, then
  `deterministic_orthogonal_(G, seed)`, `(prior, seed+2)`, `(D, seed+1)`; `GANTrainer(..., seed=seed,
  max_steps=..., serial_backward=True, optimizer_options={"foreach": False, "fused": False})`) with out_dim 1 and
  critic input 1. Construct under the same construction-RNG context `contract.build` uses. `step()` mirrors master's
  non-caller-owned `step` with `sample_line3` as the data sampler and the same batch-sequence digest chain.
  `observe(n, seed)`: served draws `trainer.sample(n, generator=Generator.manual_seed(seed), output_noise=False)`
  for the display view only; record metrics/passed = `line3_exact_metrics` + gates on the tap table (thresholds
  from the frozen admitted card passed to the constructor; refuse to build without one unless
  `construction_only=True`).
- `run_h1.py --card PATH --recipe NAME|--recipe-json PATH --out DIR`: loop mirroring `api_run.run_case`
  (evaluation_steps, metric_observations, sustained = last 5 metric checks all pass, receipt fields, GIF via
  `api_run.render_gif`, final-state.pt). **Run-once lock:** refuse if `O/v3/confirmation/H1-RUN-LOCK.json` exists
  with a completed attempt; write the lock before the first update; allow exactly one retry only if the previous
  attempt ERRORed before producing any check metric (D-opus 1.4 retry rule). Do NOT execute this script in step A.
- Construction-only test (allowed): build Line3Fixture with `construction_only=True` for `unified_v20`; assert
  shapes (G out 1, D in 1), prior z equals the master ring8 fixture's prior z for the same recipe/seed, recipe
  dicts equal except nothing, zero updates.
- Runner-parity control (allowed, ring8 only): the run_h1 loop function, applied to the master ring8 fixture for a
  100-update prefix, yields the same observation steps and per-check host metrics as `run_case(steps=100)`.

## 5. Policy layer (D2, D4; `v3/lib/gap_v3.py`, `v3/lib/rank_v3.py`, `v3/lib/board_v3.py`, `v3/lib/score_cells.py`)
### 5.1 Gap rule v3 (typed, canonical witness only; runs once, before any candidate)
Per gate g, on the badness scale (`1-x` for `badness "1-x"`), with op `<=` unless the gate is a `>=` scale gate:
- `L_g` = canonical witness value. Scale gates: `L_g = max(L_g, eps_g)` for `<=` gates (eps_g frozen in the card;
  e.g. `1/(2n)` for a KS on n atoms; for W1 the witness's own value).
- `U_g` = the tightest declared catching defect (closest to L on the failing side). Gates without a declared
  defect are not allowed in v3 cards (raise).
- Mass gates: `m = (L+U)/2`, then **lattice placement**: tau strictly between the two adjacent achievable values
  around m; if m is itself achievable, the tie goes to the stricter side (m fails). Achievable sets:
  `{"kind":"multiples","step":1/256}` or `{"kind":"ratios","rows":256,"alloc":[...]}` (all `c/a_k`, c = 0..256).
  Report tau as the midpoint of the bracketing pair.
- Scale gates: `<=`: require `L < U`, `tau = sqrt(L U)`; `>=`: require `L > U > 0`, `tau = sqrt(L U)`.
- Publish tau with 6 significant digits, more if needed to stay strictly inside (L, U) and keep every reference
  verdict unchanged. Record L, U, the binding defect, eps_g and the formula per gate.
- **Admission (exact, deterministic):** (a) oracle closed form passes every gate; (b) witness passes the joint gate
  (structural + validity + every gate); (c) every declared (defect, catching gate) pair fails that gate; (d) every
  structural defect fails its structural gate. Any failure -> NOT ADMITTED, listed by name; no dropping, no tuning.
- **Continuous branch (gaussian1d-v3):** v2's sampled rule with frozen n and seeds from the card: L = oracle
  quantile at alpha/G on the passing side over the threshold replicates; U = each declared defect's .10 quantile;
  all g1d gates are scale-type -> geometric midpoint; `cdf_ks` keeps .05 only if the card lists no defect for it
  (declare in step B). Admission: CP two-sided 95% on frozen n: LCB(oracle joint pass) >= .95, UCB(defect pass) <=
  .10; a bound that straddles its bar is INDETERMINATE -> not admitted. Use exact Beta quantiles
  (`scipy.stats.beta.ppf`), never a closed form that overflows at large n.
### 5.2 Exceedance and verdicts (`rank_v3.py`)
- Zero point `w_g` = canonical witness value (atoms; scale gates floored at eps_g) or oracle median over the
  threshold replicates (continuous). Mass gates: `e = max(0, (x - w)/(tau - w))` on the badness scale. Scale
  gates: `<=`: `e = ln(max(x,w)/w) / ln(tau/w)`; `>=`: `e = ln(min(x,w)/w) / ln(tau/w)` (x <= 0 -> inf).
  Non-finite x -> inf.
- Check key `k_t = (0, max_g e_g)` if modes ok and valid, else `(1, |modes-target|, max_g e_g)`.
  Assert per check: `k_t[0] == 0 and max_g e <= 1` iff the raw joint gate passes (semantic control).
- Atoms: `exact_sustained` = all 5 terminal checks pass the joint gate. Headline `v1` = worst `k_t` over the
  window, binding gate = argmax at the worst check. `U(run) = [min_t k_t, max_t k_t]`.
- Continuous: observed sustained PASS AND robust pass: B and seed from the card, paired bootstrap of the 4096
  draws (same index resample at all 5 checks), `k/B` replicates passing all 5, CP 95% LCB >= .90.
  `robust_pass` RAISES on an atoms cell; `exact_sustained` on a continuous cell returns INVALID.
  Continuous interval per check = 2.5/97.5 percentiles of the bootstrap `max_g e` (per-comparison marginal, no
  all-pairs Bonferroni; disclosed); `U = [min_t lo_t, max_t hi_t]`.
- Interval order (same identity and same cohort key only): A beats B iff `max U(A) < min U(B)` (tuple order).
- Cross-identity: endpoint dominance over the gating identities, complete vectors only: A dominates B iff on
  every gating identity both endpoints of U(A) are <= those of U(B), strictly on at least one. Pareto layers.
- **Selection rule (declared now, applied in step D):** competent iff exact sustained PASS on
  `api-ring8-acquire-exact` AND robust PASS on `api-gaussian1d-acquisition-v3`. If >= 1 competent: among competent
  candidates, keep those undominated; then smallest max over gating identities of headline v1; then DEFAULT_RECIPE;
  then name. If none: no selection; H1 is NOT run (it stays untouched); the board says "no competent native
  baseline on master 0.18.1 at seed 0".
### 5.3 Scoring and board
- `score_cells.py`: reads every cell dir under `O/v3/runs/<identity>/<recipe>/`, verifies table shas through
  `score_table`, computes per-check metrics + exceedances + verdicts with the frozen cards, writes
  `O/v3/selection/records.json`. BLOCKED/INELIGIBLE/ERROR/PREREQ_FAIL cells carry no numbers and are never FAIL.
- `board_v3.py`: one current page `O/leaderboard.md` + `O/leaderboard.json` generated only from records.json:
  per candidate: served cohort; ring8-acquire-exact (exact PASS/FAIL, v1, binding gate, terminal passes/5);
  gaussian1d-v3 (observed sustained, k/B, LCB, v1, binding gate); ring8-hold-exact (stability, non-gating);
  competent; Pareto layer; status labels verbatim. Header: master commit, card shas, manifest sha, claim scope
  sentence (D7), "seed-0 training path; uncertainty is within-window movement (atoms) / eval draws (continuous)".
  Plus a short "explanations" section derived from the same records (binding gates by frequency, nearest-to-pass).

## 6. Semantic controls (`v3/controls/`; AGENTS.md)
Write `controls/run_controls.py` producing `controls/controls-A.json` (one entry per control, PASS/FAIL + evidence):
1. **membership** (ring8, 20-update prefix, unified_v20 and empf): every served draw is a table row.
2. **tap non-interference** (ring8, 50-update prefix, unified_v20): with vs without tap, identical final
   `state_digest`, identical receipt observation metrics, identical `batch_sequence_sha256`.
3. **forbidden fallback**: a recipe/case where a pin fails (ring8 with `atlas` or `e22`, DV12 on) ends BLOCKED with
   the pin reason and no exact verdict; a deliberately raising tap (inject via a test-only subclass of ExactTap)
   ends ERROR; neither produces a sampled-score substitute.
4. **wrong evaluator**: `score_table` rejects an oracle dict, a sha mismatch and a wrong shape.
5. **damage** (synthetic in step A): on a synthetic law/witness/thresholds, moving k rows flips the declared gate;
   the real damage control is re-run in step C on the declared witness with frozen thresholds.
6. **fresh-process import order**: in two fresh processes (master modules first vs v3 modules first), identical
   initial state digest for a ring8 unified_v20 fixture, identical recipe dict, identical `score_table` output on a
   synthetic table; importing v3 changes neither `particlegan.recipes.DEFAULT_RECIPE`, nor the api_vectors case
   registry digest, nor any `VectorFixture` attribute.
7. **runner parity** (section 4.3).
8. **evaluator parity** (section 2.1).

## 7. File ownership (step A builders)
- B1 evaluators: `lib/exact_eval.py`, `lib/line3_law.py`, `tests/test_exact_eval.py`, `tests/test_line3_law.py`.
- B2 tables: `lib/tables.py`, `tests/test_tables.py`.
- B3 tap + ring8/g1d runners: `lib/tap.py`, `run/run_exact_vector.py`, `run/run_g1d_v3.py`, `tests/test_tap.py`.
- B4 H1 host: `lib/h1_host.py`, `run/run_h1.py`, `tests/test_h1_host.py`.
- B5 policy: `lib/gap_v3.py`, `lib/rank_v3.py`, `lib/score_cells.py`, `lib/board_v3.py`, `tests/test_gap_v3.py`,
  `tests/test_rank_v3.py`, `tests/test_board_v3.py`.
- B6 controls (after B1-B5): `controls/run_controls.py`, `controls/controls-A.json`.
Each builder appends a short section to `v3/BUILD-NOTES.md` under its own heading (create if absent; append only):
what was built, deviations from this spec with reasons, open questions.

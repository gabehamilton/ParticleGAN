
## B2 tables (witness/defect constructors): `lib/tables.py`, `tests/test_tables.py`

**Built.** SPEC-A section 3 as pure, deterministic constructors (numpy + `scipy.special` + stdlib; no torch/master
import, no RNG, no metric). Ring constructors take `(centers (K,2), sigma, rows)`. Line3 constructors take `(law, rows)`.
All return new float64 arrays: ring is (rows,2) mode-major, line3 is (rows,1) component-major.
- 3.1: `allocate`, `stratified_unit`, `stratified_table` are verbatim copies of p1common. `median_ranks(n, j)` is
  tested on the four stated cases.
- Registries: `RING8_DEFECTS` / `LINE3_DEFECTS` map names (exactly as SPEC 3.2/3.3) to `functools.partial`
  constructors with the defect params bound. Call them as `RING8_DEFECTS[name](centers, sigma, rows)` or
  `LINE3_DEFECTS[name](law, rows)`. Witnesses are `ring8_witness(centers, sigma, rows)` and `line3_witness(law, rows)`.
  `RING8_CATCH` and `LINE3_CATCH` are verbatim; RING8_CATCH equals P1 `CATCH["ring8"]` and `DECLARATION.json`
  `catch_map.ring8` (tested). Each defect is caught exactly once.
- Card form for step B/B5: `constructor_spec(entry)` gives `{"constructor": "tables.<fn>", "params": {...}}` and
  `build(spec, *law_args)` rebuilds the table (round trip tested). `ring_centers(K, radius)` is rankmetrics' expression;
  it is byte-equal to E1 `C` for (8, 3.0).
- Parity, byte-exact, in an isolated `python -B` subprocess: `ring8_witness(E1.C, .07, 256)` equals `R1_ATOMS`;
  `d_stray1_5sig`, `d_stray4_10sig` and `d_stray1_arc` equal `E1.moved_atoms`; `ring_mass_vec(8, t)` equals
  `E1.mass_vec`; d_width*, d_tv0.1 and d_collapse7 equal the p1common `stratified_table` forms; d_gauss_mm equals
  `sqrt(4.5+.07^2)*stratified_unit(256)`; d_deltas8 equals `repeat(C, 32)`. The subprocess is needed because importing
  E1/p1common puts `work/wt-master` first on sys.path and imports torch and that worktree's `particlegan`/`benchmarks`.
- Tests: 41 passed. Positions, cells and medians are checked only on synthetic laws: a 4-mode ring (r=2, sigma .1,
  64 rows), a synthetic ring8 (r=2.5, sigma .12, 128 rows), synthetic 3- and 2-component line laws, and synthetic B1
  `Line3Law` objects. Declared ring8/H1 tables are only constructed: shape, finiteness, determinism, pairwise-distinct
  sha, and the same sha in a fresh process. No table is scored.

**Line3 law interface (for B1/B4/B5).** `as_line3_law(law)` accepts three shapes:
1. B1's `line3_law.Line3Law`, read via `law.components[k]` (`.kind`, `.quantile(u)`, `.median`, `.mean`, `.sd`,
   `.a/.b`), `law.masses`, `law.boundaries`, `law.alloc` (tuple) and `law.rows`.
2. A method-style duck object: `masses`, `kinds`, `quantile_k(k,u)`, `median(k)`, `component_moments(k)`, optional
   `alloc(rows)`, `cells` (pairs or K-1 edges, or `cell_edges` / `boundaries`), and `uniform_bounds(k)`.
3. A plain dict (`DictLine3Law`), including `Line3Law.to_dict()` output. Its string `cells` is ignored and
   `boundaries` is used instead.
Allocation is always `allocate(masses, rows)`. A law's own `alloc` is cross-checked, and a law that declares `rows`
refuses any other row count. bridge6 requires cells (from the law or a `cells=` kwarg) and raises if a target is not in
its component's cell. stray4 has no such check, because the spec does not claim it.

**Deviations / decisions.**
- Declared H1 tables must be built from `line3_law.DECLARED`. That gives one quantile source for the witness, the
  defects and B1's evaluator. The dict path agrees with it to <= 1e-14 but is NOT byte-bound: B1's uniform quantile is
  two-sided (`where(u<.5, a+(b-a)u, b-(b-a)(1-u))`) and was changed during step A. Step B should therefore hash tables
  from the object path, and note the B1 file sha.
- `ring8_witness` keeps E1's exact arithmetic (angle `arange*pi*(3-sqrt5)`, then `unit*sigma + c`). Using
  `stratified_unit(32)*sigma` would NOT be byte-equal to R1_ATOMS (verified).
- The ring width defects follow the spec's `stratified_table(C, cov*f^2, ...)` (Cholesky form). Their deviations equal
  f times the witness deviations to 1e-14, not bitwise. Line3 width is the literal `med + f*(x - med)`.
- Ring stray generalizes E1: atom i, mode m=i%K, at index `start_m + n_m//2 + i//K`. This is E1's "16 of 32" rule, not
  `median_ranks` (`median_ranks(32,1)` would be 15). gauss_mm and the arc stray require a phase-0, origin-centred
  ring, with the radius taken from `|c_0|` (3.0 exactly for E1 C), and raise otherwise.
- edge_blur: the CDF is the closed form `s/(b-a)[G((x-a)/s) - G((x-b)/s)]`, with `G(y) = y*ndtr(y) + phi(y)`.
  Vectorized bisection runs until every bracket is <= 1e-12 in x. On a synthetic uniform: CDF vs quadrature < 1e-12,
  residual |F(x_i) - u_i| <= 1e-12.
- gauss_mm (H1) uses the allocation-weighted moments (p = a/256), per SPEC-A. That gives mean -77.2/256, not D-opus's
  N(-0.30, 3.437) with .5/.3/.2.

**Open questions.** (1) Should the card store H1 defect params as the `constructor_spec` form plus the law sha from
`line3_law.DECLARED.sha256()`? That is my recommendation. (2) If B1 changes `Component.quantile` again before step B,
the H1 witness bytes change. That is harmless pre-declaration, but step B should record the `line3_law.py` sha next to
the table shas.

## B3: output-only exact tap + ring8/gaussian1d runners (SPEC-A 4.1, 4.2)

**Built:** `lib/tap.py` (ExactTap, TapPinError, TapInterferenceError, served_law_pins, membership, JsonLog),
`run/run_exact_vector.py` (acquire/hold cells, HoldPrerequisite, joint_gate, card validation),
`run/run_g1d_v3.py` (A0 raw-draw capture ported to 0.18.1), `tests/test_tap.py` (10 tests; prefixes <= 20 updates,
outputs under `runs/_stepA_prefix/test_tap/`, logs `logs/test_tap__*.log`).

**Master 0.18.1 (03ab6ad13) attribute names used as pins:**
- DV12 / latent perturbation: `trainer.policy.controller` (`particlegan/policy.py:412`, a DataDriftController iff
  `recipe.continuous_policy` is not None); served latents are perturbed iff it is not None (`policy.py:1068-1076`,
  `UpdatePolicy.generate`, reached from `GANTrainer.sample` -> `_generate`, `training.py:1633`, `854`).
- Routed control: `trainer.policy.routed_control` (`policy.py:422`, bound at `policy.py:440` only for
  `row_policy == "routed_paired"`; GANTrainer itself rejects non-independent rows, `training.py:683`).
- Manipulator postprocessing: `trainer._postprocesses` (`training.py:814`).
- Served-average-settled accessor: `trainer._serve_settled()` (`training.py:923` -> `policy.py:1141`); served source =
  `"averaged" if recipe.serve_average > 0 and _serve_settled() else "fast"`, the formula of `GANTrainer._state_dict`
  (`training.py:1700`). Cross-checked with the swap state `trainer._fast` (`policy.py:391`; `_serve_apply`
  `policy.py:1149`, applied at the end of every update `training.py:1604`): an inconsistent pair is a pin failure
  ("served state not identifiable"). Public `served_snapshot()["source"]` is not used because it deep-copies models
  and releases/re-applies the swap.
- Prior: `type(prior).sample is ParticlePrior.sample` / `sample_indices` (`particle_prior.py:153`, `114`),
  `prior.code_law` (`particle_prior.py:62`), `prior.num_particles` (`particle_prior.py:106`).
- Hold prerequisite in master: `api_vectors.py:1123-1134` (`prerequisite_steps = (1200,)` at 1129; `self.observe(n=4096,
  seed=92431 + completed_steps)` at 1131; `phase_receipts` at 1132; raise at 1134).

**Hold prerequisite design (no BLOCKED needed):** `self.observe` in master `step()` is an instance attribute lookup.
The tap wraps the instance's `observe` and `step` (bound methods on the instance; `step` only sets an "inside step"
flag). An observe issued inside `step()` goes to a declared handler, never to the check path; with no handler it is
an ERROR. `HoldPrerequisite.handle` calls the original `observe` unchanged (same args and ambient RNG context as
master, so the training path equals master `api-ring8-hold`), reads the exact table through the tap (pins +
membership of the 4096 prerequisite draws, inside `isolated_evaluation`), scores it with
`exact_eval.score_table(api-ring8-acquire-exact, ...)`, applies the frozen card's joint gate (validity + structural +
every gate on the badness scale) and returns the master-shaped result, so master's own lines record it in
`phase_receipts` and raise on failure -> cell `PREREQ_FAIL`. The whole prerequisite must leave
`state_digest(fixture.state_dict())` unchanged (covers the global CPU RNG via the trainer checkpoint) else ERROR.
Test-only `--test-force-prereq-step S` (hidden; hold only; `--steps <= 100`) emulates master's 4 prerequisite lines
verbatim at update S; the real step stays 1200. Test evidence (synthetic cards): permissive card at update 6 of a
12-update prefix passes and the final trainer state digest, data RNGs, batch-sequence digest and every receipt
observation metric equal an untapped master `api-ring8-hold` run of the same prefix; impossible card at update 4
-> `PREREQ_FAIL`, host stops at 4 updates.

**Deviations from SPEC-A (with reasons):**
1. **Environment:** master `run_case` renders `goal.gif` after the last update; matplotlib/Pillow are only in master's
   `[experiments]` extra, so under the prescribed uv command every run_case ends `ERROR` ("goal media/state error").
   Both runners refuse to start without them (argparse error naming the flags). All run/test commands need
   `--with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14"`. Under the prescribed command the 6 runner tests SKIP
   with that reason (4 unit tests run).
2. Prefix cells (`--steps` < default) get `status: INCOMPLETE` (`execution_status: COMPLETE`, `prefix: true`), so a
   prefix can never look like a full measurement; full runs get `COMPLETE`. Prefix outputs under a real identity
   directory are refused.
3. Extra pins beyond the SPEC list: `recipe.prior_code_law`, host observe output noise (`api_vectors` kinds that
   score noisy draws), caller-owned hosts, served-state consistency (`_fast` vs formula). Pins are all recorded per
   check; every failing pin is listed in the BLOCKED reason.
4. `ExactTap(..., identity=None)` extra kwarg (recorded in exact-tap.json). `exact_read()` is reusable (hold prerequisite).
5. The raw joint gate for the hold prerequisite is implemented locally (`run_exact_vector.joint_gate`); thresholds
   accepted as `{metric: tau}`, `{metric: {"tau": ...}}`, `[{"metric","tau"}]` or `[[metric, op, tau]]`, tau on the
   badness scale (`1-hq <= tau` for `badness "1-x"`). A null-threshold card, a missing exact_eval or a bad card is
   refused before anything is created (exit 2), not written as an ERROR cell.
6. g1d draws are written to `DIR/raw-draws.npz` (A0 key layout `step{S}_view0_samples`, float32 (4096,1)) +
   `DIR/raw-draws.json` (per-check seed, sha, state digest, served-law kind), not inside the host dir as A0 did.
   The g1d test checks the captured draws reproduce the host's stored histogram at every check (A0's check).

**Outputs per cell:** `DIR/cell.json` (status, reason, execution_status, resolved recipe + sha, host receipt sha,
batch-sequence/initial-state digests, tap or raw-draw file shas, runner/tap/common source shas, master commit, log
path), `DIR/host/` (unchanged run_case output; its sampled verdict is not the identity's result), ring8:
`exact-tap.json` (per check: step, table_sha256, served_source, pins, membership_max_dev, state_digest) +
`exact-tables.npz` (keys `step{S}`), hold: `hold-prerequisite.json` + `hold-prerequisite-table.npz`.
Logs: `logs/run_exact_vector__<identity>__<recipe>.log`, `logs/run_g1d_v3__<recipe>.log` (JSON lines; `--log` overrides).

**Open questions:**
- B5/step B: confirm the frozen card's `thresholds` shape matches one of the accepted forms above, and whether
  `rank_v3` should own the raw joint gate (then `run_exact_vector.joint_gate` should delegate to it).
- B6 control 2 (non-interference) can use `run_exact_vector.run([... "--no-tap"])` (acquire only) vs the tapped cell;
  control 3's raising tap: subclass `ExactTap._serve_table` (see `tests/test_tap.py::_StateChangingTap`).
- `e22` on ring8 was not exercised here (atlas covers the DV12 BLOCKED path).

## B4: H1 host + run-once runner (SPEC-A 4.3): `lib/h1_host.py`, `run/run_h1.py`, `tests/test_h1_host.py`
Built:
- `h1_host.line3_case()` (kind `line3`, SPEC-A 4.3 fields, law dict + `law_sha256`, host dict, sampling text);
  passes `api_contract.validate_case`. `Line3Fixture(VectorFixture)` overrides `__init__`/`step`/`observe` only and
  mirrors the ring-branch construction order. `build_line3()` constructs it under `construction_rng` and runs the
  same post-checks as `contract.build`. `step()` uses `line3_law.sample_line3` on cpu streams `seed`/`seed+101`
  with master's batch-digest chain. `observe()` checks the served-law pins, takes the fixed_first_n table, checks
  that the 4096 served draws are table rows, scores through `exact_eval.score_table`, applies the card's joint gate
  and returns 3 views (1-D scatter, table ECDF vs law CDF, cell masses vs 128/77/51). It also returns an `exact`
  record (table, sha, pins, served_source, gap_v3 cross-check).
- `exact_loop(fixture, case, output, *, steps, scorer, seed, frames=9, ...)` mirrors `api_run.run_case`'s loop and
  receipt. It also writes `exact-tables.npz`/`exact-tap.json` after every check and asserts that each check
  leaves the state digest unchanged. `exact_run(...)` wraps it in `reproducible_execution` with an injected
  `build()`.
- `run_h1.py --card --recipe|--recipe-json --out` follows this order:
  1. Inspect the lock and refuse if it forbids a new attempt.
  2. Preflight with nothing written: card checks (own + `gap_v3.check_card/frozen`, same taus), explicit recipe,
     `line3_law.DECLARED` parameters equal to the case law, matplotlib/Pillow present, fresh output dir.
  3. Write `confirmation/H1-RUN-LOCK.json` (O_EXCL), update it at every check, then construct and run.
  4. Write `cell.json` and finalize the lock.

  One retry is allowed, only after an ERROR with zero check metrics and identical inputs (exclusive retry claim).
  RUNNING, BLOCKED, COMPLETE or any attempt with a metric means refuse. The CLI has no lock-dir override.
- Tests (27): construction only (prior z equals the master ring8 fixture's for unified_v20, recipe dicts equal,
  G out 1 / D in 1+6 Fourier, zero updates, only 3 overrides), card/joint-gate semantics agreeing with
  `gap_v3.joint_gate`, pins on master ring8 (unified_v20 passes, atlas BLOCKED, agrees with `tap.served_law_pins`),
  observe contract through a test-only synthetic scorer, **runner parity** (100-update ring8 prefix: same
  observation steps, identical per-check metrics/failed_bounds, initial/batch-sequence/final-state digests,
  observations.npz), the exact-file path on a 4-update ring8 prefix, and the lock (temporary dirs only). An autouse
  guard makes any `Line3Fixture.step` call or a non-construction H1 build fail the test.

Deviations / decisions:
- Non-COMPLETE receipts keep `verdict == status` (BLOCKED/ERROR/INCOMPLETE), unlike `run_case`'s "FAIL"
  (AGENTS.md: FAIL stays distinct). COMPLETE receipts match run_case exactly.
- H1 membership skips non-finite rows: a NaN/inf table is scored invalid, which is a numerical FAIL, per SPEC-A 2.
  B3's `tap.membership` raises TapPinError (BLOCKED) on non-finite draws instead.
  Pins otherwise mirror `tap.served_law_pins`, including the served-state identification check.
- `checkpoint_capabilities.exact_continuation=False`: continuation can't be verified without training on H1.
- Lock written after the nothing-written preflight and before construction, so a construction failure is a
  metric-less ERROR (retryable once).
- `Line3Fixture.exact_scorer` class attribute (default `score_line3_table`) lets the test subclass bind a synthetic
  scorer. `run_h1` refuses unless it is the provenance-guarded default.

Open questions:
- **Step E must run with `--with matplotlib --with pillow`.** The given uv command lacks them, so `render_gif`
  fails (master `run_case` ends ERROR too). `run_h1` refuses before taking the lock if they are missing. Also
  relevant for B3/B6 ring8 cells: without them every `run_case` cell ends ERROR after its metrics.
- Retry "identical inputs" compares case/card/recipe/declared-law/seed shas, not v3 code shas, which are recorded
  in the receipt only. Owner to confirm.
- A RUNNING attempt left by a hard crash is refused, never auto-retried, and needs owner adjudication.

## B1: exact evaluators (SPEC-A 2.1-2.4): `lib/exact_eval.py`, `lib/line3_law.py`, `tests/test_exact_eval.py`, `tests/test_line3_law.py`
**Built.**
- `line3_law.py`: `Component` (normal/uniform/laplace, with float64 `cdf/sf/pdf/quantile/isf/partial_mean/mass`) and the frozen
  `Line3Law(components, masses, boundaries, cores, rows, name)`, whose `alloc`, `p = alloc/rows`, `cell_index` (right-closed
  boundaries go to the upper cell), `in_core` (closed), `sd(k)`, `to_dict()` and `sha256()` are derived. `DECLARED` holds the H1 parameters (constants only;
  nothing is evaluated at import). It also has the module functions `cdf_k/sf_k/pdf_k/quantile_k/partial_mean_k(k, ..., law=)`,
  `mixture_cdf(x, law=, weights=None)` (allocation weights by default), `allocate` (verbatim p1common copy; the test checks it
  against p1common via `ast`, since importing p1common would pull in the B2 harness), and `sample_line3(n, generator, law=)`.
- `exact_eval.py`: `ring8_exact_metrics(X, w=None, *, shift, centers, sigma, rows=256, mass_floor=32/4096, quality_sigmas=3)`,
  `line3_exact_metrics(X, w=None, *, law=DECLARED, rows=law.rows)`, `ring8_oracle_metrics(...)`, `line3_oracle_metrics(law=)`,
  `score_table(identity_id, table, table_sha256, w=None)`, plus the helpers `weighted_ks`, `w1_table_vs_component`, `coalesce`, `json_safe`.
  `rows=None` skips the row-count check (synthetic/coalesced tables only).
- W1 is exact: on each step of the table quantile, the integrand changes sign once, at `clip(F(x_j), U_{j-1}, U_j)`. The integral uses
  closed-form partial means of Q_k, with no grid and no sampling. The weighted KS groups tied values and checks both sides of every jump.
- Before any metric is computed, tables are put in canonical form: rows are sorted and coalesced, with `math.fsum` weights and -0.0 folded into 0.0.
  Results are therefore bit-identical under permutation, and under coalescing whenever the merged weights are exact (as the tap's 1/256 weights are).
- Tests: 85 pass (`tests/test_exact_eval.py` 39, `tests/test_line3_law.py` 46). Every metric test uses synthetic rings/laws or random tables.
  The declared ring8 witness/defects, the declared H1 quantile tables and the declared oracles are never evaluated. Parity with master
  `ring_metrics` holds to 1e-12 at shift (0,0) and (1,0), including float32-rounded points and a no-quality mode. W1 matches x-domain adaptive
  quadrature to 1e-9 for normal, uniform and Laplace components, including ties, out-of-support atoms and random weights. The H1 sampler matches
  an independent re-implementation of the spec text byte for byte and leaves the generator in the state after exactly
  rand(n), rand(n), randn(n), for n in {1,7,15,16,17,257,1000}. A golden sha pins seed 20261215, n=64 (torch 2.15.0).
  The integration run of `test_tables.py` + `test_h1_host.py` with these modules gives 153 passed.

**Deviations / interpretations (all additive; the spec'd names and keys are unchanged).**
1. Invalid input (non-finite X or w, w<=0, |sum w - 1| > 1e-12, P != rows, empty) returns `valid=False` with `invalid_reasons` and `modes=0`.
   Every other gate metric is NaN, so no `<=`/`>=` comparison can pass even if `valid` is ignored. Malformed shapes (wrong ndim/dim/weight
   length) raise ValueError, following master `_array`.
2. Extra keys: `source` ("exact_table" vs "oracle_closed_form"), `invalid_reasons`, and in line3 `comp_w1_raw_by_k`.
   `comp_w1_by_k` is **normalised** (W1_k/sd_k), so `comp_w1 == max(comp_w1_by_k)`.
3. `score_table` raises for any Mapping or non-ndarray input, for an identity other than the three exact ones, for a wrong shape, for a non-float
   dtype, and for values that are not exactly representable in float32 (the sha binds float32 bytes). It scores exactly the hashed float32
   values in float64 and adds `identity`, `table_sha256`, `evaluator`, and `weights` ("uniform 1/P" or a sha of w).
4. `line3_oracle_metrics`: the cell masses, mass_tv and min_mass_ratio are exact closed forms that **include cross-cell leakage**
   (spec text: ".5/.3/.2"; the leakage is ~3.7e-5 of the Laplace mass below 1.46). Per spec, comp_w1/comp_ks are reported as 0, but `error_bounds`
   gives rigorous leakage bounds: KS by total variation, W1 by Kantorovich-Rubinstein about the median. mix_ks = sup|F_law - F_alloc| comes from a
   grid plus refinement, with a Lipschitz bound. `ring8_oracle_metrics` returns an `error_bound` (4K(r^2+3)e^{-r^2/2} + K e^{-(d/sigma-q)^2/2}) and
   raises ValueError if it exceeds 1e-12.
5. `sample_line3` computes the declared formulas in float64 from the float32 draws and casts to float32. Components are selected by comparing the
   float32 u, widened exactly, against `cumsum(masses)` in float64 (.5, .8). The uniform *quantile* uses a two-sided form so it is exact at both
   ends. The sampler keeps the declared `a + (b-a) v`.
6. `allocate` is duplicated: B1 has `line3_law.allocate` and B2 has `tables.allocate`. Both are verbatim p1common copies.

**Open questions.**
- Step C admission (a): should the oracle check use `value + error_bound(s)`? This would matter only if a tau fell within the bounds, which are
  ~1e-4 for the declared law.
- B5/score_cells: `common.write_json` forbids NaN/inf. Invalid checks (NaN) and an empty H1 cell (`comp_w1 = inf`) must go through
  `exact_eval.json_safe()` or an equivalent before writing.
- Observed while building: 17 `.pyc` files were written inside the master worktree's `__pycache__` dirs (gitignored; for example
  `benchmarks/toy_audit/__pycache__/api_run…pyc` and `experiments/forge/__pycache__/*.pyc`, 18:13-18:17). None come from B1 modules: B1 tests set
  `sys.dont_write_bytecode` before any master import, and a marker check found no writes from them. Running every v3 entry point with
  `PYTHONDONTWRITEBYTECODE=1` would honour hard rule 4 strictly.

## B5: policy layer (SPEC-A 5): `lib/gap_v3.py`, `lib/rank_v3.py`, `lib/score_cells.py`, `lib/board_v3.py`, `tests/test_{gap,rank,board}_v3.py`
Built:
- `gap_v3`: typed gap rule `gap_v3_typed_canonical_witness`.
  - Badness scale: `b=x`, or `1-x` with `badness:"1-x"`. Non-finite/missing values map to the worst value.
  - Mass gates: `m=(L+U)/2` placed on the declared lattice (`{"kind":"multiples","step"}` or
    `{"kind":"ratios","denominators":[a_k],"rows"}`, raw scale, mapped through badness). An achievable `m` ties to
    the stricter side, so the bracket is `(prev, m)` and `m` fails. tau is the bracket midpoint.
  - Scale gates: `sqrt(L*U)` with the eps_g floor (float | `"witness"` | null).
  - Publication: 6 significant digits, more if needed to stay inside (L,U) and the bracket and to keep every
    reference verdict unchanged.
  - Exact admission (a)-(d). L>=U names the `(defect, gate)` pair.
  - Continuous branch:
    - L = oracle quantile at alpha/G on the passing side (`higher` for <=, `lower` for >=).
    - U = the tightest defect's .10 quantile; a gate with no defect uses `original`. Zero = oracle median.
    - Admission by CP (`scipy.stats.beta.ppf`): oracle LCB>=.95, each defect UCB<=.10. A bound straddling its bar
      is INDETERMINATE (not admitted).
  - `thresholds_block(derivation)` returns the literal `card["thresholds"]` block.
  - `joint_gate(card, metrics)` is the single raw gate.
- `rank_v3`:
  - Exceedance (witness/oracle median as zero point; 1e-9 ulp pin).
  - `check_key` = `(0,max_e)` or `(1,dm,max_e)`. It raises if the key disagrees with the raw joint gate.
  - `exact_sustained`: last 5 post-update checks, v1 = worst key, binding gate at the worst check, U=[min,max].
    It returns INVALID on a continuous card.
  - `robust_pass`:
    - observed sustained PASS AND CP95 LCB>=.90 over B paired bootstrap replicates
      (`default_rng([seed,b]).integers(0,N,N)`, the same index at all 5 checks).
    - Per-check interval = 2.5/97.5 order statistics of lexicographic keys.
    - Raises CohortError on atoms.
  - Ordering and selection:
    - Interval order and endpoint dominance.
    - Pareto layers (peeling == longest-chain depth).
    - `competent`, then `select` (competent -> undominated -> min max_t v1 -> DEFAULT_RECIPE -> name).
    - No competent candidate gives `"no competent native baseline on master 0.18.1 at seed 0"` and H1 stays
      untouched.
- `score_cells` (CLI defaults: `--runs v3/runs --cards v3/declarations --out v3/selection/records.json
  --log v3/logs/score_cells.log`, JSON lines): reads run dirs and verifies every recorded sha.
  - Atoms are re-scored from `exact-tables.npz` through `exact_eval.score_table` (table sha guard).
  - g1d is re-scored from `raw-draws.npz` through master `gaussian1d_quality.score_samples` (plus a bitwise-equal
    batched scorer for the bootstrap). The observed g1d metrics are cross-checked against the receipt.
  - Writes `competent_baseline_v3_records` (cells, candidates, pareto, selection, scope, uncertainty, rules).
- `board_v3` (CLI: `--records --md --json` required, `--log` default `v3/logs/board_v3.log`): one page, atomic
  writes only to the given paths.
  - Header: master commit, card/manifest shas, scope, uncertainty.
  - Board table (statuses verbatim), H1 confirmation section, Pareto layers, explanations (binding gates, nearest
    to pass, non-numerical counts).
- Tests: 43 passed (`test_gap_v3` 20, `test_rank_v3` 15, `test_board_v3` 8). No declared witness/defect table,
  g1d oracle/defect replicate or H1 law is evaluated; all cards/tables/draws in tests are synthetic, in tmp dirs.

Run-dir layout read by `score_cells` (`runs/<identity>/<candidate>/`):
- `cell.json`:
  - `status` (non-COMPLETE is passed through verbatim with no numbers; unknown statuses give INVALID).
  - `recipe_requested` | `recipe_name`.
  - Receipt sha under `host.receipt_sha256` | `host_receipt_sha256` | `receipt_sha256`.
  - File shas under `tap.{exact_tap_json,exact_tables_npz}(_sha256)`, `raw_draws.{file,sha256,meta,meta_sha256}`,
    `hold_prerequisite.{file,sha256}`, or a dict in `files` | `tap_files` | `tap_files_sha256`.
  - Optional `served_law {first,last,constant}` (g1d cohort key).
- `host/receipt.json` (or `receipt.json`):
  - `status`; `default_protocol_complete` (False gives INCOMPLETE, so prefixes are never scored).
  - `protocol.metric_evaluation_steps`; `observations[].metrics`; `recipe`; `case.sampling`; `runtime.device`.
- Atoms: `exact-tap.json` with `checks` | `records` of `{step, table_sha256, served_source, table_key?}`
  (`table_key` defaults to `step{S}`), plus `exact-tables.npz`. B3 and B4 (`run_h1`) layouts are both covered by
  tests.
- g1d: `raw-draws.npz` keys `step{S}_view0_samples`, shape `(card.sampled.n, 1)`.

Card fields B5 defines (step B must use these names):
- `card["thresholds"]` = `thresholds_block(...)` =
  `{rule, branch, gates{metric+op:{tau,zero,...}}, admitted, admission_failures, derivation_sha256}`.
  tau and zero are on the badness scale. A null/absent block means NOT_FROZEN, so cells are NOT_MEASURED and
  selection is BLOCKED.
- Per gate: `metric, op, cls ("mass"|"scale"), badness?, lattice? (mass), eps_g? (float|"witness"|null),
  original? (continuous gate with no defect)`.
- `structural` entries (`[m,"==",v]`, `[m,"==",v,[defects]]` or a dict) and `structural_catches {metric+op:[defects]}`.
  `validity` entries are `"rows==N"`, `"sum_w==1"`, `"finite"` or `[key,op,val]`.
- `cohort` = `"atoms"`|`"continuous"`.
- `sampled = {n, alpha, G, defect_quantile, robust_B, robust_seed, threshold_n?, admission_n?}`.
- `law` = optional g1d spec (otherwise the master `api_gaussian1d` case spec).
- Card files are `declarations/<identity>.json`; the manifest is `declarations/manifest.json` | `MANIFEST.json`.

Deviations / decisions:
- `board_v3` has no default output paths: step D must pass `--md O/leaderboard.md --json ...` explicitly.
- Continuous per-check percentiles are order statistics (numpy lower/higher) on lexicographic keys, not
  interpolated, and are not widened to contain the observed key.
- Dominance/Pareto is partitioned by cohort-key groups. A candidate with no complete gating vector is listed
  `ineligible` for layering.
- Mass gates must be `<=` on the badness scale (a raw `>=` mass gate declares `badness:"1-x"`) and must declare a
  lattice. Only `==` structural ops are supported.
- Exceedance ulp pin 1e-9. Bootstrap stream `default_rng([seed,b])`.
- INVALID = sha mismatch, receipt/cell disagreement, a table refused by `score_table`, or a scoring crash (never
  FAIL). NOT_MEASURED = no card or card not admitted.
- The g1d cohort key omits sigma and uses `served_noise=undeclared` unless the sampling text says
  `output_noise=False`.

Open questions:
- Step E: `run_h1 --out` must point at `runs/api-line3-shapes-exact/<candidate>/` for `score_cells` to pick the H1
  cell up. Otherwise the board says "not run".
- Owner: are the order-statistic percentiles and `inf` exceedance (scale `>=` with x<=0) acceptable?
- Should the g1d cohort key include sigma or the served-noise flag from the case?
- Master hygiene: an earlier test import wrote
  `wt-master-0181/experiments/forge/__pycache__/calibration.cpython-312.pyc` (a git-ignored dir) before
  `sys.dont_write_bytecode` was added to the tests and `score_cells._master()`. Later runs write nothing under
  master. The file was left in place for the owner to remove, because master is read only for builders.

## B6: semantic controls (SPEC-A 6): `controls/run_controls.py`, `controls/controls-A.json`

**Built.** A single entry point, `controls/run_controls.py`, runs the eight SPEC-A section 6 controls and, with
`--tests`, every `tests/test_*.py` in a fresh process. It writes `controls/controls-A.json`, which has one entry
per control (`{id, name, status PASS|FAIL|BLOCKED, evidence, command}`), plus the test-suite counts, source shas and
a master-hygiene diff.
- Run outputs go only to `runs/_stepA_controls/`. Logs are JSON lines: `logs/run_controls.log` and
  `logs/controls__*.log`.
- `torch.set_num_threads(1)` is set and bytecode writing is off (`sys.dont_write_bytecode`, `-B`,
  `PYTHONDONTWRITEBYTECODE`).
- `--only 1,4` merges the listed controls into the existing JSON.
- The command, run from v3, is:
  `PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy --with pytest --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" python -B controls/run_controls.py --tests`

A control is FAIL if any of its sub-checks fails or it raises unexpectedly. It is BLOCKED only if a required
capability is missing (for example, no media dependencies, or a recipe whose tap is pin-blocked in control 1).
Every sub-check is recorded with its own evidence.

**Results (final run, all 8 PASS, 0 master files written):**
1. **Membership, PASS.** ring8 acquire, 20-update prefixes, unified_v20 and empf.
   - 21 checks x 4096 served draws per recipe: 0 violations, max deviation 0.0. Every draw bitwise-equals a table
     row, all 256 rows are hit, and the 21 table shas are distinct.
   - The check is an independent nearest-row test against `exact-tables.npz`. The tap's recorded deviation was
     reproduced to 1e-12.
   - Pins were present at every check, and the served source was `fast`.
   - Negative control: one draw moved by 1e-3 was caught by both my check and `tap.membership`.
2. **Tap non-interference, PASS.** 50-update unified_v20 prefix, tapped vs `--no-tap`.
   - Identical: `batch_sequence_sha256`, `initial_state_sha256`, `initial_models`, observation steps (25 checks),
     receipt observation metrics (exact equality), per-check host outcomes (equality only, values not stored),
     recipe, `observations.npz` and the final-state digest.
   - Non-vacuous: the tap made 25 reads, and the state and table changed between the first and last check.
3. **Forbidden fallback, PASS.**
   - atlas and e22 cells are BLOCKED at update 0 with the reason "tap pin: DV12/latent perturbation active:
     recipe.continuous_policy='dv12', trainer.policy.controller=...DataDriftController".
   - A test-only `ExactTap` subclass whose `_serve_table` raises gives an ERROR cell (not BLOCKED).
   - In all three cells: `score_cells.score_cell` passes the status through with no numbers, there is no
     `exact-tables.npz`, there are no metric values or verdict in `cell.json`/`exact-tap.json`, and the injected
     scorer is never called.
4. **Wrong evaluator, PASS (25 checks).** `score_table` accepts a synthetic (256,2) table (positive control). It
   refuses:
   - ring8 and line3 oracle dicts, a bare oracle dict and a metrics dict. `h1_host.score_line3_table(oracle)` and
     `gap_v3.derive_exact(witness=oracle)` refuse them too.
   - sha mismatches: a 1-ulp change, an unrelated sha and a row permutation.
   - wrong shapes: (255,2), (257,2), (256,1), (128,2), (256,3), (256,) and (512,2) on hold; (256,2) and (255,1)
     on H1.
   - also: list input, an int dtype, float64 not representable in float32, and the gaussian1d identity.
5. **Damage (synthetic laws only), PASS (62 checks).** Thresholds were derived by `gap_v3.derive_exact` +
   `thresholds_block` on synthetic catalogs that mirror `RING8_CATCH` / `LINE3_CATCH`. The rings use
   r=2.5, sigma=.10, 256 rows; the line3 law is N(-2.2,.35)/U(.1,1.1)/Laplace(2.8,.15), masses .45/.35/.20.
   - For each gate, k witness rows were moved one at a time. `rank_v3.check_key` was checked against
     `joint_gate` at every k.
   - First flip k* (predicted vs observed):
     - ring: mass_tv 12 (12), hq 122 (122), modes==8 32 (32), max_cov_eigen 2, min_cov_eigen 20,
       max_radial_ks 1.
     - line3: mass_tv 20 (20), min_mass_ratio 26 (26), outlier_mass 2 (2), comp_w1 3.
6. **Fresh-process import order, PASS (23 checks).** Three fresh processes: master-first, v3-first and a repeat of
   master-first.
   - Identical across processes: the initial state digest of the ring8 unified_v20 fixture built as the protocol
     builds it (see deviations), the resolved recipe dict, and `score_table` output on a synthetic table.
   - Importing v3 changes none of: DEFAULT_RECIPE, the `api_vectors.list_cases` and `api_contract.discover`
     digests, VectorFixture/ParticlePrior/GANTrainer/Gaussian1DFixture attributes (digest and object identity),
     names already present in the probed master modules, module origins, or the global RNGs.
   - The `lib` namespace resolves `lib.toy_models` to master and `lib.common` to v3 in both orders.
7. **Runner parity (SPEC 4.3), PASS.** `h1_host.exact_run` on the master ring8 fixture vs
   `api_run.run_case(steps=100)`, unified_v20. Both are COMPLETE, and the following are identical:
   - protocol block; observation steps (25 checks); per-check host metrics and outcomes (equality only).
   - `initial_state_sha256`, `initial_models`, `batch_sequence_sha256`.
   - 8 receipt fields, `observations.npz` and the final-state digest.
   - The v3 loop log has one JSON line per check plus an end event.
8. **Evaluator parity (SPEC 2.1), PASS.** On 4 synthetic random sets, `ring8_exact_metrics(rows=None)` equals
   master `ring_metrics` within 6.2e-15, which is under the 1e-12 tolerance. The sets were shift (0,0), shift
   (1,0), float32-rounded and a wide low-hq set. Preconditions were checked first. Negative control: moving one
   point by .05 breaks parity.

**Tests.**
- Prescribed command (no media deps): 196 passed, 6 skipped (the media-dependent `test_tap` cases), 0 failed.
- With media (the `--tests` run recorded in controls-A.json): 206 passed, 0 failed. By file: board_v3 8,
  exact_eval 39, gap_v3 20, h1_host 27, line3_law 46, rank_v3 15, tables 41, tap 10.

**Deviations / decisions.**
- **Media dependencies.** Controls 1, 2, 3 and 7 need matplotlib and Pillow, because master `run_case` renders
  `goal.gif` and the runners refuse to start without them. They are added as `--with` flags. Without them these
  controls report BLOCKED, never PASS.
- **Control 6 fixture construction.** The fixture is built and digested inside master
  `reproducible_execution(seed=0)`, as `run_case` and `exact_run` do. A bare `contract.build` outside that context
  checkpoints the ambient global torch CPU RNG (`GANTrainer` state `cpu_rng` = `torch.get_rng_state()`,
  `particlegan/training.py:1703`; `construction_rng` restores the caller's RNG). torch 2.15 seeds its default
  generator randomly per process: `torch.initial_seed()` differs in every fresh process. So a bare-build digest is
  process-random, even between two master-first processes.
  - The control checks this explanation rather than assuming it. Bare builds differ only in `trainer/cpu_rng`, and
    equally between two same-order processes. Importing v3 consumes no RNG. In the master-first process, even the
    bare fixture is identical before and after the v3 import.
  - My first control-6 run compared bare builds and FAILed on this. That was a control-design error, not an
    import-order effect.
- **Control 5 hq damage** moves rows round-robin over all 8 modes to 4 sigma. On this synthetic law, the hq flip
  needs 122 moved rows (tau(1-hq)=0.4746), which is more than one mode holds. The synthetic ring sigma is .10
  rather than .12, because `ring8_oracle_metrics` refuses r=d_min/(2 sigma)=7.97 (error bound > 1e-12).
- **Host outputs and thresholds.** Prefix host outcomes are compared for equality only. Neither metric values nor
  pass/fail outcomes are written to controls-A.json; only field names appear. The master host's own receipts and
  stdout under `runs/_stepA_controls/` do contain its per-check bound strings, as any `run_case` output does.
- No declared witness/defect table, g1d oracle/defect replicate or H1 law is evaluated or trained on. Controls 4,
  5 and 8 use synthetic laws and tables only.

**Open questions.**
1. Master `lib` and v3 `lib` form a single namespace package, because neither has an `__init__.py`. It works today
   because the filenames are disjoint. If either side adds a same-named module, it would shadow the other
   depending on sys.path order. Should v3/lib get a distinct package name before step B?
2. v3 modules are importable both as `lib.X` (B3) and as top-level `X` (B4/B5, exact_eval fallback), which creates
   two module objects with separate globals. No control is affected today. Should we pick one import style?
3. Any digest of a master fixture built outside `reproducible_execution` is process-random under torch 2.15,
   because `cpu_rng` captures the ambient default seed. Step B/E receipts should only cite digests taken inside the
   protocol context, as `run_case` does.
4. Master hygiene: pre-existing `__pycache__/*.pyc` under the master worktree (e.g. `api_run` 18:13 MST) predate
   this builder's session (18:25 MST). No master file was written or changed during the B6 runs (mtime walk
   recorded in controls-A.json).

## Fixer (step A): confirmed review findings R1-R5
All 28 confirmed findings were applied. None was declined. One optional sub-suggestion was declined (R1-M2: tightening the line3 mix_ks bound). Regression tests are named under each finding. The final runs are summarised at the end of this section.

**Finding status**
- **R1-M1 fixed.**
  - `line3_law.Line3Law.cell_index` and `in_core` now document the edge convention. Comparisons use the stored float32 value in float64, so a row nominally on an edge can land on either side. For example, float32(-0.3) lies in c0, and float32(-3.2) is outside a core whose lower end is -3.2.
  - New `edges()` and `edge_margin(x)` (returns margin and edge), plus `EDGE_MARGIN_MIN = 1e-6`.
  - Test: `test_edges_compare_stored_float32_values_and_edge_margin` (synthetic law SYN_A only).
  - **Step B/C action:** check `edge_margin` of the declared witness/defect tables against `EDGE_MARGIN_MIN` before freezing. It was not run on DECLARED in step A (hard rule 1).
- **R1-M2 fixed.**
  - `gap_v3.derive_exact` admission check (a) also evaluates each gate at the oracle value widened by its stated bound, via `oracle_error_bound`: `error_bounds[metric]`, else the scalar `error_bound`, else 0. A non-numeric or NaN bound becomes inf.
  - An oracle that passes only inside its bound gives the admission failure "(a) ... only inside its stated error bound (INDETERMINATE)". Each gate records `passes_at_error_bound`.
  - The line3 `mix_ks` bound is conservative (it is a Lipschitz grid bound, not the value's accuracy). A card should say so.
  - **Declined (optional):** tightening that bound. This is a B1 evaluator change with no correctness need now.
  - Test: `test_oracle_pass_inside_its_error_bound_is_not_admitted`.
- **R2H-1 / R5-2 fixed.**
  - `run_h1._load_card` requires gap_v3, so there is no ImportError fallback. It runs `check_card(card, "exact")` and refuses unless `card_state` is ADMITTED.
  - `h1_host.card_gates` uses `gap_v3.is_admitted`: at least one admission flag must exist, and every flag (`thresholds.admitted`, `admission.admitted`, top-level `admitted`) must be exactly True. Otherwise it raises H1RefusedError (D5).
  - A NOT ADMITTED card never takes the lock.
  - Tests: test_h1_host and test_gap_v3, parametrized flag layouts.
- **R2H-2 / R5-1 fixed.**
  - `run_exact_vector.validate_card` / `card_thresholds` now read the `gap_v3.thresholds_block` layout through `gap_v3.frozen`. That is the only accepted layout; the old flat `{metric: tau}` block is refused.
  - `joint_gate` delegates to `gap_v3.joint_gate`, with readable `failed_bounds` and per-gate values keyed by gate key.
  - Tests: `test_runner_reads_gap_v3_thresholds_block_and_agrees_with_gap_v3`; test_tap synthetic cards were rewritten to this layout.
- **R2H-4 fixed.**
  - `validate_card` calls `gap_v3.require_admitted` before anything is created.
  - The hold prerequisite reads the acquire card through the same path, so a NOT ADMITTED acquire card cannot decide PREREQ_FAIL or continuation.
  - Test: `test_runner_refuses_a_card_that_is_not_admitted` (flag False / absent; the output dir is never created).
- **R2H-5 fixed.**
  - The retry identity binds `v3_source_sha256`: a sha per file in `run_h1.V3_BOUND_SOURCES` (run_h1, common, h1_host, exact_eval, line3_law, gap_v3, served_pins).
  - It also binds `master_source_sha256`: one sha over every `*.py` file under master `particlegan/`, `benchmarks/toy_audit/` and `experiments/forge/`. The commit alone does not bind uncommitted worktree bytes.
  - The refusal message names "v3 and master source bytes".
  - lib/tap.py is not bound because H1 does not execute it; its own exact loop uses served_pins.
  - Tests: `test_retry_with_changed_v3_source_bytes_is_refused` and `test_retry_with_changed_master_source_bytes_is_refused`.
- **R3-1 fixed.**
  - `rank_v3.select` returns NO_COMPETENT only when candidates exist and every one has `competent is False`.
  - Otherwise the status is UNDETERMINED, with an `undetermined` list and the headline "no competent baseline determined on master 0.18.1 at seed 0 (non-numerical: ...)". H1 stays untouched.
  - Tests: test_rank_v3 and `test_undetermined_is_not_no_competent`.
  - **Owner note:** SPEC-A line 266 should name the UNDETERMINED outcome. SPEC-A was not edited.
- **R3-2 fixed.**
  - `score_cells.score_all` turns any H1 cell without a matching SELECTED candidate into INELIGIBLE "H1 present without a matching selection", keeping `original_status`, and logs `h1_ineligible`.
  - The board's H1 line prints the selection's own h1 statement.
  - Test: `test_h1_without_matching_selection_is_ineligible`.
- **R3-3 fixed.**
  - The continuous branch requires the zero point strictly on the passing side: zero < tau for `<=`, zero > tau for `>=`, with zero > 0 and finite. Otherwise tau is None with "zero point not strictly on the passing side".
  - `rank_v3.exceedance` raises CardError when tau == w, when either is non-finite, or when a scale value is non-positive.
  - Tests: `test_zero_point_equal_to_tau_is_not_a_valid_zero` and `test_exceedance_refuses_degenerate_frozen_thresholds`.
- **R3-4 fixed.**
  - Continuous cards must carry every key in `gap_v3.CONTINUOUS_SAMPLED_KEYS` (n, alpha, G, threshold_n, admission_n, robust_B, robust_seed), and the threshold_n/admission_n checks are unconditional.
  - `score_continuous` reads `card["sampled"]["n"]` with no 4096 fallback.
- **R3-5 fixed.**
  - `rank_v3.robust_pass(card, draws, batch_scorer, *, chunk)` has no B= or seed= override; it reads `sampled.robust_B` and `robust_seed` from the card.
  - A missing or bad value raises CardError.
  - Test: `test_robust_pass_takes_B_and_seed_only_from_the_card`.
- **R3-6 / R5-3 fixed.**
  - On the exact branch, `check_card` refuses a structural entry without catching defects, from inline catches or `structural_catches`. Admission check (d) is therefore never vacuous.
  - Test: `test_structural_entry_without_catching_defect_is_refused_on_exact_branch`.
- **R3-7 fixed.**
  - `score_cells._protocol_steps` returns:
    - INVALID when there is no host receipt;
    - INCOMPLETE when `default_protocol_complete` is not True;
    - INVALID when metric steps or default/updates are missing, when updates != default, or when the steps are not 24 increasing post-update checks ending at 1200.
  - There is no "all recorded steps" fallback.
  - Test: `test_complete_cell_needs_receipt_and_full_protocol` (7 cases).
- **R3-8 fixed.**
  - `board_v3.fail_cause` attributes a sampled FAIL whose observed sustained check PASSES to "robust-pass LCB (observed sustained PASS)", not to a gate. The explanations and nearest-to-pass text say so.
  - Test: `test_robust_lcb_fail_is_not_attributed_to_a_gate`.
- **R3-9 fixed (erratum).**
  - B5 above documents the ratios lattice as `{"kind":"ratios","denominators":[a_k],"rows"}`. That is wrong: the key is **`alloc`**, i.e. `{"kind":"ratios","rows":256,"alloc":[a_k]}`, as gap_v3, SPEC-A and control 5 use it.
  - `gap_v3.check_lattice` refuses a ratios lattice without `alloc` with a CardError, not a KeyError.
- **R4-1 fixed.**
  - New `tests/conftest.py` sets `sys.dont_write_bytecode = True`.
  - run_h1, run_exact_vector and run_g1d_v3 set it at import; every documented command keeps `PYTHONDONTWRITEBYTECODE=1` and `python -B`.
  - The run_controls hygiene section now also lists `master_files_newer_than_spec_a` (the equivalent of `find MASTER -newer SPEC-A.md`, .git excluded), split into "pre-existing before this run" and "appeared or changed during this run".
  - **Erratum to B6 result 4:** "no master file written" covers only the controls run itself. The 17 stray `.pyc` files under master `__pycache__` were written during the step-A build (18:13-18:17 MST), by an entry point running without bytecode writing disabled. They predate the B6 runs. They are reported, not deleted; deleting them in the read-only worktree is the owner's call.
- **R4-2 fixed.** Control 2 now has negative controls: three test-only ExactTap subclasses, with master classes untouched, each run as a 50-update unified_v20 prefix:
  - (a) a draw from `fixture.data_rng` after each read, detected downstream (batch sequence, final state digest, host metrics);
  - (b) a one-ulp `nextafter` nudge of the first G parameter after the first read, detected downstream (final state digest, metrics);
  - (c) the same nudge inside the read, where the tap's own state-digest guard ends the run ERROR (TapInterferenceError).
  - Scope: an RNG stream outside `fixture.state_dict()` (e.g. the global torch RNG) is invisible to the guard and detectable only downstream.
- **R4-3 fixed (census, branch still unverified).**
  - Control 3 enumerates every master 0.18.1 preset, with names parsed from `get_recipe`'s own unknown-name error: 45 presets, all constructible.
  - Only atlas, e22 and e22_routed have serve_average > 0 (4.0), and all three are DV12, so the tap BLOCKs them on the pin first. No preset has serve_average > 0 without a continuous policy.
  - The tap's averaged-serving branch (`served_source='averaged'`) is therefore not reached by any eligible preset. It remains unverified on real runs and is covered only by unit tests.
- **R4-4 fixed.** Control 1 now checks:
  - all 256 rows are hit at every check;
  - chi-square uniformity of row hits (df 255, min p > 1e-6);
  - a tolerance-edge negative control: the best-isolated draw moved by 2x its own tolerance is flagged, and by 0.5x is accepted, by both the independent check and `tap.membership`.
  - Evidence statement: DV12 detection is pin-based; membership is defense in depth (blind below 1e-5*(1+max|x|)).
- **R4-5 fixed.**
  - `runs/_stepA_controls/NOT-EVIDENCE.txt` and `runs/_stepA_prefix/NOT-EVIDENCE.txt` are rewritten by every run_controls run.
  - score_cells lists `runs/_stepA_*` as ignored and never ingests them.
  - Test: `test_stepA_plumbing_dirs_are_never_ingested`.
- **R4-6 fixed (erratum).**
  - The B1 figures "~3.7e-5" (cross-cell leakage) and "~1e-4" (oracle bounds for the declared law) are analytic or hand-derived, not evaluator outputs. 3.7e-5 is the closed form 0.5*exp(-(2.6-1.46)/.12) for the declared Laplace parameters; ~1e-4 is an order-of-magnitude statement.
  - `line3_oracle_metrics(law=DECLARED)` was never called by v3 code. Grep: every call in lib/run/tests/controls passes a synthetic law (LEAKY, SYN_A, the control-4/5 synthetic laws).
  - The figures are non-evidential and must not be used for step C.
- **R4-7 fixed.**
  - New stdlib module `lib/served_pins.py` holds the pin rules shared by the tap (`served_law_pins`), the H1 host and the scorer.
  - `score_atoms` re-verifies the tap document before reading any table: known schema; status CLOSED; no blocked_reason or error; a non-empty check list; every check's recorded served-law pins, including `serve_call`, weights and the served_source formula; `membership_max_ratio` finite and <= 1. A failure gives INVALID "exact tap not verified: ...".
  - The H1 exact_loop document now starts RECORDING and becomes CLOSED at finish.
  - Control 3 forges COMPLETE cells, with a full-protocol receipt, a planted table and re-bound shas, beside the real BLOCKED (e22) tap, the real ERROR (raising) tap and a RECORDING tap. All three are INVALID with no numbers.
  - Positive control: a real CLOSED 5-update tap passes the same verification, and the forged cell stops at INCOMPLETE (missing metric steps).
  - Tests: `test_forged_complete_cell_beside_an_unverified_tap_is_invalid` (9 cases), plus test_tap and test_h1_host pin tests.
- **R5-4 fixed.**
  - `validate_card` no longer runs its own 3-element structural check; `gap_v3.check_card` / `structural_entries` decide.
  - Test: `test_runner_accepts_every_structural_form_gap_v3_accepts` (list3 + structural_catches, list4, dict).
- **R5-5 fixed.** `score_cell` returns INVALID when:
  - cell.json's identity differs from the directory identity;
  - any recorded recipe name (cell `recipe_requested`/`recipe_name`/`recipe.name`/`resolved_recipe.name`, receipt `recipe.name`) differs from the directory recipe;
  - a hold COMPLETE/PREREQ_FAIL cell's `card.file_sha256` is not the acquire card being scored.
  - Test: `test_provenance_mismatches_are_invalid`.
  - Control 3 now passes the real recipe name (unified_v20) for the raising-tap cell.
- **R5-6 fixed.** The H1 board line no longer repeats "not run".

**Other changes**
- Threshold layout: the runners accept only the gap_v3 `thresholds_block` layout `{rule, branch, gates:{"<metric><op>":{tau,zero,...}}, admitted, admission_failures, derivation_sha256}`.
- Step B/C to-dos:
  - edge margins of the declared tables (R1-M1);
  - a note in the card that the mix_ks bound is conservative (R1-M2);
  - the SPEC-A line-266 wording (R3-1);
  - the owner's decision on the 17 stray master `.pyc` files (R4-1).

**Final runs (fixer)**
- `tests/`: 259 passed, 0 failed (pytest -B, PYTHONDONTWRITEBYTECODE=1).
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - controls 1-8 all PASS (201 sub-checks);
  - the test suite inside it: 259 passed, every file exit 0.
- Master hygiene:
  - 0 files written, changed or removed during the run;
  - `find MASTER -newer SPEC-A.md` = 17 files, all the pre-existing stray `.pyc`, none new.

## Amendment B-0 (pre-freeze): DIVERGED outcome

**Defect.** A candidate whose served output went non-finite was mislabelled:
- BLOCKED, through the tap's TapPinError on membership;
- ERROR, through master score_case's ValueError;
- or "not determined".

That could make selection UNDETERMINED when the run is really a numerical FAIL.

**Declared semantics.** DIVERGED is a numerical FAIL (`common.OUTCOMES` += "DIVERGED"; `common.NUMERICAL_FAIL_STATUSES = ("DIVERGED",)`). It requires all of the following at a protocol check S:
- The served output the identity scores holds a non-finite value:
  - for ring8/H1, the exact 256-row table;
  - for g1d, the 4096 scored draws, only when master raises.
- The pins at S verify.
- The run stops at S: either the host refuses (master raises) or the runner/tap stops it.

Rationale: a NaN can never pass validity (SPEC-A 2). The deterministic seed-0 run was stopped by the recipe's own output, so its terminal window can never PASS, and competence is determined False. Infrastructure ERROR stays ERROR, and a pin failure stays BLOCKED.

**What changed (files under v3/)**
- `lib/common.py`: adds "DIVERGED" to OUTCOMES, plus `NUMERICAL_FAIL_STATUSES`.
- `lib/served_pins.py`:
  - adds `NONFINITE_MEMBERSHIP_REASON = "not computed: non-finite"`, `DIVERGED_FAIL_KIND = "diverged_nonfinite"` and `ServedOutputDiverged(RuntimeError)`;
  - adds `nonfinite_check_failures`, which requires:
    - nonfinite true;
    - pins verified;
    - membership ratio/dev null;
    - the exact membership reason.
  - `tap_document_failures(tap, rows, *, diverged=False)`:
    - Under the default, any nonfinite check or a non-null `diverged_step` is a failure.
    - With `diverged=True`, it accepts CLOSED/DIVERGED/ERROR doc status. The ordinary rules apply to `checks[:-1]`. Only the last check gets the membership exemption, and `diverged_step` must equal that check's step.
- `lib/tap.py` (ExactTap):
  - Pins are always read first. A pin failure is still BLOCKED, and a non-finite table never raises TapPinError.
  - `exact_read` returns `nonfinite` and skips membership on a non-finite table.
  - `membership()` refuses a non-finite table. It still raises TapPinError for non-finite draws against a finite table.
  - New `_record_nonfinite` writes the check with:
    - the table in exact-tables.npz and its `table_sha256`;
    - `served_source` and pins;
    - `nonfinite: true` and `nonfinite_entries`;
    - membership null with reason "not computed: non-finite";
    - `stopped_by` ("host" | "tap") and `host_error`.
    It then sets `diverged`, writes, and logs `tap_diverged`.
  - The observe wrapper catches a host refusal via `_after_host_refusal`, records it and re-raises master's error unchanged.
    - With a finite table it writes only a `host_refusal` note, so the run stays ERROR.
    - If master accepts a non-finite table, `_check` records it and raises `ServedOutputDiverged`.
    - Any observe after a recorded divergence is an error.
  - The doc gains `diverged_step` and `host_refusal`, and status() gains DIVERGED (pre-close).
- `run/run_exact_vector.py`: a new helper, `_diverged(receipt, tap)`, returns the DIVERGED evidence. It requires:
  - a last tap check that is nonfinite at `tap.diverged`, with verified pins;
  - no tap error/block;
  - receipt ERROR with `completed_updates == S`;
  - `checks[:-1]` equal to the receipt's observation steps.

  `_status` returns DIVERGED with "non-finite served table at update S (exact validity FAIL); host refused non-finite points: <head>" (or "the exact tap stopped the run: <head>"). This is checked after the two BLOCKED checks and applies before and after the hold prerequisite alike. A non-finite hold-prerequisite read raises, so it stays ERROR.
- `run/run_g1d_v3.py`:
  - On master's refusal, RawTap reproduces the scored draws with master's own sampling law in an isolated evaluation guarded by the state digest. It then records `nonfinite`, `reproduced`, `reproduction_law` and `host_error`.
  - DIVERGED requires:
    - `MASTER_NONFINITE_REFUSAL` in the receipt head;
    - receipt ERROR at S;
    - the last capture nonfinite at S with n == eval_samples;
    - earlier captures equal to the observations.
  - A finite reproduction is only a `host_refusal` note, and the run stays ERROR.
  - `run()` gains a test-only `capture_class` keyword.
- `lib/h1_host.py`:
  - `observe` returns a nonfinite exact record (unscored, `failed_bounds=["non-finite served table (exact validity FAIL)"]`) instead of raising on membership.
  - `exact_loop` saves the table and record with `stopped_by="tap"`, sets the doc's `diverged_step`, emits a `diverged` event and raises `ServedOutputDiverged`.
  - `membership_stats` refuses a non-finite table.
- `run/run_h1.py`:
  - `diverged_evidence` re-checks:
    - the doc (with `diverged=True`) and the npz sha;
    - non-finiteness;
    - `completed_updates == S == diverged_step`;
    - earlier records equal to the observations.
  - The cell gets label "not confirmed at seed 0 (diverged)", verdict FAIL, `diverged_step`, reason and fail_kind.
  - The run-once lock records DIVERGED as a completed attempt (`metric_produced` true), with `diverged_step`.
- `lib/score_cells.py`: new `score_diverged`, which runs these checks in order:
  1. admitted card;
  2. shas;
  3. receipt present;
  4. recipe names;
  5. receipt ERROR;
  6. `S == completed_updates`;
  7. prefix → INCOMPLETE;
  8. declared protocol, with S a protocol check;
  9. observations equal to the protocol checks before S.

  Then it calls `_verify_diverged_atoms` (ring8/H1) or `_verify_diverged_draws` (g1d).
  - `_verify_diverged_atoms` checks:
    - the doc under the exemption;
    - `stopped_by` matching the receipt head;
    - the npz table at S non-finite;
    - `exact_eval.score_table` returning valid False with a "non-finite" reason.
  - `_verify_diverged_draws` checks:
    - raw-draws.npz sha and shape (n,1);
    - non-finiteness;
    - master's refusal text;
    - g1d_scorer validity False with finite_fraction < 1.

  It records status DIVERGED, verdict FAIL, fail_kind "diverged_nonfinite" and `diverged_step`, with no v1/U/exceedance. Any failure gives INVALID. Hold cells accept DIVERGED with the same card binding.
- `lib/rank_v3.py`:
  - `competent` returns (False, "DIVERGED (non-finite served output) on <id> at update S").
  - Pareto marks a DIVERGED candidate ineligible ("numerical FAIL, no U") but not undetermined.
  - `select()` is unchanged.
- `lib/board_v3.py`:
  - cells render "FAIL (diverged @S)" (hold: "stability FAIL (diverged @S)");
  - DIVERGED counts among the FAIL causes ("diverged (non-finite served output)") and is excluded from the non-numerical "other" outcomes;
  - the H1 line reads "not confirmed at seed 0 (diverged) (exact FAIL: non-finite served table at update S)".
- Tests (synthetic laws only; the only training is ≤30-update master ring8/gaussian1d prefixes, never scored with a threshold):
  - `tests/test_tap.py`: +13 B-0 tests:
    - membership/exact_read on non-finite input;
    - a host refusal recorded as DIVERGED;
    - the tap stopping an accepting host;
    - a finite refusal staying ERROR;
    - pin failure staying BLOCKED;
    - `_status` units;
    - g1d divergence from master's refusal (nan and raise);
    - bitwise check that the g1d reproduction law reproduces the scored draws.
  - `tests/test_h1_host.py`:
    - non-finite membership;
    - observe on a non-finite table;
    - a 4-update ring8-prefix exact_loop divergence through `diverged_evidence`/`write_cell`, plus tampering;
    - three lock cases for DIVERGED.
  - `tests/test_board_v3.py`:
    - outcome registration;
    - served_pins units;
    - verified DIVERGED cells (tap and h1 layouts, g1d);
    - 13 tamper cases → INVALID;
    - prefix → INCOMPLETE;
    - unadmitted → NOT_MEASURED;
    - an all-FAIL/DIVERGED field → no competent candidate (with an ERROR → UNDETERMINED contrast);
    - board text.
  - `tests/test_rank_v3.py`: the competent rule with DIVERGED.
- `controls/run_controls.py`: new control 9 "diverged outcome (deliberate damage)".
- `controls/controls-A.json`: regenerated.

**Control 9 (real master run_case)**
- Setup:
  - api-ring8-acquire, unified_v20, `--steps 30`, outputs under `runs/_stepA_controls/`, k = 12.
  - Test-only v3 subclasses: `DamageTap(ExactTap)` and `FaultObserve(VectorFixture)`. Master classes are not patched.
- (a) NaN-damage to G's output layer after update 12 → DIVERGED at check 12. Verified facts:
  - master refused (receipt ERROR, `completed_updates == 12`);
  - pins verified, `stopped_by="host"`;
  - checks equal to [0,2,3,4,5,7,8,9,10] + [12];
  - the non-finite table is stored under its sha, and every earlier table is finite;
  - the doc verifies only under the exemption.
- (b) A plain RuntimeError in step after update 12 → ERROR, no `diverged_step`.
- (c) A plain RuntimeError in observe → ERROR with a `host_refusal` note (served table finite).
- (d) NaN after update 11 (a non-check update) → ERROR, because unified_v20's guard raises inside update 12; see open issue 1.
- score_cells:
  - the real 30-update prefix → INCOMPLETE (no verdict, scorer not called);
  - a forged full-protocol copy (checks after S removed, synthetic admitted card) with the real `exact_eval.score_table` → DIVERGED/FAIL, `nonfinite_entries` 512, validity {valid False, ["non-finite table entries"]};
  - `competent` → (False, "DIVERGED (non-finite served output) on <r8a> at update 12");
  - a tampered copy (finite table at S, every sha re-bound) → INVALID.
- Result: PASS, 20/20 sub-checks.

**g1d finding (master evidence, wt-master-0181 @ 03ab6ad13)**

Master raises on non-finite g1d draws, so g1d DIVERGED is reachable:
- `benchmarks/toy_audit/api_gaussian1d.py:53`: `list_cases` builds the gaussian1d cases with `_case(...)` and passes no `kind`.
- `benchmarks/toy_audit/api_vectors.py:556`: `_case(identifier, legacy, title, goal, *, kind="vector", ...)`, so the g1d kind is "vector".
- `api_vectors.py:808-817`: in `score_case` (L803), non-finite points return a structured FAIL only for the zero_tanh/native100/grid100 kinds. Every other kind, including "vector", reaches L817 `raise ValueError("the vector gate needs nonempty, finite row-major points")`.
- `api_vectors.py:876-877`: the gaussian1d scorer is chosen only after the finite check. `gaussian1d_quality.py:33` (`finite_fraction`) is therefore unreachable through `score_case`.
- `api_vectors.py:1175-1184`: `VectorFixture.observe` samples with `Generator(device).manual_seed(seed)` and `trainer.sample(n, generator=..., output_noise=False, fixed_first_n=False)`, then scores at L1184. `api_gaussian1d.py:73-74` delegates to it.
- `api_run.py:525`: completed updates are set only after `step()` returns. `api_run.py:543-547`: any exception becomes receipt ERROR with "API execution or metric error: <Type>: <msg>".

RawTap captures draws only after master scores them, so on a refusal the draws are reproduced. `test_g1d_reproduction_law_matches_the_scored_draws_bitwise` shows the reproduction equals the scored draws on finite checks.

**Open issues**
1. unified_v20's own guard ("ValueError: nonfinite direction_blend protected gradient") raises inside the next update when the output goes non-finite between checks. Such a run is a step-time ERROR, and its candidate is UNDETERMINED, not DIVERGED: the protocol only observes served output at checks. Control 9 (d) shows this. Most organic divergences may take this path. Whether a recipe guard's refusal should count as DIVERGED needs an owner decision; it is not implemented.
2. A non-finite hold-prerequisite read stays ERROR. This is unreachable in practice because check 1200 precedes it.
3. Non-finite draws against a finite table:
   - on ring8 they stay ERROR (master refuses first; the tap only notes `host_refusal`);
   - they are BLOCKED if a host accepts them.
4. A DIVERGED prefix is INCOMPLETE in score_cells and is never scored.
5. Production H1 DIVERGED scoring goes through `exact_eval.score_table(ID_H1)`, which returns invalid early on non-finite input without computing law metrics. The H1 tests use fake scorers (no H1 law computed).
6. A host refusal whose pins fail is BLOCKED. Pins are checked first by design.

**Final runs (B-0)**
- `pytest -p no:cacheprovider v3/tests` (python -B, PYTHONDONTWRITEBYTECODE=1): 296 passed, 0 failed (fixer baseline 259; +37). Per file:
  - board 50;
  - exact_eval 39;
  - gap 37;
  - h1_host 37;
  - line3_law 47;
  - rank 19;
  - tables 41;
  - tap 26.

  The only warning is torch's `torch.jit.script` FutureWarning.
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - summary PASS [1..9], 221 sub-checks (control 9: 20);
  - test_suite all_exit_zero true, with the same 296 per-file counts.
- Master hygiene:
  - controls-A.json reports 0 files written, changed or removed;
  - `master_files_newer_than_spec_a` = the same 17 pre-existing stray `.pyc` files, none new;
  - a stat snapshot of every master file (22,743 files, excluding `.git/`) is identical before and after;
  - `git status --porcelain` in the master worktree is empty.
- One stray `lib/__pycache__/common.cpython-315.pyc` in v3, from an inspection command run without -B during this amendment, was deleted. No `.pyc` newer than the amendment's start remains in v3.

### Fixer (B-0): review findings on Amendment B-0

**Finding 1 (major, `lib/tap.py`): an organic divergence caught by the recipe's guard inside the next update was ERROR. FIXED as an extension that needs owner ratification. SPEC-A is not edited.**
- Rule ("in-update stop"): the host's `step()` raises inside update S+1, and the served output at completed update S is non-finite with verified pins. The output is checked by an isolated, pin-checked read after the exception and before it propagates. Such a run is DIVERGED at S with:
  - `stopped_by="step"` and `protocol_check: false`;
  - `stopped_in_update = S+1`;
  - `host_error = "<Type>: <msg>"`;
  - the table stored under key `stop{S}` (g1d: `stop{S}_view0_samples`).

  Other outcomes of the post-failure read are only noted in `step_stop`, and the run stays ERROR:
  - a finite table;
  - a failing pin (never BLOCKED, because this read is not a protocol check);
  - a read error.
- Rationale:
  - The binding ERROR class means missing dependencies or crashes with finite output.
  - A NaN never passes validity (SPEC-A 2).
  - The deterministic seed-0 run was ended by the recipe's own guard on its own non-finite output, so it can never PASS.
  - Leaving it ERROR made selection UNDETERMINED on an outcome that is really a numerical FAIL.

  The owner's ruling is still needed. If the rule is rejected, remove `served_pins.STEP_STOP` from `stop_marker_failures`; every in-update record then fails the marker rule (runner: ERROR; scorer: INVALID).
- `lib/served_pins.py`:
  - adds `MASTER_NONFINITE_REFUSAL`, `RECEIPT_ERROR_PREFIX`, `CHECK_STOPS = ("host","tap")`, `STEP_STOP = "step"` and `stop_marker_failures`;
  - `nonfinite_check_failures` now checks the stop kind's fields:
    - step: `protocol_check is False`, key `stop{S}`, `stopped_in_update == S+1`, and a non-empty `host_error`;
    - host/tap: a protocol check with key `step{S}`;
    - anything else: unknown.
- `lib/tap.py`:
  - The step wrapper runs master's step inside a new `step_region(fixture)`.
  - On an exception, `_after_step_failure` does `exact_read(fixture, None)`. A non-finite read records the stop, sets `diverged` and logs `tap_diverged`. Otherwise it writes a `step_stop` note and logs `tap_step_stop`.
  - The doc gains `step_stop`.
- `run/run_exact_vector.py`:
  - the test-only forced prerequisite emulation runs inside `tap.step_region`;
  - the reason reads "non-finite served table at update S (exact validity FAIL); the run stopped inside update S+1: <head>".
- `run/run_g1d_v3.py`:
  - `RawTap.step` wraps master's step. On an exception, `RawCapture.after_step_failure` re-draws at completed update S with the recorded constant (n, seed) (master's capture law), isolated and guarded by the state digest.
  - Check-stop records now carry `stopped_by: "host"`.
  - `_diverged` is generalised to both stop kinds.
- `lib/h1_host.py`: `exact_loop` wraps `fixture.step()`. On an exception, `step_stop` uses `served_law_pins` (an H1PinError becomes a note), `served_table`, the digest guard and a shape check. It saves `stop{S}` and sets `diverged_step`, or writes the `step_stop` note, then re-raises.
- `run/run_h1.py`: `diverged_evidence` loads the record's `table_key` and applies `stop_marker_failures`.
- `lib/score_cells.py`:
  - `_evidence_stop` reads the last record's `stopped_by`.
  - For `in_update`, S need not be a protocol check, and the observations must equal the protocol checks ≤ S. Check stops keep "S is a check" and observations < S.
  - The record gains `stop_kind` ("in_update" | "protocol_check") and `stopped_in_update`.
  - `_verify_diverged_atoms`/`_draws` use the shared marker rule plus checks on key, `protocol_check` and `stopped_in_update`.
- `lib/board_v3.py`: in-update cells render "FAIL (diverged @S, stopped in update S+1)", and the H1 line gets the same suffix.

**Finding 2 (minor, `run/run_exact_vector.py` `_diverged`): looser than score_cells. FIXED.**
- `_diverged` now also requires `served_pins.nonfinite_check_failures(...) == []` and `stop_marker_failures(stopped_by, head, host_error) == []`.
- This is the same rule score_cells, `run_g1d_v3._diverged` and `run_h1.diverged_evidence` use:
  - host: MASTER_NONFINITE_REFUSAL is in the head, and the head equals the prefix plus the recorded host error;
  - tap: ServedOutputDiverged;
  - step: the head equals the prefix plus the recorded step exception.
- `_status` returns `protocol_check` and `stopped_in_update`.
- Unit test `test_runner_status_in_update_stop_and_marker_rule_unit`: these heads are all ERROR:
  - a non-refusal head under host;
  - a refusal head that differs from the recorded host_error;
  - a non-ServedOutputDiverged head under tap;
  - another exception, or a refusal head, under step;
  - an unknown stopper.
- `_fake_tap` now carries realistic membership-null and `host_error` fields.

**Finding 3 (minor, `controls/run_controls.py`): the hold identity's DIVERGED path was only unit-tested. FIXED by new control 10.**
- Control 10, "hold diverged around the prerequisite (deliberate damage)", runs real master `run_case` on api-ring8-hold with unified_v20, `--steps 30`, k=12, a synthetic admitted acquire card (`runs/_stepA_controls/c10-cards/`) and `--test-force-prereq-step` ≤ 100:
  - **before**: force 20, NaN after 12. Master refuses at check 12, giving DIVERGED at 12 (host); no prerequisite record.
  - **after**: force 6. The prerequisite PASSED (`hold-prerequisite.json`, state unchanged); then NaN after 12 gives DIVERGED at 12 (host).
  - **at**: force 11, NaN after 11. The prerequisite's in-step observe goes through tap routing to `HoldPrerequisite.handle`, where master refuses the non-finite points and `hold-prerequisite.json` records the error. The step-region read then records an in-update stop: DIVERGED at 11, stopped in update 12.
  - All three are DIVERGED, never ERROR. Each non-finite table is stored under its sha with verified pins.
  - score_cells:
    - the real prefix is INCOMPLETE;
    - forged 2400-update full-protocol hold copies re-verify DIVERGED/FAIL (after: `protocol_check`; at: `in_update`);
    - the same copies under another acquire-card sha are INVALID.
  - Result: 16 sub-checks.
- Control 9 is extended from 20 to 28 sub-checks:
  - (d) NaN after 11 is now DIVERGED at 11, stopped in update 12 (it was ERROR);
  - the new (e) `raise_in_step` (a plain fault inside step with a finite table) stays ERROR with a `step_stop` note `served_table_finite: true`;
  - a forged in-update full-protocol copy gives DIVERGED with `stop_kind` in_update and `competent` False;
  - two tampered copies are INVALID.
- `_forge_full_protocol_diverged` now takes `default` (1200 or 2400) and spaces the remaining checks evenly.

**Tests added** (+20; synthetic laws or ≤30-update master prefixes only, nothing scored against a declared table or law):
- `test_board_v3.py` +13:
  - in-update verified FAIL at 610/600;
  - 9 in-update tamper cases → INVALID;
  - in-update H1 layout and g1d;
  - a check-stop head that must equal the recorded host refusal.
- `test_tap.py` +5:
  - an in-update stop with a non-finite table;
  - a finite one stays ERROR;
  - a pin failure is noted, never BLOCKED;
  - the finding-2 runner unit;
  - g1d through real `run_case`: NaN at the entry of update 4 gives DIVERGED at 3 in-update, and a fault inside master's step (test-only VectorFixture subclass below RawTap) stays ERROR with a `step_stop` note.
- `test_h1_host.py` +2: an in-update stop on a ring8 prefix through `diverged_evidence`, and a finite one staying ERROR.

**Open issues (updated)**
1. RESOLVED, pending ratification: the guard-raise path is now DIVERGED through the in-update stop. A recipe guard that raises while the served output is still finite (for example a non-finite gradient with finite weights) stays ERROR with a `step_stop` note.
2. RESOLVED: the hold prerequisite's read runs inside the step region, so a non-finite prerequisite read is an in-update DIVERGED (control 10 "at").

Issues 3-6 are unchanged.

**Final runs (Fixer B-0)**
- `pytest -p no:cacheprovider v3/tests` (python -B, PYTHONDONTWRITEBYTECODE=1): 316 passed, 0 failed (B-0 baseline 296; +20). Per file:
  - board 63;
  - exact_eval 39;
  - gap 37;
  - h1_host 39;
  - line3_law 47;
  - rank 19;
  - tables 41;
  - tap 31.

  The only warning is torch's `torch.jit.script` FutureWarning.
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - summary PASS [1..10], 245 sub-checks (control 9: 28; control 10: 16);
  - test_suite all_exit_zero true, with the same 316 per-file counts.
- Master hygiene:
  - 0 files written, changed or removed;
  - `master_files_newer_than_spec_a` = the same 17 pre-existing `.pyc` files, none appeared;
  - `git status --porcelain` in the master worktree is empty.
- No `.pyc` newer than this fixer's start exists in v3 or master. The cpython-312 caches in `v3/{lib,run,tests}/__pycache__` date from 18:08-18:55, before this workflow, and were left in place.

## Amendment B-1 (pre-freeze): INELIGIBLE candidates

**Defect.** `rank_v3.competent()` returned None for any non-COMPLETE gating cell. atlas, e22 and e22_routed (continuous_policy='dv12') are BLOCKED by the exact tap on served-law pins, so they always stayed undetermined and NO_COMPETENT was unreachable.

**Declared semantics.** INELIGIBLE (candidate level): a BLOCKED gating pure-atom cell whose pin failure is a declared served-law configuration (DV12/latent perturbation, routed row control, non-particle prior, output postprocessing) is outside the cohort. It is excluded from the competence determination and listed in the scope line, never FAIL and never undetermined. A runtime pin failure (membership, served state, serve call) stays BLOCKED and leaves competence undetermined. The cell status stays BLOCKED; eligibility is a separate field.

**What changed (files under v3/)**
- `lib/served_pins.py`: a pin-failure classifier.
  - `PIN_CONFIG` / `PIN_RUNTIME`.
  - `_CONFIG_PATTERNS` (full-match) cover both the tap and the H1 message forms for: dv12, routed, prior_kind, prior_class, prior_code_law, num_particles, postprocesses, host_output_noise. Anything else is runtime (unknown counts as runtime).
  - Functions: `pin_failure_category`, `classify_pin_failure`, `classify_pin_failures -> [(class, message)]`, and `recipe_implied_config(decl)`, which maps a master `to_dict()` to the config categories it implies.
  - `CONFIG_LABELS` and `RECIPE_LEVEL_CONFIG`.
- `lib/tap.py`:
  - `TapPinError(reason, pins, failures)`;
  - `ExactTap.set_blocked(error)` records `blocked_failures` and `blocked_pin_classes`;
  - the exact-tap.json document gains both keys.
- `run/run_exact_vector.py`:
  - a BLOCKED cell.json carries `blocked_failures`, `blocked_failures_source` ("exact tap" | "host receipt head") and `blocked_pin_classes`;
  - the hold prerequisite BLOCK uses `set_blocked`.
- `lib/h1_host.py` / `run/run_h1.py`: `H1PinError(message, failures)`. A BLOCKED exact loop records `blocked_failures` / `blocked_pin_classes` in the receipt, the H1 exact document (now written on BLOCKED) and cell.json.
- `lib/score_cells.py`: `blocked_eligibility` sets `eligibility` on BLOCKED cells of api-ring8-acquire-exact and api-ring8-hold-exact.
  - **INELIGIBLE** only if all three hold:
    - (a) every recorded failure is config-class: re-classified by the scorer, and the recorded classes in the tap doc and cell.json must agree;
    - (b) the master `get_recipe(name).to_dict()` of the directory recipe implies at least one recorded category, and no recorded recipe-level category (dv12, routed, prior_kind, prior_code_law) is unimplied;
    - (c) provenance: verified shas including the exact-tap.json sha; every recipe name (the tap doc's is required) equals the directory recipe; tap schema/identity; tap status BLOCKED with `blocked_reason == "; ".join(failures)`; `checks == []` and no tables (the block is at the first check); `tap_pin_failures(blocked_pins) == failures`; the recorded pins and tap recipe values equal the declaration.
  - (a) without (b) gives INVALID "blocked reason not implied by the recipe declaration". Other (c) failures give INVALID "BLOCKED eligibility not verified".
  - Runtime, mixed or unrecorded failures give eligibility UNDETERMINED (the cell stays BLOCKED).
  - `score_all` adds `eligibility` / `ineligible_short` per candidate and `scope_ineligible {count, of, candidates, by_configuration, rule}`. INELIGIBLE survives an unadmitted gating card, because no number is involved.
- `lib/rank_v3.py`:
  - `competent()` order: (1) gating FAIL or DIVERGED gives False; (2) an INELIGIBLE r8a cell gives ("INELIGIBLE", reason); (3) any other non-COMPLETE cell gives None; (4) PASS/PASS gives True, else False.
  - `select()` drops ineligible candidates from both the competent and undetermined sets. NO_COMPETENT needs at least one eligible candidate with all eligible candidates False. With no eligible candidate the result is UNDETERMINED "(no eligible candidate: ...)". The trail gains `ineligible`, `ineligible_reasons`, `eligible` and `ineligible_rule`.
  - `pareto_layers` lists ineligible candidates separately, unlayered.
- `lib/board_v3.py`:
  - cells show "BLOCKED (ineligible: <short>)", and the competence column reads "INELIGIBLE (outside the pure-atom cohort; excluded)";
  - the Scope line lists the INELIGIBLE candidates with counts and by-configuration counts;
  - the explanations keep them out of the FAIL and non-numerical counts;
  - INELIGIBLE rows sort last, the Pareto section lists them unlayered, and the JSON gains `scope_ineligible` / `scope_ineligible_text`.
- Docstrings in all of the above state these semantics.
- `controls/run_controls.py`: control 3 extended. `no_substitute` allows the eligibility keys on BLOCKED records but no metric keys. Adds `_forge_blocked` and `_blocked_eligibility_controls`.

**Tests added** (+23; synthetic cells or ≤5-update master prefixes, nothing scored):
- `test_board_v3.py` +19:
  - classification unit tests;
  - `recipe_implied_config` on the master e22 / e22_routed / atlas / unified_v20 declarations;
  - INELIGIBLE: config-only and implied;
  - INVALID: not implied;
  - runtime and mixed BLOCKs stay UNDETERMINED;
  - 10 provenance tampers, each INVALID;
  - selection and board with ineligible candidates;
  - a runtime-BLOCKED eligible candidate keeps UNDETERMINED;
  - no eligible candidate;
  - INELIGIBLE under an unadmitted card.
- `test_rank_v3.py` +2: competent ordering; select excludes ineligible.
- `test_tap.py` +1, plus atlas assertions: TapPinError failures and the runner's blocked evidence.
- `test_h1_host.py` +1: an e22 BLOCKED H1 loop records config classes. atlas on the H1 host is mixed (see open issue 1).

**Control 3 (real master taps, `runs/_stepA_controls/`)**
- The real e22 and atlas DV12 BLOCKs score BLOCKED with eligibility INELIGIBLE, and `rank_v3.competent` gives INELIGIBLE beside a g1d PASS.
- The e22 copy relabeled unified_v20 (`c3-b1-forged-unified_v20-relabel`) is INVALID "blocked reason not implied by the recipe declaration", and competent is None.
- The forged runtime membership BLOCK (`c3-b1-forged-runtime-membership`) stays BLOCKED with eligibility UNDETERMINED, and competent is None.
- The forged mixed DV12 + membership BLOCK (`c3-b1-forged-mixed`) stays BLOCKED with eligibility UNDETERMINED.
- The scorer is never called.

**Open issues**
1. H1's "feature-cell selection on" pin is not an enumerated served-law configuration, so it classifies runtime. atlas on the H1 host is therefore a mixed BLOCK, never config-only. H1 is not a selection identity, so selection is unaffected; widening the list needs a declared amendment.
2. The host-level config categories (num_particles, postprocesses, host_output_noise) count toward INELIGIBLE only beside a recipe-implied category, because a host override is not a recipe declaration. A cell with only host-level config failures is INVALID.
3. A config BLOCK must come at the first check (`checks == []`). A config pin failure after recorded checks is INVALID.
4. INELIGIBLE is kept when the gating cards are not admitted (it involves no number).
5. A g1d numerical FAIL outranks INELIGIBLE (order step 1), so such a candidate counts as eligible and False.
6. e22_routed cannot be built on the ring8 host: `contract.build(..., recipe_name='e22_routed')` raises ValueError ("GANTrainer requires row_policy='independent'"), and a 2-update runner probe (`run_exact_vector`, output in /tmp, discarded; not evidence) ended cell ERROR "API execution or metric error: ValueError: ...". Its cell is therefore ERROR, not BLOCKED, so it stays undetermined (never INELIGIBLE) unless a declared change maps that build refusal to a routed-config BLOCK. That mapping is not implemented here, and it decides whether NO_COMPETENT is reachable when e22_routed is in the field.

**Final runs (B-1)**
- `pytest -p no:cacheprovider v3/tests` (python -B, PYTHONDONTWRITEBYTECODE=1): 339 passed, 0 failed (B-0 baseline 316; +23). Per file:
  - board 82;
  - exact_eval 39;
  - gap 37;
  - h1_host 40;
  - line3_law 47;
  - rank 21;
  - tables 41;
  - tap 32.
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - summary PASS [1..10], 253 sub-checks (control 3: 35);
  - test_suite all_exit_zero true, with the same per-file counts.
- Master hygiene:
  - 0 files written, changed or removed;
  - the same 17 pre-existing `.pyc` files;
  - `git status --porcelain` is empty;
  - no `.pyc` newer than the B-1 start marker exists in v3 or master.

### Fixer (B-1): review findings on Amendment B-1

**Finding 1 (major, `lib/rank_v3.py`): NO_COMPETENT was unreachable because e22_routed ends ERROR (master `GANTrainer.__init__` refuses `row_policy != 'independent'` before any fixture exists), not BLOCKED. FIXED as an extension that needs main-session ratification. `declarations/` is not edited.**
- Rule ("master build refusal"): a run is a config BLOCK with config category `routed` only when all of these hold:
  - `run_case` returns ERROR with 0 updates, no observation and `recipe` None;
  - the ExactTap never attached (no fixture, check, table, error or block);
  - the receipt head is exactly `"API execution or metric error: ValueError: " + MASTER_ROUTED_BUILD_REFUSAL`;
  - `get_recipe(name)`'s declaration implies routed rows.

  Its single failure is "routed control active: recipe.row_policy='<p>' (master GANTrainer refused to build the host: no trainer, no update, no served table)". DV12 is not listed because it was never observed. Any other build exception stays ERROR (undetermined), never BLOCKED or INELIGIBLE.
- Rationale:
  - AGENTS.md: a host that lacks a mechanism reports BLOCKED.
  - Master already maps its own host refusals (UnsupportedRecipeOverrides) to BLOCKED.
  - The refusal is a property of the declared recipe, not a crash: no trainer is built, nothing is served and nothing is measured. Leaving it ERROR made selection undetermined forever while e22_routed is in the field.
- **Ratification needed.** To withdraw, delete the `"routed"` entry of `served_pins.BUILD_REFUSALS`. The runner then gives ERROR again, and the scorer gives any existing build-refusal record INVALID ("not a declared master build refusal").

  If the extension is not ratified, the policy text (`declarations/make_declarations.py`, owned by the main session) must state that NO_COMPETENT is unreachable while e22_routed is a frozen candidate. The other option is to exclude e22_routed by declaration.
- `lib/served_pins.py` adds:
  - a full-match config pattern for the build-refusal message (category `routed`);
  - `TAP_PIN_SOURCE` / `BUILD_REFUSAL_SOURCE` and `DECLARATION_FIELDS`;
  - `MASTER_ROUTED_BUILD_REFUSAL` and `MASTER_BUILD_REFUSAL_SITE` (training.py lines 683-685);
  - `BUILD_REFUSALS`, `declaration_of`, `build_refusal_head`, `build_refusal_category` (exact equality) and `build_refusal_failures(head, decl)`.
- `lib/tap.py`:
  - `blocked_source` and `build_refusal` attributes. `set_blocked` sets `blocked_source = TAP_PIN_SOURCE`.
  - `set_build_refusal(failures, head, declaration)`. It refuses a tap that attached or already holds a check, table, error or block, and it refuses failures that do not re-derive. It records `build_refusal {receipt_head, category, master_site, declared_recipe, note}` and logs `tap_build_refusal`.
  - The doc gains both keys.
- `run/run_exact_vector.py`:
  - `build_refusal_evidence(receipt, tap, recipe)` applies the rule above after `run_case`;
  - `_status` gives BLOCKED "master build refusal: <failure>";
  - `blocked_failures_source` is "master build refusal".
- `lib/score_cells.py`:
  - `blocked_eligibility` accepts `blocked_source` only as None, `tap_pin` or `master_build_refusal` (anything else is INVALID).
  - A build-refusal record must have all of the following:
    - a never-attached tap (no pins, case or resolved recipe) recording the exact receipt head and category;
    - no resolved recipe in the receipt or cell.json;
    - the refusal literal present verbatim in the read-only master `particlegan/training.py` (`master_refusal_in_source`);
    - the first-check-BLOCK receipt checks (finding 4);
    - (b): the declaration implies `routed`;
    - `build_refusal_failures(head, decl) == failures`;
    - `build_refusal.declared_recipe` equal to the master declaration.
  - The INELIGIBLE record gains `blocked_source`, and its short reason ends ", master refused to build the host".

**Finding 2 (minor, `lib/score_cells.py`): the scored field was not tied to the frozen candidate set. FIXED.**
- `load_frozen_candidates(path)` reads `declarations/step-B/candidates.json` (schema `competent-baseline-v3-candidates-v1`, unique names, `count == len`) and binds it by sha256. When a `manifest.json` sits beside the file, its sha must match. The result is BOUND, MISSING or INVALID.
- `score_all(..., frozen_candidates=FROZEN_CANDIDATES)` (CLI `--candidates`) scores the frozen set ∪ the on-disk candidates:
  - a frozen candidate with no cell is shown as "not determined: frozen candidate with no cell (not run)", so the selection can never be NO_COMPETENT or SELECTED over a subset;
  - a scored candidate outside the set is shown but never selectable;
  - with no bound set, the selection is BLOCKED ("no frozen candidate set bound (...)"), next to the unadmitted-card BLOCK.
- Records gain `candidate_set {status, path, sha256, count, manifest, reason, missing, extra, scored, rule}`, and each candidate gains `frozen`. The board gains a "Candidate set" line, and its JSON gains `candidate_set` / `candidate_set_text`.
- The step-D scoring command needs the frozen set at its declared path. Tests and controls bind synthetic sets (`freeze()` in `tests/test_board_v3.py`).

**Finding 3 (minor, `lib/rank_v3.py`): INELIGIBLE hid an INVALID or ERROR g1d cell. FIXED (visibility only; the declared competent() order is unchanged).**
- The INELIGIBLE reason now ends "; other gating cells (not counted): <id>: <status>" for every non-COMPLETE other gating cell.
- `scope_ineligible.other_gating` records them. The Scope line shows "e22 (<short>; other gating: g1d INVALID (not counted))".
- Records gain `integrity`, a list of every INVALID cell with its reason. The board gains an "Integrity" line, and its JSON gains `integrity` / `integrity_text`. An INVALID gating cell of an INELIGIBLE candidate is therefore always visible.
- `INELIGIBLE_RULE` text is unchanged.

**Finding 4 (minor, `lib/score_cells.py`): `blocked_eligibility` did not check that the receipt matched a first-check BLOCK. FIXED.**
- A sha-bound host receipt is now required ("no sha-bound host receipt").
- `_first_check_block` requires the receipt to show:
  - status ERROR, `completed_updates == 0` and no observation;
  - `default_protocol_complete` not true;
  - the expected head: "API execution or metric error: TapPinError: <blocked_reason>" for tap pins, or the declared refusal head for build refusals.

  It also requires cell.json to show:
  - 0 updates and no observation step;
  - `execution_status` None or equal to the receipt's;
  - never scored.

  Any violation is INVALID "BLOCKED eligibility not verified: ...".

**Tests added** (+33; synthetic cells or real master runs with 0 updates, nothing trained or scored on declared tables):
- `test_board_v3.py` +29:
  - 9 finding-4 tampers in `BLOCKED_TAMPERS`;
  - 10 `BUILD_TAMPERS`;
  - `test_build_refusal_rule_unit`;
  - `test_build_refusal_config_block_is_ineligible`;
  - `test_build_refusal_mapping_withdrawn_is_invalid` (patches the v3 `served_pins.BUILD_REFUSALS`, not master);
  - `test_load_frozen_candidates_binding`;
  - `test_frozen_candidate_without_cells_keeps_selection_undetermined`;
  - `test_single_fail_subset_is_not_no_competent`;
  - `test_scored_candidate_outside_the_frozen_set_is_never_selectable`;
  - `test_no_frozen_candidate_set_blocks_the_selection`;
  - `test_invalid_gating_cell_of_an_ineligible_candidate_stays_visible`;
  - `test_build_refusal_candidate_in_the_selection_and_board` (NO_COMPETENT reached with e22_routed INELIGIBLE).

  The existing "pins contradict the declaration" tamper also re-heads its receipt.
- `test_rank_v3.py` +1: `test_ineligible_reason_keeps_a_non_complete_g1d_visible`.
- `test_tap.py` +3:
  - `test_build_refusal_evidence_unit`;
  - `test_set_build_refusal_records_and_status_unit`;
  - `test_e22_routed_master_build_refusal_is_blocked_and_other_build_errors_stay_error` (real master: e22_routed gives BLOCKED; ddgan gives ERROR "GANTrainer supports unconditional scalar GANs ...").

**Control 3 additions (real master runs, `runs/_stepA_controls/`; +15 sub-checks, scorer never called)**
- `c3-b1fix-forged-receipt-updates`: an e22 BLOCK whose re-bound receipt records 5 updates and an observation is INVALID (finding 4).
- `c3-b1fix-routed-build-refusal-e22_routed-p2` (real run):
  - cell BLOCKED "master build refusal: routed control active: recipe.row_policy='routed_paired' ...", with 0 updates and the exact master head;
  - the never-attached tap records it as config-class;
  - the scorer gives BLOCKED, eligibility INELIGIBLE and `recipe_implied ["routed"]`;
  - `rank_v3.competent` gives INELIGIBLE beside a g1d ERROR ("other gating cells (not counted): api-gaussian1d-acquisition-v3: ERROR").
- `c3-b1fix-forged-e22-relabel`: the same evidence relabeled e22 is INVALID "blocked reason not implied by the recipe declaration", and competent is None.
- `c3-b1fix-forged-other-build-error`: the same evidence re-headed with ddgan's master build error is INVALID "not a declared master build refusal".
- `c3-b1fix-ddgan-build-error-p2` (real run): stays ERROR with no `blocked_failures`, and the tap record is CLOSED with no BLOCK.

**Open issues**
1. Finding 1 is an extension until the main session ratifies it (see the withdrawal switch and the policy-text caveat above).
2. The g1d runner (`run/run_g1d_v3.py`) has no build-refusal mapping, so a g1d build failure of e22_routed stays ERROR. The control pairs the real r8a refusal with a synthetic g1d ERROR. Any non-COMPLETE g1d cell is shown in the reason and scope line but not counted, because the r8a INELIGIBLE comes first in the declared order.
3. H1 has no build-refusal mapping. H1 is never a selection identity, so selection is unaffected.
4. At step D the frozen set must exist at `declarations/step-B/candidates.json` (with a matching manifest entry when the manifest is present). Otherwise the selection is BLOCKED.

**Final runs (Fixer B-1)**
- `pytest -p no:cacheprovider v3/tests` (python -B, PYTHONDONTWRITEBYTECODE=1): 372 passed, 0 failed (B-1 baseline 339; +33). Per file:
  - board 111;
  - exact_eval 39;
  - gap 37;
  - h1_host 40;
  - line3_law 47;
  - rank 22;
  - tables 41;
  - tap 35.
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - summary PASS [1..10], 268 sub-checks, 0 failed (control 3: 50, was 35; the others unchanged);
  - test_suite all_exit_zero true, with the same per-file counts;
  - `master_writes` 0.
- Master hygiene:
  - `git status --porcelain` is empty;
  - 22744 files and 358 `.pyc` files, unchanged;
  - the stat snapshot sha `d8130f4dfbdcf1f5dec786c37f99bafe136e18bf` is identical before and after;
  - the controls report 0 master files written, changed or removed, and the same 17 pre-existing `.pyc` files newer than SPEC-A;
  - no `.pyc` newer than the Fixer (B-1) start marker exists in v3 or master.

### Post-fix verification (B-1): review findings on the Fixer (B-1) changes

Eight findings (7 minor, 1 info). No new outcome rule was added, so nothing new awaits ratification. The Fixer (B-1) build-refusal extension still awaits ratification, as stated above.

**Finding 1 (`lib/score_cells.py` `blocked_eligibility`): cell.json's own records were never cross-checked. FIXED.**
- The new `_no_evidence_beyond_block` returns INVALID "BLOCKED eligibility not verified" when cell.json records any of:
  - a divergence (`diverged`, `diverged_step` or `fail_kind`);
  - tap checks;
  - a `tap.status` other than BLOCKED;
  - an exact-tables name or sha;
  - `hold_prerequisite` or `raw_draws`.
- The same INVALID applies when any cell.json file map names exact-tables / hold-prerequisite(-table) / raw-draws, or when any such file exists in the cell dir or host/.
- The tap document must also have no `tables_file`, `diverged_step` or `host_refusal`.
- This covers both tap-pin BLOCKs and build refusals.

**Finding 2 (`_verify_shas`): the sha binding could verify a decoy. FIXED.**
- A recorded sha name must be a bare file name. A path separator, '.', '..' or an absolute path is refused.
- The name is resolved only with `_find`, the finder the scorer reads with. The `Path(name).name` fallback is removed.
- Every recorded (name, sha) pair is checked. Before, a later entry for the same name overwrote an earlier one.
- `_recorded_sha_names` returns exact bare names only.
- `blocked_eligibility` parses the tap document and the host receipt from one read each. It then requires the sha of those exact bytes to be one that cell.json records.
- COMPLETE and DIVERGED cells share the resolver, so they get the same refusal. Real runners record only bare names (`run_exact_vector`, `run_g1d_v3`, `run_h1`), so real cells are unaffected.

**Finding 3 (rows): a 64-row BLOCK was granted INELIGIBLE. FIXED.**
- These must all equal `common.ROWS` (256):
  - `tap.rows`;
  - for tap-pin BLOCKs, the recorded `blocked_pins.rows` and `serve_call.n`.
- Failures are re-derived at 256, never at a size the tap declares.

**Finding 4 (`load_frozen_candidates`): a missing manifest still gave BOUND. FIXED in the loader.**
- BOUND now requires both files beside `candidates.json`:
  - `manifest.json` (schema `competent-baseline-v3-manifest-v1`, whose `files` entry for the path carries the same sha);
  - `manifest.sha256` ("<sha>  manifest.json", as `make_declarations` writes it) matching it.
- A missing or unverified manifest is INVALID, so the selection is BLOCKED. `candidate_set.manifest` gains `sha256_file`.
- DECLINED in this scope: making `selection/queue.py` call `score_cells.load_frozen_candidates` and refuse unless BOUND. It is a one-line change for the main session, which owns `selection/`. Pinning the `candidates.json` sha in the policy is also left to the main session, which owns `declarations/`. Scoring is protected either way, because `score_all` refuses a non-BOUND set.

**Finding 5 (`lib/board_v3.py` explanations): INELIGIBLE counts contradicted the scope line. FIXED.**
- An ineligible-config cell (r8a or hold) counts as INELIGIBLE only when its candidate's `competent == "INELIGIBLE"`. That is the source the scope line uses.
- Any other such cell is listed in neither count, as "<name>: BLOCKED (ineligible config; candidate is a numerical FAIL via <reason>)" or "... candidate <competence>". This covers a g1d FAIL, which outranks INELIGIBLE (B-1 open issue 5), and a non-frozen candidate.
- Ranking is unchanged.

**Finding 6 (`score_all`): an extra (scored, not frozen) candidate made the selection UNDETERMINED. FIXED with the first option, which follows the declared text and adds no new rule.**
- The declared `ranking.no_competent` / `undetermined` text ranges over the eligible candidates, and the candidates are the frozen set.
- Extras are now excluded from the field passed to `rank_v3.select` and `rank_v3.pareto_layers`, and from `scope_ineligible.of`.
- They stay in `records.candidates` with `frozen` False, `competent` None and reason "not a frozen candidate: cells scored and shown, never selectable, not counted by the selection (was ...)". `pareto` is None.
- They are still listed in `candidate_set.extra` and on the board's Candidate-set line.
- `CANDIDATE_SET_RULE` is reworded to match. It is code text, not a declaration.
- If the owner prefers the earlier fail-safe (an extra makes the selection UNDETERMINED), that is a declared wording change to `ranking.undetermined` in `make_declarations.policy()`, owned by the main session, plus reverting `field` to `cands`.

**Finding 7 (`controls/capacity.py`): the card was refused only after the fit and the scoring. Confirmed by the strict-xfail test, and FIXED minimally.**
- `capacity.run` now calls `gap_v3.frozen(card)` first, which raises CardError on null or malformed thresholds.
- It also raises CardError when `card['id'] != identity`.
- Both checks run before `fit` and `exact_eval.score_table`.
- `run_admission` always passes `freeze(card)` of the same identity, so step C is unaffected.
- The strict xfail marker is removed. `test_run_refuses_null_thresholds_before_fitting_or_scoring` now passes, and `test_run_refuses_a_card_of_another_identity_before_fitting_or_scoring` is added.

**Finding 8 (info): `tests/test_capacity.py` and the conftest `slow` marker.** Both are kept. `controls/run_controls.py --tests` was rerun, so controls-A.json now records the current conftest sha and test counts. `source_shas` now also records `controls/capacity.py`.

**Tests added** (+19 passing, and the former xfail now passes). Everything is synthetic; no declared table or law is built, fitted or scored.
- `test_board_v3.py` +17:
  - 12 `REVIEW_TAMPERS`. Each first asserts the untouched cell is INELIGIBLE, then that the tamper gives INVALID with no eligibility:
    - divergence, 25 checks and DIVERGED status in cell.json;
    - recorded tables;
    - a recorded hold prerequisite;
    - a file map naming tables;
    - an unrecorded tables file;
    - a tap doc with a `diverged_step` or a `tables_file`;
    - a subpath decoy (the probe p1 B);
    - a '..' decoy;
    - tap rows 64.
  - `test_blocked_on_a_64_row_host_is_invalid` (probe p3 case 1);
  - `test_build_refusal_records_also_need_clean_cell_records`;
  - `test_verify_shas_refuses_non_bare_names_for_complete_cells_too`;
  - `test_scored_candidate_outside_the_frozen_set_does_not_undetermine_no_competent`;
  - `test_board_counts_ineligible_cells_by_the_candidate_determination` (the finding-5 probe).
  - `test_load_frozen_candidates_binding` is rewritten. It covers:
    - the probe p3 case 7 (no manifest gives INVALID);
    - a missing `manifest.sha256`;
    - a forged entry sha;
    - a wrong schema;
    - a sha line with the wrong sha or the wrong file name;
    - a manifest edited after its sha line;
    - a manifest that does not list the set.
  - `freeze()` now writes the step-B manifest pair (`write_step_b_manifest`).
- `test_capacity.py` +1, and the former strict xfail now passes.
- The reviewer's probes `/tmp/probe_b1/p1.py` (case B), `p3.py` (cases 1 and 7) and `p4.py` now give INVALID.

**Control 3 additions** (`_b1_review_controls`; copies of the real master e22 DV12 BLOCK under `runs/_stepA_controls/`; +3 sub-checks; the scorer is never called). Each of these forgeries gives INVALID:
- `c3-b1rev-forged-cell-tables-diverged`: cell.json records tables, 25 checks and a divergence;
- `c3-b1rev-forged-subpath-decoy`: the tap sha is bound to `sub/exact-tap.json`, and the real tap is edited without re-binding;
- `c3-b1rev-forged-64-row-host`: a self-consistent DV12-only BLOCK re-recorded at rows 64.

**Final runs (Post-fix B-1)**
- `pytest -p no:cacheprovider v3/tests` (python -B, PYTHONDONTWRITEBYTECODE=1): 402 passed, 0 failed, 0 xfailed. The baseline before this fix was 383 passed + 1 xfailed, with `test_capacity.py` added after Fixer (B-1). Per file:
  - board 128;
  - capacity 13;
  - exact_eval 39;
  - gap 37;
  - h1_host 40;
  - line3_law 47;
  - rank 22;
  - tables 41;
  - tap 35.
- `controls/run_controls.py --tests` regenerated `controls/controls-A.json`:
  - summary PASS [1..10], 271 sub-checks, 0 failed (control 3: 53, was 50; the others unchanged);
  - test_suite all_exit_zero true, total 402 passed;
  - `master_writes` 0.
- Master hygiene:
  - `git status --porcelain` is empty at HEAD 03ab6ad1;
  - 22744 files and 358 `.pyc` files, with an identical sorted `.pyc` list;
  - no master file is newer than the post-fix start marker;
  - the controls report 0 files written, changed or removed, and the same 17 pre-existing `.pyc` files;
  - no new `.pyc` exists in v3.
- `declarations/`, `admission/` and `selection/` were not edited. `make_declarations.py` and `run_admission.py` were not run.

### Main session (pre-freeze, after B-1 post-fix verification)
- `selection/queue.py` renamed to `selection/run_selection.py`: as a script its directory is `sys.path[0]`, so the
  file shadowed the stdlib `queue` module (`concurrent.futures.thread` and `torch.fx` both `import queue`). It now
  loads the frozen candidate set through `score_cells.load_frozen_candidates` and refuses to queue unless BOUND
  (closes the declined half of post-fix finding 4); the queue log records `candidate_set_sha256`.
- Policy text (`make_declarations.py`): INELIGIBLE label now states the recipe-declaration re-derivation, the
  zero-update requirement and the routed build-refusal extension (awaiting owner ratification); `divergence_rule`
  states the in-update stop rule (awaiting owner ratification).

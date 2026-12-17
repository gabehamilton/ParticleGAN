# Why placement fails `api-line1d-preh1-exact` (comp_ks / comp_w1) while mass is exact

Read-only diagnosis of the recorded tables. No training, no seed runs, no formula or threshold change proposed.
Scripts: `placement/v5-verify/scratch/diag{1,2,3,4}.py`, `tgt.py`, `hist.py` (pinned v5 env). Numbers are from
`v5/runs/api-line1d-preh1-exact/<recipe>/exact-tables.npz` (`step0..step1200`, every 50) scored with
`exact_eval.line3_exact_metrics(law=preh1_law.DECLARED, rows=256)` (identical to `preh1_law.score_table`), plus
`host/final-state.pt` (placement target table `T`, histogram) for the step-1200 state.
Observation steps are every 50, so "terminal 1000-1200" = 1000, 1050, 1100, 1150, 1200 (the verdict window).

Definitions (exact_eval.py:242-280): per component k, the rows of cell k vs component k; `comp_ks_by_k` = weighted KS;
`comp_w1_by_k` = W1(cell table, law_k) / sd_k. tau: comp_ks <= .0208742, comp_w1 <= .0508271, mix_ks <= .0220552.
In rows of that component: tau_ks = 1.88 (uniform, n=90), 1.06 (normal, n=51), 2.40 (laplace, n=115).

## 1. Which component binds, and what kind of error

Per-component values, `t4_nash_v3_placement_v2` (KS / W1n). Bold = exceeds tau.

| step | uniform KS / W1n | normal KS / W1n | laplace KS / W1n | binds KS | binds W1 |
|---|---|---|---|---|---|
| 1000 | **.0214** / .0207 | **.0232** / .0355 | **.0567** / **.0703** | laplace | laplace |
| 1050 | **.0257** / .0287 | **.0432** / .0498 | .0196 / .0305 | normal | normal (passes .0498) |
| 1100 | .0144 / .0155 | .0192 / .0336 | **.0453** / **.0588** | laplace | laplace |
| 1150 | **.0324** / **.0690** | **.0450** / **.0677** | .0195 / .0271 | normal | uniform |
| 1200 | .0147 / .0152 | **.0286** / .0401 | **.0442** / **.0568** | laplace | laplace |

`t4_nash_v3_placement` is bit-identical to v2 through 1100 (as designed). At 1150/1200 it is: KS (.0253, .0340, .0274) /
(.0378, .0441, .0528); W1n (.0348, .0379, .0379) / (.0435, .0485, .0597). Same picture.

- No component is stably binding. All three exceed the KS tau at some terminal step (uniform 3/5, normal 4/5, laplace
  3/5 for v2). The laplace is the worst and the most frequent binder (3/5 steps, up to .0567 = 2.7 tau, 6.5 rows of 115);
  the normal is next (.043-.045 at two steps, 1.0-2.3 rows of 51). The uniform is only a minor binder.
- Over the whole run no observation (0..1200) passes comp_ks (min .0250 at step 950, 1.2 tau); comp_w1 passes at
  650/750/950/1050 only; mix_ks passes at 15 of 25. No step passes the joint gate. There is no downward trend in the
  terminal window; the metrics jump by 0.02-0.03 between observations 50 updates apart. This is a noise-limited floor,
  not slow convergence.
- Type of error (v2, signed vs the witness quantiles Q_k((i+.5)/n_k), `diag2.py`):
  - Location shift dominates. Laplace component mean shift: -.0089, +.0021, -.0071, -.0006, -.0066 at the five steps
    (KS bad exactly when |shift| >= ~.0066). Uniform: +.0049, +.0074, +.0035, +.0187, -.0032. Normal: +.0031, +.0062,
    -.0001, +.0110, -.0023. The KS of a pure coherent shift d is ~ peak_pdf * d; peak pdfs are 1.06 / 2.22 / 4.55, so
    the same absolute error costs the laplace 4.3x more KS than the uniform.
  - Scale error is small and not the binder. sd ratio (table sd / law sd): uniform .997-1.001, normal .972-.981 (witness
    .988), laplace .966-.970 (witness .981; target T .971). That is a ~1.0-1.5% narrowing beyond the quantile-table
    floor, worth <= .01 sd of W1.
  - Edge/tail shape: no edge rounding of the uniform (first-10%/last-10% row means have equal sign and size, e.g.
    +.0050/+.0067; edge_blur would give opposite signs) and no laplace peak widening (sd ratio < 1, not > 1). The normal
    left 10% of rows sits +.012 to +.021 inside the witness at four of five steps (about +.07-.12 sd): a mild
    inward-pulled left tail, i.e. a within-component shape residual on top of the shift. Laplace upper-tail rows run
    lower (last-10% mean -.0070 to -.0116 at bad steps), consistent with shift plus mild upper-tail inward pull.
  - Rank order within a component is intact at step 1200 (max rank displacement x vs T: 0 uniform, 1 normal, 2 laplace;
    v1: up to 12 for laplace). No cell changes (mass exact is real).
- Step-1200 decomposition against the placement target `T` (diag3; e = x - T per row; 0 rows change cell):

| component (v2, 1200) | e mean | e rms | KS x / T / T+mean shift / x-mean shift | W1n x / T / T+shift / x-shift |
|---|---|---|---|---|
| uniform | -.0028 | .0037 | .0147 / .0074 / .0102 / .0127 | .0152 / .0099 / .0135 / .0119 |
| normal | -.0040 | .0053 | .0286 / .0131 / .0188 / .0236 | .0401 / .0308 / .0352 / .0361 |
| laplace | **-.0076** | .0078 | **.0442** / .0072 / .0363 / **.0152** | **.0568** / .0222 / .0557 / .0252 |

  For the laplace the whole error is one coherent offset of all 115 rows (rms of e about its mean only .0020):
  removing it leaves KS .0152 and W1n .0252, both inside tau; adding it alone to T gives KS .0363. So the Laplace fail
  is a component-level location offset of ~-.0076 (0.049 sd, 0.069 b, ~4 row spacings at the peak where spacing is
  .0019-.0038). The normal fail is mixed (offset -.0040 plus a smooth11 residual .0043; removing the offset leaves KS
  .0236, still > tau). The uniform at 1200 passes.
  For v1 at 1200 the error is larger and more incoherent (e rms .0185/.0103/.0143, rank displacement up to 12).

## 2. Oracle attainability

- The frozen witness (component-wise midpoint quantiles, allocation [90,51,115]): comp_ks_by_k = (.00556, .00980,
  .00435) = 1/(2 n_k); comp_w1_by_k = (.00962, .02971, .02092); mix_ks .00195. So comp_ks floor L = .009804 (the
  normal; any 256-row table has comp_ks >= max_k 1/(2 a_k) = .0098), comp_w1 floor L = .029709. These equal the card's
  `derivation_summary` L values exactly, and the 20,000-step attainability fit of the same G passed with
  comp_ks .00982 / comp_w1 .02971 (card admission), so the architecture can represent the table.
- tau vs floor: comp_ks tau .0208742 = 2.13 L, comp_w1 tau .0508271 = 1.71 L (derivation: binding defects edge_blur and
  width0.9). The closed-form oracle law has comp_ks = comp_w1 = 0 (continuous), so the table floor above is the real
  attainability reference.
- The placement target itself is inside tau: `T` at step 1200 scores comp_ks (.0074, .0131, .0072), comp_w1n (.0099,
  .0308, .0222), mix_ks .0032, cells (90,51,115). (T uses the data's pooled midpoint quantiles at levels (r+.5)/256,
  i.e. declared masses .35/.20/.45 rather than the allocation, hence normal .0131 vs witness .0098; with allocation
  weights the pooled quantile table equals the witness exactly, verified: ks (.00556,.00980,.00435).) The same T is
  produced for v1 and v2 (identical, 1-D).
- Headroom between floor and tau, as the coherent offset (location units) the table can absorb: comp_ks (tau-floor)/
  peak_pdf = uniform .0144, normal .0050, laplace .0037; comp_w1 (tau-floor) x sd = uniform .0112, normal .0038, laplace .0047. Observed coherent offsets .003-.019 (laplace .0066-.0089 at three of five steps) exceed the
  laplace KS headroom by about 2x. In KS-rows: allowed excess over the floor is ~1.4 rows (uniform), ~0.6 row
  (normal), ~1.9 rows (laplace); observed at 1200: 1.3 / 1.5 / 5.1 rows.

## 3. Proxy vs pre-H1: why placement passes one and not the other

Proxy law (`declarations/api-line1d-proxy-exact.json`): .35 N(-1.5, .15^2) + .65 N(1.5, .45^2), allocation [90,166],
two cells, both Gaussian. Gates: cell_tv, outside_mass, comp_w1_rel <= .119044, comp_log_sd <= .0446571, mix_ks <=
.0203687. There is no per-component KS gate.
v2's proxy tables (`diag4.py`) at 1000-1200: comp_w1_rel .0322-.0384 (narrow component), log_sd <= .0146, mix_ks .0087-.0108.
So v2 passes with 3.1x margin on W1, 3.1x on log_sd, 1.9x on mix_ks.

What differs (all are properties of the identity/gates; the tables' absolute errors are similar):
1. Same absolute error, different gates. In the proxy the narrow component's coherent shift is .0005-.0050 (|shift|/sd
   up to .033) and its KS is .025-.030, i.e. it would also fail a .0209 per-component KS (v2 proxy KS_narrow .0291,
   .0246, .0296, .0293, .0291). The proxy simply has no comp_ks gate; it checks mix_ks only.
2. Tolerance in location units is ~2x looser on W1 and ~2x on mix_ks. comp_w1: proxy narrow-component tolerance
   .119 x .15 = .0179 absolute vs pre-H1 .0508 x sd = .0079 (laplace) / .0092 (normal) / .0138 (uniform). mix_ks:
   proxy narrow shift tolerance ~(.0204-.002)/(.35 x 2.66) = .0198 vs pre-H1 laplace (.0221-.002)/(.45 x 4.55) = .0098.
   The proxy's tau/L ratios are 6.7x (comp_w1_rel), 6.3x (comp_log_sd), 10.4x (mix_ks) vs pre-H1 1.71x / 2.13x / 11.3x (comp_w1 / comp_ks / mix_ks); its comp_w1_rel binding defect is `d_deltas` (U .80), whereas the
   pre-H1 comp_w1 binding defect is `width0.9` (U .087): a pre-H1 tau separates a 10%-narrow component, the proxy tau
   only a delta collapse. The pre-H1 gate set is 2-4x tighter in absolute location for the same placement fit error.
3. Component shapes: the proxy has only smooth Gaussians (peak pdf .89 and 2.66, narrowest 90 rows over ~.2 of range =
   median spacing ~.0045 near centre). Pre-H1 has a Laplace cusp (peak pdf 4.55; 115 rows, spacing .0019-.0038) and a
   hard-edged uniform. A coherent offset costs KS proportional to peak pdf, so the Laplace is 1.7x as sensitive as the
   proxy's narrow Gaussian and 5x the proxy wide component; the Laplace also carries mass .45 into mix_ks (density
   .45 x 4.55 = 2.05 vs .35 x 2.66 = .93 in the proxy).
4. Proxy table floor L is also higher in relative terms (comp_w1_rel L .0178), so the same fit noise is a smaller
   fraction of tau.
Conclusion: the placement mechanism achieves a ~.004-.008 (absolute) coherent fit error everywhere; the proxy gates
tolerate it, the pre-H1 comp_ks / comp_w1 gates (and the Laplace's sensitivity) do not. This is a numerical FAIL of the
declared criterion at the recorded accuracy of G(c_k) vs T_k, not an evaluator/law artefact: `T` itself passes.

## 4. Mechanism (v2 checkout `work/wt-placement-v2`, db0d8cd53)

How targets are formed (particlegan/placement.py): `PlacementTable.update` (219) pushes the seen real rows of the update
(critic batch + generator batch, 128 + 128) into an adaptive 8192-bin histogram (1-D frame = identity; step-1200 state:
lo -5.624, width .001265, 307,200 rows seen) and then `_sliced` (150): table rows are ranked among themselves
(`argsort().argsort()`), each moves to the all-seen histogram quantile at level (rank+.5)/256 (linear within a bin),
step 1.0. In 1-D the radial step is declared inactive, so `placement_radial_centred` has no effect and v2's only active
delta is the fit-lr hold. `T` starts at G's outputs at activation and keeps its row order (rank displacement of T vs
initial order is zero after the first jump); every update `T` is the pooled midpoint-quantile table of the seen
mixture, assigned to prior rows by their initial order. `T` is therefore a fixed, near-exact target; its ranks
never change. Verified: `T` scores inside tau (section 2) and the served table orders match `T` (rank corr .99998).
Targets are pooled quantiles, not component-wise: mass per cell equals the allocation (90/51/115) because the
rank-to-level map (r+.5)/256 puts exactly those rows in each cell; this is why mass_tv/outlier/min_mass_ratio are exact.

How G is moved to it (training.py:886 `_placement_fit`, 1710 call site; recipes.py:4179 `placement_lr_scale`): after the
base generator/critic step of every update (base G lr .0135, never annealed: lr_floor = network_lr_floor = 1.0; prior lr
.0351; D .0169; betas (0, .999)), a separate Adam (betas (.9,.999)) takes 16 steps on weight 1000 x mean_k |G(c_k)-T_k|^2 /
var over G and the prior codes. Fit lr = 1e-2 x max(cosine(k; start .6, floor .01), hold): equals the cosine
(1e-2 -> 1e-4) for v1 and is held >= 1e-3 from update 1106 for v2 (the card says the two are identical through 1106;
the tables are identical through 1100). Final recorded fit rms |x - T|: v1 .0153 (max .048), v2 .0061 (max .0118).

Observations that constrain the mechanism (measured above):
- (a) The residual is not capacity: 20,000 Adam steps fit this same G to 1e-4 (card attainability), and T is attainable.
- (b) The residual is a coherent per-component offset (laplace e about mean rms .0020) plus a smaller smooth part, with
  rank order preserved, and it fluctuates in sign/size between observations 50 updates apart (laplace shift -.0089,
  +.0021, -.0071, -.0006, -.0066; uniform +.0187 at 1150). It does not shrink from 1000 to 1200 even though the fit lr
  is held at 1e-3 (v2) or falls to 1e-4 (v1).
- (c) 10x more fit lr (v2 vs v1 end) cut the rms residual 2.5x (.0153 -> .0061) and the laplace KS .0528 -> .0442
  (v1 vs v2 at 1200) but not enough (KS tau needs a coherent laplace offset of < ~.0037 beyond the floor).

Mechanism hypotheses (HYPOTHESES, not tested; no run was made):
- H-A (tracking floor between the base step and the 16-step fit). The base GAN generator step moves G with Adam at
  lr .0135 (beta1 = 0, so each step is a normalised jump of that size per weight) on the critic gradient, which does not
  know about the target table. The fit then takes 16 Adam steps at <= 1e-3, 13x smaller per step. The served table
  (taken after the fit) therefore carries the part of the base jump that 16 small steps do not undo, which is a smooth
  low-frequency function of z (coherent offsets, little rank scrambling). Predicts: residual rms scales sub-linearly
  with fit lr (consistent with 2.5x for 10x), the offset is larger where the critic gradient is larger (the sharp
  laplace region), and it changes sign between updates. Test (future, not run here): the same final G state scored
  before and after the last base step; fit-residual vs fit-steps at fixed lr.
- H-B (low-frequency interaction with the critic, slow mode). The terminal laplace shift alternates in sign across
  observations (neg at 1000/1100/1200, ~0 at 1050/1150) while uniform/normal move opposite (+ at 1050/1150): a ~100-update
  relative oscillation between the left and right parts of the table, as a G/D cycle at constant lr would produce.
  Only five samples; per-update logs of the residual are needed. Weak evidence.
- H-C (sensitivity amplification). Not a cause of the offset but of the verdict: the Laplace cusp (peak pdf 4.55,
  row spacing .0019 against a histogram bin width of .0013 so T itself has its own small interpolation error:
  laplace T KS .0072 vs witness .0043) converts a .007 offset into .03 of KS, and the normal has only ~1 row of KS
  headroom. Any smooth G fit error of ~.005 fails comp_ks on a cusp/narrow component regardless of mechanism.
- H-D (mean bias common to all components). e mean is negative for all three components at 1200 (-.0028, -.0040,
  -.0076; v1: -.0102, -.0011, -.0072), unlike the sign flips at other steps; if it is a G output bias from the base step
  it is cheap to cancel, but one observation cannot establish it (check across 1000-1200 requires T at those steps,
  which is not recorded; only final-state T exists).

Not done / limits: T is only available at step 1200 (final-state.pt), so the e = x - T decomposition is one
observation per recipe; per-step offsets for 1000-1150 are against the witness, not T (they differ by <= .0017, the
T-vs-witness shift). The step-to-step alternation claims rest on five observations. Nothing here tests whether any
change would pass; per the rules a faithful numerical FAIL stands, and thresholds/formulas are untouched.

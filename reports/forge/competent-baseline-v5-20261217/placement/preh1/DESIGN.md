# Pre-H1 identity `api-line1d-preh1-exact`: design (v5 stage P)

Binding: `placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md` (sha256 `82173df1…003a1`), decision 1. The
proxy `api-line1d-proxy-exact` was observed at the v4 readout. This identity is a new, untouched 1-D gate. It is frozen
with admitted thresholds before any placement-v2 run.

Status (2026-12-16):
- **Done:** the law draw (P0); stage P built and tested on SYNTHETIC laws (section 7, `BUILD.md`); the step-B card
  draft `v5/preh1/draft/api-line1d-preh1-exact.json`, regenerated after the review fixes (sha in `BUILD.md`; it
  needs a re-review before P2).
- **Not run (main session, after review):** P2 declare, P3 admission and freeze, P4 receipt (`v5/PREREG-PLAN.md`).
- **Never run on this law:** any candidate, preset or recipe.
- **Untouched:** H1 and every v3/v4/policy file.
- **Critique fixes:** I1–I11 applied (`CRITIQUE.md`); deviations are in `BUILD.md`.
- **Review fixes (`REVIEW-*.md`):** R1–R8 in `BUILD.md`.

## 1. Identity

| Field | Value |
|---|---|
| id | `api-line1d-preh1-exact` |
| role | "v5 pre-registered pre-H1 gating check; never a Forge holdout; never the H1 confirmation" |
| cohort | `atoms` (exact scoring of the 256-row served table) |
| evidence cohort | `preh1-v5-untouched`: no observation before the v5 selection queue (ledger, section 4) |
| policy | `competent-baseline-policy-v5`, pre-registered ahead of v5 step B |
| lifecycle | DRAWN (P0) → DECLARED, NOT_FROZEN (P2) → ADMITTED or NOT_ADMITTED (P3) → RECEIPTED (P4) → observed once in v5 |

## 2. The law

### 2.1 Rule `preh1-law-draw-v1` (`v5/lib/preh1_draw.py`, fixed before the draw was recorded)

**Seed and stream.**
- The seed is the 32 bytes of the owner-file sha256.
- Draw i is `r_i = sha256(DOMAIN | seed | i)[:8]`, read as a big-endian integer.
- The index is `idx(r, n) = (r·n) >> 64`, so it is exact and platform-free.
- Attempt j consumes r_{8j}…r_{8j+7} (a fixed stride). The first accepted attempt wins.

**What each draw sets.** All lengths are integer hundredths.

| Draw | What it sets |
|---|---|
| r0 | Family order, from 4 permutations of {uniform, normal, laplace}. H1's order (N,U,L) and its mirror are excluded. |
| r1 | Masses, from a 24-entry menu: multiples of .05 in [.20, .55], pairwise distinct, summing to 1. The H1 multiset {.5,.3,.2} is excluded. |
| r2–r4 | Target sd per position, from {.12 … .45} (15 roughly geometric values). The native parameter is: normal sd = s; uniform width = round(√12·s); laplace b = round(s/√2). |
| r5, r6 | The two empty gaps between adjacent cores, from .40 to 1.20. |
| r7 | The left edge of core 0, within [-3.60, 3.60 − span]. |

**Derived quantities.**
- Cores follow H1's rule: normal ±4 sd; uniform support ±.02; laplace ±6 b.
- Each boundary is floor(midpoint of its gap).
- Defect parameters are law-relative versions of H1's catalog (section 3.2).

**Rejection criteria** (declared before the draw; the first failure is recorded):

| Criterion | Test |
|---|---|
| span | cores lie inside [-3.60, 3.60], H1's support scale |
| rows | `allocate(masses, 256)`: every component has ≥ 40 rows |
| masses | pairwise difference ≥ .05; max/min ≥ 1.5 |
| widths | max sd / min sd ≥ 1.5 |
| cells | every gap ≥ .40; each core lies inside its own cell; law mass outside its own cell ≤ 0.5/256 |
| tails | law mass outside every core ≤ 0.5/256; every float32 witness row lies in its own cell and core |
| edges | the witness and all 12 defects build; every float32 row is ≥ 1e-6 from every edge; stray targets lie outside the cores; bridge targets lie in their own cell and outside the cores |
| distinct | KS ≥ .20 against H1, mirror-H1, the v4 proxy and mirror-proxy; no twin component (same family, \|Δmean\| < .30 and \|ln sd ratio\| < ln 1.3) |

**Order and tests.**
- The rule was tested on synthetic seeds only (`v5/tests/test_preh1_draw.py`, 6 passed). The tests include look-alike
  controls: H1, mirror-H1 and a proxy twin are all rejected as `distinct`.
- `--declare-rule` hashed the rule into a receipt.
- `--draw` refuses without that receipt, refuses a code change and never overwrites a result.
- `--check` recomputes the result: `{"check":"ok"}` (re-run in stage P, `v5/logs/preh1-draw-check.log`).
- **Not blind (critique I1).** The rule was fixed before the draw was recorded, but the seed predates the rule: the
  seed (the owner-file sha256) existed about 14 minutes before `preh1_draw.py`, the receipt was written 1 s before the
  draw, and "seed unused" and "tested on synthetic seeds only" are self-attested. The card's `draw.order` and
  `fairness` blocks say so. The residual is accepted for this law (no re-draw for it). Whether a future draw needs an
  unpredictable post-declaration seed element is an open owner decision.

### 2.2 Draw record (`v5/preh1/draw/`)

| Item | sha256 / value |
|---|---|
| `preh1_draw.py` | `aac8648f216cff2c51bebb1becd12e7874171d26290c6af83a6e9619c042264d` |
| imports (v4 shas; v5 byte copies since stage P) | `line3_law.py` `ae325762…`; `tables.py` `8cef1393…` |
| `RULE-RECEIPT.json` (declared 2026-12-17T05:12:50Z) | `7aa764bb6a2bb2fe3f1328458fcf703cfd3227189d499590240c89c40b18e60d` |
| `draw-result.json` (05:12:50Z → 05:12:51Z) | `9f01a5964c37a8005026c6dbc6a8569741818f78542a733e549045c4a4052598` |
| `result_sha256` (deterministic block) | `2d71a381aa3a840b22e0e4336fa163f265643e00961408360148cd0703761152` |
| law object (`Line3Law.sha256`) | `fed92f2054d61cee0b9506ab5b9b98cb454a53fc35041d2eea0815a9451a6179` |
| accepted attempt | 0 (no rejections) |
| platform | py 3.12.0, numpy 2.5.5, scipy 1.18.1, arm64 |

`result_sha256` hashes unrounded float diagnostics (KS, leakage, tail mass, edge margin, sd), so numpy and scipy are
pinned to these versions in `v5/py.txt` (the P0–P4 command) and `v5/tests/pt.sh`. The card records the environment
(`environment`), and P2 refuses another numpy or scipy (review R3).

The log is `v5/logs/preh1-draw.log`.

### 2.3 Result

Information barrier (critique I3): this section, the law formula, `lib/preh1_*`, `preh1/draw/*` and the card are not
handed to placement-v2 builders (section 3.6).

**`.35 U[-3.05, -2.11] + .20 N(-0.90, 0.18²) + .45 Laplace(1.65, b=.11)`**

- **Allocation:** 90/51/115.
- **Cells:**
  - c0 = (-∞, -1.86);
  - c1 = [-1.86, 0.40);
  - c2 = [0.40, ∞).
- **Cores:** [-3.07, -2.09], [-1.62, -0.18] and [0.99, 2.31].
- **Gaps:** .47 and 1.17.
- **Component sds:** .271, .180 and .156.

| Property | pre-H1 | H1 | v4 proxy |
|---|---|---|---|
| components / families | 3: U, N, L | 3: N, U, L | 2: N, N |
| mass ratio max/min | 2.25 | 2.5 | 1.86 |
| sd ratio max/min | 1.74 | 1.77 | 3.0 |
| narrowest gap | .47 | .86 | .60 |
| smallest component | N, 51 rows, sd .18 | L, 51 rows | N, 90 rows, sd .15 |
| KS vs pre-H1 | - | .249 (mirror .316) | .350 (mirror .293) |

Other measured values:
- tail mass .00113 (≤ .00195);
- cross-cell leakage 2.6e-6;
- minimum float32 edge margin .0017;
- no twin component.

**Fairness.**
- The law probes H1's failure modes on H1's host block:
  - three cells with unequal masses scored on the allocation;
  - two non-Gaussian shapes (the hard uniform edges and the sharp, heavy-tailed laplace);
  - H1-like mixed widths (1.74:1); the 3:1 width stress stays with the v4 proxy gate (critique I9);
  - empty gaps and tails;
  - the whole-law CDF.
- Every location, the family order and the mass multiset differ from H1's (KS .249, mirror .316).
- **Not far from H1 (critique I8):** `distinct` is not shift- or reflection-invariant. A mirrored H1 shifted by
  -0.50 lies within KS about .15 (min .1501 over shifts in [-3, 3] at step .01). The law is shape-similar to H1 by
  design.
- Its difficulty was not tuned; the draw decided it, reproducibly but not blindly (2.1).

## 3. The card (mirrors the H1 card schema; `competent-baseline-v5-identity-card-v1`)

### 3.1 Fields

- **Fields kept from H1:** `id`, `role`, `cohort`, `rows 256`, `dim 1`, `policy`, `created`, `law`, `host`, `sampling`,
  `evaluator`, `gates`, `structural []`, `validity`, `edge_margin_rule`, `witness`, `defects`, `catch_map`,
  `reference_scoring`, `oracle`, `attainability_control`, `semantic_controls`, `witness_code_sha256`, `verdict_rule`,
  `claims`, `outcome_labels`, `thresholds` (null at P2), `admission`, `frozen`, `master`.
- **Fields added:**
  - `draw`: the rule, the receipt sha, the result-file sha, `result_sha256`, the seed source and sha, the accepted
    attempt, the code shas, `order` (the I1 wording) and `redraw` (the I2 rule);
  - `information_barrier` (I3), `power_controls` (I4), `observation_plan` (I10), `fairness` (I8, I9);
  - `environment` (review R3): python, numpy, scipy, torch and machine of the declaring process, and the draw platform.
- **`master`:** the admission checkout (P3 attainability). Pre-H1 cells run on the v5 candidate checkout, bound by the
  v5 step-B byte-equality check (section 5, note 4; review R4).
- **`declared_law_check`:** `preh1_law.DECLARED.sha256() == fed92f20…` and equals the draw.
- **`law`:** `Line3Law.to_dict()` plus `formula`, `law_args {law: preh1_law.DECLARED, rows: 256}`, the mass reference
  (the allocation, never the raw masses) and the sampler, which is H1's:
  `line3_law.sample_line3(n, g, law=preh1_law.DECLARED)`. It draws u, v, g in float32, in that order.

### 3.2 Gates, lattices and the defects that catch them (the H1 catalog with law-relative parameters)

| Gate | Class | Lattice / eps_g | Caught by |
|---|---|---|---|
| `mass_tv <=` | mass | multiples of 1/256 | `tv0.10`: masses (.30, .15, .55) (largest +.10, the others −.05) |
| `min_mass_ratio >=` (badness 1−x) | mass | ratios: rows 256, alloc [90, 51, 115] | `collapse_k1`: drops the smallest mass |
| `comp_w1 <=` | scale | eps_g = witness | `deltas3`, `width0.75`, `width0.9`, `width1.1`, `width1.33` |
| `comp_ks <=` | scale | eps_g = 1/102 (51-row component) | `shape_swap` (components 0 and 2, the non-normal ones); `edge_blur` (k 0, s .094 = .1 × width, tol 1e-12) |
| `outlier_mass <=` | mass | multiples of 1/256 | `stray4`: (0, 2, −5.29), (2, 2, 3.21), at mean ∓10 sd; `bridge6`: (0, 3, −1.98), (2, 3, 0.69), same cell, at gap midpoints |
| `mix_ks <=` | scale | eps_g = 1/512 | `gauss_mm` |

- **Witness:** `tables.line3_witness`, x_{k,i} = Q_k((i+.5)/a_k), component-major.
- **Thresholds:** from `gap_v3.derive_exact` plus admission checks (a)–(d), unchanged. They are derived only in P3.

### 3.3 Evaluator, oracle and code (no generalisation needed)

`line3_law` (`Line3Law`), the `tables.line3_*` constructors, `exact_eval.line3_exact_metrics/line3_oracle_metrics` and
`gap_v3` already take a law object or a card. Only `exact_eval.score_table` is H1-bound. So:
- v5 keeps **byte copies** of those four modules. H1's paths, shas and outputs are unchanged.
- The new `v5/lib/preh1_law.py` holds:
  - `DECLARED` (literals equal to the draw);
  - `DEFECTS/CATCH/WITNESS` (the draw's `derived`);
  - `score_table(id, table, sha, w=None)`: the `exact_eval.score_table` guard. It refuses a dict, a non-ndarray, any
    id but pre-H1, a shape other than (256,1), non-float32 values and a sha mismatch. It then calls
    `exact_eval.line3_exact_metrics(X, w, law=DECLARED, rows=256)`, with `DECLARED` read at call time;
  - `synthetic_scorer(law)`: TESTS ONLY, the same guard for a SYN law; it refuses `DECLARED`;
  - `rank_block`, `narrowest`, `damage_x`, `core_fractions`, `binomial_ok`: the control builders;
  - `oracle_metrics()` = `exact_eval.line3_oracle_metrics(law=DECLARED, grid_points=200001, tail=1e-17)`. This is
    admission (a) only, also at its stated error bounds.
- **References:** `tables.build(spec, law=preh1_law.DECLARED, rows=256)`, then float32, `table_sha256` and
  `preh1_law.score_table`. This is the candidate path.
- **`witness_code_sha256`:** `v5/lib/{exact_eval,line3_law,tables,preh1_law}.py`.

### 3.4 Controls (gating for admission; a failure makes the identity NOT_ADMITTED, never a candidate FAIL)

These semantic controls run on the real witness after the thresholds freeze:
1. The witness passes the joint gate.
2. A NaN row fails validity.
3. A wrong sha is refused.
4. The oracle dict is refused.
5. Row order is invariant.
6. Damage: moving the first k rows of component 0 to −4.07 (core0.lo − 1) flips the joint gate.
7. **Wrong-law control:** the pre-H1 witness evaluated with `law=line3_law.DECLARED` (H1's parameters) fails the
   pre-H1 joint gate.
8. **Forbidden fallback:** `preh1_law.score_table` refuses the H1 and proxy ids, and `exact_eval.score_table` refuses
   the pre-H1 id.
9. **Sampler binding (differential, critique I7):** 4096 draws of `PreH1Fixture.sample` on the fixture's critic
   stream (Generator seed 0, no fixture built, no `step()`) are byte-equal to `sample_line3(…, law=preh1_law.DECLARED)`
   and differ from the H1 stream. Their **core** fractions lie within 4 binomial sd of .35/.20/.45. Negative control:
   the H1 stream (a fixture bound to H1's law) fails that test. Core fractions replace cell fractions because H1's
   draws land in the pre-H1 cells at nearly the pre-H1 masses, so a cell test has no power.
10. **Fresh process:** `preh1_law.score_table` is `PreH1Fixture.exact_scorer`. After the pre-H1 imports,
    `line3_law.DECLARED.sha256()` is still H1's `28f18016…` and `exact_eval.EXACT_IDENTITIES` is unchanged.

**Power controls (critique I4; declared at P2 in `power_controls`, before any threshold exists; neither moves a tau):**
- **(i) Rank block.** In the witness, ranks 18..28 of the narrowest component (the laplace, 115 rows) take the
  witness values of ranks +6 (`preh1_law.rank_block`; CDF error about 6/256, the size of the v4 proxy miss). It must
  FAIL the frozen joint gate **through `mix_ks<=`**, the metric of the v4 miss, else NOT_ADMITTED. `comp_ks` may fire
  too, but alone it does not count (review R2: on SYN it always fires, so "mix_ks or comp_ks" could not detect a
  mix_ks blind to the miss). The gates that fired are recorded in `detail.rank_block.fired`. On admitted laws this
  costs nothing: the rank-block mix_ks (about .0254) exceeds .0233, which bounds tau through (ii).
- **(ii) mix_ks bound.** tau(`mix_ks <=`) <= .0233 (the observed v4 proxy miss), else NOT_ADMITTED.
- The derivation summary reports tau/L and U/tau for every gate.

**Attainability** (`preh1-attainability-v1`, an explicit diagnostic cohort):
- `capacity.run(ID, card, witness, scorer=preh1_law.score_table)` with the declared 20000-step fit, unchanged from
  H1 and the proxy.
- The fitted G(z) must pass the frozen joint gate.
- On failure the identity is NOT_ADMITTED.

**Validity:** rows==256, sum_w==1, finite. A non-finite served table is DIVERGED, which is a numerical FAIL.

**Verdict:** "exact sustained PASS at the last 5 of 24 checks (D4)".

**Claims:**
- PASS: "exact sustained PASS at seed 0 (pre-H1)".
- FAIL / DIVERGED: "exact FAIL at seed 0 (pre-H1[, diverged])".
- NOT_ADMITTED: "no admitted pre-H1: the v5 selection is BLOCKED; the only pre-declared remedy is the owner-gated
  re-draw (`lib/preh1_redraw.py`, `api-line1d-preh1-exact-r2`, at most once)".
- NOT_ADMITTED_R2 (critique I11): "NOT_ADMITTED after the permitted re-draw: v5 BLOCKED, owner decision".
- scope: "untouched" means **no recorded observation** (3.6), never "provably untouched".

The outcome labels are H1's plus `NOT_ADMITTED_R2`.

### 3.5 Host (identical to H1's)

`preh1_host.HOST` equals H1's card `host.architecture`; the case resources equal H1's `host.case`:
- `G(4,96,3,1)` and `D(1,96,3,fourier 3)`;
- `make_prior(init_std .5)`, 256 rows, z_dim 4;
- ring-branch init order;
- `GANTrainer(serial_backward, foreach/fused off)`;
- batch 128, 1200 updates, 24 checks, terminal 5, seed 0;
- streams seed and seed+101.

P2 asserts both equalities by reading only the `host` block of `v4/declarations/api-line3-shapes-exact.json`.

The pins, served table, membership check and `exact_run` loop are `h1_host`'s own (byte copy). Only the law, the sampler
binding and the scorer differ. `tests/test_preh1_host.py` checks construction parity against `h1_host.Line3Fixture`
itself (critique I6): on SYN, the G, D, prior and full trainer digests are equal.

### 3.6 Information barrier (critique I3; card `information_barrier`)

- **Rule.** Placement-v2 development code, dev hosts and notes must not import or read `lib/preh1_*`,
  `preh1/draw/*`, the card, the law formula or section 2.3. Those are not handed to v2 builders.
- **Attestation.** The first commit of the v2 delta carries the trailers `Preh1-Freeze-Receipt: <sha256 of
  preh1/FREEZE-RECEIPT.json>` and `Preh1-Barrier: attested`. `receipt_preh1.py --check-v2` refuses a missing trailer.
- **Claim.** "No recorded observation of this identity before the v5 selection queue": an attestation, never
  "provably untouched".

## 4. Runner `v5/run/run_preh1.py` (patterned on `run_proxy.py`)

```
python -B run/run_preh1.py --card preh1/api-line1d-preh1-exact.json --recipe NAME --out DIR   # tail -f v5/logs/run_preh1__NAME.log
```

**Refusals.** It refuses, before anything is created, when:
- the card bytes are not the entry of the bound pre-H1 step-C manifest (`require_bound_file`, schema
  `competent-baseline-v5-preh1-manifest-v1`);
- the card is not ADMITTED (`preh1_host.validate_card`);
- the gates are not exactly the 6 H1 metrics and ops;
- any card code sha (evaluator, guard, host, runner, witness code) or the `draw` shas mismatch;
- the recipe is `auto`, unknown, or **not in the bound v5 frozen candidate set**. Before v5 step B this refuses
  everything, which is intended;
- `--steps` or a prefix is requested on the real fixture. Prefixes exist only for synthetic test fixtures;
- the output dir is not empty;
- media dependencies are missing;
- the pre-H1 freeze chain is broken (`preh1_host.freeze_chain`, checked last, immediately before the ledger line):
  every step-B `files` and `bound_code` sha (including `common.py`, `h1_host.py`, `gap_v3.py`, `served_pins.py`,
  `capacity.py`, `preh1_draw.py` and `preh1_redraw.py`, which the card's own code bindings do not cover) and every
  step-C file sha must hold, and the card's step-C manifest must be the chain's (review R1).

**Ledger.** It appends one fsynced line to `v5/logs/preh1-observations.jsonl` before construction: time, recipe, out,
card and manifest sha, pid. An aborted run still counts as an observation. A synthetic fixture may not write the real
ledger, and the real fixture may not write any other ledger.

**Cell.** The cell records:
- status and verdict;
- `host_class` (`f"{cls.__module__}.{cls.__qualname__}"`);
- runner and common sha;
- card, step-C and step-B manifest, law and draw sha;
- the resolved recipe and its sha;
- the checkout commit;
- the receipt and tap shas.

`DIVERGED` is a numerical FAIL. It exits 1 only for ERROR. Every log line, including `exact_run`'s own events, carries
`host_class` and `synthetic` (true for any test fixture class), so synthetic plumbing lines are never read as
observations of the declared law (review R8).

**No H1 lock.** It never reads or writes `confirmation/`. It does not import `run_h1`: `media_dependencies` and
`diverged_evidence` are verbatim copies, so later H1-runner edits cannot change it.

**Scorer (v5 `score_cells`).** A pre-H1 cell counts only if all of these hold:
- `host_class == "preh1_host.PreH1Fixture"`;
- the runner sha equals the card's;
- the card is bound;
- `preh1_host.freeze_chain` still holds at scoring time, and its step-C and step-B shas are the ones the cell
  recorded (`run_preh1.cell_provenance`; review R1);
- its ledger line exists and is later than v5 step B.

Anything else is INVALID, never FAIL. That includes a `SynPreH1` cell.

## 5. Pre-registration procedure (main session, after review)

The exact commands, expected outputs and the re-draw command are in `v5/PREREG-PLAN.md`.

```
O=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
CHECKOUT=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-candidate-v4   # 38ce16c39, read only
PYC=$(cat $O/v5/py.txt); cd $O/v5      # /tmp/v4-PY.txt with numpy==2.5.5, scipy==1.18.1 pinned (review R3)
```

| Step | Command | Writes | Stops on |
|---|---|---|---|
| P0 (done) | `${=PYC} lib/preh1_draw.py --check` | nothing | any mismatch with `draw-result.json` |
| P1 | `tests/pt.sh -m "not slow" -q`, then `tests/pt.sh -m slow -q`, then `h1tests/pt.sh -q` (H1 parity) | logs only | any failure |
| P2 declare | `${=PYC} preh1/declare_preh1.py --checkout $CHECKOUT --commit 38ce16c398dbad0b1f88e8718cdf923e853f45ae` (then the same with `--check`) | `preh1/step-B/api-line1d-preh1-exact.json` (NOT_FROZEN); `preh1/step-B/manifest.json` + `.sha256` | see note 1 |
| P3 admit | `${=PYC} preh1/admit_preh1.py` (`tail -f logs/preh1-admission.log`; about 1–2 min) | `preh1/admission/{…-derivation.json, …-references.npz/.json, preh1-attainability-fitted.npy}`; frozen `preh1/api-line1d-preh1-exact.json`; `preh1/manifest.json` + `.sha256` | exit 1 NOT_ADMITTED: stop and report (note 3) |
| P4 receipt | `${=PYC} preh1/receipt_preh1.py --candidate-repo $CHECKOUT` (then `--verify`) | `preh1/FREEZE-RECEIPT.json` + `.sha256` | see note 4 |

**Note 1, what P2 binds and refuses.**
- The step-B manifest binds:
  - files: the draw result, the rule receipt, the step-B card, and the owner doc with its sidecar;
  - `bound_code`: every v5 `lib`, `run`, `controls` and `preh1` file used;
  - `build`: worktree, commit, source sha (the v4 rule).
- It refuses when:
  - the draw check fails;
  - `DECLARED` differs from the draw;
  - the host differs from H1's host block;
  - a byte copy differs from its v4 sha;
  - the ledger is non-empty;
  - a file would be overwritten with different bytes.

**Note 2, what P3 runs, in order.**
1. Verify step B.
2. Check the edge margins of the 13 reference tables.
3. Build and score the references.
4. Compute the oracle.
5. Run `derive_exact`.
6. Run the semantic controls.
7. Run the attainability fit.
8. Freeze the card.
9. Write the step-C manifest: `step_b_manifest_sha256`, the files, `bound_code` and `admitted`.

It refuses to overwrite a frozen card.

**Note 3, NOT_ADMITTED.**
- Do not tune the rule, the law or the thresholds.
- The only pre-declared remedy is owner-gated and implemented (critique I2): `v5/lib/preh1_redraw.py` (rule
  `preh1-law-redraw-r2-v2`, bound in the step-B manifest) imports `preh1_draw` unchanged and draws with
  `seed2 = sha256(DOMAIN | seed1 | "|" | element)`. The element is supplied after the r1 freeze, so the seed carries a
  post-declaration element. Rule v2 (review R4) adds the r1 law and its mirror to the look-alike references, so the
  r1 rule's `distinct` criterion (KS >= .20, no twin component) also rejects an r1-like r2 law. It refuses unless the r1 card is frozen NOT_ADMITTED, both manifests are bound and
  chained, the owner decision file matches its sha, and the element time is later than `frozen_utc`. At most one
  re-draw; the result goes to `v5/preh1-r2/draw/` under id `api-line1d-preh1-exact-r2`.
- The r1 artifacts are kept byte for byte. The r2 law module, card and P2–P4 are a new build under the owner decision.
  A second NOT_ADMITTED is `NOT_ADMITTED_R2`: v5 BLOCKED, owner decision.

**Note 4, the P4 receipt.**
- It records:
  - `frozen_utc`;
  - the card, step-C and step-B manifest, derivation, draw-result, rule-receipt and owner-doc shas;
  - card state ADMITTED;
  - the observation ledger (absent, 0 lines);
  - the candidate repo's full `git for-each-ref` snapshot (ref, sha, committer date);
  - the checkout's sorted recipe registry and its sha;
  - the bound admission commit (`build_commit`, from the step-C build block);
  - the v4 records sha and the `placement/RESULT-v4.md` sha (both re-checked by `--verify`; review R7).
- It refuses when:
  - the ledger is non-empty;
  - `v5/declarations/step-B` exists;
  - the card is not ADMITTED;
  - the chain is broken;
  - the step-C manifest records no build commit.

**The v2 base (review R6).** The placement-v2 delta branches from `38ce16c398dbad0b1f88e8718cdf923e853f45ae`, the
admission checkout, never from the live branch `gabehamilton/placement-target-table`. Every commit of
`38ce16c39..<branch tip at v2 start>` is re-committed; at the re-review (2026-12-17) there were three: `912cbf71b`
(22:25 -07:00, Forge task re-pin), `fd660d325` (22:56 -07:00, PR #3 review fixes to `training.py`,
`experiments/forge/{api,adapters}.py` and tests) and `3ca4ab4d4` (23:20 -07:00, PR #3 refix). All were committed before the freeze (and
after the r1 draw at 05:12Z), so as delta commits they fail item 2 below. They are re-committed as new commits after
the receipt (cherry-picked onto the trailer commit; a cherry-pick gets a new committer date and a new object, so items
1 and 2 apply to it like any other delta commit). None touches `lib/toy_models.py` or `particlegan/init.py`. Option
(b), rebinding the candidate checkout to `fd660d325`, would need a new build block and source sha, a regenerated draft
and a re-review; it is not taken.

**Proof that the freeze precedes any v2 run.** v5 step B enforces all of the following
(`receipt_preh1.py --check-v2`); any failure makes v5 INVALID:
0. **Base and host.** `--base` resolves to the receipt's `build_commit` (38ce16c39), and `lib/toy_models.py` and
   `particlegan/init.py` are byte-equal between the base and the v2 head (`git diff --quiet`). Pre-H1 cells run on
   the v2 checkout; this binds their host G/D classes and the public initializer to the admission's (review R4).
1. **Hash precedence.** The first commit of the v2 delta (`38ce16c39..<v2>`) carries the trailer
   `Preh1-Freeze-Receipt: <receipt sha256>`. v2 dev notes and Forge records cite it too. Code that contains the hash
   was written after the receipt existed.
2. **Absence at the freeze.** No v2-delta commit is reachable from any ref in the snapshot, and every delta commit's
   committer date is later than `frozen_utc`. The registry snapshot contains no v2 preset.
3. **Untouched.** The ledger was empty at P4. Its first lines are v5 queue jobs dated after v5 step B.
4. **Chain.** v5 step B binds the receipt by sha, and every v5 cell records it.
5. **External timestamp (optional, needs owner approval to push).** Commit the compact P artifacts (receipt, card,
   manifests, derivation json) to fork PR #2.

Residual: v2 code run before it was ever committed cannot be excluded cryptographically. Items 1–3 make that a
detectable process breach, not a silent one.

## 6. v5 integration sketch (built later)

- **Gating tuple:**
  - ring8 acquire (exact);
  - g1d (robust);
  - `api-line1d-proxy-exact` (exact), labelled "selection task: observed at the v4 readout 2026-12-16";
  - `api-line1d-preh1-exact` (exact, pre-registered, receipt sha).

  Ring8 hold stays non-gating. `rank_v5` is `rank_v3.select` with the 4-tuple; competence means all four PASS.
- **Field:**
  - the 39 v4 candidates, verified unchanged on the v2 checkout (preset dicts equal to the v4 census);
  - **one new slot** `<placement-v2>`, named at v5 step B. Its labels: `selection_contaminated: ring8, g1d, proxy
    (observed v4 readout)`, `optimizer_budget`, `mechanism`, and its delta vs `t4_nash_v3_placement`.
- **Carried by sha** (never executed; re-scored read only and must equal the v4 records, else INVALID):
  - v4 `selection/records.json` sha and the v4 step-C manifest sha;
  - the 39 v4 proxy cells;
  - the 3 `t4_nash_v3_placement` cells (R8A, G1D, R8H);
  - v4's 114 carried v3 cells, via the v4 `carried.json` sha.

  That is 156 cells in all.
- **Anchors on the v2 checkout:** v4's 6, plus `t4_nash_v3_placement` on R8A and the proxy. Each must be
  fingerprint-equal to its v4 cell.
- **Pre-H1 binding at v5 step B:**
  - the receipt chain;
  - re-derivation: rebuild the 13 references with v5 code; the table shas and the derivation sha must equal the frozen
    ones;
  - `lib/toy_models.py` and `particlegan/init.py` must be byte-equal between 38ce16c39 and the v2 commit, so the
    attainability control stays bound (built: `receipt_preh1.check_v2_delta`, note 4 item 0).
- **New runs:**
  - 8 anchors;
  - 40 pre-H1 cells (all candidates; the 39 are already non-competent via the v4 proxy FAIL, so their cells are board
    and calibration only);
  - 4 v2 cells (R8A, G1D, R8H, proxy).

  That is 52 runs.
- **Files:**
  - **Byte-identical copies** (sha-tested): stage P has `lib/{exact_eval,line3_law,tables,gap_v3,h1_host,served_pins}.py`
    and `controls/capacity.py`; the integration adds `lib/{tap,rank_v3,proxy_law,proxy_host}.py`,
    `run/{run_exact_vector,run_g1d_v3,run_proxy}.py`, and the 5 frozen v4 cards. The stage-P files bound in the
    pre-H1 manifests must not change.
  - **Changed:**
    - `lib/common.py` (built in stage P): v5 policy, ID_PREH1, a V5 root with V3/V4 aliases, the pre-H1 manifest
      schema and the stage-P checkout fallback (`configure_from_preh1`);
    - `lib/score_cells.py`;
    - `lib/rank_v5.py` (new);
    - `lib/board_v5.py` (from board_v4);
    - `selection/run_selection.py`;
    - `declarations/make_declarations.py` (v5 step B: field 40, carried, anchors, pre-H1 checks);
    - `run/run_h1.py` (locks v5→v4→v3, verifies the v5 selection).
  - v5 step C only binds the 6 cards; nothing is derived there.
- **H1:** run once, only if SELECTED, with `run_h1` unchanged in behaviour.

## 7. Build file list (stage P) with tests

All files are built (2026-12-16). Deviations from this design are listed in `BUILD.md`.

| File | Purpose |
|---|---|
| `v5/lib/preh1_draw.py`, `v5/preh1/draw/*` | rule, criteria, derived catalog; receipt and result (P0, unchanged) |
| `v5/lib/{line3_law,tables,exact_eval,gap_v3,h1_host,served_pins}.py`, `v5/controls/capacity.py` | byte copies of v4 |
| `v5/lib/common.py` | v4 common plus V5 paths, ID_PREH1, the v5 and pre-H1 manifest schemas, `configure_from_preh1` |
| `v5/lib/preh1_law.py` | DECLARED, catalog, guarded scorer, power-control and sampler-control builders, oracle |
| `v5/lib/preh1_host.py` | `PreH1Fixture` (H1 host, `sample_line3(law=cls.law)`), `validate_card`, `freeze_chain` |
| `v5/lib/preh1_redraw.py` | the receipted, owner-gated `-r2` re-draw (I2) |
| `v5/run/run_preh1.py` | section 4 |
| `v5/preh1/{declare_preh1,admit_preh1,receipt_preh1}.py` | P2, P3, P4 |
| `v5/preh1/draft/api-line1d-preh1-exact.json` | step-B card draft for review (NOT_FROZEN, thresholds null) |
| `v5/tests/*` | stage-P tests on SYN laws; fixture checkout wt-candidate-v4 @ 38ce16c39 |
| `v5/h1tests/*` | byte copies of the v4 H1-path tests, run against the v5 modules |

Tests use SYNTHETIC laws (`tests/synhelp.syn(i)`, seeds `sha256("synthetic-preh1-build-i")`) and `SynPreH1`
fixtures. None trains on the real law or on H1. The real witness is never scored in a test.

| Test file | Count | Covers |
|---|---|---|
| `test_preh1_draw.py` | 6 | unchanged from P0 |
| `test_preh1_draw_check.py` | 3 | `--check` on the real result with the v5 copies, in-process and in a fresh process; numpy/scipy pinned to the draw platform in `py.txt` and `pt.sh`, and P2 refuses another version (R3) |
| `test_copies.py` | 9 | byte copies and H1 card bindings; an AST diff of common limited to the listed changes; names used by the copies unchanged; common values in fresh processes; a v4-vs-v5 H1 scoring battery differential; no v5 `run_h1` (I5(3) is conditional); the H1 card validates; v3/v4 trees untouched; import-order controls |
| `test_preh1_law.py` | 6 | DECLARED and catalog equal the draw; guard refusals; SYN scoring, row order, NaN; call-time law; rank-block power on SYN; the core-fraction control |
| `test_preh1_host.py` | 5 | host equals the H1 card host block; construction parity with `Line3Fixture` (I6); sampler differential plus the H1-bound negative control (I7); `validate_card` refusals; `freeze_chain` refusals |
| `test_run_preh1.py` | 5 | refusals before anything is created; prefix refused on the real fixture; a post-freeze edit to a step-B bound file refuses before the ledger, log and output (R1); a 2-update SYN cell is INVALID and every log line is marked synthetic (R8); `cell_provenance` rules, including a broken chain (R1) |
| `test_preh1_admission.py` | 11 | `admit()` on SYN (controls, power, short attainability); the declared 20000-step attainability on SYN (slow); NOT_ADMITTED by a passing defect, by the mix_ks bound, by a rank block that passes and by a rank block caught only by comp_ks (R2); the edge-margin flag; damage; freeze and step-B guards; the import-only fresh-process control; determinism |
| `test_preh1_receipt.py` | 6 | build, write, verify (with `RESULT-v4.md`, R7); refusals, including no build commit; the registry parse; the v2-delta base, host byte-equality (R4, R6), trailer, reachability and date checks; one shared host file list |
| `test_preh1_redraw.py` | 4 | rule file unchanged, `seed2`; r1 and its mirror are references, and an r1-like law is rejected (R4); the r2 law name; the preconditions |
| `h1tests/test_{capacity,exact_eval,gap_v3,h1_host,line3_law,tables}.py` | 217 | v4's H1-path suite, byte copies, on the v5 modules |

## Open decisions (owner)

1. **External timestamp:** push the compact P artifacts to fork PR #2 (recommended), or keep them local only.
2. **Pre-H1 cells:** (b) placement-v2 first, then the 3 references and the 8 anchors (**preferred**, critique I10);
   or (a) all 40 candidates, the other 39 labelled "calibration only" (no selection value).
3. **If P3 is NOT_ADMITTED:** allow the receipted re-draw `-r2` (recommended; `preh1_redraw.py`, at most once), or stop
   for a new decision.
4. **Seed element (critique I1):** whether any future draw (including `-r2`) must use an unpredictable
   post-declaration seed element from an external source. The `-r2` rule already requires an element supplied after
   the r1 freeze; its source is the owner's choice.

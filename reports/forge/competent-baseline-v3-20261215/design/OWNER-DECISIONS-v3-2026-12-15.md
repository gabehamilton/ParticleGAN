# Owner decisions for policy v3 (2026-12-15)

These complete the policy v3 design. Rulings 1–3 are in OWNER-RULINGS-2026-12-15.md. Full context for each decision:
the artifact `policy-v3-decisions` (v2) and `holdout/decisions/D*.json`. Repo precedent: `holdout/precedent/precedent.json`.

| # | Decision | Chosen |
|---|---|---|
| D1 | Holdout scope | H1 `api-line3-shapes-exact` alone is the sole confirmation law. The claim is scoped to one untouched 1-D pure-atom law at seed 0. |
| D2 | Threshold rule | Typed rule with the canonical witness only (no tolerance family). |
| D3 | H1 host | The ring8 host: G/D 96x3, critic Fourier 3, z_dim 4, 256 pure atoms, batch 128, 1200 updates, 24 checks with the last 5 sustained. |
| D4 | PASS criterion | Exact sustained PASS (exact joint gate at each of the last 5 checks) for pure-atom cohorts. Continuous laws (gaussian1d) keep the eval-resampled robust pass. |
| D5 | Fallback | None. A slot that fails admission reports "no independent holdout" (label BLOCKED or not_measured, never FAIL). |
| D6 | mix5 | Retired. Its law has no v3 role under any suffix. |
| D7 | ring8 | Re-declared as `api-ring8-acquire-exact` (gating) and `api-ring8-hold-exact` (stability only) before any selection run, measured through the output-only tap. gaussian1d stays sampled with n frozen. The recipe is named explicitly. The claim is scoped to the pure-atom cohort. The -gap and A0-v2 evidence stays byte-for-byte. |

## Binding details carried by the chosen options (from the decision pages)
- **D2:**
  - Each declaration freezes a per-gate class table:
    - mass-type: mass_tv, min_mass_ratio, 1-hq, outlier/spill/bridge mass;
    - scale-type: KS, W1, mean error, covariance error, eigen ratios.
  - Mass-type gates: arithmetic midpoint and linear exceedance. tau sits strictly between adjacent achievable values; a tie goes to the stricter side.
  - Scale-type gates: geometric midpoint, with floor epsilon_g = the witness's own constructive discretization error (for example 1/(2n) for KS), frozen.
  - The exceedance zero is the canonical witness value.
  - The rule runs once, before any candidate runs. Its output is published as literal hashed numbers in each card, and the witness computation is kept as their derivation record (repo threshold format).
- **D4:**
  - Freeze B and the resampling seed (with n) for the continuous branch.
  - robust_pass raises on atom cohorts.
  - exact5 on a continuous cohort is INVALID.
  - v1 and the binding gate are shown beside every exact verdict.
  - PASS reuses the sustained() semantics (24 checks, trailing 5, live endpoint).
  - The continuous-branch robust pass is a competent-baseline rule with no Forge parity, and is labelled that way.
- **D1:**
  - Named a "competent-baseline confirmation stage", never a Forge "holdout"; Forge's holdout_claim column still reads not_performed.
  - Mass is scored against the finite allocation 128/77/51.
  - An exact FAIL is reported as "not confirmed at seed 0".
- **D3:**
  - The 1-D output/critic-input change is part of the task identity, with no other width or band change.
  - A stationary capacity control is pre-registered (the frozen G class must be able to place the quantile table).
  - The Fourier count is never retuned after a FAIL.
  - H1 code lives in a new module outside master (subclass VectorFixture); there is no master edit.
- **D5:** A pre-scoring erratum that does not change the task identity and has zero candidate scores may supersede a hash, keeping the old hash recorded. Anything after a score is a new policy version.
- **D6:** Additive retirement record bound to the v2 file hashes (holdout-card-v2.json, DECLARATION-ADDENDUM-1.json, VF5), giving contamination as the reason. It includes a lineage note.
- **D7:**
  - The tap is a declared sampling law (closest existing: enumerated_prior_without_output_noise), not just a name.
  - Pins: table law, sigma 0 / eps 0, output_noise false, DV12 off, served state named, weights by row position. If the API cannot deliver these, the result is BLOCKED; there is no sampled fallback.
  - The ring8 ids stay toy-audit identities outside the Forge board.

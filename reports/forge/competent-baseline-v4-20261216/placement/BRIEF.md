# Placement capability — shared brief (2026-12-16)

## Goal
Get a COMPETENT native baseline: a named ParticleGAN recipe preset that, run unmodified on the task-owned hosts at
protocol seed 0, passes BOTH gating identities, then confirms on the untouched H1 holdout:
- `api-ring8-acquire-exact`: exact sustained PASS (all of the last 5 of 24 checks) of the 256 served atoms of the
  ring8 particle table after 1200 updates. Frozen thresholds: hq >= .5098 (badness tau .490234), mass_tv <= .0449219,
  min_cov_eigen >= .662058, max_cov_eigen <= 1.38716 (per-mode covariance eigenvalues relative to sigma^2),
  max_radial_ks <= .0365733, modes == 8. ring8 = 8 Gaussians, radius 3, sigma .07, equal mass.
- `api-gaussian1d-acquisition-v3`: robust PASS (observed sustained PASS and 95% Clopper-Pearson LCB >= .90 over
  eval-draw replicates). Thresholds mean_err <= .0552749, std_ratio in [.943041, 1.05386], cdf_ks <= .05. MoG-prior host.
- H1 `api-line3-shapes-exact` confirmation (never run yet; do NOT run it or read its witness/references beyond the card).
Owner direction: KEEP the exact ring8 bar; build a DECLARED particle-placement recipe capability through Forge; then a
new selection + H1 confirmation.

## Current state (no preset passes)
- 38 master 0.18.1 presets: ring8 acquire 0/35 eligible pass; gaussian1d 17/35 robust pass.
- Nearest ring8 worst-gate exceedance (1 = threshold): t4_nash_v3 4.16, unified_v19 4.34, unified_v14 4.48,
  t4_arch 4.49; DEFAULT unified_v20 10.5 (8 balanced modes, under-dispersed ~55-70% sigma, one stray row).
- At update 1200: radial KS fails 35/35, min_cov 34/35, max_cov 30/35, mass_tv 17/35, modes 2/35.
- An ideal iid sampler of the true law passes the joint gate 0/1000 (median radial KS .217): the bar demands
  near-QUANTILE placement of 32 rows/mode, better than iid. The host generator class fitted directly to the witness
  passes (radial KS .0264) — attainable by the architecture.
- Prior attempt (not upstream): energy-distance transport over a seen-data FIFO memory (branch
  gabehamilton/energy-transport, worktree work/wt-energy; outputs/native-baseline/, E-judge.md): 162 configs, ring8
  0 pass even at LOOSER gates (KS<=.10, max_cov<=1.5); best KS ~.15-.20, max_cov 2.3.

## Paths
- O = /Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline
- W = /Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work
- Exact evaluator + gates: O/v3/lib/exact_eval.py, O/v3/lib/tap.py, cards O/v3/declarations/api-ring8-acquire-exact.json,
  O/v3/declarations/api-gaussian1d-acquisition-v3.json; admission/witness derivations O/v3/admission/*-derivation.json
  and *references.json/npz; spec O/v3/SPEC-A.md; runner O/v3/run/run_exact_vector.py, O/v3/run/run_g1d_v3.py.
- Per-cell results: O/v3/selection/records.json (cells[].checks[] has per-check metrics incl. step 1200).
  Bulk served tables per cell: O/v3/runs/api-ring8-acquire-exact/<recipe>/ (numpy tables, receipts).
- Master 0.18.1 checkout (read-only): W/wt-master-0181. Develop (read-only, detached d2e487676, also 0.18.1): W/wt-develop.
  Recipe system: particlegan/recipes.py (Recipe dataclass, presets, get_recipe), particlegan/training.py,
  particlegan/priors.py, particlegan/birth_death.py, particlegan/coulomb_prior.py; ring8 host in
  benchmarks/toy_audit/api_vectors.py (case api-ring8-acquire); gaussian1d host benchmarks/toy_audit/api_gaussian1d.py.
- Forge: experiments/forge/ (in develop), configs/forge/ideas|studies, EXPERIMENTATION.md, RESEARCH_GLOSSARY.md,
  reports/forge/problems.md, reports/forge/technique-inventory.md. Recall: `cd W/wt-develop && uv run --quiet python -m
  experiments.forge recall --query "<topic>"` (JSON output; read selectively).

## Rules that bind any design (AGENTS.md)
- The recipe owns every training update/intervention; hosts must not do particle placement, cluster fitting, weight
  resets or post-optimizer repairs. A new mechanism = public recipe capability + declared delta + own evidence identity.
- One global trainer configuration across tasks. Architecture, data law, batch sequence, prior init/capacity, budget
  and cadence are task-owned and fixed. Recipes may only use what the host gives them (seen data), never the target law.
- Checkpoint every behavior-changing state and RNG stream; exact continuation must hold.
- No seed searches. Seed 0. Faithful FAIL > PASS by changing the formula.
- Master and the v3 archive are read-only. Do not modify any file under W/wt-master-0181, W/wt-develop or O/v3.

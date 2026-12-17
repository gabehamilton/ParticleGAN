# Design-phase brief (read after ../BRIEF.md and ../understand/*.md)

## What the maps established (../understand/)
- The ring8 exact bar needs ~one atom per equal-mass radial annulus around each mode centre (witness = mid-quantile
  radii x golden angles; KS floor 1/64). Generic 2-D objectives (energy distance, sliced W, Laguerre centroid, MMD,
  kinetic_transport) converge to shell packings with radial KS .08-.17 even as free atoms; their own minimisers score
  better than the witness (feasibility.md). Only algorithm (f) passed as free atoms: sliced midpoint-quantile matching
  + a radial step matching each atom's distance from a local data centre (mean-shift) to the data's mid-quantile
  distances, using ALL seen data (KS .023-.033). A 16k FIFO is not enough (KS .036-.07).
- Atoms are G(z_k) (3x96 MLP, ~19.3k params) for prior rows 0..255; the recipe can move G, prior.z (1024 rows) and
  the critic. All rows start at the origin. Host draws 128 rows/step with replacement; batch 128; 1200 updates.
- The pullback family (unified_*, t4_arch, axiom, minimal) already moves prior.z toward per-row data-space targets with
  G frozen (Part B, particlegan/_unified_v20/prior.py:3008-3250; _t4_arch/pullback.py:69). Rows are assigned by
  Laguerre duals (semi-discrete OT, balanced mode mass) and the per-row target is a cell centroid + Weyl Box-Muller
  offsets (iid-like, moment-fixed) -> radial KS .26-.58. Replacing those offsets with data-derived quantile targets is a
  natural hook.
- g1d-robust AND ring8-nearest presets: t4_nash_v3, unified_v19, unified_v14, unified_v15, unified_v16, unified_v17,
  unified_v20 (ring8 rank 17). minimal passes min_cov on ring8 (.81) but fails g1d robust.
- g1d host: MoGParticlePrior (256 rows, z_dim 2, fixed sigma .025), served G(z_i + .025 eps), 1-D target N(2,.5^2).
  The new capability MUST be defined (or a declared exact no-op) on MoG priors: an error there is ERROR = not competent.
- H1 (line3 shapes, 1-D input) is the confirmation; do not run it, do not read its references/witness.

## Dev loop (bit-exact with the official runner; ../understand/g1d-and-devloop.md B2-B5)
```
NEW=<your worktree>; DEV=$O/placement/dev/<your-key>
cd ../understand/dev-proto   # dev_cell.py, dev_score.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$NEW uv run --quiet --no-project --python 3.12 --with torch==2.15.0 \
  --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
  python -B dev_cell.py --checkout $NEW --task ring8|g1d --recipe NAME --out $DEV/cells/<sha>/<task>__NAME
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$NEW uv run --quiet --no-project --python 3.12 --with torch==2.15.0 --with numpy \
  --with scipy python -B dev_score.py --checkout $NEW $DEV/cells/<sha>/ring8__NAME $DEV/cells/<sha>/g1d__NAME
```
- ring8 cell ~35 s, g1d ~26 s. Run long jobs with Bash run_in_background and poll; never block > 4 min in one call.
  At most 4 concurrent cells per designer (two designers share 10 CPUs). Commit before each measurement (the
  runner records the source identity).
- Anchor: after adding your flag (default OFF), the base preset on your branch must reproduce the recorded
  table_sha256 values in O/v3/runs/api-ring8-acquire-exact/<base>/exact-tap.json (flag-off bit-identical).

## Rules (AGENTS.md; non-negotiable)
- New mechanism = public Recipe field(s) + named preset with an explicit declared delta vs its base preset. One global
  config across tasks. Flag OFF must be bit-identical for every existing preset (no extra RNG draws, state keys or
  optimizer groups).
- Recipe may use only seen data and its own state. No target-law knowledge: no known centres, no K=8, no Gaussian /
  chi2 assumption, no sigma=.07. No host changes (git diff 03ab6ad13 -- benchmarks/ must stay empty).
- Recipe-owned state + RNG streams must be checkpointable (state_dict) with exact continuation.
- Seed 0 only; never run the same config with another seed. Log EVERY configuration you measure (tuning budget is
  disclosed) in your design doc. Faithful FAIL > PASS by bending the formula.

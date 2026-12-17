# Source revision of `mixed_derivative_r1r2` (2026-12-17)

Placement revision r2 (preset `t4_nash_v3_placement_v2`; both new fields default off) changes `particlegan/training.py`.
- `configs/forge/tasks/mixed_derivative_r1r2.json` now pins the new `training.py` sha256 (`1030752a…`,
  `1030752ad2ab1b0d26c3c08934fd23366e39a900143ec682ee0bb8b392bd087e`). The old pin was `9cb66908…`
  (`9cb66908ab38e7c7b85ed8c94c8b05668bcab05d1f5b4fe7ad4bbe8474aa41c5`), from the placement v1 source
  ([SOURCE-REVISION-20261216.md](SOURCE-REVISION-20261216.md), unchanged).
- Cause: the placement v2 recipe fields (`placement_lr_hold`, the fit-lr hold through `placement_lr_scale`;
  `placement_radial_centred`, passed to the placement table) and the schema-2 placement packet, whose update
  counter the trainer's restore now checks against `completed_steps`. Flag-off code paths are unchanged.
- This is a new source revision of the task, not new evidence.
- `receipt.json` and `README.md` in this directory are unchanged. The receipt remains bound to source commit
  `b9aa2691c` and its own digests, and its grade covers only that source.
- The R1/R2 mixed-derivative fidelity of the new source is unmeasured until the task is rerun. Flag-off identity
  with earlier sources does not substitute for this task's evidence.

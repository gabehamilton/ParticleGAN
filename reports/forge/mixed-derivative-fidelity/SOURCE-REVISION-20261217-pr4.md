# Source revision of `mixed_derivative_r1r2` (2026-12-17, PR 4 review)

The placement interrupted-update guard (commit `7a5cc9443`, PR 4 review M2) changes `particlegan/training.py`.
- `configs/forge/tasks/mixed_derivative_r1r2.json` now pins the new `training.py` sha256 (`23514813…`,
  `23514813fa1e3dee380ff1ea224a8bcd2f488b9b6e6e19326a881b80ef164be3`). The old pin was `1030752a…`
  (`1030752ad2ab1b0d26c3c08934fd23366e39a900143ec682ee0bb8b392bd087e`), from placement revision r2
  ([SOURCE-REVISION-20261217.md](SOURCE-REVISION-20261217.md), unchanged).
- Cause: `GANTrainer.state_dict()` and `step()` refuse while the placement table counter is ahead of
  `completed_steps` (an update that failed after the table began moving); restore validation reads the expected
  checkpoint structure through the unguarded `_boundary_state_dict()`. Without placement, and at every completed
  update with it, these checks pass and the code paths are otherwise unchanged.
- This is a new source revision of the task, not new evidence.
- `receipt.json` and `README.md` in this directory are unchanged. The receipt remains bound to source commit
  `b9aa2691c` and its own digests, and its grade covers only that source.
- The R1/R2 mixed-derivative fidelity of the new source is unmeasured until the task is rerun. Flag-off identity
  with earlier sources does not substitute for this task's evidence.

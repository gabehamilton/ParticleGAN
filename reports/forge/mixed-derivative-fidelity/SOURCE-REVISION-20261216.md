# Source revision of `mixed_derivative_r1r2` (2026-12-16)

The placement target-table capability (`t4_nash_v3_placement`, default off) changes `particlegan/training.py`.
- `configs/forge/tasks/mixed_derivative_r1r2.json` now pins the new `training.py` sha256 (`9cb66908…`). The old pin
  was `5578c821…`, from master 0.18.1. The intermediate placement pins `4c945ae7…` and `60cf4b25…` moved with the
  PR #3 review fixes (placement-only restore, host and sampling guards; flag-off code paths unchanged).
- This is a new source revision of the task, not new evidence.
- `receipt.json` and `README.md` in this directory are unchanged. The receipt remains bound to source commit
  `b9aa2691c` and its own digests, and its grade covers only that source.
- The R1/R2 mixed-derivative fidelity of the new source is unmeasured until the task is rerun. The flag-off anchors are
  bit-identical to 0.18.1, but that does not substitute for this task's evidence.

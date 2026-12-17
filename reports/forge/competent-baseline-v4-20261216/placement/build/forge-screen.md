# Forge screen: placement-target-table-v1-study — BLOCKED (host), 2026-12-16

- Checkout: W/wt-placement at 38ce16c39 (the same commit as the pinned v4 candidate).
- The plan (CPU, through tier 1) can run 3 of 15 tasks: ring16_acquisition_v2, gaussian1d_smoke_v2 (the study's
  falsifier and prediction task) and zero_tanh_smoke.
- 12 tasks are BLOCKED by design. Placement executes only inside `GANTrainer.step` on an audited public-trainer
  vector host. This is a declared eligibility boundary, not a numerical failure.
- `forge run ... --gpus cpu` exit 2: `cannot determine physical host memory from /proc/meminfo`.
  - `experiments/forge/queue.py:host_capacity` (master 0.18.1) is Linux-only, has no override, and this host is
    macOS.
  - Request 2bdf3328738e2b5186946d92 was queued into the shared default queue
    (`~/dev/ai/ParticleGAN/particlegan-v1/runs/forge`), then cancelled with `forge cancel`. No task executed.
- Status: **BLOCKED**, not FAIL. The study's hypothesis (gaussian1d_smoke_v2 final cdf_ks ≤ .05) is unmeasured.
- To run it: use a Linux host. Set `PARTICLEGAN_FORGE_QUEUE` to a private queue root so the shared queue is not
  touched, then run
  `python -m experiments.forge run placement-target-table-v1 --study placement-target-table-v1-study --gpus <id|cpu>`
  and the `readout`.
- Log: W/logs/forge-placement-screen.log.

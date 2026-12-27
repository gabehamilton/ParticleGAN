# Control-law comparison

Current board for this goal. CPU Forge study, protocol seed 0, parent `bcap_adam`.
The only trainer delta is `control_law=singular_ttur`. Not a qualification and not a default.

Logs: `tail -F runs/forge/events.jsonl`

Spent 151.9 s on the control and 88.4 s on the law. Studies are read out.

| Task | bcap_adam | singular_ttur | What the numbers say |
| --- | --- | --- | --- |
| `ring16_acquisition` | FAIL · 12/16 modes, HQ 0.582, cov 2.91 | FAIL · 16/16 modes, HQ 0.913, cov 1.84 | Coverage and HQ improved. Covariance error is still above 0.85, so the gate fails. |
| `zero_tanh_smoke` | FAIL · mean abs 0.00692 | FAIL · mean abs 0.00693 | Same miss of the 0.005 bound. Saturation stayed 0. |
| `precision_gaussian_fp32` | FAIL · KS 0.103, mean/σ 0.194 | FAIL · KS 0.086, mean/σ 0.104 | Closer, still above KS 0.05. Diagnostic, not a counted gate. |
| `precision_gaussian_mxfp8` | FAIL · KS 0.238, mean/σ 0.418 | FAIL · KS 0.055, mean/σ 0.003 | Large move toward the Gaussian. Still a KS miss. Stretch. |
| `precision_gaussian_nvfp4` | FAIL · KS 0.118 | FAIL · KS 0.142 | No gain at 4-bit. Stretch. |
| `gaussian1d_smoke` | INCOMPLETE | INCOMPLETE | Host requires CUDA. The study prediction was not measured. |
| `five_word_joint_smoke` | INCOMPLETE | BLOCKED | Control needs CUDA. The law is refused because this host is not `GANTrainer`. |
| behavior and model hosts | several PASS | BLOCKED | The law was not applied. Those passes are not evidence for it. |

Do not adopt `singular_ttur`. Stop this revision. A CUDA rerun is a new cohort, not a continuation.

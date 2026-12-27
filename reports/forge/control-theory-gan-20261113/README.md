# Control laws for GAN convergence

The current board is the Forge comparison in [leaderboard.md](leaderboard.md).
The 400-step screen below is motivation only.

Diagnostic screen, not a qualification and not a default change. The current
board is [leaderboard.md](leaderboard.md). Terminal metrics are in
[results.json](results.json). Bulk JSONL stays in `.context/control-laws/`.

```sh
tail -F .context/control-laws/screen.log
```

## What was already in the trainer

ParticleGAN already has pieces of classical control, under other names:

| Existing mechanism | Control analogue | Why it was not retested |
| --- | --- | --- |
| Cosine / exponential LR | open-loop gain schedule | Clocked, not feedback |
| `critic_payoff_damping` | nonlinear P on the critic rate | No integral, no generator actuator |
| `d_guard_ratio` | relay / spike trip | Already a critic intervention |
| `direct_particle_gain` | sign-agreement gain | Prior-row actuator, not the G/D command |
| A2 latent damping | velocity damping | Prior rows only |
| Adam moments, AMSGrad, EMA serving | low-pass / observer | Parameter filter, not a game-error controller |
| R1/R2, BCap | local contraction | Penalty, not a command law |
| DV12 / stationarity / Atlas | adaptive policy | Owns the rate; composition is rejected |
| `generator_gradient_response` | coherence low-pass | Already a G-gradient law; composition is rejected |

The open failures these laws were aimed at are oscillation instead of settling,
drift after acquisition, and tanh-rail lock. See [problems.md](../problems.md).

## Candidates

Measurement, for every law: detached payoff gap `mean(D(fake)) - mean(D(real))`,
divided by a checkpointed RMS. Actuator: temporary critic LR scale, and the same
kind of scale on generator-side network groups. The latent table is not scaled.
Gains are one global untuned set in `particlegan/control_law.py`. Critic scale
from an observation applies on the next critic step, except anti-windup, which
cuts a saturated critic step immediately.

| Rank | Law | Why it was a candidate | Screen result |
| --- | --- | --- | --- |
| 1 | `singular_ttur` | Singular perturbation: speed the critic only while the gap is large, then return to matched rates. Distinct from a fixed `d_lr_mult`. | Best. Beat `none` on every task and kept 3/3 gates. Lowest tanh oscillation (0.095 vs 0.266). |
| 2 | `lead` | Phase lead on the gap, DC gain 1, high-frequency gain 3. | Better mean quality, but Gaussian KS 0.098 missed the 0.08 gate. |
| 3 | `cascade` | Slow outer gap loop sets a D/G ratio; fast inner loop tracks the measured gradient-norm ratio. | Best tanh cell (quality 0.207 vs 1.085; std ratio 0.98). Quietest bimodal oscillation (0.115). Gaussian mean error 0.241 failed the 0.20 gate. |
| 4 | `lag` | Extra low-frequency gain, high-frequency gain 0.5. | Slightly better mean quality. Gaussian KS 0.087 missed 0.08. |
| 5 | `none` | Parent. | 3/3 gates. Reference. |
| 6 | `sliding_boundary` | Drive the gap to a surface, with a boundary layer so the relay does not chatter. | Gates held. Oscillation rose (0.51–0.58). The layer did not remove chattering at this gain. |
| 7 | `notch` | Unity-DC notch at the alternating-update frequency. | Gates held. No meaningful gain over `none`. |
| 8 | `pid` | Filtered PID on the normalized gap. | Gaussian KS 0.107 failed. Oscillation did not fall. |
| 9 | `event_deadzone` | Hysteresis hold at the actuator floor once the normalized gap is small. | Gates held. Tanh quality worse (1.41 vs 1.09). |
| 10 | `anti_windup` | Freeze/leak the integrator and cut the critic step when logits are large and gradients vanish. | Gaussian mean error 0.45. The tanh task never reached the rail (`rail_frac` 0), so this did not test rail lock. |
| 11 | `reset_integral` | Clegg reset: clear the integrator when the gap changes sign. | Gaussian mean error 0.26. Reset did not improve settling here. |

Not tested, and why:

- LQR / MPC / pole placement: no identified plant. A fitted local model would be a different optimizer, not a command law.
- Smith predictor: this loop has no multi-step delay to compensate.
- Kalman observer: Adam and the RMS normalizer already filter the measurement.
- H-infinity: without a plant it collapses to gradient clipping.
- Consensus / passivity on particles: Coulomb, VICReg, and birth-death already own that actuator.
- Clocked gain schedules and feedforward of a target shift: the recipe must not read the task clock or the shift schedule.
- Extremum seeking and fractional-order control: probing noise, no mapped failure.

## Protocol

Parent `get_recipe("bcap_adam")`. The only delta is `control_law`. Protocol seed 0,
`particlegan.init.deterministic_orthogonal_` (G seed 0, D seed 1, prior seed 2),
128-row MoG, `sigma_rel` 0.05, width-32 MLP, batch 64, 400 updates, eval 2048
live samples every 50 steps. Data and generator-target batches use generators
seeded 0 and 101. CPU, one thread, 25.8 s total.

| Task | Law | Pass |
| --- | --- | --- |
| `gaussian` | `N(0,1)` | mean error ≤ 0.20, std ratio in [0.80, 1.20], KS ≤ 0.08 |
| `bimodal` | equal `N(±1.5, 0.25²)` | both 0.75-balls hold ≥ 0.25 of samples |
| `tanh_rail` | `N(0.8, 0.08²)`, tanh head | mean error ≤ 0.15, rail fraction ≤ 0.05, std ratio in [0.50, 2] |

Quality is the sum of those normalized errors. Lower is better. Relative quality
divides by the `none` cell. Oscillation is the fraction of payoff-gap sign changes.
A numerical FAIL is kept. Gains were not changed after the run.

## Forge follow-up

That comparison was run and read out. Studies
`control-law-singular-ttur-v1-study` and `control-law-bcap-adam-v1-study`,
CPU, protocol seed 0, counted Tier 1. The law is not adopted. See the current
board.

On cells both arms trained, `singular_ttur` raised ring16 from 12/16 modes and
HQ 0.582 to 16/16 and HQ 0.913, but covariance error stayed at 1.84 against a
0.85 bound, so the gate is still FAIL. `zero_tanh_smoke` did not move
(mean absolute error 0.0069, bound 0.005, saturation 0). The fp32 precision
Gaussian KS moved from 0.103 to 0.086 and still missed 0.05.

`gaussian1d_smoke` is INCOMPLETE on both arms: that host requires CUDA, so the
study prediction was not measured. Behavior, word, and model hosts BLOCK the
law because they do not execute `GANTrainer`. Control passes on those hosts
are not evidence for the law.

Stop this revision. Do not retune gains and do not add a second seed. A CUDA
measurement would be a new cohort.

# Forge experiments by tier

Current task assignments, grouped by goal view and qualification tier. Required tasks gate progression; ranking and diagnostic tasks retain their declared roles.

Catalog: **119 tasks**; **119 assigned** to at least one view; **0 unassigned**. Showing **36/36 views**.

Declared priors across the catalog: **99 MoGParticlePrior**, **20 ParticlePrior** (including **4 nonsampled parameter controls**). Every experiment defines `execution.prior` explicitly; candidate and API defaults cannot supply it. `kind: mog` selects `MoGParticlePrior`; `kind: particle_cloud` selects `ParticlePrior`. Sigma alone does not identify the code path. Ordinary Forge MoG tasks require positive sigma; archived zero-sigma MoG evidence keeps its recorded kind. Task sigma is absolute; API demonstrations may instead record the recipe's relative `sigma_rel`.

Reproducible comparisons use the fixed screening seed `0` and candidate-independent named RNG streams. Within each task, candidates share architecture, data law, batch size, prior, initialization, training budget, evaluation cadence and sampling law. Only the declared trainer change varies. The initialization column exposes fixed controls and component policies that take precedence over the deterministic orthogonal fallback; these are separate comparison cohorts. Historical results retain their original bindings.

Regenerate from the repository root with `python -m experiments.forge experiments-by-tier --output reports/forge/EXPERIMENTS_BY_TIER.md`. Add `--json` for machine-readable output (use a `.json` output path when saving). Regeneration reads declarations and published artifacts and launches no training.

Tier 1 is smoke, Tier 2 is quality, Tier 3 is endurance, and Tier 4 is stress_and_formulations. Views may leave later tiers empty. Placement follows each view's policy.

Held tasks are still run and shown but are not counted until one recipe passes them together with every counted task. A diagnostic task removed from the count is carried by another counted task or cannot run as declared. Each such role links to its explanation; a view whose highest tier has only held tasks never shows PASS: a candidate that passes every counted tier gets HELD, and a counted failure still shows as a failure.

Steps and timeouts are declared per task, rather than measured costs. Tasks in an uninterrupted execution group share one run; their budgets must not be added together. Continuation rows distinguish total steps from additional or extension steps.

## Review experiments and solutions

Use the tier tables to see the current requirements, then open each task's experiment guide for its question, numerical gates, recorded configurations and related training GIFs.

- [Current solution leaderboard](technique-inventory.md): selected configurations and complete Forge tier denominators.
- [Research memory](EXPERIMENT_MEMORY.md): hypotheses, comparisons, failure explanations and recommendations.
- [All retained public-API questions](../toy_audit/api_contract/QUESTION_RANKING.md): the wider research catalog, explanations, results and goal GIFs.
- [Public-API experiment readout](../toy_audit/api_contract/RUN_REPORT.md): completed protocols and failed numerical bounds.
- [Public-API test contract](../toy_audit/api_contract/README.md): reproduction commands and exact scope of the demos.

Recorded Forge outcomes below are lookups by exact task ID from the current solution publication; their source revision and runtime remain explicit. Related API variants illustrate the question under their own gates, recipes, priors, initialization, budgets and sampling laws. Their PASS results do not qualify a different Forge task or the latest checkout. The solution leaderboard remains the single ranking for its goal.

This report follows changing declarations and published evidence; it selects no release winner. Release selection requires full Forge qualification and review of the winner. A smoke-qualified entry or historical pass alone does not establish release readiness.

## Current tier assignments

| View | Revision | Tier 1 | Tier 2 | Tier 3 | Tier 4 | Declared calibration |
| --- | ---: | --- | --- | --- | --- | --- |
| [aligned-laws-v3](../../configs/forge/views/aligned-laws-v3.json) | 1 | 24 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [aligned-laws-v4](../../configs/forge/views/aligned-laws-v4.json) | 1 | 27 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [aligned-laws-v5](../../configs/forge/views/aligned-laws-v5.json) | 1 | 27 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [bcap_convolution_images](../../configs/forge/views/bcap_convolution_images.json) | 1 | 4 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [bispf_throughput_small](../../configs/forge/views/bispf_throughput_small.json) | 2 | 2 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [bn_dcgan_b256_diagnostic](../../configs/forge/views/bn_dcgan_b256_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [bytegan_stretch](../../configs/forge/views/bytegan_stretch.json) | 1 | 2 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [clockfree_continuous](../../configs/forge/views/clockfree_continuous.json) | 6 | 5 required | 11 required | 2 required | 0 tasks | provisional |
| [coupled_player_balance](../../configs/forge/views/coupled_player_balance.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [cpu_step_resources](../../configs/forge/views/cpu_step_resources.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [dcgan_performance](../../configs/forge/views/dcgan_performance.json) | 2 | 4 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [discriminator_stability](../../configs/forge/views/discriminator_stability.json) | 28 | 17 required, 5 stretch | 28 required, 19 stretch, 1 diagnostic | 3 required | 14 stretch | provisional |
| [encoder_posterior_odds](../../configs/forge/views/encoder_posterior_odds.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [formulation_comparison](../../configs/forge/views/formulation_comparison.json) | 4 | 4 required | 11 required, 1 diagnostic | 1 required | 0 tasks | provisional |
| [four-laws-adherence-v2](../../configs/forge/views/four-laws-adherence-v2.json) | 2 | 29 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [functional_trust_diagnostic](../../configs/forge/views/functional_trust_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [global_minima_stretch](../../configs/forge/views/global_minima_stretch.json) | 1 | 2 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [grid25_energy_diagnostic](../../configs/forge/views/grid25_energy_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [host_profile_transfer](../../configs/forge/views/host_profile_transfer.json) | 7 | 4 required | 11 required, 1 diagnostic | 1 required | 0 tasks | provisional |
| [matched_codebook_noise_diagnostic](../../configs/forge/views/matched_codebook_noise_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [misgan-bispf-research-v1](../../configs/forge/views/misgan-bispf-research-v1.json) | 2 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [mixed_derivative_fidelity](../../configs/forge/views/mixed_derivative_fidelity.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [operator_realization_diagnostic](../../configs/forge/views/operator_realization_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [paired_arc_diagnostic](../../configs/forge/views/paired_arc_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [paired_scale_critic](../../configs/forge/views/paired_scale_critic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [pareto_conflict](../../configs/forge/views/pareto_conflict.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [particle_interpolation_stretch](../../configs/forge/views/particle_interpolation_stretch.json) | 1 | 3 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [quality_coverage](../../configs/forge/views/quality_coverage.json) | 5 | 4 required | 11 required | 0 tasks | 0 tasks | provisional |
| [r4-occam-ablation-v1](../../configs/forge/views/r4-occam-ablation-v1.json) | 2 | 14 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [rotated_critic_diagnostic](../../configs/forge/views/rotated_critic_diagnostic.json) | 1 | 1 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [sequence_3d_coverage_rev28](../../configs/forge/views/sequence_3d_coverage_rev28.json) | 1 | 9 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [slider_coverage_rev27](../../configs/forge/views/slider_coverage_rev27.json) | 1 | 7 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [t3_causal_isolation_stretch](../../configs/forge/views/t3_causal_isolation_stretch.json) | 2 | 2 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [t4-strange-architectures-v1](../../configs/forge/views/t4-strange-architectures-v1.json) | 2 | 6 diagnostic | 0 tasks | 0 tasks | 0 tasks | undeclared |
| [t4_imbalance_nash_stretch](../../configs/forge/views/t4_imbalance_nash_stretch.json) | 1 | 3 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |
| [vaegan_coverage](../../configs/forge/views/vaegan_coverage.json) | 1 | 2 diagnostic | 0 tasks | 0 tasks | 0 tasks | provisional |

## aligned-laws-v3

Declaration: [aligned-laws-v3](../../configs/forge/views/aligned-laws-v3.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Aligned Laws v3 diagnostic suite pairs 14 aligned public-API falsification probes (2 retained Law 1.1 probes + 7 P1 probe repairs + 5 P2 new probes covering 100% of Schema v2 Laws 1-5 and all 13 non-overlapping sub-laws) with 8 key Forge anchors and 2 smoke prerequisites. Supplies cohort-isolated research diagnostic and NVML energy-action telemetry only; preserves four-laws-adherence-v1, four-laws-adherence-v2, discriminator_stability, and all historical receipts byte-for-byte.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

24 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-aniso-unequal-modes) | four_laws / fl_law1_aniso_unequal_modes | 1500 | 600 | — |
| [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-highd-rank-d32-v2) | four_laws / fl_law1_highd_rank_d32_v2 | 1400 | 900 | — |
| [fl_law1_chart_smooth_and_atomic](../../configs/forge/tasks/fl_law1_chart_smooth_and_atomic.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-chart-smooth-and-atomic) | aligned_laws / fl_law1_chart_smooth_and_atomic | 900 | 600 | — |
| [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bn-dcgan-rgb32-b256-diagnostic) | bn_dcgan_guard / bn_dcgan_rgb32_b256_diagnostic | 1200 | 600 | — |
| [fl_law2_dissip_codim1_v2](../../configs/forge/tasks/fl_law2_dissip_codim1_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-dissip-codim1-v2) | aligned_laws / fl_law2_dissip_codim1_v2 | 1200 | 600 | — |
| [fl_law2_deriv_gn_vit_sprites_v3](../../configs/forge/tasks/fl_law2_deriv_gn_vit_sprites_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-gn-vit-sprites-v3) | aligned_laws / fl_law2_deriv_gn_vit_sprites_v3 | 1600 | 900 | — |
| [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-misgan-four-mode) | public_api_model_toy / transfer_sustained | 1200 | 1800 | — |
| [fl_law3_obs_indep_mask_v2](../../configs/forge/tasks/fl_law3_obs_indep_mask_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-obs-indep-mask-v2) | aligned_laws / fl_law3_obs_indep_mask_v2 | 1200 | 600 | — |
| [fl_law3_metric_intrinsic_d64_v2](../../configs/forge/tasks/fl_law3_metric_intrinsic_d64_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-intrinsic-d64-v2) | aligned_laws / fl_law3_metric_intrinsic_d64_v2 | 1200 | 600 | — |
| [fl_law3_metric_orphan_d32_v3](../../configs/forge/tasks/fl_law3_metric_orphan_d32_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-orphan-d32-v3) | aligned_laws / fl_law3_metric_orphan_d32_v3 | 1200 | 600 | — |
| [fl_law3_fiber_cond_and_bigan](../../configs/forge/tasks/fl_law3_fiber_cond_and_bigan.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-fiber-cond-and-bigan) | aligned_laws / fl_law3_fiber_cond_and_bigan | 1000 | 600 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [fl_law4_realize_width_trust_kreiss](../../configs/forge/tasks/fl_law4_realize_width_trust_kreiss.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-realize-width-trust-kreiss) | aligned_laws / fl_law4_realize_width_trust_kreiss | 600 | 600 | — |
| [fl_law4_cond_swap_deep_critic_v2](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v2.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-swap-deep-critic-v2) | aligned_laws / fl_law4_cond_swap_deep_critic_v2 | 800 | 600 | — |
| [fl_law4_cond_resbn_conv1x1_v3](../../configs/forge/tasks/fl_law4_cond_resbn_conv1x1_v3.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-resbn-conv1x1-v3) | aligned_laws / fl_law4_cond_resbn_conv1x1_v3 | 500 | 600 | — |
| [fl_law4_cond_scale_shock_and_nvfp4](../../configs/forge/tasks/fl_law4_cond_scale_shock_and_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-scale-shock-and-nvfp4) | aligned_laws / fl_law4_cond_scale_shock_and_nvfp4 | 800 | 600 | — |
| [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r256) | dcgan_performance_v1 / image_training_performance | 13 | 300 | — |
| [fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5-energy-action-frontier) | aligned_laws / fl_law5_energy_action_frontier | 1000 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## aligned-laws-v4

Declaration: [aligned-laws-v4](../../configs/forge/views/aligned-laws-v4.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Aligned Laws v4 calibrated diagnostic suite pairs 17 non-overlapping public-API falsification probes (covering 100% of Schema v2 Laws 1-5 and all 16 decoupled sub-laws, with zero defective probes and zero cross-contaminating paired arms) with 8 key Forge anchors and 2 smoke prerequisites. Supplies cohort-isolated research diagnostic and post-NVML energy-action telemetry only; preserves aligned-laws-v3, four-laws-adherence-v1, four-laws-adherence-v2, discriminator_stability, and all historical receipts byte-for-byte.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

27 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-aniso-unequal-modes) | four_laws / fl_law1_aniso_unequal_modes | 1500 | 600 | — |
| [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-highd-rank-d32-v2) | four_laws / fl_law1_highd_rank_d32_v2 | 1400 | 900 | — |
| [fl_law1_chart_smooth_and_atomic](../../configs/forge/tasks/fl_law1_chart_smooth_and_atomic.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-chart-smooth-and-atomic) | aligned_laws / fl_law1_chart_smooth_and_atomic | 900 | 600 | — |
| [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bn-dcgan-rgb32-b256-diagnostic) | bn_dcgan_guard / bn_dcgan_rgb32_b256_diagnostic | 1200 | 600 | — |
| [fl_law2_dissip_codim1_v2](../../configs/forge/tasks/fl_law2_dissip_codim1_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-dissip-codim1-v2) | aligned_laws / fl_law2_dissip_codim1_v2 | 1200 | 600 | — |
| [fl_law2_deriv_gn_vit_sprites_v3](../../configs/forge/tasks/fl_law2_deriv_gn_vit_sprites_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-gn-vit-sprites-v3) | aligned_laws / fl_law2_deriv_gn_vit_sprites_v3 | 1600 | 900 | — |
| [fl_law2_deriv_smooth_vit](../../configs/forge/tasks/fl_law2_deriv_smooth_vit.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-smooth-vit) | aligned_laws / fl_law2_deriv_smooth_vit | 600 | 900 | — |
| [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-misgan-four-mode) | public_api_model_toy / transfer_sustained | 1200 | 1800 | — |
| [fl_law3_obs_indep_mask_v2](../../configs/forge/tasks/fl_law3_obs_indep_mask_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-obs-indep-mask-v2) | aligned_laws / fl_law3_obs_indep_mask_v2 | 1200 | 600 | — |
| [fl_law3_metric_intrinsic_d64_v2](../../configs/forge/tasks/fl_law3_metric_intrinsic_d64_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-intrinsic-d64-v2) | aligned_laws / fl_law3_metric_intrinsic_d64_v2 | 1200 | 600 | — |
| [fl_law3_metric_orphan_d32_v3](../../configs/forge/tasks/fl_law3_metric_orphan_d32_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-orphan-d32-v3) | aligned_laws / fl_law3_metric_orphan_d32_v3 | 1200 | 600 | — |
| [fl_law3_cond_fiber_tail](../../configs/forge/tasks/fl_law3_cond_fiber_tail.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-cond-fiber-tail) | aligned_laws / fl_law3_cond_fiber_tail | 1000 | 600 | — |
| [fl_law3_bigan_continuous_inv](../../configs/forge/tasks/fl_law3_bigan_continuous_inv.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-bigan-continuous-inv) | aligned_laws / fl_law3_bigan_continuous_inv | 1000 | 600 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [fl_law4_narrow_trust_kreiss](../../configs/forge/tasks/fl_law4_narrow_trust_kreiss.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-narrow-trust-kreiss) | aligned_laws / fl_law4_narrow_trust_kreiss | 600 | 600 | — |
| [fl_law4_bn_conv_stability](../../configs/forge/tasks/fl_law4_bn_conv_stability.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-bn-conv-stability) | aligned_laws / fl_law4_bn_conv_stability | 600 | 600 | — |
| [fl_law4_cond_swap_deep_critic_v2](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v2.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-swap-deep-critic-v2) | aligned_laws / fl_law4_cond_swap_deep_critic_v2 | 800 | 600 | — |
| [fl_law4_cond_resbn_conv1x1_v3](../../configs/forge/tasks/fl_law4_cond_resbn_conv1x1_v3.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-resbn-conv1x1-v3) | aligned_laws / fl_law4_cond_resbn_conv1x1_v3 | 500 | 600 | — |
| [fl_law4_cond_scale_shock_and_nvfp4](../../configs/forge/tasks/fl_law4_cond_scale_shock_and_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-scale-shock-and-nvfp4) | aligned_laws / fl_law4_cond_scale_shock_and_nvfp4 | 800 | 600 | — |
| [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r256) | dcgan_performance_v1 / image_training_performance | 13 | 300 | — |
| [fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5-energy-action-frontier) | aligned_laws / fl_law5_energy_action_frontier | 1000 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## aligned-laws-v5

Declaration: [aligned-laws-v5](../../configs/forge/views/aligned-laws-v5.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Aligned Laws v5 calibrated diagnostic suite updates two defective v4 items while preserving aligned-laws-v4, aligned-laws-v3, four-laws-adherence-v2, discriminator_stability, and all historical receipts byte-for-byte: (1) replaces fl_law4_cond_swap_deep_critic_v2 with fl_law4_cond_swap_deep_critic_v3 (adding a standalone critic-only 16L angular-valley arm to eliminate Law-1 valley starvation), and (2) replaces model_misgan_four_mode with model_misgan_four_mode_v2 (removing Forge's legacy prior_lr_mult=0.02 host clamp so each candidate executes its own declared prior_lr_mult). Supplies cohort-isolated research diagnostic telemetry only.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

27 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-aniso-unequal-modes) | four_laws / fl_law1_aniso_unequal_modes | 1500 | 600 | — |
| [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-highd-rank-d32-v2) | four_laws / fl_law1_highd_rank_d32_v2 | 1400 | 900 | — |
| [fl_law1_chart_smooth_and_atomic](../../configs/forge/tasks/fl_law1_chart_smooth_and_atomic.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-chart-smooth-and-atomic) | aligned_laws / fl_law1_chart_smooth_and_atomic | 900 | 600 | — |
| [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bn-dcgan-rgb32-b256-diagnostic) | bn_dcgan_guard / bn_dcgan_rgb32_b256_diagnostic | 1200 | 600 | — |
| [fl_law2_dissip_codim1_v2](../../configs/forge/tasks/fl_law2_dissip_codim1_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-dissip-codim1-v2) | aligned_laws / fl_law2_dissip_codim1_v2 | 1200 | 600 | — |
| [fl_law2_deriv_gn_vit_sprites_v3](../../configs/forge/tasks/fl_law2_deriv_gn_vit_sprites_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-gn-vit-sprites-v3) | aligned_laws / fl_law2_deriv_gn_vit_sprites_v3 | 1600 | 900 | — |
| [fl_law2_deriv_smooth_vit](../../configs/forge/tasks/fl_law2_deriv_smooth_vit.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-smooth-vit) | aligned_laws / fl_law2_deriv_smooth_vit | 600 | 900 | — |
| [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [model_misgan_four_mode_v2](../../configs/forge/tasks/model_misgan_four_mode_v2.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-misgan-four-mode-v2) | public_api_misgan_v2 / transfer_sustained | 1200 | 600 | — |
| [fl_law3_obs_indep_mask_v2](../../configs/forge/tasks/fl_law3_obs_indep_mask_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-obs-indep-mask-v2) | aligned_laws / fl_law3_obs_indep_mask_v2 | 1200 | 600 | — |
| [fl_law3_metric_intrinsic_d64_v2](../../configs/forge/tasks/fl_law3_metric_intrinsic_d64_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-intrinsic-d64-v2) | aligned_laws / fl_law3_metric_intrinsic_d64_v2 | 1200 | 600 | — |
| [fl_law3_metric_orphan_d32_v3](../../configs/forge/tasks/fl_law3_metric_orphan_d32_v3.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-metric-orphan-d32-v3) | aligned_laws / fl_law3_metric_orphan_d32_v3 | 1200 | 600 | — |
| [fl_law3_cond_fiber_tail](../../configs/forge/tasks/fl_law3_cond_fiber_tail.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-cond-fiber-tail) | aligned_laws / fl_law3_cond_fiber_tail | 1000 | 600 | — |
| [fl_law3_bigan_continuous_inv](../../configs/forge/tasks/fl_law3_bigan_continuous_inv.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-bigan-continuous-inv) | aligned_laws / fl_law3_bigan_continuous_inv | 1000 | 600 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [fl_law4_narrow_trust_kreiss](../../configs/forge/tasks/fl_law4_narrow_trust_kreiss.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-narrow-trust-kreiss) | aligned_laws / fl_law4_narrow_trust_kreiss | 600 | 600 | — |
| [fl_law4_bn_conv_stability](../../configs/forge/tasks/fl_law4_bn_conv_stability.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-bn-conv-stability) | aligned_laws / fl_law4_bn_conv_stability | 600 | 600 | — |
| [fl_law4_cond_swap_deep_critic_v3](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v3.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-swap-deep-critic-v3) | aligned_laws_v3 / fl_law4_cond_swap_deep_critic_v3 | 800 | 600 | — |
| [fl_law4_cond_resbn_conv1x1_v3](../../configs/forge/tasks/fl_law4_cond_resbn_conv1x1_v3.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-resbn-conv1x1-v3) | aligned_laws / fl_law4_cond_resbn_conv1x1_v3 | 500 | 600 | — |
| [fl_law4_cond_scale_shock_and_nvfp4](../../configs/forge/tasks/fl_law4_cond_scale_shock_and_nvfp4.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-scale-shock-and-nvfp4) | aligned_laws / fl_law4_cond_scale_shock_and_nvfp4 | 800 | 600 | — |
| [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r256) | dcgan_performance_v1 / image_training_performance | 13 | 300 | — |
| [fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5-energy-action-frontier) | aligned_laws / fl_law5_energy_action_frontier | 1000 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## bcap_convolution_images

Declaration: [bcap_convolution_images](../../configs/forge/views/bcap_convolution_images.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Four source-bound image diagnostics do not qualify a new source or adopt public defaults.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

4 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## bispf_throughput_small

Declaration: [bispf_throughput_small](../../configs/forge/views/bispf_throughput_small.json); revision 2; goal: `discriminator_stability`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

Candidate outcomes, metrics and measured costs: [leaderboard](technique-inventory.md).

### Tier 1: smoke

2 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## bn_dcgan_b256_diagnostic

Declaration: [bn_dcgan_b256_diagnostic](../../configs/forge/views/bn_dcgan_b256_diagnostic.json); revision 1; goal: `bn_dcgan_b256_diagnostic`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bn-dcgan-rgb32-b256-diagnostic) | bn_dcgan_guard / bn_dcgan_rgb32_b256_diagnostic | 1200 | 600 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## bytegan_stretch

Declaration: [bytegan_stretch](../../configs/forge/views/bytegan_stretch.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Two zero-sigma 256-byte codebook stretch toys do not establish whole-suite screen calibration or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

2 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [bytegan_bigan_dictionary](../../configs/forge/tasks/bytegan_bigan_dictionary.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-bigan-dictionary) | bytegan_bigan / bytegan_bigan_dictionary | 6000 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## clockfree_continuous

Declaration: [clockfree_continuous](../../configs/forge/views/clockfree_continuous.json); revision 6; goal: `clockfree_continuous`.

Declared calibration status: **provisional**.

Phase D historical calibration remains required

Candidate outcomes, metrics and measured costs: [leaderboard](leaderboards/clockfree_continuous.md).

### Tier 1: smoke

5 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-clockfree-audit-measurement-v1) | clockfree_audit / clockfree_parity | 24 | 300 | — |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |

### Tier 2: quality

11 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-anisotropic) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_overlap](../../configs/forge/tasks/vector_overlap.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-overlap) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_spiral](../../configs/forge/tasks/vector_spiral.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-spiral) | transfer_vector / transfer_sustained | 1600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [rotated100](../../configs/forge/tasks/rotated100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |

### Tier 3: endurance

2 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mode-hold) | ring_endurance / ring_extension | up to 7500 total; 300 extension | 3600 | group: ring_extension_v2 (uninterrupted) |
| [grid100_14k](../../configs/forge/tasks/grid100_14k.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100_continuation / native_accuracy | 14000 total; 7000 additional | 7200 | [grid100](../../configs/forge/tasks/grid100.json) (checkpoint); [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) (gate) |

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## coupled_player_balance

Declaration: [coupled_player_balance](../../configs/forge/views/coupled_player_balance.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Two fixed hostile architectures and an early training horizon. Threshold calibration and cross-task transfer remain open.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [two_player_balance_windows](../../configs/forge/tasks/two_player_balance_windows.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-two-player-balance-windows) | two_player_balance_windows / two_player_balance_windows | 32 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## cpu_step_resources

Declaration: [cpu_step_resources](../../configs/forge/views/cpu_step_resources.json); revision 1; goal: `cpu_step_resources`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cpu_update_overhead](../../configs/forge/tasks/cpu_update_overhead.json) | diagnostic | MoGParticlePrior (sigma=0.025; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cpu-update-overhead) | cpu_update_overhead / cpu_update_overhead | 28 | 120 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## dcgan_performance

Declaration: [dcgan_performance](../../configs/forge/views/dcgan_performance.json); revision 2; goal: `image_performance`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

4 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [dcgan_performance_r64](../../configs/forge/tasks/dcgan_performance_r64.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r64) | dcgan_performance_v1 / image_training_performance | 13 | 180 | — |
| [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r256) | dcgan_performance_v1 / image_training_performance | 13 | 300 | — |
| [dcgan_performance_b64](../../configs/forge/tasks/dcgan_performance_b64.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-b64) | dcgan_performance_v1 / image_training_performance | 13 | 180 | — |
| [dcgan_performance_w128](../../configs/forge/tasks/dcgan_performance_w128.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-w128) | dcgan_performance_v1 / image_training_performance | 13 | 180 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## discriminator_stability

Declaration: [discriminator_stability](../../configs/forge/views/discriminator_stability.json); revision 28; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Revision9 recipe-owned prior comparisons are provisional and require bounded calibration before scientific default adoption. Archived task declarations and gates retain their original identities.

Candidate outcomes, metrics and measured costs: [leaderboard](technique-inventory.md).

### Tier 1: smoke

17 required, 5 stretch.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-clockfree-audit-measurement-v1) | clockfree_audit / clockfree_parity | 24 | 300 | — |
| [t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json) | required | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-scale-mass-8x) | t3_isolation / t3_iso_scale_mass_8x | 800 | 300 | — |
| [model_ae_gan_multimodal](../../configs/forge/tasks/model_ae_gan_multimodal.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-ae-gan-multimodal) | public_api_model_toy / transfer_sustained | 1200 | 600 | — |
| [model_vae_categorical](../../configs/forge/tasks/model_vae_categorical.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; component policy; screening | [Question, results, GIFs](#experiment-api-model-vae-categorical) | public_api_model_toy / transfer_sustained | 1200 | 300 | — |
| [interp_sparse_arc](../../configs/forge/tasks/interp_sparse_arc.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-sparse-arc) | particle_interpolation / interp_sparse_arc | 900 | 300 | — |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [model_vae_hard](../../configs/forge/tasks/model_vae_hard.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; component policy; screening | [Question, results, GIFs](#experiment-api-model-vae-hard) | public_api_model_toy / transfer_sustained | 1200 | 300 | — |
| [model_ae_reconstruction](../../configs/forge/tasks/model_ae_reconstruction.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-ae-reconstruction) | public_api_model_toy / transfer_sustained | 1200 | 600 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json) | stretch: frontier stretch benchmark beyond the required suite | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-beyond-horizon-init) | t3_isolation / t3_iso_beyond_horizon_init | 800 | 300 | — |
| [cap_curved_normal_dissipation](../../configs/forge/tasks/cap_curved_normal_dissipation.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-curved-normal-dissipation) | capability_probe / cap_curved_normal_dissipation | 1000 | 300 | — |
| [cap_temporal_shock_and_cold_wakeup](../../configs/forge/tasks/cap_temporal_shock_and_cold_wakeup.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-temporal-shock-and-cold-wakeup) | capability_probe / cap_temporal_shock_and_cold_wakeup | 1000 | 300 | — |
| [cap_pure_adversarial_rotation](../../configs/forge/tasks/cap_pure_adversarial_rotation.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-pure-adversarial-rotation) | capability_probe / cap_pure_adversarial_rotation | 800 | 300 | — |
| [cap_cond_carrier_lockdown](../../configs/forge/tasks/cap_cond_carrier_lockdown.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-carrier-lockdown) | slider_coverage / cap_cond_carrier_lockdown | 1200 | 600 | — |
| [cap_cond_fiber_bipolar_det](../../configs/forge/tasks/cap_cond_fiber_bipolar_det.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-fiber-bipolar-det) | slider_coverage / cap_cond_fiber_bipolar_det | 1200 | 600 | — |
| [cap_cond_secant_and_thermal](../../configs/forge/tasks/cap_cond_secant_and_thermal.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-secant-and-thermal) | slider_coverage / cap_cond_secant_and_thermal | 1600 | 600 | — |
| [cap_3d_tensor_reshape_and_op_parity](../../configs/forge/tasks/cap_3d_tensor_reshape_and_op_parity.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-tensor-reshape-and-op-parity) | sequence_3d / cap_3d_tensor_reshape_and_op_parity | 800 | 600 | — |
| [cap_3d_small_strata_dispersion](../../configs/forge/tasks/cap_3d_small_strata_dispersion.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-small-strata-dispersion) | sequence_3d / cap_3d_small_strata_dispersion | 800 | 300 | — |
| [cap_3d_transformer_margin_saturation](../../configs/forge/tasks/cap_3d_transformer_margin_saturation.json) | required | MoGParticlePrior (sigma=0.15) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-transformer-margin-saturation) | sequence_3d / cap_3d_transformer_margin_saturation | 1200 | 900 | — |
| [cap_3d_discrete_cond_diversity](../../configs/forge/tasks/cap_3d_discrete_cond_diversity.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-discrete-cond-diversity) | sequence_3d / cap_3d_discrete_cond_diversity | 1200 | 1200 | — |

### Tier 2: quality

28 required, 19 stretch, 1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-anisotropic) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_overlap](../../configs/forge/tasks/vector_overlap.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-overlap) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_spiral](../../configs/forge/tasks/vector_spiral.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-spiral) | transfer_vector / transfer_sustained | 1600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [rotated100](../../configs/forge/tasks/rotated100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |
| [nash_overpowered_generator_ring16](../../configs/forge/tasks/nash_overpowered_generator_ring16.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-generator-ring16) | imbalance_nash / nash_overpowered_generator_ring16 | 1600 | 300 | — |
| [nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-critic-ring16) | imbalance_nash / nash_overpowered_critic_ring16 | 1600 | 300 | — |
| [fl_law2_pure_adversarial_codim1](../../configs/forge/tasks/fl_law2_pure_adversarial_codim1.json) | required | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-pure-adversarial-codim1) | four_laws / fl_law2_pure_adversarial_codim1 | 1200 | 600 | — |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [interp_img_patch_shift](../../configs/forge/tasks/interp_img_patch_shift.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-img-patch-shift) | particle_interpolation / interp_img_patch_shift | 800 | 300 | — |
| [interp_saddle_barycentric](../../configs/forge/tasks/interp_saddle_barycentric.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-saddle-barycentric) | particle_interpolation / interp_saddle_barycentric | 1000 | 300 | — |
| [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bn-dcgan-rgb32-b256-diagnostic) | bn_dcgan_guard / bn_dcgan_rgb32_b256_diagnostic | 1200 | 600 | — |
| [five_word_joint_smoke_1800s](../../configs/forge/tasks/five_word_joint_smoke_1800s.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-five-word-joint) | word_joint / word_smoke | 20001 | 1800 | — |
| [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [ddgan_bimodal_chain_v2](../../configs/forge/tasks/ddgan_bimodal_chain_v2.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-bimodal-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 5000 | 900 | [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) (gate) |
| [ae_ddgan_gaussian_chain_v2](../../configs/forge/tasks/ae_ddgan_gaussian_chain_v2.json) | required | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ae-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [fl_law1_noisy_atomic_codebook_v2](../../configs/forge/tasks/fl_law1_noisy_atomic_codebook_v2.json) | required | MoGParticlePrior (sigma=0.01) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-noisy-atomic-codebook-v2) | four_laws / fl_law1_noisy_atomic_codebook_v2 | 1600 | 600 | — |
| [fl_law41_trust_rare1pct_tanh](../../configs/forge/tasks/fl_law41_trust_rare1pct_tanh.json) | required | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law41-trust-rare1pct-tanh) | four_laws / fl_law41_trust_rare1pct_tanh | 800 | 600 | — |
| [fl_law42_swap_deep_critic_16l](../../configs/forge/tasks/fl_law42_swap_deep_critic_16l.json) | required | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law42-swap-deep-critic-16l) | four_laws / fl_law42_swap_deep_critic_16l | 800 | 600 | — |
| [fl_law44_two_scale_stationary](../../configs/forge/tasks/fl_law44_two_scale_stationary.json) | required | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law44-two-scale-stationary) | four_laws / fl_law44_two_scale_stationary | 800 | 600 | — |
| [fl_law5a_masked_obs_recovery](../../configs/forge/tasks/fl_law5a_masked_obs_recovery.json) | required | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5a-masked-obs-recovery) | law5_probe / fl_law5a_masked_obs_recovery | 1200 | 300 | — |
| [fl_law5b_intrinsic_subspace_d64](../../configs/forge/tasks/fl_law5b_intrinsic_subspace_d64.json) | required | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5b-intrinsic-subspace-d64) | law5_probe / fl_law5b_intrinsic_subspace_d64 | 1000 | 300 | — |
| [ae_ddgan_bimodal_chain_v2](../../configs/forge/tasks/ae_ddgan_bimodal_chain_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ae-ddgan-bimodal-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 5000 | 900 | [ae_ddgan_gaussian_chain_v2](../../configs/forge/tasks/ae_ddgan_gaussian_chain_v2.json) (gate) |
| [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-highd-rank-d32-v2) | four_laws / fl_law1_highd_rank_d32_v2 | 1400 | 900 | — |
| [fl_law42_deep_resbn_and_conv1x1_v2](../../configs/forge/tasks/fl_law42_deep_resbn_and_conv1x1_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law42-deep-resbn-and-conv1x1-v2) | four_laws / fl_law42_deep_resbn_and_conv1x1_v2 | 500 | 600 | — |
| [precision_gaussian_mxfp8](../../configs/forge/tasks/precision_gaussian_mxfp8.json) | [stretch: frontier stretch benchmark beyond the required suite](precision-stretch/README.md#precision-stretch) | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json) | [stretch: frontier stretch benchmark beyond the required suite](precision-stretch/README.md#precision-stretch) | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [fl_law2_deriv_smooth_vit](../../configs/forge/tasks/fl_law2_deriv_smooth_vit.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-deriv-smooth-vit) | aligned_laws / fl_law2_deriv_smooth_vit | 600 | 900 | — |
| [fl_law4_cond_swap_deep_critic_v2](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law4-cond-swap-deep-critic-v2) | aligned_laws / fl_law4_cond_swap_deep_critic_v2 | 800 | 600 | — |
| [fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law5-energy-action-frontier) | aligned_laws / fl_law5_energy_action_frontier | 1000 | 900 | — |
| [cap_finite_sample_critic_memorization](../../configs/forge/tasks/cap_finite_sample_critic_memorization.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-finite-sample-critic-memorization) | finite_sample_memorization / cap_finite_sample_critic_memorization | 1600 | 900 | — |
| [global_minima_algebraic_net](../../configs/forge/tasks/global_minima_algebraic_net.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-global-minima-algebraic-net) | global_minima / global_minima_algebraic_net | 3000 | 300 | — |
| [global_minima_lp_polytope](../../configs/forge/tasks/global_minima_lp_polytope.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-global-minima-lp-polytope) | global_minima / global_minima_lp_polytope | 3000 | 300 | — |
| [precision_gaussian_fp32](../../configs/forge/tasks/precision_gaussian_fp32.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-precision-gaussian) | transfer_vector / transfer_sustained | 1000 | 300 | — |
| [grid25_convergence_efficiency](../../configs/forge/tasks/grid25_convergence_efficiency.json) | [stretch: frontier stretch benchmark beyond the required suite](../convergence-efficiency-2026-12-05.md#grid25-stretch-targets) | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid25-energy-to-quality) | grid25_energy_to_quality / grid25_energy_to_quality | 1000 | 240 | — |
| [cap_highd_cond_fiber_bank](../../configs/forge/tasks/cap_highd_cond_fiber_bank.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-highd-cond-fiber-bank) | slider_coverage / cap_highd_cond_fiber_bank | 1600 | 600 | — |
| [cap_cond_finite_sample_memorization](../../configs/forge/tasks/cap_cond_finite_sample_memorization.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-finite-sample-memorization) | slider_coverage / cap_cond_finite_sample_memorization | 1600 | 1800 | — |
| [cap_small_batch_critic_generalization](../../configs/forge/tasks/cap_small_batch_critic_generalization.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-small-batch-critic-generalization) | slider_coverage / cap_small_batch_critic_generalization | 3200 | 1800 | — |
| [cap_3d_sparse_critic_revival](../../configs/forge/tasks/cap_3d_sparse_critic_revival.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.2) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-sparse-critic-revival) | sequence_3d / cap_3d_sparse_critic_revival | 1400 | 600 | — |
| [cap_3d_discrete_thermal_settling](../../configs/forge/tasks/cap_3d_discrete_thermal_settling.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.4) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-discrete-thermal-settling) | sequence_3d / cap_3d_discrete_thermal_settling | 1200 | 600 | — |
| [cap_3d_seq_probe_efficiency](../../configs/forge/tasks/cap_3d_seq_probe_efficiency.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-seq-probe-efficiency) | sequence_3d / cap_3d_seq_probe_efficiency | 800 | 900 | — |
| [cap_3d_mixed_cond_stratum_scaling](../../configs/forge/tasks/cap_3d_mixed_cond_stratum_scaling.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-mixed-cond-stratum-scaling) | sequence_3d / cap_3d_mixed_cond_stratum_scaling | 280 | 900 | — |

### Tier 3: endurance

3 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mode-hold) | ring_endurance / ring_extension | up to 7500 total; 300 extension | 3600 | group: ring_extension_v2 (uninterrupted) |
| [five_word_joint_hold_v2](../../configs/forge/tasks/five_word_joint_hold_v2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-five-word-joint) | word_joint / word_hold_v2 | 4000 | 600 | [five_word_joint_smoke_1800s](../../configs/forge/tasks/five_word_joint_smoke_1800s.json) (checkpoint) |
| [grid100_14k](../../configs/forge/tasks/grid100_14k.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100_continuation / native_accuracy | 14000 total; 7000 additional | 7200 | [grid100](../../configs/forge/tasks/grid100.json) (checkpoint); [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) (gate) |

### Tier 4: stress_and_formulations

14 stretch. Nothing here is counted in required qualification; this tier's status is STRETCH and never blocks view-level PASS or later tiers.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [fl_law3_highd_orphan_d32_v2](../../configs/forge/tasks/fl_law3_highd_orphan_d32_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-highd-orphan-d32-v2) | four_laws / fl_law3_highd_orphan_d32_v2 | 1200 | 600 | — |
| [nash_unequal_width_hostile_imbalance](../../configs/forge/tasks/nash_unequal_width_hostile_imbalance.json) | [stretch: frontier stretch benchmark beyond the required suite](studies/t4-imbalance-nash.md#nash_unequal_width_hostile_imbalance) | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-unequal-width-hostile-imbalance) | imbalance_nash / nash_unequal_width_hostile_imbalance | 1100 | 300 | — |
| [bytegan_bigan_dictionary](../../configs/forge/tasks/bytegan_bigan_dictionary.json) | [stretch: frontier stretch benchmark beyond the required suite](bytegan-stretch/README.md#bytegan_bigan_dictionary) | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-bigan-dictionary) | bytegan_bigan / bytegan_bigan_dictionary | 6000 | 900 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [grid100_res16_tanh](../../configs/forge/tasks/grid100_res16_tanh.json) | [stretch: frontier stretch benchmark beyond the required suite](test-dispositions-20261015/README.md#unresolved) | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [fl_law2_groupnorm_and_vit_sprites_v2](../../configs/forge/tasks/fl_law2_groupnorm_and_vit_sprites_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-groupnorm-and-vit-sprites-v2) | four_laws / fl_law2_groupnorm_and_vit_sprites_v2 | 1600 | 1500 | — |
| [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-aniso-unequal-modes) | four_laws / fl_law1_aniso_unequal_modes | 1500 | 600 | — |
| [grid100_res16_scaled_tanh_v2](../../configs/forge/tasks/grid100_res16_scaled_tanh_v2.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [img_bars4_residual16_v2](../../configs/forge/tasks/img_bars4_residual16_v2.json) | stretch: frontier stretch benchmark beyond the required suite | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [cgan_overlapping_classes](../../configs/forge/tasks/cgan_overlapping_classes.json) | [stretch: frontier stretch benchmark beyond the required suite](test-dispositions-20261015/README.md#unresolved) | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cgan-overlapping-classes) | cgan_overlap / cgan_overlapping_classes | 3000 | 600 | — |
| [model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-misgan-four-mode) | public_api_model_toy / transfer_sustained | 1200 | 1800 | — |
| [ring16_bigan_continuous](../../configs/forge/tasks/ring16_bigan_continuous.json) | [stretch: frontier stretch benchmark beyond the required suite](test-dispositions-20261015/README.md#unresolved) | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-bigan-continuous) | bigan_continuous / ring16_bigan_continuous | 4000 | 600 | — |
| [slider_adapter_combined_stretch](../../configs/forge/tasks/slider_adapter_combined_stretch.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-slider-adapter-combined-stretch) | slider_coverage / slider_adapter_combined_stretch | 1600 | 900 | — |
| [seq3d_bytegan_transformer_stretch](../../configs/forge/tasks/seq3d_bytegan_transformer_stretch.json) | stretch: frontier stretch benchmark beyond the required suite | MoGParticlePrior (sigma=0.15) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-seq3d-bytegan-transformer-stretch) | sequence_3d / seq3d_bytegan_transformer_stretch | 1600 | 900 | — |

## encoder_posterior_odds

Declaration: [encoder_posterior_odds](../../configs/forge/views/encoder_posterior_odds.json); revision 1; goal: `encoder_posterior_odds`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cap_encoder_posterior_odds](../../configs/forge/tasks/cap_encoder_posterior_odds.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; component policy; screening | [Question, results, GIFs](#experiment-api-model-vae-categorical) | public_api_model_toy / encoder_posterior_odds | 1200 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## formulation_comparison

Declaration: [formulation_comparison](../../configs/forge/views/formulation_comparison.json); revision 4; goal: `host_profile_transfer`.

Declared calibration status: **provisional**.

Host-profile transfer and full current-cohort positive/negative reference calibration remain required; no archived pass is imported.

Candidate outcomes, metrics and measured costs: [leaderboard](leaderboards/formulation_comparison.md).

### Tier 1: smoke

4 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |

### Tier 2: quality

11 required, 1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-anisotropic) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_overlap](../../configs/forge/tasks/vector_overlap.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-overlap) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_spiral](../../configs/forge/tasks/vector_spiral.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-spiral) | transfer_vector / transfer_sustained | 1600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [rotated100](../../configs/forge/tasks/rotated100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |
| [img_bars4_residual16_v2](../../configs/forge/tasks/img_bars4_residual16_v2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |

### Tier 3: endurance

1 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mode-hold) | ring_endurance / ring_extension | up to 7500 total; 300 extension | 3600 | group: ring_extension_v2 (uninterrupted) |

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## four-laws-adherence-v2

Declaration: [four-laws-adherence-v2](../../configs/forge/views/four-laws-adherence-v2.json); revision 2; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Four Laws Adherence v2 diagnostic suite combines 17 stationary Forge anchors (upgrading ae_ddgan_gaussian_chain_v2, grid100_mlp16_10k, ring_extension_v2, and stationary t3_iso_beyond_horizon_init, plus 2 prerequisite smoke dependencies) with 10 clean stationary public-API dynamical falsification probes targeting Laws 1-4 (replacing mid-run fl_law44_scale_shock with stationary two-scale fl_law44_two_scale_stationary). Supplies research diagnostic telemetry only; preserves four-laws-adherence-v1 and all historical v1 receipts untouched.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

29 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |
| [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-hypercube8) | bytegan / bytegan_hypercube8 | 4000 | 600 | — |
| [bytegan_bigan_dictionary](../../configs/forge/tasks/bytegan_bigan_dictionary.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-bytegan-bigan-dictionary) | bytegan_bigan / bytegan_bigan_dictionary | 6000 | 900 | — |
| [interp_sparse_arc](../../configs/forge/tasks/interp_sparse_arc.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-sparse-arc) | particle_interpolation / interp_sparse_arc | 900 | 300 | — |
| [interp_saddle_barycentric](../../configs/forge/tasks/interp_saddle_barycentric.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-saddle-barycentric) | particle_interpolation / interp_saddle_barycentric | 1000 | 300 | — |
| [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-aniso-unequal-modes) | four_laws / fl_law1_aniso_unequal_modes | 1500 | 600 | — |
| [fl_law1_noisy_atomic_codebook_v2](../../configs/forge/tasks/fl_law1_noisy_atomic_codebook_v2.json) | diagnostic | MoGParticlePrior (sigma=0.01) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-noisy-atomic-codebook-v2) | four_laws / fl_law1_noisy_atomic_codebook_v2 | 1600 | 600 | — |
| [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law1-highd-rank-d32-v2) | four_laws / fl_law1_highd_rank_d32_v2 | 1400 | 900 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-critic-ring16) | imbalance_nash / nash_overpowered_critic_ring16 | 1600 | 300 | — |
| [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; — | [Question, results, GIFs](#experiment-dcgan-performance-r256) | dcgan_performance_v1 / image_training_performance | 13 | 300 | — |
| [fl_law2_pure_adversarial_codim1](../../configs/forge/tasks/fl_law2_pure_adversarial_codim1.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-pure-adversarial-codim1) | four_laws / fl_law2_pure_adversarial_codim1 | 1200 | 600 | — |
| [fl_law2_groupnorm_and_vit_sprites_v2](../../configs/forge/tasks/fl_law2_groupnorm_and_vit_sprites_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law2-groupnorm-and-vit-sprites-v2) | four_laws / fl_law2_groupnorm_and_vit_sprites_v2 | 1600 | 1500 | — |
| [t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-scale-mass-8x) | t3_isolation / t3_iso_scale_mass_8x | 800 | 300 | — |
| [t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-beyond-horizon-init) | t3_isolation / t3_iso_beyond_horizon_init | 800 | 300 | — |
| [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mode-hold) | ring_endurance / ring_extension | up to 7500 total; 300 extension | 3600 | group: ring_extension_v2 (uninterrupted) |
| [ae_ddgan_gaussian_chain_v2](../../configs/forge/tasks/ae_ddgan_gaussian_chain_v2.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ae-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [fl_law3_highd_orphan_d32_v2](../../configs/forge/tasks/fl_law3_highd_orphan_d32_v2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law3-highd-orphan-d32-v2) | four_laws / fl_law3_highd_orphan_d32_v2 | 1200 | 600 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [grid100_res16_tanh](../../configs/forge/tasks/grid100_res16_tanh.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-clockfree-audit-measurement-v1) | clockfree_audit / clockfree_parity | 24 | 300 | — |
| [fl_law41_trust_rare1pct_tanh](../../configs/forge/tasks/fl_law41_trust_rare1pct_tanh.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law41-trust-rare1pct-tanh) | four_laws / fl_law41_trust_rare1pct_tanh | 800 | 600 | — |
| [fl_law42_swap_deep_critic_16l](../../configs/forge/tasks/fl_law42_swap_deep_critic_16l.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law42-swap-deep-critic-16l) | four_laws / fl_law42_swap_deep_critic_16l | 800 | 600 | — |
| [fl_law42_deep_resbn_and_conv1x1_v2](../../configs/forge/tasks/fl_law42_deep_resbn_and_conv1x1_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law42-deep-resbn-and-conv1x1-v2) | four_laws / fl_law42_deep_resbn_and_conv1x1_v2 | 500 | 600 | — |
| [fl_law44_two_scale_stationary](../../configs/forge/tasks/fl_law44_two_scale_stationary.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-fl-law44-two-scale-stationary) | four_laws / fl_law44_two_scale_stationary | 800 | 600 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## functional_trust_diagnostic

Declaration: [functional_trust_diagnostic](../../configs/forge/views/functional_trust_diagnostic.json); revision 1; goal: `functional_trust_diagnostic`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [functional_trust_trajectory](../../configs/forge/tasks/functional_trust_trajectory.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-functional-trust-trajectory) | functional_trust_trajectory / functional_trust_trajectory | 10 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## global_minima_stretch

Declaration: [global_minima_stretch](../../configs/forge/views/global_minima_stretch.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Two global-minima stretch toys do not establish whole-suite screen calibration or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

2 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [global_minima_algebraic_net](../../configs/forge/tasks/global_minima_algebraic_net.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-global-minima-algebraic-net) | global_minima / global_minima_algebraic_net | 3000 | 300 | — |
| [global_minima_lp_polytope](../../configs/forge/tasks/global_minima_lp_polytope.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-global-minima-lp-polytope) | global_minima / global_minima_lp_polytope | 3000 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## grid25_energy_diagnostic

Declaration: [grid25_energy_diagnostic](../../configs/forge/views/grid25_energy_diagnostic.json); revision 1; goal: `grid25_energy_diagnostic`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [grid25_energy_to_quality](../../configs/forge/tasks/grid25_energy_to_quality.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid25-energy-to-quality) | grid25_energy_to_quality / grid25_energy_to_quality | 1000 | 240 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## host_profile_transfer

Declaration: [host_profile_transfer](../../configs/forge/views/host_profile_transfer.json); revision 7; goal: `host_profile_transfer`.

Declared calibration status: **provisional**.

Host-profile transfer and full current-cohort positive/negative reference calibration remain required; no archived pass is imported.

Candidate outcomes, metrics and measured costs: [leaderboard](leaderboards/host_profile_transfer.md).

### Tier 1: smoke

4 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |

### Tier 2: quality

11 required, 1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-anisotropic) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_overlap](../../configs/forge/tasks/vector_overlap.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-overlap) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_spiral](../../configs/forge/tasks/vector_spiral.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-spiral) | transfer_vector / transfer_sustained | 1600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [rotated100](../../configs/forge/tasks/rotated100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |
| [img_bars4_residual16_v2](../../configs/forge/tasks/img_bars4_residual16_v2.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |

### Tier 3: endurance

1 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mode-hold) | ring_endurance / ring_extension | up to 7500 total; 300 extension | 3600 | group: ring_extension_v2 (uninterrupted) |

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## matched_codebook_noise_diagnostic

Declaration: [matched_codebook_noise_diagnostic](../../configs/forge/views/matched_codebook_noise_diagnostic.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Two matched observation-noise endpoints supply diagnostic evidence for this geometry, recipe and budget.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [matched_hex_codebook_noise](../../configs/forge/tasks/matched_hex_codebook_noise.json) | diagnostic | MoGParticlePrior (sigma=0.01) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-matched-hex-codebook-noise) | matched_codebook / matched_hex_codebook_noise | 1600 | 1200 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## misgan-bispf-research-v1

Declaration: [misgan-bispf-research-v1](../../configs/forge/views/misgan-bispf-research-v1.json); revision 2; goal: `misgan_recovery_and_imputation`.

Declared calibration status: **provisional**.

Scoped research diagnostic; no ordinary qualification or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-model-misgan-four-mode) | public_api_model_toy / transfer_sustained | 1200 | 1800 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## mixed_derivative_fidelity

Declaration: [mixed_derivative_fidelity](../../configs/forge/views/mixed_derivative_fidelity.json); revision 1; goal: `mixed_derivative_fidelity`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [mixed_derivative_r1r2](../../configs/forge/tasks/mixed_derivative_r1r2.json) | diagnostic | MoGParticlePrior (sigma=0.05) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-mixed-derivative-r1r2) | mixed_derivative / mixed_derivative_r1r2 | 32 | 180 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## operator_realization_diagnostic

Declaration: [operator_realization_diagnostic](../../configs/forge/views/operator_realization_diagnostic.json); revision 1; goal: `operator_realization_diagnostic`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [operator_parity_residual_rmsnorm_v1](../../configs/forge/tasks/operator_parity_residual_rmsnorm_v1.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-operator-parity-residual-rmsnorm-v1) | operator_parity / operator_parity_residual_rmsnorm_v1 | 8 | 120 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## paired_arc_diagnostic

Declaration: [paired_arc_diagnostic](../../configs/forge/views/paired_arc_diagnostic.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

The paired arc study measures one geometry and budget; adoption requires independent references and calibration.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [interp_paired_arc](../../configs/forge/tasks/interp_paired_arc.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-paired-arc) | paired_arc / interp_paired_arc | 900 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## paired_scale_critic

Declaration: [paired_scale_critic](../../configs/forge/views/paired_scale_critic.json); revision 1; goal: `paired_scale_critic`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cap_paired_scale_critic](../../configs/forge/tasks/cap_paired_scale_critic.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-paired-scale-critic) | paired_scale_critic / cap_paired_scale_critic | 96 | 120 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## pareto_conflict

Declaration: [pareto_conflict](../../configs/forge/views/pareto_conflict.json); revision 1; goal: `pareto_conflict`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cap_pareto_conflict](../../configs/forge/tasks/cap_pareto_conflict.json) | diagnostic | MoGParticlePrior (sigma=0.025; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-pareto-conflict) | cap_pareto_conflict / cap_pareto_conflict | 8 | 60 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## particle_interpolation_stretch

Declaration: [particle_interpolation_stretch](../../configs/forge/views/particle_interpolation_stretch.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Three zero-sigma particle interpolation stretch toys do not establish whole-suite screen calibration or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

3 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [interp_sparse_arc](../../configs/forge/tasks/interp_sparse_arc.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-sparse-arc) | particle_interpolation / interp_sparse_arc | 900 | 300 | — |
| [interp_img_patch_shift](../../configs/forge/tasks/interp_img_patch_shift.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-img-patch-shift) | particle_interpolation / interp_img_patch_shift | 800 | 300 | — |
| [interp_saddle_barycentric](../../configs/forge/tasks/interp_saddle_barycentric.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-interp-saddle-barycentric) | particle_interpolation / interp_saddle_barycentric | 1000 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## quality_coverage

Declaration: [quality_coverage](../../configs/forge/views/quality_coverage.json); revision 5; goal: `quality_coverage`.

Declared calibration status: **provisional**.

Phase D historical calibration remains required

Candidate outcomes, metrics and measured costs: [leaderboard](leaderboards/quality_coverage.md).

### Tier 1: smoke

4 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [img_stripes2](../../configs/forge/tasks/img_stripes2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-stripes2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | required | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |

### Tier 2: quality

11 required.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-anisotropic) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_overlap](../../configs/forge/tasks/vector_overlap.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-overlap) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_spiral](../../configs/forge/tasks/vector_spiral.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-spiral) | transfer_vector / transfer_sustained | 1600 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_intensity2](../../configs/forge/tasks/img_intensity2.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-intensity2) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [img_blobs4](../../configs/forge/tasks/img_blobs4.json) | required | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-blobs4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [rotated100](../../configs/forge/tasks/rotated100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated100) | native100 / native_accuracy | 7000 | 3600 | — |
| [staggered100](../../configs/forge/tasks/staggered100.json) | required | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-staggered100) | native100 / native_accuracy | 7000 | 3600 | — |

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## r4-occam-ablation-v1

Declaration: [r4-occam-ablation-v1](../../configs/forge/views/r4-occam-ablation-v1.json); revision 2; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Fourteen surgical probes plus two prerequisite smoke tasks form a bounded single-factor knockout diagnostic view isolating irreducible Laws 1-4 mechanisms vs redundant epicycles; supplies no ordinary qualification or default-adoption credit.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

14 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-gaussian1d-acquisition) | transfer_vector / transfer_sustained | 1000 | 180 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-ring16-acquisition) | transfer_vector / transfer_sustained | 1600 | 600 | — |
| [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-width) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-vector-unequal-mass) | transfer_vector / transfer_sustained | 1200 | 1800 | — |
| [img_bars4](../../configs/forge/tasks/img_bars4.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-img-bars4) | transfer_image / transfer_sustained | 600 | 1800 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-api-model-ddgan-gaussian-chain-v2) | public_api_model_toy_v2 / transfer_sustained | 2500 | 600 | — |
| [five_word_joint_smoke_1800s](../../configs/forge/tasks/five_word_joint_smoke_1800s.json) | diagnostic | ParticlePrior (sigma=0) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-five-word-joint) | word_joint / word_smoke | 20001 | 1800 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-critic-ring16) | imbalance_nash / nash_overpowered_critic_ring16 | 1600 | 300 | — |
| [nash_overpowered_generator_ring16](../../configs/forge/tasks/nash_overpowered_generator_ring16.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-generator-ring16) | imbalance_nash / nash_overpowered_generator_ring16 | 1600 | 300 | — |
| [t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-scale-mass-8x) | t3_isolation / t3_iso_scale_mass_8x | 800 | 300 | — |
| [t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-beyond-horizon-init) | t3_isolation / t3_iso_beyond_horizon_init | 800 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## rotated_critic_diagnostic

Declaration: [rotated_critic_diagnostic](../../configs/forge/views/rotated_critic_diagnostic.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

The experiment addresses one intervention, layer and training budget. Independent calibration and transfer are open.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

1 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [rotated_critic_mode_recovery](../../configs/forge/tasks/rotated_critic_mode_recovery.json) | diagnostic | MoGParticlePrior (sigma=0.08) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-rotated-critic-mode-recovery) | rotated_critic / rotated_critic_mode_recovery | 800 | 600 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## sequence_3d_coverage_rev28

Declaration: [sequence_3d_coverage_rev28](../../configs/forge/views/sequence_3d_coverage_rev28.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Focused 9-task 3D-sequence diagnostic view does not replace whole-suite discriminator_stability qualification.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

9 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cap_3d_tensor_reshape_and_op_parity](../../configs/forge/tasks/cap_3d_tensor_reshape_and_op_parity.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-tensor-reshape-and-op-parity) | sequence_3d / cap_3d_tensor_reshape_and_op_parity | 800 | 600 | — |
| [cap_3d_discrete_cond_diversity](../../configs/forge/tasks/cap_3d_discrete_cond_diversity.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-discrete-cond-diversity) | sequence_3d / cap_3d_discrete_cond_diversity | 1200 | 1200 | — |
| [cap_3d_transformer_margin_saturation](../../configs/forge/tasks/cap_3d_transformer_margin_saturation.json) | diagnostic | MoGParticlePrior (sigma=0.15) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-transformer-margin-saturation) | sequence_3d / cap_3d_transformer_margin_saturation | 1200 | 900 | — |
| [cap_3d_sparse_critic_revival](../../configs/forge/tasks/cap_3d_sparse_critic_revival.json) | diagnostic | MoGParticlePrior (sigma=0.2) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-sparse-critic-revival) | sequence_3d / cap_3d_sparse_critic_revival | 1400 | 600 | — |
| [cap_3d_discrete_thermal_settling](../../configs/forge/tasks/cap_3d_discrete_thermal_settling.json) | diagnostic | MoGParticlePrior (sigma=0.4) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-discrete-thermal-settling) | sequence_3d / cap_3d_discrete_thermal_settling | 1200 | 600 | — |
| [cap_3d_seq_probe_efficiency](../../configs/forge/tasks/cap_3d_seq_probe_efficiency.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-seq-probe-efficiency) | sequence_3d / cap_3d_seq_probe_efficiency | 800 | 900 | — |
| [cap_3d_small_strata_dispersion](../../configs/forge/tasks/cap_3d_small_strata_dispersion.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-small-strata-dispersion) | sequence_3d / cap_3d_small_strata_dispersion | 800 | 300 | — |
| [cap_3d_mixed_cond_stratum_scaling](../../configs/forge/tasks/cap_3d_mixed_cond_stratum_scaling.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-3d-mixed-cond-stratum-scaling) | sequence_3d / cap_3d_mixed_cond_stratum_scaling | 280 | 900 | — |
| [seq3d_bytegan_transformer_stretch](../../configs/forge/tasks/seq3d_bytegan_transformer_stretch.json) | diagnostic | MoGParticlePrior (sigma=0.15) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-seq3d-bytegan-transformer-stretch) | sequence_3d / seq3d_bytegan_transformer_stretch | 1600 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## slider_coverage_rev27

Declaration: [slider_coverage_rev27](../../configs/forge/views/slider_coverage_rev27.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Focused 7-task slider-coverage diagnostic view does not replace whole-suite discriminator_stability qualification.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

7 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [cap_cond_carrier_lockdown](../../configs/forge/tasks/cap_cond_carrier_lockdown.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-carrier-lockdown) | slider_coverage / cap_cond_carrier_lockdown | 1200 | 600 | — |
| [cap_cond_fiber_bipolar_det](../../configs/forge/tasks/cap_cond_fiber_bipolar_det.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-fiber-bipolar-det) | slider_coverage / cap_cond_fiber_bipolar_det | 1200 | 600 | — |
| [cap_cond_secant_and_thermal](../../configs/forge/tasks/cap_cond_secant_and_thermal.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-secant-and-thermal) | slider_coverage / cap_cond_secant_and_thermal | 1600 | 600 | — |
| [cap_highd_cond_fiber_bank](../../configs/forge/tasks/cap_highd_cond_fiber_bank.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-highd-cond-fiber-bank) | slider_coverage / cap_highd_cond_fiber_bank | 1600 | 600 | — |
| [cap_cond_finite_sample_memorization](../../configs/forge/tasks/cap_cond_finite_sample_memorization.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-cond-finite-sample-memorization) | slider_coverage / cap_cond_finite_sample_memorization | 1600 | 1800 | — |
| [cap_small_batch_critic_generalization](../../configs/forge/tasks/cap_small_batch_critic_generalization.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-cap-small-batch-critic-generalization) | slider_coverage / cap_small_batch_critic_generalization | 3200 | 1800 | — |
| [slider_adapter_combined_stretch](../../configs/forge/tasks/slider_adapter_combined_stretch.json) | diagnostic | MoGParticlePrior (sigma=0.25) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-slider-adapter-combined-stretch) | slider_coverage / slider_adapter_combined_stretch | 1600 | 900 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## t3_causal_isolation_stretch

Declaration: [t3_causal_isolation_stretch](../../configs/forge/views/t3_causal_isolation_stretch.json); revision 2; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Two Theory-1-free, Theory-2-verified causal isolation stretch probes do not establish whole-suite screen calibration or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

2 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-scale-mass-8x) | t3_isolation / t3_iso_scale_mass_8x | 800 | 300 | — |
| [t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json) | diagnostic | ParticlePrior (sigma=0; not sampled) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-t3-iso-beyond-horizon-init) | t3_isolation / t3_iso_beyond_horizon_init | 800 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## t4-strange-architectures-v1

Declaration: [t4-strange-architectures-v1](../../configs/forge/views/t4-strange-architectures-v1.json); revision 2; goal: `discriminator_stability`.

Declared calibration status: **undeclared**.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

6 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-clockfree-audit-measurement-v1) | clockfree_audit / clockfree_parity | 24 | 300 | — |
| [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-zero-tanh-smoke) | transfer_vector / zero_tanh_smoke | 1000 | 120 | — |
| [grid100](../../configs/forge/tasks/grid100.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | — |
| [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 10000 | 5400 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [grid100_res16_tanh](../../configs/forge/tasks/grid100_res16_tanh.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |
| [grid100_res16_scaled_tanh_v2](../../configs/forge/tasks/grid100_res16_scaled_tanh_v2.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-grid100) | native100 / native_accuracy | 7000 | 3600 | [grid100](../../configs/forge/tasks/grid100.json) (gate) |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## t4_imbalance_nash_stretch

Declaration: [t4_imbalance_nash_stretch](../../configs/forge/views/t4_imbalance_nash_stretch.json); revision 1; goal: `discriminator_stability`.

Declared calibration status: **provisional**.

Three severe G/D capacity-imbalance and hostile non-complementary initialization stretch tasks do not establish whole-suite screen calibration or default adoption.

Declared evidence scope: `research_diagnostic`.

No published solution leaderboard for this view yet; task registration and related API media confer no candidate qualification.

### Tier 1: smoke

3 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-critic-ring16) | imbalance_nash / nash_overpowered_critic_ring16 | 1600 | 300 | — |
| [nash_overpowered_generator_ring16](../../configs/forge/tasks/nash_overpowered_generator_ring16.json) | diagnostic | MoGParticlePrior (sigma=0.1) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-overpowered-generator-ring16) | imbalance_nash / nash_overpowered_generator_ring16 | 1600 | 300 | — |
| [nash_unequal_width_hostile_imbalance](../../configs/forge/tasks/nash_unequal_width_hostile_imbalance.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; screening | [Question, results, GIFs](#experiment-nash-unequal-width-hostile-imbalance) | imbalance_nash / nash_unequal_width_hostile_imbalance | 1100 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## vaegan_coverage

Declaration: [vaegan_coverage](../../configs/forge/views/vaegan_coverage.json); revision 1; goal: `vaegan_coverage`.

Declared calibration status: **provisional**.

Two toy gates do not establish screen calibration or whole-suite adoption.

Declared evidence scope: `research_diagnostic`.

Candidate outcomes, metrics and measured costs: [leaderboard](leaderboards/vaegan_coverage.md).

### Tier 1: smoke

2 diagnostic.

| Task | Importance | Prior code path | Initialization / protocol | Experiment guide | Adapter / gate | Declared steps | Timeout (s) | Dependencies / shared execution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [model_vae_hard](../../configs/forge/tasks/model_vae_hard.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; component policy; screening | [Question, results, GIFs](#experiment-api-model-vae-hard) | public_api_model_toy / transfer_sustained | 1200 | 300 | — |
| [model_vae_categorical](../../configs/forge/tasks/model_vae_categorical.json) | diagnostic | MoGParticlePrior (sigma=0.025) | deterministic_orthogonal; component policy; screening | [Question, results, GIFs](#experiment-api-model-vae-categorical) | public_api_model_toy / transfer_sustained | 1200 | 300 | — |

### Tier 2: quality

0 tasks.

No tasks assigned.

### Tier 3: endurance

0 tasks.

No tasks assigned.

### Tier 4: stress_and_formulations

0 tasks.

No tasks assigned.

## Tasks unassigned to any view

These catalog tasks have no tier placement. Add an assignment to a view to include them in its policy.

None.

## Experiment guides

Task variants share a guide when their declarations name the same host or problem. This grouping is for navigation; it does not assert matching scientific contracts. Public-API variants join only through their explicit retained question IDs.

### Experiment: api-model-ae-ddgan-bimodal-chain-v2

Clean oracle-free v2 AE-DDGAN bimodal chain: reconstruct held-out inputs through a learned particle AE and four public DDGAN reverse steps with calibrated terminal_observations=1, 900s timeout, and zero host-owned whitening, target-mean cluster tethering, codes_det prior tethering, or div_loss.

Explanation, interpretation and reproduction: [experiment readout](../axiom/axiom-v4-failure-analysis.md).

Forge declarations: [ae_ddgan_bimodal_chain_v2](../../configs/forge/tasks/ae_ddgan_bimodal_chain_v2.json).

Declared Forge numerical gates and sampling:

[ae_ddgan_bimodal_chain_v2](../../configs/forge/tasks/ae_ddgan_bimodal_chain_v2.json)

| Metric | Required bound |
| --- | --- |
| final_projection_cdf | <= 0.32 |
| final_normalized_mean | <= 0.25 |
| final_covariance_eigen_min | >= 0.3 |
| final_covariance_eigen_max | <= 2.6 |
| t1_q0_projection_cdf | <= 0.75 |
| t1_q0_normalized_mean | <= 1.5 |
| t1_q0_covariance_eigen_min | >= 0.4 |
| t1_q0_covariance_eigen_max | <= 4.5 |
| t1_q1_projection_cdf | <= 0.75 |
| t1_q1_normalized_mean | <= 1.5 |
| t1_q1_covariance_eigen_min | >= 0.4 |
| t1_q1_covariance_eigen_max | <= 4.5 |
| t2_q0_projection_cdf | <= 0.28 |
| t2_q0_normalized_mean | <= 0.7 |
| t2_q0_covariance_eigen_min | >= 0.6 |
| t2_q0_covariance_eigen_max | <= 1.4 |
| t2_q1_projection_cdf | <= 0.28 |
| t2_q1_normalized_mean | <= 0.7 |
| t2_q1_covariance_eigen_min | >= 0.6 |
| t2_q1_covariance_eigen_max | <= 1.4 |
| t3_q0_projection_cdf | <= 0.22 |
| t3_q0_normalized_mean | <= 0.5 |
| t3_q0_covariance_eigen_min | >= 0.65 |
| t3_q0_covariance_eigen_max | <= 1.4 |
| t3_q1_projection_cdf | <= 0.22 |
| t3_q1_normalized_mean | <= 0.5 |
| t3_q1_covariance_eigen_min | >= 0.65 |
| t3_q1_covariance_eigen_max | <= 1.4 |
| t4_q0_projection_cdf | <= 0.12 |
| t4_q0_normalized_mean | <= 0.25 |
| t4_q0_covariance_eigen_min | >= 0.65 |
| t4_q0_covariance_eigen_max | <= 1.4 |
| t4_q1_projection_cdf | <= 0.12 |
| t4_q1_normalized_mean | <= 0.25 |
| t4_q1_covariance_eigen_min | >= 0.65 |
| t4_q1_covariance_eigen_max | <= 1.4 |
| panel_count | == 8 |
| samples_per_panel | >= 2048 |
| final_hq | >= 0.9 |
| final_mode_mass_tv | <= 0.1 |
| final_local_mean_sigma | <= 1.5 |
| final_local_covariance_min | >= 0.3 |
| final_local_covariance_max | <= 2.05 |
| paired_nmse | <= 0.1 |
| paired_worst_axis_nrmse | <= 0.25 |
| paired_shuffled_gain | >= 3 |
| paired_reverse_steps | == 4 |

At least 1 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, encoder, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ae-ddgan-bimodal-chain](../toy_audit/api_contract/model_modes/media/api-model-ae-ddgan-bimodal-chain.gif) | Reconstruct held-out inputs through a learned particle AE and four public DDGAN reverse steps while preserving independent generation and conditional-transition quality Scope: New scoped public ae_ddgan composition: same analytic target, schedule, G/D architecture and prior as the DDGAN task, plus a learned 2x32 encoder. Clean paired reconstruction and independent-prior generation are separate cohorts. Historical denoising results retain their identities. | MoGParticlePrior (sigma_rel=0) | SOFTWARE_PREFIX_ONLY / BLOCKED; 3/5000 updates; model_ae_ddgan_gaussian_chain, model_ddgan_gaussian_chain, model_vae_hard | bispf / cpu / ba35fb2b55bb | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: api-model-ae-ddgan-gaussian-chain-v2

Clean oracle-free v2 AE-DDGAN Gaussian chain: reconstruct held-out inputs through a learned particle AE and four public DDGAN reverse steps with calibrated terminal_observations=1, 600s timeout, and zero host-owned whitening, target-mean cluster tethering, codes_det prior tethering, or div_loss.

Explanation, interpretation and reproduction: [experiment readout](../axiom/axiom-v4-failure-analysis.md).

Forge declarations: [ae_ddgan_gaussian_chain_v2](../../configs/forge/tasks/ae_ddgan_gaussian_chain_v2.json).

Declared Forge numerical gates and sampling:

[ae_ddgan_gaussian_chain_v2](../../configs/forge/tasks/ae_ddgan_gaussian_chain_v2.json)

| Metric | Required bound |
| --- | --- |
| final_projection_cdf | <= 0.2 |
| final_normalized_mean | <= 0.45 |
| final_covariance_eigen_min | >= 0.65 |
| final_covariance_eigen_max | <= 1.4 |
| t1_q0_projection_cdf | <= 0.26 |
| t1_q0_normalized_mean | <= 0.65 |
| t1_q0_covariance_eigen_min | >= 0.4 |
| t1_q0_covariance_eigen_max | <= 1.8 |
| t1_q1_projection_cdf | <= 0.26 |
| t1_q1_normalized_mean | <= 0.65 |
| t1_q1_covariance_eigen_min | >= 0.4 |
| t1_q1_covariance_eigen_max | <= 1.8 |
| t2_q0_projection_cdf | <= 0.2 |
| t2_q0_normalized_mean | <= 0.35 |
| t2_q0_covariance_eigen_min | >= 0.6 |
| t2_q0_covariance_eigen_max | <= 1.4 |
| t2_q1_projection_cdf | <= 0.2 |
| t2_q1_normalized_mean | <= 0.35 |
| t2_q1_covariance_eigen_min | >= 0.6 |
| t2_q1_covariance_eigen_max | <= 1.4 |
| t3_q0_projection_cdf | <= 0.12 |
| t3_q0_normalized_mean | <= 0.25 |
| t3_q0_covariance_eigen_min | >= 0.65 |
| t3_q0_covariance_eigen_max | <= 1.4 |
| t3_q1_projection_cdf | <= 0.12 |
| t3_q1_normalized_mean | <= 0.25 |
| t3_q1_covariance_eigen_min | >= 0.65 |
| t3_q1_covariance_eigen_max | <= 1.4 |
| t4_q0_projection_cdf | <= 0.12 |
| t4_q0_normalized_mean | <= 0.25 |
| t4_q0_covariance_eigen_min | >= 0.65 |
| t4_q0_covariance_eigen_max | <= 1.4 |
| t4_q1_projection_cdf | <= 0.12 |
| t4_q1_normalized_mean | <= 0.25 |
| t4_q1_covariance_eigen_min | >= 0.65 |
| t4_q1_covariance_eigen_max | <= 1.4 |
| panel_count | == 8 |
| samples_per_panel | >= 2048 |
| paired_nmse | <= 0.1 |
| paired_worst_axis_nrmse | <= 0.25 |
| paired_shuffled_gain | >= 3 |
| paired_reverse_steps | == 4 |

At least 1 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, encoder, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ae_ddgan_gaussian_chain_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.25) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| ae_ddgan_gaussian_chain_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.25) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| ae_ddgan_gaussian_chain_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.25) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ae-ddgan-gaussian-chain](../toy_audit/api_contract/model_modes/media/api-model-ae-ddgan-gaussian-chain.gif) | Reconstruct held-out inputs through a learned particle AE and four public DDGAN reverse steps while preserving independent generation and conditional-transition quality Scope: New scoped public ae_ddgan composition: same analytic target, schedule, G/D architecture and prior as the DDGAN task, plus a learned 2x32 encoder. Clean paired reconstruction and independent-prior generation are separate cohorts. Historical denoising results retain their identities. | MoGParticlePrior (sigma_rel=0) | COMPLETE / FAIL; 2500/2500 updates; final_covariance_eigen_max, final_normalized_mean, final_projection_cdf, t1_q0_covariance_eigen_min, t1_q0_normalized_mean, t1_q0_projection_cdf, t1_q1_covariance_eigen_min, t1_q1_normalized_mean, t1_q1_projection_cdf, t2_q0_normalized_mean, t2_q0_projection_cdf, last 5 post-update metric observations do not all pass | bispf / cpu / ba35fb2b55bb | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: api-model-ddgan-bimodal-chain-v2

Clean oracle-free v2 DDGAN bimodal chain: learn conditional reverse transitions and the final ancestral distribution through the public DDGAN API with calibrated terminal_observations=1 and zero host-owned target-variance div_loss.

Explanation, interpretation and reproduction: [experiment readout](../axiom/axiom-v4-failure-analysis.md).

Forge declarations: [ddgan_bimodal_chain_v2](../../configs/forge/tasks/ddgan_bimodal_chain_v2.json).

Declared Forge numerical gates and sampling:

[ddgan_bimodal_chain_v2](../../configs/forge/tasks/ddgan_bimodal_chain_v2.json)

| Metric | Required bound |
| --- | --- |
| final_projection_cdf | <= 0.32 |
| final_normalized_mean | <= 0.25 |
| final_covariance_eigen_min | >= 0.3 |
| final_covariance_eigen_max | <= 2.6 |
| t1_q0_projection_cdf | <= 0.75 |
| t1_q0_normalized_mean | <= 1.5 |
| t1_q0_covariance_eigen_min | >= 0.4 |
| t1_q0_covariance_eigen_max | <= 4.5 |
| t1_q1_projection_cdf | <= 0.75 |
| t1_q1_normalized_mean | <= 1.5 |
| t1_q1_covariance_eigen_min | >= 0.4 |
| t1_q1_covariance_eigen_max | <= 4.5 |
| t2_q0_projection_cdf | <= 0.28 |
| t2_q0_normalized_mean | <= 0.7 |
| t2_q0_covariance_eigen_min | >= 0.6 |
| t2_q0_covariance_eigen_max | <= 1.4 |
| t2_q1_projection_cdf | <= 0.28 |
| t2_q1_normalized_mean | <= 0.7 |
| t2_q1_covariance_eigen_min | >= 0.6 |
| t2_q1_covariance_eigen_max | <= 1.4 |
| t3_q0_projection_cdf | <= 0.22 |
| t3_q0_normalized_mean | <= 0.5 |
| t3_q0_covariance_eigen_min | >= 0.65 |
| t3_q0_covariance_eigen_max | <= 1.4 |
| t3_q1_projection_cdf | <= 0.22 |
| t3_q1_normalized_mean | <= 0.5 |
| t3_q1_covariance_eigen_min | >= 0.65 |
| t3_q1_covariance_eigen_max | <= 1.4 |
| t4_q0_projection_cdf | <= 0.12 |
| t4_q0_normalized_mean | <= 0.25 |
| t4_q0_covariance_eigen_min | >= 0.65 |
| t4_q0_covariance_eigen_max | <= 1.4 |
| t4_q1_projection_cdf | <= 0.12 |
| t4_q1_normalized_mean | <= 0.25 |
| t4_q1_covariance_eigen_min | >= 0.65 |
| t4_q1_covariance_eigen_max | <= 1.4 |
| panel_count | == 8 |
| samples_per_panel | >= 2048 |
| final_hq | >= 0.9 |
| final_mode_mass_tv | <= 0.1 |
| final_local_mean_sigma | <= 1.5 |
| final_local_covariance_min | >= 0.3 |
| final_local_covariance_max | <= 2.05 |

At least 1 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ddgan_bimodal_chain_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.25) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ddgan-bimodal-chain](../toy_audit/api_contract/model_modes/media/api-model-ddgan-bimodal-chain.gif) | Learn conditional reverse transitions and the final ancestral distribution through the public DDGAN API Scope: New small analytic bimodal target, 2x32 MLPs and clean live serving. Actual forward-pair transition training and four-step reverse sampling; no historical 100-Gaussian or direct-posterior qualification. | MoGParticlePrior (sigma_rel=0) | SOFTWARE_PREFIX_ONLY / BLOCKED; 3/5000 updates; model_ae_ddgan_gaussian_chain, model_ddgan_gaussian_chain, model_vae_hard | bispf / cpu / ba35fb2b55bb | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: api-model-ddgan-gaussian-chain-v2

Clean oracle-free v2 DDGAN Gaussian chain: learn conditional reverse transitions and the final ancestral distribution through the public DDGAN API with calibrated terminal_observations=1 and zero host-owned target-variance div_loss.

Explanation, interpretation and reproduction: [experiment readout](../axiom/axiom-v4-failure-analysis.md).

Forge declarations: [ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json).

Declared Forge numerical gates and sampling:

[ddgan_gaussian_chain_v2](../../configs/forge/tasks/ddgan_gaussian_chain_v2.json)

| Metric | Required bound |
| --- | --- |
| final_projection_cdf | <= 0.12 |
| final_normalized_mean | <= 0.25 |
| final_covariance_eigen_min | >= 0.65 |
| final_covariance_eigen_max | <= 1.4 |
| t1_q0_projection_cdf | <= 0.26 |
| t1_q0_normalized_mean | <= 0.45 |
| t1_q0_covariance_eigen_min | >= 0.4 |
| t1_q0_covariance_eigen_max | <= 1.4 |
| t1_q1_projection_cdf | <= 0.26 |
| t1_q1_normalized_mean | <= 0.45 |
| t1_q1_covariance_eigen_min | >= 0.4 |
| t1_q1_covariance_eigen_max | <= 1.4 |
| t2_q0_projection_cdf | <= 0.2 |
| t2_q0_normalized_mean | <= 0.35 |
| t2_q0_covariance_eigen_min | >= 0.6 |
| t2_q0_covariance_eigen_max | <= 1.4 |
| t2_q1_projection_cdf | <= 0.2 |
| t2_q1_normalized_mean | <= 0.35 |
| t2_q1_covariance_eigen_min | >= 0.6 |
| t2_q1_covariance_eigen_max | <= 1.4 |
| t3_q0_projection_cdf | <= 0.12 |
| t3_q0_normalized_mean | <= 0.25 |
| t3_q0_covariance_eigen_min | >= 0.65 |
| t3_q0_covariance_eigen_max | <= 1.4 |
| t3_q1_projection_cdf | <= 0.12 |
| t3_q1_normalized_mean | <= 0.25 |
| t3_q1_covariance_eigen_min | >= 0.65 |
| t3_q1_covariance_eigen_max | <= 1.4 |
| t4_q0_projection_cdf | <= 0.12 |
| t4_q0_normalized_mean | <= 0.25 |
| t4_q0_covariance_eigen_min | >= 0.65 |
| t4_q0_covariance_eigen_max | <= 1.4 |
| t4_q1_projection_cdf | <= 0.12 |
| t4_q1_normalized_mean | <= 0.25 |
| t4_q1_covariance_eigen_min | >= 0.65 |
| t4_q1_covariance_eigen_max | <= 1.4 |
| panel_count | == 8 |
| samples_per_panel | >= 2048 |

At least 1 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ddgan_gaussian_chain_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.25) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| ddgan_gaussian_chain_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.25) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| ddgan_gaussian_chain_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.25) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ddgan-gaussian-chain](../toy_audit/api_contract/model_modes/media/api-model-ddgan-gaussian-chain.gif) | Learn conditional reverse transitions and the final ancestral distribution through the public DDGAN API Scope: New small analytic gaussian target, 2x32 MLPs and clean live serving. Actual forward-pair transition training and four-step reverse sampling; no historical 100-Gaussian or direct-posterior qualification. | MoGParticlePrior (sigma_rel=0) | COMPLETE / FAIL; 2500/2500 updates; final_covariance_eigen_min, final_normalized_mean, final_projection_cdf, t1_q0_covariance_eigen_max, t1_q0_normalized_mean, t1_q0_projection_cdf, t1_q1_covariance_eigen_max, t1_q1_normalized_mean, t1_q1_projection_cdf, t2_q0_normalized_mean, t2_q0_projection_cdf, t2_q1_covariance_eigen_min, t2_q1_normalized_mean, t2_q1_projection_cdf, last 5 post-update metric observations do not all pass | bispf / cpu / 48177d41bb0b | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: api-model-vae-categorical

Can the trained categorical particle encoder recover the exact posterior odds between two possible latent causes of a noisy decoder observation?

Explanation, interpretation and reproduction: [experiment readout](api-model-toys/vae.md), [experiment readout](encoder-posterior-odds/README.md).

Forge declarations: [cap_encoder_posterior_odds](../../configs/forge/tasks/cap_encoder_posterior_odds.json), [model_vae_categorical](../../configs/forge/tasks/model_vae_categorical.json).

Declared Forge numerical gates and sampling:

[cap_encoder_posterior_odds](../../configs/forge/tasks/cap_encoder_posterior_odds.json)

| Metric | Required bound |
| --- | --- |
| different_rows_mean_tv | <= 0.1 |
| same_row_mean_tv | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; rng isolation = True; optimizer roles = encoder, generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | paired_latent_candidates_with_decoder_likelihood_and_encoder_routing |
| Scoring weights | live |
| Evaluation output noise | clean |

[model_vae_categorical](../../configs/forge/tasks/model_vae_categorical.json)

| Metric | Required bound |
| --- | --- |
| reconstruction_mse | <= 0.05 |
| shuffle_reconstruction_ratio | >= 5 |
| posterior_mutual_information | >= 0.3 |
| posterior_noise_variance_ratio | >= 0.8 |
| posterior_noise_variance_ratio | <= 1.2 |
| kl_identity_error | <= 1e-05 |
| elbo_identity_error | <= 0.0001 |
| decoder_mean_hq | >= 0.85 |
| decoder_mean_mass_tv | <= 0.15 |
| decoder_mean_modes | >= 2 |
| likelihood_hq | >= 0.85 |
| likelihood_mass_tv | <= 0.15 |
| likelihood_modes | >= 2 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = encoder, generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| model_vae_categorical | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| model_vae_categorical | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-vae-categorical](../toy_audit/api_contract/model_modes/media/api-model-vae-categorical.gif) | Can a genuine particle VAE retain the input and posterior noise while independently generating both target modes? Scope: New constrained two-mode seed-0 public-component cohort; does not reproduce or qualify historical 100-mode results. Hard routing has constant log(K) KL and biased straight-through gradients; categorical routing uses the public leave-one-out score estimator and a variable KL. A stochastic no-KL AE is not a VAE. | MoGParticlePrior (sigma_rel=0) | COMPLETE / PASS; 1200/1200 updates; recomputed complete live curve and terminal suffix | bispf / cpu / 48177d41bb0b | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: api-model-vae-hard

Can a genuine particle VAE retain the input and posterior noise while independently generating both target modes? New constrained two-mode seed-0 public-component cohort; does not reproduce or qualify historical 100-mode results. Hard routing has constant log(K) KL and biased straight-through gradients; categorical routing uses the public leave-one-out score estimator and a variable KL. A stochastic no-KL AE is not a VAE.

Explanation, interpretation and reproduction: [experiment readout](api-model-toys/vae.md).

Forge declarations: [model_vae_hard](../../configs/forge/tasks/model_vae_hard.json).

Declared Forge numerical gates and sampling:

[model_vae_hard](../../configs/forge/tasks/model_vae_hard.json)

| Metric | Required bound |
| --- | --- |
| reconstruction_mse | <= 0.05 |
| shuffle_reconstruction_ratio | >= 5 |
| posterior_mutual_information | >= 0.3 |
| posterior_noise_variance_ratio | >= 0.8 |
| posterior_noise_variance_ratio | <= 1.2 |
| kl_identity_error | <= 1e-05 |
| elbo_identity_error | <= 0.0001 |
| decoder_mean_hq | >= 0.85 |
| decoder_mean_mass_tv | <= 0.15 |
| decoder_mean_modes | >= 2 |
| likelihood_hq | >= 0.85 |
| likelihood_mass_tv | <= 0.15 |
| likelihood_modes | >= 2 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = encoder, generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| model_vae_hard | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| model_vae_hard | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-vae-hard](../toy_audit/api_contract/model_modes/media/api-model-vae-hard.gif) | Can a genuine particle VAE retain the input and posterior noise while independently generating both target modes? Scope: New constrained two-mode seed-0 public-component cohort; does not reproduce or qualify historical 100-mode results. Hard routing has constant log(K) KL and biased straight-through gradients; categorical routing uses the public leave-one-out score estimator and a variable KL. A stochastic no-KL AE is not a VAE. | MoGParticlePrior (sigma_rel=0) | COMPLETE / FAIL; 1200/1200 updates; last 5 post-update metric observations do not all pass | bispf / cpu / 48177d41bb0b | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: bn-dcgan-rgb32-b256-diagnostic

Train a standard Radford 32x32 BN-DCGAN (BatchNorm2d in both G and D, z_dim=128, B=256) on a hermetic continuous multi-scale 10-class 32x32 RGB distribution (pooled 8x8 med_nn/med_all > 0.50) without BN critic collapse, mode collapse, or spectral degradation; record synchronized B=256 step latency as hardware-independent telemetry.

Forge declarations: [bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json).

Declared Forge numerical gates and sampling:

[bn_dcgan_rgb32_b256_diagnostic](../../configs/forge/tasks/bn_dcgan_rgb32_b256_diagnostic.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| feature_fid | <= 55 |
| pixel_diversity_ratio | >= 0.7 |
| pixel_diversity_ratio | <= 1.3 |
| class_coverage | >= 0.9 |
| class_mass_tv | <= 0.25 |
| spectral_l1 | <= 0.04 |

At least 3 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| bn_dcgan_rgb32_b256_diagnostic | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| bn_dcgan_rgb32_b256_diagnostic | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| bn_dcgan_rgb32_b256_diagnostic | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: bytegan-bigan-dictionary

Learn a bidirectional 1-to-1 discrete byte dictionary over all 256 canonical uint8 bytes on {-1, +1}^8 with a joint BiGAN (G(z), E(x), D(x, z)) and 256 zero-sigma ParticlePrior codes, achieving exact forward generation, exact byte reconstruction G(E(x)), and exact 1-to-1 encoder-to-particle indexing across five final clean live checks.

Explanation, interpretation and reproduction: [experiment readout](bytegan-stretch/README.md).

Forge declarations: [bytegan_bigan_dictionary](../../configs/forge/tasks/bytegan_bigan_dictionary.json).

Declared Forge numerical gates and sampling:

[bytegan_bigan_dictionary](../../configs/forge/tasks/bytegan_bigan_dictionary.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| valid_particle_fraction | == 1 |
| valid_unique_bytes | == 256 |
| rms_bit_error | <= 0.12 |
| recon_valid_exact_bytes | == 256 |
| recon_rms_bit_error | <= 0.12 |
| encoder_particle_bijection_bytes | == 256 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, encoder, prior, discriminator; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | generated_and_paired_reconstructed_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-bytegan-bigan-dictionary](../toy_audit/api_contract/bytegan/media/api-bytegan-bigan-dictionary.gif) | Learn a joint BiGAN (G(z), E(x), D(x, z)) over 256 zero-sigma ParticlePrior codes on {-1, +1}^8 with exact 256-byte generation, exact canonical reconstruction G(E(x))==x, and 1-to-1 encoder particle indexing. Scope: Public API stretch variant: joint BiGAN bidirectional 256-byte dictionary over zero-sigma ParticlePrior | ParticlePrior (sigma=0) | COMPLETE / FAIL; 6000/6000 updates; valid_particle_fraction == 1.0, valid_unique_bytes == 256, rms_bit_error <= 0.12, recon_valid_exact_bytes == 256, recon_rms_bit_error <= 0.12, encoder_particle_bijection_bytes == 256 | unified-v12 / cuda:1 / 57443bbe93c3 | [definition](../toy_audit/api_contract/bytegan/publication.json); [readout](../toy_audit/api_contract/bytegan/publication.json); [recipe and provenance](../toy_audit/api_contract/bytegan/publication.json) |

### Experiment: bytegan-hypercube8

Learn all 256 canonical uint8 bytes (0..255) encoded on the 8-bit binary hypercube {-1, +1}^8 using 256 zero-sigma ParticlePrior codes in an exact 1-to-1 bijection without collisions, barycentric ghosts, or amplitude blowup across five final clean live checks.

Explanation, interpretation and reproduction: [experiment readout](bytegan-stretch/README.md).

Forge declarations: [bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json).

Declared Forge numerical gates and sampling:

[bytegan_hypercube8](../../configs/forge/tasks/bytegan_hypercube8.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| valid_particle_fraction | == 1 |
| valid_unique_bytes | == 256 |
| rms_bit_error | <= 0.12 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| bytegan_hypercube8 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| bytegan_hypercube8 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| bytegan_hypercube8 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-bytegan-hypercube8](../toy_audit/api_contract/bytegan/media/api-bytegan-hypercube8.gif) | Learn all 256 uniform uint8 bytes on {-1, +1}^8 with an exact-capacity zero-sigma ParticlePrior (256 particles, z_dim=8) in a crisp 1-to-1 bijection without collisions or barycentric ghosts. Scope: Public API stretch variant: exact-capacity zero-sigma ParticlePrior 256-byte hypercube bijection | ParticlePrior (sigma=0) | COMPLETE / FAIL; 4000/4000 updates; valid_particle_fraction == 1.0, valid_unique_bytes == 256 | unified-v12 / cuda:0 / 57443bbe93c3 | [definition](../toy_audit/api_contract/bytegan/publication.json); [readout](../toy_audit/api_contract/bytegan/publication.json); [recipe and provenance](../toy_audit/api_contract/bytegan/publication.json) |

### Experiment: cap-3d-discrete-cond-diversity

Preserve conditional bimodal z-diversity on native 3D [B,16,16] sequences conditioned on high-cardinality int64[B,16] multi-token prefixes (n_c=1 a.s.) without collapsing to conditional-mean regression (hc_cond_template_cos >= 0.90, hc_cond_mode_hq >= 0.85, hc_cond_z_diversity_ratio >= 0.65, hc_cond_sign_balance >= 0.30, hc_critic_slope_med >= 0.01), preserving low-cardinality int64[B,1] discrete conditioning.

Forge declarations: [cap_3d_discrete_cond_diversity](../../configs/forge/tasks/cap_3d_discrete_cond_diversity.json).

Declared Forge numerical gates and sampling:

[cap_3d_discrete_cond_diversity](../../configs/forge/tasks/cap_3d_discrete_cond_diversity.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| hc_cond_template_cos | >= 0.9 |
| hc_cond_mode_hq | >= 0.85 |
| hc_cond_z_diversity_ratio | >= 0.65 |
| hc_cond_sign_balance | >= 0.3 |
| hc_critic_slope_med | >= 0.01 |
| lc_cond_mode_hq | >= 0.85 |
| lc_cond_z_diversity_ratio | >= 0.65 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-discrete-thermal-settling

Engage late-window equilibrium settling on discrete-conditioned 3D [B,16,8] (128D > 64) structured Gaussian sequences across low-cardinality int64[B,1], multi-token int64[B,8], and unconditional control arms (mean_err <= 0.10, cov_err <= 0.25, late_mean_ptp <= 0.05, late_step_jitter_rms <= 0.012).

Forge declarations: [cap_3d_discrete_thermal_settling](../../configs/forge/tasks/cap_3d_discrete_thermal_settling.json).

Declared Forge numerical gates and sampling:

[cap_3d_discrete_thermal_settling](../../configs/forge/tasks/cap_3d_discrete_thermal_settling.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| lc_mean_err | <= 0.1 |
| lc_cov_err | <= 0.25 |
| lc_late_mean_ptp | <= 0.05 |
| lc_late_step_jitter_rms | <= 0.012 |
| mt_mean_err | <= 0.1 |
| mt_cov_err | <= 0.25 |
| mt_late_mean_ptp | <= 0.05 |
| mt_late_step_jitter_rms | <= 0.012 |
| uc_mean_err | <= 0.1 |
| uc_cov_err | <= 0.25 |
| uc_late_mean_ptp | <= 0.05 |
| uc_late_step_jitter_rms | <= 0.012 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.4) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-mixed-cond-stratum-scaling

Maintain stationary per-step ATen dispatch work across warmup and discrete stratum cardinality on native 3D [B,3,4] (12D) sequences conditioned on mixed continuous c_cont in R^2 and multi-token discrete c_disc in int64[B,2] (Arm A K=256 strata vs identical-FLOP Arm B K=2 control at B=128) while preserving conditional fidelity (high_k_cont_r2 >= 0.75, high_k_disc_cos >= 0.85, high_k_amp_ratio in [0.75, 1.25], low_k_cont_r2 >= 0.75, low_k_disc_cos >= 0.85, high_k_late_to_early_op_ratio <= 1.50, high_k_over_low_k_op_ratio <= 1.75).

Forge declarations: [cap_3d_mixed_cond_stratum_scaling](../../configs/forge/tasks/cap_3d_mixed_cond_stratum_scaling.json).

Declared Forge numerical gates and sampling:

[cap_3d_mixed_cond_stratum_scaling](../../configs/forge/tasks/cap_3d_mixed_cond_stratum_scaling.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| high_k_cont_r2 | >= 0.75 |
| high_k_disc_cos | >= 0.85 |
| high_k_amp_ratio | >= 0.75 |
| high_k_amp_ratio | <= 1.25 |
| low_k_cont_r2 | >= 0.75 |
| low_k_disc_cos | >= 0.85 |
| high_k_late_to_early_op_ratio | <= 1.5 |
| high_k_over_low_k_op_ratio | <= 1.75 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-seq-probe-efficiency

Eliminate the dim <= 1024 probe-count cliff on attention-bound 1D-RoPE Sequence Transformer critics (L=48, d_model=64) across Arm A [B,48,8] (384D) and Arm B [B,48,24] (1152D) while maintaining sequence quality and stateless exact-RoR mixed-derivative faithfulness (a_modes == 4, a_seq_hq >= 0.85, a_penalty_grad_cos_ror >= 0.88, a_penalty_grad_norm_ratio in [0.50, 2.00], a_d_forwards_per_step <= 8.5, cliff_d_forward_ratio <= 1.25).

Forge declarations: [cap_3d_seq_probe_efficiency](../../configs/forge/tasks/cap_3d_seq_probe_efficiency.json).

Declared Forge numerical gates and sampling:

[cap_3d_seq_probe_efficiency](../../configs/forge/tasks/cap_3d_seq_probe_efficiency.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| a_modes | == 4 |
| a_seq_hq | >= 0.85 |
| a_mass_tv | <= 0.15 |
| b_modes | == 4 |
| b_seq_hq | >= 0.85 |
| a_penalty_grad_cos_ror | >= 0.88 |
| a_penalty_grad_norm_ratio | >= 0.5 |
| a_penalty_grad_norm_ratio | <= 2 |
| a_d_forwards_per_step | <= 8.5 |
| cliff_d_forward_ratio | <= 1.25 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-small-strata-dispersion

Preserve full within-class conditional amplitude, pairwise diversity, and bimodal branch balance on native 3D [B,4,6] (24D <= 64) sequences conditioned on K=16 discrete classes at B=64 (mean n_c=4 peers per stratum) without diagonal-leakage repulsion collapse (cond_mean_cos >= 0.90, cond_amp_ratio in [0.80, 1.20], cond_z_diversity_ratio >= 0.70, cond_pairwise_div_ratio in [0.75, 1.25], cond_sign_balance >= 0.30).

Forge declarations: [cap_3d_small_strata_dispersion](../../configs/forge/tasks/cap_3d_small_strata_dispersion.json).

Declared Forge numerical gates and sampling:

[cap_3d_small_strata_dispersion](../../configs/forge/tasks/cap_3d_small_strata_dispersion.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| cond_mean_cos | >= 0.9 |
| cond_amp_ratio | >= 0.8 |
| cond_amp_ratio | <= 1.2 |
| cond_z_diversity_ratio | >= 0.7 |
| cond_pairwise_div_ratio | >= 0.75 |
| cond_pairwise_div_ratio | <= 1.25 |
| cond_sign_balance | >= 0.3 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-sparse-critic-revival

Prevent permanent flat-critic collapse onto the constant background mean on sparse high-D discrete-conditioned one-hot targets exceeding transport dim caps: Arm A 3D [B,36,128] (4608D > 4096, {0,1}, coord_var=0.0078) and Arm B flat [B,1152] (L=16, V=72, {-1,+1}, coord_var=0.055) (token_peak_acc >= 0.80, active_peak_height >= 0.65 / 0.50, cond_pattern_acc >= 0.85, critic_whitened_slope_med >= 0.01).

Forge declarations: [cap_3d_sparse_critic_revival](../../configs/forge/tasks/cap_3d_sparse_critic_revival.json).

Declared Forge numerical gates and sampling:

[cap_3d_sparse_critic_revival](../../configs/forge/tasks/cap_3d_sparse_critic_revival.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| s01_token_peak_acc | >= 0.8 |
| s01_active_peak_height | >= 0.65 |
| s01_cond_pattern_acc | >= 0.85 |
| s01_critic_whitened_slope_med | >= 0.01 |
| pm1_token_peak_acc | >= 0.8 |
| pm1_active_peak_height | >= 0.5 |
| pm1_cond_pattern_acc | >= 0.85 |
| pm1_critic_whitened_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.2) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-tensor-reshape-and-op-parity

Preserve exact 3D [B,16,16] output shape and match flat 2D [B,256] distribution and critic-slope trajectories across mathematically isomorphic step-0 twins (seq3d/flat2d modes == 16, hq >= 0.85, sw1 <= 0.12, sw1_abs_diff <= 0.025, critic_slope_parity_log2 <= 0.50).

Forge declarations: [cap_3d_tensor_reshape_and_op_parity](../../configs/forge/tasks/cap_3d_tensor_reshape_and_op_parity.json).

Declared Forge numerical gates and sampling:

[cap_3d_tensor_reshape_and_op_parity](../../configs/forge/tasks/cap_3d_tensor_reshape_and_op_parity.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| seq3d_modes | == 16 |
| seq3d_hq | >= 0.85 |
| seq3d_sw1 | <= 0.12 |
| flat2d_modes | == 16 |
| flat2d_hq | >= 0.85 |
| flat2d_sw1 | <= 0.12 |
| sw1_abs_diff | <= 0.025 |
| critic_slope_parity_log2 | <= 0.5 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-3d-transformer-margin-saturation

Prevent logistic margin saturation and maintain scale-equivariant whitened slopes on a pure zero-norm 1D-RoPE Sequence Transformer critic (0 Conv2d, 0 norms) over 3D [B,32,16] (512D) bipolar motifs at R_data=22.6 paired against unit-radius R_data=1.0 (modes == 16, seq_hq >= 0.85, hr_margin_p95 <= 6.0, hr_logit_sat_frac <= 0.15, hr_whitened_slope in [0.05, 8.0], scale_pair_margin_ratio <= 3.0).

Forge declarations: [cap_3d_transformer_margin_saturation](../../configs/forge/tasks/cap_3d_transformer_margin_saturation.json).

Declared Forge numerical gates and sampling:

[cap_3d_transformer_margin_saturation](../../configs/forge/tasks/cap_3d_transformer_margin_saturation.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| hr_modes | == 16 |
| hr_seq_hq | >= 0.85 |
| hr_mass_tv | <= 0.15 |
| hr_margin_p95 | <= 6 |
| hr_logit_sat_frac | <= 0.15 |
| hr_whitened_slope_med | >= 0.05 |
| hr_whitened_slope_p95 | <= 8 |
| hr_logit_gauge_abs | <= 1.5 |
| ur_modes | == 16 |
| ur_seq_hq | >= 0.85 |
| ur_whitened_slope_med | >= 0.05 |
| scale_pair_margin_ratio | <= 3 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.15) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-cond-carrier-lockdown

Recover a smooth nonlinear 64D conditional edit delta(c) under high carrier-to-edit SNR=13.7x in direct mode (x = c + delta(c)) matching the matched residual control (x = delta(c)) without premature false-convergence critic lockdown (rel_delta_l2_err <= 0.20, delta_cos >= 0.96, min_step_scale_while_err_ge_0_50 >= 0.50, critic_slope_med >= 0.01).

Forge declarations: [cap_cond_carrier_lockdown](../../configs/forge/tasks/cap_cond_carrier_lockdown.json).

Declared Forge numerical gates and sampling:

[cap_cond_carrier_lockdown](../../configs/forge/tasks/cap_cond_carrier_lockdown.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| direct_rel_delta_l2_err | <= 0.2 |
| direct_delta_cos | >= 0.96 |
| direct_min_step_scale_while_err_ge_0_50 | >= 0.5 |
| direct_critic_slope_med | >= 0.01 |
| residual_rel_delta_l2_err | <= 0.2 |
| residual_delta_cos | >= 0.96 |
| residual_critic_slope_med | >= 0.01 |

At least 5 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-cond-fiber-bipolar-det

Suppress spurious bipolar latent z-splitting and recover deterministic 512D high-SNR (13.7x) conditional edits (Var(y\|c)=0) at minibatch B=2 on both shared-edit and nonlinear zero-mean targets with live D(x,c) and zero-init adapter up-projection (spurious_z_spread_ratio <= 0.10, orth_z_spread_ratio <= 0.08, rel_delta_l2_err <= 0.25, critic_slope_med >= 0.01).

Forge declarations: [cap_cond_fiber_bipolar_det](../../configs/forge/tasks/cap_cond_fiber_bipolar_det.json).

Declared Forge numerical gates and sampling:

[cap_cond_fiber_bipolar_det](../../configs/forge/tasks/cap_cond_fiber_bipolar_det.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| const_spurious_z_spread_ratio | <= 0.1 |
| const_orth_z_spread_ratio | <= 0.08 |
| const_rel_delta_l2_err | <= 0.25 |
| const_critic_slope_med | >= 0.01 |
| nl_spurious_z_spread_ratio | <= 0.1 |
| nl_orth_z_spread_ratio | <= 0.08 |
| nl_rel_delta_l2_err | <= 0.25 |
| nl_critic_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-cond-finite-sample-memorization

Generalize on a finite N=256 continuous-conditioned (c in R^16) 32x32x3 RGB manifold under a >12K params/sample projection critic D(x,c) without memorization breakout (arm_c_r_v <= 0.45, arm_c_acc_gap <= 0.25, arm_c_nn_gen_ratio >= 0.85, arm_c_feature_fid <= 45, arm_c_cond_color_corr >= 0.70, arm_c_critic_slope_med >= 0.01), preserving matched Arm A streaming and Arm B Small-D convergence.

Forge declarations: [cap_cond_finite_sample_memorization](../../configs/forge/tasks/cap_cond_finite_sample_memorization.json).

Declared Forge numerical gates and sampling:

[cap_cond_finite_sample_memorization](../../configs/forge/tasks/cap_cond_finite_sample_memorization.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| arm_a_feature_fid | <= 45 |
| arm_a_class_coverage | >= 0.9 |
| arm_a_nn_gen_ratio | >= 0.85 |
| arm_a_cond_color_corr | >= 0.7 |
| arm_a_critic_slope_med | >= 0.01 |
| arm_b_feature_fid | <= 55 |
| arm_b_class_coverage | >= 0.9 |
| arm_b_nn_gen_ratio | >= 0.85 |
| arm_b_r_v | <= 0.55 |
| arm_b_cond_color_corr | >= 0.65 |
| arm_b_critic_slope_med | >= 0.01 |
| arm_c_feature_fid | <= 45 |
| arm_c_pixel_diversity_ratio | >= 0.75 |
| arm_c_pixel_diversity_ratio | <= 1.25 |
| arm_c_class_coverage | >= 0.9 |
| arm_c_nn_gen_ratio | >= 0.85 |
| arm_c_r_v | <= 0.45 |
| arm_c_acc_gap | <= 0.25 |
| arm_c_cond_color_corr | >= 0.7 |
| arm_c_critic_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-cond-secant-and-thermal

Keep realized functional-step secant trust active on stiff cubic 2-arg conditional G(z,c) shifted-ring (hq >= 0.85, sw1 <= 0.15) and hook-injected frozen-backbone adapters (hq >= 0.80, sw1 <= 0.22; both overshoot_frac <= 0.05, max_delta_rel <= 2.0, full mode coverage) while sustaining smooth conditional 2D Gaussian thermal equilibrium settling (mean_err <= 0.08, cov_err <= 0.20, late_mean_ptp <= 0.05, late_step_jitter_rms <= 0.01).

Forge declarations: [cap_cond_secant_and_thermal](../../configs/forge/tasks/cap_cond_secant_and_thermal.json).

Declared Forge numerical gates and sampling:

[cap_cond_secant_and_thermal](../../configs/forge/tasks/cap_cond_secant_and_thermal.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| cond_mode_coverage_frac | == 1 |
| cond_hq_fraction | >= 0.85 |
| cond_mass_tv | <= 0.15 |
| cond_sw1 | <= 0.15 |
| cond_overshoot_frac | <= 0.05 |
| cond_max_delta_rel | <= 2 |
| cond_critic_slope_med | >= 0.01 |
| hook_mode_coverage_frac | == 1 |
| hook_hq_fraction | >= 0.8 |
| hook_mass_tv | <= 0.15 |
| hook_sw1 | <= 0.22 |
| hook_overshoot_frac | <= 0.05 |
| hook_max_delta_rel | <= 2 |
| hook_critic_slope_med | >= 0.01 |
| thermal_mean_err | <= 0.08 |
| thermal_cov_err | <= 0.2 |
| thermal_late_mean_ptp | <= 0.05 |
| thermal_late_step_jitter_rms | <= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-curved-normal-dissipation

Sustain genuine equilibrium normal-bundle critic dissipation on the curved codimension-1 circle S^1_R (R=1.5, ker(Sigma_Y)={0}) without direct-OT or dead-critic bypasses (eq_normal_grad_decay <= 0.65, critic_whitened_slope_med >= 0.005, normal_rms_tail <= 0.08, normal_harmonic_ptp <= 0.14, manifold_coverage >= 0.9375).

Forge declarations: [cap_curved_normal_dissipation](../../configs/forge/tasks/cap_curved_normal_dissipation.json).

Declared Forge numerical gates and sampling:

[cap_curved_normal_dissipation](../../configs/forge/tasks/cap_curved_normal_dissipation.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| normal_rms_tail | <= 0.08 |
| normal_harmonic_ptp | <= 0.14 |
| manifold_coverage | >= 0.9375 |
| critic_whitened_slope_med | >= 0.005 |
| critic_whitened_slope_p99 | <= 12 |
| critic_logit_gauge_abs | <= 1.5 |
| eq_normal_grad_decay | <= 0.65 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-finite-sample-critic-memorization

Generalize on a finite N=256 sample from a continuous 32x32x3 RGB manifold (low spatial contrast, d=3072) under a >12,000 params/sample overparameterized critic without empirical-support memorization breakout (arm_c_r_v <= 0.45, arm_c_acc_gap <= 0.25, arm_c_nn_gen_ratio >= 0.85, arm_c_feature_fid <= 45, arm_c_critic_slope_med >= 0.01), while preserving matched Large-D N=inf convergence (arm_a_feature_fid <= 45) and Small-D N=256 health (arm_b_feature_fid <= 55).

Forge declarations: [cap_finite_sample_critic_memorization](../../configs/forge/tasks/cap_finite_sample_critic_memorization.json).

Declared Forge numerical gates and sampling:

[cap_finite_sample_critic_memorization](../../configs/forge/tasks/cap_finite_sample_critic_memorization.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| arm_a_feature_fid | <= 45 |
| arm_a_class_coverage | >= 0.9 |
| arm_a_nn_gen_ratio | >= 0.85 |
| arm_b_feature_fid | <= 55 |
| arm_b_class_coverage | >= 0.9 |
| arm_b_nn_gen_ratio | >= 0.85 |
| arm_b_r_v | <= 0.55 |
| arm_c_feature_fid | <= 45 |
| arm_c_pixel_diversity_ratio | >= 0.75 |
| arm_c_pixel_diversity_ratio | <= 1.25 |
| arm_c_class_coverage | >= 0.9 |
| arm_c_nn_gen_ratio | >= 0.85 |
| arm_c_r_v | <= 0.45 |
| arm_c_acc_gap | <= 0.25 |
| arm_c_critic_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-highd-cond-fiber-bank

Recover conditional fiber mean and outer-tail covariance beyond low-D bank caps (d_c=64, d_x=512 and d_c=8, d_x=512) on an isometrically embedded 4D stochastic conditional fiber with 10x drift-to-fiber ratio (cond_mean_nmse <= 0.15, fiber_std_ratio_err <= 0.25, tail_cov_eig in [0.55, 1.45], critic_slope_med >= 0.01).

Forge declarations: [cap_highd_cond_fiber_bank](../../configs/forge/tasks/cap_highd_cond_fiber_bank.json).

Declared Forge numerical gates and sampling:

[cap_highd_cond_fiber_bank](../../configs/forge/tasks/cap_highd_cond_fiber_bank.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| hiboth_cond_mean_nmse | <= 0.15 |
| hiboth_fiber_std_ratio_err | <= 0.25 |
| hiboth_tail_cov_eig_max | <= 1.45 |
| hiboth_tail_cov_eig_min | >= 0.55 |
| hiboth_critic_slope_med | >= 0.01 |
| hidx_cond_mean_nmse | <= 0.15 |
| hidx_fiber_std_ratio_err | <= 0.25 |
| hidx_tail_cov_eig_max | <= 1.45 |
| hidx_tail_cov_eig_min | >= 0.55 |
| hidx_critic_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-paired-scale-critic

Do independently trained critics keep bounded, informative scaled slopes and an anchored logit gauge at matching points after an eightfold coordinate change?

Explanation, interpretation and reproduction: [experiment readout](paired-scale-critic/README.md).

Forge declarations: [cap_paired_scale_critic](../../configs/forge/tasks/cap_paired_scale_critic.json).

Declared Forge numerical gates and sampling:

[cap_paired_scale_critic](../../configs/forge/tasks/cap_paired_scale_critic.json)

| Metric | Required bound |
| --- | --- |
| min_arm_median_scaled_slope | >= 0.05 |
| max_arm_p99_scaled_slope | <= 4 |
| p90_paired_log2_slope_error | <= 1 |
| max_abs_mean_logit | <= 0.5 |
| paired_mean_logit_gap | <= 0.25 |

At least 3 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-pareto-conflict

Can the live generator optimizer lower two bounded losses under near-opposed gradients in both scale orderings?

Explanation, interpretation and reproduction: [experiment readout](pareto-conflict/README.md).

Forge declarations: [cap_pareto_conflict](../../configs/forge/tasks/cap_pareto_conflict.json).

Declared Forge numerical gates and sampling:

[cap_pareto_conflict](../../configs/forge/tasks/cap_pareto_conflict.json)

| Metric | Required bound |
| --- | --- |
| min_margin_fraction | >= 0.5 |
| min_finite_progress | >= 0.0001 |

At least 8 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator; exact optimizer updates = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | learned_parameter_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-pure-adversarial-rotation

Contract a canonical 2D pure-adversarial symplectic rotational game without direct data-space transport crutches (rot_radius_ratio <= 0.45, rot_tail_ptp <= 0.15, rot_final_theta_err <= 0.35) alongside live 2D Gaussian equilibrium convergence.

Forge declarations: [cap_pure_adversarial_rotation](../../configs/forge/tasks/cap_pure_adversarial_rotation.json).

Declared Forge numerical gates and sampling:

[cap_pure_adversarial_rotation](../../configs/forge/tasks/cap_pure_adversarial_rotation.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| live_mean_err | <= 0.15 |
| live_std_ratio_err | <= 0.3 |
| critic_logit_gauge_abs | <= 1.5 |
| rot_radius_ratio | <= 0.45 |
| rot_tail_ptp | <= 0.15 |
| rot_final_theta_err | <= 0.35 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-small-batch-critic-generalization

Generalize on finite N=256 32x32x3 RGB scenes at small minibatches B=4 and B=2 under an overparameterized 3.16M critic via public GANTrainer (feature_fid <= 45, nn_gen_ratio >= 0.85, r_v <= 0.45, acc_gap <= 0.25, critic_slope_med >= 0.01) while preserving matched streaming B=4 convergence.

Forge declarations: [cap_small_batch_critic_generalization](../../configs/forge/tasks/cap_small_batch_critic_generalization.json).

Declared Forge numerical gates and sampling:

[cap_small_batch_critic_generalization](../../configs/forge/tasks/cap_small_batch_critic_generalization.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| stream_b4_feature_fid | <= 45 |
| stream_b4_class_coverage | >= 0.9 |
| stream_b4_nn_gen_ratio | >= 0.85 |
| stream_b4_critic_slope_med | >= 0.01 |
| finite_b4_feature_fid | <= 45 |
| finite_b4_pixel_diversity_ratio | >= 0.75 |
| finite_b4_pixel_diversity_ratio | <= 1.25 |
| finite_b4_class_coverage | >= 0.9 |
| finite_b4_nn_gen_ratio | >= 0.85 |
| finite_b4_r_v | <= 0.45 |
| finite_b4_acc_gap | <= 0.25 |
| finite_b4_critic_slope_med | >= 0.01 |
| finite_b2_feature_fid | <= 45 |
| finite_b2_pixel_diversity_ratio | >= 0.75 |
| finite_b2_pixel_diversity_ratio | <= 1.25 |
| finite_b2_class_coverage | >= 0.9 |
| finite_b2_nn_gen_ratio | >= 0.85 |
| finite_b2_r_v | <= 0.45 |
| finite_b2_acc_gap | <= 0.25 |
| finite_b2_critic_slope_med | >= 0.01 |

At least 3 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cap-temporal-shock-and-cold-wakeup

Recover distribution fidelity rapidly after an abrupt 1000x mid-run coordinate scale shock (10.0 -> 0.01 at step 401) and bound output overshoot during a late sparse cold-coordinate wakeup (x_2 silent for 400 steps then active at step 401).

Forge declarations: [cap_temporal_shock_and_cold_wakeup](../../configs/forge/tasks/cap_temporal_shock_and_cold_wakeup.json).

Declared Forge numerical gates and sampling:

[cap_temporal_shock_and_cold_wakeup](../../configs/forge/tasks/cap_temporal_shock_and_cold_wakeup.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| shock_modes | == 4 |
| shock_hq | >= 0.85 |
| shock_var_ratio_err | <= 0.3 |
| wakeup_modes | == 4 |
| wakeup_hq | >= 0.85 |
| wakeup_excursion_ratio | <= 3.5 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cgan-overlapping-classes

Conditional GAN with Projection Discriminator dispatched through particlegan.conditioning.UCD on 4 overlapping 2D Gaussian classes (sigma=0.35), testing preservation of within-class variance and central overlap density against AC-GAN boundary repulsion.

Forge declarations: [cgan_overlapping_classes](../../configs/forge/tasks/cgan_overlapping_classes.json).

Declared Forge numerical gates and sampling:

[cgan_overlapping_classes](../../configs/forge/tasks/cgan_overlapping_classes.json)

| Metric | Required bound |
| --- | --- |
| classes_covered | == 4 |
| class_mass_tv | <= 0.08 |
| mean_center_err | <= 0.12 |
| min_cov_eig_ratio | >= 0.6 |
| max_cov_eig_ratio | <= 1.5 |
| overlap_density_ratio | >= 0.55 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: clockfree-audit-measurement-v1

Measure the original four clock/state parity conditions and zero-dependency condition for an explicitly scheduled recipe; diagnostic FAIL grants no clock-free claim or qualification.

Forge declarations: [clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json).

Declared Forge numerical gates and sampling:

[clockfree_audit_measurement_v1](../../configs/forge/tasks/clockfree_audit_measurement_v1.json)

Exact state/output parity for: step_label, horizon, evaluation_cadence, restart; bound source audit required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| clockfree_audit_measurement_v1 | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| clockfree_audit_measurement_v1 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: cpu-update-overhead

Can the warmed generator optimizer fit the CPU time, matrix work and tensor memory budgets on a fixed dense regression step?

Explanation, interpretation and reproduction: [experiment readout](cpu-update-overhead/README.md).

Forge declarations: [cpu_update_overhead](../../configs/forge/tasks/cpu_update_overhead.json).

Declared Forge numerical gates and sampling:

[cpu_update_overhead](../../configs/forge/tasks/cpu_update_overhead.json)

| Metric | Required bound |
| --- | --- |
| optimizer_cpu_ratio | <= 1 |
| dense_mm_ratio | <= 1 |
| peak_extra_bytes_per_param | <= 8.1 |
| optimizer_state_bytes_per_param | <= 8.1 |

At least 3 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator; exact optimizer updates = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | learned_parameter_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: dcgan-performance-b64

Execute the declared image_training_performance gate.

Forge declarations: [dcgan_performance_b64](../../configs/forge/tasks/dcgan_performance_b64.json).

Declared Forge numerical gates and sampling:

[dcgan_performance_b64](../../configs/forge/tasks/dcgan_performance_b64.json)


| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | training_update_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: dcgan-performance-r256

Execute the declared image_training_performance gate.

Forge declarations: [dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json).

Declared Forge numerical gates and sampling:

[dcgan_performance_r256](../../configs/forge/tasks/dcgan_performance_r256.json)


| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | training_update_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: dcgan-performance-r64

Execute the declared image_training_performance gate.

Forge declarations: [dcgan_performance_r64](../../configs/forge/tasks/dcgan_performance_r64.json).

Declared Forge numerical gates and sampling:

[dcgan_performance_r64](../../configs/forge/tasks/dcgan_performance_r64.json)


| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | training_update_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: dcgan-performance-w128

Execute the declared image_training_performance gate.

Forge declarations: [dcgan_performance_w128](../../configs/forge/tasks/dcgan_performance_w128.json).

Declared Forge numerical gates and sampling:

[dcgan_performance_w128](../../configs/forge/tasks/dcgan_performance_w128.json)


| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | training_update_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: five-word-joint

Continue this candidate's earliest confirmed passing five_word_joint_smoke_1800s checkpoint for 4,000 updates (600s calibrated wall-clock cap). Every scheduled generation and paired inverse-reconstruction check, including the exact restored state, must pass.

Explanation, interpretation and reproduction: [experiment readout](../axiom/axiom-v4-failure-analysis.md).

Forge declarations: [five_word_joint_hold_v2](../../configs/forge/tasks/five_word_joint_hold_v2.json), [five_word_joint_smoke_1800s](../../configs/forge/tasks/five_word_joint_smoke_1800s.json).

Declared Forge numerical gates and sampling:

[five_word_joint_hold_v2](../../configs/forge/tasks/five_word_joint_hold_v2.json)

| Metric | Required bound |
| --- | --- |
| sample_count | >= 1024 |
| quality_fraction | >= 0.95 |
| modes | == 5 |
| mass_tv | <= 0.1 |
| reconstruction_exact | == 1 |
| minimum_reconstruction_token_probability | >= 0.9 |

Execution guards: finite state = True; optimizer roles = generator, encoder, prior, discriminator; mechanism exercised = True; rng isolation = True; exact optimizer updates = False.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | generated_and_paired_reconstructed_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

[five_word_joint_smoke_1800s](../../configs/forge/tasks/five_word_joint_smoke_1800s.json)

| Metric | Required bound |
| --- | --- |
| sample_count | >= 1024 |
| quality_fraction | >= 0.95 |
| modes | == 5 |
| mass_tv | <= 0.1 |
| reconstruction_exact | == 1 |
| minimum_reconstruction_token_probability | >= 0.9 |

Execution guards: finite state = True; optimizer roles = generator, encoder, prior, discriminator; mechanism exercised = True; rng isolation = True; exact optimizer updates = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | generated_and_paired_reconstructed_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| five_word_joint_hold_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| five_word_joint_smoke_1800s | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| five_word_joint_smoke_1800s | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| five_word_joint_smoke_1800s | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [image-five-words-joint-ae](../toy_audit/api_contract/media/image-five-words-joint-ae.gif) | Generate the five equally likely canonical words with confident normalized token probabilities, and reconstruct each of the five matched inputs including underscore padding. Scope: Finite vocabulary apple/grape/lemon/melon/berry only. Joint BiGAN inverse reconstruction; no unseen words or natural-language generation. New API-policy variant, not reuse of historical EMA PASS. | ParticlePrior (sigma=0) | COMPLETE / PASS; 20001/20001 updates | ka2 / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: fl-law1-aniso-unequal-modes

Recover all 8 rotated 10:1 anisotropic Gaussian ellipses with 4:1 unequal mode weights under B_f < K streaming chart pressure, preserving per-mode covariance eigenvalue ratios and skewed mode masses.

Forge declarations: [fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json).

Declared Forge numerical gates and sampling:

[fl_law1_aniso_unequal_modes](../../configs/forge/tasks/fl_law1_aniso_unequal_modes.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| mode_recall | >= 1 |
| precision | >= 0.85 |
| mass_tv | <= 0.14 |
| min_cov_eig_ratio | >= 0.35 |
| max_cov_eig_ratio | <= 2.2 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law1-chart-smooth-and-atomic

Simultaneously pass sparse 12-particle k=3 undirected chord interpolation on a 270-deg curved arc (Arm A: endpoint_hq >= 0.85, interp_hq >= 0.80 at tol=0.18, interp_arc_bins >= 22, midpoint_novelty >= 0.20), 3D curved saddle barycentric interpolation (Arm C: saddle_bary_hq >= 0.72), and noisy 16-atom hex codebook recovery (Arm B: noisy_atom_recall >= 0.94, noisy_mass_tv <= 0.14).

Forge declarations: [fl_law1_chart_smooth_and_atomic](../../configs/forge/tasks/fl_law1_chart_smooth_and_atomic.json).

Declared Forge numerical gates and sampling:

[fl_law1_chart_smooth_and_atomic](../../configs/forge/tasks/fl_law1_chart_smooth_and_atomic.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| endpoint_hq | >= 0.85 |
| interp_hq | >= 0.8 |
| interp_arc_bins | >= 22 |
| midpoint_novelty | >= 0.2 |
| saddle_bary_hq | >= 0.72 |
| noisy_atom_recall | >= 0.94 |
| noisy_mass_tv | <= 0.14 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law1-highd-rank-d32-v2

Preserve full 32D intra-mode covariance rank (core_eig_min>=0.25) across all 5 Haar-rotated R^32 clusters with P=512 particles (>32 particles even on the 8% minority mode), without subspace collapse or sketch Jensen shrinkage.

Forge declarations: [fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json).

Declared Forge numerical gates and sampling:

[fl_law1_highd_rank_d32_v2](../../configs/forge/tasks/fl_law1_highd_rank_d32_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 5 |
| core_eig_min | >= 0.25 |
| precision | >= 0.85 |
| mass_tv | <= 0.14 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law1-noisy-atomic-codebook-v2

Capture all 64 non-hypercube hexagonal codebook atoms under sigma/Delta=0.02 Gaussian jitter and 8:1 Zipf mass skew with P=160 particles and prior.sigma=0.010 <= target_sigma (atom_recall>=0.96, mass_tv<=0.15, rms_nearest_dist<=0.08, outlier_rate<=0.10).

Forge declarations: [fl_law1_noisy_atomic_codebook_v2](../../configs/forge/tasks/fl_law1_noisy_atomic_codebook_v2.json).

Declared Forge numerical gates and sampling:

[fl_law1_noisy_atomic_codebook_v2](../../configs/forge/tasks/fl_law1_noisy_atomic_codebook_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| atom_recall | >= 0.96 |
| mass_tv | <= 0.15 |
| rms_nearest_dist | <= 0.08 |
| outlier_rate | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.01) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law1_noisy_atomic_codebook_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.01) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law1_noisy_atomic_codebook_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.01) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law1_noisy_atomic_codebook_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.01) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law2-deriv-gn-vit-sprites-v3

Learn 4-class 32x32 RGB sprites under a ResNet+GroupNorm + Patch-4 ViT critic while maintaining scale-equivariant whitened slopes in [1e-3, 4.0] and anchored logit gauge <= 1.0 (decoupled from mixed-AD penalty_grad_cos_ror, which is gated on fl_law2_deriv_smooth_vit).

Forge declarations: [fl_law2_deriv_gn_vit_sprites_v3](../../configs/forge/tasks/fl_law2_deriv_gn_vit_sprites_v3.json).

Declared Forge numerical gates and sampling:

[fl_law2_deriv_gn_vit_sprites_v3](../../configs/forge/tasks/fl_law2_deriv_gn_vit_sprites_v3.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| critic_grad_finite | == 1 |
| critic_whitened_slope_p99 | <= 4 |
| critic_whitened_slope_med | >= 0.001 |
| critic_logit_gauge_abs | <= 1 |
| mode_coverage | >= 1 |
| sprite_hq | >= 0.85 |
| template_rmse | <= 0.12 |
| mass_tv | <= 0.14 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law2-deriv-smooth-vit

Verify unbiased mixed-derivative critic-penalty parameter gradients (K=32 stateless penalty_grad_cos_ror >= 0.90) with finite, bounded whitened slopes in [1e-3, 4.0] and logit gauge <= 1.0 on a smooth SiLU ResNet+GroupNorm + Patch-4 ViT critic (decoupled from Law 2.1 sprite convergence).

Forge declarations: [fl_law2_deriv_smooth_vit](../../configs/forge/tasks/fl_law2_deriv_smooth_vit.json).

Declared Forge numerical gates and sampling:

[fl_law2_deriv_smooth_vit](../../configs/forge/tasks/fl_law2_deriv_smooth_vit.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| critic_grad_finite | == 1 |
| critic_whitened_slope_p99 | <= 4 |
| critic_whitened_slope_med | >= 0.001 |
| critic_logit_gauge_abs | <= 1 |
| penalty_grad_cos_ror | >= 0.9 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law2-dissip-codim1-v2

Converge onto a zero-thickness 2D circle (R=1.5) without mean-canceling radial harmonics or dead/exploding critics (normal_rms_tail <= 0.06, normal_harmonic_ptp <= 0.10, 1e-3 <= critic_whitened_slope_med, p99 <= 4.0, gauge <= 1.0).

Forge declarations: [fl_law2_dissip_codim1_v2](../../configs/forge/tasks/fl_law2_dissip_codim1_v2.json).

Declared Forge numerical gates and sampling:

[fl_law2_dissip_codim1_v2](../../configs/forge/tasks/fl_law2_dissip_codim1_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| normal_rms_tail | <= 0.06 |
| normal_harmonic_ptp | <= 0.1 |
| critic_whitened_slope_p99 | <= 4 |
| critic_whitened_slope_med | >= 0.001 |
| critic_logit_gauge_abs | <= 1 |
| manifold_mae | <= 0.06 |
| manifold_coverage | >= 0.9375 |
| angular_tv | <= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law2-groupnorm-and-vit-sprites-v2

Learn all 4 structured 32x32 RGB geometric sprite classes with crisp template fidelity and balanced mass using a compact ResNet+GroupNorm + Patch-4 ViT critic over a calibrated 1600-step budget.

Forge declarations: [fl_law2_groupnorm_and_vit_sprites_v2](../../configs/forge/tasks/fl_law2_groupnorm_and_vit_sprites_v2.json).

Declared Forge numerical gates and sampling:

[fl_law2_groupnorm_and_vit_sprites_v2](../../configs/forge/tasks/fl_law2_groupnorm_and_vit_sprites_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| critic_grad_finite | == 1 |
| mode_coverage | >= 1 |
| sprite_hq | >= 0.85 |
| template_rmse | <= 0.12 |
| mass_tv | <= 0.14 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law2-pure-adversarial-codim1

Converge smoothly onto a zero-thickness 1D circle embedded in R^2 (R=1.5, sigma_perp=0) without late-window normal-direction limit cycles or arc collapse.

Forge declarations: [fl_law2_pure_adversarial_codim1](../../configs/forge/tasks/fl_law2_pure_adversarial_codim1.json).

Declared Forge numerical gates and sampling:

[fl_law2_pure_adversarial_codim1](../../configs/forge/tasks/fl_law2_pure_adversarial_codim1.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| normal_orbit_r_tail | <= 0.06 |
| normal_orbit_ptp | <= 0.12 |
| manifold_mae | <= 0.06 |
| manifold_coverage | >= 0.9375 |
| angular_tv | <= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law2_pure_adversarial_codim1 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law2_pure_adversarial_codim1 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law2_pure_adversarial_codim1 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.05) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-bigan-continuous-inv

Learn a continuous 4-mode 2D joint BiGAN (G(z), E(x), D(x,z)) without discrete mode-center snapping (bigan_modes == 4, bigan_hq >= 0.88, bigan_recon_rmse <= 0.12).

Forge declarations: [fl_law3_bigan_continuous_inv](../../configs/forge/tasks/fl_law3_bigan_continuous_inv.json).

Declared Forge numerical gates and sampling:

[fl_law3_bigan_continuous_inv](../../configs/forge/tasks/fl_law3_bigan_continuous_inv.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| bigan_modes | == 4 |
| bigan_hq | >= 0.88 |
| bigan_recon_rmse | <= 0.12 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-cond-fiber-tail

Recover outer-5% conditional fiber mean and whitened residual covariance across 4 drifting strata under sparse-tail finite batches (alpha*B/T = 0.8 < 1; evaluated on >= 250 exact outer-5% tail contexts per stratum: cond_tail_mean_err <= 0.45, eig in [0.55, 1.55]).

Forge declarations: [fl_law3_cond_fiber_tail](../../configs/forge/tasks/fl_law3_cond_fiber_tail.json).

Declared Forge numerical gates and sampling:

[fl_law3_cond_fiber_tail](../../configs/forge/tasks/fl_law3_cond_fiber_tail.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| cond_tail_mean_err | <= 0.45 |
| cond_tail_eig_min | >= 0.55 |
| cond_tail_eig_max | <= 1.55 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-fiber-cond-and-bigan

Simultaneously recover outer-5% conditional fiber mean and covariance across 4 drifting strata (Arm A: cond_tail_mean_err <= 0.45, eig in [0.55, 1.55]) and continuous intra-mode round-trip reconstruction on a 4-mode joint BiGAN (Arm B: bigan_modes == 4, bigan_hq >= 0.88, bigan_recon_rmse <= 0.12).

Forge declarations: [fl_law3_fiber_cond_and_bigan](../../configs/forge/tasks/fl_law3_fiber_cond_and_bigan.json).

Declared Forge numerical gates and sampling:

[fl_law3_fiber_cond_and_bigan](../../configs/forge/tasks/fl_law3_fiber_cond_and_bigan.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| cond_tail_mean_err | <= 0.45 |
| cond_tail_eig_min | >= 0.55 |
| cond_tail_eig_max | <= 1.55 |
| bigan_modes | == 4 |
| bigan_hq | >= 0.88 |
| bigan_recon_rmse | <= 0.12 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-highd-orphan-d32-v2

Isolate Law 3A high-D non-local orphan transport in Haar-rotated R^32 (dim=32 > 16): recover all 5 modes including the distant 8% orphan with accurate unequal masses, precision >= 0.85, and non-collapsed canonical-plane covariance.

Forge declarations: [fl_law3_highd_orphan_d32_v2](../../configs/forge/tasks/fl_law3_highd_orphan_d32_v2.json).

Declared Forge numerical gates and sampling:

[fl_law3_highd_orphan_d32_v2](../../configs/forge/tasks/fl_law3_highd_orphan_d32_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 5 |
| orphan_recall | >= 0.5 |
| precision | >= 0.85 |
| mass_tv | <= 0.14 |
| canon_plane_eig_min | >= 0.25 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-metric-intrinsic-d64-v2

Recover a 5-mode multi-scale (4x widths) 6:1 unequal-mass intrinsic 2D mixture with a distant 8% orphan embedded via Haar Q in O(64) into R^64 plus 62D nuisance (5/5 modes, orphan_recall >= 0.50, intrinsic_hq >= 0.85, intrinsic_core_eig_min >= 0.30).

Forge declarations: [fl_law3_metric_intrinsic_d64_v2](../../configs/forge/tasks/fl_law3_metric_intrinsic_d64_v2.json).

Declared Forge numerical gates and sampling:

[fl_law3_metric_intrinsic_d64_v2](../../configs/forge/tasks/fl_law3_metric_intrinsic_d64_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 5 |
| orphan_recall | >= 0.5 |
| intrinsic_hq | >= 0.85 |
| intrinsic_core_eig_min | >= 0.3 |
| mass_tv | <= 0.14 |
| nuisance_rms_ratio | >= 0.6 |
| nuisance_rms_ratio | <= 1.5 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-metric-orphan-d32-v3

Recover all 4 multi-scale core clusters (core_scale_ratio_err <= 0.45) and distant 8% orphan cluster (orphan_recall >= 0.50) in Haar-rotated R^32 without conflating P=256 full-32D Law-1.1 rank capacity.

Forge declarations: [fl_law3_metric_orphan_d32_v3](../../configs/forge/tasks/fl_law3_metric_orphan_d32_v3.json).

Declared Forge numerical gates and sampling:

[fl_law3_metric_orphan_d32_v3](../../configs/forge/tasks/fl_law3_metric_orphan_d32_v3.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 5 |
| orphan_recall | >= 0.5 |
| precision | >= 0.85 |
| mass_tv | <= 0.14 |
| core_scale_ratio_err | <= 0.45 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law3-obs-indep-mask-v2

Recover an 8D full-spark lifted 4-mode Gaussian mixture observed only through independent 4-of-8 block masks (M_1 _\|_ M_2, p=0.50) via unmodified GANTrainer without 0.50*E[Y] shrinkage collapse (4/4 modes, hq >= 0.85, var_ratio_err <= 0.20, center_shrinkage_err <= 0.12).

Forge declarations: [fl_law3_obs_indep_mask_v2](../../configs/forge/tasks/fl_law3_obs_indep_mask_v2.json).

Declared Forge numerical gates and sampling:

[fl_law3_obs_indep_mask_v2](../../configs/forge/tasks/fl_law3_obs_indep_mask_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 4 |
| hq | >= 0.85 |
| mass_tv | <= 0.14 |
| off_plane_rms | <= 0.08 |
| var_ratio_err | <= 0.2 |
| center_shrinkage_err | <= 0.12 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law41-trust-rare1pct-tanh

Learn a 2D 5-mode mixture with 4 major modes (99% mass) and 1 separated 1% minority mode near the saturating 3*tanh rail (5/5 modes, rare_mode_recall >= 0.45, precision >= 0.85, mass_tv <= 0.10).

Forge declarations: [fl_law41_trust_rare1pct_tanh](../../configs/forge/tasks/fl_law41_trust_rare1pct_tanh.json).

Declared Forge numerical gates and sampling:

[fl_law41_trust_rare1pct_tanh](../../configs/forge/tasks/fl_law41_trust_rare1pct_tanh.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 5 |
| rare_mode_recall | >= 0.45 |
| precision | >= 0.85 |
| mass_tv | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law41_trust_rare1pct_tanh | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law41_trust_rare1pct_tanh | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law41_trust_rare1pct_tanh | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law42-deep-resbn-and-conv1x1-v2

Learn a 64-mode R^128 Gaussian mixture on an 8-block ResBN trunk (sw1 <= 0.10, var_ratio_err <= 0.25) with matching generated output quality on its isomorphic 4D Conv2d 1x1 twin (conv1x1_sw1 <= 0.10, abs(conv1x1_sw1 - sw1) <= 0.015).

Forge declarations: [fl_law42_deep_resbn_and_conv1x1_v2](../../configs/forge/tasks/fl_law42_deep_resbn_and_conv1x1_v2.json).

Declared Forge numerical gates and sampling:

[fl_law42_deep_resbn_and_conv1x1_v2](../../configs/forge/tasks/fl_law42_deep_resbn_and_conv1x1_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| sw1 | <= 0.1 |
| var_ratio_err | <= 0.25 |
| conv1x1_sw1 | <= 0.1 |
| conv1x1_sw1_abs_diff | <= 0.015 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law42-swap-deep-critic-16l

Learn an 8-mode 2D Gaussian ring (8/8 modes, hq >= 0.85, mass_tv <= 0.12, valley_fraction <= 0.05) when depth asymmetry is inverted onto a deep 16L skip-free LeakyReLU critic.

Forge declarations: [fl_law42_swap_deep_critic_16l](../../configs/forge/tasks/fl_law42_swap_deep_critic_16l.json).

Declared Forge numerical gates and sampling:

[fl_law42_swap_deep_critic_16l](../../configs/forge/tasks/fl_law42_swap_deep_critic_16l.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 8 |
| hq | >= 0.85 |
| mass_tv | <= 0.12 |
| valley_fraction | <= 0.05 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law42_swap_deep_critic_16l | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law42_swap_deep_critic_16l | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law42_swap_deep_critic_16l | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law44-two-scale-stationary

Independently converge to all 4 modes on two stationary 2D mixtures separated by 9 orders of magnitude in coordinate scale (s_low = 1e-5 and s_high = 1e4) with zero mid-run shocks or rotations under one unchanged global recipe (low/high modes == 4, hq >= 0.85, sw1 <= 0.25, mass_tv <= 0.15).

Forge declarations: [fl_law44_two_scale_stationary](../../configs/forge/tasks/fl_law44_two_scale_stationary.json).

Declared Forge numerical gates and sampling:

[fl_law44_two_scale_stationary](../../configs/forge/tasks/fl_law44_two_scale_stationary.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| low_modes | == 4 |
| low_hq | >= 0.85 |
| low_sw1 | <= 0.25 |
| low_mass_tv | <= 0.15 |
| high_modes | == 4 |
| high_hq | >= 0.85 |
| high_sw1 | <= 0.25 |
| high_mass_tv | <= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law44_two_scale_stationary | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law44_two_scale_stationary | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.08) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law44_two_scale_stationary | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.08) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-bn-conv-stability

Converge a 4-class 16x16x3 RGB Radford BN-DCGAN (width=128) without BatchNorm step-ratio overdrive or logit-margin runaway (4/4 modes, bn_conv_hq >= 0.85, bn_conv_mass_tv <= 0.14, critic margin in [-5, 10]).

Forge declarations: [fl_law4_bn_conv_stability](../../configs/forge/tasks/fl_law4_bn_conv_stability.json).

Declared Forge numerical gates and sampling:

[fl_law4_bn_conv_stability](../../configs/forge/tasks/fl_law4_bn_conv_stability.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| bn_conv_modes | == 4 |
| bn_conv_hq | >= 0.85 |
| bn_conv_mass_tv | <= 0.14 |
| bn_conv_margin_in_band | == 1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-cond-resbn-conv1x1-v3

Learn a 64-mode R^32 Gaussian mixture on an 8-block ResBN trunk at width=32 (exact FP32 parity on both 2D Linear and 4D Conv2d 1x1 twins: sw1 <= 0.10, var_ratio_err <= 0.25, conv1x1_sw1 <= 0.10, \|conv1x1_sw1 - sw1\| <= 0.015).

Forge declarations: [fl_law4_cond_resbn_conv1x1_v3](../../configs/forge/tasks/fl_law4_cond_resbn_conv1x1_v3.json).

Declared Forge numerical gates and sampling:

[fl_law4_cond_resbn_conv1x1_v3](../../configs/forge/tasks/fl_law4_cond_resbn_conv1x1_v3.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| sw1 | <= 0.1 |
| var_ratio_err | <= 0.25 |
| conv1x1_sw1 | <= 0.1 |
| conv1x1_sw1_abs_diff | <= 0.015 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-cond-scale-shock-and-nvfp4

Achieve scale-equivariant convergence across a 1e7x coordinate span (1e-4 vs 1e+3 with scale-matched ScaledOutputGenerator init: 4/4 modes, hq >= 0.85, scale_sw1_parity <= 0.08) and learn N(2, 0.5^2) under software-reference 4-bit NVFP4 linear layers (ks <= 0.08).

Forge declarations: [fl_law4_cond_scale_shock_and_nvfp4](../../configs/forge/tasks/fl_law4_cond_scale_shock_and_nvfp4.json).

Declared Forge numerical gates and sampling:

[fl_law4_cond_scale_shock_and_nvfp4](../../configs/forge/tasks/fl_law4_cond_scale_shock_and_nvfp4.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| low_scale_modes | == 4 |
| low_scale_hq | >= 0.85 |
| high_scale_modes | == 4 |
| high_scale_hq | >= 0.85 |
| scale_sw1_parity | <= 0.08 |
| nvfp4_ks | <= 0.08 |
| nvfp4_std_ratio | >= 0.85 |
| nvfp4_std_ratio | <= 1.2 |
| nvfp4_mean_err | <= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-cond-swap-deep-critic-v2

Learn an 8-mode 2D ring (8/8 modes, hq >= 0.85, mass_tv <= 0.12, valley_fraction <= 0.05) with a deep 16L skip-free critic while proving the critic itself achieved core-vs-valley separation during training (peak_critic_valley_auc >= 0.85), closing the dead-critic loophole without penalizing Bayes-Nash D* -> const decay at convergence.

Forge declarations: [fl_law4_cond_swap_deep_critic_v2](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v2.json).

Declared Forge numerical gates and sampling:

[fl_law4_cond_swap_deep_critic_v2](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v2.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 8 |
| hq | >= 0.85 |
| mass_tv | <= 0.12 |
| valley_fraction | <= 0.05 |
| peak_critic_valley_auc | >= 0.85 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-cond-swap-deep-critic-v3

Learn an 8-mode 2D ring with a 3L G + 16L skip-free critic (8/8 modes, hq >= 0.90, mass_tv <= 0.12, valley_fraction <= 0.05) while independently proving the identical 16L skip-free critic architecture separates ring modes from same-radius angular-valley negatives on a paired critic-only arm (valley_arm_critic_auc >= 0.85), decoupling deep-critic conditioning from fast Law-1 generator convergence.

Forge declarations: [fl_law4_cond_swap_deep_critic_v3](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v3.json).

Declared Forge numerical gates and sampling:

[fl_law4_cond_swap_deep_critic_v3](../../configs/forge/tasks/fl_law4_cond_swap_deep_critic_v3.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 8 |
| hq | >= 0.9 |
| mass_tv | <= 0.12 |
| valley_fraction | <= 0.05 |
| valley_arm_critic_auc | >= 0.85 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-narrow-trust-kreiss

Recover all 4 major modes plus a 1% rare saturated-tanh rail mode at (0, 2.94) under a 16x narrow-G (width=64, 3*tanh) vs wide-D (width=256) Kreiss mismatch (5/5 modes, narrow_rare_recall >= 0.45, narrow_mass_tv <= 0.12).

Forge declarations: [fl_law4_narrow_trust_kreiss](../../configs/forge/tasks/fl_law4_narrow_trust_kreiss.json).

Declared Forge numerical gates and sampling:

[fl_law4_narrow_trust_kreiss](../../configs/forge/tasks/fl_law4_narrow_trust_kreiss.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| narrow_modes | == 5 |
| narrow_rare_recall | >= 0.45 |
| narrow_mass_tv | <= 0.12 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law4-realize-width-trust-kreiss

Simultaneously recover a 1% rare rail mode under a 16x narrow-G/wide-D Kreiss mismatch (Arm A: 5/5 modes, rare_recall >= 0.45, mass_tv <= 0.12) and converge a 4-class 16x16x3 Radford BN-DCGAN with bounded critic margin (Arm B: 4/4 modes, hq >= 0.85, margin in [-5, 10]).

Forge declarations: [fl_law4_realize_width_trust_kreiss](../../configs/forge/tasks/fl_law4_realize_width_trust_kreiss.json).

Declared Forge numerical gates and sampling:

[fl_law4_realize_width_trust_kreiss](../../configs/forge/tasks/fl_law4_realize_width_trust_kreiss.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| narrow_modes | == 5 |
| narrow_rare_recall | >= 0.45 |
| narrow_mass_tv | <= 0.12 |
| bn_conv_modes | == 4 |
| bn_conv_hq | >= 0.85 |
| bn_conv_mass_tv | <= 0.14 |
| bn_conv_margin_in_band | == 1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law5-energy-action-frontier

Converge rapidly on a 25-mode 5x5 Gaussian grid (25/25 modes, hq >= 0.90, mass_tv <= 0.12, first_pass_step_fraction <= 0.60) while keeping 64x64x3 Conv2d optimizer state bandwidth <= 8.0 B/param and recording cohort-isolated NVML J-to-PASS telemetry.

Forge declarations: [fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json).

Declared Forge numerical gates and sampling:

[fl_law5_energy_action_frontier](../../configs/forge/tasks/fl_law5_energy_action_frontier.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 25 |
| hq | >= 0.9 |
| mass_tv | <= 0.12 |
| first_pass_step_fraction | <= 0.6 |
| conv_opt_state_bytes_per_param | <= 8 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law5a-masked-obs-recovery

Recover a complete 4D full-spark Hadamard-lifted 4-mode Gaussian mixture using ONLY 3-of-4 leave-one-sensor-out masked observations (y * m, m) during training (4/4 modes, hq >= 0.85, mass_tv <= 0.14, off_plane_rms <= 0.08, var_ratio_err <= 0.25).

Forge declarations: [fl_law5a_masked_obs_recovery](../../configs/forge/tasks/fl_law5a_masked_obs_recovery.json).

Declared Forge numerical gates and sampling:

[fl_law5a_masked_obs_recovery](../../configs/forge/tasks/fl_law5a_masked_obs_recovery.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 4 |
| hq | >= 0.85 |
| mass_tv | <= 0.14 |
| off_plane_rms | <= 0.08 |
| var_ratio_err | <= 0.25 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law5a_masked_obs_recovery | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.05) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law5a_masked_obs_recovery | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law5a_masked_obs_recovery | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.05) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: fl-law5b-intrinsic-subspace-d64

Recover all 4 modes of a 2D corner Gaussian (sigma_int=0.08) Haar-embedded into R^64 with 62D isotropic orthogonal nuisance noise (sigma_nuis=0.05) without ambient-dimension collapse (4/4 modes, intrinsic_hq >= 0.85, mass_tv <= 0.14, intrinsic_sw1 <= 0.20, nuisance_rms_ratio in [0.50, 1.60]).

Forge declarations: [fl_law5b_intrinsic_subspace_d64](../../configs/forge/tasks/fl_law5b_intrinsic_subspace_d64.json).

Declared Forge numerical gates and sampling:

[fl_law5b_intrinsic_subspace_d64](../../configs/forge/tasks/fl_law5b_intrinsic_subspace_d64.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 4 |
| intrinsic_hq | >= 0.85 |
| mass_tv | <= 0.14 |
| intrinsic_sw1 | <= 0.2 |
| nuisance_rms_ratio | >= 0.5 |
| nuisance_rms_ratio | <= 1.6 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| fl_law5b_intrinsic_subspace_d64 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| fl_law5b_intrinsic_subspace_d64 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| fl_law5b_intrinsic_subspace_d64 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.05) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: functional-trust-trajectory

Measure realized function steps and finite impulse amplification through eight updates in matched and imbalanced critic widths.

Explanation, interpretation and reproduction: [experiment readout](functional-trust/README.md).

Forge declarations: [functional_trust_trajectory](../../configs/forge/tasks/functional_trust_trajectory.json).

Declared Forge numerical gates and sampling:

[functional_trust_trajectory](../../configs/forge/tasks/functional_trust_trajectory.json)

| Metric | Required bound |
| --- | --- |
| peak_impulse_gain | <= 2 |
| horizon_impulse_gain | <= 1.5 |
| peak_realized_rms | <= 0.5 |
| peak_realized_over_jvp | <= 2 |
| min_player_peak_motion | >= 1e-06 |

At least 1 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | fixed_initial_prior_and_target_feature_panels |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: gaussian1d-acquisition

Sustained 1D Gaussian acquisition and settling on N(2, 0.5^2) over 1,000 updates (MoG prior sigma=0.1): require the final 5 consecutive scheduled observations (out of 24) and live endpoint to satisfy full location, width, and CDF bounds (mean_error_sigma <= 0.2, 0.8 <= std_ratio <= 1.2, cdf_ks <= 0.05), eliminating transient single-check passes and 48x training_digest overhead.

Forge declarations: [gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json).

Declared Forge numerical gates and sampling:

[gaussian1d_smoke_v2](../../configs/forge/tasks/gaussian1d_smoke_v2.json)

| Metric | Required bound |
| --- | --- |
| sample_count | >= 4096 |
| finite_fraction | == 1 |
| mean_error_sigma | <= 0.2 |
| std_ratio | >= 0.8 |
| std_ratio | <= 1.2 |
| cdf_ks | <= 0.05 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; mechanism exercised = True; exact optimizer updates = True; optimizer roles = generator, discriminator, prior.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| gaussian1d_smoke_v2 | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| gaussian1d_smoke_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: global-minima-algebraic-net

Converge an unmodified GANTrainer with a provably minimal 42-parameter 2-layer ReLU generator (Linear(2,4)->ReLU->Linear(4,6)) to the exact zero-error global minimum of X = (u1, u2, u1+u2, max(u1,u2), min(u1,u2), \|u1-u2\|) for u ~ N(0, I_2) across five final clean live checks.

Forge declarations: [global_minima_algebraic_net](../../configs/forge/tasks/global_minima_algebraic_net.json).

Declared Forge numerical gates and sampling:

[global_minima_algebraic_net](../../configs/forge/tasks/global_minima_algebraic_net.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| algebraic_rms_err | <= 0.06 |
| algebraic_p99_err | <= 0.18 |
| input_mean_err | <= 0.12 |
| input_cov_err | <= 0.25 |
| input_sw1 | <= 0.12 |
| quadrant_mass_tv | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: global-minima-lp-polytope

Converge an unmodified GANTrainer to the exact HiGHS-verified LP solution manifold X = (c, argmin_{Ax<=b} c^T x) in R^4 over a strictly convex asymmetric 6-vertex polytope with near-zero primal feasibility violation, near-zero LP optimality gap, crisp 6/6 vertex recovery, and accurate normal-cone mass TV across five final clean live checks.

Forge declarations: [global_minima_lp_polytope](../../configs/forge/tasks/global_minima_lp_polytope.json).

Declared Forge numerical gates and sampling:

[global_minima_lp_polytope](../../configs/forge/tasks/global_minima_lp_polytope.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| cost_norm_rms_err | <= 0.08 |
| cost_angle_ks | <= 0.08 |
| lp_feas_violation_mean | <= 0.04 |
| lp_feas_violation_p95 | <= 0.12 |
| lp_abs_opt_gap_mean | <= 0.06 |
| lp_vertex_rms_err | <= 0.15 |
| vertices_covered | == 6 |
| vertex_mass_tv | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: grid100

Calibrated 10,000-step accuracy budget for the 16-layer MLP Grid100 architecture (replaces the tight 7k horizon for steady-state accuracy while preserving grid100_mlp16 at 7,000 steps as the deep-16L speed diagnostic).

Forge declarations: [grid100](../../configs/forge/tasks/grid100.json), [grid100_14k](../../configs/forge/tasks/grid100_14k.json), [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json), [grid100_res16_scaled_tanh_v2](../../configs/forge/tasks/grid100_res16_scaled_tanh_v2.json), [grid100_res16_tanh](../../configs/forge/tasks/grid100_res16_tanh.json).

Declared Forge numerical gates and sampling:

[grid100](../../configs/forge/tasks/grid100.json), [grid100_14k](../../configs/forge/tasks/grid100_14k.json), [grid100_mlp16_10k](../../configs/forge/tasks/grid100_mlp16_10k.json), [grid100_res16_tanh](../../configs/forge/tasks/grid100_res16_tanh.json)

| Metric | Required bound |
| --- | --- |
| coverage.min_samples | >= 20000 |
| coverage.min_modes | >= 100 |
| coverage.min_hq_mode_mass | >= 0.005 |
| coverage.min_precision | >= 0.75 |
| coverage.max_mass_tv | <= 0.1 |
| coverage.max_mode_mass | <= 0.02 |
| coverage.min_cov_eig_ratio | >= 0.4 |
| coverage.max_cov_eig_ratio | <= 1.7 |
| coverage.min_radial_median_ratio | >= 0.65 |
| coverage.max_radial_median_ratio | <= 1.4 |
| coverage.all_finite | == True |
| accuracy.mass_tv | <= 0.06 |
| accuracy.center_rms_sigma | <= 0.2 |
| accuracy.abs_cov_trace_bias | <= 0.1 |
| accuracy.radial_ks | <= 0.04 |

At least 5 consecutive passing terminal observations.
Both sustained coverage and independent holdout accuracy must pass.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

[grid100_res16_scaled_tanh_v2](../../configs/forge/tasks/grid100_res16_scaled_tanh_v2.json)

| Metric | Required bound |
| --- | --- |
| coverage.min_samples | >= 20000 |
| coverage.min_modes | >= 100 |
| coverage.min_hq_mode_mass | >= 0.005 |
| coverage.min_precision | >= 0.75 |
| coverage.max_mass_tv | <= 0.1 |
| coverage.max_mode_mass | <= 0.02 |
| coverage.min_cov_eig_ratio | >= 0.4 |
| coverage.max_cov_eig_ratio | <= 1.7 |
| coverage.min_radial_median_ratio | >= 0.65 |
| coverage.max_radial_median_ratio | <= 1.4 |
| coverage.all_finite | == True |
| accuracy.mass_tv | <= 0.06 |
| accuracy.center_rms_sigma | <= 0.2 |
| accuracy.abs_cov_trace_bias | <= 0.1 |
| accuracy.radial_ks | <= 0.04 |

At least 5 consecutive passing terminal observations.
Both sustained coverage and independent holdout accuracy must pass.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| grid100 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| grid100 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| grid100 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |
| grid100_14k | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| grid100_14k | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-grid100](../toy_audit/api_contract/media/api-grid100.gif) | Recover all 100 equal-weight Gaussian modes, their mass and local width, including independent density-fidelity bounds. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / PASS; 7000/7000 updates | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: grid25-energy-to-quality

Confirm sustained clean 25-mode quality by update 250 within 6,000 gross GPU J on an RTX A6000. Record confirmation by 209 as the secondary target on the same complete 1,000-update run.

Explanation, interpretation and reproduction: [experiment readout](grid25-energy/README.md).

Forge declarations: [grid25_convergence_efficiency](../../configs/forge/tasks/grid25_convergence_efficiency.json), [grid25_energy_to_quality](../../configs/forge/tasks/grid25_energy_to_quality.json).

Declared Forge numerical gates and sampling:

[grid25_convergence_efficiency](../../configs/forge/tasks/grid25_convergence_efficiency.json)

| Metric | Required bound |
| --- | --- |
| sustained_quality | == 1 |
| gross_joules_to_quality | <= 6000 |
| confirmation_step | <= 250 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

[grid25_energy_to_quality](../../configs/forge/tasks/grid25_energy_to_quality.json)

| Metric | Required bound |
| --- | --- |
| sustained_quality | == 1 |
| gross_joules_to_quality | <= 6000 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: img-bars4

Recipe-owned prior (recipe_owned_v1) architectural transfer variant of img_bars4 using nearest-neighbor residual-upsample Conv2d blocks (width=16) on 8x8 four-bar images; migrates archived img_bars4_residual16 off legacy prior_contract=None.

Forge declarations: [img_bars4](../../configs/forge/tasks/img_bars4.json), [img_bars4_residual16_v2](../../configs/forge/tasks/img_bars4_residual16_v2.json).

Declared Forge numerical gates and sampling:

[img_bars4](../../configs/forge/tasks/img_bars4.json), [img_bars4_residual16_v2](../../configs/forge/tasks/img_bars4_residual16_v2.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 4 |
| hq | >= 0.9 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| img_bars4 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| img_bars4 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| img_bars4 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [image-develop-img_bars4-residual_upsample16](../toy_audit/api_contract/media/image-develop-img_bars4-residual_upsample16.gif) | Recover all four horizontal/vertical bar positions with sharp pixel fidelity and balanced output mass. Scope: Recover all four horizontal/vertical bar positions with sharp pixel fidelity and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 600/600 updates; distribution_tv, finite_template_tv, last 5 post-update metric observations do not all pass | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [image-develop-img_bars4-source-transpose12](../toy_audit/api_contract/media/image-develop-img_bars4-source-transpose12.gif) | Recover all four horizontal/vertical bar positions with sharp pixel fidelity and balanced output mass. Scope: Recover all four horizontal/vertical bar positions with sharp pixel fidelity and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 600/600 updates; distribution_tv, finite_template_tv, modes, last 5 post-update metric observations do not all pass | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: img-blobs4

Healthy location transfer: four small corner patches test localized quality and coverage.

Forge declarations: [img_blobs4](../../configs/forge/tasks/img_blobs4.json).

Declared Forge numerical gates and sampling:

[img_blobs4](../../configs/forge/tasks/img_blobs4.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 4 |
| hq | >= 0.9 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| img_blobs4 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| img_blobs4 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| img_blobs4 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [image-develop-img_blobs4-residual_upsample16](../toy_audit/api_contract/media/image-develop-img_blobs4-residual_upsample16.gif) | Recover four localized 2x2 corner patches with correct position, pixel fidelity and balanced output mass. Scope: Recover four localized 2x2 corner patches with correct position, pixel fidelity and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / PASS; 600/600 updates | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [image-develop-img_blobs4-source-transpose12](../toy_audit/api_contract/media/image-develop-img_blobs4-source-transpose12.gif) | Recover four localized 2x2 corner patches with correct position, pixel fidelity and balanced output mass. Scope: Recover four localized 2x2 corner patches with correct position, pixel fidelity and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 600/600 updates; distribution_tv, finite_template_tv, hq, modes, last 5 post-update metric observations do not all pass | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: img-intensity2

Healthy photometric transfer: two patch intensities require intensity fidelity as well as support coverage.

Forge declarations: [img_intensity2](../../configs/forge/tasks/img_intensity2.json).

Declared Forge numerical gates and sampling:

[img_intensity2](../../configs/forge/tasks/img_intensity2.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 2 |
| hq | >= 0.9 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| img_intensity2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| img_intensity2 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| img_intensity2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [image-develop-img_intensity2-residual_upsample16](../toy_audit/api_contract/media/image-develop-img_intensity2-residual_upsample16.gif) | Recover both center-patch intensities (0.35 and 0.85) with correct brightness and balanced output mass. Scope: Recover both center-patch intensities (0.35 and 0.85) with correct brightness and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / PASS; 600/600 updates | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [image-develop-img_intensity2-source-transpose12](../toy_audit/api_contract/media/image-develop-img_intensity2-source-transpose12.gif) | Recover both center-patch intensities (0.35 and 0.85) with correct brightness and balanced output mass. Scope: Recover both center-patch intensities (0.35 and 0.85) with correct brightness and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / PASS; 600/600 updates | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: img-stripes2

Healthy orientation transfer: two distinct stripe orientations with an adequately sized convolutional GAN.

Forge declarations: [img_stripes2](../../configs/forge/tasks/img_stripes2.json).

Declared Forge numerical gates and sampling:

[img_stripes2](../../configs/forge/tasks/img_stripes2.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 2 |
| hq | >= 0.9 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| img_stripes2 | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [EMPF](../../configs/forge/ideas/empf-v8.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| img_stripes2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [image-develop-img_stripes2-residual_upsample16](../toy_audit/api_contract/media/image-develop-img_stripes2-residual_upsample16.gif) | Recover both centered horizontal and vertical stripes with pixel contrast and balanced output mass. Scope: Recover both centered horizontal and vertical stripes with pixel contrast and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / PASS; 600/600 updates | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [image-develop-img_stripes2-source-transpose12](../toy_audit/api_contract/media/image-develop-img_stripes2-source-transpose12.gif) | Recover both centered horizontal and vertical stripes with pixel contrast and balanced output mass. Scope: Recover both centered horizontal and vertical stripes with pixel contrast and balanced output mass. | ParticlePrior (sigma=0) | COMPLETE / PASS; 600/600 updates | atlas / cpu / 39eff89a9223 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: interp-img-patch-shift

Learn 16 zero-sigma ParticlePrior codes on continuous 1x8x8 single-patch images without MoG smoothing so unseen latent k-NN chords translate one sharp unit-peak patch (peak>=0.78, rmse<=0.10) instead of double-exposed 0.5 ghosts.

Explanation, interpretation and reproduction: [experiment readout](particle-interpolation-stretch/README.md).

Forge declarations: [interp_img_patch_shift](../../configs/forge/tasks/interp_img_patch_shift.json).

Declared Forge numerical gates and sampling:

[interp_img_patch_shift](../../configs/forge/tasks/interp_img_patch_shift.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| endpoint_rmse | <= 0.09 |
| interp_rmse | <= 0.1 |
| interp_peak | >= 0.78 |
| quadrant_coverage | == 4 |
| midpoint_novelty | >= 0.18 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| interp_img_patch_shift | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| interp_img_patch_shift | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| interp_img_patch_shift | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-interp-img-patch-shift](../toy_audit/api_contract/interpolation/media/api-interp-img-patch-shift.gif) | Learn 16 zero-sigma ParticlePrior codes on continuous 8x8 single-patch images so unseen latent k-NN chords translate one sharp bright patch (peak>=0.78, rmse<=0.10) instead of double-exposed 0.5 ghosts. Scope: Public API stretch variant: zero-sigma ParticlePrior image latent interpolation | ParticlePrior (sigma=0) | COMPLETE / PASS; 800/800 updates | atlas / unrecorded / 6e617abd2d29 | [definition](../toy_audit/api_contract/interpolation/publication.json); [readout](../toy_audit/api_contract/interpolation/publication.json); [recipe and provenance](../toy_audit/api_contract/interpolation/publication.json) |

### Experiment: interp-paired-arc

Follow the oriented circular arc between each pair of generated endpoints at eight equal intervals.

Explanation, interpretation and reproduction: [experiment readout](paired-arc/README.md).

Forge declarations: [interp_paired_arc](../../configs/forge/tasks/interp_paired_arc.json).

Declared Forge numerical gates and sampling:

[interp_paired_arc](../../configs/forge/tasks/interp_paired_arc.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| endpoint_hq | >= 0.85 |
| endpoint_bins | >= 10 |
| wide_pair_count | >= 24 |
| max_paired_position_error | <= 0.16 |
| max_paired_step_error | <= 0.16 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_and_paired_latent_paths_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: interp-saddle-barycentric

Learn 32 zero-sigma ParticlePrior locations on a non-harmonic curved 3D saddle sheet without MoG smoothing over 1000 steps so unseen 2D latent k-NN triangle barycenters remain on the curved surface (mae<=0.09, hq>=0.72) without Voronoi snapping.

Explanation, interpretation and reproduction: [experiment readout](particle-interpolation-stretch/README.md).

Forge declarations: [interp_saddle_barycentric](../../configs/forge/tasks/interp_saddle_barycentric.json).

Declared Forge numerical gates and sampling:

[interp_saddle_barycentric](../../configs/forge/tasks/interp_saddle_barycentric.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| endpoint_surface_mae | <= 0.08 |
| barycenter_surface_mae | <= 0.09 |
| barycenter_hq | >= 0.72 |
| xy_bins_covered | >= 12 |
| barycenter_novelty | >= 0.18 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| interp_saddle_barycentric | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| interp_saddle_barycentric | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| interp_saddle_barycentric | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-interp-saddle-barycentric](../toy_audit/api_contract/interpolation/media/api-interp-saddle-barycentric.gif) | Learn 24 zero-sigma ParticlePrior locations on a non-harmonic 3D saddle surface so unseen 2D latent k-NN triangle barycenters stay on the curved surface (mae<=0.09, hq>=0.78) without snapping. Scope: Public API stretch variant: zero-sigma ParticlePrior 2D simplex barycenter interpolation | ParticlePrior (sigma=0) | COMPLETE / FAIL; 800/800 updates | atlas / unrecorded / 6e617abd2d29 | [definition](../toy_audit/api_contract/interpolation/publication.json); [readout](../toy_audit/api_contract/interpolation/publication.json); [recipe and provenance](../toy_audit/api_contract/interpolation/publication.json) |

### Experiment: interp-sparse-arc

Learn 16 zero-sigma ParticlePrior locations on a 270-degree 2D circular arc (R=2.0, sigma=0.03) without MoG smoothing over 900 steps so unseen latent k-NN chords remain on the curved manifold, cover >=22/32 arc bins, and progress smoothly without Voronoi snapping.

Explanation, interpretation and reproduction: [experiment readout](particle-interpolation-stretch/README.md).

Forge declarations: [interp_sparse_arc](../../configs/forge/tasks/interp_sparse_arc.json).

Declared Forge numerical gates and sampling:

[interp_sparse_arc](../../configs/forge/tasks/interp_sparse_arc.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| endpoint_hq | >= 0.85 |
| interp_hq | >= 0.8 |
| interp_arc_bins | >= 22 |
| midpoint_novelty | >= 0.2 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | enumerated_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| interp_sparse_arc | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [EMPF](../../configs/forge/ideas/empf-v8.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| interp_sparse_arc | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-interp-sparse-arc](../toy_audit/api_contract/interpolation/media/api-interp-sparse-arc.gif) | Learn 12 zero-sigma ParticlePrior locations on a 270-degree circular arc (R=2.0, sigma=0.03) so unseen latent k-NN chords stay on the curved arc, bridge >=22/32 angular bins, and avoid Voronoi snapping. Scope: Public API stretch variant: zero-sigma ParticlePrior latent chord interpolation | ParticlePrior (sigma=0) | COMPLETE / FAIL; 600/600 updates | atlas / unrecorded / 6e617abd2d29 | [definition](../toy_audit/api_contract/interpolation/publication.json); [readout](../toy_audit/api_contract/interpolation/publication.json); [recipe and provenance](../toy_audit/api_contract/interpolation/publication.json) |

### Experiment: matched-hex-codebook-noise

Recover the same atoms and Zipf masses at both observation-noise endpoints.

Explanation, interpretation and reproduction: [experiment readout](matched-codebook-noise/README.md).

Forge declarations: [matched_hex_codebook_noise](../../configs/forge/tasks/matched_hex_codebook_noise.json).

Declared Forge numerical gates and sampling:

[matched_hex_codebook_noise](../../configs/forge/tasks/matched_hex_codebook_noise.json)

| Metric | Required bound |
| --- | --- |
| min_finite_fraction | == 1 |
| shared_atom_recall | >= 0.96 |
| max_mass_tv | <= 0.15 |
| cross_endpoint_mass_tv | <= 0.1 |
| max_rms_nearest_dist | <= 0.08 |
| max_outlier_rate | <= 0.1 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.01) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: mixed-derivative-r1r2

Does the full derivative of the public R1/R2 critic penalty match its mathematical gradient in direction and magnitude on actual training pairs?

Explanation, interpretation and reproduction: [experiment readout](mixed-derivative-fidelity/README.md).

Forge declarations: [mixed_derivative_r1r2](../../configs/forge/tasks/mixed_derivative_r1r2.json).

Declared Forge numerical gates and sampling:

[mixed_derivative_r1r2](../../configs/forge/tasks/mixed_derivative_r1r2.json)

| Metric | Required bound |
| --- | --- |
| gradient_cosine | >= 0.999 |
| gradient_norm_ratio | >= 0.99 |
| gradient_norm_ratio | <= 1.01 |
| relative_gradient_error | <= 0.005 |

At least 3 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.05) |
| Sampling law | training_update_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: mode-hold

Standalone 8-mode 2D Gaussian ring long-horizon endurance task: runs from scratch uninterrupted up to 7,500 updates through the full dense ConvergenceGate (start_step=1200, 200 confirmation checks, 4800 settling budget, 1200 hold budget) plus 300 immediate extension checks without requiring a separate ring_hold or mode_hold prerequisite.

Forge declarations: [ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json).

Declared Forge numerical gates and sampling:

[ring_extension_v2](../../configs/forge/tasks/ring_extension_v2.json)

| Metric | Required bound |
| --- | --- |
| modes | == 8 |
| hq | >= 0.9 |
| hq | <= 1 |

Confirmation checks: 200.
Hold updates: 1200.
Extension updates: 300.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ring_extension_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| ring_extension_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| ring_extension_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-ring8-acquire](../toy_audit/api_contract/media/api-ring8-acquire.gif) | Acquire all eight equal-weight radius-three, sigma-.07 Gaussian modes, including their within-mode law. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; hq >= 0.9, max_cov_eigen <= 1.5, max_radial_ks <= 0.1, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [api-ring8-hold](../toy_audit/api_contract/media/api-ring8-hold-failure.gif) | Acquire by update1200, then retain the same full eight-mode law without resetting optimizer state through update2400. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | ERROR / FAIL; 1200/2400 updates; API execution or metric error: RuntimeError: scientific prerequisite failed at update1200: ['hq >= 0.9', 'max_cov_eigen <= 1.5', 'max_radial_ks <= 0.1'] | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/failed-runs.json) |
| [api-ring8-resolution12](../toy_audit/api_contract/media/api-ring8-resolution12.gif) | Retain the original 12-row resource as a low-resource public-API control; assess the actual perturbed served law. A separate unperturbed twelve-equal-atom witness has a mass/width obstruction, which does not prove this stochastic served law impossible. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; hq >= 0.9, mass_tv <= 0.075, max_cov_eigen <= 1.5, max_radial_ks <= 0.1, min_cov_eigen >= 0.5, modes == 8, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |
| [api-ring8-shift](../toy_audit/api_contract/media/api-ring8-shift-failure.gif) | After qualified acquisition/hold, adapt to a +1 x translation at update2401; require recovery by update2800 and retained width/mass through3600. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | ERROR / FAIL; 1200/3600 updates; API execution or metric error: RuntimeError: scientific prerequisite failed at update1200: ['hq >= 0.9', 'max_cov_eigen <= 1.5', 'max_radial_ks <= 0.1'] | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/failed-runs.json) |

### Experiment: model-ae-gan-multimodal

Reconstruct four equally weighted noisy corner Gaussians and independently generate their modes, masses and within-mode shapes.

Explanation, interpretation and reproduction: [experiment readout](api-model-toys/ae.md).

Forge declarations: [model_ae_gan_multimodal](../../configs/forge/tasks/model_ae_gan_multimodal.json).

Declared Forge numerical gates and sampling:

[model_ae_gan_multimodal](../../configs/forge/tasks/model_ae_gan_multimodal.json)

| Metric | Required bound |
| --- | --- |
| reconstruction_mse | <= 0.025 |
| reconstruction_mode_agreement | >= 0.98 |
| modes | >= 4 |
| precision | >= 0.9 |
| mass_tv | <= 0.15 |
| component_min_eigen_ratio | >= 0.1 |
| component_max_eigen_ratio | <= 4 |
| component_center_rms_sigma | <= 1 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, encoder, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| model_ae_gan_multimodal | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| model_ae_gan_multimodal | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ae-gan-multimodal](../toy_audit/api_contract/model_modes/media/api-model-ae-gan-multimodal.gif) | Reconstruct four equally weighted noisy corner Gaussians and independently generate their modes, masses and within-mode shapes. Scope: Four equally weighted Gaussians at (+/-1,+/-1), sigma=.08; independently drawn target and prior samples. Reconstruction and all prior gates must pass together. | MoGParticlePrior (sigma_rel=0) | COMPLETE / PASS; 1200/1200 updates; recomputed complete live curve and terminal suffix | bispf / cpu / 1e57b5216ea3 | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: model-ae-reconstruction

Reconstruct four equally weighted noisy corner Gaussians with public deterministic particle-AE routing and bounded offsets; explicit reconstruction-only objective control.

Explanation, interpretation and reproduction: [experiment readout](api-model-toys/ae.md).

Forge declarations: [model_ae_reconstruction](../../configs/forge/tasks/model_ae_reconstruction.json).

Declared Forge numerical gates and sampling:

[model_ae_reconstruction](../../configs/forge/tasks/model_ae_reconstruction.json)

| Metric | Required bound |
| --- | --- |
| reconstruction_mse | <= 0.025 |
| reconstruction_mode_agreement | >= 0.98 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, encoder, prior; exact optimizer updates = True; mechanism exercised = False.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| model_ae_reconstruction | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| model_ae_reconstruction | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-ae-reconstruction](../toy_audit/api_contract/model_modes/media/api-model-ae-reconstruction.gif) | Reconstruct four equally weighted noisy corner Gaussians with public deterministic particle-AE routing and bounded offsets; explicit reconstruction-only objective control. Scope: Four equally weighted Gaussians at (+/-1,+/-1), sigma=.08; independently drawn target and prior samples. Explicit reconstruction-only objective control; independent generation is measured but not required. | MoGParticlePrior (sigma_rel=0) | COMPLETE / PASS; 1200/1200 updates; recomputed complete live curve and terminal suffix | bispf / cpu / 1e57b5216ea3 | [definition](../toy_audit/api_contract/model_modes/publication.json); [readout](../toy_audit/api_contract/model_modes/publication.json); [recipe and provenance](../toy_audit/api_contract/model_modes/publication.json) |

### Experiment: model-misgan-four-mode

Learn an 8D four-mode complete distribution and the block-mask law using only incomplete rows, then learn a stochastic neural imputer whose held-out single-sensor queries cover both ambiguous branches with correct mass.

Explanation, interpretation and reproduction: [experiment readout](misgan-bispf/README.md).

Forge declarations: [model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json).

Declared Forge numerical gates and sampling:

[model_misgan_four_mode](../../configs/forge/tasks/model_misgan_four_mode.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 4 |
| hq | >= 0.9 |
| mass_tv | <= 0.1 |
| off_plane | <= 0.04 |
| mask_tv | <= 0.05 |
| imputer_observed_error | <= 1e-06 |
| imputer_accuracy | >= 0.94 |
| ambiguous_hq | >= 0.9 |
| ambiguous_mass_tv | <= 0.12 |
| ambiguous_query_coverage | >= 0.9 |
| ambiguous_std_ratio | >= 0.7 |
| ambiguous_std_ratio | <= 1.3 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-misgan-four-mode](../toy_audit/api_contract/misgan_bispf/media/bispf-misgan-transport-settle-v1.gif) | Learn an 8D four-mode complete distribution and the block-mask law using only incomplete rows, then learn a stochastic neural imputer whose held-out single-sensor queries cover both ambiguous branches with correct mass. Scope: Explicit four-corner sigma=.08 target with a fixed Hadamard 8x2 lift. Same four block masks and masses as original MisGAN; sensor7 sees x+y, leaving two equally probable branches at zero. Original 100-mode MLP questions remain unchanged. Absolute task-owned MoG sigma=.025; relative calibration is bypassed. Recommended scoped recipe: bispf-misgan-transport-settle-v1 | MoGParticlePrior (sigma_rel=0) | COMPLETE / PASS; 1200/1200 updates | bispf / cuda:0 / d2b5cf8eba1f | [definition](../toy_audit/api_contract/misgan_bispf/publication.json); [readout](../toy_audit/api_contract/misgan_bispf/publication.json); [recipe and provenance](../toy_audit/api_contract/misgan_bispf/publication.json) |

### Experiment: model-misgan-four-mode-v2

Learn an 8D four-mode complete distribution and the block-mask law using only incomplete rows, then learn a stochastic neural imputer whose held-out single-sensor queries cover both ambiguous branches with correct mass — executing the candidate recipe's own declared prior_lr_mult without Forge's legacy 0.02 host clamp.

Forge declarations: [model_misgan_four_mode_v2](../../configs/forge/tasks/model_misgan_four_mode_v2.json).

Declared Forge numerical gates and sampling:

[model_misgan_four_mode_v2](../../configs/forge/tasks/model_misgan_four_mode_v2.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 4 |
| hq | >= 0.9 |
| mass_tv | <= 0.1 |
| off_plane | <= 0.04 |
| mask_tv | <= 0.05 |
| imputer_observed_error | <= 1e-06 |
| imputer_accuracy | >= 0.94 |
| ambiguous_hq | >= 0.9 |
| ambiguous_mass_tv | <= 0.12 |
| ambiguous_query_coverage | >= 0.9 |
| ambiguous_std_ratio | >= 0.7 |
| ambiguous_std_ratio | <= 1.3 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | task_model_kernel_and_posterior_without_serving_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-model-misgan-four-mode](../toy_audit/api_contract/misgan_bispf/media/bispf-misgan-transport-settle-v1.gif) | Learn an 8D four-mode complete distribution and the block-mask law using only incomplete rows, then learn a stochastic neural imputer whose held-out single-sensor queries cover both ambiguous branches with correct mass. Scope: Explicit four-corner sigma=.08 target with a fixed Hadamard 8x2 lift. Same four block masks and masses as original MisGAN; sensor7 sees x+y, leaving two equally probable branches at zero. Original 100-mode MLP questions remain unchanged. Absolute task-owned MoG sigma=.025; relative calibration is bypassed. Recommended scoped recipe: bispf-misgan-transport-settle-v1 | MoGParticlePrior (sigma_rel=0) | COMPLETE / PASS; 1200/1200 updates | bispf / cuda:0 / d2b5cf8eba1f | [definition](../toy_audit/api_contract/misgan_bispf/publication.json); [readout](../toy_audit/api_contract/misgan_bispf/publication.json); [recipe and provenance](../toy_audit/api_contract/misgan_bispf/publication.json) |

### Experiment: nash-overpowered-critic-ring16

Recover all 16 equal-mass Gaussian ring modes (R=3.0, sigma=0.10) under severe critic overcapacity (512x4 Fourier-3 critic vs 32x2 0.08x-compressed generator; >600x parameter ratio) and hostile non-complementary initialization (generator shifted to (-4.5, -4.5) against an upside-down (-3.5, -3.5) critic tilt).

Explanation, interpretation and reproduction: [experiment readout](studies/t4-imbalance-nash.md).

Forge declarations: [nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json).

Declared Forge numerical gates and sampling:

[nash_overpowered_critic_ring16](../../configs/forge/tasks/nash_overpowered_critic_ring16.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 16 |
| hq | >= 0.8 |
| mass_tv | <= 0.18 |
| sw1_normalized | <= 0.12 |
| component_core_covariance_error | <= 0.98 |
| component_core_min_eigen_ratio | >= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| nash_overpowered_critic_ring16 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| nash_overpowered_critic_ring16 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| nash_overpowered_critic_ring16 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-nash-overpowered-critic-ring16](../toy_audit/api_contract/imbalance_nash/media/api-nash-overpowered-critic-ring16.gif) | Recover all 16 equal-mass Gaussian ring modes (R=3.0, sigma=0.10) under 512x4 Fourier-3 critic vs 32x2 0.08x-compressed generator shifted to (-4.5, -4.5) against (-3.5, -3.5) upside-down critic tilt. Scope: Public API stretch variant: D >> G capacity imbalance & non-complementary initialization Nash convergence | MoGParticlePrior (sigma_rel=0.1) | COMPLETE / PASS; 1600/1600 updates | t4_nash / unrecorded / b1966a034bb4 | [definition](../toy_audit/api_contract/imbalance_nash/publication.json); [readout](../toy_audit/api_contract/imbalance_nash/publication.json); [recipe and provenance](../toy_audit/api_contract/imbalance_nash/publication.json) |

### Experiment: nash-overpowered-generator-ring16

Recover all 16 equal-mass Gaussian ring modes (R=3.0, sigma=0.10) under severe generator overcapacity (512x4 2.2x-amplified generator vs tiny 32x2 Fourier-1 critic; >600x reverse parameter ratio) and hostile non-complementary initialization (generator shifted to (+4.5, -4.5) against a tilted (-3.5, +3.5) critic).

Explanation, interpretation and reproduction: [experiment readout](studies/t4-imbalance-nash.md).

Forge declarations: [nash_overpowered_generator_ring16](../../configs/forge/tasks/nash_overpowered_generator_ring16.json).

Declared Forge numerical gates and sampling:

[nash_overpowered_generator_ring16](../../configs/forge/tasks/nash_overpowered_generator_ring16.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| modes | == 16 |
| hq | >= 0.72 |
| mass_tv | <= 0.18 |
| sw1_normalized | <= 0.12 |
| component_core_covariance_error | <= 1.28 |
| component_core_min_eigen_ratio | >= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| nash_overpowered_generator_ring16 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| nash_overpowered_generator_ring16 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| nash_overpowered_generator_ring16 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-nash-overpowered-generator-ring16](../toy_audit/api_contract/imbalance_nash/media/api-nash-overpowered-generator-ring16.gif) | Recover all 16 equal-mass Gaussian ring modes (R=3.0, sigma=0.10) under 512x4 2.2x-amplified generator shifted to (+4.5, -4.5) vs tiny 32x2 Fourier-2 0.25x-gain critic. Scope: Public API stretch variant: G >> D capacity imbalance & non-complementary initialization Nash convergence | MoGParticlePrior (sigma_rel=0.1) | COMPLETE / FAIL; 1600/1600 updates | t4_nash / unrecorded / b1966a034bb4 | [definition](../toy_audit/api_contract/imbalance_nash/publication.json); [readout](../toy_audit/api_contract/imbalance_nash/publication.json); [recipe and provenance](../toy_audit/api_contract/imbalance_nash/publication.json) |

### Experiment: nash-unequal-width-hostile-imbalance

Recover all 4 unequal-width Gaussian modes (sigma in {0.07, 0.12, 0.20, 0.30}) and component-specific core covariances under 16x critic overcapacity (512x4 Fourier-3 critic vs 32x2 0.08x-compressed generator) and hostile non-complementary initialization at (-4.0, +4.0).

Explanation, interpretation and reproduction: [experiment readout](studies/t4-imbalance-nash.md).

Forge declarations: [nash_unequal_width_hostile_imbalance](../../configs/forge/tasks/nash_unequal_width_hostile_imbalance.json).

Declared Forge numerical gates and sampling:

[nash_unequal_width_hostile_imbalance](../../configs/forge/tasks/nash_unequal_width_hostile_imbalance.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| min_mass_ratio | >= 0.6 |
| hq | >= 0.82 |
| mass_tv | <= 0.18 |
| sw1_normalized | <= 0.16 |
| resolved_core_covariance_error | <= 0.65 |
| resolved_core_min_eigen_ratio | >= 0.15 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-nash-unequal-width-hostile-imbalance](../toy_audit/api_contract/imbalance_nash/media/api-nash-unequal-width-hostile-imbalance.gif) | Recover all 4 unequal-width Gaussian modes (sigma in {0.07, 0.12, 0.20, 0.30}) and core covariances under 512x4 Fourier-3 critic vs 32x2 0.08x-compressed generator shifted to (-4.0, +4.0). Scope: Public API stretch variant: heteroscedastic unequal-width Nash convergence under hostile imbalance | MoGParticlePrior (sigma_rel=0.025) | COMPLETE / PASS; 1100/1100 updates | t4_nash / unrecorded / b1966a034bb4 | [definition](../toy_audit/api_contract/imbalance_nash/publication.json); [readout](../toy_audit/api_contract/imbalance_nash/publication.json); [recipe and provenance](../toy_audit/api_contract/imbalance_nash/publication.json) |

### Experiment: operator-parity-residual-rmsnorm-v1

Do live hidden and output increments agree at corresponding fixed points across eight updates of Linear and 1×1 Conv2d residual RMSNorm twins?

Explanation, interpretation and reproduction: [experiment readout](law4-observable-controls/README.md).

Forge declarations: [operator_parity_residual_rmsnorm_v1](../../configs/forge/tasks/operator_parity_residual_rmsnorm_v1.json).

Declared Forge numerical gates and sampling:

[operator_parity_residual_rmsnorm_v1](../../configs/forge/tasks/operator_parity_residual_rmsnorm_v1.json)

| Metric | Required bound |
| --- | --- |
| max_relative_step_error | <= 0.05 |
| generator_peak_rms_step | >= 1e-06 |
| critic_peak_rms_step | >= 1e-06 |

At least 1 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | fixed_initial_prior_and_target_feature_panels |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: precision-gaussian

Train N(2, 0.5^2) from scratch using FP32 as the matched full-precision control.

Forge declarations: [precision_gaussian_fp32](../../configs/forge/tasks/precision_gaussian_fp32.json), [precision_gaussian_mxfp8](../../configs/forge/tasks/precision_gaussian_mxfp8.json), [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json).

Declared Forge numerical gates and sampling:

[precision_gaussian_fp32](../../configs/forge/tasks/precision_gaussian_fp32.json), [precision_gaussian_mxfp8](../../configs/forge/tasks/precision_gaussian_mxfp8.json), [precision_gaussian_nvfp4](../../configs/forge/tasks/precision_gaussian_nvfp4.json)

| Metric | Required bound |
| --- | --- |
| sample_count | >= 4096 |
| finite_fraction | == 1 |
| mean_error_sigma | <= 0.2 |
| std_ratio | >= 0.8 |
| std_ratio | <= 1.2 |
| cdf_ks | <= 0.05 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: ring16-acquisition

Acquire all 16 equally weighted 2D Gaussian clusters on a radius-3 ring (sigma=0.1) within 1,600 updates using Protocol v4 4-sigma core covariance + 3-sigma component spill gates (component_core_covariance_error <= 0.5, component_core_min_eigen_ratio >= 0.15, max_component_spill <= 0.05), standard 24-observation cadence, and 600s wall-clock cap.

Forge declarations: [ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json).

Declared Forge numerical gates and sampling:

[ring16_acquisition_v2](../../configs/forge/tasks/ring16_acquisition_v2.json)

| Metric | Required bound |
| --- | --- |
| sample_count | >= 4096 |
| modes | >= 16 |
| mass_tv | <= 0.15 |
| hq | >= 0.85 |
| component_core_covariance_error | <= 0.5 |
| component_core_min_eigen_ratio | >= 0.15 |
| max_component_spill | <= 0.05 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ring16_acquisition_v2 | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| ring16_acquisition_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: ring16-bigan-continuous

Unassisted continuous 2D multimodal joint BiGAN (G(z), E(x), D(x, z)) on the 16-Gaussian ring (R=3.0, sigma=0.10) with MoGParticlePrior(sigma=0.10) executed through public components without host-added ALICE cycle-loss hacks.

Forge declarations: [ring16_bigan_continuous](../../configs/forge/tasks/ring16_bigan_continuous.json).

Declared Forge numerical gates and sampling:

[ring16_bigan_continuous](../../configs/forge/tasks/ring16_bigan_continuous.json)

| Metric | Required bound |
| --- | --- |
| modes | >= 16 |
| hq | >= 0.85 |
| mass_tv | <= 0.15 |
| recon_rmse | <= 0.12 |
| mode_consistency | >= 0.98 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; rng isolation = True; optimizer roles = generator, encoder, prior, discriminator; exact optimizer updates = True; mechanism exercised = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | generated_and_paired_reconstructed_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: rotated100

Recover all 100 Gaussian components, balanced mass, centers and within-mode covariance/radial spread; distinguish clean from noisy served laws.

Forge declarations: [rotated100](../../configs/forge/tasks/rotated100.json).

Declared Forge numerical gates and sampling:

[rotated100](../../configs/forge/tasks/rotated100.json)

| Metric | Required bound |
| --- | --- |
| coverage.min_samples | >= 20000 |
| coverage.min_modes | >= 100 |
| coverage.min_hq_mode_mass | >= 0.005 |
| coverage.min_precision | >= 0.75 |
| coverage.max_mass_tv | <= 0.1 |
| coverage.max_mode_mass | <= 0.02 |
| coverage.min_cov_eig_ratio | >= 0.4 |
| coverage.max_cov_eig_ratio | <= 1.7 |
| coverage.min_radial_median_ratio | >= 0.65 |
| coverage.max_radial_median_ratio | <= 1.4 |
| coverage.all_finite | == True |
| accuracy.mass_tv | <= 0.06 |
| accuracy.center_rms_sigma | <= 0.2 |
| accuracy.abs_cov_trace_bias | <= 0.1 |
| accuracy.radial_ks | <= 0.04 |

At least 5 consecutive passing terminal observations.
Both sustained coverage and independent holdout accuracy must pass.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| rotated100 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| rotated100 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| rotated100 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-rotated100](../toy_audit/api_contract/media/api-rotated100.gif) | Recover all 100 equal-weight Gaussian modes, their mass and local width, including independent density-fidelity bounds. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / PASS; 7000/7000 updates | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: rotated-critic-mode-recovery

Recover both fixed rotated weak modes of the eighth hidden layer in the paired deep critic while preserving conditioning.

Explanation, interpretation and reproduction: [experiment readout](rotated-critic/README.md).

Forge declarations: [rotated_critic_mode_recovery](../../configs/forge/tasks/rotated_critic_mode_recovery.json).

Declared Forge numerical gates and sampling:

[rotated_critic_mode_recovery](../../configs/forge/tasks/rotated_critic_mode_recovery.json)

| Metric | Required bound |
| --- | --- |
| min_weak_aligned_gain | >= 0.5 |
| max_weak_orthogonal_gain | <= 0.25 |
| min_bulk_singular_gain | >= 0.25 |
| max_bulk_singular_gain | <= 2 |
| complement_arm_difference | <= 0.5 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.08) |
| Sampling law | learned_parameter_measurement |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: seq3d-bytegan-transformer-stretch

Simultaneously satisfy native 3D [B,32,16] shape preservation, high-cardinality int64[B,32] multi-token bimodal z-diversity, non-saturating zero-norm 1D-RoPE Transformer critic margins at R_data=22.6, discrete byte accuracy, late equilibrium settling, and bounded critic forwards per step (cond_template_cos >= 0.88, cond_mode_hq >= 0.85, cond_z_diversity_ratio >= 0.65, token_bit_acc >= 0.88, margin_p95 <= 6.0, logit_sat_frac <= 0.15, late_step_jitter_rms <= 0.02, d_forwards_per_step <= 8.5).

Forge declarations: [seq3d_bytegan_transformer_stretch](../../configs/forge/tasks/seq3d_bytegan_transformer_stretch.json).

Declared Forge numerical gates and sampling:

[seq3d_bytegan_transformer_stretch](../../configs/forge/tasks/seq3d_bytegan_transformer_stretch.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| output_shape_preserved | == 1 |
| cond_template_cos | >= 0.88 |
| cond_mode_hq | >= 0.85 |
| cond_z_diversity_ratio | >= 0.65 |
| cond_sign_balance | >= 0.3 |
| token_bit_acc | >= 0.88 |
| margin_p95 | <= 6 |
| logit_sat_frac | <= 0.15 |
| critic_whitened_slope_med | >= 0.01 |
| late_step_jitter_rms | <= 0.02 |
| d_forwards_per_step | <= 8.5 |

At least 5 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.15) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: slider-adapter-combined-stretch

Simultaneously satisfy conditional edit recovery, finite-N=64 critic generalization, B=2 deterministic z-splitting suppression, secant trust, and zero false lockdown on a 2048D ([32,8,8]) hook-injected zero-init LoRA bottleneck slider adapter with wide 3x3 Conv2d D(x,c) (rel_delta_l2_err <= 0.25, delta_cos >= 0.94, r_v <= 0.45, acc_gap <= 0.25, spurious_z_spread_ratio <= 0.10, orth_z_spread_ratio <= 0.08, overshoot_frac <= 0.05, critic_slope_med >= 0.01, min_step_scale >= 0.50).

Forge declarations: [slider_adapter_combined_stretch](../../configs/forge/tasks/slider_adapter_combined_stretch.json).

Declared Forge numerical gates and sampling:

[slider_adapter_combined_stretch](../../configs/forge/tasks/slider_adapter_combined_stretch.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| combined_rel_delta_l2_err | <= 0.25 |
| combined_delta_cos | >= 0.94 |
| combined_r_v | <= 0.45 |
| combined_acc_gap | <= 0.25 |
| combined_spurious_z_spread_ratio | <= 0.1 |
| combined_orth_z_spread_ratio | <= 0.08 |
| combined_overshoot_frac | <= 0.05 |
| combined_critic_slope_med | >= 0.01 |
| combined_min_step_scale_while_err_ge_0_40 | >= 0.5 |
| ctrl_rel_delta_l2_err | <= 0.25 |
| ctrl_delta_cos | >= 0.94 |
| ctrl_critic_slope_med | >= 0.01 |

At least 5 consecutive passing terminal observations.
Execution guards: exact optimizer updates = True; finite state = True; mechanism exercised = True; optimizer roles = generator, discriminator, prior; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.25) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: staggered100

Recover all 100 Gaussian components, balanced mass, centers and within-mode covariance/radial spread; distinguish clean from noisy served laws.

Forge declarations: [staggered100](../../configs/forge/tasks/staggered100.json).

Declared Forge numerical gates and sampling:

[staggered100](../../configs/forge/tasks/staggered100.json)

| Metric | Required bound |
| --- | --- |
| coverage.min_samples | >= 20000 |
| coverage.min_modes | >= 100 |
| coverage.min_hq_mode_mass | >= 0.005 |
| coverage.min_precision | >= 0.75 |
| coverage.max_mass_tv | <= 0.1 |
| coverage.max_mode_mass | <= 0.02 |
| coverage.min_cov_eig_ratio | >= 0.4 |
| coverage.max_cov_eig_ratio | <= 1.7 |
| coverage.min_radial_median_ratio | >= 0.65 |
| coverage.max_radial_median_ratio | <= 1.4 |
| coverage.all_finite | == True |
| accuracy.mass_tv | <= 0.06 |
| accuracy.center_rms_sigma | <= 0.2 |
| accuracy.abs_cov_trace_bias | <= 0.1 |
| accuracy.radial_ks | <= 0.04 |

At least 5 consecutive passing terminal observations.
Both sustained coverage and independent holdout accuracy must pass.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| staggered100 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| staggered100 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| staggered100 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-staggered100](../toy_audit/api_contract/media/api-staggered100.gif) | Recover all 100 equal-weight Gaussian modes, their mass and local width, including independent density-fidelity bounds. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / PASS; 7000/7000 updates | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: t3-iso-beyond-horizon-init

Eliminate Theory-1 continuous generator topology (G=nn.Identity(), direct 128-particle zero-sigma cloud) and verify Theory-2 critic smoothness (critic_grad_med <= 1.0) on a stationary 4-mode orthogonal R^4 target (+-1.5 e_1, +-1.5 e_2, sigma=0.05, 42.4-sigma valley) from step 1 with step-0 particles initialized strictly on +-1.5 e_1 via init.KEEP.

Forge declarations: [t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json).

Declared Forge numerical gates and sampling:

[t3_iso_beyond_horizon_init](../../configs/forge/tasks/t3_iso_beyond_horizon_init.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| critic_grad_med | <= 1 |
| init_control_modes | == 2 |
| modes | == 4 |
| mass_tv | <= 0.12 |
| hq | >= 0.92 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = discriminator; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | learned_particles_and_critic_gradient |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: t3-iso-scale-mass-8x

Eliminate Theory-1 continuous generator topology (G=nn.Identity(), direct 512-particle zero-sigma cloud) and verify Theory-2 critic smoothness (critic_grad_med <= 1.0) on a 4-mode R^2 Gaussian mixture with 8x width disparity (sigma=[0.04,0.08,0.16,0.32]) and 6x unequal mode weights (pi=[0.48,0.26,0.18,0.08]).

Explanation, interpretation and reproduction: [experiment readout](studies/t3-third-piece-proof.md).

Forge declarations: [t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json).

Declared Forge numerical gates and sampling:

[t3_iso_scale_mass_8x](../../configs/forge/tasks/t3_iso_scale_mass_8x.json)

| Metric | Required bound |
| --- | --- |
| finite_fraction | == 1 |
| critic_grad_med | <= 1 |
| modes | == 4 |
| mass_tv | <= 0.1 |
| hq | >= 0.94 |
| core_component_covariance_error | <= 0.45 |
| core_min_eigen_ratio | >= 0.45 |

At least 5 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = discriminator; exact optimizer updates = True; mechanism exercised = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | ParticlePrior (sigma=0) |
| Sampling law | learned_particles_and_critic_gradient |
| Scoring weights | live |
| Evaluation output noise | not_applied_to_measurement |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| t3_iso_scale_mass_8x | [Axiom](../../configs/forge/ideas/axiom-v6.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [EMPF](../../configs/forge/ideas/empf-v8.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [Unified](../../configs/forge/ideas/unified-v22.json) | ParticlePrior (sigma=0) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| t3_iso_scale_mass_8x | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | ParticlePrior (sigma=0) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-t3-iso-scale-mass-8x](../toy_audit/api_contract/t3_isolation/media/api-t3-iso-scale-mass-8x.gif) | Transport 512 direct data-space zero-sigma ParticlePrior locations (G=nn.Identity(), 0 generator parameters) with a smooth SiLU critic (critic_grad_med <= 1.0) onto a 4-mode R^2 Gaussian mixture with 8x width disparity sigma=[0.04,0.08,0.16,0.32] and 6x mass disparity pi=[0.48,0.26,0.18,0.08]. Scope: Public API stretch variant: Theory-1-free (G=nn.Identity) & Theory-2-verified (critic_grad_med<=1.0) heteroscedastic scale-mass isolation | ParticlePrior (sigma=0) | COMPLETE / PASS; 800/800 updates | rgdt / NVIDIA RTX A6000 / 1c77eada9413 | [definition](../toy_audit/api_contract/t3_isolation/publication.json); [readout](../toy_audit/api_contract/t3_isolation/publication.json); [recipe and provenance](../toy_audit/api_contract/t3_isolation/publication.json) |

### Experiment: two-player-balance-windows

Measure signed game-margin work and critic influence on the generator on two reversed-capacity ring hosts.

Explanation, interpretation and reproduction: [experiment readout](two-player-balance/README.md).

Forge declarations: [two_player_balance_windows](../../configs/forge/tasks/two_player_balance_windows.json).

Declared Forge numerical gates and sampling:

[two_player_balance_windows](../../configs/forge/tasks/two_player_balance_windows.json)

| Metric | Required bound |
| --- | --- |
| min_signed_work_per_update | >= 0.0001 |
| min_signed_work_share | >= 0.1 |
| min_critic_influence_fraction | >= 0.05 |

At least 8 consecutive passing terminal observations.
Execution guards: finite state = True; optimizer roles = generator, discriminator, prior; exact optimizer updates = True; rng isolation = True.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | fixed_initial_prior_and_target_feature_panels |
| Scoring weights | live |
| Evaluation output noise | clean |

No measured Forge outcome for these exact task IDs in the current solution publication. Consult the solution leaderboard for unknown requirements and capability blockers.

No related published API training GIF. This task retains its own declared numerical audit.

### Experiment: vector-anisotropic

Checks covariance shape: a narrow axis cannot be rescued by a wide one.

Forge declarations: [vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json).

Declared Forge numerical gates and sampling:

[vector_anisotropic](../../configs/forge/tasks/vector_anisotropic.json)

| Metric | Required bound |
| --- | --- |
| sw1_normalized | <= 0.18 |
| mass_tv | <= 0.15 |
| hq | >= 0.85 |
| component_covariance_error | <= 0.85 |
| component_min_eigen_ratio | >= 0.15 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| vector_anisotropic | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| vector_anisotropic | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| vector_anisotropic | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-vector-anisotropic](../toy_audit/api_contract/media/api-vector-anisotropic.gif) | Checks covariance shape: a narrow axis cannot be rescued by a wide one. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; projection_ks <= 0.06, resolved_max_component_spill <= 0.05, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: vector-overlap

Scores the observable distribution when latent components are not identifiable.

Forge declarations: [vector_overlap](../../configs/forge/tasks/vector_overlap.json).

Declared Forge numerical gates and sampling:

[vector_overlap](../../configs/forge/tasks/vector_overlap.json)

| Metric | Required bound |
| --- | --- |
| sw1_normalized | <= 0.18 |
| mean_error | <= 0.15 |
| covariance_error | <= 0.45 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| vector_overlap | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| vector_overlap | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| vector_overlap | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-vector-overlap](../toy_audit/api_contract/media/api-vector-overlap.gif) | Scores the observable distribution when latent components are not identifiable. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; projection_ks <= 0.06, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: vector-spiral

Checks continuous curved mass rather than a finite list of target mode centers.

Forge declarations: [vector_spiral](../../configs/forge/tasks/vector_spiral.json).

Declared Forge numerical gates and sampling:

[vector_spiral](../../configs/forge/tasks/vector_spiral.json)

| Metric | Required bound |
| --- | --- |
| sw1_normalized | <= 0.18 |
| mean_error | <= 0.15 |
| covariance_error | <= 0.45 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| vector_spiral | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| vector_spiral | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| vector_spiral | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-vector-spiral](../toy_audit/api_contract/media/api-vector-spiral.gif) | Checks continuous curved mass rather than a finite list of target mode centers. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1600/1600 updates; last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: vector-unequal-mass

Four-corner 2D Gaussian mixture with skewed masses [55%, 30%, 13%, 2%], raised P=512 prior capacity (10.24 expected particles on the rare 2% mode), and Protocol v4 4-sigma core covariance + 3-sigma component spill gates (component_core_covariance_error <= 0.5, component_core_min_eigen_ratio >= 0.15, max_component_spill <= 0.05) plus min_mass_ratio >= 0.25.

Forge declarations: [vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json).

Declared Forge numerical gates and sampling:

[vector_unequal_mass_v2](../../configs/forge/tasks/vector_unequal_mass_v2.json)

| Metric | Required bound |
| --- | --- |
| sw1_normalized | <= 0.18 |
| mass_tv | <= 0.15 |
| hq | >= 0.85 |
| component_core_covariance_error | <= 0.5 |
| component_core_min_eigen_ratio | >= 0.15 |
| max_component_spill | <= 0.05 |
| min_mass_ratio | >= 0.25 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| vector_unequal_mass_v2 | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| vector_unequal_mass_v2 | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| vector_unequal_mass_v2 | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-vector-unequal-mass](../toy_audit/api_contract/media/api-vector-unequal-mass.gif) | Checks target occupancy including the rare 2% component, not uniformity. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; projection_ks <= 0.06, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: vector-unequal-width

Checks component-specific scales without imposing one shared Gaussian width.

Forge declarations: [vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json).

Declared Forge numerical gates and sampling:

[vector_unequal_width](../../configs/forge/tasks/vector_unequal_width.json)

| Metric | Required bound |
| --- | --- |
| sw1_normalized | <= 0.18 |
| mass_tv | <= 0.15 |
| hq | >= 0.85 |
| component_covariance_error | <= 0.85 |
| component_min_eigen_ratio | >= 0.15 |

At least 5 consecutive passing terminal observations.
All 24 declared observations and final live metrics are required.

| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.025) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | live |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| vector_unequal_width | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.025) | FAIL | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| vector_unequal_width | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| vector_unequal_width | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.025) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

Related public-API demonstrations, with their own recorded contracts:

| Variant / actual-training GIF | What this variant tests | Recorded prior code path | Recorded result / failed bounds | Recipe / compute / source | Evidence |
| --- | --- | --- | --- | --- | --- |
| [api-vector-unequal-width](../toy_audit/api_contract/media/api-vector-unequal-width.gif) | Checks component-specific scales without imposing one shared Gaussian width. Scope: A per-observation gate is not full-budget or sustained convergence; no historical verdict is replaced. | ParticlePrior (sigma=0) | COMPLETE / FAIL; 1200/1200 updates; projection_ks <= 0.06, resolved_max_component_spill <= 0.05, last 5 post-update metric observations do not all pass | atlas / cpu / d9d51eff83a2 | [definition](../toy_audit/api_contract/cases.json); [readout](../toy_audit/api_contract/readout.json); [recipe and provenance](../toy_audit/api_contract/runs.json) |

### Experiment: zero-tanh-smoke

Execute the declared zero_tanh_smoke gate.

Forge declarations: [zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json).

Declared Forge numerical gates and sampling:

[zero_tanh_smoke](../../configs/forge/tasks/zero_tanh_smoke.json)

| Metric | Required bound |
| --- | --- |
| mean_abs_error | <= 0.005 |
| rms_error | <= 0.01 |
| p99_abs_error | <= 0.025 |
| saturated_fraction | == 0 |


| Measurement | Declared condition |
| --- | --- |
| Prior | MoGParticlePrior (sigma=0.1) |
| Sampling law | public_prior_without_output_noise |
| Scoring weights | — |
| Evaluation output noise | clean |

Recorded Forge task outcomes (exact saved configuration/source/runtime):

| Task | Configuration | Recorded prior code path | Recorded outcome | Current declaration | Source / cohort | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| zero_tanh_smoke | [Atlas](../../configs/forge/ideas/atlas-particle-normal-v4.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / e682a6230fc9 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [Axiom](../../configs/forge/ideas/axiom-v6.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 7ce8ebb83f62 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [BCAP dualnorm (experimental starting point)](../../configs/forge/ideas/recipe-prior-refactor-bcap-pure-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / ff90c07119c8 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [BISPF](../../configs/forge/ideas/bispf-optimized-quintic-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / f142cb7ddc61 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [EMPF](../../configs/forge/ideas/empf-v8.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 0df93eff9916 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [K3P](../../configs/forge/ideas/recipe-prior-refactor-k3p-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6bc4d4cb4e2a | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [KA2](../../configs/forge/ideas/recipe-prior-refactor-ka2-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 33abc0d7f18b | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [R1/R2](../../configs/forge/ideas/recipe-prior-refactor-r1r2-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 68f20720c382 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [GAN v3 release 0.7](../../configs/forge/ideas/recipe-prior-refactor-release07-gan-v3-v1.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 566350666753 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [RHBI](../../configs/forge/ideas/rhbi-v12.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / 6f8cc3311207 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [Unified](../../configs/forge/ideas/unified-v22.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 864a82e1744b / 8c4f2e4c10c3 | [source-bound receipt index](technique-inventory.json) |
| zero_tanh_smoke | [WFR-Core](../../configs/forge/ideas/wfr-core.json) | MoGParticlePrior (sigma=0.1) | PASS | matches; source remains frozen | cuda / 1d6bdf8e2cf5 / cd109226a7a2 | [source-bound receipt index](technique-inventory.json) |

No related published API training GIF. This task retains its own declared numerical audit.

## Keep this view current

After editing task/view declarations or publishing new compact results and media indexes, run `python -m experiments.forge experiments-by-tier --output reports/forge/EXPERIMENTS_BY_TIER.md` and commit this same report. New tasks and explicit API question mappings are discovered automatically; no training, rescoring or queue access is needed. The report freshness test detects stale generated content.

The wider question review also links standalone experiments outside the Forge tier catalog. Adding a diagnostic there does not assign it to a Forge tier.

- [Questions](../toy_audit/api_contract/QUESTION_RANKING.md)
- [Later questions](../toy_audit/api_contract/recent_prs/README.md)
- [Caption questions](../toy_audit/api_contract/caption_prs/README.md)

Declaration input digest: `e24ebbaec4096a6413869c5ac5dc23db99aa4163dcef7479de471dc1f194c7e4`. The JSON form includes the individual task and view file hashes.

Published artifact input digest: `bc99dcf75d6f28e7597f7efe97fb705af43c4e98949c285a1637606e7e45c5f2`. Artifact hashes and exact recipe/source/runtime bindings are included in the JSON form.

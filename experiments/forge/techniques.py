"""Mechanism identity for configuration search, separate from family lineage.

Numeric tuning may change a mechanism's strength or timing, but cannot add or
remove it. These projections never replace recorded scientific identities.
"""
from dataclasses import asdict

from particlegan import Recipe

from .contracts import stable_hash


def _recipe(value):
    return value if isinstance(value, Recipe) else Recipe.from_dict(value)


def technique_signature(value):
    """Describe fixed public mechanisms and activation boundaries of knobs."""
    from .boundaries import recipe_field_owner

    recipe = _recipe(value)
    resolved = asdict(recipe)
    from particlegan.recipe_compat import without_default_additions
    resolved = without_default_additions(resolved)
    fixed = {name: item for name, item in resolved.items()
             if name != "name" and recipe_field_owner(name) == "technique"}
    prior_betas = recipe.prior_betas or recipe.betas
    network_floor = recipe.resolved_network_lr_floor
    penalty_end = recipe.reg_coeff if recipe.reg_coeff_end is None else recipe.reg_coeff_end
    beta2_end = recipe.betas[1] if recipe.beta2_end is None else recipe.beta2_end
    # Magnitude grafting consumes Adam moments; raw and normalized SGD do not.
    # Hybrid D-only retains Adam for G/E/prior, whereas row-only retains it only
    # for networks. Record the consumed rule, not inert Recipe defaults.
    adam_networks = recipe.optimizer_family in {
        "formulation", "adam", "ada_nsgda", "dualnorm_D_only", "particle_rownorm_only"}
    adam_prior = recipe.optimizer_family in {
        "formulation", "adam", "ada_nsgda", "dualnorm_D_only"}
    mechanisms = {
        "critic_penalty": {"initial": recipe.reg_coeff > 0, "terminal": penalty_end > 0},
        "penalty_schedule": {"declared": recipe.reg_coeff_end is not None,
                             "changing": penalty_end != recipe.reg_coeff},
        "beta2_schedule": {"declared": recipe.beta2_end is not None,
                           "network_changing": beta2_end != recipe.betas[1],
                           "prior_changing": recipe.beta2_end is not None and beta2_end != prior_betas[1]},
        "network_moments": [value > 0 for value in recipe.betas] if adam_networks else None,
        "prior_moments": [value > 0 for value in prior_betas] if adam_prior else None,
        "direct_particle_moments": ([value > 0 for value in recipe.direct_particle_betas]
                                    if recipe.optimizer_family == "formulation" else None),
        "terminal_second_moment": beta2_end > 0 if adam_networks or adam_prior else None,
        "amsgrad": recipe.amsgrad if adam_networks or adam_prior else None,
        "prior_regularization": recipe.prior_update == "learned" and recipe.prior_reg > 0,
        "critic_anchor": recipe.reg_anchor_weight > 0,
        "critic_guard": recipe.d_guard_ratio > 0,
        "latent_damping": recipe.latent_damping_max_rate > 0,
        "training_input_noise": recipe.input_noise_std > 0,
        "training_output_noise": recipe.output_noise_std > 0,
        "output_noise_warmup": recipe.output_noise_std > 0 and recipe.output_noise_warmup > 0,
        "ucd_objective": recipe.ucd_weight > 0 if recipe.conditioning == "ucd" else None,
        "reconstruction_objective": recipe.reconstruction_weight > 0 if recipe.encoder_mode != "none" else None,
        "averaged_serving": recipe.serve_average > 0,
        "gradient_cap": recipe.reg_kappa > 0 if recipe.reg_arm != "a_r1r2" else None,
        "scheduled_learning_rates": recipe.total_steps is not None,
        "network_horizon_cap": recipe.network_lr_horizon_cap is not None,
        "network_terminal_updates": network_floor > 0,
        "prior_terminal_updates": recipe.lr_floor > 0,
        # K3P passes floor=0 when the resolved network floor reaches .5.
        "k3p_penalty_lr_floor": (0 < network_floor < .5
                                 if recipe.effective_critic_formulation == "k3p" and recipe.reg_arm is None
                                 else None),
    }
    if recipe.conditional_energy_weight:
        mechanisms["conditional_energy_objective"] = True
    if recipe.optimizer_family in {"dualnorm", "dualnorm_D_only"}:
        mechanisms["dualnorm_momentum"] = recipe.optimizer_momentum > 0
    if recipe.prior_update == "learned" and recipe.prior_l2 > 0:
        mechanisms["prior_l2"] = True
    if recipe.prior_update == "learned" and recipe.prior_proximal_strength > 0:
        mechanisms["prior_proximal"] = "initial_position_after_base_update_v1"
    if recipe.kinetic_transport_weight > 0:
        mechanisms["kinetic_transport"] = True
    if recipe.kinetic_transport_local_weight > 0:
        mechanisms["kinetic_transport_local"] = True
    if recipe.placement_weight > 0:
        mechanisms["placement_target_table"] = True
    if recipe.prior_lr_horizon_cap is not None:
        mechanisms["prior_horizon_cap"] = True
    if recipe.rhbi_weight > 0:
        mechanisms["rhbi_transport"] = True
    if recipe.rhbi_critic_weight > 0:
        mechanisms["rhbi_critic_slack"] = True
    if recipe.rhbi_weight > 0 and recipe.rhbi_relativistic_weight > 0:
        mechanisms["rhbi_relativistic"] = True
    if recipe.effective_critic_formulation == "rhbi" and recipe.rhbi_lambda_floor > 0:
        mechanisms["rhbi_lambda_floor"] = True
    if recipe.effective_critic_formulation == "rhbi" and recipe.rhbi_gamma_gauge > 0:
        mechanisms["rhbi_gamma_gauge"] = True
    if recipe.effective_critic_formulation == "rhbi" and recipe.reg_coeff > 0 and recipe.rhbi_settle_beta > 0:
        mechanisms["rhbi_settle_beta"] = True
    if (
        (recipe.effective_critic_formulation == "rhbi" or recipe.rhbi_weight > 0 or recipe.rhbi_critic_weight > 0)
        and recipe.rhbi_conditional_fibre == "slack"
        and recipe.rhbi_fibre_rel_blend > 0
    ):
        mechanisms["rhbi_fibre_rel_blend"] = True
    if (
        (recipe.effective_critic_formulation == "rhbi" or recipe.rhbi_weight > 0 or recipe.rhbi_critic_weight > 0)
        and recipe.optimizer_family != "formulation"
        and recipe.optimizer_family != "adam"
        and recipe.rhbi_step_damp > 0
    ):
        mechanisms["rhbi_step_damp"] = True
    if (
        recipe.rhbi_weight > 0
        and recipe.rhbi_conditional_fibre == "slack"
        and recipe.rhbi_cond_ot_weight > 0
    ):
        mechanisms["rhbi_cond_ot"] = True
        if (
            recipe.rhbi_cond_ot_mode == "diag_imq_cmmd"
            and recipe.optimizer_family not in {"formulation", "adam"}
            and recipe.rhbi_cond_step_damp > 0
        ):
            mechanisms["rhbi_cond_step_damp"] = True
    if recipe.rhbi_weight > 0 and recipe.rhbi_simplex_weight > 0:
        mechanisms["rhbi_simplex"] = True
        if recipe.rhbi_simplex_chart_weight > 0:
            mechanisms["rhbi_simplex_chart"] = True
            if recipe.rhbi_simplex_macro_settle:
                mechanisms["rhbi_simplex_macro_settle"] = True
            if recipe.rhbi_simplex_curve_settle:
                mechanisms["rhbi_simplex_curve_settle"] = True
    if recipe.rhbi_weight > 0 and recipe.rhbi_support_completion:
        mechanisms["rhbi_support_completion"] = True
    if recipe.rhbi_ae_coord_whiten:
        mechanisms["rhbi_ae_coord_whiten"] = True
    if recipe.rhbi_weight > 0 and recipe.rhbi_thermal_tau > 0 and recipe.rhbi_cvx_mu_gain != 0.40:
        mechanisms["rhbi_cvx_mu"] = True
    if recipe.rhbi_weight > 0 and recipe.rhbi_thermal_tau > 0 and recipe.rhbi_tail_spill_gain > 0:
        mechanisms["rhbi_tail_spill"] = True
    if recipe.prior_regularizer in {"t1_pullback", "unified"} and recipe.t1_pullback_weight > 0:
        mechanisms["t1_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["t1_pullback_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["t1_prior_condensation"] = True
    if recipe.optimizer_family == "t4_equil":
        mechanisms["t4_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_equil":
        mechanisms["unified_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v11_equil":
        mechanisms["unified_v11_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v12_equil":
        mechanisms["unified_v12_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v14_equil":
        mechanisms["unified_v14_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v15_equil":
        mechanisms["unified_v15_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v16_equil":
        mechanisms["unified_v16_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v17_equil":
        mechanisms["unified_v17_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v18_equil":
        mechanisms["unified_v18_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v19_equil":
        mechanisms["unified_v19_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v20_equil":
        mechanisms["unified_v20_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v21_equil":
        mechanisms["unified_v21_equil_optimizer"] = True
    if recipe.optimizer_family == "unified_v22_equil":
        mechanisms["unified_v22_equil_optimizer"] = True
    if recipe.optimizer_family == "axiom":
        mechanisms["axiom_optimizer"] = True
    if recipe.optimizer_family == "axiom_v7":
        mechanisms["axiom_v7_optimizer"] = True
    if recipe.optimizer_family == "wfr_core":
        mechanisms["wfr_core_optimizer"] = True
    if recipe.critic_formulation == "axiom":
        mechanisms["axiom_critic"] = True
        mechanisms["axiom_transport"] = True
    if recipe.critic_formulation == "axiom_v7":
        mechanisms["axiom_v7_critic"] = True
        mechanisms["axiom_v7_transport"] = True
    if recipe.critic_formulation == "wfr_core":
        mechanisms["wfr_core_critic"] = True
        mechanisms["wfr_core_transport"] = True
    if recipe.prior_regularizer == "axiom" and recipe.t1_pullback_weight > 0:
        mechanisms["axiom_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["axiom_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["axiom_condensation"] = True
    if recipe.prior_regularizer == "axiom_v7" and recipe.t1_pullback_weight > 0:
        mechanisms["axiom_v7_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["axiom_v7_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["axiom_v7_condensation"] = True
    if recipe.optimizer_family in {"r4_mp_no_ns", "r4_no_secant_band", "law4_energy_v1", "law4_energy_v2", "law4_energy_v3", "law4_energy_v4", "law4_energy_v5", "law4_energy_v6", "law4_energy_v7", "law4_energy_v8", "law4_energy_v9", "law4_energy_v10", "law4_energy_v11"}:
        mechanisms[f"{recipe.optimizer_family}_optimizer"] = True
    if recipe.prior_regularizer in {"unified_v4", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe"} and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v4_pullback"] = True
        if recipe.prior_regularizer != "unified_v4":
            mechanisms[f"r4_ablation_{recipe.prior_regularizer}"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v4_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v4_condensation"] = True
    if recipe.prior_regularizer == "unified_v11" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v11_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v11_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v11_condensation"] = True
    if recipe.prior_regularizer == "unified_v15" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v15_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v15_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v15_condensation"] = True
    if recipe.prior_regularizer == "unified_v16" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v16_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v16_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v16_condensation"] = True
    if recipe.prior_regularizer == "unified_v17" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v17_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v17_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v17_condensation"] = True
    if recipe.prior_regularizer == "unified_v18" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v18_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v18_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v18_condensation"] = True
    if recipe.prior_regularizer == "unified_v19" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v19_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v19_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v19_condensation"] = True
    if recipe.prior_regularizer == "unified_v20" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v20_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v20_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v20_condensation"] = True
    if recipe.prior_regularizer == "unified_v21" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v21_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v21_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v21_condensation"] = True
    if recipe.prior_regularizer == "unified_v22" and recipe.t1_pullback_weight > 0:
        mechanisms["unified_v22_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["unified_v22_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["unified_v22_condensation"] = True
    if recipe.prior_regularizer == "minimal" and recipe.t1_pullback_weight > 0:
        mechanisms["minimal_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["minimal_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["minimal_condensation"] = True
    if recipe.prior_regularizer == "t4_arch" and recipe.t1_pullback_weight > 0:
        mechanisms["t4_arch_pullback"] = True
        if recipe.t1_iso_weight > 0:
            mechanisms["t4_arch_iso"] = True
        if recipe.prior_update == "learned" and recipe.t1_prior_row_lr > 0:
            mechanisms["t4_arch_condensation"] = True
    if recipe.t1c_weight > 0 and recipe.effective_critic_formulation not in {"axiom", "axiom_v7", "wfr_core"}:
        mechanisms["t1c_transport"] = True
        if recipe.t1c_chart_weight > 0:
            mechanisms["t1c_chart_commitment"] = True
        if recipe.t1c_multiscale_horizon:
            mechanisms["t1c_multiscale_horizon"] = True
        if recipe.t1c_cond_drift_deconflict and recipe.rhbi_conditional_fibre == "slack" and recipe.rhbi_cond_ot_weight > 0:
            mechanisms["t1c_cond_drift_deconflict"] = True
    if recipe.t1c_grad_deconflict > 0 and recipe.optimizer_family == "dualnorm":
        mechanisms["t1c_grad_deconflict"] = True
    if recipe.optimizer_smoothing:
        mechanisms["smoothed_dualnorm"] = True
    if recipe.optimizer_family in {"dualnorm_D_only", "particle_rownorm_only"}:
        mechanisms["hybrid_adam_rate_override"] = recipe.optimizer_adam_lr is not None
    critic_betas = recipe.d_betas or recipe.betas
    adam_critic = recipe.optimizer_family in {"formulation", "adam", "ada_nsgda", "particle_rownorm_only"}
    if adam_critic and [b > 0 for b in critic_betas] != mechanisms["network_moments"]:
        mechanisms["critic_moments"] = [b > 0 for b in critic_betas]
    if recipe.beta2_end is not None:
        critic_changing = recipe.beta2_end != critic_betas[1]
        if critic_changing != mechanisms["beta2_schedule"]["network_changing"]:
            mechanisms["critic_beta2_changing"] = critic_changing
    if recipe.lr_schedule == "exponential":
        mechanisms["exponential_decay"] = recipe.lr_decay_rate < 1
    contract = {"schema_version": 1, "fixed_recipe_fields": fixed, "mechanisms": mechanisms}
    return {**contract, "digest": stable_hash(contract)}


def validate_same_technique(base, trial):
    """Reject structural changes hidden in otherwise searchable Recipe knobs."""
    before, after = technique_signature(base), technique_signature(trial)
    changed = [name for name in before["mechanisms"].keys() | after["mechanisms"].keys()
               if before["mechanisms"].get(name) != after["mechanisms"].get(name)]
    changed += [f"Recipe.{name}" for name in before["fixed_recipe_fields"].keys() | after["fixed_recipe_fields"].keys()
                if before["fixed_recipe_fields"].get(name) != after["fixed_recipe_fields"].get(name)]
    if changed:
        raise ValueError("search changes technique mechanisms: " + ", ".join(changed)
                         + "; declare a structural idea instead of a hyperparameter trial")
    return after


def recipe_field_active(name, value, *, task=None):
    """Conservative declared activity, without constructing or sampling models."""
    from .boundaries import prior_control_binding

    recipe = _recipe(value)
    execution = {} if task is None else task.get("execution", {})
    if name == "joint_reconstruction_weight":
        return task is None or task.get("adapter") in {"word_joint", "bytegan_bigan", "bigan_continuous"}
    if name in {"reg_real_weight", "reg_fake_weight"}:
        return recipe.reg_arm in {"a_r1r2", "b_cap"} and not (
            task is not None and task.get("adapter") == "public_api_model_toy"
            and execution.get("host_definition", {}).get("adversarial") is False)
    from .priors import recipe_owned_prior
    learned = (recipe.prior_update == "learned" if task is None or recipe_owned_prior(task)
               else execution.get("prior", {}).get("learnable", True))
    prior_active = ((task is None or prior_control_binding(task)["latent_table_controls"])
                    and learned)
    if name in {"prior_update", "prior_regularizer"} and task is not None and not prior_control_binding(task)["latent_table_controls"]:
        return False
    if name == "prior_regularizer" and not learned:
        return False
    if name == "optimizer_momentum":
        return recipe.optimizer_family in {"dualnorm", "dualnorm_D_only"}
    if name == "optimizer_smoothing":
        return recipe.optimizer_family in {"dualnorm", "unified_equil", "unified_v11_equil", "unified_v12_equil", "unified_v14_equil", "unified_v15_equil", "unified_v16_equil", "unified_v17_equil", "unified_v18_equil", "unified_v19_equil", "unified_v20_equil", "unified_v21_equil", "unified_v22_equil", "axiom", "axiom_v7", "wfr_core", "r4_mp_no_ns", "r4_no_secant_band", "law4_energy_v1", "law4_energy_v2", "law4_energy_v3", "law4_energy_v4", "law4_energy_v5", "law4_energy_v6", "law4_energy_v7", "law4_energy_v8", "law4_energy_v9", "law4_energy_v10", "law4_energy_v11"}
    if name == "optimizer_convolution":
        return recipe.optimizer_family == "dualnorm"
    if name == "optimizer_convolution_rule":
        return recipe.optimizer_family == "dualnorm" and recipe.optimizer_convolution == "per_offset"
    if name == "optimizer_adam_lr":
        return recipe.optimizer_family in {"dualnorm_D_only", "particle_rownorm_only"}
    if name in {"betas", "amsgrad", "beta2_end"}:
        return recipe.optimizer_family in {
            "formulation", "adam", "ada_nsgda", "dualnorm_D_only", "particle_rownorm_only"}
    if name == "prior_betas" and recipe.optimizer_family not in {
            "formulation", "adam", "ada_nsgda", "dualnorm_D_only"}:
        return False
    if name == "d_betas":
        return recipe.optimizer_family in {"formulation", "adam", "ada_nsgda", "particle_rownorm_only"}
    if name in {"lr_decay_rate", "lr_decay_steps"}:
        return recipe.lr_schedule == "exponential" and recipe.lr_decay_rate < 1
    if name in {"lr_anneal_start", "lr_floor", "network_lr_floor"} and recipe.lr_schedule != "cosine":
        return False
    if name == "direct_particle_betas":
        return recipe.optimizer_family == "formulation" and (
            task is None or prior_control_binding(task)["representation"] == "direct_sample_coordinates")
    penalty_end = recipe.reg_coeff if recipe.reg_coeff_end is None else recipe.reg_coeff_end
    if name in {"reg_kappa", "reg_every", "reg_coeff_anneal_end"}:
        if recipe.reg_coeff == 0 and penalty_end == 0:
            return False
    if name == "reg_kappa" and recipe.reg_arm == "a_r1r2":
        return False
    if name == "reg_coeff_anneal_end":
        return recipe.reg_coeff_end is not None and recipe.reg_coeff_end != recipe.reg_coeff
    if name == "beta2_anneal_end":
        return recipe.beta2_end is not None and (recipe.beta2_end != recipe.betas[1]
                or recipe.beta2_end != (recipe.d_betas or recipe.betas)[1]
                or (prior_active and recipe.beta2_end != (recipe.prior_betas or recipe.betas)[1]))
    if name in {"lr_anneal_start", "lr_floor", "network_lr_floor"} and recipe.total_steps is None:
        return False
    if name == "lr_anneal_start" and recipe.lr_floor == recipe.resolved_network_lr_floor == 1:
        return False
    if name == "lr_floor" and task is not None and not prior_active and recipe.network_lr_floor is not None:
        return False
    if name in {"prior_lr_mult", "prior_betas", "prior_eps", "prior_reg", "prior_l2",
                "prior_reg_target_std", "prior_reg_eps", "prior_proximal_strength"}:
        if not prior_active:
            return False
    if name.startswith("prior_coulomb_"):
        return prior_active and recipe.prior_regularizer == "coulomb" and recipe.prior_reg > 0
    if name in {"prior_reg_target_std", "prior_reg_eps"} and recipe.prior_reg == 0:
        return False
    if name == "prior_reg_target_std" and recipe.prior_regularizer not in {"vicreg", "sbnp", "empf", "t1_pullback", "rgdt", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "t4_arch", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe", "minimal", "axiom", "axiom_v7"}:
        return False
    if name == "prior_reg_eps" and recipe.prior_regularizer not in {"vicreg", "moment_tether", "sbnp", "empf", "t1_pullback", "rgdt", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "t4_arch", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe", "minimal", "axiom", "axiom_v7"}:
        return False
    if name in {"prior_sigreg_projections", "prior_sigreg_knots"}:
        return prior_active and recipe.prior_regularizer == "sigreg" and recipe.prior_reg > 0
    if name == "kinetic_transport_weight":
        return recipe.kinetic_transport_weight > 0
    if name == "kinetic_transport_local_weight":
        return recipe.kinetic_transport_local_weight > 0
    if name == "kinetic_transport_projections":
        return recipe.kinetic_transport_weight > 0 or recipe.kinetic_transport_local_weight > 0
    if name.startswith("placement_"):
        return recipe.placement_weight > 0
    active_bi_weight = recipe.rhbi_weight > 0 or recipe.t1c_weight > 0 or recipe.effective_critic_formulation in {"unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "r4_autograd_critic", "cond_fiber", "axiom", "axiom_v7"}
    active_bi_form = recipe.effective_critic_formulation in {"rhbi", "t1_coupling", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "r4_autograd_critic", "cond_fiber", "axiom", "axiom_v7"}
    if name == "rhbi_weight":
        return recipe.rhbi_weight > 0
    if name == "t1c_weight":
        return recipe.t1c_weight > 0
    if name in {"t1c_chart_weight", "t1c_multiscale_horizon"}:
        return recipe.t1c_weight > 0
    if name in {"t1c_chart_capacity", "t1c_halo_mult"}:
        return recipe.t1c_weight > 0 and recipe.t1c_chart_weight > 0
    if name == "t1c_grad_deconflict":
        return recipe.optimizer_family == "dualnorm" and recipe.t1c_grad_deconflict > 0
    if name == "t1c_cond_drift_deconflict":
        return recipe.t1c_weight > 0 and recipe.rhbi_conditional_fibre == "slack" and recipe.rhbi_cond_ot_weight > 0
    if name == "rhbi_critic_weight":
        return recipe.rhbi_critic_weight > 0
    if name in {"rhbi_self_coupling", "rhbi_relativistic_weight", "rhbi_slack_gain", "rhbi_thermal_tau"}:
        return active_bi_weight
    if name == "rhbi_thermal_shock_mu":
        return active_bi_weight and recipe.rhbi_thermal_tau > 0
    if name in {"rhbi_lambda_floor", "rhbi_gamma_gauge", "rhbi_chord_weight", "rhbi_settle_beta"}:
        return active_bi_form and recipe.reg_coeff > 0
    if name == "rhbi_settle_mode":
        return active_bi_form and recipe.reg_coeff > 0 and recipe.rhbi_settle_beta > 0
    if name == "rhbi_akt_horizon":
        return active_bi_weight or recipe.rhbi_critic_weight > 0 or (
            active_bi_form and recipe.reg_coeff > 0 and recipe.rhbi_chord_weight > 0
        )
    if name == "rhbi_akt_mode":
        return recipe.rhbi_akt_horizon and (
            active_bi_weight
            or recipe.rhbi_critic_weight > 0
            or (active_bi_form and recipe.reg_coeff > 0 and recipe.rhbi_chord_weight > 0)
        )
    if name == "rhbi_fibre_rel_blend":
        if recipe.effective_critic_formulation in {"axiom", "axiom_v7"}:
            return recipe.t1c_weight > 0
        return (
            active_bi_form
            or active_bi_weight
            or recipe.rhbi_critic_weight > 0
        ) and recipe.rhbi_conditional_fibre == "slack"
    if name == "rhbi_step_damp":
        return (
            (active_bi_form or active_bi_weight or recipe.rhbi_critic_weight > 0)
            and recipe.optimizer_family not in {"formulation", "adam"}
            and recipe.rhbi_thermal_tau > 0
        )
    if name == "rhbi_cond_ot_weight":
        return active_bi_weight and recipe.rhbi_conditional_fibre == "slack"
    if name == "rhbi_cond_ot_mode":
        return active_bi_weight and recipe.rhbi_conditional_fibre == "slack" and recipe.rhbi_cond_ot_weight > 0
    if name == "rhbi_cond_step_damp":
        return (
            active_bi_weight
            and recipe.rhbi_conditional_fibre == "slack"
            and recipe.rhbi_cond_ot_weight > 0
            and recipe.rhbi_cond_ot_mode == "diag_imq_cmmd"
            and recipe.optimizer_family not in {"formulation", "adam"}
        )
    if name == "rhbi_simplex_weight":
        return active_bi_weight
    if name == "rhbi_simplex_chart_weight":
        return active_bi_weight and recipe.rhbi_simplex_weight > 0
    if name in {"rhbi_simplex_macro_settle", "rhbi_simplex_curve_settle"}:
        return active_bi_weight and recipe.rhbi_simplex_weight > 0 and recipe.rhbi_simplex_chart_weight > 0
    if name == "rhbi_support_completion":
        return active_bi_weight
    if name == "rhbi_ae_coord_whiten":
        if recipe.encoder_mode == "ae":
            return True
        if task is None:
            return False
        host_def = execution.get("host_definition", {})
        return execution.get("host") == "ae_gan_hold" or host_def.get("encoder_mode") == "ae"
    if name in {"rhbi_cvx_mu_gain", "rhbi_tail_spill_gain"}:
        return active_bi_weight and recipe.rhbi_thermal_tau > 0
    if name in {"rhbi_rho", "rhbi_tau", "rhbi_eps", "rhbi_iters", "rhbi_c_max", "rhbi_beta_ell", "rhbi_nn_quantile", "rhbi_rapidity_screening", "rhbi_scale_log_odds", "rhbi_conditional_fibre"}:
        return active_bi_weight or recipe.rhbi_critic_weight > 0
    if name == "t1_pullback_weight":
        return recipe.prior_regularizer in {"t1_pullback", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "t4_arch", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe", "minimal", "axiom", "axiom_v7"} and recipe.t1_pullback_weight > 0
    if name in {"t1_iso_weight", "t1_max_prototypes"}:
        return recipe.prior_regularizer in {"t1_pullback", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "t4_arch", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe", "minimal", "axiom", "axiom_v7"} and recipe.t1_pullback_weight > 0
    if name in {"t1_laguerre_lr", "t1_prior_row_lr"}:
        return prior_active and recipe.prior_regularizer in {"t1_pullback", "unified", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "t4_arch", "r4_no_pullback_iso", "r4_no_coalesce_ltv", "r4_no_chart_laguerre", "r4_no_sat_probe", "minimal", "axiom", "axiom_v7"} and recipe.t1_pullback_weight > 0 and recipe.t1_prior_row_lr > 0
    if name == "rgdt_macro_slack_weight":
        return recipe.effective_critic_formulation in {"rgdt", "unified_v4", "unified_v11", "unified_v15", "unified_v16", "unified_v17", "unified_v18", "unified_v19", "unified_v20", "unified_v21", "unified_v22", "r4_autograd_critic"}
    if name in {"rgdt_conformal_horizon", "rgdt_fiber_residual_weight", "rgdt_manifold_chart_weight"}:
        return recipe.effective_critic_formulation == "rgdt"
    return True

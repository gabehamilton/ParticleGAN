"""H1 host `api-line3-shapes-exact` and the reusable exact run loop (policy v3, step A, builder B4).

Binding decisions: D3 (H1 host = the ring8 host with 1-D output/critic input; new module outside master,
subclass VectorFixture, no master edit), D1 (sole confirmation law; mass scored against the 128/77/51
allocation; an exact FAIL reads "not confirmed at seed 0"), D4 (exact sustained PASS = exact joint gate at each
of the last 5 of 24 checks), D7 (served-law pins: table law, sigma 0, output_noise False, DV12 off, served state
named, weights by row position; otherwise BLOCKED, never a sampled fallback), owner ruling 3 (exact scoring of
the full row table). Spec: v3/SPEC-A.md section 4.3 (and 4.1 for the pin list).

Hard rules honoured here (SPEC-A section 0): nothing in this module trains on the H1 law unless a caller invokes
`Line3Fixture.step()` on a fixture built with a frozen admitted card; `construction_only=True` fixtures refuse
`step()`. Master classes/functions are imported and subclassed, never patched.

Amendment B-0 (DIVERGED): pins are checked first (H1PinError -> BLOCKED). A served table with a non-finite value
is not scored: ``observe`` returns ``exact`` with nonfinite=true, membership null (reason "not computed:
non-finite") and no metrics; ``exact_loop`` records that table/check, sets the document's diverged_step and stops
the run with ``served_pins.ServedOutputDiverged`` (receipt ERROR); run_h1 writes the cell as DIVERGED.
Fixer (B-0), in-update stop: when the loop records exact checks and ``fixture.step()`` raises inside update S+1, the
loop reads the served table after the failure (pins first, isolated, state-digest guarded). Non-finite with verified
pins -> recorded as the LAST record (``stopped_by="step"``, table key ``stop{S}``, ``protocol_check: false``,
``stopped_in_update`` S+1, the exception as ``host_error``), the document's diverged_step is S, and the exception is
re-raised unchanged (receipt head = that exception). Finite / pin failure / failed read -> note ``step_stop`` only.
Amendment B-1 (symmetry with the ring8 tap): a BLOCKED loop records ``blocked_failures`` and ``blocked_pin_classes``
(served_pins.classify_pin_failures: "config" | "runtime") in the receipt and the exact document. H1 is never a
selection identity, so these classes never decide eligibility or competence.

Imports: v3 siblings are flat modules (`common`, `line3_law`, `exact_eval`) because master owns the package
name `lib`. `line3_law` / `exact_eval` (builder B1) are imported lazily so construction never needs them.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np
import torch

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import common  # noqa: E402
import served_pins  # noqa: E402  (pin rules shared with the scorer, fixer finding R4-7)

common.ensure_master_on_path()

from benchmarks.toy_audit import api_contract as contract  # noqa: E402
from benchmarks.toy_audit import api_run  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture, _view  # noqa: E402
from benchmarks.toy_audit.reproducibility import (  # noqa: E402
    DEFAULT_SEED, VERSION as COMPARISON_VERSION, construction_rng, reproducible_execution)
from lib.toy_models import SimpleMLPDiscriminator, SimpleMLPGenerator  # noqa: E402
from particlegan import GANTrainer, ParticlePrior, Recipe, get_recipe, init  # noqa: E402

SCHEMA = "v3-h1-host-v1"
ROWS = common.ROWS
ALLOCATION = (128, 77, 51)                      # allocate([.5,.3,.2], 256), SPEC-A 2.2 (D1 binding)
TABLE_SEED = 0                                  # tap table: Generator(device).manual_seed(0), fixed_first_n
OBSERVATION_SEED_OFFSET = 10000                 # api_run.run_case: observe(n, seed=seed + 10000)
TARGET_SEED_OFFSET = 100003                     # api_vectors.VectorFixture.observe display target stream
MEMBERSHIP_RTOL = 1e-5                          # SPEC-A 4.1 step 4: |x - row| <= 1e-5 (1 + |x|)

# SPEC-A 2.2 gates: metric -> (raw op, class). Mass gates are scored on the badness scale with op <=
# (">=" mass gates therefore carry badness "1-x"); scale gates keep their raw op with badness "x".
H1_GATES = {"mass_tv": ("<=", "mass"), "min_mass_ratio": (">=", "mass"), "comp_w1": ("<=", "scale"),
            "comp_ks": ("<=", "scale"), "outlier_mass": ("<=", "mass"), "mix_ks": ("<=", "scale")}
GATE_ORDER = tuple(H1_GATES)

# The task's law declaration (SPEC-A 2.2 verbatim). JSON-safe: open cell ends are null.
LAW = {
    "kind": "line3_mixture",
    "formula": ".50 N(-2.00, .30^2) + .30 U[0.20, 1.00] + .20 Laplace(2.60, b=.12)",
    "components": [{"family": "normal", "loc": -2.0, "scale": 0.30},
                   {"family": "uniform", "low": 0.20, "high": 1.00},
                   {"family": "laplace", "loc": 2.60, "b": 0.12}],
    "masses": [0.5, 0.3, 0.2],
    "rows": ROWS,
    "allocation": list(ALLOCATION),
    "mass_reference": "allocation a_k/256 (D1 binding), never .5/.3/.2",
    "cells": [[None, -0.30], [-0.30, 1.46], [1.46, None]],
    "cell_rule": "c0 = (-inf, -0.30), c1 = [-0.30, 1.46), c2 = [1.46, inf)",
    "cores": [[-3.20, -0.80], [0.18, 1.02], [1.88, 3.32]],
    "component_sd": [0.30, 0.80 / math.sqrt(12.0), math.sqrt(2.0) * 0.12],
    "sampler": ("line3_law.sample_line3(n, generator): u = rand(n), v = rand(n), g = randn(n) in this order; "
                "component 0 if u < .5, 1 if .5 <= u < .8, else 2; x0 = -2 + .3 g; x1 = .2 + .8 v; "
                "x2 = 2.6 - .12 sign(v - .5) log(max(1 - 2|v - .5|, 2**-24))"),
}
HOST = {
    "G": {"class": "lib.toy_models.SimpleMLPGenerator", "z_dim": 4, "hidden_dim": 96, "n_hidden": 3, "out_dim": 1},
    "D": {"class": "lib.toy_models.SimpleMLPDiscriminator", "in_dim": 1, "hidden_dim": 96, "n_hidden": 3,
          "fourier": 3},
    "prior": "recipe.make_prior(generator=Generator.manual_seed(seed), init_std=.5); 256 rows, z_dim 4",
    "initialization": ("ring-branch order of api_vectors.VectorFixture: make_prior, G, D, then "
                       "deterministic_orthogonal_(G, seed), (prior, seed+2), (D, seed+1)"),
    "trainer": ("GANTrainer(recipe, G, D, prior=prior, seed=seed, max_steps=execution_steps, serial_backward=True, "
                "optimizer_options={'foreach': False, 'fused': False})"),
    "data_streams": "cpu torch.Generator seeds seed (critic batch) and seed+101 (generator batch)",
}
SAMPLING = ("Pure-atom served law: the 256-row particle table (code_law table, sigma 0, DV12 off, no routed/feature "
            "control, no postprocessing) pushed through the live served generator (ema=False) with output_noise=False; "
            "weights 1/256 by row position. Exact scoring reads the fixed_first_n table "
            "trainer.sample(256, generator=Generator.manual_seed(0), output_noise=False, fixed_first_n=True); "
            "4096 served draws at the check seed are display/membership only.")


class H1PinError(RuntimeError):
    """A served-law pin (D7) does not hold: the runner records BLOCKED with this reason, never a sampled score.
    Amendment B-1: ``failures`` lists the individual pin-failure messages (``[str(self)]`` for a single-reason error
    such as membership); exact_loop records them with their served_pins classes ("config" | "runtime")."""

    def __init__(self, message, failures=None):
        super().__init__(message)
        self.failures = list(failures) if failures else [str(message)]


class H1RefusedError(ValueError):
    """The H1 host refuses to build or observe (missing/invalid frozen card, construction-only training)."""


# ---------------------------------------------------------------------------------------------------- case

def line3_case():
    """The H1 case dict (SPEC-A 4.3). Kind "line3" (the master "vector" kind is not reused)."""
    law = deepcopy(LAW)
    case = dict(
        id=common.ID_H1,
        legacy_ids=["competent-baseline-v3-H1-line3-shapes"],
        title="Line3 shapes (exact atoms): competent-baseline confirmation stage",
        goal=("Place 256 equal-weight atoms on the 1-D law .50 N(-2,.30^2) + .30 U[.2,1] + .20 Laplace(2.6,.12): "
              "cell masses at the 128/77/51 allocation, each component's shape (exact W1 and KS), no mass outside "
              "the three cores, and the whole-law CDF."),
        kind="line3",
        default_steps=1200, batch_size=128, eval_samples=4096, particles=ROWS, z_dim=4,
        evaluation_observations=common.CHECKS, terminal_observations=common.TERMINAL,
        protocol_seed=common.SEED, default_recipe=None,
        recipe_rule="named explicitly (D7); the frozen selection's resolved recipe, executed exactly",
        profile={"init_std": 0.5},
        law=law, law_sha256=common.json_sha256(law),
        host=deepcopy(HOST),
        sampling=SAMPLING,
        thresholds={"source": "frozen admitted identity card (step C), passed as Line3Fixture(card=...)",
                    "gates": [[name, op] for name, (op, _) in H1_GATES.items()],
                    "scoring": "exact on the 256-row served table (owner ruling 3); weights 1/256"},
        initialization="Public deterministic_orthogonal_ for G, D and the R2 prior locations (ring8 host order).",
        checkpoint_capabilities=dict(state_export="complete", resume=False, exact_continuation=False),
        checkpoint_note=("state_dict/load_state_dict are inherited from VectorFixture; continuation is unverified "
                         "because training on the H1 law before step E is forbidden; the run is run-once."),
        scope=("Competent-baseline confirmation stage (D1), never a Forge holdout. One untouched 1-D pure-atom law at "
               "seed 0; an exact FAIL is reported as 'not confirmed at seed 0'."),
        role="competent-baseline confirmation stage",
        label_on_pass="confirmed at seed 0",
        label_on_fail="not confirmed at seed 0",
        provider="h1_host",
        comparison_version=COMPARISON_VERSION,
    )
    return case


# ---------------------------------------------------------------------------------------------------- card

def _threshold_metric(key):
    """Metric named by a threshold key: "metric" or gap_v3's gate_key "metric<op>" (op must match SPEC-A)."""
    if key in H1_GATES:
        return key
    if isinstance(key, str) and key[-2:] in ("<=", ">=") and key[:-2] in H1_GATES:
        if H1_GATES[key[:-2]][0] != key[-2:]:
            raise H1RefusedError(f"threshold key {key!r}: op differs from SPEC-A 2.2")
        return key[:-2]
    return None


def _taus(card):
    """Per-gate tau (badness scale) from card["thresholds"].

    Accepted layouts: gap_v3's `{"gates": {"metric<op>": {"tau", "zero", ...}}}` (or the same mapping without the
    "gates" level), `{metric: tau}`, `{metric: {"tau": t}}` and `[{"metric": m, "tau": t}]`.
    """
    thresholds = card.get("thresholds")
    if thresholds is None:
        raise H1RefusedError("card thresholds are null: the card is not frozen (step C)")
    if isinstance(thresholds, dict):
        table = thresholds.get("gates", thresholds)
        if isinstance(table, dict):
            items = list(table.items())
        elif isinstance(table, list):
            items = [(entry.get("metric") if isinstance(entry, dict) else None, entry) for entry in table]
        else:
            raise H1RefusedError("card thresholds.gates must be an object or a list")
    elif isinstance(thresholds, list):
        items = [(entry.get("metric") if isinstance(entry, dict) else None, entry) for entry in thresholds]
    else:
        raise H1RefusedError("card thresholds must be an object or a list")
    taus = {}
    for key, value in items:
        metric = _threshold_metric(key)
        if metric is None:
            continue  # non-gate annotations (derivation records, digests) are not thresholds
        tau = value.get("tau") if isinstance(value, dict) else value
        if isinstance(tau, bool) or not isinstance(tau, (int, float)) or not math.isfinite(tau):
            raise H1RefusedError(f"threshold for {metric} must be a finite number")
        if metric in taus:
            raise H1RefusedError(f"duplicate threshold for {metric}")
        taus[metric] = float(tau)
    return taus


def card_gates(card):
    """Validated gate list [(metric, raw_op, badness, tau)] of a frozen admitted H1 card; raises H1RefusedError."""
    if not isinstance(card, dict):
        raise H1RefusedError("card must be a JSON object")
    if card.get("id") != common.ID_H1:
        raise H1RefusedError(f"card id {card.get('id')!r} is not {common.ID_H1}")
    if card.get("cohort") != "atoms" or card.get("rows") != ROWS or card.get("dim") != 1:
        raise H1RefusedError("H1 card must declare cohort atoms, rows 256, dim 1")
    import gap_v3  # builder B5 (flat v3 module); one admission rule for every runner (fixer finding R2H-1)
    admitted, flags = gap_v3.is_admitted(card)
    if not admitted:
        raise H1RefusedError("card is not admitted (D5: thresholds.admitted / admission.admitted must be True; "
                             f"flags found: {flags or 'none'})")
    if card.get("structural") not in ([], None):
        raise H1RefusedError("H1 declares no structural gates")
    gates = card.get("gates")
    if not isinstance(gates, list) or not gates:
        raise H1RefusedError("card gates required")
    taus = _taus(card)
    seen, result = set(), []
    for gate in gates:
        metric = gate.get("metric") if isinstance(gate, dict) else None
        if metric not in H1_GATES or metric in seen:
            raise H1RefusedError(f"unknown or repeated H1 gate {metric!r}")
        seen.add(metric)
        op, klass = H1_GATES[metric]
        if gate.get("op") != op or gate.get("class") != klass:
            raise H1RefusedError(f"{metric}: card op/class {gate.get('op')}/{gate.get('class')} != SPEC-A {op}/{klass}")
        badness = gate.get("badness", "x")
        if klass == "mass" and badness != ("1-x" if op == ">=" else "x"):
            raise H1RefusedError(f"{metric}: mass gates are scored on the badness scale with op <=")
        if klass == "scale" and badness != "x":
            raise H1RefusedError(f"{metric}: scale gates keep badness x")
        if metric not in taus:
            raise H1RefusedError(f"{metric}: no frozen threshold")
        result.append((metric, op, badness, taus[metric]))
    if seen != set(H1_GATES):
        raise H1RefusedError(f"H1 card must carry every SPEC-A 2.2 gate; missing {sorted(set(H1_GATES) - seen)}")
    return result


def validate_card(card):
    card_gates(card)
    return card


def joint_gate(metrics, card):
    """Exact joint gate on raw evaluator metrics: validity + every gate. Returns (passed, failed_bounds)."""
    failed = []
    rows, sum_w = metrics.get("rows"), metrics.get("sum_w")
    if (metrics.get("valid") is not True or rows != ROWS
            or not isinstance(sum_w, (int, float, np.integer, np.floating)) or not abs(float(sum_w) - 1.0) <= 1e-12):
        failed.append("validity: rows==256, sum_w==1, finite")
    for metric, op, badness, tau in card_gates(card):
        value = metrics.get(metric)
        ok_number = (isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool))
        x = float(value) if ok_number else float("nan")
        b = (1.0 - x) if badness == "1-x" else x
        effective = "<=" if badness == "1-x" else op
        label = ("1-" + metric if badness == "1-x" else metric) + f" {effective} {tau!r}"
        passed = math.isfinite(b) and (b <= tau if effective == "<=" else b >= tau)
        if not passed:
            failed.append(label)
    return not failed, failed


def gap_v3_cross_check(metrics, card, passed):
    """Record whether gap_v3.joint_gate (builder B5) agrees with this host's joint gate; None if unavailable."""
    try:
        import gap_v3
        other = gap_v3.joint_gate(card, metrics)
    except ImportError:
        return None
    except Exception as error:  # recorded, never a substitute verdict
        return {"available": True, "error": f"{type(error).__name__}: {error}"}
    return {"available": True, "gap_v3_passed": bool(other["passed"]), "agrees": bool(other["passed"]) == bool(passed)}


def flatten_metrics(raw):
    """Scalar metric dict for contract.validate_observation; gate metrics first, sequences as name_i."""
    out = {}

    def put(name, value):
        if isinstance(value, (bool, np.bool_)):
            out[name] = bool(value)
        elif isinstance(value, (int, np.integer)):
            out[name] = int(value)
        elif isinstance(value, (float, np.floating)):
            out[name] = float(value)
        elif isinstance(value, (list, tuple, np.ndarray)):
            for index, part in enumerate(list(value)):
                put(f"{name}_{index}", part)

    for name in GATE_ORDER:
        if name in raw:
            put(name, raw[name])
    for name, value in raw.items():
        if name not in GATE_ORDER:
            put(name, value)
    return out


# ---------------------------------------------------------------------------------------------- served law

def served_law_pins(trainer, rows=ROWS):
    """Pin values of the served pure-atom law (SPEC-A 4.1 step 2 / D7). Raises H1PinError on any violation."""
    policy = getattr(trainer, "policy", None)
    if policy is None:
        raise H1PinError("unknown served-law mechanism: trainer.policy missing")
    for name in ("controller", "routed_control", "_feature_selection", "row_policy", "row_semantics", "generation"):
        if not hasattr(policy, name):
            raise H1PinError(f"unknown served-law mechanism: policy.{name} missing")
    for name in ("_postprocesses", "prior", "recipe", "_serve_settled", "serve_after_step"):
        if not hasattr(trainer, name):
            raise H1PinError(f"unknown served-law mechanism: trainer.{name} missing")
    if not hasattr(policy, "_fast"):
        raise H1PinError("unknown served-law mechanism: policy._fast missing")
    prior, recipe = trainer.prior, trainer.recipe
    settled = bool(trainer._serve_settled())
    pins = {
        "prior_class": f"{type(prior).__module__}.{type(prior).__qualname__}",
        "prior_sample_is_ParticlePrior_sample": type(prior).sample is ParticlePrior.sample,
        "prior_sample_indices_is_ParticlePrior_sample_indices": type(prior).sample_indices is ParticlePrior.sample_indices,
        "code_law": getattr(prior, "code_law", None),
        "recipe_prior_kind": recipe.prior_kind,
        "recipe_prior_code_law": recipe.prior_code_law,
        "num_particles": getattr(prior, "num_particles", None),
        "continuous_policy": recipe.continuous_policy,
        "latent_controller_active": policy.controller is not None,
        "routed_control_active": policy.routed_control is not None,
        "feature_selection_active": policy._feature_selection is not None,
        "row_policy": policy.row_policy,
        "row_semantics": policy.row_semantics,
        "generation_hook": policy.generation is not None,
        "postprocesses": bool(trainer._postprocesses),
        "serve_ema": False,
        "serve_output_noise": False,
        "serve_average": float(recipe.serve_average),
        "serve_settled": settled,
        "serve_after_step": bool(trainer.serve_after_step),
        "serve_swapped": policy._fast is not None,
        "served_source": "averaged" if recipe.serve_average > 0 and settled else "fast",
        "weights": "1/rows by row position (fixed_first_n)",
    }
    # One rule set for the live host and the scorer's re-check of the recorded pins (served_pins, fixer R4-7).
    problems = served_pins.h1_pin_failures(pins, rows)
    if problems:
        raise H1PinError("served-law pin failed: " + "; ".join(problems), problems)
    return pins


@torch.no_grad()
def served_table(trainer, rows=ROWS):
    """The exact served table: fixed_first_n rows, output noise off, live serving (float32 numpy, rows x dim)."""
    device = trainer.device
    table = trainer.sample(rows, generator=torch.Generator(device=device).manual_seed(TABLE_SEED),
                           output_noise=False, fixed_first_n=True)
    return table.detach().cpu().numpy().astype(np.float32, copy=False)


def membership_max_dev(draws, table):
    """Max |draw - nearest table row| (max-abs over coordinates); raises H1PinError if any draw is not a row."""
    return membership_stats(draws, table)[0]


def membership_stats(draws, table):
    """(max deviation, max deviation / tolerance); raises H1PinError if any draw is not a row.
    The ratio is recorded per check so the scorer can re-verify membership (fixer finding R4-7).
    Amendment B-0: a non-finite table is never measured here (``observe`` branches on it first and records the check
    as non-finite, membership null); non-finite draws with a finite table are not table rows (H1PinError)."""
    draws = np.asarray(draws, dtype=np.float64)
    table = np.asarray(table, dtype=np.float64)
    if draws.ndim != 2 or table.ndim != 2 or draws.shape[1] != table.shape[1]:
        raise H1PinError("served draws and table dimensions differ")
    if not np.isfinite(table).all():
        raise ValueError("membership is not computed on a non-finite served table")
    if not np.isfinite(draws).all():
        raise H1PinError("served draw not a table row (non-finite draws with a finite table)")
    worst, worst_ratio = 0.0, 0.0
    for start in range(0, len(draws), 512):
        block = draws[start:start + 512]
        dev = np.abs(block[:, None, :] - table[None, :, :]).max(2).min(1)
        tol = MEMBERSHIP_RTOL * (1.0 + np.abs(block).max(1))
        worst = max(worst, float(dev.max()))
        worst_ratio = max(worst_ratio, float((dev / tol).max()))
    if worst_ratio > 1.0:
        raise H1PinError(f"served draw not a table row (max deviation {worst:.3g})")
    return worst, worst_ratio


def check_declared_law(law_module=None):
    """B1's `line3_law.DECLARED` parameters equal this case's LAW (parameters only; nothing is evaluated).

    Returns DECLARED.sha256(); raises ValueError on any mismatch, so the host can never train on another law.
    """
    if law_module is None:
        import line3_law as law_module  # builder B1, lazy
    declared = law_module.DECLARED
    expected = [("normal", -2.0, 0.30), ("uniform", 0.20, 1.00), ("laplace", 2.60, 0.12)]
    actual = [(c.kind, float(c.a), float(c.b)) for c in declared.components]
    problems = []
    if actual != expected:
        problems.append(f"components {actual} != {expected}")
    if tuple(declared.masses) != tuple(LAW["masses"]):
        problems.append(f"masses {declared.masses}")
    if tuple(declared.boundaries) != (-0.30, 1.46):
        problems.append(f"boundaries {declared.boundaries}")
    if [list(c) for c in declared.cores] != LAW["cores"]:
        problems.append(f"cores {declared.cores}")
    if declared.rows != ROWS or tuple(declared.alloc) != ALLOCATION:
        problems.append(f"rows/allocation {declared.rows}/{declared.alloc}")
    sds = [float(declared.sd(k)) for k in range(3)]
    if any(abs(a - b) > 1e-15 for a, b in zip(sds, LAW["component_sd"])):
        problems.append(f"component sd {sds}")
    if problems:
        raise ValueError("line3_law.DECLARED differs from the H1 case law: " + "; ".join(problems))
    return declared.sha256()


def score_line3_table(table, table_sha256):
    """Exact H1 metrics through the provenance guard (SPEC-A 2.4): exact_eval.score_table."""
    import exact_eval  # builder B1, lazy
    result = exact_eval.score_table(common.ID_H1, table, table_sha256)
    if isinstance(result, dict) and isinstance(result.get("metrics"), dict):
        result = result["metrics"]
    if not isinstance(result, dict):
        raise TypeError("exact_eval.score_table must return a metrics dict")
    return dict(result)


def _mixture_cdf(grid):
    import line3_law  # builder B1, lazy
    try:
        values = np.asarray(line3_law.mixture_cdf(np.asarray(grid, dtype=np.float64)), dtype=np.float64)
        if values.shape == np.shape(grid):
            return values
    except Exception:  # scalar-only implementation
        pass
    return np.array([float(line3_law.mixture_cdf(float(x))) for x in grid], dtype=np.float64)


def _ecdf_path(table):
    x = np.sort(np.asarray(table, dtype=np.float64).reshape(-1))
    n = len(x)
    xs = np.repeat(x, 2)
    ys = np.empty(2 * n)
    ys[0::2] = np.arange(n) / n
    ys[1::2] = np.arange(1, n + 1) / n
    return np.column_stack([xs, ys])


CDF_GRID = np.linspace(-4.0, 4.5, 341)


# ------------------------------------------------------------------------------------------------ fixture

class Line3Fixture(VectorFixture):
    """H1 host: master ring8 host construction with out_dim 1 and critic input 1 (D3).

    Overrides `__init__`, `step` and `observe` only; `state_dict`/`load_state_dict` are inherited.
    """
    # Exact scorer for observe (module function bound to the provenance guard). Run entry points assert that
    # this is `score_line3_table`; only test-only subclasses may bind a synthetic scorer.
    exact_scorer = staticmethod(score_line3_table)

    def __init__(self, case, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None,
                 recipe_overrides=None, recipe=None, card=None, construction_only=False):
        if case.get("kind") != "line3" or case.get("id") != common.ID_H1:
            raise ValueError("Line3Fixture hosts only the api-line3-shapes-exact case")
        if case["host"] != HOST or case["law"] != LAW or case["law_sha256"] != common.json_sha256(LAW):
            raise ValueError("H1 case host/law differs from the declared task identity")
        if type(construction_only) is not bool:
            raise ValueError("construction_only must be a boolean")
        if card is None and not construction_only:
            raise H1RefusedError("the H1 host refuses to build without a frozen admitted card "
                                 "(construction_only=True builds without one and cannot train)")
        self.card = None if card is None else deepcopy(validate_card(card))
        self.card_sha256 = None if card is None else common.json_sha256(card)
        self.construction_only = construction_only
        self.metadata = deepcopy(case)
        self.case_id = case["id"]
        self.device = torch.device(device)
        self.seed = seed
        self.completed_steps = 0
        self.execution_steps = case["default_steps"] if max_steps is None else max_steps
        if type(self.execution_steps) is not int or not 1 <= self.execution_steps <= case["default_steps"]:
            raise ValueError("max_steps must be a positive prefix of the declared full budget")
        if type(seed) is not int or seed < 0:
            raise ValueError("seed must be a nonnegative integer")
        if recipe_name == "auto":
            raise ValueError("the H1 recipe is named explicitly (D7); 'auto' is not accepted")
        if recipe_overrides:
            raise contract.UnsupportedRecipeOverrides("H1 executes the frozen resolved recipe exactly; no overrides")
        options = dict(num_particles=case["particles"], z_dim=case["z_dim"], batch_size=case["batch_size"])
        if recipe is not None:
            if not isinstance(recipe, Recipe):
                raise ValueError("recipe must be a complete particlegan.Recipe")
            if any(getattr(recipe, field) != value for field, value in options.items()):
                raise ValueError("supplied Recipe resources differ from the declared task")
            if recipe.prior_kind != "particles":
                raise ValueError("supplied Recipe initial prior law differs from the declared task")
            self.recipe = recipe
        else:
            if not isinstance(recipe_name, str) or not recipe_name:
                raise ValueError("recipe_name or a complete Recipe is required")
            if get_recipe(recipe_name).continuous_policy is None:
                options["total_steps"] = case["default_steps"]
            self.recipe = get_recipe(recipe_name, **options)
        self.recipe_overrides = {}
        host_g, host_d = case["host"]["G"], case["host"]["D"]
        if self.recipe.z_dim != host_g["z_dim"]:
            raise ValueError("recipe z_dim differs from the declared host")
        data_device = "cpu"
        self.data_rng = torch.Generator(device=data_device).manual_seed(seed)
        self.generator_data_rng = torch.Generator(device=data_device).manual_seed(seed + 101)
        self.batch_sequence_sha256 = hashlib.sha256(b"toy-batches-v2").hexdigest()
        cuda = ([self.device.index if self.device.index is not None else torch.cuda.current_device()]
                if self.device.type == "cuda" else [])
        with torch.random.fork_rng(devices=cuda):
            torch.default_generator.manual_seed(seed)
            if cuda:
                with torch.cuda.device(cuda[0]):
                    torch.cuda.manual_seed(seed)
            with torch.device(self.device):
                prior = self.recipe.make_prior(generator=torch.Generator(device=self.device).manual_seed(seed),
                                               init_std=case["profile"]["init_std"],
                                               **case.get("prior_options", {}))
                generator = SimpleMLPGenerator(self.recipe.z_dim, host_g["hidden_dim"], host_g["n_hidden"],
                                               host_g["out_dim"])
                critic = SimpleMLPDiscriminator(host_d["in_dim"], host_d["hidden_dim"], host_d["n_hidden"],
                                                host_d["fourier"])
                init.deterministic_orthogonal_(generator, seed=seed)
                init.deterministic_orthogonal_(prior, seed=seed + 2)
                init.deterministic_orthogonal_(critic, seed=seed + 1)
        self.trainer = GANTrainer(self.recipe, generator, critic, prior=prior, seed=seed,
                                  max_steps=self.execution_steps, serial_backward=True,
                                  optimizer_options={"foreach": False, "fused": False})
        self.phase_receipts = {}

    def step(self):
        if self.construction_only or self.card is None:
            raise H1RefusedError("construction-only H1 fixture: training on the H1 law is forbidden")
        if self.completed_steps >= self.execution_steps:
            raise RuntimeError("declared execution prefix is complete")
        next_step = self.completed_steps + 1
        import line3_law  # builder B1, lazy
        batch = self.recipe.batch_size
        real = line3_law.sample_line3(batch, self.data_rng)
        # Draw both batches once, independently of whether the loss uses real_g (master order).
        real_g = line3_law.sample_line3(batch, self.generator_data_rng)
        for name, value in (("real", real), ("real_g", real_g)):
            if (not isinstance(value, torch.Tensor) or value.shape != (batch, 1)
                    or value.dtype != torch.float32):
                raise TypeError(f"sample_line3 must return a float32 ({batch}, 1) tensor for {name}")
        real, real_g = real.to(self.device), real_g.to(self.device)
        from experiments.forge.state import state_digest
        batch_digest = state_digest({"critic": real, "generator": real_g})
        self.batch_sequence_sha256 = hashlib.sha256(
            bytes.fromhex(self.batch_sequence_sha256) + bytes.fromhex(batch_digest)).hexdigest()
        with torch.autograd.set_multithreading_enabled(False):
            statistics = self.trainer.step(real, generator_real=real_g)
        self.completed_steps = next_step
        return statistics

    @torch.no_grad()
    def observe(self, n=1024, seed=713):
        if type(n) is not int or n <= 0 or type(seed) is not int or seed < 0:
            raise ValueError("held-out count and seed must be positive/nonnegative integers")
        if self.card is None:
            raise H1RefusedError("observe needs the frozen admitted card's thresholds")
        pins = served_law_pins(self.trainer, ROWS)
        sample_rng = torch.Generator(device=self.device).manual_seed(seed)
        samples = self.trainer.sample(n, generator=sample_rng, output_noise=False).detach().cpu()
        table = served_table(self.trainer, ROWS)
        if table.shape != (ROWS, 1):
            raise H1PinError(f"served table shape {table.shape} != ({ROWS}, 1)")
        table_sha = common.table_sha256(table)
        if not np.isfinite(table).all():
            # Amendment B-0: record, never score, a non-finite served table (exact_loop stops the run on it).
            exact = {"identity": common.ID_H1, "table": table, "table_sha256": table_sha,
                     "served_source": pins["served_source"], "pins": pins, "nonfinite": True,
                     "nonfinite_entries": int((~np.isfinite(table)).sum()), "membership_max_dev": None,
                     "membership_max_ratio": None, "membership_reason": served_pins.NONFINITE_MEMBERSHIP_REASON,
                     "card_sha256": self.card_sha256, "joint_gate_cross_check": None}
            return dict(metrics={}, passed=False, failed_bounds=["non-finite served table (exact validity FAIL)"],
                        views=[], exact=exact)
        max_dev, max_ratio = membership_stats(samples.numpy(), table)
        raw = self.exact_scorer(table, table_sha)
        passed, failed = joint_gate(raw, self.card)
        cross = gap_v3_cross_check(raw, self.card, passed)
        metrics = flatten_metrics(raw)
        import line3_law  # builder B1, lazy (display reference draws only)
        target = line3_law.sample_line3(n, torch.Generator(device="cpu").manual_seed(seed + TARGET_SEED_OFFSET))
        target = torch.as_tensor(target).detach().cpu().reshape(n, 1).to(torch.float32)
        whole = _view("Whole target law (1-D; y is a display offset)", target, samples, self.metadata)
        whole.update(aspect="auto", ylim=[-1.0, 1.0])
        cdf = dict(kind="line", title="Exact served table ECDF vs declared law CDF",
                   target=np.column_stack([CDF_GRID, _mixture_cdf(CDF_GRID)]), samples=_ecdf_path(table),
                   xlabel="x", ylabel="CDF", aspect="auto",
                   caption="256 served atoms (fixed_first_n, weights 1/256) against the allocation-weighted law CDF.")
        cells = np.asarray(raw.get("cell_masses", [np.nan] * 3), dtype=np.float64).reshape(-1)
        bars = dict(kind="bar", title="Cell masses: exact table vs 128/77/51 allocation",
                    target=np.asarray(ALLOCATION, dtype=np.float64) / ROWS,
                    samples=cells if cells.shape == (3,) else np.full(3, np.nan),
                    xlabel="cell c0, c1, c2", ylabel="probability mass",
                    caption="Mass is scored against the finite allocation (D1), not .5/.3/.2.")
        exact = {"identity": common.ID_H1, "table": table, "table_sha256": table_sha,
                 "served_source": pins["served_source"], "pins": pins, "membership_max_dev": max_dev,
                 "membership_max_ratio": max_ratio, "nonfinite": False,
                 "card_sha256": self.card_sha256, "joint_gate_cross_check": cross}
        return dict(metrics=metrics, passed=bool(passed), failed_bounds=list(failed),
                    views=[whole, cdf, bars], exact=exact)


def build_line3(case=None, *, device="cpu", seed=DEFAULT_SEED, recipe_name=None, max_steps=None, recipe=None,
                card=None, construction_only=False, fixture_class=Line3Fixture):
    """Construct under the same construction-RNG context and post-checks as api_contract.build."""
    case = line3_case() if case is None else case
    if recipe is not None:
        contract.validate_caller_objectives(recipe, provider="h1_host", kind="line3")
    with construction_rng(seed, device):
        fixture = fixture_class(case, device=device, seed=seed, recipe_name=recipe_name, max_steps=max_steps,
                                recipe=recipe, card=card, construction_only=construction_only)
    if not isinstance(fixture.recipe, Recipe):
        raise TypeError(f"{case['id']}: recipe must be the public particlegan.Recipe")
    contract.validate_caller_objectives(fixture.recipe, provider="h1_host", kind="line3")
    if not fixture.api_components or any(not isinstance(name, str) or not name for name in fixture.api_components):
        raise ValueError(f"{case['id']}: public API components must be identified")
    for name in ("step", "observe", "state_dict"):
        if not callable(getattr(fixture, name, None)):
            raise TypeError(f"{case['id']}: missing executable {name}")
    return fixture


# --------------------------------------------------------------------------------------------- run loop

class JsonlLog:
    """One JSON object per line, flushed per event, so `tail -f` works (SPEC-A 0.6)."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, event):
        line = json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event},
                          sort_keys=False, default=str)
        with open(self.path, "a") as handle:
            handle.write(line + "\n")
            handle.flush()


def _print_event(event):
    print(json.dumps(event, default=str), flush=True)


def _host_observe(fixture, n, seed):
    return fixture.observe(n=n, seed=seed)


def v3_source_identity(paths=None):
    """sha256 of v3 sources bound to an exact run: common, this module and the caller's explicit paths
    (run_h1 passes lib/line3_law.py, lib/exact_eval.py and run/run_h1.py)."""
    names = {"lib/common.py", "lib/h1_host.py"}
    names.update(paths or ())
    result = {}
    for name in sorted(names):
        path = common.V3 / name
        if path.is_file():
            result[name] = common.sha256_file(path)
    return result


def _receipt_skeleton(case, *, steps, samples, frames, seed, device, wall_cap_seconds, recipe_overrides=None,
                      v3_paths=()):
    boundaries = contract.evaluation_steps(steps, frames)
    metric_count = contract.metric_observations(case)
    metric_steps = contract.evaluation_steps(steps, min(steps, metric_count) + 1)
    evaluation_steps = sorted(set(boundaries) | set(metric_steps))
    required_terminal = case.get("terminal_observations", 5)
    receipt = {"schema": "particlegan_api_toy_run_v1", "runner": "v3/lib/h1_host.exact_loop", "case": case,
               "checkpoint_capabilities": api_run.json_value(case.get("checkpoint_capabilities", {})),
               "recipe": None, "requested_recipe_overrides": api_run.json_value(recipe_overrides or {}),
               "api_components": [], "source": api_run.source_identity(), "v3_source": v3_source_identity(v3_paths),
               "seed": seed,
               "runtime": {"python": platform.python_version(), "torch": str(torch.__version__),
                           "device": str(device), "cuda": torch.version.cuda,
                           "autograd_multithreading_enabled": torch.autograd.is_multithreading_enabled(),
                           "torch_threads": torch.get_num_threads()},
               "protocol": {"updates": steps, "default_updates": case["default_steps"],
                            "evaluation_samples": samples, "default_evaluation_samples": case["eval_samples"],
                            "evaluation_steps": evaluation_steps,
                            "metric_evaluation_steps": metric_steps, "media_steps": boundaries,
                            "metric_observations": metric_count, "media_frames": frames,
                            "terminal_observations": required_terminal,
                            "wall_cap_seconds": wall_cap_seconds},
               "timing": {"method": "monotonic elapsed execution",
                          "start": "immediately before fixture construction (exact_run) or loop entry",
                          "includes": "fixture initialization, updates, source binding, sampling and evaluation",
                          "excludes": "post-run artifact/media export"},
               "historical_results_changed": False, "observations": []}
    receipt["runtime"].update(deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
                              cudnn_benchmark=torch.backends.cudnn.benchmark,
                              matmul_tf32=torch.backends.cuda.matmul.allow_tf32,
                              cudnn_tf32=torch.backends.cudnn.allow_tf32)
    full = (steps >= case["default_steps"] and samples >= case["eval_samples"]
            and len(metric_steps) - 1 >= metric_count)
    return receipt, boundaries, metric_steps, evaluation_steps, required_terminal, full


def _status_for(error, blocked_errors):
    if isinstance(error, TimeoutError):
        return "INCOMPLETE"
    if isinstance(error, (contract.UnsupportedRecipeOverrides, H1PinError, *blocked_errors)):
        return "BLOCKED"
    return "ERROR"


def exact_loop(fixture, case, output, *, steps, scorer=None, seed=DEFAULT_SEED, frames=9, eval_samples=None,
               device="cpu", wall_cap_seconds=None, started=None, blocked_errors=(), on_check=None, log=None,
               check_state=True, exact_dir=None, exact_header=None, recipe_overrides=None, v3_paths=()):
    """api_run.run_case's update/observe loop on an already built fixture (SPEC-A 4.3 runner parity).

    `scorer(fixture, n, seed)` returns one observation (default: the host's own observe). An observation may carry
    an `exact` dict (table, table_sha256, served_source, pins, membership_max_dev); its tables go to
    `exact_dir/exact-tables.npz` (keys step{S}) and records to `exact_dir/exact-tap.json`, rewritten after every
    check. Deviation from run_case (AGENTS.md): BLOCKED/ERROR/INCOMPLETE keep verdict == status, never "FAIL".
    """
    from experiments.forge.state import state_digest
    scorer = _host_observe if scorer is None else scorer
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    exact_dir = output if exact_dir is None else Path(exact_dir)
    started = time.monotonic() if started is None else started
    samples = case["eval_samples"] if eval_samples is None else eval_samples
    if type(samples) is not int or samples < 1:
        raise ValueError("evaluation sample count must be positive")
    emit = _print_event if log is None else log
    receipt, boundaries, metric_steps, evaluation_steps, required_terminal, full = _receipt_skeleton(
        case, steps=steps, samples=samples, frames=frames, seed=seed, device=device,
        wall_cap_seconds=wall_cap_seconds, recipe_overrides=recipe_overrides, v3_paths=v3_paths)
    records, arrays = [], {}
    exact_tables, exact_records = {}, []
    # status RECORDING while checks are written; CLOSED (receipt COMPLETE) or the receipt's non-numerical status
    # once the run ends, so a scorer never takes an interrupted or failed tap for a finished one (fixer R4-7).
    exact_document = {"schema": served_pins.H1_SCHEMA, "runner": "h1_host.exact_loop", "identity": case["id"],
                      "master_commit": common.MASTER_COMMIT, "status": "RECORDING", "diverged_step": None,
                      "records": exact_records, **(exact_header or {})}
    completed = 0

    def save_exact(step, exact, before, key=None, **extra):
        exact = dict(exact)
        table = np.ascontiguousarray(np.asarray(exact.pop("table")), dtype=np.float32)
        if common.table_sha256(table) != exact.get("table_sha256"):
            raise RuntimeError("exact table sha256 does not match its record")
        exact_tables[key or f"step{step}"] = table
        exact_records.append(api_run.json_value({"step": step, **exact, "state_digest": before, **extra}))
        exact_dir.mkdir(parents=True, exist_ok=True)
        np.savez(exact_dir / "exact-tables.npz", **exact_tables)
        exact_document["tables_sha256"] = common.sha256_file(exact_dir / "exact-tables.npz")
        common.write_json(exact_dir / "exact-tap.json", exact_document)
        return exact

    def capture(step):
        before = state_digest(fixture.state_dict()) if check_state else None
        with api_run.isolated_evaluation():
            observation = dict(scorer(fixture, samples, seed + OBSERVATION_SEED_OFFSET))
            exact = observation.pop("exact", None)
            nonfinite = isinstance(exact, dict) and exact.get("nonfinite") is True
            record = None if nonfinite else contract.validate_observation(observation)
        if check_state and state_digest(fixture.state_dict()) != before:
            raise RuntimeError("evaluation changed training state or consumed a training RNG")
        if nonfinite:  # amendment B-0: record the non-finite check (pins already verified), then stop the run
            exact_document["diverged_step"] = step
            save_exact(step, exact, before, stopped_by="tap")
            emit({"case": case["id"], "step": step, "event": "diverged", "table_sha256": exact.get("table_sha256"),
                  "nonfinite_entries": exact.get("nonfinite_entries")})
            raise served_pins.ServedOutputDiverged(
                f"non-finite served table at update {step} (exact validity FAIL); the H1 host stopped the run")
        record.update(step=step, elapsed_seconds=time.monotonic() - started)
        for index, view in enumerate(record["views"]):
            for role in ("target", "samples"):
                view[role] = contract.array(view[role]).copy()
                arrays[f"step{step}_view{index}_{role}"] = view[role]
        if exact is not None:
            exact = save_exact(step, exact, before)
            record["exact"] = {key: value for key, value in exact.items() if key != "pins"} | {
                "pins_sha256": common.json_sha256(api_run.json_value(exact.get("pins", {})))}
        records.append(record)
        compact = {key: value for key, value in record.items() if key != "views"}
        compact["views"] = [{key: value for key, value in view.items()
                             if key not in {"target", "samples"}} for view in record["views"]]
        receipt["observations"].append(compact)
        if on_check is not None:
            on_check(step, record)
        emit({"case": case["id"], "step": step, "metric_passed": record["passed"],
              "elapsed_seconds": round(record["elapsed_seconds"], 3), "failed_bounds": record["failed_bounds"][:5]})

    def step_stop(stopped, error):
        """Fixer (B-0) in-update stop: fixture.step() raised inside update stopped+1. Never raises."""
        if not exact_tables or exact_document.get("diverged_step") is not None or exact_document.get("step_stop"):
            return
        head = f"{type(error).__name__}: {error}"
        note = {"step": stopped, "stopped_in_update": stopped + 1, "host_error": head}
        try:
            before = state_digest(fixture.state_dict()) if check_state else None
            with api_run.isolated_evaluation():
                pins = served_law_pins(fixture.trainer, ROWS)
                table = served_table(fixture.trainer, ROWS)
            if check_state and state_digest(fixture.state_dict()) != before:
                raise RuntimeError(f"post-failure read changed training state at update {stopped}")
            shape = next(iter(exact_tables.values())).shape
            if table.shape != shape:
                raise RuntimeError(f"post-failure served table shape {table.shape} != recorded {shape}")
        except H1PinError as pin:
            note.update(outcome="pins failed at the post-failure read (not a protocol check: stays ERROR)",
                        pin_failure=str(pin))
        except Exception as failure:  # noqa: BLE001 - a failed read never upgrades an ERROR
            note.update(outcome="post-failure read failed (stays ERROR)",
                        read_error=f"{type(failure).__name__}: {failure}")
        else:
            if not np.isfinite(table).all():
                key = f"stop{stopped}"
                exact_document["diverged_step"] = stopped
                exact = {"identity": case["id"], "table": table, "table_sha256": common.table_sha256(table),
                         "served_source": pins["served_source"], "pins": pins, "nonfinite": True,
                         "nonfinite_entries": int((~np.isfinite(table)).sum()), "membership_max_dev": None,
                         "membership_max_ratio": None, "membership_reason": served_pins.NONFINITE_MEMBERSHIP_REASON,
                         "card_sha256": getattr(fixture, "card_sha256", None), "joint_gate_cross_check": None}
                save_exact(stopped, exact, before, key=key, table_key=key, stopped_by=served_pins.STEP_STOP,
                           host_error=head, protocol_check=False, stopped_in_update=stopped + 1)
                emit({"case": case["id"], "step": stopped, "event": "diverged", "stopped_by": served_pins.STEP_STOP,
                      "stopped_in_update": stopped + 1, "table_sha256": exact["table_sha256"],
                      "nonfinite_entries": exact["nonfinite_entries"], "host_error": head})
                return
            note.update(outcome="served table finite after the failed update (stays ERROR)",
                        served_table_finite=True, table_sha256=common.table_sha256(table))
        exact_document["step_stop"] = note
        common.write_json(exact_dir / "exact-tap.json", exact_document)
        emit({"case": case["id"], "step": stopped, "event": "step_stop", **note})

    try:
        receipt["reproducibility"] = {
            "comparison_version": COMPARISON_VERSION,
            "initial_state_sha256": state_digest(fixture.state_dict()),
            "conditions": "case-owned architecture, prior, sampling, batch size, update budget and scoring cadence",
            "historical_evidence": "original source, seed and initialization retained; no regrading",
        }
        owner = getattr(fixture, "trainer", None) or fixture
        receipt["reproducibility"]["initial_models"] = {
            name: state_digest(module.state_dict()) for name in ("G", "D", "E", "prior")
            if isinstance(module := getattr(owner, name, None), torch.nn.Module)}
        receipt["recipe"] = api_run.json_value(fixture.recipe.to_dict())
        exact_document.update(recipe=receipt["recipe"], recipe_sha256=common.json_sha256(receipt["recipe"]),
                              runner_source_sha256=common.sha256_file(Path(__file__)))
        receipt["api_components"] = list(fixture.api_components)
        receipt["checkpoint_capabilities"] = api_run.json_value(getattr(fixture, "metadata", {}).get(
            "checkpoint_capabilities", case.get("checkpoint_capabilities", {})))
        receipt["source"] = api_run.source_identity()
        receipt["v3_source"] = v3_source_identity(v3_paths)
        emit({"case": case["id"], "event": "start", "updates": steps, "recipe_sha256":
              common.json_sha256(receipt["recipe"]), "initial_state_sha256":
              receipt["reproducibility"]["initial_state_sha256"]})
        for step in range(steps + 1):
            if wall_cap_seconds is not None and time.monotonic() - started >= wall_cap_seconds:
                raise TimeoutError("declared wall cap reached; unchanged full protocol is incomplete")
            if step:
                try:
                    fixture.step()
                except Exception as error:
                    step_stop(completed, error)
                    raise
                completed = step
            if step not in evaluation_steps:
                continue
            capture(step)
        if wall_cap_seconds is not None and time.monotonic() - started >= wall_cap_seconds:
            raise TimeoutError("declared wall cap reached; complete acquisition exceeded the frozen resource allowance")
        terminal = [record for record in records if record["step"] > 0
                    and record["step"] in metric_steps][-required_terminal:]
        sustained = len(terminal) == required_terminal and all(record["passed"] for record in terminal)
        failed = list(records[-1]["failed_bounds"])
        if not full:
            failed.append("default budget, evaluation draw count or metric cadence not completed")
        if not sustained:
            failed.append(f"last {required_terminal} post-update metric observations do not all pass")
        receipt.update(status="COMPLETE", metric_passed=records[-1]["passed"],
                       sustained_metric_passed=sustained, default_protocol_complete=full,
                       passed=full and sustained, verdict="PASS" if full and sustained else "FAIL",
                       failed_bounds=failed, completed_updates=completed)
    except Exception as error:
        status = _status_for(error, tuple(blocked_errors))
        receipt.update(status=status, passed=False, verdict=status,
                       failed_bounds=[f"API execution or metric error: {type(error).__name__}: {error}"],
                       completed_updates=completed, default_protocol_complete=False)
        if status == "BLOCKED":   # amendment B-1: failure messages + served_pins classes (H1 symmetry; no decision)
            failures = list(getattr(error, "failures", None) or [str(error)])
            classes = [list(c) for c in served_pins.classify_pin_failures(failures)]
            receipt.update(blocked_failures=failures, blocked_pin_classes=classes)
            exact_document.update(blocked_reason=str(error), blocked_failures=failures, blocked_pin_classes=classes)
        if isinstance(error, TimeoutError) and completed > 0 and (not records or records[-1]["step"] != completed):
            try:
                capture(completed)  # Actual terminal state; never another update.
                receipt["partial_terminal_observation_added"] = True
            except Exception as capture_error:
                receipt["failed_bounds"].append(f"partial goal observation unavailable: {capture_error}")
    receipt = _finish(fixture, case, output, receipt, records, arrays, boundaries, steps, started, emit)
    if exact_records or (exact_dir / "exact-tap.json").exists() or receipt["status"] == "BLOCKED":
        exact_document["status"] = "CLOSED" if receipt["status"] == "COMPLETE" else receipt["status"]
        common.write_json(exact_dir / "exact-tap.json", exact_document)
    return receipt


def _finish(fixture, case, output, receipt, records, arrays, boundaries, steps, started, emit):
    receipt["elapsed_seconds"] = time.monotonic() - started
    if "reproducibility" in receipt and hasattr(fixture, "batch_sequence_sha256"):
        receipt["reproducibility"]["batch_sequence_sha256"] = fixture.batch_sequence_sha256
    receipt["artifacts"] = {}
    receipt["gif_frames"] = 0
    if records:
        try:
            np.savez_compressed(output / "observations.npz", **arrays)
            receipt["artifacts"]["observations.npz"] = {
                "sha256": api_run.file_hash(output / "observations.npz"),
                "bytes": (output / "observations.npz").stat().st_size}
            torch.save(fixture.state_dict(), output / "final-state.pt")
            receipt["artifacts"]["final-state.pt"] = {
                "sha256": api_run.file_hash(output / "final-state.pt"),
                "bytes": (output / "final-state.pt").stat().st_size,
                "checkpoint_capabilities": receipt["checkpoint_capabilities"]}
            gif = output / "goal.gif"
            media_records = [record for record in records if record["step"] in boundaries]
            if receipt["status"] != "COMPLETE" and not any(
                    record["step"] == records[-1]["step"] for record in media_records):
                media_records.append(records[-1])
            api_run.render_gif(case, media_records, gif,
                               full_budget=receipt.get("default_protocol_complete", False), requested_steps=steps,
                               final_verdict=(receipt["verdict"] if receipt["status"] == "COMPLETE" else
                                              f"{receipt['status']}: {receipt['failed_bounds'][0]}"))
            receipt["artifacts"]["goal.gif"] = {"sha256": api_run.file_hash(gif), "bytes": gif.stat().st_size}
            receipt["gif_frames"] = len(media_records)
        except Exception as error:
            receipt.update(passed=False, verdict="ERROR", status="ERROR")
            receipt["failed_bounds"].append(f"goal media/state error: {type(error).__name__}: {error}")
    receipt["source_unchanged"] = all((contract.ROOT / path).is_file() and
                                      api_run.file_hash(contract.ROOT / path) == expected
                                      for path, expected in receipt["source"]["files_sha256"].items())
    receipt["v3_source_unchanged"] = all((common.V3 / path).is_file() and
                                         common.sha256_file(common.V3 / path) == expected
                                         for path, expected in receipt.get("v3_source", {}).items())
    if not (receipt["source_unchanged"] and receipt["v3_source_unchanged"]):
        receipt.update(passed=False, verdict="ERROR", status="ERROR")
        receipt["failed_bounds"].append("source changed during execution")
    api_run.write_json(output / "receipt.json", receipt)
    emit({"case": case["id"], "event": "end", "status": receipt["status"], "verdict": receipt["verdict"],
          "completed_updates": receipt.get("completed_updates"), "receipt_sha256":
          common.sha256_file(output / "receipt.json")})
    return receipt


@reproducible_execution
def exact_run(case, output, *, build, steps=None, scorer=None, seed=DEFAULT_SEED, device="cpu", frames=9,
              eval_samples=None, wall_cap_seconds=None, blocked_errors=(), on_check=None, log=None,
              check_state=True, exact_dir=None, exact_header=None, v3_paths=()):
    """run_case's whole execution (reproducible_execution context, output dir, construction, loop) with an injected
    `build()` so the same loop serves the H1 host and the master ring8 control (runner parity)."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    steps = case["default_steps"] if steps is None else steps
    started = time.monotonic()
    try:
        fixture = build()
    except Exception as error:
        emit = _print_event if log is None else log
        samples = case["eval_samples"] if eval_samples is None else eval_samples
        receipt = _receipt_skeleton(case, steps=steps, samples=samples, frames=frames, seed=seed, device=device,
                                    wall_cap_seconds=wall_cap_seconds, v3_paths=v3_paths)[0]
        status = _status_for(error, tuple(blocked_errors))
        receipt.update(status=status, passed=False, verdict=status, completed_updates=0,
                       default_protocol_complete=False,
                       failed_bounds=[f"API execution or metric error: {type(error).__name__}: {error}"])
        return _finish(None, case, output, receipt, [], {}, [], steps, started, emit)
    return exact_loop(fixture, case, output, steps=steps, scorer=scorer, seed=seed, frames=frames,
                      eval_samples=eval_samples, device=device, wall_cap_seconds=wall_cap_seconds, started=started,
                      blocked_errors=blocked_errors, on_check=on_check, log=log, check_state=check_state,
                      exact_dir=exact_dir, exact_header=exact_header, v3_paths=v3_paths)

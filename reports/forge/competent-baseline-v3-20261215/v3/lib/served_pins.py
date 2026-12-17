"""served_pins: the served-law pin rules as pure functions of a recorded pin dict (policy v3, step A fixer).

Fixer finding R4-7: the scorer must not trust a runner's COMPLETE status alone. The exact tap (lib/tap.py,
schema TAP_SCHEMA) and the H1 host (lib/h1_host.py, schema H1_SCHEMA) build their pin dicts from live objects and
take their failure lists from THESE functions, so the runner and the scorer (lib/score_cells.py, re-checking every
recorded check) apply one rule set. Stdlib only: no master import, no torch, no numpy.

Each function returns a list of failure strings (empty = every pin holds). A recorded pin dict that lacks a pin
fails ("recorded pin missing"); live pin dicts always carry every key.

Amendment B-1 (INELIGIBLE candidates): every pin failure message is classified "config" or "runtime"
(``classify_pin_failures`` -> [(class, message)]). "config" = a declared served-law configuration: prior class /
exact sample path, prior code_law, recipe.prior_kind, prior num_particles, DV12 / continuous_policy, routed
row_policy, trainer postprocesses, host kind scoring output-noise draws. "runtime" = served state not identifiable,
recorded rows, serve_call, weights, served_source formula, membership ("served draw not a table row"), table shape,
unknown served-law mechanism, missing recorded pins, and ANY message the classifier does not recognise (unknown ->
runtime). A BLOCKED gating pure-atom cell whose every pin failure is config-class AND whose master recipe declaration
independently implies a config failure (``recipe_implied_config``, re-derived by score_cells from
``particlegan.get_recipe(name).to_dict()``) is INELIGIBLE (outside the cohort: excluded from the competence
determination, never FAIL, never undetermined). A runtime pin failure stays BLOCKED (competence undetermined).

Fixer (B-1), extension awaiting main-session ratification (master build refusal of a declared configuration): master
``GANTrainer.__init__`` (particlegan/training.py:683-685) refuses a recipe whose ``row_policy`` is not 'independent'
BEFORE any fixture exists, so the exact tap never attaches and no pin can be read. ``BUILD_REFUSALS`` enumerates
such refusals ({category: (exception type, master message verbatim)}). A run whose receipt head is EXACTLY one of
them (zero updates, no observation, no fixture) and whose master recipe declaration implies that category is a
config-class BLOCK with the failure message ``build_refusal_failures(head, declaration)`` (classified "config",
category "routed"); the tap records it with ``blocked_source = BUILD_REFUSAL_SOURCE`` (a pin BLOCK records
``TAP_PIN_SOURCE``). Any other build exception stays ERROR. Withdrawing the mapping = removing the entry from
``BUILD_REFUSALS`` (runner: ERROR again; scorer: a recorded build-refusal BLOCK is INVALID).
"""
from __future__ import annotations

import math
import re

TAP_SCHEMA = "competent_baseline_v3_exact_tap_v1"     # lib/tap.py ExactTap records ("checks")
H1_SCHEMA = "v3-exact-tap-v1"                         # lib/h1_host.exact_loop records ("records")
CHECK_LIST_KEY = {TAP_SCHEMA: "checks", H1_SCHEMA: "records"}

# Amendment B-0: a protocol check whose served table holds a non-finite value is recorded (not refused) with
# nonfinite=true and membership null for this reason; such a check may only be the LAST one of a DIVERGED cell.
NONFINITE_MEMBERSHIP_REASON = "not computed: non-finite"
DIVERGED_FAIL_KIND = "diverged_nonfinite"
MASTER_NONFINITE_REFUSAL = "the vector gate needs nonempty, finite row-major points"   # master api_vectors.py:817
RECEIPT_ERROR_PREFIX = "API execution or metric error: "   # run_case / h1_host.exact_loop receipt head on an exception

# Who stopped the run on the recorded non-finite served output (the LAST record of a DIVERGED cell):
#   "host": at a protocol check the host refused the non-finite points (master score_case raised);
#   "tap":  at a protocol check the host accepted them and the exact tap / H1 loop stopped the run;
#   "step": fixer (B-0) in-update stop: the host's step() raised inside update S+1 (e.g. the recipe's own non-finite
#           guard) and the post-failure read of the served output at completed update S is non-finite with verified
#           pins. Not a protocol check: table key "stop{S}", protocol_check false, stopped_in_update S+1.
CHECK_STOPS = ("host", "tap")
STEP_STOP = "step"


class ServedOutputDiverged(RuntimeError):
    """The runner stops a run whose served table at a protocol check is non-finite (pins verified, check recorded)."""


def stop_marker_failures(stopped_by, head, host_error=None):
    """One rule (runner and scorer) tying the receipt's head to the recorded stop of a DIVERGED run. ``head`` is the
    receipt's failed_bounds[0]; ``host_error`` the "<Type>: <message>" the tap/capture recorded for the exception.
    host: master's non-finite refusal heads the receipt (and equals the recorded host error when one is recorded);
    tap: ServedOutputDiverged heads the receipt; step: the receipt head is exactly the recorded step() exception."""
    head = head if isinstance(head, str) else ""
    if stopped_by == "host":
        if MASTER_NONFINITE_REFUSAL not in head:
            return [f"receipt head {head!r} is not master's non-finite refusal (stopped_by='host')"]
        if host_error is not None and head != RECEIPT_ERROR_PREFIX + str(host_error):
            return [f"receipt head {head!r} is not the recorded host refusal {host_error!r}"]
        return []
    if stopped_by == "tap":
        return [] if "ServedOutputDiverged" in head else [
            f"receipt head {head!r} is not the tap's ServedOutputDiverged stop (stopped_by='tap')"]
    if stopped_by == STEP_STOP:
        if not isinstance(host_error, str) or not host_error:
            return ["in-update stop records no step() exception"]
        return [] if head == RECEIPT_ERROR_PREFIX + host_error else [
            f"receipt head {head!r} is not the recorded step() exception {host_error!r} (stopped_by='step')"]
    return [f"unknown stopped_by {stopped_by!r}"]


TAP_WEIGHTS = "uniform_by_row_position"
H1_WEIGHTS = "1/rows by row position (fixed_first_n)"

TAP_KEYS = ("prior_class", "prior_sample_is_ParticlePrior_sample", "prior_sample_indices_is_ParticlePrior_sample_indices",
            "prior_code_law", "prior_num_particles", "rows", "recipe_prior_kind", "recipe_continuous_policy",
            "policy_controller", "recipe_row_policy", "policy_routed_control", "trainer_postprocesses", "host_kind",
            "host_observe_output_noise", "serve_call", "recipe_serve_average", "serve_settled", "serve_after_step",
            "serve_swapped", "served_source", "weights")
H1_KEYS = ("prior_class", "prior_sample_is_ParticlePrior_sample", "prior_sample_indices_is_ParticlePrior_sample_indices",
           "code_law", "recipe_prior_kind", "recipe_prior_code_law", "num_particles", "continuous_policy",
           "latent_controller_active", "routed_control_active", "feature_selection_active", "row_policy",
           "row_semantics", "generation_hook", "postprocesses", "serve_ema", "serve_output_noise", "serve_average",
           "serve_settled", "serve_after_step", "serve_swapped", "served_source", "weights")


def _missing(pins, keys):
    if not isinstance(pins, dict):
        return ["recorded pins are not an object"]
    miss = [k for k in keys if k not in pins]
    return [f"recorded pin missing: {', '.join(miss)}"] if miss else []


def _expected_source(serve_average, settled):
    try:
        sa = float(serve_average)
    except (TypeError, ValueError):
        return None
    return "averaged" if (math.isfinite(sa) and sa > 0 and settled is True) else "fast"


def tap_pin_failures(pins, rows):
    """Failure list of the output-only exact tap's pins (SPEC-A 4.1 / D7). The tap calls this on its live pin dict
    (messages unchanged from step A); the last four checks (rows, serve call, weights, served-source formula) hold by
    construction on a live dict and catch an edited or forged recorded dict."""
    miss = _missing(pins, TAP_KEYS)
    if miss:
        return miss
    failures = []
    if pins["prior_sample_is_ParticlePrior_sample"] is not True or \
            pins["prior_sample_indices_is_ParticlePrior_sample_indices"] is not True:
        failures.append(f"prior {pins['prior_class']} does not use the exact ParticlePrior.sample/sample_indices "
                        "(not an enumerable table law)")
    if pins["prior_code_law"] != "table":
        failures.append(f"prior.code_law={pins['prior_code_law']!r} (pin 'table')")
    if pins["recipe_prior_kind"] != "particles":
        failures.append(f"recipe.prior_kind={pins['recipe_prior_kind']!r} (pin 'particles')")
    if pins["prior_num_particles"] != rows:
        failures.append(f"prior.num_particles={pins['prior_num_particles']} != rows={rows}")
    if pins["policy_controller"] is not None or pins["recipe_continuous_policy"] is not None:
        failures.append(f"DV12/latent perturbation active: recipe.continuous_policy={pins['recipe_continuous_policy']!r}, "
                        f"trainer.policy.controller={pins['policy_controller']} (served draws are not table rows)")
    if pins["policy_routed_control"] is not None or pins["recipe_row_policy"] not in (None, "independent"):
        failures.append(f"routed control active: recipe.row_policy={pins['recipe_row_policy']!r}, "
                        f"trainer.policy.routed_control={pins['policy_routed_control']}")
    if pins["trainer_postprocesses"] is not False:
        failures.append("trainer._postprocesses is True (manipulator output postprocessing)")
    if pins["host_observe_output_noise"] is not False:
        failures.append(f"host kind {pins['host_kind']!r} scores output-noise draws")
    source = pins["served_source"]
    if pins["serve_after_step"] and pins["serve_swapped"] != (source == "averaged"):
        failures.append(f"served state not identifiable: served_source={source!r} but averaged-weights swap "
                        f"present={pins['serve_swapped']}")
    if not pins["serve_after_step"] and source == "averaged":
        failures.append("served state not identifiable: settled average but serve_after_step=False (modules hold the live iterate)")
    if pins["rows"] != rows:
        failures.append(f"recorded rows={pins['rows']} != {rows}")
    call = {"ema": False, "output_noise": False, "fixed_first_n": True, "seed": 0, "n": int(rows)}
    if pins["serve_call"] != call:
        failures.append(f"recorded serve_call {pins['serve_call']!r} != declared {call!r}")
    if pins["weights"] != TAP_WEIGHTS:
        failures.append(f"recorded weights {pins['weights']!r} != {TAP_WEIGHTS!r}")
    if source != _expected_source(pins["recipe_serve_average"], pins["serve_settled"]):
        failures.append(f"recorded served_source {source!r} does not follow serve_average/settled")
    return failures


def h1_pin_failures(pins, rows):
    """Problem list of the H1 host's pins (h1_host.served_law_pins calls this on its live dict; messages unchanged).
    The last three checks (serve call, weights, served-source formula) hold by construction on a live dict."""
    miss = _missing(pins, H1_KEYS)
    if miss:
        return miss
    problems = []
    if pins["prior_sample_is_ParticlePrior_sample"] is not True or \
            pins["prior_sample_indices_is_ParticlePrior_sample_indices"] is not True:
        problems.append(f"prior sampling is not exact ParticlePrior ({pins['prior_class']})")
    if pins["code_law"] != "table":
        problems.append(f"prior code_law {pins['code_law']!r} != 'table'")
    if pins["recipe_prior_kind"] != "particles":
        problems.append(f"recipe.prior_kind {pins['recipe_prior_kind']!r} != 'particles'")
    if pins["recipe_prior_code_law"] not in (None, "table"):
        problems.append(f"recipe.prior_code_law {pins['recipe_prior_code_law']!r}")
    if pins["num_particles"] != rows:
        problems.append(f"num_particles {pins['num_particles']} != {rows}")
    if pins["continuous_policy"] is not None or pins["latent_controller_active"] is not False:
        problems.append(f"DV12/latent perturbation on (continuous_policy={pins['continuous_policy']!r})")
    if pins["routed_control_active"] is not False or pins["row_policy"] != "independent" \
            or pins["row_semantics"] != "independent":
        problems.append("routed/conditional row control on")
    if pins["feature_selection_active"] is not False:
        problems.append("feature-cell selection on")
    if pins["postprocesses"] is not False:
        problems.append("prior postprocesses generated outputs")
    if pins["serve_after_step"] and pins["serve_swapped"] != (pins["served_source"] == "averaged"):
        problems.append(f"served state not identifiable (source {pins['served_source']!r}, "
                        f"averaged swap present={pins['serve_swapped']})")
    if not pins["serve_after_step"] and pins["served_source"] == "averaged":
        problems.append("served state not identifiable (settled average but serve_after_step=False)")
    if pins["serve_ema"] is not False or pins["serve_output_noise"] is not False:
        problems.append(f"recorded serve call ema={pins['serve_ema']!r}, output_noise={pins['serve_output_noise']!r}")
    if pins["weights"] != H1_WEIGHTS:
        problems.append(f"recorded weights {pins['weights']!r} != {H1_WEIGHTS!r}")
    if pins["served_source"] != _expected_source(pins["serve_average"], pins["serve_settled"]):
        problems.append(f"recorded served_source {pins['served_source']!r} does not follow serve_average/settled")
    return problems


def recorded_pin_failures(schema, pins, rows):
    """Re-verify one recorded check's pins under the rule set of the tap that wrote it."""
    if schema == TAP_SCHEMA:
        return tap_pin_failures(pins, rows)
    if schema == H1_SCHEMA:
        return h1_pin_failures(pins, rows)
    return [f"unknown exact-tap schema {schema!r}"]


def membership_ok(ratio):
    """A recorded membership_max_ratio passes iff it is a finite number <= 1 (every draw within tolerance)."""
    if isinstance(ratio, bool):
        return False
    try:
        r = float(ratio)
    except (TypeError, ValueError):
        return False
    return math.isfinite(r) and r <= 1.0


def nonfinite_check_failures(schema, check, rows):
    """Failure list of a recorded NON-FINITE check (amendment B-0): it must say nonfinite=true, its pins must verify,
    and membership must be null with the declared reason (never a number: membership is not computed on a non-finite
    table)."""
    if not isinstance(check, dict):
        return ["the non-finite check is not an object"]
    step = check.get("step")
    out = []
    if check.get("nonfinite") is not True:
        out.append(f"step {step}: last check is not marked nonfinite=true")
    fails = recorded_pin_failures(schema, check.get("pins"), rows)
    if fails:
        out.append(f"step {step}: served-law pins fail: {'; '.join(fails)}")
    if check.get("membership_max_ratio") is not None or check.get("membership_max_dev") is not None:
        out.append(f"step {step}: non-finite check records a membership value (must be null)")
    if check.get("membership_reason") != NONFINITE_MEMBERSHIP_REASON:
        out.append(f"step {step}: membership_reason {check.get('membership_reason')!r} "
                   f"!= {NONFINITE_MEMBERSHIP_REASON!r}")
    stopped_by = check.get("stopped_by")
    if stopped_by == STEP_STOP:   # fixer (B-0): in-update stop, never a protocol check
        if check.get("protocol_check") is not False or check.get("table_key") != f"stop{step}" \
                or check.get("stopped_in_update") != (step + 1 if isinstance(step, int) else None):
            out.append(f"step {step}: in-update stop record needs protocol_check false, table_key 'stop{step}' and "
                       f"stopped_in_update {step + 1 if isinstance(step, int) else '?'}")
        if not isinstance(check.get("host_error"), str) or not check.get("host_error"):
            out.append(f"step {step}: in-update stop records no step() exception")
    elif stopped_by in CHECK_STOPS:
        if check.get("protocol_check") is False or check.get("table_key", f"step{step}") != f"step{step}":
            out.append(f"step {step}: a check stop must be a protocol check with table_key 'step{step}'")
    else:
        out.append(f"step {step}: unknown stopped_by {stopped_by!r}")
    return out


def tap_document_failures(tap, rows, *, diverged=False):
    """Every reason a recorded exact-tap document cannot back a COMPLETE exact cell (empty = verified).

    diverged=True (amendment B-0, only for a DIVERGED cell): the document may be CLOSED or terminal (DIVERGED/ERROR:
    the run stopped on the non-finite check, with no tap error recorded) and its LAST check must be a verified
    non-finite check (membership null) at the document's diverged_step; every earlier check obeys the ordinary rules.
    diverged=False: any non-finite check, or a recorded diverged_step, is a failure."""
    if not isinstance(tap, dict):
        return ["exact-tap.json is not a tap document"]
    schema = tap.get("schema")
    if schema not in CHECK_LIST_KEY:
        return [f"unknown exact-tap schema {schema!r}"]
    out = []
    allowed = ("CLOSED", "DIVERGED", "ERROR") if diverged else ("CLOSED",)
    if tap.get("status") not in allowed:
        out.append(f"tap status {tap.get('status')!r} (a {'DIVERGED' if diverged else 'scored'} cell needs "
                   f"{' or '.join(allowed)})")
    if tap.get("blocked_reason") or tap.get("error"):
        out.append(f"tap recorded blocked_reason={tap.get('blocked_reason')!r} error={tap.get('error')!r}")
    checks = tap.get(CHECK_LIST_KEY[schema])
    if not isinstance(checks, list) or not checks:
        return out + ["tap has no recorded checks"]
    ordinary = checks[:-1] if diverged else checks
    for c in ordinary:
        step = c.get("step") if isinstance(c, dict) else None
        if not isinstance(c, dict):
            out.append("a recorded check is not an object")
            continue
        if c.get("nonfinite") is True:
            out.append(f"step {step}: non-finite served table"
                       + (" before the last check" if diverged else " (only a DIVERGED cell may end on one)"))
            continue
        fails = recorded_pin_failures(schema, c.get("pins"), rows)
        if fails:
            out.append(f"step {step}: served-law pins fail: {'; '.join(fails)}")
        if not membership_ok(c.get("membership_max_ratio")):
            out.append(f"step {step}: membership_max_ratio {c.get('membership_max_ratio')!r} (needs finite <= 1)")
    if diverged:
        last = checks[-1]
        out += nonfinite_check_failures(schema, last, rows)
        if isinstance(last, dict) and "diverged_step" in tap and tap.get("diverged_step") != last.get("step"):
            out.append(f"tap diverged_step {tap.get('diverged_step')!r} != last check step {last.get('step')!r}")
        if tap.get("diverged_step") is None:
            out.append("tap records no diverged_step")
    elif tap.get("diverged_step") is not None:
        out.append(f"tap records diverged_step {tap.get('diverged_step')!r} (only a DIVERGED cell may)")
    return out


# ---------------------------------------------------------------- amendment B-1: pin-failure classes
PIN_CONFIG = "config"     # a declared served-law configuration: the candidate is outside the pure-atom cohort
PIN_RUNTIME = "runtime"   # anything else (unknown -> runtime): the cell stays BLOCKED, competence undetermined

# (category, fullmatch pattern) of the config-class failure messages written by tap_pin_failures (ExactTap) and
# h1_pin_failures (H1 host). "[^;]*" keeps a "; "-joined list from classifying as one config message.
_CONFIG_PATTERNS = (
    ("prior_class", r"prior [^;]* does not use the exact ParticlePrior\.sample/sample_indices "
                    r"\(not an enumerable table law\)"),
    ("prior_class", r"prior sampling is not exact ParticlePrior \([^;]*\)"),
    ("prior_code_law", r"prior\.code_law=[^;]* \(pin 'table'\)"),
    ("prior_code_law", r"prior code_law [^;]* != 'table'"),
    ("prior_code_law", r"recipe\.prior_code_law [^;]*"),
    ("prior_kind", r"recipe\.prior_kind=[^;]* \(pin 'particles'\)"),
    ("prior_kind", r"recipe\.prior_kind [^;]* != 'particles'"),
    ("num_particles", r"prior\.num_particles=[^;]* != rows=\d+"),
    ("num_particles", r"num_particles [^;]* != \d+"),
    ("dv12", r"DV12/latent perturbation active: recipe\.continuous_policy=[^;]*"),
    ("dv12", r"DV12/latent perturbation on \(continuous_policy=[^;]*\)"),
    ("routed", r"routed control active: recipe\.row_policy=[^;]* \(master GANTrainer refused to build the host: "
               r"no trainer, no update, no served table\)"),     # fixer (B-1): build_refusal_failures
    ("routed", r"routed control active: recipe\.row_policy=[^;]*"),
    ("routed", r"routed/conditional row control on"),
    ("postprocesses", r"trainer\._postprocesses is True \(manipulator output postprocessing\)"),
    ("postprocesses", r"prior postprocesses generated outputs"),
    ("host_output_noise", r"host kind [^;]* scores output-noise draws"),
)
CONFIG_LABELS = {"dv12": "DV12/latent perturbation", "routed": "routed row control",
                 "prior_kind": "non-particle prior", "prior_class": "non-particle prior",
                 "prior_code_law": "non-table prior code law", "num_particles": "prior rows != table rows",
                 "postprocesses": "output postprocessing", "host_output_noise": "host scores output-noise draws"}


# Config categories a recipe declaration speaks to: a recorded failure in one of these that the declaration does not
# imply contradicts it (score_cells: INVALID). prior_class may also come from a host-owned prior manipulator, and
# num_particles / postprocesses / host_output_noise are host-owned, so the declaration is silent on them.
RECIPE_LEVEL_CONFIG = ("dv12", "routed", "prior_kind", "prior_code_law")


def pin_failure_category(message):
    """The config category of one pin-failure message, or None (runtime: not a recognised config message)."""
    if not isinstance(message, str):
        return None
    for category, pattern in _CONFIG_PATTERNS:
        if re.fullmatch(pattern, message):
            return category
    return None


def classify_pin_failure(message):
    """'config' iff the message is a recognised declared served-law configuration failure, else 'runtime'."""
    return PIN_CONFIG if pin_failure_category(message) is not None else PIN_RUNTIME


def classify_pin_failures(messages):
    """[(class, message)] for a recorded list of pin-failure messages (class 'config' | 'runtime'; unknown -> runtime).
    The ExactTap / H1 host record this beside a BLOCKED reason; score_cells re-classifies and never trusts the record."""
    return [(classify_pin_failure(m), m) for m in (messages or [])]


def recipe_implied_config(decl):
    """{category: text} of the config failures a master recipe declaration (``get_recipe(name).to_dict()``) implies on
    its own, independent of any recorded cell: continuous_policy not None (DV12/latent perturbation), row_policy not
    'independent' (routed row control), prior_kind != 'particles' (non-particle prior: also a non-ParticlePrior class),
    prior_code_law not 'table'. num_particles, postprocessing manipulators and the host kind are host-owned (the host
    overrides num_particles; manipulators are module configuration, not Recipe fields), so the declaration implies
    none of them."""
    if not isinstance(decl, dict):
        return {}
    out = {}
    if decl.get("continuous_policy") is not None:
        out["dv12"] = f"continuous_policy={decl['continuous_policy']!r}"
    if decl.get("row_policy") not in (None, "independent"):
        out["routed"] = f"row_policy={decl['row_policy']!r}"
    if decl.get("prior_kind", "particles") != "particles":
        out["prior_kind"] = out["prior_class"] = f"prior_kind={decl['prior_kind']!r}"
    if decl.get("prior_code_law") not in (None, "table"):
        out["prior_code_law"] = f"prior_code_law={decl['prior_code_law']!r}"
    return out


# ---------------------------------------------------------------- fixer (B-1): master build refusals (extension)
TAP_PIN_SOURCE = "tap_pin"                     # a BLOCK raised by a pin check of an attached tap
BUILD_REFUSAL_SOURCE = "master_build_refusal"  # master refused to construct the host for a declared configuration
DECLARATION_FIELDS = ("name", "continuous_policy", "row_policy", "prior_kind", "prior_code_law", "serve_average")
MASTER_ROUTED_BUILD_REFUSAL = ("GANTrainer requires row_policy='independent'; use E22Policy with RoutedRows and a "
                               "caller-owned loop for paired conditional contexts")   # master training.py:684-685
MASTER_BUILD_REFUSAL_SITE = "particlegan/training.py GANTrainer.__init__ (master 0.18.1, lines 683-685)"
# {category: (exception type name, master message verbatim)}. Extension awaiting main-session ratification; remove an
# entry to withdraw its mapping (runner: the run stays ERROR; scorer: a recorded build-refusal BLOCK is INVALID).
BUILD_REFUSALS = {"routed": ("ValueError", MASTER_ROUTED_BUILD_REFUSAL)}


def declaration_of(recipe):
    """The declaration fields recipe_implied_config reads, from a master Recipe object (``to_dict()``; a field
    to_dict omits is read from the attribute). Duck-typed: no master import here."""
    full = recipe.to_dict()
    return {k: (full[k] if k in full else getattr(recipe, k, None)) for k in DECLARATION_FIELDS}


def build_refusal_head(category):
    """The exact receipt head (run_case's failed_bounds[0]) of a declared master build refusal, or None."""
    ref = BUILD_REFUSALS.get(category)
    return None if ref is None else f"{RECEIPT_ERROR_PREFIX}{ref[0]}: {ref[1]}"


def build_refusal_category(head):
    """The config category whose declared master build refusal IS this receipt head (exact equality), or None."""
    for category in BUILD_REFUSALS:
        if isinstance(head, str) and head == build_refusal_head(category):
            return category
    return None


def build_refusal_failures(head, decl):
    """[failure message] iff ``head`` is exactly a declared master build refusal AND the master recipe declaration
    ``decl`` implies its category (recipe_implied_config); else []. The message is config-class (category "routed").
    One rule for the runner (deciding BLOCKED) and the scorer (re-deriving it from get_recipe(name))."""
    category = build_refusal_category(head)
    if category is None or category not in recipe_implied_config(decl):
        return []
    if category == "routed":
        return [f"routed control active: recipe.row_policy={decl['row_policy']!r} (master GANTrainer refused to "
                "build the host: no trainer, no update, no served table)"]
    return []

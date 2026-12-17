"""Output-only exact tap for master vector fixtures (policy v3, step A; SPEC-A section 4.1).

Binding decisions: D7 (ring8 re-declared as -exact identities measured through an output-only tap; the tap is a
declared sampling law, closest existing: enumerated_prior_without_output_noise; pins: table law, sigma 0 / eps 0,
output_noise false, DV12 off, served state named, weights by row position; if the API cannot deliver these the
result is BLOCKED with no sampled fallback), ruling 3 (exact scoring of the finite served law: the full row table
with its weights), D4 (exact sustained PASS is computed later from these tables, never here).

Amendment B-1 (INELIGIBLE candidates): a BLOCK records, beside ``blocked_reason`` and ``blocked_pins``, the
individual failure messages (``blocked_failures``) and their classes (``blocked_pin_classes`` = [[class, message],
...] from ``served_pins.classify_pin_failures``: "config" = declared served-law configuration such as DV12 or routed
row control, "runtime" = membership, served state, serve call, unknown mechanism, anything unrecognised). The tap
decides nothing from the classes: the cell stays BLOCKED (D7); score_cells re-derives eligibility.
Fixer (B-1) extension (awaiting main-session ratification): a pin BLOCK records ``blocked_source = "tap_pin"``. When
master refuses to BUILD the host for a declared served-law configuration (served_pins.BUILD_REFUSALS: GANTrainer's
routed-row refusal) the tap never attaches; the runner then calls ``set_build_refusal`` on the unattached tap, which
records the BLOCK with ``blocked_source = "master_build_refusal"``, ``blocked_pins`` null, no check, and a
``build_refusal`` block (receipt head, master site, the master recipe declaration of the named recipe). The failure
message comes from served_pins.build_refusal_failures; the tap still decides nothing (score_cells re-derives it).

The tap computes no thresholds and no verdicts. It wraps the fixture INSTANCE (bound-method attributes on the
instance; the master class, its functions and registries are never modified):
  * ``observe``: call the original ``observe(n, seed)`` unchanged, then (inside ``isolated_evaluation``) check the
    pins, read the 256-row served table with ``GANTrainer.sample(rows, generator=Generator.manual_seed(0),
    ema=False, output_noise=False, fixed_first_n=True)``, check that every just-scored served draw is a table row,
    and assert that the read changed no fixture state (``state_digest`` before == after).
    Amendment B-0 (DIVERGED): pins are checked first (a pin failure stays BLOCKED). A served table holding a
    non-finite value is never a TapPinError: the check is recorded (table saved to exact-tables.npz with its
    table_sha256, served_source, pins, nonfinite=true, membership null with reason "not computed: non-finite") and
    the run stops. If the host itself refused the non-finite points (master ``score_case`` raises inside the
    original ``observe``), the tap reads the same served table after the refusal (same pins, same isolation), records
    it with ``stopped_by="host"`` and re-raises the host's error unchanged; if the host accepted them, the tap stops
    the run with ``served_pins.ServedOutputDiverged`` (``stopped_by="tap"``). A finite table at a refusal is only
    noted (``host_refusal``); the run stays ERROR.
  * ``step``: marks "inside step()" so that an ``observe`` issued by the host's own prerequisite logic is never
    mistaken for a scoring check. Such a call is routed to a declared handler (the hold identity's exact
    prerequisite, run/run_exact_vector.py); with no handler it is an ERROR.
    Fixer (B-0), in-update stop: if the host's ``step()`` raises (e.g. the recipe's own guard "nonfinite ...
    protected gradient" inside update S+1 after the output went non-finite at a non-check update), the tap reads the
    served table once more AFTER the failure (completed update S, post-abort module state; same pins-first
    exact_read inside ``isolated_evaluation`` with the state-digest guard). Non-finite with verified pins -> the read
    is recorded as the run's LAST record (``stopped_by="step"``, ``protocol_check: false``, table key ``stop{S}``,
    ``stopped_in_update: S+1``, the exception as ``host_error``) and the run is diverged at S. A finite table, a pin
    failure or a failed read is only noted (``step_stop``): the run stays ERROR (never BLOCKED: this read is not a
    protocol check). The exception is re-raised unchanged, so the host's receipt is untouched.

Served-law mechanism attributes on master 0.18.1 (03ab6ad13), checked as pins:
  * DV12 / latent perturbation: ``trainer.policy.controller`` (particlegan/policy.py:412, a DataDriftController iff
    ``recipe.continuous_policy`` is not None); ``UpdatePolicy.generate`` perturbs served latents iff it is not None
    (policy.py:1070-1077).
  * routed control: ``trainer.policy.routed_control`` (policy.py:422, bound at policy.py:440 iff
    ``recipe.row_policy == "routed_paired"``).
  * manipulator postprocessing: ``trainer._postprocesses`` (particlegan/training.py:814).
  * served-average-settled: ``trainer._serve_settled()`` (training.py:923 -> policy.py:1141); served source formula
    as in ``GANTrainer._state_dict`` (training.py:1700); swap state ``trainer._fast`` (policy.py:391, set by
    ``_serve_apply`` policy.py:1149 at the end of each update, training.py:1604).
"""
from __future__ import annotations

import json
import os
import sys
import time
import types
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_V3 = Path(__file__).resolve().parents[1]
if str(_V3) not in sys.path:
    sys.path.insert(0, str(_V3))
from lib import common  # noqa: E402
from lib import served_pins  # noqa: E402  (pin rules shared with the scorer, fixer finding R4-7)

common.ensure_master_on_path()

import torch  # noqa: E402

SCHEMA = served_pins.TAP_SCHEMA            # "competent_baseline_v3_exact_tap_v1"
SAMPLING_LAW = {
    "declared": "enumerated_prior_without_output_noise (D7 output-only exact tap)",
    "serve_call": {"method": "particlegan.GANTrainer.sample", "ema": False, "output_noise": False,
                   "fixed_first_n": True, "generator": "torch.Generator(device).manual_seed(0)", "offset": 0},
    "weights": "1/rows per row, by row position (rows 0..rows-1 of the served particle table, each exactly once)",
    "pins": ["ParticlePrior.sample/sample_indices exact class methods", "prior.code_law == 'table'",
             "recipe.prior_kind == 'particles'", "prior.num_particles == rows", "no DV12/latent perturbation",
             "no routed control", "no manipulator postprocessing", "ema=False, output_noise=False (sigma 0)",
             "served state named (fast or settled average actually in the modules)"],
}
OUTPUT_NOISE_HOST_KINDS = ("native100", "grid100_mlp16", "grid100_res16_tanh")  # api_vectors.VectorFixture.observe
MEMBERSHIP_REL_TOL = 1e-5


class TapPinError(RuntimeError):
    """A served-law pin does not hold: the runner reports BLOCKED (never a sampled fallback).
    Amendment B-1: ``failures`` is the list of individual pin-failure messages (the reason is their "; " join; a
    single-reason error such as membership or an unknown mechanism has ``failures == [reason]``); the tap records
    them with their served_pins classes ("config" | "runtime")."""

    def __init__(self, reason, pins=None, failures=None):
        super().__init__(reason)
        self.reason = reason
        self.pins = pins
        self.failures = list(failures) if failures else [reason]


class TapInterferenceError(RuntimeError):
    """The tap's own read changed fixture state (ERROR, not BLOCKED)."""


ServedOutputDiverged = served_pins.ServedOutputDiverged   # the runner's stop on a non-finite served table (B-0)


class JsonLog:
    """One JSON object per line, flushed per event, so ``tail -f`` works (SPEC-A 0.6)."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def event(self, event, **fields):
        line = json.dumps({"ts": round(time.time(), 3), "event": event, **_jsonable(fields)}, sort_keys=False)
        with open(self.path, "a") as handle:
            handle.write(line + "\n")
            handle.flush()


def log_path(name):
    return common.V3 / "logs" / f"{name}.log"


def _jsonable(value):
    """JSON-safe copy (numpy/torch scalars and arrays, tuples, non-finite floats as strings)."""
    if isinstance(value, np.generic):
        return _jsonable(value.item())
    if isinstance(value, torch.Tensor):
        return _jsonable(value.detach().cpu().tolist())
    if isinstance(value, np.ndarray):
        return _jsonable(value.tolist())
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, float) and not np.isfinite(value):
        return str(value)
    return value


jsonable = _jsonable


def _master():
    from benchmarks.toy_audit.api_run import isolated_evaluation
    from experiments.forge.state import state_digest
    from particlegan.particle_prior import ParticlePrior
    return isolated_evaluation, state_digest, ParticlePrior


_MISSING = object()


def _attr(obj, name, owner):
    value = getattr(obj, name, _MISSING)
    if value is _MISSING:
        raise TapPinError(f"unknown served-law mechanism: {owner} has no attribute {name!r}")
    return value


def _qualname(obj):
    return None if obj is None else f"{type(obj).__module__}.{type(obj).__qualname__}"


def served_source(trainer):
    """'averaged' iff recipe.serve_average > 0 and the trainer reports the average as settled (training.py:1700)."""
    recipe = _attr(trainer, "recipe", "GANTrainer")
    settled_fn = _attr(trainer, "_serve_settled", "GANTrainer")
    settled = bool(settled_fn())
    return ("averaged" if float(recipe.serve_average) > 0 and settled else "fast"), settled


def served_law_pins(fixture, rows):
    """Every pin value (dict) and the list of failing pin reasons. Raises TapPinError for an unknown mechanism."""
    _, _, ParticlePrior = _master()
    metadata = _attr(fixture, "metadata", "fixture")
    if metadata.get("caller_owned"):
        raise TapPinError("unknown served-law mechanism: caller-owned half-frequency host has no GANTrainer.sample")
    trainer = _attr(fixture, "trainer", "fixture")
    recipe = _attr(trainer, "recipe", "GANTrainer")
    policy = _attr(trainer, "policy", "GANTrainer")
    prior = _attr(trainer, "prior", "GANTrainer")
    controller = _attr(policy, "controller", "UpdatePolicy")              # DV12 / latent perturbation
    routed = _attr(policy, "routed_control", "UpdatePolicy")              # routed control
    postprocesses = _attr(trainer, "_postprocesses", "GANTrainer")        # manipulator output postprocessing
    fast = _attr(policy, "_fast", "UpdatePolicy")                         # averaged weights swapped into modules
    serve_after_step = _attr(trainer, "serve_after_step", "GANTrainer")
    source, settled = served_source(trainer)
    kind = metadata.get("kind")
    pins = {
        "prior_class": _qualname(prior),
        "prior_sample_is_ParticlePrior_sample": type(prior).sample is ParticlePrior.sample,
        "prior_sample_indices_is_ParticlePrior_sample_indices": type(prior).sample_indices is ParticlePrior.sample_indices,
        "prior_code_law": getattr(prior, "code_law", None),
        "prior_num_particles": int(prior.num_particles) if hasattr(prior, "num_particles") else None,
        "rows": int(rows),
        "recipe_prior_kind": recipe.prior_kind,
        "recipe_prior_code_law": getattr(recipe, "prior_code_law", None),
        "recipe_continuous_policy": recipe.continuous_policy,
        "policy_controller": _qualname(controller),
        "recipe_row_policy": getattr(recipe, "row_policy", None),
        "policy_routed_control": _qualname(routed),
        "trainer_postprocesses": bool(postprocesses),
        "host_kind": kind,
        "host_observe_output_noise": kind in OUTPUT_NOISE_HOST_KINDS,
        "serve_call": {"ema": False, "output_noise": False, "fixed_first_n": True, "seed": 0, "n": int(rows)},
        "recipe_serve_average": float(recipe.serve_average),
        "serve_settled": settled,
        "serve_after_step": bool(serve_after_step),
        "serve_swapped": fast is not None,
        "served_source": source,
        "weights": "uniform_by_row_position",
    }
    # One rule set for the live tap and the scorer's re-check of the recorded pins (served_pins, fixer R4-7).
    failures = served_pins.tap_pin_failures(pins, rows)
    return pins, failures


def membership(draws, table):
    """Max-abs distance of every draw to its nearest table row; tolerance 1e-5 * (1 + max|x|) per draw."""
    draws = np.asarray(draws, dtype=np.float64)
    table = np.asarray(table, dtype=np.float64)
    if draws.ndim != 2 or table.ndim != 2 or draws.shape[1] != table.shape[1]:
        raise TapPinError(f"served draw/table shape mismatch: {draws.shape} vs {table.shape}")
    if not np.isfinite(table).all():
        # Amendment B-0: callers branch on a non-finite table first (recorded as nonfinite, membership null).
        raise ValueError("membership is not computed on a non-finite served table")
    if not np.isfinite(draws).all():
        raise TapPinError("served draw not a table row: non-finite draws with a finite table")
    dev = np.empty(len(draws))
    for start in range(0, len(draws), 1024):
        chunk = draws[start:start + 1024]
        dev[start:start + 1024] = np.abs(chunk[:, None, :] - table[None, :, :]).max(axis=2).min(axis=1)
    tol = MEMBERSHIP_REL_TOL * (1.0 + np.abs(draws).max(axis=1))
    ratio = dev / tol
    return {"max_dev": float(dev.max()) if len(dev) else 0.0, "max_ratio": float(ratio.max()) if len(dev) else 0.0,
            "violations": int((dev > tol).sum()), "draws": int(len(draws))}


class ExactTap:
    """SPEC-A 4.1. ``attach`` is passed as ``run_case(..., audit_fixture=tap.attach)``."""

    def __init__(self, rows=common.ROWS, dim=2, out_dir=None, log=None, *, identity=None):
        if out_dir is None:
            raise ValueError("ExactTap needs an out_dir")
        self.rows, self.dim, self.identity = int(rows), int(dim), identity
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.log = log if isinstance(log, JsonLog) or log is None else JsonLog(log)
        self.checks, self.tables = [], {}
        self.blocked = None          # pin reason (BLOCKED)
        self.blocked_pins = None
        self.blocked_failures = None     # amendment B-1: the individual pin-failure messages of the BLOCK
        self.blocked_pin_classes = None  # amendment B-1: served_pins.classify_pin_failures(blocked_failures)
        self.blocked_source = None       # fixer (B-1): served_pins.TAP_PIN_SOURCE | BUILD_REFUSAL_SOURCE
        self.build_refusal = None        # fixer (B-1): master build refusal evidence (no fixture ever existed)
        self.error = None            # any other failure inside the tap (ERROR)
        self.in_step_observe = None  # declared handler for observe() issued inside step() (hold prerequisite)
        self.fixture = None
        self.recipe = None
        self.closed = False
        self.diverged = None         # update S of the recorded non-finite check (amendment B-0)
        self.host_refusal = None     # the host refused a check's points while the served table was finite (note only)
        self.step_stop = None        # fixer (B-0): a step() exception whose post-failure read did not diverge (note)
        self._in_step = False
        self.tap_source_sha256 = common.sha256_file(__file__)
        self.tables_path = self.out_dir / "exact-tables.npz"
        self.records_path = self.out_dir / "exact-tap.json"

    # ---- wiring -------------------------------------------------------------------------------------------
    def attach(self, fixture):
        """Wrap this INSTANCE's observe/step (bound-method attributes on the instance; the class is untouched)."""
        if self.fixture is not None:
            raise RuntimeError("ExactTap is single-use: already attached")
        if "observe" in vars(fixture) or "step" in vars(fixture):
            raise RuntimeError("fixture instance already wrapped")
        self.fixture = fixture
        self.recipe = _jsonable(fixture.recipe.to_dict())
        original_observe, original_step = fixture.observe, fixture.step
        tap = self

        def observe(self_fixture, n=1024, seed=713):
            if tap._in_step:
                if tap.in_step_observe is None:
                    tap.error = (f"observe(n={n}, seed={seed}) called inside step() at update "
                                 f"{self_fixture.completed_steps} with no declared prerequisite handler")
                    tap._write()
                    raise RuntimeError(tap.error)
                return tap.in_step_observe(self_fixture, original_observe, n, seed)
            if tap.diverged is not None:
                tap.error = (f"observe(n={n}, seed={seed}) at update {self_fixture.completed_steps} after the "
                             f"recorded divergence at update {tap.diverged}")
                tap._write()
                raise RuntimeError(tap.error)
            try:
                result = original_observe(n=n, seed=seed)
            except Exception as error:
                tap._after_host_refusal(self_fixture, error, n, seed)
                raise
            tap._check(self_fixture, result, n, seed)
            return result

        def step(self_fixture):
            with tap.step_region(self_fixture):
                return original_step()

        fixture.observe = types.MethodType(observe, fixture)
        fixture.step = types.MethodType(step, fixture)
        self._write()
        if self.log:
            self.log.event("tap_attached", identity=self.identity, case=getattr(fixture, "case_id", None),
                           recipe_name=self.recipe.get("name"), rows=self.rows, dim=self.dim,
                           tap_source_sha256=self.tap_source_sha256)
        return fixture

    @contextmanager
    def inside_step(self):
        """Mark the enclosed observe as issued inside step() (no stop hook; use ``step_region`` for host code)."""
        previous, self._in_step = self._in_step, True
        try:
            yield
        finally:
            self._in_step = previous

    @contextmanager
    def step_region(self, fixture):
        """Host step() code: observe calls inside are in-step (prerequisite routing) and an exception leaving the
        region triggers the in-update stop read (``_after_step_failure``) before it is re-raised unchanged. Used by
        the tap's own step wrapper and by the declared test-only hold-prerequisite emulation (which master runs inside
        ``VectorFixture.step``)."""
        previous, self._in_step = self._in_step, True
        try:
            yield
        except Exception as error:
            self._in_step = previous
            self._after_step_failure(fixture, error)
            raise
        finally:
            self._in_step = previous

    # ---- reads --------------------------------------------------------------------------------------------
    def _serve_table(self, trainer):
        """The declared serve call (subclass only in tests to inject faults)."""
        generator = torch.Generator(device=trainer.device).manual_seed(0)
        table = trainer.sample(self.rows, ema=False, generator=generator, output_noise=False, fixed_first_n=True)
        return table.detach().cpu().numpy().astype(np.float32)

    def exact_read(self, fixture, draws):
        """Pins, served table and membership of ``draws``; asserts the read changed no state. Records nothing.
        Pins are checked before finiteness; a non-finite table returns ``nonfinite=True`` with membership None."""
        isolated_evaluation, state_digest, _ = _master()
        with isolated_evaluation():
            d0 = state_digest(fixture.state_dict())
            pins, failures = served_law_pins(fixture, self.rows)
            if failures:
                raise TapPinError("; ".join(failures), pins, failures)
            table = self._serve_table(fixture.trainer)
            if table.shape != (self.rows, self.dim):
                raise TapPinError(f"served table shape {table.shape} != declared ({self.rows}, {self.dim})", pins)
            nonfinite = not bool(np.isfinite(table).all())
            member = membership(draws, table) if (draws is not None and not nonfinite) else None
            if member is not None and member["violations"]:
                raise TapPinError(f"served draw not a table row: {member['violations']}/{member['draws']} draws, "
                                  f"max_dev={member['max_dev']:.3g}", pins)
            d1 = state_digest(fixture.state_dict())
        if d1 != d0:
            raise TapInterferenceError(f"exact tap read changed fixture state at update {fixture.completed_steps}")
        return {"table": table, "table_sha256": common.table_sha256(table), "pins": pins, "membership": member,
                "state_digest": d0, "served_source": pins["served_source"], "nonfinite": nonfinite}

    def set_blocked(self, error):
        """Record a TapPinError as this tap's BLOCK (reason, pins, failure messages and their B-1 classes)."""
        self.blocked, self.blocked_pins = error.reason, error.pins
        failures = list(getattr(error, "failures", None) or [error.reason])
        self.blocked_failures = failures
        self.blocked_pin_classes = [list(c) for c in served_pins.classify_pin_failures(failures)]
        self.blocked_source = served_pins.TAP_PIN_SOURCE

    def set_build_refusal(self, failures, head, declaration):
        """Fixer (B-1) extension: record master's refusal to BUILD the host for a declared served-law configuration
        as this (never attached) tap's BLOCK. ``failures`` = served_pins.build_refusal_failures(head, declaration)
        (non-empty); ``declaration`` = served_pins.declaration_of(get_recipe(name)). No pin was read, so
        ``blocked_pins`` stays null."""
        if self.fixture is not None or self.checks or self.tables or self.error or self.blocked:
            raise RuntimeError("a build refusal needs a tap that never attached and recorded nothing")
        if not failures or served_pins.build_refusal_failures(head, declaration) != list(failures):
            raise RuntimeError("build refusal failures do not follow from the receipt head and the declaration")
        self.set_blocked(TapPinError("; ".join(failures), None, failures))
        self.blocked_source = served_pins.BUILD_REFUSAL_SOURCE
        self.build_refusal = {"receipt_head": head, "category": served_pins.build_refusal_category(head),
                              "master_site": served_pins.MASTER_BUILD_REFUSAL_SITE,
                              "declared_recipe": dict(declaration),
                              "note": "the host was never constructed: no fixture, no pin read, no update, no table"}
        self._write()
        if self.log:
            self.log.event("tap_build_refusal", reason=self.blocked, category=self.build_refusal["category"],
                           pin_classes=self.blocked_pin_classes)

    def _block(self, step, error):
        self.set_blocked(error)
        self._write()
        if self.log:
            self.log.event("tap_blocked", step=step, reason=error.reason, pins=error.pins,
                           pin_classes=self.blocked_pin_classes)

    def _fail(self, step, error):
        self.error = f"{type(error).__name__}: {error}"
        self._write()
        if self.log:
            self.log.event("tap_error", step=step, error=self.error)

    def _record_nonfinite(self, step, read, n, seed, stopped_by, host_error=None):
        """Amendment B-0: record the non-finite check (pins verified) and mark the run diverged at ``step``."""
        key = f"step{step}"
        self.tables[key] = read["table"]
        record = {"step": step, "table_key": key, "table_sha256": read["table_sha256"],
                  "shape": list(read["table"].shape), "served_source": read["served_source"], "pins": read["pins"],
                  "nonfinite": True, "nonfinite_entries": int((~np.isfinite(read["table"])).sum()),
                  "membership_max_dev": None, "membership_max_ratio": None,
                  "membership_reason": served_pins.NONFINITE_MEMBERSHIP_REASON, "membership_draws": None,
                  "observe": {"n": int(n), "seed": int(seed)}, "state_digest": read["state_digest"],
                  "stopped_by": stopped_by, "host_error": host_error}
        self.checks.append(record)
        self.diverged = step
        self._write()
        if self.log:
            self.log.event("tap_diverged", step=step, table_sha256=read["table_sha256"], stopped_by=stopped_by,
                           served_source=read["served_source"], nonfinite_entries=record["nonfinite_entries"],
                           host_error=host_error)

    def _after_step_failure(self, fixture, error):
        """Fixer (B-0) in-update stop: the host's step() raised inside update S+1 (S = completed updates). Read the
        served table after the failure; record it as the diverged LAST record iff it is non-finite with verified
        pins. Otherwise only note it (``step_stop``): the run stays ERROR. Never raises."""
        if self.blocked or self.error or self.diverged is not None or self.step_stop is not None:
            return
        step = int(fixture.completed_steps)
        head = f"{type(error).__name__}: {error}"
        note = {"step": step, "stopped_in_update": step + 1, "host_error": head}
        try:
            read = self.exact_read(fixture, None)
        except TapPinError as pin:
            note.update(outcome="pins failed at the post-failure read (not a protocol check: stays ERROR)",
                        pin_failure=pin.reason)
        except Exception as failure:  # noqa: BLE001 - a failed read never upgrades an ERROR
            note.update(outcome="post-failure read failed (stays ERROR)",
                        read_error=f"{type(failure).__name__}: {failure}")
        else:
            if read["nonfinite"]:
                key = f"stop{step}"
                self.tables[key] = read["table"]
                record = {"step": step, "table_key": key, "table_sha256": read["table_sha256"],
                          "shape": list(read["table"].shape), "served_source": read["served_source"],
                          "pins": read["pins"], "nonfinite": True,
                          "nonfinite_entries": int((~np.isfinite(read["table"])).sum()),
                          "membership_max_dev": None, "membership_max_ratio": None,
                          "membership_reason": served_pins.NONFINITE_MEMBERSHIP_REASON, "membership_draws": None,
                          "observe": None, "state_digest": read["state_digest"], "stopped_by": served_pins.STEP_STOP,
                          "host_error": head, "protocol_check": False, "stopped_in_update": step + 1,
                          "read": "served table after the failed update (post-abort module state), isolated, "
                                  "state-digest guarded"}
                self.checks.append(record)
                self.diverged = step
                self._write()
                if self.log:
                    self.log.event("tap_diverged", step=step, table_sha256=read["table_sha256"],
                                   stopped_by=served_pins.STEP_STOP, stopped_in_update=step + 1,
                                   served_source=read["served_source"], nonfinite_entries=record["nonfinite_entries"],
                                   host_error=head)
                return
            note.update(outcome="served table finite after the failed update (stays ERROR)",
                        served_table_finite=True, table_sha256=read["table_sha256"])
        self.step_stop = note
        self._write()
        if self.log:
            self.log.event("tap_step_stop", **note)

    def _after_host_refusal(self, fixture, host_error, n, seed):
        """The original observe raised. Read the served table at the same update (pins first); a non-finite table is
        recorded as the diverged check (``stopped_by="host"``). The caller re-raises the host's error unchanged."""
        step = int(fixture.completed_steps)
        head = f"{type(host_error).__name__}: {host_error}"
        if self.blocked or self.error or f"step{step}" in self.tables:
            return
        try:
            read = self.exact_read(fixture, None)
        except TapPinError as error:
            self._block(step, error)
            return
        except Exception as error:
            self._fail(step, error)
            return
        if not read["nonfinite"]:
            self.host_refusal = {"step": step, "host_error": head, "served_table_finite": True,
                                 "table_sha256": read["table_sha256"]}
            self._write()
            if self.log:
                self.log.event("tap_host_refusal", step=step, host_error=head, served_table_finite=True)
            return
        self._record_nonfinite(step, read, n, seed, "host", head)

    def _check(self, fixture, result, n, seed):
        step = int(fixture.completed_steps)
        try:
            if f"step{step}" in self.tables:
                raise RuntimeError(f"duplicate exact-tap check at update {step}")
            samples = result["views"][0]["samples"]
            draws = samples.detach().cpu().numpy() if isinstance(samples, torch.Tensor) else np.asarray(samples)
            read = self.exact_read(fixture, draws)
        except TapPinError as error:
            self._block(step, error)
            raise
        except Exception as error:
            self._fail(step, error)
            raise
        if read["nonfinite"]:
            # The host accepted the points; the runner stops the run on the non-finite served table.
            self._record_nonfinite(step, read, n, seed, "tap")
            raise ServedOutputDiverged(f"non-finite served table at update {step} (exact validity FAIL); "
                                       f"the exact tap stopped the run")
        key = f"step{step}"
        self.tables[key] = read["table"]
        record = {"step": step, "table_key": key, "table_sha256": read["table_sha256"],
                  "shape": list(read["table"].shape), "served_source": read["served_source"], "pins": read["pins"],
                  "membership_max_dev": read["membership"]["max_dev"],
                  "membership_max_ratio": read["membership"]["max_ratio"],
                  "membership_draws": read["membership"]["draws"], "observe": {"n": int(n), "seed": int(seed)},
                  "state_digest": read["state_digest"], "nonfinite": False}
        self.checks.append(record)
        self._write()
        if self.log:
            self.log.event("tap_check", step=step, table_sha256=read["table_sha256"],
                           served_source=read["served_source"], membership_max_dev=record["membership_max_dev"])

    # ---- records ------------------------------------------------------------------------------------------
    def status(self):
        return ("BLOCKED" if self.blocked else "ERROR" if self.error else
                "CLOSED" if self.closed else "DIVERGED" if self.diverged is not None else "RECORDING")

    def close(self):
        """Final write after run_case returns (records stay valid if the process dies before this)."""
        self.closed = True
        self._write()
        if self.log:
            self.log.event("tap_closed", status=self.status(), checks=len(self.checks))

    def _write(self):
        tables_sha = None
        if self.tables:
            tmp = self.tables_path.with_suffix(".npz.tmp")
            with open(tmp, "wb") as handle:
                np.savez(handle, **self.tables)
            os.replace(tmp, self.tables_path)
            tables_sha = common.sha256_file(self.tables_path)
        record = {"schema": SCHEMA, "identity": self.identity,
                  "case": getattr(self.fixture, "case_id", None), "rows": self.rows, "dim": self.dim,
                  "sampling_law": SAMPLING_LAW, "tap_source_sha256": self.tap_source_sha256,
                  "master_commit": common.MASTER_COMMIT, "recipe": self.recipe,
                  "recipe_sha256": None if self.recipe is None else common.json_sha256(self.recipe),
                  "status": self.status(), "blocked_reason": self.blocked, "blocked_pins": self.blocked_pins,
                  "blocked_failures": self.blocked_failures, "blocked_pin_classes": self.blocked_pin_classes,
                  "blocked_source": self.blocked_source, "build_refusal": self.build_refusal,
                  "error": self.error, "tables_file": self.tables_path.name if self.tables else None,
                  "tables_sha256": tables_sha, "diverged_step": self.diverged, "host_refusal": self.host_refusal,
                  "step_stop": self.step_stop,
                  "checks": self.checks,
                  "verdicts": "none (the tap computes no thresholds and no verdicts)"}
        common.write_json(self.records_path, _jsonable(record))

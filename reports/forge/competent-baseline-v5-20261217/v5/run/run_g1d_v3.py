"""Run master api-gaussian1d-acquisition and capture the 4096 scored draws of every check (policy v3, step A).

Binding decisions: D7 (gaussian1d stays sampled with n frozen; the recipe is named explicitly), D4 (continuous
cohort keeps the eval-resampled robust pass, computed later by score_cells from these draws; no exact tap here),
SPEC-A section 4.2 (port of A0/g1d_tap_run.py to master 0.18.1, `--recipe` required).

    run_g1d_v3.py --recipe NAME --out DIR [--steps N (prefix, controls only)] [--log NAME]

Output-only capture, exactly as A0 did: after build, run_case's ``audit_fixture`` hook swaps THIS INSTANCE's class
to ``TappedGaussian1DFixture`` whose MRO is Gaussian1DFixture -> RawTap -> VectorFixture (classes defined here; the
master classes are not modified). ``RawTap.observe`` returns ``VectorFixture.observe``'s result unchanged and
copies column 0 of view0 ``samples`` (the 4096 draws ``score_case`` just scored, zero-padded to 2 columns for
display) before ``Gaussian1DFixture.observe`` bins them.

Writes DIR/host (master run_case output), DIR/raw-draws.npz (keys ``step{S}_view0_samples``, float32 (4096, 1),
the A0 key layout), DIR/raw-draws.json (per-check provenance and the observed served-law kind: prior class, sigma,
DV12 on/off, served source), DIR/cell.json. Written after every check, so a crash keeps prior checks.

Amendment B-0 (DIVERGED, a numerical FAIL): master refuses non-finite g1d draws. The case has kind "vector"
(api_gaussian1d.py list_cases passes no kind; api_vectors.py:556 defaults kind="vector") and ``score_case`` raises
``ValueError("the vector gate needs nonempty, finite row-major points")`` for any non-finite point of a "vector"
case (api_vectors.py:808-817) before the gaussian1d scorer (api_vectors.py:875-877; its finite_fraction path,
gaussian1d_quality.py:32-33, is unreachable through score_case). The raise happens inside ``VectorFixture.observe``
(api_vectors.py:1184) BEFORE ``RawTap.observe`` can copy the draws, so on a host refusal ``RawCapture`` reproduces
the scored draws with master's own serve call (api_vectors.py:1173-1181: ``trainer.sample(n,
generator=Generator(device).manual_seed(seed), output_noise=False, fixed_first_n=False)``, kind "vector", not
caller-owned) inside ``isolated_evaluation`` with a state-digest guard. Non-finite reproduced draws are recorded as
the last capture (nonfinite=true) and the cell is DIVERGED iff the receipt is ERROR with master's non-finite refusal
at that update. A finite reproduction is only noted (``host_refusal``); the cell stays ERROR.

Fixer (B-0), in-update stop: ``RawTap.step`` wraps master's ``step`` (Gaussian1DFixture does not override it). If it
raises inside update S+1 (e.g. the recipe's own non-finite guard), ``RawCapture.after_step_failure`` reproduces the
draws a check would score at completed update S (the same REPRODUCTION_LAW with the checks' constant n and seed,
taken from the recorded captures) after the failure, isolated and state-digest guarded. Non-finite -> recorded as the
LAST capture (``stopped_by="step"``, key ``stop{S}_view0_samples``, ``protocol_check: false``, ``stopped_in_update``
S+1, the exception as ``host_error``) and the cell is DIVERGED iff the receipt head is exactly that exception
(served_pins.stop_marker_failures) at S, with every protocol check <= S captured. Finite -> note ``step_stop``;
the cell stays ERROR. The exception is re-raised unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True     # never write bytecode into the read-only master tree (fixer finding R4-1)
_HERE = Path(__file__).resolve().parent
_V3 = _HERE.parent
for _p in (_V3, _HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from lib import common  # noqa: E402
from lib import served_pins  # noqa: E402  (amendment B-0 fail_kind)
from lib.tap import JsonLog, jsonable, log_path, served_source  # noqa: E402
from run_exact_vector import CELL_SCHEMA, guard_media, guard_out, guard_recipe  # noqa: E402

common.ensure_master_on_path()

import numpy as np  # noqa: E402
import torch  # noqa: E402
from benchmarks.toy_audit.api_gaussian1d import CASE_ID, Gaussian1DFixture  # noqa: E402
from benchmarks.toy_audit.api_vectors import VectorFixture  # noqa: E402

assert CASE_ID == common.MASTER_CASE[common.ID_G1D]


MASTER_NONFINITE_REFUSAL = served_pins.MASTER_NONFINITE_REFUSAL   # api_vectors.py:817
REPRODUCTION_LAW = ("trainer.sample(n, generator=torch.Generator(device).manual_seed(seed), output_noise=False, "
                    "fixed_first_n=False) (master VectorFixture.observe, api_vectors.py:1173-1181, kind 'vector')")


class RawTap(VectorFixture):
    def observe(self, n=4096, seed=713):
        try:
            out = super().observe(n=n, seed=seed)
        except Exception as error:
            self.__dict__["_v3_raw_capture"].after_host_refusal(self, error, n, seed)
            raise
        self.__dict__["_v3_raw_capture"].record(self, out, n, seed)
        return out

    def step(self):
        try:
            return super().step()
        except Exception as error:
            self.__dict__["_v3_raw_capture"].after_step_failure(self, error)
            raise


class TappedGaussian1DFixture(Gaussian1DFixture, RawTap):
    pass


assert TappedGaussian1DFixture.__mro__[1:4] == (Gaussian1DFixture, RawTap, VectorFixture)


def served_law_kind(fixture):
    """Observed served-law kind of the continuous cohort (recorded, never a pin)."""
    trainer = fixture.trainer
    prior, recipe, policy = trainer.prior, trainer.recipe, trainer.policy
    sigma = getattr(prior, "sigma", None)
    source, settled = served_source(trainer)
    return {"prior_class": f"{type(prior).__module__}.{type(prior).__qualname__}",
            "sigma": None if sigma is None else float(sigma),
            "standardize": getattr(prior, "standardize", None), "prior_code_law": getattr(prior, "code_law", None),
            "num_particles": int(prior.num_particles), "recipe_prior_kind": recipe.prior_kind,
            "dv12": policy.controller is not None, "recipe_continuous_policy": recipe.continuous_policy,
            "policy_controller": None if policy.controller is None else type(policy.controller).__qualname__,
            "routed_control": policy.routed_control is not None, "postprocesses": bool(trainer._postprocesses),
            "host_observe_output_noise": False, "recipe_serve_average": float(recipe.serve_average),
            "serve_settled": settled, "served_source": source, "ema": False}


class RawCapture:
    def __init__(self, out_dir, log):
        self.out_dir, self.log = Path(out_dir), log
        self.draws, self.checks, self.error = {}, [], None
        self.diverged = None        # update S of the recorded non-finite capture (amendment B-0)
        self.host_refusal = None    # master refused a check while the reproduced draws were finite (note only)
        self.step_stop = None       # fixer (B-0): a step() exception whose reproduced draws stayed finite (note only)
        self.npz_path, self.json_path = self.out_dir / "raw-draws.npz", self.out_dir / "raw-draws.json"
        self.fixture = None

    def attach(self, fixture):
        if type(fixture) is not Gaussian1DFixture:
            raise TypeError(f"unexpected fixture {type(fixture)}")
        fixture.__dict__["_v3_raw_capture"] = self
        fixture.__class__ = TappedGaussian1DFixture
        self.fixture = fixture
        self._write()
        return fixture

    def record(self, fixture, out, n, seed):
        from experiments.forge.state import state_digest
        try:
            step = int(fixture.completed_steps)
            key = f"step{step}_view0_samples"
            if key in self.draws:
                raise RuntimeError(f"duplicate capture at update {step}")
            samples = out["views"][0]["samples"]
            s = np.array(samples.detach().cpu().numpy() if isinstance(samples, torch.Tensor) else samples, copy=True)
            x = np.ascontiguousarray(s[:, :1], dtype=np.float32)
            self.draws[key] = x
            self.checks.append({"step": step, "key": key, "n": int(n), "seed": int(seed), "rows": int(len(x)),
                                "pad_zero": bool((s[:, 1:] == 0).all()), "draws_sha256": common.table_sha256(x),
                                "state_digest": state_digest(fixture.state_dict()),
                                "served_law": served_law_kind(fixture), "nonfinite": False})
            self._write()
        except Exception as error:
            self.error = f"{type(error).__name__}: {error}"
            self._write()
            if self.log:
                self.log.event("capture_error", error=self.error)
            raise
        if self.log:
            self.log.event("capture", step=step, n=int(n), seed=int(seed), draws_sha256=self.checks[-1]["draws_sha256"])

    @staticmethod
    def reproduce(fixture, n, seed):
        """Master's scored draws at this update (REPRODUCTION_LAW), as float32 (n, 1). Call inside
        isolated_evaluation."""
        if fixture.metadata.get("kind") != "vector" or fixture.metadata.get("caller_owned"):
            raise RuntimeError(f"reproduction law covers kind 'vector' only, not {fixture.metadata.get('kind')!r}")
        with torch.no_grad():
            generator = torch.Generator(device=fixture.device).manual_seed(seed)
            samples = fixture.trainer.sample(n, generator=generator, output_noise=False, fixed_first_n=False)
        return np.ascontiguousarray(samples.detach().cpu().numpy(), dtype=np.float32)

    def after_host_refusal(self, fixture, host_error, n, seed):
        """Master's observe raised at a check. Reproduce the scored draws; record them iff non-finite (B-0)."""
        from benchmarks.toy_audit.api_run import isolated_evaluation
        from experiments.forge.state import state_digest
        step = int(fixture.completed_steps)
        head = f"{type(host_error).__name__}: {host_error}"
        key = f"step{step}_view0_samples"
        if self.error or self.diverged is not None or key in self.draws:
            return
        try:
            with isolated_evaluation():
                d0 = state_digest(fixture.state_dict())
                x = self.reproduce(fixture, n, seed)
                d1 = state_digest(fixture.state_dict())
            if d1 != d0:
                raise RuntimeError(f"draw reproduction changed fixture state at update {step}")
            if x.shape != (int(n), 1):
                raise RuntimeError(f"reproduced draws shape {x.shape} != ({n}, 1)")
            served = served_law_kind(fixture)
        except Exception as error:
            self.error = f"{type(error).__name__}: {error} (after host refusal {head})"
            self._write()
            if self.log:
                self.log.event("capture_error", step=step, error=self.error)
            return
        if np.isfinite(x).all():
            self.host_refusal = {"step": step, "host_error": head, "reproduced_draws_finite": True,
                                 "draws_sha256": common.table_sha256(x)}
            self._write()
            if self.log:
                self.log.event("capture_host_refusal", step=step, host_error=head, reproduced_draws_finite=True)
            return
        self.draws[key] = x
        self.checks.append({"step": step, "key": key, "n": int(n), "seed": int(seed), "rows": int(len(x)),
                            "pad_zero": None, "draws_sha256": common.table_sha256(x), "state_digest": d0,
                            "served_law": served, "nonfinite": True,
                            "nonfinite_entries": int((~np.isfinite(x)).sum()), "reproduced": True,
                            "reproduction_law": REPRODUCTION_LAW, "host_error": head, "stopped_by": "host"})
        self.diverged = step
        self._write()
        if self.log:
            self.log.event("capture_diverged", step=step, draws_sha256=self.checks[-1]["draws_sha256"],
                           nonfinite_entries=self.checks[-1]["nonfinite_entries"], host_error=head)

    def after_step_failure(self, fixture, error):
        """Fixer (B-0) in-update stop: master's step() raised inside update S+1. Reproduce the check draws at the
        stopped state; record them as the diverged LAST capture iff non-finite, else note ``step_stop``. Never
        raises."""
        from benchmarks.toy_audit.api_run import isolated_evaluation
        from experiments.forge.state import state_digest
        if self.error or self.diverged is not None or self.step_stop is not None:
            return
        step = int(fixture.completed_steps)
        head = f"{type(error).__name__}: {error}"
        note = {"step": step, "stopped_in_update": step + 1, "host_error": head}
        laws = {(c["n"], c["seed"]) for c in self.checks}
        if len(laws) != 1:
            note.update(outcome=f"no single recorded check law {sorted(laws)} to reproduce (stays ERROR)")
            self._note_step_stop(note)
            return
        (n, seed), = laws
        try:
            with isolated_evaluation():
                d0 = state_digest(fixture.state_dict())
                x = self.reproduce(fixture, n, seed)
                d1 = state_digest(fixture.state_dict())
            if d1 != d0:
                raise RuntimeError(f"draw reproduction changed fixture state at update {step}")
            if x.shape != (int(n), 1):
                raise RuntimeError(f"reproduced draws shape {x.shape} != ({n}, 1)")
            served = served_law_kind(fixture)
        except Exception as failure:  # noqa: BLE001 - a failed reproduction never upgrades an ERROR
            note.update(outcome="post-failure reproduction failed (stays ERROR)",
                        read_error=f"{type(failure).__name__}: {failure}")
            self._note_step_stop(note)
            return
        if np.isfinite(x).all():
            note.update(outcome="reproduced draws finite after the failed update (stays ERROR)",
                        reproduced_draws_finite=True, draws_sha256=common.table_sha256(x))
            self._note_step_stop(note)
            return
        key = f"stop{step}_view0_samples"
        self.draws[key] = x
        self.checks.append({"step": step, "key": key, "n": int(n), "seed": int(seed), "rows": int(len(x)),
                            "pad_zero": None, "draws_sha256": common.table_sha256(x), "state_digest": d0,
                            "served_law": served, "nonfinite": True,
                            "nonfinite_entries": int((~np.isfinite(x)).sum()), "reproduced": True,
                            "reproduction_law": REPRODUCTION_LAW, "host_error": head,
                            "stopped_by": served_pins.STEP_STOP, "protocol_check": False,
                            "stopped_in_update": step + 1})
        self.diverged = step
        self._write()
        if self.log:
            self.log.event("capture_diverged", step=step, stopped_by=served_pins.STEP_STOP, stopped_in_update=step + 1,
                           draws_sha256=self.checks[-1]["draws_sha256"],
                           nonfinite_entries=self.checks[-1]["nonfinite_entries"], host_error=head)

    def _note_step_stop(self, note):
        self.step_stop = note
        self._write()
        if self.log:
            self.log.event("capture_step_stop", **note)

    def _write(self):
        if self.draws:
            tmp = self.npz_path.with_suffix(".npz.tmp")
            with open(tmp, "wb") as handle:
                np.savez(handle, **self.draws)
            os.replace(tmp, self.npz_path)
        common.write_json(self.json_path, jsonable({
            "schema": "competent_baseline_v3_g1d_raw_v1", "identity": common.ID_G1D, "case": CASE_ID,
            "captures": len(self.checks), "checks": self.checks, "error": self.error,
            "diverged_step": self.diverged, "host_refusal": self.host_refusal, "step_stop": self.step_stop,
            "npz": self.npz_path.name if self.draws else None,
            "npz_sha256": common.sha256_file(self.npz_path) if self.draws else None,
            "capture_source_sha256": common.sha256_file(__file__), "master_commit": common.MASTER_COMMIT}))


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--recipe", required=True, help="explicit recipe name (no 'auto'; D7)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--steps", type=int, help="declared prefix (controls only); the cell is then INCOMPLETE")
    parser.add_argument("--log", help="log name under v3/logs/")
    return parser


def run(argv=None, *, capture_class=None):
    """Execute one cell; returns the cell dict. Test hook: capture_class (a RawCapture subclass)."""
    capture_class = RawCapture if capture_class is None else capture_class
    parser = build_parser()
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit.api_run import run_case
    case = contract.discover()[CASE_ID]
    guard_recipe(parser, args.recipe)
    if args.steps is not None and not 1 <= args.steps <= case["default_steps"]:
        parser.error(f"--steps must be in [1, {case['default_steps']}]")
    prefix = args.steps is not None and args.steps < case["default_steps"]
    guard_out(parser, args.out, prefix)
    guard_media(parser)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    name = f"run_g1d_v3__{args.recipe}" + (f"__prefix{args.steps}__{out.name}" if prefix else "")
    log = JsonLog(log_path(args.log or name))
    started = time.time()
    cell = {"schema": CELL_SCHEMA, "identity": common.ID_G1D, "cohort": "continuous", "master_case": CASE_ID,
            "recipe_requested": args.recipe, "recipe": None, "recipe_sha256": None, "seed": common.SEED,
            "steps": args.steps or case["default_steps"], "default_steps": case["default_steps"], "prefix": prefix,
            "status": None, "reason": None, "execution_status": None, "completed_updates": 0,
            "observation_steps": [], "raw_draws": None, "served_law": None, "host": None, "diverged": None,
            "scored": False,
            "verdicts": "none (cells carry no verdict; score_cells computes them from the draws)",
            "runner": {"source_sha256": common.sha256_file(__file__),
                       "argv": list(argv if argv is not None else sys.argv[1:]),
                       "common_sha256": common.sha256_file(_V3 / "lib/common.py")},
            "master_commit": common.MASTER_COMMIT, "log": str(log.path), "started": started}
    log.event("cell_start", identity=common.ID_G1D, recipe=args.recipe, out=str(out), steps=cell["steps"], prefix=prefix)
    capture = capture_class(out, log)
    try:
        if case.get("protocol_seed", common.SEED) != common.SEED:
            raise RuntimeError("master case protocol seed differs from the declared seed 0")
        receipt = run_case(case, out / "host", device="cpu", recipe_name=args.recipe, steps=args.steps,
                           seed=common.SEED, audit_fixture=capture.attach)
    except Exception as error:  # noqa: BLE001 - outside run_case: setup failure
        cell.update(status="ERROR", reason=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(limit=6))
        return _finish(out, cell, log)
    reproducibility = receipt.get("reproducibility", {})
    cell.update(execution_status=receipt["status"], completed_updates=receipt.get("completed_updates", 0),
                observation_steps=[o["step"] for o in receipt.get("observations", [])], recipe=receipt.get("recipe"))
    cell["recipe_sha256"] = None if cell["recipe"] is None else common.json_sha256(cell["recipe"])
    cell["host"] = {"receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(out / "host/receipt.json"),
                    "status": receipt["status"], "source_commit": receipt.get("source", {}).get("commit"),
                    "source_unchanged": receipt.get("source_unchanged"),
                    "initial_state_sha256": reproducibility.get("initial_state_sha256"),
                    "batch_sequence_sha256": reproducibility.get("batch_sequence_sha256"),
                    "default_protocol_complete": receipt.get("default_protocol_complete"),
                    "failed_bounds_head": receipt.get("failed_bounds", [])[:1],
                    "artifacts": {k: v.get("sha256") for k, v in receipt.get("artifacts", {}).items()},
                    "note": "host receipt verdict is the master sampled verdict, not the v3 robust pass"}
    if capture.checks:
        kinds = [c["served_law"] for c in capture.checks]
        cell["raw_draws"] = {"file": capture.npz_path.name, "sha256": common.sha256_file(capture.npz_path),
                             "meta": capture.json_path.name, "meta_sha256": common.sha256_file(capture.json_path),
                             "steps": [c["step"] for c in capture.checks], "n": sorted({c["n"] for c in capture.checks}),
                             "seeds": sorted({c["seed"] for c in capture.checks}),
                             "pad_zero": all(c["pad_zero"] for c in capture.checks if not c.get("nonfinite"))}
        cell["served_law"] = {"first": kinds[0], "last": kinds[-1],
                              "constant": all(k == kinds[0] for k in kinds),
                              "per_check": "raw-draws.json checks[*].served_law"}
    head = (receipt.get("failed_bounds") or [""])[0]
    observed = cell["observation_steps"]
    diverged = _diverged(receipt, capture, observed, case)
    if diverged is not None:
        cell["diverged"] = diverged
    if receipt["status"] == "BLOCKED":
        status, reason = "BLOCKED", head
    elif diverged is not None:
        how = ("host refused non-finite points" if diverged["stopped_by"] == "host" else
               f"the run stopped inside update {diverged['step'] + 1}")
        status, reason = "DIVERGED", (f"non-finite served draws at update {diverged['step']} (exact validity FAIL); "
                                      f"{how}: {head}")
    elif receipt["status"] != "COMPLETE":
        status, reason = ("INCOMPLETE" if receipt["status"] == "INCOMPLETE" else "ERROR"), capture.error or head
    elif [c["step"] for c in capture.checks] != observed:
        status, reason = "ERROR", f"captures {[c['step'] for c in capture.checks]} != receipt observations {observed}"
    elif any(c["n"] != case["eval_samples"] or c["rows"] != case["eval_samples"] or not c["pad_zero"]
             for c in capture.checks):
        status, reason = "ERROR", "a capture is not the declared 4096-draw zero-padded 1-D view"
    elif prefix:
        status, reason = "INCOMPLETE", (f"declared prefix control: {receipt['completed_updates']}/"
                                        f"{case['default_steps']} updates (never scored)")
    else:
        status, reason = "COMPLETE", None
    cell.update(status=status, reason=reason)
    return _finish(out, cell, log)


def _diverged(receipt, capture, observed, case):
    """Amendment B-0: DIVERGED evidence or None. The last capture is the reproduced non-finite 4096-draw sample at
    update S (a check refused by master, stopped_by "host", or the fixer's in-update stop, stopped_by "step"), the
    receipt is ERROR at S with the recorded stop as its head (served_pins.stop_marker_failures), and earlier captures
    == the receipt's observations."""
    if capture.diverged is None or capture.error or not capture.checks:
        return None
    last = capture.checks[-1]
    step = last.get("step")
    if last.get("nonfinite") is not True or step != capture.diverged or last.get("reproduced") is not True:
        return None
    if last.get("n") != case["eval_samples"] or last.get("rows") != case["eval_samples"]:
        return None
    stopped_by = last.get("stopped_by", "host")
    expected_key = f"{'stop' if stopped_by == served_pins.STEP_STOP else 'step'}{step}_view0_samples"
    if last.get("key") != expected_key:
        return None
    head = (receipt.get("failed_bounds") or [""])[0]
    if receipt.get("status") != "ERROR" or receipt.get("completed_updates") != step \
            or served_pins.stop_marker_failures(stopped_by, head, last.get("host_error")):
        return None
    if [c["step"] for c in capture.checks[:-1]] != observed:
        return None
    return {"step": step, "stopped_by": stopped_by, "key": last["key"], "draws_sha256": last["draws_sha256"],
            "nonfinite_entries": last["nonfinite_entries"], "reproduced": True, "host_error_head": head,
            "protocol_check": stopped_by != served_pins.STEP_STOP, "stopped_in_update": last.get("stopped_in_update"),
            "fail_kind": served_pins.DIVERGED_FAIL_KIND}


def _finish(out, cell, log):
    cell["finished"] = time.time()
    cell["elapsed_seconds"] = round(cell["finished"] - cell["started"], 3)
    common.write_json(out / "cell.json", jsonable(cell))
    log.event("cell_done", status=cell["status"], reason=cell["reason"], completed_updates=cell["completed_updates"],
              cell=str(out / "cell.json"))
    print(json.dumps({"cell": str(out / "cell.json"), "status": cell["status"], "reason": cell["reason"]}), flush=True)
    return cell


def main(argv=None):
    cell = run(argv)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Step-A semantic controls for policy v3 (SPEC-A section 6; AGENTS.md "semantic controls").

Binding decisions: D7 (output-only exact tap, served-law pins, BLOCKED and never a sampled fallback, recipe named
explicitly), D4 (exact joint gate and check key), D2 (typed gap rule; exercised here on SYNTHETIC laws only), D3 + D1
(H1 runner parity, checked on the master ring8 host only), rulings 1-3 (exact scoring of the finite served table).

Controls (one entry each in controls/controls-A.json; status PASS | FAIL | BLOCKED):
  1 membership            ring8 acquire tap, 20-update prefixes, unified_v20 and empf: every served draw is a table row,
                          all 256 rows hit, row hits uniform (chi-square), tolerance edge (0.5x / 2x tol) negative control
  2 tap non-interference  ring8 acquire, 50-update prefix, unified_v20: tapped vs --no-tap are identical; negative
                          controls: interfering ExactTap subclasses (data-RNG draw / one-ulp G nudge) are detected
  3 forbidden fallback    atlas / e22 (DV12) -> BLOCKED; a deliberately raising ExactTap subclass -> ERROR; no
                          sampled-score substitute anywhere (cell, tap record, score_cells); a forged COMPLETE cell
                          beside a BLOCKED / ERROR / RECORDING tap scores INVALID; census of averaged-serving presets;
                          amendment B-1: the real e22 / atlas BLOCKED cells score BLOCKED with eligibility INELIGIBLE,
                          a copy relabeled unified_v20 is INVALID, a forged runtime (membership) BLOCK stays BLOCKED
                          (eligibility UNDETERMINED); rank_v3.competent -> INELIGIBLE / None / None;
                          fixer (B-1): a forged e22 BLOCK whose receipt records updates/observations is INVALID; the
                          real e22_routed run (master refuses to build the routed-row host) -> BLOCKED (master build
                          refusal, config "routed") scoring INELIGIBLE; its copy relabeled e22 or re-headed with
                          another master build error is INVALID; a real ddgan build error stays ERROR
  4 wrong evaluator       score_table refuses oracle dicts, sha mismatches and wrong shapes
  5 damage (synthetic)    synthetic ring8 + synthetic line3 laws, gap-rule thresholds derived on them; moving k rows
                          flips the declared gate (the real control is re-run in step C on the declared witness)
  6 import order          two fresh processes (master modules first / v3 modules first)
  7 runner parity         h1_host.exact_run vs master run_case on a 100-update ring8 prefix
  8 evaluator parity      ring8_exact_metrics vs master definition_quality.ring_metrics on synthetic points
  9 diverged outcome      amendment B-0 through REAL master run_case (ring8 acquire, unified_v20, 30-update prefix):
                          a test-only ExactTap SUBCLASS NaN-damages the G output layer after update 12 -> DIVERGED at
                          the check at 12 (pins verified, membership null, table recorded); a plain RuntimeError at
                          the same point (in step / in observe) stays ERROR; damage after the non-check update 11 ->
                          unified_v20's own guard raises inside update 12 -> fixer (B-0) in-update stop: DIVERGED at
                          11 (post-failure read non-finite, pins verified); a plain RuntimeError inside the host's
                          step (finite table) stays ERROR; score_cells: the prefix is INCOMPLETE, forged
                          full-protocol copies re-verify DIVERGED/FAIL (check stop and in-update stop), tampered
                          copies are INVALID
 10 hold diverged         fixer (B-0) through REAL master run_case on api-ring8-hold (unified_v20, 30-update prefix,
                          test-only forced prerequisite, SYNTHETIC permissive acquire card): NaN damage before the
                          forced prerequisite, after it (prerequisite passed), and at it (the prerequisite's in-step
                          observe hits master's non-finite refusal inside HoldPrerequisite.handle) -> all DIVERGED,
                          never ERROR; forged full-protocol hold copies re-verify through score_cells

Hard rules (SPEC-A 0) kept here: no declared witness/defect table, H1 law value or gaussian1d oracle/defect replicate
is evaluated (control 4 uses a synthetic random table and oracles of SYNTHETIC laws; control 8 uses synthetic random
points); nothing trains on the H1 law; training only as <=100-update prefixes of master ring8; no prefix is scored with
any threshold (host sampled outcomes are compared for equality only and are not stored); no master edits or
monkeypatching (fault injection uses an ExactTap SUBCLASS); bytecode writing is off; run outputs go only under
runs/_stepA_controls/; logs are JSON lines in logs/run_controls.log (plus per-cell runner logs logs/controls__*.log).

Run from O/v3 (MASTER = the master 0.18.1 worktree):
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$MASTER uv run --no-project --with-editable $MASTER --with scipy --with pytest \
      --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" python -B controls/run_controls.py [--only 1,4] [--tests]
matplotlib/Pillow are needed because master run_case renders goal.gif (B3/B4 deviation); without them controls
1, 2, 3 and 7 report BLOCKED.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # hard rule 4: never write bytecode into the read-only master tree

import argparse  # noqa: E402
import hashlib  # noqa: E402
import importlib  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import platform  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

V3 = Path(__file__).resolve().parents[1]
MASTER = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-master-0181")
OUT_ROOT = V3 / "runs" / "_stepA_controls"
LOG_PATH = V3 / "logs" / "run_controls.log"
JSON_OUT = V3 / "controls" / "controls-A.json"
SCHEMA = "competent_baseline_v3_controls_A_v1"
MEDIA_WITH = '--with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14"'
ENV_CMD = (f"PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={MASTER} uv run --no-project --with-editable {MASTER} "
           f"--with scipy --with pytest {MEDIA_WITH}")
RING8 = "api-ring8-acquire"
RING_METRICS = ("hq", "modes", "mass_tv", "min_cov_eigen", "max_cov_eigen", "max_radial_ks", "covariance_eigenvalues",
                "radial_ks", "mode_masses")


def command(args):
    return f"cd {V3} && {ENV_CMD} python -B controls/run_controls.py {args}"


# ---------------------------------------------------------------- logging / json helpers
def _safe(value):
    """JSON-safe copy: numpy/torch scalars and arrays, tuples, Paths; non-finite floats become strings."""
    try:
        import numpy as np
    except ImportError:  # pragma: no cover
        np = None
    if np is not None and isinstance(value, np.generic):
        return _safe(value.item())
    if np is not None and isinstance(value, np.ndarray):
        return _safe(value.tolist())
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


def log(event, **fields):
    """One JSON object per line, flushed, so `tail -f logs/run_controls.log` works (SPEC-A 0.6)."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"ts": round(time.time(), 3), "event": event, **_safe(fields)})
    with open(LOG_PATH, "a") as handle:
        handle.write(line + "\n")
        handle.flush()


def sha256_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Blocked(Exception):
    """The control cannot be measured in this environment/configuration (never a FAIL)."""


class Checks:
    """Accumulates named sub-checks into evidence['checks']; any False sub-check makes the control FAIL."""

    def __init__(self, evidence):
        self.items = evidence.setdefault("checks", [])

    def __call__(self, ok, label, **detail):
        ok = bool(ok)
        self.items.append({"check": label, "ok": ok, **_safe(detail)})
        if not ok:
            log("check_failed", label=label, **detail)
        return ok

    @property
    def failed(self):
        return [c["check"] for c in self.items if not c["ok"]]


CONTROLS = {}


def control(number, name):
    def register(fn):
        CONTROLS[number] = (name, fn)
        return fn
    return register


def run_one(number):
    name, fn = CONTROLS[number]
    evidence = {}
    checks = Checks(evidence)
    started = time.time()
    log("control_start", control=number, name=name)
    try:
        fn(evidence, checks)
        status = "FAIL" if checks.failed else ("BLOCKED" if evidence.get("blocked") else "PASS")
    except Blocked as error:
        evidence["blocked"] = str(error)
        status = "FAIL" if checks.failed else "BLOCKED"
    except Exception as error:  # noqa: BLE001 - an unexpected exception means the control's claim did not hold
        evidence["exception"] = f"{type(error).__name__}: {error}"
        evidence["traceback_tail"] = traceback.format_exc(limit=12)[-4000:]
        status = "FAIL"
    if checks.failed:
        evidence["failed_checks"] = checks.failed
    evidence["elapsed_seconds"] = round(time.time() - started, 2)
    evidence["run_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    log("control_done", control=number, name=name, status=status, failed_checks=checks.failed,
        blocked=evidence.get("blocked"), exception=evidence.get("exception"), seconds=evidence["elapsed_seconds"])
    return {"id": number, "name": name, "status": status, "evidence": _safe(evidence),
            "command": command(f"--only {number}")}


# ---------------------------------------------------------------- environment
def setup():
    """sys.path for v3 (V3 for `lib.*`/B3, V3/run for the runners, V3/lib for B1/B2/B4/B5 top-level imports)."""
    for path in (V3 / "lib", V3 / "run", V3):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    from lib import common as lib_common
    lib_common.ensure_master_on_path()
    if Path(lib_common.MASTER) != MASTER:
        raise RuntimeError(f"common.MASTER {lib_common.MASTER} != {MASTER}")
    import torch
    torch.set_num_threads(1)  # SPEC-A 0.5
    return lib_common


def need_media():
    missing = [m for m in ("matplotlib", "PIL") if importlib.util.find_spec(m) is None]
    if missing:
        raise Blocked(f"environment lacks {missing}: master run_case renders goal.gif and ends ERROR without them; "
                      f"add {MEDIA_WITH}")


def fresh(name):
    """A clean control output directory strictly inside runs/_stepA_controls/ (prefix controls are regenerable)."""
    root = OUT_ROOT.resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise RuntimeError(f"refusing control output outside {root}: {path}")
    shutil.rmtree(path, ignore_errors=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path):
    return json.loads(Path(path).read_text())


def all_keys(obj):
    """Every dict key in a nested JSON value."""
    keys = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys |= all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            keys |= all_keys(v)
    return keys


def nearest_rows(draws, table):
    """Independent membership check (not tap.membership): nearest table row in max-abs, per-draw tolerance."""
    import numpy as np
    d = np.asarray(draws, dtype=np.float64)
    t = np.asarray(table, dtype=np.float64)
    dev = np.empty(len(d))
    idx = np.empty(len(d), dtype=np.int64)
    for s in range(0, len(d), 512):
        diff = np.abs(d[s:s + 512, None, :] - t[None, :, :]).max(axis=2)
        idx[s:s + 512] = diff.argmin(axis=1)
        dev[s:s + 512] = diff.min(axis=1)
    tol = 1e-5 * (1.0 + np.abs(d).max(axis=1))
    return dev, idx, tol


def final_state_digest(path):
    import torch
    from experiments.forge.state import state_digest
    return state_digest(torch.load(path, weights_only=False))


def npz_equal(a_path, b_path):
    import numpy as np
    with np.load(a_path) as a, np.load(b_path) as b:
        same_keys = sorted(a.files) == sorted(b.files)
        diffs = [] if not same_keys else [k for k in a.files if not np.array_equal(a[k], b[k])]
        return same_keys, diffs, len(a.files)


# ---------------------------------------------------------------- control 1: membership
@control(1, "membership")
def control_membership(ev, ck):
    """ring8 acquire tap, 20-update prefixes: every scored served draw lies on a row of the exact served table."""
    need_media()
    import numpy as np
    import run_exact_vector as rev
    from lib import common
    from lib import tap as tapmod
    ev["question"] = ("every host-scored served draw (observe views[0] samples, 4096 per check) is a row of the "
                      "256-row exact served table read by the tap at the same check")
    ev["method"] = ("run_exact_vector --identity api-ring8-acquire-exact --steps 20 per recipe; then, per check, an "
                    "independent nearest-row max-abs check of host/observations.npz step{S}_view0_samples against "
                    "exact-tables.npz step{S} (tol 1e-5*(1+max|x|), the tap's declared tolerance), every row hit, "
                    "a chi-square test of uniform row hits (256 cells, df 255), plus negative controls (one draw "
                    "moved by 1e-3, and a well-isolated draw moved by 2x / 0.5x its own tolerance)")
    ev["evidence_scope"] = ("fixer finding R4-4: DV12 / latent-perturbation detection is PIN-based (served_law_pins on "
                            "the recipe and trainer policy, control 3); membership is defense in depth. It catches a "
                            "served draw that is not a table row by more than 1e-5*(1+max|x|), not a perturbation "
                            "smaller than that tolerance")
    from scipy import stats
    ev["recipes"] = {}
    blocked = []
    for recipe in ("unified_v20", "empf"):
        name = f"c1-membership-{recipe}-p20"
        out = fresh(name)
        argv = ["--identity", common.ID_R8A, "--recipe", recipe, "--out", str(out), "--steps", "20",
                "--log", f"controls__{name}"]
        cell = rev.run(argv)
        rec = ev["recipes"][recipe] = {"runner_argv": argv, "out": str(out), "cell_status": cell["status"],
                                       "cell_reason": cell["reason"], "execution_status": cell["execution_status"],
                                       "completed_updates": cell["completed_updates"]}
        if cell["status"] == "BLOCKED":
            blocked.append(f"{recipe}: tap BLOCKED ({cell['reason']}); membership not measurable")
            continue
        ck(cell["status"] == "INCOMPLETE" and cell["prefix"] and cell["execution_status"] == "COMPLETE"
           and cell["completed_updates"] == 20,
           f"{recipe}: declared 20-update prefix ran (cell INCOMPLETE, execution COMPLETE)",
           status=cell["status"], execution_status=cell["execution_status"], reason=cell["reason"])
        doc = read_json(out / "exact-tap.json")
        receipt = read_json(out / "host" / "receipt.json")
        tap_steps = [c["step"] for c in doc["checks"]]
        obs_steps = [o["step"] for o in receipt["observations"]]
        ck(tap_steps == obs_steps and len(tap_steps) == 21, f"{recipe}: one tap check per host observation (0..20)",
           tap_steps=tap_steps, observation_steps=obs_steps)
        ck(doc["status"] == "CLOSED" and doc["tables_sha256"] == common.sha256_file(out / "exact-tables.npz"),
           f"{recipe}: tap record closed and bound to its table file", tap_status=doc["status"])
        per = []
        with np.load(out / "exact-tables.npz") as T, np.load(out / "host" / "observations.npz") as O:
            for c in doc["checks"]:
                S = c["step"]
                table = T[c["table_key"]]
                draws = O[f"step{S}_view0_samples"]
                dev, idx, tol = nearest_rows(draws, table)
                hits = np.bincount(idx, minlength=len(table)).astype(np.float64)
                expect = len(draws) / len(table)
                chi2 = float(((hits - expect) ** 2 / expect).sum())
                per.append(dict(step=S, draws=int(len(draws)), table_shape=list(table.shape),
                                chi2=chi2, chi2_p=float(stats.chi2.sf(chi2, len(table) - 1)),
                                sha_ok=common.table_sha256(table) == c["table_sha256"],
                                max_dev=float(dev.max()), max_ratio=float((dev / tol).max()),
                                violations=int((dev > tol).sum()), bitwise_rows=int((dev == 0).sum()),
                                distinct_rows=int(len(np.unique(idx))), tap_max_dev=float(c["membership_max_dev"]),
                                tap_draws=int(c["membership_draws"]), served_source=c["served_source"],
                                pins_ok=(c["pins"]["prior_code_law"] == "table" and c["pins"]["policy_controller"] is None
                                         and c["pins"]["policy_routed_control"] is None
                                         and c["pins"]["trainer_postprocesses"] is False
                                         and c["pins"]["serve_call"]["output_noise"] is False
                                         and c["pins"]["serve_call"]["ema"] is False
                                         and c["pins"]["prior_num_particles"] == 256)))
            last = doc["checks"][-1]
            table = T[last["table_key"]]
            bad = O[f"step{last['step']}_view0_samples"].astype(np.float64)
        base = bad.copy()
        bad[0, 0] += 1e-3
        dev_bad, _, tol_bad = nearest_rows(bad, table)
        tap_bad = tapmod.membership(bad, table)
        # tolerance-edge negative control (R4-4): move the draw whose table row is farthest from every other row by
        # 2x and 0.5x its own tolerance along coordinate 0; 2x must be flagged and 0.5x accepted by both checks
        t64 = np.asarray(table, dtype=np.float64)
        sep = np.abs(t64[:, None, :] - t64[None, :, :]).max(axis=2)
        np.fill_diagonal(sep, np.inf)
        _, idx_last, tol_last = nearest_rows(base, table)
        j = int(np.argmax(sep.min(axis=1)[idx_last]))
        edge = {}
        for factor in (2.0, 0.5):
            moved = base.copy()
            moved[j, 0] += factor * tol_last[j]
            d_m, _, t_m = nearest_rows(moved, table)
            edge[factor] = (int((d_m > t_m).sum()), tapmod.membership(moved, table)["violations"])
        rec["tolerance_edge"] = {"draw": j, "row_separation": float(sep.min(axis=1)[idx_last[j]]),
                                 "tol": float(tol_last[j]), "violations_2x": list(edge[2.0]),
                                 "violations_0.5x": list(edge[0.5])}
        rec["checks"] = len(per)
        rec["draws_checked"] = int(sum(p["draws"] for p in per))
        rec["max_dev"] = max(p["max_dev"] for p in per)
        rec["max_dev_over_tol"] = max(p["max_ratio"] for p in per)
        rec["violations"] = int(sum(p["violations"] for p in per))
        rec["bitwise_equal_fraction"] = sum(p["bitwise_rows"] for p in per) / max(1, rec["draws_checked"])
        rec["distinct_rows_hit_min_max"] = [min(p["distinct_rows"] for p in per), max(p["distinct_rows"] for p in per)]
        rec["row_hits_chi2_p_min"] = min(p["chi2_p"] for p in per)
        rec["served_sources"] = sorted({p["served_source"] for p in per})
        rec["table_shas_distinct"] = len({c["table_sha256"] for c in doc["checks"]})
        ck(all(p["draws"] == 4096 and p["tap_draws"] == 4096 for p in per),
           f"{recipe}: 4096 scored draws per check examined")
        ck(all(p["table_shape"] == [256, 2] and p["sha_ok"] for p in per),
           f"{recipe}: every tap table is (256,2) and matches its recorded sha256")
        ck(all(p["pins_ok"] for p in per), f"{recipe}: pins recorded at every check (table law, no DV12/routed control, "
           "no postprocessing, ema=False, output_noise=False, 256 particles)")
        ck(rec["violations"] == 0, f"{recipe}: every served draw is a table row (independent nearest-row check)",
           max_dev=rec["max_dev"], max_dev_over_tol=rec["max_dev_over_tol"])
        ck(all(abs(p["max_dev"] - p["tap_max_dev"]) <= 1e-12 for p in per),
           f"{recipe}: tap-recorded membership deviation reproduced independently to 1e-12")
        ck(int((dev_bad > tol_bad).sum()) == 1 and tap_bad["violations"] == 1,
           f"{recipe}: negative control: one draw moved by 1e-3 is detected by both membership checks",
           independent_violations=int((dev_bad > tol_bad).sum()), tap_violations=tap_bad["violations"])
        ck(all(p["distinct_rows"] == p["table_shape"][0] == 256 for p in per),
           f"{recipe}: every one of the 256 table rows is hit at every check", min_max=rec["distinct_rows_hit_min_max"])
        ck(rec["row_hits_chi2_p_min"] > 1e-6,
           f"{recipe}: row hits are consistent with uniform row sampling at every check (chi-square, min p > 1e-6)",
           min_p=rec["row_hits_chi2_p_min"])
        ck(rec["tolerance_edge"]["row_separation"] > 4 * rec["tolerance_edge"]["tol"]
           and edge[2.0] == (1, 1) and edge[0.5] == (0, 0),
           f"{recipe}: tolerance-edge negative control: a draw moved by 2x tol is flagged and by 0.5x tol accepted "
           "(independent check and tap.membership)", **rec["tolerance_edge"])
    if blocked:
        ev["blocked"] = "; ".join(blocked)


# ---------------------------------------------------------------- control 2: tap non-interference
@control(2, "tap non-interference")
def control_noninterference(ev, ck):
    """ring8 acquire, 50-update prefix, unified_v20: the tapped run equals the untapped master host run."""
    need_media()
    import run_exact_vector as rev
    from lib import common
    ev["question"] = "attaching the tap changes nothing in training or in the host's own observations"
    runs = {}
    for label, extra in (("tap", []), ("notap", ["--no-tap"])):
        name = f"c2-noninterference-{label}-unified_v20-p50"
        out = fresh(name)
        argv = ["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", "50",
                "--log", f"controls__{name}", *extra]
        cell = rev.run(argv)
        runs[label] = (out, cell, argv)
        ev[f"{label}_runner_argv"] = argv
        ck(cell["status"] == "INCOMPLETE" and cell["execution_status"] == "COMPLETE" and cell["completed_updates"] == 50,
           f"{label}: declared 50-update prefix ran", status=cell["status"], reason=cell["reason"])
    (to, tc, _), (no, nc, _) = runs["tap"], runs["notap"]
    rt, rn = read_json(to / "host" / "receipt.json"), read_json(no / "host" / "receipt.json")
    for key in ("batch_sequence_sha256", "initial_state_sha256", "initial_models"):
        ck(rt["reproducibility"][key] == rn["reproducibility"][key], f"identical {key}",
           tapped=rt["reproducibility"][key] if key != "initial_models" else "(object)",
           untapped=rn["reproducibility"][key] if key != "initial_models" else "(object)")
    steps_t = [o["step"] for o in rt["observations"]]
    ck(steps_t == [o["step"] for o in rn["observations"]] and len(steps_t) > 1, "identical observation steps",
       steps=steps_t)
    ck([o["metrics"] for o in rt["observations"]] == [o["metrics"] for o in rn["observations"]],
       "identical receipt observation metrics at every check (exact equality)", checks=len(steps_t))
    ck([(o["passed"], o["failed_bounds"]) for o in rt["observations"]]
       == [(o["passed"], o["failed_bounds"]) for o in rn["observations"]],
       "identical host per-check outcomes (compared for equality only; values not stored)")
    ck(rt["recipe"] == rn["recipe"] and rt["completed_updates"] == rn["completed_updates"] == 50,
       "identical resolved recipe and completed updates")
    same_keys, diffs, n = npz_equal(to / "host" / "observations.npz", no / "host" / "observations.npz")
    ck(same_keys and not diffs, "identical host observations.npz arrays", arrays=n, differing=diffs[:5])
    ft, fn_ = final_state_digest(to / "host" / "final-state.pt"), final_state_digest(no / "host" / "final-state.pt")
    ck(ft == fn_, "identical final state_digest (host/final-state.pt)", tapped=ft, untapped=fn_)
    doc = read_json(to / "exact-tap.json")
    ck(doc["status"] == "CLOSED" and [c["step"] for c in doc["checks"]] == steps_t,
       "the tap really ran: one exact read per observation in the tapped run", tap_checks=len(doc["checks"]))
    ck(not (no / "exact-tap.json").exists() and nc["tap"] is None, "the untapped run has no tap")
    ck(doc["checks"][0]["state_digest"] != doc["checks"][-1]["state_digest"]
       and len({c["table_sha256"] for c in doc["checks"]}) > 1,
       "non-vacuous: training moved the state and the served table between the first and last check")
    ev["summary"] = {"observation_steps": steps_t, "final_state_digest": ft,
                     "batch_sequence_sha256": rt["reproducibility"]["batch_sequence_sha256"],
                     "tap_checks": len(doc["checks"])}
    _noninterference_negative_controls(ev, ck, rn, fn_)


def _noninterference_negative_controls(ev, ck, untapped_receipt, untapped_digest):
    """Fixer finding R4-2: the comparison above must be able to FAIL. Three test-only ExactTap SUBCLASSES interfere
    (master classes untouched); each 50-update prefix must differ from the untapped run, or the tap's own
    state-digest guard must end the run ERROR. Scope: an RNG stream outside fixture.state_dict() (e.g. the global
    torch RNG) is invisible to the guard and detectable only downstream through the batch/metric/state comparison."""
    import math as _math
    import torch
    import run_exact_vector as rev
    from lib import common
    from lib import tap as tapmod

    def nudge_first_g_parameter(fixture):
        param = next(fixture.trainer.G.parameters())        # master GANTrainer keeps the generator as .G
        with torch.no_grad():
            flat = param.data.view(-1)
            flat[:1] = torch.nextafter(flat[:1], torch.full_like(flat[:1], _math.inf))

    class RngAfterReadTap(tapmod.ExactTap):
        """Draws once from fixture.data_rng after each recorded read (outside the read's digest guard)."""

        def _check(self, fixture, result, n, seed):
            super()._check(fixture, result, n, seed)
            rng = fixture.data_rng
            torch.rand(1, generator=rng, device=rng.device)

    class NudgeAfterReadTap(tapmod.ExactTap):
        """Moves the first generator parameter by one float32 ulp after the first recorded read."""

        def _check(self, fixture, result, n, seed):
            super()._check(fixture, result, n, seed)
            if len(self.checks) == 1:
                nudge_first_g_parameter(fixture)

    class NudgeInsideReadTap(tapmod.ExactTap):
        """Moves the first generator parameter by one ulp INSIDE the read (the guard's d0/d1 window)."""

        def _serve_table(self, trainer):
            nudge_first_g_parameter(self.fixture)
            return super()._serve_table(trainer)

    ev["negative_controls"] = {}
    rr = untapped_receipt["reproducibility"]
    for label, cls, expect in (("rng-after-read", RngAfterReadTap, "differs"),
                               ("nudge-after-read", NudgeAfterReadTap, "differs"),
                               ("nudge-inside-read", NudgeInsideReadTap, "guard")):
        name = f"c2-negative-{label}-unified_v20-p50"
        out = fresh(name)
        argv = ["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", "50",
                "--log", f"controls__{name}"]
        cell = rev.run(argv, tap_class=cls)
        rec = ev["negative_controls"][label] = {"runner_argv": argv, "tap_class": f"controls.run_controls.{cls.__name__}"
                                                f"(ExactTap)", "cell_status": cell["status"],
                                                "cell_reason": cell["reason"]}
        if expect == "guard":
            ck(cell["status"] == "ERROR" and "changed fixture state" in (cell["reason"] or ""),
               f"negative {label}: the tap's own state-digest guard ends the run ERROR",
               status=cell["status"], reason=cell["reason"])
            continue
        if not ck(cell["execution_status"] == "COMPLETE" and cell["completed_updates"] == 50,
                  f"negative {label}: the interfering 50-update prefix ran", status=cell["status"], reason=cell["reason"]):
            continue
        rx = read_json(out / "host" / "receipt.json")
        digest = final_state_digest(out / "host" / "final-state.pt")
        diffs = {"batch_sequence_sha256": rx["reproducibility"]["batch_sequence_sha256"] != rr["batch_sequence_sha256"],
                 "final_state_digest": digest != untapped_digest,
                 "observation_metrics": [o["metrics"] for o in rx["observations"]]
                 != [o["metrics"] for o in untapped_receipt["observations"]]}
        rec["detected_by"] = sorted(k for k, v in diffs.items() if v)
        ck(diffs["final_state_digest"] and (label != "rng-after-read" or diffs["batch_sequence_sha256"]),
           f"negative {label}: the tapped-vs-untapped comparison detects the interference",
           detected_by=rec["detected_by"])


# ---------------------------------------------------------------- control 3: forbidden fallback
@control(3, "forbidden fallback")
def control_forbidden_fallback(ev, ck):
    """A failing pin ends BLOCKED; a raising tap ends ERROR; neither yields a sampled-score substitute.
    Amendment B-1: a BLOCKED ring8 record may carry eligibility fields (never numbers); the DV12 BLOCK of the master
    presets e22 / atlas is INELIGIBLE, a relabeled or runtime BLOCK is not (see _blocked_eligibility_controls)."""
    need_media()
    import run_exact_vector as rev
    import score_cells
    from lib import common
    from lib import tap as tapmod

    class RaisingTap(tapmod.ExactTap):
        """Test-only ExactTap SUBCLASS for control 3: the declared serve call raises (master classes untouched)."""

        def _serve_table(self, trainer):
            raise RuntimeError("B6 control 3: deliberately raising tap (test-only ExactTap subclass)")

    scorer_calls = []

    def forbidden_scorer(*args, **kwargs):
        scorer_calls.append(args[:1])
        raise AssertionError("score_table must never be called for a non-COMPLETE cell")

    metric_names = set(RING_METRICS)

    def no_substitute(label, recipe, out, cell, expected, eligibility=None):
        doc = read_json(out / "exact-tap.json")
        cell_disk = read_json(out / "cell.json")
        record = score_cells.score_cell(common.ID_R8A, recipe, out, None, forbidden_scorer)
        allowed = B1_ELIGIBILITY_KEYS if expected == "BLOCKED" else set()     # amendment B-1: a separate field
        extra = sorted(set(record) - {"identity", "candidate", "status", "reason"} - allowed)
        numbers = sorted(metric_names & all_keys(record))
        ck(record["status"] == expected and not extra and not numbers and record.get("eligibility") == eligibility,
           f"{label}: score_cells passes {expected} through verbatim with no numbers"
           + (f" (eligibility {eligibility})" if eligibility else ""),
           record_status=record["status"], eligibility=record.get("eligibility"), extra_keys=extra,
           metric_keys=numbers)
        ck(not (out / "exact-tables.npz").exists() and doc["checks"] == [] and doc["tables_sha256"] is None,
           f"{label}: no exact table and no exact check recorded")
        ck(not (metric_names & (all_keys(cell_disk) | all_keys(doc))) and cell_disk["scored"] is False
           and "verdict" not in cell_disk,
           f"{label}: cell.json and exact-tap.json carry no metric values and no verdict (no sampled substitute)")
        return doc

    ev["dv12"] = {}
    for recipe in ("atlas", "e22"):
        name = f"c3-fallback-{recipe}-p5"
        out = fresh(name)
        argv = ["--identity", common.ID_R8A, "--recipe", recipe, "--out", str(out), "--steps", "5",
                "--log", f"controls__{name}"]
        cell = rev.run(argv)
        receipt_path = out / "host" / "receipt.json"
        ev["dv12"][recipe] = {"runner_argv": argv, "cell_status": cell["status"], "cell_reason": cell["reason"],
                              "completed_updates": cell["completed_updates"],
                              "host_receipt_status": read_json(receipt_path)["status"] if receipt_path.exists() else None}
        ck(cell["status"] == "BLOCKED", f"{recipe}: cell BLOCKED", status=cell["status"], reason=cell["reason"])
        ck(cell["reason"] is not None and "DV12" in cell["reason"] and "continuous_policy='dv12'" in cell["reason"],
           f"{recipe}: BLOCKED reason names the DV12 pin", reason=cell["reason"])
        ck(cell["completed_updates"] == 0, f"{recipe}: blocked at the first check (no training past the pin failure)")
        doc = no_substitute(recipe, recipe, out, cell, "BLOCKED", eligibility="INELIGIBLE")
        ck(doc["status"] == "BLOCKED" and doc["blocked_pins"]["recipe_continuous_policy"] == "dv12"
           and doc["blocked_pins"]["policy_controller"] is not None,
           f"{recipe}: tap record BLOCKED with the failing pin values", blocked_pins_controller=doc["blocked_pins"][
               "policy_controller"])
    name = "c3-raising-tap-unified_v20-p5"
    out = fresh(name)
    argv = ["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", "5",
            "--log", f"controls__{name}"]
    cell = rev.run(argv, tap_class=RaisingTap)
    receipt_path = out / "host" / "receipt.json"
    ev["raising_tap"] = {"runner_argv": argv, "tap_class": "controls.run_controls.RaisingTap(ExactTap)",
                         "cell_status": cell["status"], "cell_reason": cell["reason"],
                         "host_receipt_status": read_json(receipt_path)["status"] if receipt_path.exists() else None}
    ck(cell["status"] == "ERROR" and "deliberately raising tap" in (cell["reason"] or ""),
       "raising tap: cell ERROR with the injected fault as reason", status=cell["status"], reason=cell["reason"])
    doc = no_substitute("raising-tap", "unified_v20", out, cell, "ERROR")
    ck(doc["status"] == "ERROR" and "deliberately raising tap" in (doc["error"] or ""),
       "raising tap: tap record ERROR (not BLOCKED)", tap_status=doc["status"])
    _forged_complete_cells(ev, ck, forbidden_scorer, {"BLOCKED": OUT_ROOT / "c3-fallback-e22-p5", "ERROR": out})
    _blocked_eligibility_controls(ev, ck, forbidden_scorer, OUT_ROOT / "c3-fallback-e22-p5")
    _build_refusal_controls(ev, ck, forbidden_scorer, no_substitute)
    _b1_review_controls(ev, ck, forbidden_scorer, OUT_ROOT / "c3-fallback-e22-p5")
    ck(not scorer_calls, "the scorer was never invoked for any BLOCKED/ERROR/forged cell", calls=len(scorer_calls))
    _averaged_serving_census(ev, ck)


B1_ELIGIBILITY_KEYS = {"eligibility", "eligibility_reason", "ineligible_short", "blocked_pin_classes",
                       "config_categories", "recipe_implied", "recipe_declaration", "blocked_at_first_check", "prefix",
                       "blocked_source"}
B1_MEMBERSHIP = "served draw not a table row: 3/4096 draws, max_dev=0.12"


def _forge_blocked(src, name, recipe=None, failures=None, receipt_edit=None, tap_edit=None):
    """Copy a real BLOCKED control cell; relabel every recorded recipe name (``recipe``; a build-refusal record's
    declared recipe too) and/or replace the tap's recorded pin failures (``failures``, with their classes and the
    cell reason) and/or edit the receipt / tap document (``receipt_edit`` / ``tap_edit``); re-bind every recorded sha.
    The recorded pins are left as the master tap wrote them."""
    import served_pins
    from lib import common
    out = fresh(name)
    shutil.copytree(src, out, dirs_exist_ok=True)
    doc, cell = read_json(out / "exact-tap.json"), read_json(out / "cell.json")
    receipt = read_json(out / "host" / "receipt.json")
    if recipe is not None:
        for holder in (doc, receipt, cell, doc.get("build_refusal") or {}):
            for key in ("recipe", "declared_recipe"):
                if isinstance(holder.get(key), dict):
                    holder[key]["name"] = recipe
        for key in ("recipe_requested", "recipe_name"):
            if isinstance(cell.get(key), str):
                cell[key] = recipe
    if failures is not None:
        classes = [list(c) for c in served_pins.classify_pin_failures(failures)]
        doc.update(blocked_reason="; ".join(failures), blocked_failures=list(failures), blocked_pin_classes=classes)
        cell.update(reason="tap pin: " + "; ".join(failures), blocked_failures=list(failures),
                    blocked_pin_classes=classes)
    if receipt_edit is not None:
        receipt_edit(receipt)
    if tap_edit is not None:
        tap_edit(doc)
    common.write_json(out / "exact-tap.json", doc)
    cell["host"].update(receipt_sha256=common.write_json(out / "host" / "receipt.json", receipt))
    cell["tap"].update(exact_tap_json_sha256=common.sha256_file(out / "exact-tap.json"))
    common.write_json(out / "cell.json", cell)
    return out


def _blocked_eligibility_controls(ev, ck, forbidden_scorer, real_e22):
    """Amendment B-1 on the real master BLOCKED tap: the e22 DV12 BLOCK (config-only, implied by
    get_recipe('e22').to_dict()) is INELIGIBLE; the same evidence relabeled unified_v20 (continuous_policy None) is
    INVALID; a runtime (membership) BLOCK stays BLOCKED with competence undetermined."""
    import rank_v3
    import score_cells
    import served_pins
    from lib import common
    g1d_pass = {"status": "COMPLETE", "verdict": "PASS"}
    real_cell = read_json(real_e22 / "cell.json")
    tap_doc = read_json(real_e22 / "exact-tap.json")
    ev["b1"] = {"real_e22": {"tap_blocked_failures": tap_doc.get("blocked_failures"),
                             "tap_blocked_pin_classes": tap_doc.get("blocked_pin_classes"),
                             "cell_blocked_pin_classes": real_cell.get("blocked_pin_classes"),
                             "cell_blocked_failures_source": real_cell.get("blocked_failures_source")}}
    ck(tap_doc.get("blocked_pin_classes") == real_cell.get("blocked_pin_classes")
       and [c for c, _ in tap_doc.get("blocked_pin_classes") or []] == ["config"]
       and real_cell.get("blocked_failures") == tap_doc.get("blocked_failures")
       and real_cell.get("blocked_failures_source") == "exact tap",
       "e22: the master tap and the runner cell record the DV12 pin failure as config-class",
       classes=tap_doc.get("blocked_pin_classes"))
    rec = score_cells.score_cell(common.ID_R8A, "e22", real_e22, None, forbidden_scorer)
    verdict, why = rank_v3.competent(rec, g1d_pass)
    ev["b1"]["real_e22"].update(record_status=rec["status"], eligibility=rec.get("eligibility"),
                                ineligible_short=rec.get("ineligible_short"), competent=verdict, competent_reason=why)
    ck(rec["status"] == "BLOCKED" and rec.get("eligibility") == "INELIGIBLE"
       and rec.get("recipe_implied") == ["dv12"] and rec.get("blocked_at_first_check") is True,
       "e22 (real master BLOCKED tap): score_cells BLOCKED with eligibility INELIGIBLE (DV12 implied by the declaration)",
       status=rec["status"], eligibility=rec.get("eligibility"), short=rec.get("ineligible_short"))
    ck(verdict == "INELIGIBLE", "e22: rank_v3.competent -> INELIGIBLE (not FAIL, not undetermined) beside a g1d PASS",
       competent=verdict)
    out = _forge_blocked(real_e22, "c3-b1-forged-unified_v20-relabel", recipe="unified_v20")
    rec = score_cells.score_cell(common.ID_R8A, "unified_v20", out, None, forbidden_scorer)
    verdict, _ = rank_v3.competent(rec, g1d_pass)
    ev["b1"]["relabeled_unified_v20"] = {"dir": out.name, "record_status": rec["status"], "reason": rec["reason"],
                                         "competent": verdict}
    ck(rec["status"] == "INVALID" and "blocked reason not implied by the recipe declaration" in rec["reason"]
       and rec.get("eligibility") is None,
       "relabeled unified_v20 copy of the e22 BLOCK (continuous_policy None): INVALID, not INELIGIBLE",
       status=rec["status"], reason=rec["reason"][:200])
    ck(verdict is None, "relabeled copy: rank_v3.competent -> None (undetermined)", competent=verdict)
    out = _forge_blocked(real_e22, "c3-b1-forged-runtime-membership", failures=[B1_MEMBERSHIP])
    rec = score_cells.score_cell(common.ID_R8A, "e22", out, None, forbidden_scorer)
    verdict, _ = rank_v3.competent(rec, g1d_pass)
    ev["b1"]["forged_runtime_membership"] = {"dir": out.name, "record_status": rec["status"],
                                             "eligibility": rec.get("eligibility"),
                                             "eligibility_reason": rec.get("eligibility_reason"), "competent": verdict}
    ck(served_pins.classify_pin_failure(B1_MEMBERSHIP) == served_pins.PIN_RUNTIME
       and rec["status"] == "BLOCKED" and rec.get("eligibility") == "UNDETERMINED",
       "forged runtime (membership) BLOCK on e22: stays BLOCKED, eligibility UNDETERMINED",
       status=rec["status"], eligibility=rec.get("eligibility"))
    ck(verdict is None, "runtime BLOCK: rank_v3.competent -> None (undetermined, never INELIGIBLE)", competent=verdict)
    mixed = [tap_doc["blocked_failures"][0], B1_MEMBERSHIP]
    out = _forge_blocked(real_e22, "c3-b1-forged-mixed", failures=mixed)
    rec = score_cells.score_cell(common.ID_R8A, "e22", out, None, forbidden_scorer)
    ev["b1"]["forged_mixed"] = {"dir": out.name, "record_status": rec["status"], "eligibility": rec.get("eligibility")}
    ck(rec["status"] == "BLOCKED" and rec.get("eligibility") == "UNDETERMINED",
       "forged mixed (DV12 + membership) BLOCK: stays BLOCKED, eligibility UNDETERMINED",
       status=rec["status"], eligibility=rec.get("eligibility"))


def _build_refusal_controls(ev, ck, forbidden_scorer, no_substitute):
    """Fixer (B-1) on real master runs (0 updates; master refuses to construct the host, nothing trains): finding 4
    (a forged e22 BLOCK whose sha-bound receipt records updates and an observation is INVALID) and the build-refusal
    extension (finding 1): e22_routed -> BLOCKED (master build refusal, config "routed") scoring INELIGIBLE; the same
    evidence relabeled e22 (independent rows) or re-headed with another master build error is INVALID; a real ddgan
    build error (model family, not a declared served-law configuration) stays ERROR."""
    import rank_v3
    import run_exact_vector as rev
    import score_cells
    import served_pins
    from lib import common
    g1d_error = {"status": "ERROR"}
    ev["b1_fixer"] = {}
    out = _forge_blocked(OUT_ROOT / "c3-fallback-e22-p5", "c3-b1fix-forged-receipt-updates",
                         receipt_edit=lambda r: r.update(completed_updates=5, observations=[{"step": 0, "metrics": {}}]))
    rec = score_cells.score_cell(common.ID_R8A, "e22", out, None, forbidden_scorer)
    ev["b1_fixer"]["forged_receipt_updates"] = {"dir": out.name, "record_status": rec["status"], "reason": rec["reason"]}
    ck(rec["status"] == "INVALID" and "completed_updates=5" in rec["reason"] and rec.get("eligibility") is None,
       "finding 4: a forged e22 BLOCK whose receipt records 5 updates and an observation is INVALID (sha re-bound)",
       status=rec["status"], reason=rec["reason"][:200])
    name = "c3-b1fix-routed-build-refusal-e22_routed-p2"
    real = fresh(name)
    argv = ["--identity", common.ID_R8A, "--recipe", "e22_routed", "--out", str(real), "--steps", "2",
            "--log", f"controls__{name}"]
    cell = rev.run(argv)
    receipt = read_json(real / "host" / "receipt.json")
    ev["b1_fixer"]["e22_routed"] = {"runner_argv": argv, "cell_status": cell["status"], "cell_reason": cell["reason"],
                                    "completed_updates": cell["completed_updates"],
                                    "receipt_head": (receipt.get("failed_bounds") or [None])[0],
                                    "blocked_pin_classes": cell.get("blocked_pin_classes")}
    ck(cell["status"] == "BLOCKED" and (cell["reason"] or "").startswith("master build refusal: routed control active")
       and cell["completed_updates"] == 0 and receipt.get("failed_bounds", [None])[0]
       == served_pins.build_refusal_head("routed"),
       "e22_routed (real master run): GANTrainer's routed-row refusal -> cell BLOCKED (master build refusal), 0 updates",
       status=cell["status"], reason=cell["reason"])
    doc = no_substitute("e22_routed", "e22_routed", real, cell, "BLOCKED", eligibility="INELIGIBLE")
    ck(doc["blocked_source"] == served_pins.BUILD_REFUSAL_SOURCE and doc["blocked_pins"] is None
       and doc["case"] is None and doc["blocked_pin_classes"] == [["config", doc["blocked_failures"][0]]],
       "e22_routed: the never-attached tap records the build refusal as config-class (no pins, no case)",
       classes=doc["blocked_pin_classes"])
    rec = score_cells.score_cell(common.ID_R8A, "e22_routed", real, None, forbidden_scorer)
    verdict, why = rank_v3.competent(rec, g1d_error)
    ev["b1_fixer"]["e22_routed"].update(record_status=rec["status"], eligibility=rec.get("eligibility"),
                                        ineligible_short=rec.get("ineligible_short"), competent=verdict,
                                        competent_reason=why)
    ck(rec["status"] == "BLOCKED" and rec.get("eligibility") == "INELIGIBLE" and rec.get("recipe_implied") == ["routed"]
       and rec.get("blocked_source") == served_pins.BUILD_REFUSAL_SOURCE,
       "e22_routed: score_cells BLOCKED with eligibility INELIGIBLE (routed rows implied by get_recipe('e22_routed'))",
       status=rec["status"], eligibility=rec.get("eligibility"), short=rec.get("ineligible_short"))
    ck(verdict == "INELIGIBLE" and f"{common.ID_G1D}: ERROR" in why,
       "e22_routed: rank_v3.competent -> INELIGIBLE beside its g1d ERROR (shown, not counted)", competent=verdict)
    out = _forge_blocked(real, "c3-b1fix-forged-e22-relabel", recipe="e22")
    rec = score_cells.score_cell(common.ID_R8A, "e22", out, None, forbidden_scorer)
    verdict, _ = rank_v3.competent(rec, g1d_error)
    ev["b1_fixer"]["relabeled_e22"] = {"dir": out.name, "record_status": rec["status"], "reason": rec["reason"],
                                       "competent": verdict}
    ck(rec["status"] == "INVALID" and "blocked reason not implied by the recipe declaration" in rec["reason"]
       and verdict is None,
       "build refusal relabeled e22 (row_policy independent): INVALID, competent None", status=rec["status"],
       reason=rec["reason"][:200])
    other = ("API execution or metric error: ValueError: GANTrainer supports unconditional scalar GANs with particle "
             "priors and no encoder")
    out = _forge_blocked(real, "c3-b1fix-forged-other-build-error",
                         receipt_edit=lambda r: r.update(failed_bounds=[other]),
                         tap_edit=lambda t: t["build_refusal"].update(receipt_head=other))
    rec = score_cells.score_cell(common.ID_R8A, "e22_routed", out, None, forbidden_scorer)
    ev["b1_fixer"]["forged_other_build_error"] = {"dir": out.name, "record_status": rec["status"],
                                                  "reason": rec["reason"]}
    ck(rec["status"] == "INVALID" and "not a declared master build refusal" in rec["reason"],
       "build refusal re-headed with another master build error: INVALID", status=rec["status"],
       reason=rec["reason"][:200])
    name = "c3-b1fix-ddgan-build-error-p2"
    out = fresh(name)
    argv = ["--identity", common.ID_R8A, "--recipe", "ddgan", "--out", str(out), "--steps", "2",
            "--log", f"controls__{name}"]
    cell = rev.run(argv)
    ev["b1_fixer"]["ddgan"] = {"runner_argv": argv, "cell_status": cell["status"], "cell_reason": cell["reason"]}
    ck(cell["status"] == "ERROR" and "GANTrainer supports unconditional scalar GANs" in (cell["reason"] or "")
       and "blocked_failures" not in cell,
       "ddgan (real master build error, not a declared served-law configuration): stays ERROR, never BLOCKED",
       status=cell["status"], reason=cell["reason"])
    doc = no_substitute("ddgan", "ddgan", out, cell, "ERROR")
    ck(doc["status"] == "CLOSED" and doc["blocked_source"] is None and doc["build_refusal"] is None,
       "ddgan: tap record CLOSED with no BLOCK", tap_status=doc["status"])


def _b1_review_controls(ev, ck, forbidden_scorer, real_e22):
    """Fixer (B-1 review) on copies of the real master e22 DV12 BLOCK (sha re-bound by the forger each time; the scorer
    is never called): (1) cell.json recording exact tables, 25 tap checks and a divergence beside the no-check tap
    document; (2) the tap sha bound to a subpath decoy while the real exact-tap.json is edited without re-binding;
    (3) a self-consistent BLOCK re-recorded on a 64-row host. Each reached INELIGIBLE before the fix; each is INVALID."""
    import numpy as np
    import served_pins
    import score_cells
    from lib import common
    ev["b1_review"] = {}

    def check(name, out, needle, what):
        rec = score_cells.score_cell(common.ID_R8A, "e22", out, None, forbidden_scorer)
        ev["b1_review"][name] = {"dir": out.name, "record_status": rec["status"], "reason": rec["reason"][:240]}
        ck(rec["status"] == "INVALID" and needle in rec["reason"] and rec.get("eligibility") is None, what,
           status=rec["status"], reason=rec["reason"][:200])

    out = _forge_blocked(real_e22, "c3-b1rev-forged-cell-tables-diverged")
    np.savez(out / "exact-tables.npz", step1200=np.zeros((256, 2), dtype="<f4"))
    cell = read_json(out / "cell.json")
    cell["tap"].update(exact_tables_npz="exact-tables.npz",
                       exact_tables_npz_sha256=common.sha256_file(out / "exact-tables.npz"),
                       checks=list(range(0, 1201, 50)), status="DIVERGED")
    cell["diverged"] = {"step": 600, "stopped_by": "host", "fail_kind": served_pins.DIVERGED_FAIL_KIND}
    common.write_json(out / "cell.json", cell)
    check("cell_records_tables_checks_divergence", out, "cell.json records a divergence",
          "real e22 BLOCK whose cell.json records exact tables, 25 checks and a divergence: INVALID (not INELIGIBLE)")
    out = _forge_blocked(real_e22, "c3-b1rev-forged-subpath-decoy")
    (out / "sub").mkdir()
    (out / "sub" / "exact-tap.json").write_bytes((out / "exact-tap.json").read_bytes())
    cell = read_json(out / "cell.json")
    cell["tap"]["exact_tap_json"] = "sub/exact-tap.json"
    common.write_json(out / "cell.json", cell)
    doc = read_json(out / "exact-tap.json")
    doc["dim"] = 999
    common.write_json(out / "exact-tap.json", doc)                 # the file the scorer reads, sha NOT re-bound
    check("subpath_decoy", out, "not a bare file name",
          "real e22 BLOCK with its tap sha bound to a subpath decoy and the real tap edited: INVALID")
    doc = read_json(real_e22 / "exact-tap.json")
    pins = dict(doc["blocked_pins"], rows=64, prior_num_particles=64,
                serve_call=dict(doc["blocked_pins"]["serve_call"], n=64))
    failures = served_pins.tap_pin_failures(pins, 64)
    head = f"{served_pins.RECEIPT_ERROR_PREFIX}TapPinError: {'; '.join(failures)}"
    out = _forge_blocked(real_e22, "c3-b1rev-forged-64-row-host", failures=failures,
                         receipt_edit=lambda r: r.update(failed_bounds=[head]),
                         tap_edit=lambda t: t.update(rows=64, blocked_pins=pins))
    ev["b1_review"]["host_64_failure_classes"] = [c for c, _ in served_pins.classify_pin_failures(failures)]
    check("host_64_rows", out, "tap rows 64",
          "real e22 DV12 BLOCK re-recorded self-consistently on a 64-row host (config-only failures): INVALID")


def _synthetic_admitted_atoms_card():
    """A synthetic ADMITTED atoms card (control-only; not a declared card): lets score_cell reach its tap check."""
    return {"id": "synthetic-control3", "synthetic_control_card": True, "cohort": "atoms", "rows": 256, "dim": 2,
            "structural": [], "validity": ["rows==256", "sum_w==1"],
            "gates": [{"metric": "hq", "op": ">=", "class": "mass", "badness": "1-x", "catches": ["d"],
                       "lattice": {"kind": "multiples", "step": 1 / 256}}],
            "thresholds": {"admitted": True, "gates": {"hq>=": {"tau": .5, "zero": 1.0}}}}


def _forge_complete(src, name, tap_edit=None):
    """Copy a real control cell and forge it COMPLETE (cell + host receipt at the full default protocol, a planted
    synthetic table file, every recorded sha re-bound), optionally editing its exact-tap.json first."""
    import numpy as np
    from lib import common
    out = fresh(name)
    shutil.copytree(src, out, dirs_exist_ok=True)
    if tap_edit is not None:
        doc = read_json(out / "exact-tap.json")
        tap_edit(doc)
        common.write_json(out / "exact-tap.json", doc)
    steps = list(range(0, 1201, 50))
    receipt = read_json(out / "host" / "receipt.json")
    receipt.update(status="COMPLETE", default_protocol_complete=True, completed_updates=1200)
    receipt["protocol"].update(metric_evaluation_steps=steps, updates=1200, default_updates=1200)
    rs = common.write_json(out / "host" / "receipt.json", receipt)
    rng = np.random.default_rng(3)
    np.savez(out / "exact-tables.npz", **{f"step{s}": rng.standard_normal((256, 2)).astype(np.float32) for s in steps})
    cell = read_json(out / "cell.json")
    cell.update(status="COMPLETE", reason=None, execution_status="COMPLETE", completed_updates=1200, prefix=False)
    cell["host"].update(receipt_sha256=rs, status="COMPLETE", default_protocol_complete=True)
    cell["tap"].update(exact_tap_json_sha256=common.sha256_file(out / "exact-tap.json"),
                       exact_tables_npz="exact-tables.npz",
                       exact_tables_npz_sha256=common.sha256_file(out / "exact-tables.npz"))
    common.write_json(out / "cell.json", cell)
    return out, cell["recipe_requested"]


def _forged_complete_cells(ev, ck, forbidden_scorer, sources):
    """Fixer finding R4-7: score_cells must re-verify the exact-tap record, so a cell.json forged COMPLETE beside a
    real BLOCKED / ERROR tap, or beside an unclosed (RECORDING) tap, is INVALID with no numbers; a real CLOSED tap
    passes the same verification (positive control) and the forged cell then stops at the missing metric steps."""
    import run_exact_vector as rev
    import score_cells
    import served_pins
    from lib import common
    entry = {"card": _synthetic_admitted_atoms_card(), "path": "(synthetic control card)", "sha256": None}
    ev["forged_complete"] = {}
    name = "c3-closed-tap-unified_v20-p5"
    closed = fresh(name)
    argv = ["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(closed), "--steps", "5",
            "--log", f"controls__{name}"]
    cell = rev.run(argv)
    closed_doc = read_json(closed / "exact-tap.json")
    real_problems = served_pins.tap_document_failures(closed_doc, 256)
    ev["forged_complete"]["positive_closed_tap"] = {"runner_argv": argv, "cell_status": cell["status"],
                                                    "tap_status": closed_doc["status"],
                                                    "tap_document_failures": real_problems}
    ck(cell["execution_status"] == "COMPLETE" and closed_doc["status"] == "CLOSED" and not real_problems,
       "positive control: a real CLOSED tap record (5-update prefix) passes the score-time tap verification",
       problems=real_problems)
    cases = [("BLOCKED", sources["BLOCKED"], None, "tap status 'BLOCKED'"),
             ("ERROR", sources["ERROR"], None, "tap status 'ERROR'"),
             ("RECORDING", closed, lambda d: d.update(status="RECORDING"), "tap status 'RECORDING'"),
             ("CLOSED", closed, None, None)]
    for label, src, edit, needle in cases:
        out, recipe = _forge_complete(src, f"c3-forged-complete-{label.lower()}", edit)
        record = score_cells.score_cell(common.ID_R8A, recipe, out, entry, forbidden_scorer)
        rec = ev["forged_complete"][label] = {"source": str(src), "out": str(out), "status": record["status"],
                                              "reason": record.get("reason")}
        numeric = sorted(set(record) & {"verdict", "v1", "v1_e", "checks", "binding_gate"})
        if needle is not None:
            ck(record["status"] == "INVALID" and "exact tap not verified" in (record.get("reason") or "")
               and needle in record["reason"] and not numeric,
               f"forged COMPLETE cell beside a {label} tap: INVALID (tap not verified), no numbers", **rec)
        else:
            ck(record["status"] == "INCOMPLETE" and "tap has no table for metric steps" in (record.get("reason") or "")
               and not numeric,
               "forged COMPLETE cell beside the real CLOSED 5-update tap: passes the tap check and stops INCOMPLETE "
               "at the missing metric steps (the verification is not a blanket refusal)", **rec)


def _averaged_serving_census(ev, ck):
    """Fixer finding R4-3: which master 0.18.1 presets serve an average (serve_average > 0), and are they all DV12
    (so the tap BLOCKs them on the pin before any averaged table could be scored)? Names are parsed from
    get_recipe's own unknown-name error; presets that need explicit bindings to construct are listed separately."""
    from particlegan.recipes import get_recipe
    try:
        get_recipe("__v3_control_unknown_recipe__")
        names = []
    except ValueError as error:
        match = re.search(r"choose (.+)$", str(error))
        names = [n.strip() for n in match.group(1).split(",")] if match else []
    census, unconstructible = {}, {}
    for name in names:
        try:
            r = get_recipe(name)
        except Exception as error:  # noqa: BLE001 - recorded, not hidden
            unconstructible[name] = f"{type(error).__name__}: {str(error)[:160]}"
            continue
        census[name] = {"serve_average": float(r.serve_average), "continuous_policy": r.continuous_policy}
    averaged = {n: v for n, v in census.items() if v["serve_average"] > 0}
    unguarded = sorted(n for n, v in averaged.items() if v["continuous_policy"] is None)
    ev["averaged_serving_census"] = {
        "presets": len(names), "constructed": len(census), "unconstructible_without_bindings": unconstructible,
        "serve_average_gt_0": averaged, "serve_average_gt_0_without_continuous_policy": unguarded,
        "scope": "the tap's averaged-serving branch (served_source='averaged') is not reached by any master 0.18.1 "
                 "preset that passes the DV12 pin; it is unverified on real runs and stays covered only by unit tests"}
    ck(len(names) > 10 and "unified_v20" in census, "recipe names parsed from master get_recipe", presets=len(names))
    ck(not unguarded and all(v["continuous_policy"] == "dv12" for v in averaged.values()),
       "census: every master preset with serve_average > 0 is DV12 (so the tap BLOCKs it on the pin)",
       averaged=averaged, unguarded=unguarded)


# ---------------------------------------------------------------- control 4: wrong evaluator
@control(4, "wrong evaluator")
def control_wrong_evaluator(ev, ck):
    """score_table refuses oracle dicts, sha mismatches and wrong shapes (plus other non-table inputs)."""
    import numpy as np
    import common
    import exact_eval as E
    import gap_v3
    import h1_host
    import line3_law as L
    import tables
    rng = np.random.default_rng(20261215)
    table = (rng.normal(size=(256, 2)) * 2.0).astype(np.float32)
    sha = common.table_sha256(table)
    ok = E.score_table(common.ID_R8A, table, sha)
    ck(isinstance(ok, dict) and ok.get("source") == "exact_table" and ok.get("table_sha256") == sha
       and ok.get("identity") == common.ID_R8A,
       "positive control: a synthetic (256,2) float32 table with its own sha is accepted and scored as an exact table")
    syn_ring = E.ring8_oracle_metrics(centers=tables.ring_centers(8, 2.5), sigma=.10)
    syn_law = L.Line3Law(components=(L.normal(-2.2, .35), L.uniform(.1, 1.1), L.laplace(2.8, .15)),
                         masses=(.45, .35, .20), boundaries=(-.35, 1.55),
                         cores=((-3.5, -.95), (.08, 1.12), (2.0, 3.6)), rows=256, name="synthetic-line3-control4")
    syn_line = E.line3_oracle_metrics(law=syn_law)
    ck(syn_ring.get("source") == syn_line.get("source") == "oracle_closed_form",
       "the oracle dicts used are real oracle outputs (of SYNTHETIC laws) flagged oracle_closed_form")
    cases = []

    def expect_refusal(label, fn, exc=ValueError):
        try:
            fn()
        except exc as error:
            cases.append({"case": label, "refused": True, "type": type(error).__name__, "message": str(error)[:200]})
            return True
        except Exception as error:  # noqa: BLE001
            cases.append({"case": label, "refused": False, "type": type(error).__name__, "message": str(error)[:200]})
            return False
        cases.append({"case": label, "refused": False, "type": None, "message": "accepted"})
        return False

    # oracle dicts (wrong evaluator)
    for ident, oracle, label in ((common.ID_R8A, syn_ring, "ring8 oracle dict -> acquire-exact"),
                                 (common.ID_R8H, syn_ring, "ring8 oracle dict -> hold-exact"),
                                 (common.ID_H1, syn_line, "line3 oracle dict -> line3-exact"),
                                 (common.ID_R8A, {"source": "oracle_closed_form"}, "bare oracle-flagged dict"),
                                 (common.ID_R8A, dict(ok), "an exact-table metrics dict (not a table)")):
        ck(expect_refusal(label, lambda i=ident, o=oracle: E.score_table(i, o, sha)), f"score_table refuses: {label}")
    ck(expect_refusal("h1_host.score_line3_table(oracle dict)", lambda: h1_host.score_line3_table(syn_line, sha)),
       "H1 host scorer refuses an oracle dict")
    ck(expect_refusal("gap_v3.derive_exact(witness=oracle dict)",
                      lambda: gap_v3.derive_exact(_mini_card(), dict(syn_ring), {"d": {"x": 1.0}}, dict(syn_ring))),
       "gap rule refuses an oracle dict presented as a table result")
    # sha mismatches
    flipped = table.copy()
    flipped[0, 0] = np.nextafter(flipped[0, 0], np.float32(np.inf))
    ck(expect_refusal("one-ulp change of one value, original sha", lambda: E.score_table(common.ID_R8A, flipped, sha)),
       "score_table refuses a one-ulp table change under the original sha")
    ck(expect_refusal("unrelated sha", lambda: E.score_table(common.ID_R8A, table, "0" * 64)),
       "score_table refuses an unrelated sha")
    ck(expect_refusal("hold identity with the sha of a different table",
                      lambda: E.score_table(common.ID_R8H, table[::-1].copy(), sha)),
       "score_table refuses a row-permuted table under the original sha")
    # wrong shapes (each with its own correct sha, so only the shape is wrong)
    for ident, shape in ((common.ID_R8A, (255, 2)), (common.ID_R8A, (257, 2)), (common.ID_R8A, (256, 1)),
                         (common.ID_R8A, (128, 2)), (common.ID_R8A, (256, 3)), (common.ID_R8A, (256,)),
                         (common.ID_R8H, (512, 2)), (common.ID_H1, (256, 2)), (common.ID_H1, (255, 1))):
        t = rng.normal(size=shape).astype(np.float32)
        ck(expect_refusal(f"{ident} shape {shape}", lambda i=ident, t=t: E.score_table(i, t, common.table_sha256(t))),
           f"score_table refuses shape {shape} for {ident}")
    # other non-table inputs
    as64 = table.astype(np.float64)
    as64[0, 0] += 1e-12
    for label, fn in (("python list", lambda: E.score_table(common.ID_R8A, table.tolist(), sha)),
                      ("integer dtype", lambda: E.score_table(common.ID_R8A, table.astype(np.int32),
                                                          common.table_sha256(table.astype(np.int32)))),
                      ("float64 not representable in float32", lambda: E.score_table(common.ID_R8A, as64,
                                                                                     common.table_sha256(as64))),
                      ("gaussian1d (continuous identity)", lambda: E.score_table(common.ID_G1D, table, sha))):
        ck(expect_refusal(label, fn), f"score_table refuses: {label}")
    ev["cases"] = cases
    ev["refused"] = sum(c["refused"] for c in cases)
    ev["total"] = len(cases)


def _mini_card():
    return {"id": "synthetic-control4", "cohort": "atoms", "rows": 256, "dim": 2, "validity": [],
            "gates": [{"metric": "x", "op": "<=", "class": "scale", "badness": "x", "eps_g": None, "lattice": None,
                       "catches": ["d"]}],
            "defects": {"d": {"constructor": "synthetic", "params": {}}}, "thresholds": None}


# ---------------------------------------------------------------- control 5: damage (synthetic)
RING_C5 = {"radius": 2.5, "sigma": .10, "rows": 256}
LINE3_C5 = {"components": [["normal", -2.2, .35], ["uniform", .1, 1.1], ["laplace", 2.8, .15]],
            "masses": [.45, .35, .20], "boundaries": [-.35, 1.55], "cores": [[-3.5, -.95], [.08, 1.12], [2.0, 3.6]],
            "rows": 256}


def _ring_card(tables):
    lattice = {"kind": "multiples", "step": 1 / 256}

    def gate(metric, op, cls, badness, eps, lat):
        return {"metric": metric, "op": op, "class": cls, "badness": badness, "eps_g": eps, "lattice": lat,
                "catches": list(tables.RING8_CATCH[metric + op])}
    return {"id": "synthetic-ring8-control5", "synthetic_control_card": True, "cohort": "atoms", "rows": 256, "dim": 2,
            "gates": [gate("hq", ">=", "mass", "1-x", None, lattice), gate("mass_tv", "<=", "mass", "x", None, lattice),
                      gate("min_cov_eigen", ">=", "scale", "x", None, None),
                      gate("max_cov_eigen", "<=", "scale", "x", None, None),
                      gate("max_radial_ks", "<=", "scale", "x", 1 / (2 * 32), None)],
            "structural": [["modes", "==", 8]], "structural_catches": {"modes==": list(tables.RING8_CATCH["modes=="])},
            "validity": ["rows==256", "sum_w==1", "finite"],
            "defects": {n: {"constructor": f"tables.RING8_DEFECTS[{n!r}]", "params": RING_C5}
                        for n in tables.RING8_DEFECTS},
            "witness": {"constructor": "tables.ring8_witness", "params": RING_C5}, "thresholds": None}


def _line3_card(tables, alloc):
    multiples = {"kind": "multiples", "step": 1 / 256}

    def gate(metric, op, cls, badness, eps, lat):
        return {"metric": metric, "op": op, "class": cls, "badness": badness, "eps_g": eps, "lattice": lat,
                "catches": list(tables.LINE3_CATCH[metric + op])}
    return {"id": "synthetic-line3-control5", "synthetic_control_card": True, "cohort": "atoms", "rows": 256, "dim": 1,
            "gates": [gate("mass_tv", "<=", "mass", "x", None, multiples),
                      gate("min_mass_ratio", ">=", "mass", "1-x", None,
                           {"kind": "ratios", "rows": 256, "alloc": list(alloc)}),
                      gate("comp_w1", "<=", "scale", "x", "witness", None),
                      gate("comp_ks", "<=", "scale", "x", "witness", None),
                      gate("outlier_mass", "<=", "mass", "x", None, multiples),
                      gate("mix_ks", "<=", "scale", "x", 1 / (2 * 256), None)],
            "structural": [], "validity": ["rows==256", "sum_w==1", "finite"],
            "defects": {n: {"constructor": f"tables.LINE3_DEFECTS[{n!r}]", "params": LINE3_C5}
                        for n in tables.LINE3_DEFECTS},
            "witness": {"constructor": "tables.line3_witness", "params": LINE3_C5}, "thresholds": None}


def _scan(card, metrics_fn, base, move, target, kmax, rank_v3, metric=None, value_of_k=None):
    """Apply move(X, k) for k = 0..kmax; record the target gate, the joint gate and the exceedance at each k.
    rank_v3.check_key raises unless (k[0] == 0 and max e <= 1) iff the raw joint gate passes (semantic control)."""
    rows = []
    for k in range(kmax + 1):
        X = move(base.copy(), k)
        m = metrics_fn(X)
        key = rank_v3.check_key(card, m)
        value = m.get(metric) if metric else None
        rows.append({"k": k, "target_failed": target in key["failed"], "joint_passed": key["passed"],
                     "e_target": key["e"].get(target), "failed": key["failed"], "value": value,
                     "value_expected": None if value_of_k is None else value_of_k(k)})
    kstar = next((r["k"] for r in rows if r["target_failed"]), None)
    return kstar, rows


def _judge(ck, label, card, rows, kstar, target, tau=None, predicted=None, exact_values=False):
    """Common assertions for one damage scan; returns compact evidence."""
    ck(rows[0]["joint_passed"], f"{label}: undamaged synthetic witness passes the joint gate",
       failed=rows[0]["failed"])
    flipped = ck(kstar is not None, f"{label}: moving rows flips {target} within the scan", kmax=rows[-1]["k"])
    out = {"target": target, "tau_badness": tau, "k_star": kstar, "k_star_predicted": predicted,
           "kmax": rows[-1]["k"]}
    if not flipped:
        return out
    before, at = rows[kstar - 1], rows[kstar]
    ck(not any(r["target_failed"] for r in rows[:kstar]), f"{label}: {target} passes for every k < k*")
    ck(not at["joint_passed"], f"{label}: the joint gate fails at k*")
    if at["e_target"] is not None:
        ck(before["e_target"] <= 1.0 < at["e_target"], f"{label}: exceedance of {target} crosses 1 exactly at k*",
           e_before=before["e_target"], e_at=at["e_target"])
    if predicted is not None:
        ck(kstar == predicted, f"{label}: k* equals the lattice prediction", k_star=kstar, predicted=predicted)
    if exact_values:
        bad = [r["k"] for r in rows if r["value_expected"] is not None and abs(r["value"] - r["value_expected"]) > 1e-15]
        ck(not bad, f"{label}: the gate value moves by exactly one lattice step per moved row", mismatched_k=bad[:5])
    out.update(value_before=before["value"], value_at=at["value"], e_before=before["e_target"], e_at=at["e_target"],
               other_failures_at_k_star=[f for f in at["failed"] if f != target],
               stays_failed_after_k_star=all(r["target_failed"] for r in rows[kstar:]),
               first_joint_failure_k=next((r["k"] for r in rows if not r["joint_passed"]), None))
    return out


def _first_k_above(tau, step):
    k = 0
    while k * step <= tau:
        k += 1
    return k


@control(5, "damage (synthetic)")
def control_damage(ev, ck):
    """Synthetic laws only: gap-rule thresholds derived on a synthetic witness/defect catalog, then moving k witness
    rows flips the declared gate (mass gates at the exact lattice-predicted k)."""
    import numpy as np
    import exact_eval as E
    import gap_v3
    import line3_law as L
    import rank_v3
    import tables
    ev["scope"] = ("SYNTHETIC laws (ring r=2.5, sigma=.10; a 3-component line law that is not H1). The declared "
                   "witness is not touched; SPEC-A 6.5 re-runs this control in step C with frozen thresholds.")
    # ---- synthetic ring8
    C = tables.ring_centers(8, RING_C5["radius"])
    s = RING_C5["sigma"]
    ring_metrics = lambda X: E.ring8_exact_metrics(X, centers=C, sigma=s, rows=256)  # noqa: E731
    W = tables.ring8_witness(C, s, 256)
    card = _ring_card(tables)
    defects = {n: ring_metrics(f(C, s, 256)) for n, f in tables.RING8_DEFECTS.items()}
    derivation = gap_v3.derive_exact(card, ring_metrics(W), defects, E.ring8_oracle_metrics(centers=C, sigma=s))
    ev["ring"] = {"law": RING_C5, "admitted": derivation["admitted"],
                  "admission_failures": derivation["admission"]["failures"]}
    if ck(derivation["admitted"], "synthetic ring8: gap rule v3 admits the synthetic card (a)-(d)",
          failures=derivation["admission"]["failures"]):
        card["thresholds"] = gap_v3.thresholds_block(derivation)
        th = gap_v3.frozen(card)
        ev["ring"]["thresholds"] = {k: {"tau": v["tau"], "zero": v["zero"], "binding_defect": v.get("binding_defect")}
                                    for k, v in th.items()}
        ids = np.argmin(((W[:, None, :] - C[None]) ** 2).sum(-1), axis=1)
        i0, i1 = np.where(ids == 0)[0], np.where(ids == 1)[0]

        def unit(v):
            n = np.linalg.norm(v)
            return v / n if n > 0 else np.array([1.0, 0.0])

        def to_mode1(X, k):
            X[i0[:k]] = W[i1[:k]]
            return X

        def to_radius(r_sig):
            def move(X, k):
                for j in i0[:k]:
                    X[j] = C[0] + r_sig * s * unit(W[j] - C[0])
                return X
            return move

        modes_rr = [np.where(ids == m)[0] for m in range(len(C))]
        round_robin = np.array([modes_rr[m][j] for j in range(max(len(r) for r in modes_rr))
                                for m in range(len(C)) if j < len(modes_rr[m])])

        def all_to_radius(r_sig):
            def move(X, k):
                for j in round_robin[:k]:
                    m = ids[j]
                    X[j] = C[m] + r_sig * s * unit(W[j] - C[m])
                return X
            return move

        def to_point(offset):
            def move(X, k):
                X[i0[:k]] = C[0] + np.asarray(offset) * s
                return X
            return move

        n0 = len(i0)
        specs = [
            ("mass_tv<=", "mass_tv", to_mode1, "k mode-0 rows replaced by copies of mode-1 witness rows",
             lambda k: k / 256),
            ("hq>=", "hq", all_to_radius(4.0),
             "k rows (round-robin over the 8 modes) moved radially to 4 sigma (outside the 3-sigma quality disk)",
             lambda k: (256 - k) / 256),
            ("max_cov_eigen<=", "max_cov_eigen", to_point((2.9, 0.0)),
             "k mode-0 rows moved to c0 + (2.9 sigma, 0)", None),
            ("min_cov_eigen>=", "min_cov_eigen", to_point((0.0, 0.0)), "k mode-0 rows moved to the center c0", None),
            ("max_radial_ks<=", "max_radial_ks", to_radius(1.0), "k mode-0 rows moved radially to 1 sigma", None),
        ]
        ev["ring"]["damages"] = []
        for target, metric, move, how, value_of_k in specs:
            kmax = len(W) if target == "hq>=" else n0
            kstar, rows = _scan(card, ring_metrics, W, move, target, kmax, rank_v3, metric, value_of_k)
            tau = th[target]["tau"]
            predicted = _first_k_above(tau, 1 / 256) if metric in ("mass_tv", "hq") else None
            res = _judge(ck, f"ring {target}", card, rows, kstar, target, tau, predicted,
                         exact_values=value_of_k is not None)
            res["move"] = how
            ev["ring"]["damages"].append(res)
        kstar, rows = _scan(card, ring_metrics, W, to_mode1, "modes==8", n0, rank_v3, "modes")
        res = _judge(ck, "ring modes==8 (structural)", card, rows, kstar, "modes==8", None, n0)
        res["move"] = "k mode-0 rows replaced by copies of mode-1 witness rows (mode 0 empties at k = 32)"
        ev["ring"]["damages"].append(res)
    # ---- synthetic line3 (not H1)
    kinds = {"normal": L.normal, "uniform": L.uniform, "laplace": L.laplace}
    law = L.Line3Law(components=tuple(kinds[k](a, b) for k, a, b in LINE3_C5["components"]),
                     masses=tuple(LINE3_C5["masses"]), boundaries=tuple(LINE3_C5["boundaries"]),
                     cores=tuple(tuple(c) for c in LINE3_C5["cores"]), rows=256, name="synthetic-line3-control5")
    alloc = [int(a) for a in law.alloc]
    line_metrics = lambda X: E.line3_exact_metrics(X, law=law, rows=256)  # noqa: E731
    W1 = tables.line3_witness(law, 256)
    card = _line3_card(tables, alloc)
    defects = {n: line_metrics(f(law, 256)) for n, f in tables.LINE3_DEFECTS.items()}
    derivation = gap_v3.derive_exact(card, line_metrics(W1), defects, E.line3_oracle_metrics(law=law))
    ev["line3"] = {"law": LINE3_C5, "alloc": alloc, "admitted": derivation["admitted"],
                   "admission_failures": derivation["admission"]["failures"]}
    if ck(derivation["admitted"], "synthetic line3: gap rule v3 admits the synthetic card (a)-(d)",
          failures=derivation["admission"]["failures"]):
        card["thresholds"] = gap_v3.thresholds_block(derivation)
        th = gap_v3.frozen(card)
        ev["line3"]["thresholds"] = {k: {"tau": v["tau"], "zero": v["zero"], "binding_defect": v.get("binding_defect")}
                                     for k, v in th.items()}
        starts = np.concatenate([[0], np.cumsum(alloc)])
        comp = [np.arange(starts[k], starts[k + 1]) for k in range(3)]
        med0 = float(np.median(W1[comp[0], 0]))

        def c0_to_c1(X, k):
            X[comp[0][:k]] = W1[comp[1][:k]]
            return X

        def c2_to_c1(X, k):
            X[comp[2][:k]] = W1[comp[1][:k]]
            return X

        def c0_far(X, k):
            X[comp[0][tables.median_ranks(alloc[0], k)] if k else []] = -6.0
            return X

        def c0_extremes_to_median(X, k):
            order = np.concatenate([[comp[0][i], comp[0][-1 - i]] for i in range(alloc[0] // 2)])
            X[order[:k]] = med0
            return X

        specs = [
            ("mass_tv<=", "mass_tv", c0_to_c1, "k component-0 rows replaced by copies of component-1 witness rows",
             lambda k: k / 256, 1 / 256, min(alloc[0], alloc[1])),
            ("min_mass_ratio>=", "min_mass_ratio", c2_to_c1,
             "k component-2 rows replaced by copies of component-1 witness rows", lambda k: (alloc[2] - k) / alloc[2],
             1 / alloc[2], min(alloc[2], alloc[1])),
            ("outlier_mass<=", "outlier_mass", c0_far, "k component-0 rows (median ranks) moved to -6.0 (cell 0, no core)",
             lambda k: k / 256, 1 / 256, alloc[0]),
            ("comp_w1<=", "comp_w1", c0_extremes_to_median,
             "k component-0 rows (outermost first) moved to the component-0 witness median", None, None, alloc[0]),
        ]
        ev["line3"]["damages"] = []
        for target, metric, move, how, value_of_k, step, kmax in specs:
            kstar, rows = _scan(card, line_metrics, W1, move, target, kmax, rank_v3, metric, value_of_k)
            tau = th[target]["tau"]
            predicted = _first_k_above(tau, step) if step else None
            res = _judge(ck, f"line3 {target}", card, rows, kstar, target, tau, predicted,
                         exact_values=value_of_k is not None and target != "min_mass_ratio>=")
            if target == "min_mass_ratio>=":
                bad = [r["k"] for r in rows if abs(r["value"] - r["value_expected"]) > 1e-12]
                ck(not bad, "line3 min_mass_ratio>=: ratio equals (a2-k)/a2 at every k", mismatched_k=bad[:5])
            res["move"] = how
            ev["line3"]["damages"].append(res)


# ---------------------------------------------------------------- control 6: fresh-process import order
MASTER_MODULES = ("particlegan", "particlegan.recipes", "particlegan.particle_prior", "particlegan.training",
                  "particlegan.policy", "benchmarks.toy_audit.api_contract", "benchmarks.toy_audit.api_run",
                  "benchmarks.toy_audit.api_vectors", "benchmarks.toy_audit.api_gaussian1d",
                  "benchmarks.toy_audit.definition_quality", "experiments.forge.state", "lib.toy_models")
V3_LIB_MODULES = ("common", "line3_law", "exact_eval", "tables", "tap", "gap_v3", "rank_v3", "score_cells",
                  "board_v3", "h1_host")
V3_RUN_MODULES = ("run_exact_vector", "run_g1d_v3", "run_h1")
ORIGIN_NAMES = ("lib", "lib.toy_models", "lib.common", "lib.tap", "common", "exact_eval", "line3_law", "tables",
                "gap_v3", "rank_v3", "score_cells", "board_v3", "h1_host", "run_exact_vector", "run_g1d_v3", "run_h1",
                "particlegan", "benchmarks.toy_audit.api_vectors")


def _describe(obj):
    """Process-independent description of a class attribute / registry entry (no memory addresses)."""
    import types
    if isinstance(obj, (staticmethod, classmethod)):
        return f"{type(obj).__name__}({_describe(obj.__func__)})"
    if isinstance(obj, property):
        return f"property({_describe(obj.fget)},{_describe(obj.fset)},{_describe(obj.fdel)})"
    if isinstance(obj, types.FunctionType):
        code = obj.__code__
        return (f"function {obj.__module__}.{obj.__qualname__} {code.co_filename}:{code.co_firstlineno} "
                f"{hashlib.sha256(code.co_code).hexdigest()[:16]}")
    if isinstance(obj, type):
        return f"class {obj.__module__}.{obj.__qualname__}"
    if callable(obj) and hasattr(obj, "__qualname__"):
        return f"callable {getattr(obj, '__module__', '?')}.{obj.__qualname__}"
    text = repr(obj)
    if " at 0x" in text or "object at" in text:
        return f"instance {type(obj).__module__}.{type(obj).__qualname__}"
    return text


def _canon(obj):
    import numpy as np
    if isinstance(obj, dict):
        return {str(k): _canon(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
    if isinstance(obj, (list, tuple)):
        return [_canon(v) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return sorted((_canon(v) for v in obj), key=repr)
    if isinstance(obj, np.ndarray):
        return {"ndarray": hashlib.sha256(np.ascontiguousarray(obj).tobytes()).hexdigest(), "shape": list(obj.shape),
                "dtype": str(obj.dtype)}
    if isinstance(obj, np.generic):
        return _canon(obj.item())
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else str(obj)
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    try:
        import torch
        if isinstance(obj, torch.Tensor):
            return _canon(obj.detach().cpu().numpy())
    except ImportError:  # pragma: no cover
        pass
    return _describe(obj)


def _digest(obj):
    return sha256_text(json.dumps(_canon(obj), sort_keys=True))


def _probe_snapshot():
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit import api_vectors as av
    from benchmarks.toy_audit.api_gaussian1d import Gaussian1DFixture
    from benchmarks.toy_audit.api_vectors import VectorFixture
    from particlegan import recipes as R
    from particlegan.particle_prior import ParticlePrior
    from particlegan.training import GANTrainer
    classes = {"VectorFixture": VectorFixture, "ParticlePrior": ParticlePrior, "GANTrainer": GANTrainer,
               "Gaussian1DFixture": Gaussian1DFixture}
    stable = {
        "default_recipe": R.DEFAULT_RECIPE,
        "unified_v20_recipe_dict_sha256": _digest(R.get_recipe("unified_v20").to_dict()),
        "api_vectors_list_cases_digest": _digest(av.list_cases()),
        "api_contract_discover_digest": _digest(contract.discover()),
        "vector_fixture_attrs_digest": _digest({k: _describe(v) for k, v in vars(VectorFixture).items()}),
        "vector_fixture_attr_names": sorted(vars(VectorFixture)),
        "vector_fixture_mro": [f"{c.__module__}.{c.__qualname__}" for c in VectorFixture.__mro__],
        "class_digests": {n: _digest({k: _describe(v) for k, v in vars(c).items()}) for n, c in classes.items()},
        "module_origins": {n: (getattr(sys.modules[n], "__file__", None) if n in sys.modules else None)
                           for n in ORIGIN_NAMES},
        "lib_namespace_path": sorted(str(p) for p in sys.modules["lib"].__path__),
    }
    # identities are captured after the registry calls above, so lazily filled master caches are not attributed to v3
    identity = {f"class:{n}": dict(vars(c)) for n, c in classes.items()}
    identity.update({f"module:{m}": dict(vars(sys.modules[m])) for m in MASTER_MODULES})
    return identity, stable


def _identity_diff(before, after):
    out = {}
    for group, mapping in before.items():
        now = after[group]
        changed = sorted(k for k in mapping if k in now and now[k] is not mapping[k])
        removed = sorted(k for k in mapping if k not in now)
        added = sorted(k for k in now if k not in mapping)
        out[group] = {"changed": changed, "removed": removed, "added": added}
    return out


def _rng_digests():
    """Digests of the ambient global RNG states (torch CPU default generator, numpy global, python random)."""
    import random

    import numpy as np
    import torch
    return {"torch_cpu": hashlib.sha256(torch.get_rng_state().numpy().tobytes()).hexdigest(),
            "numpy": _digest(list(np.random.get_state())), "python": _digest(random.getstate())}


def _state_key_digests(state):
    """Per-entry digests of a fixture state_dict (top level and one level below) to localize differences."""
    from experiments.forge.state import state_digest
    out = {}
    for key, value in state.items():
        if isinstance(value, dict):
            for sub, item in value.items():
                out[f"{key}/{sub}"] = state_digest({"x": item})
        else:
            out[key] = state_digest({"x": value})
    return out


def _probe_fixture():
    """The ring8 unified_v20 fixture as the protocol builds it (inside master's reproducible_execution, as run_case
    and h1_host.exact_run do), plus a bare contract.build outside any execution context as a diagnostic: the bare
    fixture checkpoints the AMBIENT global torch CPU RNG (GANTrainer state 'cpu_rng'), which torch seeds per process."""
    import torch
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit.reproducibility import reproducible_execution
    from experiments.forge.state import state_digest
    case = contract.discover()[RING8]

    @reproducible_execution
    def protocol_build(*, seed, device):
        fixture = contract.build(case, device=device, seed=seed, recipe_name="unified_v20")
        return state_digest(fixture.state_dict()), fixture

    digest, fixture = protocol_build(seed=0, device="cpu")
    bare = contract.build(case, device="cpu", seed=0, recipe_name="unified_v20")
    bare_state = bare.state_dict()
    return {"initial_state_digest": digest, "construction": "reproducible_execution(seed=0, device='cpu') + "
            "contract.build(api-ring8-acquire, recipe 'unified_v20')",
            "recipe_dict_sha256": _digest(fixture.recipe.to_dict()), "recipe_name": fixture.recipe.name,
            "completed_steps": int(fixture.completed_steps), "fixture_class": type(fixture).__qualname__,
            "bare_build_state_digest": state_digest(bare_state), "bare_build_key_digests": _state_key_digests(bare_state),
            "torch_initial_seed": int(torch.initial_seed())}


def _probe_score():
    import numpy as np
    exact_eval = sys.modules["exact_eval"] if "exact_eval" in sys.modules else importlib.import_module("lib.exact_eval")
    common = sys.modules["common"] if "common" in sys.modules else importlib.import_module("lib.common")
    rng = np.random.default_rng(606)
    table = (rng.normal(size=(256, 2)) * 3.0).astype(np.float32)
    result = exact_eval.score_table(common.ID_R8A, table, common.table_sha256(table))
    return {"synthetic_table_sha256": common.table_sha256(table),
            "score_table_digest": _digest(exact_eval.json_safe(result)), "score_table_source": result.get("source")}


def probe(order, out_path):
    """Run inside a FRESH process: import master and v3 modules in the requested order, then report digests."""
    import torch
    torch.set_num_threads(1)
    result = {"order": order, "pid": os.getpid(), "python": sys.executable,
              "dont_write_bytecode": sys.dont_write_bytecode}

    def import_master():
        for name in MASTER_MODULES:
            importlib.import_module(name)

    def import_v3():
        if str(V3) not in sys.path:
            sys.path.insert(0, str(V3))       # what the v3 tests and runners do before `from lib import ...`
        for name in V3_LIB_MODULES:
            importlib.import_module(f"lib.{name}")
        for name in V3_RUN_MODULES:
            spec = importlib.util.spec_from_file_location(name, V3 / "run" / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)

    if order == "master_first":
        import_master()
        result["fixture_before_v3_import"] = _probe_fixture()
        before_identity, before_stable = _probe_snapshot()
        rng_before = _rng_digests()
        import_v3()
        rng_after = _rng_digests()
        after_identity, after_stable = _probe_snapshot()
        result["within_process"] = {
            "identity_diff": _identity_diff(before_identity, after_identity),
            "stable_before": before_stable, "rng_before_v3_import": rng_before, "rng_after_v3_import": rng_after,
        }
    else:
        import_v3()
        import_master()
        _, after_stable = _probe_snapshot()
    result["stable"] = after_stable
    result["fixture"] = _probe_fixture()
    result["score"] = _probe_score()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(_safe(result), indent=1, sort_keys=True))
    return 0


@control(6, "fresh-process import order")
def control_import_order(ev, ck):
    out_dir = fresh("c6-import-order")
    outs = {}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(MASTER))
    for label, order in (("master_first", "master_first"), ("v3_first", "v3_first"),
                         ("master_first_repeat", "master_first")):
        path = out_dir / f"{label}.json"
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "--probe", order, "--probe-out", str(path)]
        proc = subprocess.run(cmd, cwd=str(V3), env=env, capture_output=True, text=True, timeout=200)
        ck(proc.returncode == 0 and path.exists(), f"{label}: fresh probe process completed",
           returncode=proc.returncode, stderr_tail=proc.stderr[-1500:])
        if proc.returncode != 0 or not path.exists():
            continue
        outs[label] = read_json(path)
        ev[f"{label}_probe"] = {"cmd": " ".join(cmd), "out": str(path)}
    if len(outs) != 3:
        return
    a, b, r = outs["master_first"], outs["v3_first"], outs["master_first_repeat"]
    ck(len({a["pid"], b["pid"], r["pid"], os.getpid()}) == 4, "three distinct fresh processes")
    ck(a["fixture"]["initial_state_digest"] == b["fixture"]["initial_state_digest"] == r["fixture"]["initial_state_digest"],
       "identical initial state digest of a ring8 unified_v20 fixture built as the protocol builds it "
       "(reproducible_execution, seed 0), master-first vs v3-first", digest=a["fixture"]["initial_state_digest"])
    # Diagnostic (explains a bare-build difference; part of the control so the explanation is checked, not assumed)
    bare_diff = lambda x, y: sorted(k for k in x["fixture"]["bare_build_key_digests"]  # noqa: E731
                                    if x["fixture"]["bare_build_key_digests"][k] != y["fixture"]["bare_build_key_digests"].get(k))
    diff_orders, diff_same = bare_diff(a, b), bare_diff(a, r)
    seeds = [a["fixture"]["torch_initial_seed"], b["fixture"]["torch_initial_seed"], r["fixture"]["torch_initial_seed"]]
    ck(set(diff_orders) <= {"trainer/cpu_rng"} and set(diff_same) <= {"trainer/cpu_rng"}
       and (diff_orders == diff_same or not diff_orders),
       "bare contract.build outside reproducible_execution differs only in trainer/cpu_rng (the ambient torch CPU "
       "RNG), and equally between two SAME-order processes: torch seeds its default generator per process, so this "
       "is not an import-order effect",
       bare_diff_master_vs_v3_first=diff_orders, bare_diff_master_vs_master_repeat=diff_same,
       torch_initial_seeds=seeds)
    rb, ra = a["within_process"]["rng_before_v3_import"], a["within_process"]["rng_after_v3_import"]
    ck(rb == ra, "importing every v3 module consumes no global RNG (torch CPU, numpy, python random unchanged)")
    ck(a["fixture"]["bare_build_state_digest"] == a["fixture_before_v3_import"]["bare_build_state_digest"],
       "master-first process: even the bare fixture (ambient RNG included) is identical before and after importing v3")
    ck(a["fixture"]["recipe_dict_sha256"] == b["fixture"]["recipe_dict_sha256"]
       and a["stable"]["unified_v20_recipe_dict_sha256"] == b["stable"]["unified_v20_recipe_dict_sha256"],
       "identical resolved recipe dict", recipe_dict_sha256=a["fixture"]["recipe_dict_sha256"])
    ck(a["fixture"]["initial_state_digest"] == a["fixture_before_v3_import"]["initial_state_digest"]
       and a["fixture"]["recipe_dict_sha256"] == a["fixture_before_v3_import"]["recipe_dict_sha256"],
       "master-first process: the fixture built before and after importing v3 is identical")
    ck(a["score"] == b["score"] and a["score"]["score_table_source"] == "exact_table",
       "identical score_table output on a synthetic table", score_table_digest=a["score"]["score_table_digest"])
    sa, sb, before = a["stable"], b["stable"], a["within_process"]["stable_before"]
    ck(sa["default_recipe"] == sb["default_recipe"] == before["default_recipe"] == "unified_v20",
       "particlegan.recipes.DEFAULT_RECIPE unchanged by importing v3 (both orders)", value=sa["default_recipe"])
    for key in ("api_vectors_list_cases_digest", "api_contract_discover_digest"):
        ck(sa[key] == sb[key] == before[key], f"{key} unchanged by importing v3 and equal across orders",
           digest=sa[key])
    for key in ("vector_fixture_attrs_digest", "vector_fixture_attr_names", "vector_fixture_mro", "class_digests"):
        ck(sa[key] == sb[key] == before[key], f"{key}: master class attributes unchanged and equal across orders")
    diff = a["within_process"]["identity_diff"]
    class_moves = {g: d for g, d in diff.items() if g.startswith("class:") and (d["changed"] or d["removed"] or d["added"])}
    module_moves = {g: {"changed": d["changed"], "removed": d["removed"]} for g, d in diff.items()
                    if g.startswith("module:") and (d["changed"] or d["removed"])}
    ck(not class_moves, "no attribute of VectorFixture/ParticlePrior/GANTrainer/Gaussian1DFixture is rebound, added or "
       "removed by importing v3 (object identity)", moves=class_moves)
    ck(not module_moves, "no existing name in the probed master modules is rebound or removed by importing v3",
       moves=module_moves)
    ck(sa["module_origins"] == sb["module_origins"], "every probed module resolves to the same file in both orders",
       differing=sorted(k for k in sa["module_origins"] if sa["module_origins"][k] != sb["module_origins"].get(k)))
    origins = sa["module_origins"]
    ck(str(origins.get("lib.toy_models", "")).startswith(str(MASTER)) and str(origins.get("lib.common", "")).startswith(str(V3)),
       "`lib` namespace: lib.toy_models from master and lib.common from v3 in both orders (no shadowing)",
       lib_path=sa["lib_namespace_path"])
    ck(a["dont_write_bytecode"] and b["dont_write_bytecode"], "probe processes ran without writing bytecode")
    ev["bare_build_note"] = ("A fixture built with a bare contract.build outside reproducible_execution checkpoints "
                             "the ambient global torch CPU RNG (GANTrainer._state_dict 'cpu_rng' = "
                             "torch.get_rng_state(), particlegan/training.py:1703); torch 2.15 seeds the default "
                             "generator per process (torch.initial_seed() differs per process), so that digest is "
                             "process-random. run_case / h1_host.exact_run build inside reproducible_execution, which "
                             "pins it.")
    ev["summary"] = {"initial_state_digest": a["fixture"]["initial_state_digest"],
                     "recipe_dict_sha256": a["fixture"]["recipe_dict_sha256"],
                     "score_table_digest": a["score"]["score_table_digest"],
                     "default_recipe": sa["default_recipe"],
                     "api_contract_discover_digest": sa["api_contract_discover_digest"],
                     "api_vectors_list_cases_digest": sa["api_vectors_list_cases_digest"],
                     "vector_fixture_attrs_digest": sa["vector_fixture_attrs_digest"],
                     "lib_namespace_path": sa["lib_namespace_path"],
                     "module_attrs_added_by_v3_import": {g: d["added"] for g, d in diff.items() if d["added"]}}


# ---------------------------------------------------------------- control 7: runner parity
@control(7, "runner parity")
def control_runner_parity(ev, ck):
    """SPEC-A 4.3: the run_h1 loop (h1_host.exact_run) applied to the master ring8 fixture for a 100-update prefix
    yields the same observation steps and per-check host metrics as run_case(steps=100)."""
    need_media()
    import h1_host
    from benchmarks.toy_audit import api_contract as contract
    from benchmarks.toy_audit import api_run
    base = fresh("c7-runner-parity-unified_v20-p100")
    case = contract.discover()[RING8]
    log_path = V3 / "logs" / "controls__c7-runner-parity.log"
    log_path.write_text("")
    master = api_run.run_case(case, base / "master", device="cpu", recipe_name="unified_v20", steps=100, seed=0)
    ours = h1_host.exact_run(
        case, base / "v3",
        build=lambda: contract.build(case, device="cpu", seed=0, recipe_name="unified_v20", max_steps=100),
        steps=100, seed=0, device="cpu", log=h1_host.JsonlLog(log_path))
    ck(master["status"] == ours["status"] == "COMPLETE", "both runners complete the 100-update prefix",
       master=master["status"], v3=ours["status"])
    ck(master["protocol"] == ours["protocol"], "identical protocol block (evaluation/metric/media steps)")
    steps_m = [o["step"] for o in master["observations"]]
    ck(steps_m == [o["step"] for o in ours["observations"]], "identical observation steps", steps=steps_m)
    ck([o["metrics"] for o in master["observations"]] == [o["metrics"] for o in ours["observations"]],
       "identical per-check host metrics (exact equality)", checks=len(steps_m))
    ck([(o["passed"], o["failed_bounds"]) for o in master["observations"]]
       == [(o["passed"], o["failed_bounds"]) for o in ours["observations"]],
       "identical per-check host outcomes (equality only; values not stored)")
    for key in ("initial_state_sha256", "initial_models", "batch_sequence_sha256"):
        ck(master["reproducibility"][key] == ours["reproducibility"][key], f"identical reproducibility.{key}")
    same = [k for k in ("recipe", "metric_passed", "sustained_metric_passed", "default_protocol_complete",
                        "failed_bounds", "completed_updates", "gif_frames", "source_unchanged")
            if master[k] == ours[k]]
    ck(len(same) == 8, "identical receipt fields (recipe, metric/sustained flags, protocol completeness, failed "
       "bounds, completed updates, gif frames, source_unchanged)", equal_fields=same)
    same_keys, diffs, n = npz_equal(base / "master" / "observations.npz", base / "v3" / "observations.npz")
    ck(same_keys and not diffs, "identical observations.npz arrays", arrays=n, differing=diffs[:5])
    fm, fv = final_state_digest(base / "master" / "final-state.pt"), final_state_digest(base / "v3" / "final-state.pt")
    ck(fm == fv, "identical final state_digest", master=fm, v3=fv)
    lines = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    ck(sum("step" in line for line in lines) == len(ours["observations"]) and lines and lines[-1].get("event") == "end",
       "v3 loop log is JSON lines with one event per check and an end event", lines=len(lines))
    ev["summary"] = {"observation_steps": steps_m, "final_state_digest": fm,
                     "batch_sequence_sha256": master["reproducibility"]["batch_sequence_sha256"],
                     "initial_state_sha256": master["reproducibility"]["initial_state_sha256"],
                     "default_protocol_complete": master["default_protocol_complete"], "out": str(base)}


# ---------------------------------------------------------------- control 8: evaluator parity
@control(8, "evaluator parity")
def control_evaluator_parity(ev, ck):
    """SPEC-A 2.1: equal weights, no duplicate rows, every mode >= 32 rows -> ring8_exact_metrics equals master
    definition_quality.ring_metrics on the same SYNTHETIC random points to 1e-12 (except sample_count/passed)."""
    import numpy as np
    import exact_eval as E
    from benchmarks.toy_audit.definition_quality import ring_metrics
    rng = np.random.default_rng(88)
    ev["sets"] = []

    def compare(a, b):
        eig_a, eig_b = np.asarray(a["covariance_eigenvalues"], float), np.asarray(b["covariance_eigenvalues"], float)
        return {"hq": abs(a["hq"] - b["hq"]), "mass_tv": abs(a["mass_tv"] - b["mass_tv"]),
                "max_radial_ks": abs(a["max_radial_ks"] - b["max_radial_ks"]),
                "covariance_eigenvalues": float(np.abs(eig_a - eig_b).max()),
                "modes_equal": int(a["modes"]) == int(b["modes"])}

    for label, shift, f32, n, scale in (("shift(0,0) float64", (0.0, 0.0), False, 4096, 1.1),
                                        ("shift(1,0) float64", (1.0, 0.0), False, 4096, 1.1),
                                        ("shift(0,0) float32-rounded", (0.0, 0.0), True, 4096, 1.0),
                                        ("shift(0,0) wide (low hq)", (0.0, 0.0), False, 2048, 2.5)):
        centers = E.ring8_centers(shift=shift)
        ids = rng.permutation(np.repeat(np.arange(8), n // 8))
        X = centers[ids] + rng.normal(scale=.07 * scale, size=(n, 2))
        if f32:
            X = X.astype(np.float32).astype(np.float64)
        master = ring_metrics(X, shift=shift)
        ours = E.ring8_exact_metrics(X, shift=shift, rows=None)
        assigned = np.bincount(np.argmin(((X[:, None, :] - centers[None]) ** 2).sum(-1), axis=1), minlength=8)
        conditions = {"distinct_rows": int(len(np.unique(X, axis=0))) == n, "min_rows_per_mode": int(assigned.min())}
        diff = compare(ours, master)
        worst = max(diff["hq"], diff["mass_tv"], diff["max_radial_ks"], diff["covariance_eigenvalues"])
        ev["sets"].append({"set": label, "n": n, "shift": shift, **conditions, "max_abs_diff": worst,
                           "per_metric_abs_diff": diff})
        ck(conditions["distinct_rows"] and conditions["min_rows_per_mode"] >= 32,
           f"{label}: parity preconditions (equal weights, no duplicate rows, >= 32 rows per mode)", **conditions)
        ck(diff["modes_equal"] and worst <= 1e-12, f"{label}: ring8_exact_metrics == master ring_metrics to 1e-12",
           max_abs_diff=worst)
        if label.startswith("shift(0,0) float64"):
            X2 = X.copy()
            X2[0] += .05
            moved = compare(E.ring8_exact_metrics(X2, shift=shift, rows=None), master)
            worst2 = max(moved["hq"], moved["mass_tv"], moved["max_radial_ks"], moved["covariance_eigenvalues"])
            ck(worst2 > 1e-12, "negative control: moving one point by .05 breaks parity (comparison is sensitive)",
               max_abs_diff=worst2)


def _damage_tap_class(mode, k):
    """Test-only ExactTap SUBCLASS for control 9 (master classes untouched; the fixture INSTANCE is wrapped, or, for
    raise_observe, swapped to a v3-defined VectorFixture subclass). mode: 'nan' (G output-layer weights := NaN after
    update k), 'raise_step' (plain RuntimeError after update k, in this harness wrapper), 'raise_observe' (plain
    RuntimeError inside the host's observe at update k, the served table finite), 'raise_in_step' (plain
    RuntimeError inside the host's step entering update k+1, the served table finite; fixer B-0)."""
    import types
    import torch
    from benchmarks.toy_audit.api_vectors import VectorFixture
    from lib import tap as tapmod

    class FaultObserve(VectorFixture):
        def observe(self, n=1024, seed=713):
            if self.completed_steps == k:
                raise RuntimeError(f"B-0 control 9: deliberate infrastructure fault in observe at update {k}")
            return super().observe(n=n, seed=seed)

    class FaultStep(VectorFixture):
        def step(self):
            if self.completed_steps == k:
                raise RuntimeError(f"B-0 control 9: deliberate infrastructure fault inside step entering update {k + 1}")
            return super().step()

    class DamageTap(tapmod.ExactTap):
        def attach(self, fixture):
            if mode in ("raise_observe", "raise_in_step"):
                if type(fixture) is not VectorFixture:
                    raise TypeError(f"unexpected fixture {type(fixture)}")
                fixture.__class__ = FaultObserve if mode == "raise_observe" else FaultStep
            fixture = super().attach(fixture)
            if mode in ("nan", "raise_step"):
                tapped = fixture.step

                def step(self_fixture):
                    out = tapped()
                    if self_fixture.completed_steps == k:
                        if mode == "nan":
                            layer = [m for m in self_fixture.trainer.G.modules() if isinstance(m, torch.nn.Linear)][-1]
                            with torch.no_grad():
                                layer.weight.fill_(float("nan"))
                        else:
                            raise RuntimeError(f"B-0 control 9: deliberate infrastructure fault after update {k}")
                    return out
                fixture.step = types.MethodType(step, fixture)
            return fixture

    DamageTap.__name__ = DamageTap.__qualname__ = f"DamageTap_{mode}_k{k}"
    return DamageTap


def _forge_full_protocol_diverged(src, name, step, default=1200):
    """Copy the real DIVERGED prefix cell and forge it to the full declared protocol (``default`` updates, 24
    post-update checks ending at ``default`` whose first ones are the prefix's real checks <= step, the rest evenly
    spaced), re-binding the receipt sha."""
    from lib import common
    out = fresh(name)
    shutil.copytree(src, out, dirs_exist_ok=True)
    receipt = read_json(out / "host" / "receipt.json")
    before = [s for s in receipt["protocol"]["evaluation_steps"] if 0 < s <= step]
    rest = common.CHECKS - len(before)
    post = before + [int(round(default * (i + 1) / rest)) for i in range(rest)]
    steps = [0] + post
    receipt["protocol"].update(updates=default, default_updates=default, evaluation_steps=steps,
                               metric_evaluation_steps=steps)
    rs = common.write_json(out / "host" / "receipt.json", receipt)
    cell = read_json(out / "cell.json")
    cell.update(prefix=False, steps=default)
    cell["host"].update(receipt_sha256=rs)
    common.write_json(out / "cell.json", cell)
    return out, cell["recipe_requested"], len(post)


@control(9, "diverged outcome (deliberate damage)")
def control_diverged(ev, ck):
    """Amendment B-0: a deterministic run stopped by its own non-finite served output is DIVERGED (a numerical FAIL),
    an infrastructure error stays ERROR, and score_cells re-verifies the recorded evidence."""
    need_media()
    import numpy as np
    import exact_eval
    import rank_v3
    import run_exact_vector as rev
    import score_cells
    import served_pins
    from lib import common
    from benchmarks.toy_audit import api_contract as contract
    steps, k = 30, 12
    checks_30 = contract.evaluation_steps(steps, 9)
    metric_30 = contract.evaluation_steps(steps, 25)
    evaluation = sorted(set(checks_30) | set(metric_30))
    ck(k in evaluation and (k - 1) not in evaluation, f"update {k} is a protocol check of the {steps}-update prefix "
       f"and {k - 1} is not", evaluation_steps=evaluation)
    runs = {}
    for mode, at in (("nan", k), ("raise_step", k), ("raise_observe", k), ("nan", k - 1), ("raise_in_step", k)):
        name = f"c9-{mode}-k{at}-unified_v20-p{steps}"
        out = fresh(name)
        argv = ["--identity", common.ID_R8A, "--recipe", "unified_v20", "--out", str(out), "--steps", str(steps),
                "--log", f"controls__{name}"]
        cell = rev.run(argv, tap_class=_damage_tap_class(mode, at))
        doc = read_json(out / "exact-tap.json")
        receipt = read_json(out / "host" / "receipt.json")
        runs[(mode, at)] = (out, cell, doc, receipt)
        ev.setdefault("runs", {})[name] = {
            "runner_argv": argv, "tap_class": f"controls.run_controls.DamageTap_{mode}_k{at}(ExactTap)",
            "cell_status": cell["status"], "cell_reason": cell["reason"],
            "completed_updates": cell["completed_updates"], "observation_steps": cell["observation_steps"],
            "tap_status": doc["status"], "tap_checks": [c["step"] for c in doc["checks"]],
            "tap_diverged_step": doc.get("diverged_step"), "host_refusal": doc.get("host_refusal"),
            "step_stop": doc.get("step_stop"),
            "receipt_status": receipt["status"], "receipt_head": (receipt.get("failed_bounds") or [None])[0]}

    # (a) NaN damage after the check-step update k -> DIVERGED at k, recorded evidence intact
    out, cell, doc, receipt = runs[("nan", k)]
    head = receipt["failed_bounds"][0]
    before = [s for s in evaluation if s < k]
    ck(cell["status"] == "DIVERGED", f"NaN after update {k}: cell DIVERGED", status=cell["status"],
       reason=cell["reason"])
    ck(cell["reason"] == f"non-finite served table at update {k} (exact validity FAIL); host refused non-finite "
       f"points: {head}", "DIVERGED reason names the update and master's refusal verbatim", reason=cell["reason"])
    ck(receipt["status"] == "ERROR" and receipt["completed_updates"] == k
       and score_cells.MASTER_NONFINITE_REFUSAL in head,
       "master run_case receipt: ERROR at update k with score_case's non-finite refusal (api_vectors.py:817)",
       head=head)
    last = doc["checks"][-1]
    ck(cell["observation_steps"] == before and [c["step"] for c in doc["checks"]] == before + [k],
       "tap checks == receipt observations + [k] (the first check after the damage)",
       checks=[c["step"] for c in doc["checks"]])
    ck(last["nonfinite"] is True and last["stopped_by"] == "host" and served_pins.tap_pin_failures(last["pins"], 256)
       == [] and last["membership_max_ratio"] is None
       and last["membership_reason"] == served_pins.NONFINITE_MEMBERSHIP_REASON,
       "the non-finite check: pins verified, membership null ('not computed: non-finite'), stopped by the host")
    with np.load(out / "exact-tables.npz") as tables:
        table = tables[last["table_key"]]
        finite_before = all(np.isfinite(tables[c["table_key"]]).all() for c in doc["checks"][:-1])
    ck(not np.isfinite(table).all() and common.table_sha256(table) == last["table_sha256"] and finite_before,
       "exact-tables.npz holds the non-finite table at k under its recorded sha; every earlier table is finite",
       nonfinite_entries=int((~np.isfinite(table)).sum()))
    ck(doc["status"] == "CLOSED" and doc["diverged_step"] == k and doc["error"] is None and doc["blocked_reason"] is None
       and served_pins.tap_document_failures(doc, 256, diverged=True) == []
       and served_pins.tap_document_failures(doc, 256) != [],
       "tap document verifies under the DIVERGED exemption only")
    ck((cell.get("diverged") or {}).get("step") == k and cell["prefix"] is True, "cell records diverged.step")

    # (b)/(c) plain RuntimeError at the same point stays ERROR
    for mode in ("raise_step", "raise_observe"):
        _, c2, d2, r2 = runs[(mode, k)]
        ck(c2["status"] == "ERROR" and "deliberate infrastructure fault" in (c2["reason"] or ""),
           f"{mode}: plain RuntimeError at update {k} stays ERROR", status=c2["status"], reason=c2["reason"])
        ck(d2.get("diverged_step") is None and not any(c.get("nonfinite") for c in d2["checks"]),
           f"{mode}: no non-finite check recorded")
    ck((runs[("raise_observe", k)][2].get("host_refusal") or {}).get("served_table_finite") is True
       and runs[("raise_observe", k)][1]["completed_updates"] == k,
       "raise_observe: the host refusal with a finite served table is only noted (ERROR at k)")

    # (d) fixer (B-0): damage after a non-check update; the recipe's own guard raises inside the next update ->
    #     in-update stop: the tap's post-failure read is non-finite with verified pins -> DIVERGED at k-1
    out_d, c3, d3, r3 = runs[("nan", k - 1)]
    head_d = r3["failed_bounds"][0]
    last_d = d3["checks"][-1]
    before_d = [s for s in evaluation if s <= k - 1]
    ck(c3["status"] == "DIVERGED" and c3["completed_updates"] == k - 1 and d3.get("diverged_step") == k - 1,
       f"NaN after non-check update {k - 1}: unified_v20's guard raises inside update {k} -> DIVERGED at {k - 1} "
       "(in-update stop)", status=c3["status"], reason=c3["reason"])
    ck("nonfinite direction_blend protected gradient" in head_d and r3["status"] == "ERROR"
       and head_d == served_pins.RECEIPT_ERROR_PREFIX + (last_d.get("host_error") or "")
       and c3["reason"] == f"non-finite served table at update {k - 1} (exact validity FAIL); the run stopped inside "
                          f"update {k}: {head_d}",
       "in-update stop: the receipt head is exactly the recorded step() exception (the recipe's own guard)",
       head=head_d)
    ck(last_d["stopped_by"] == "step" and last_d["table_key"] == f"stop{k - 1}" and last_d["protocol_check"] is False
       and last_d["stopped_in_update"] == k and served_pins.nonfinite_check_failures(served_pins.TAP_SCHEMA, last_d,
                                                                                     256) == []
       and [c["step"] for c in d3["checks"]] == before_d + [k - 1] and c3["observation_steps"] == before_d,
       "in-update stop record: pins verified, membership null, key stop{S}, every check <= S recorded before it",
       checks=[c["step"] for c in d3["checks"]])
    with np.load(out_d / "exact-tables.npz") as tables:
        stop_table = tables[last_d["table_key"]]
    ck(not np.isfinite(stop_table).all() and common.table_sha256(stop_table) == last_d["table_sha256"]
       and served_pins.tap_document_failures(d3, 256, diverged=True) == [],
       "the post-failure table is stored non-finite under its sha; the document verifies under the exemption",
       nonfinite_entries=int((~np.isfinite(stop_table)).sum()))
    # (e) fixer (B-0): a plain RuntimeError inside the host's step (finite served table) stays ERROR (noted only)
    _, c4, d4, r4 = runs[("raise_in_step", k)]
    ck(c4["status"] == "ERROR" and "deliberate infrastructure fault inside step" in (c4["reason"] or "")
       and d4.get("diverged_step") is None and (d4.get("step_stop") or {}).get("served_table_finite") is True
       and not any(c.get("nonfinite") for c in d4["checks"]),
       "raise_in_step: a finite post-failure read is only noted (step_stop); the cell stays ERROR",
       status=c4["status"], step_stop=d4.get("step_stop"))

    # score_cells: the prefix is never scored; a forged full-protocol copy re-verifies; tampering is INVALID
    calls = []

    def scorer(identity, tbl, sha):
        calls.append(identity)
        return exact_eval.score_table(identity, tbl, sha)

    entry = {"card": _synthetic_admitted_atoms_card(), "path": "(synthetic control card)", "sha256": None}
    rec = score_cells.score_cell(common.ID_R8A, "unified_v20", out, entry, scorer)
    ck(rec["status"] == "INCOMPLETE" and "prefix" in rec["reason"] and "verdict" not in rec and not calls,
       "score_cells: the real DIVERGED prefix is INCOMPLETE (never scored)", status=rec["status"])
    forged, recipe, nposts = _forge_full_protocol_diverged(out, "c9-forged-full-protocol", k)
    rec = score_cells.score_cell(common.ID_R8A, recipe, forged, entry, scorer)
    ev["forged_record"] = {k2: v for k2, v in rec.items() if k2 != "cohort"}
    ck(nposts == common.CHECKS and rec["status"] == "DIVERGED" and rec["verdict"] == "FAIL"
       and rec["fail_kind"] == "diverged_nonfinite" and rec["diverged_step"] == k
       and not ({"v1", "U", "binding_gate", "checks"} & set(rec)),
       "score_cells: forged full-protocol copy re-verifies as DIVERGED/FAIL with no v1/U", status=rec["status"],
       reason=rec.get("reason"))
    ck(rec.get("validity", {}).get("valid") is False
       and any("non-finite" in str(x) for x in rec.get("validity", {}).get("invalid_reasons") or []) and calls,
       "the recorded table re-scored through exact_eval.score_table is invalid for a non-finite reason",
       validity=rec.get("validity"))
    comp = rank_v3.competent(rec, {"status": "COMPLETE", "verdict": "PASS"})
    ck(comp == (False, f"DIVERGED (non-finite served output) on {common.ID_R8A} at update {k}"),
       "rank_v3.competent: determined False on the DIVERGED gating cell", competent=comp)
    tampered = fresh("c9-forged-tampered-table")
    shutil.copytree(forged, tampered, dirs_exist_ok=True)
    tdoc = read_json(tampered / "exact-tap.json")
    with np.load(tampered / "exact-tables.npz") as z:
        tabs = {name: z[name] for name in z.files}
    tabs[f"step{k}"] = tabs[f"step{before[-1]}"].copy()             # a finite table under the diverged key
    np.savez(tampered / "exact-tables.npz", **tabs)
    tdoc["checks"][-1]["table_sha256"] = common.table_sha256(tabs[f"step{k}"])
    common.write_json(tampered / "exact-tap.json", tdoc)
    tcell = read_json(tampered / "cell.json")
    tcell["tap"].update(exact_tap_json_sha256=common.sha256_file(tampered / "exact-tap.json"),
                        exact_tables_npz_sha256=common.sha256_file(tampered / "exact-tables.npz"))
    common.write_json(tampered / "cell.json", tcell)
    trec = score_cells.score_cell(common.ID_R8A, recipe, tampered, entry, scorer)
    ck(trec["status"] == "INVALID" and "verdict" not in trec, "tampered copy (finite table at k, every sha re-bound) "
       "is INVALID", status=trec["status"], reason=trec.get("reason"))

    # score_cells on the in-update stop (d): forged full protocol -> DIVERGED/FAIL stop_kind in_update; tampering
    forged_d, recipe_d, nposts_d = _forge_full_protocol_diverged(out_d, "c9-forged-full-protocol-in-update", k - 1)
    rec_d = score_cells.score_cell(common.ID_R8A, recipe_d, forged_d, entry, scorer)
    ev["forged_in_update_record"] = {k2: v for k2, v in rec_d.items() if k2 != "cohort"}
    ck(nposts_d == common.CHECKS and rec_d["status"] == "DIVERGED" and rec_d["verdict"] == "FAIL"
       and rec_d.get("stop_kind") == "in_update" and rec_d.get("stopped_in_update") == k
       and rec_d["diverged_step"] == k - 1 and not ({"v1", "U", "binding_gate", "checks"} & set(rec_d))
       and rec_d.get("validity", {}).get("valid") is False,
       "score_cells: forged full-protocol in-update copy re-verifies as DIVERGED/FAIL (stop_kind in_update)",
       status=rec_d["status"], reason=rec_d.get("reason"))
    ck(rank_v3.competent(rec_d, {"status": "COMPLETE", "verdict": "PASS"})
       == (False, f"DIVERGED (non-finite served output) on {common.ID_R8A} at update {k - 1}"),
       "rank_v3.competent: determined False on the in-update DIVERGED gating cell")
    for label, edit in (
            ("receipt head re-bound to another exception",
             lambda d: _rebind_receipt(d, lambda r: r.update(failed_bounds=[
                 served_pins.RECEIPT_ERROR_PREFIX + "RuntimeError: unrelated"]))),
            ("stop record marked a protocol check",
             lambda d: _rebind_tap(d, lambda doc: doc["checks"][-1].update(protocol_check=True)))):
        bad = fresh("c9-forged-in-update-tampered")
        shutil.copytree(forged_d, bad, dirs_exist_ok=True)
        edit(bad)
        brec = score_cells.score_cell(common.ID_R8A, recipe_d, bad, entry, scorer)
        ck(brec["status"] == "INVALID" and "verdict" not in brec, f"in-update copy, {label}: INVALID",
           status=brec["status"], reason=brec.get("reason"))


def _rebind_receipt(d, mutate):
    from lib import common
    receipt = read_json(d / "host" / "receipt.json")
    mutate(receipt)
    sha = common.write_json(d / "host" / "receipt.json", receipt)
    cell = read_json(d / "cell.json")
    cell["host"]["receipt_sha256"] = sha
    common.write_json(d / "cell.json", cell)


def _rebind_tap(d, mutate):
    from lib import common
    doc = read_json(d / "exact-tap.json")
    mutate(doc)
    common.write_json(d / "exact-tap.json", doc)
    cell = read_json(d / "cell.json")
    cell["tap"]["exact_tap_json_sha256"] = common.sha256_file(d / "exact-tap.json")
    common.write_json(d / "cell.json", cell)


def _permissive_acquire_card_file():
    """A SYNTHETIC admitted api-ring8-acquire-exact card (gap_v3 layout; not the declared card) whose thresholds every
    finite table passes: lets the forced hold prerequisite PASS so damage after it can be tested."""
    from lib import common
    lattice = {"kind": "multiples", "step": 1 / 256}
    gate = lambda m, op, cls, bad: {"metric": m, "op": op, "class": cls, "badness": bad, "eps_g": None,  # noqa: E731
                                    "lattice": lattice if cls == "mass" else None, "catches": ["synthetic"]}
    gates = [gate("hq", ">=", "mass", "1-x"), gate("mass_tv", "<=", "mass", "x"),
             gate("min_cov_eigen", ">=", "scale", "x"), gate("max_cov_eigen", "<=", "scale", "x"),
             gate("max_radial_ks", "<=", "scale", "x")]
    taus = {"hq": 1.0, "mass_tv": 1.0, "min_cov_eigen": -1.0, "max_cov_eigen": 1e300, "max_radial_ks": 1.0}
    zero = {"hq": 0.0, "mass_tv": 0.0, "min_cov_eigen": 1.0, "max_cov_eigen": 1.0, "max_radial_ks": .01}
    card = {"id": common.ID_R8A, "cohort": "atoms", "rows": 256, "dim": 2, "synthetic_control_card": True,
            "gates": gates, "structural": [], "validity": ["rows==256", "sum_w==1", "finite"],
            "defects": {"synthetic": {"constructor": "synthetic", "params": {}}}, "witness": {},
            "thresholds": {"gates": {f"{g['metric']}{g['op']}": {"tau": taus[g["metric"]], "zero": zero[g["metric"]]}
                                     for g in gates}, "admitted": True}}
    path = fresh("c10-cards") / "permissive-acquire-card.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(card))
    return path


@control(10, "hold diverged around the prerequisite (deliberate damage)")
def control_hold_diverged(ev, ck):
    """Fixer (B-0) review finding: the hold identity's DIVERGED path through REAL master run_case, the tap's in-step
    routing, HoldPrerequisite.handle and hold-prerequisite.json. Divergence before, after and at the (test-only forced)
    prerequisite must all be DIVERGED, never ERROR."""
    need_media()
    import numpy as np
    import exact_eval
    import run_exact_vector as rev
    import score_cells
    import served_pins
    from lib import common
    from benchmarks.toy_audit import api_contract as contract
    steps, k = 30, 12
    hold = contract.discover()["api-ring8-hold"]
    evaluation = sorted(set(contract.evaluation_steps(steps, 9)) | set(contract.evaluation_steps(steps, 25)))
    ck(k in evaluation and (k - 1) not in evaluation and hold["default_steps"] == 2400,
       f"update {k} is a check of the {steps}-update hold prefix, {k - 1} is not; hold default budget 2400",
       evaluation_steps=evaluation)
    card = _permissive_acquire_card_file()
    runs = {}
    for label, force, mode, at in (("before", 20, "nan", k), ("after", 6, "nan", k), ("at", k - 1, "nan", k - 1)):
        name = f"c10-hold-{label}-force{force}-{mode}-k{at}-unified_v20-p{steps}"
        out = fresh(name)
        argv = ["--identity", common.ID_R8H, "--recipe", "unified_v20", "--out", str(out), "--steps", str(steps),
                "--card", str(card), "--test-force-prereq-step", str(force), "--log", f"controls__{name}"]
        cell = rev.run(argv, tap_class=_damage_tap_class(mode, at))
        doc = read_json(out / "exact-tap.json")
        receipt = read_json(out / "host" / "receipt.json")
        prereq = read_json(out / "hold-prerequisite.json") if (out / "hold-prerequisite.json").exists() else None
        runs[label] = (out, cell, doc, receipt, prereq, force, at)
        ev.setdefault("runs", {})[name] = {
            "runner_argv": argv, "tap_class": f"controls.run_controls.DamageTap_{mode}_k{at}(ExactTap)",
            "cell_status": cell["status"], "cell_reason": cell["reason"],
            "completed_updates": cell["completed_updates"], "observation_steps": cell["observation_steps"],
            "tap_checks": [c["step"] for c in doc["checks"]], "tap_diverged_step": doc.get("diverged_step"),
            "last_stopped_by": doc["checks"][-1].get("stopped_by") if doc["checks"] else None,
            "hold_prerequisite": None if prereq is None else {k2: prereq.get(k2) for k2 in ("step", "passed", "error")},
            "receipt_status": receipt["status"], "receipt_head": (receipt.get("failed_bounds") or [None])[0]}

    for label, (out, cell, doc, receipt, prereq, force, at) in runs.items():
        last = doc["checks"][-1]
        ck(cell["status"] == "DIVERGED" and cell["status"] != "ERROR" and doc.get("diverged_step") == at
           and cell["completed_updates"] == at and served_pins.tap_document_failures(doc, 256, diverged=True) == [],
           f"hold, divergence {label} the forced prerequisite (update {force}): DIVERGED at {at}",
           status=cell["status"], reason=cell["reason"])
        with np.load(out / "exact-tables.npz") as tables:
            table = tables[last["table_key"]]
        ck(not np.isfinite(table).all() and common.table_sha256(table) == last["table_sha256"]
           and served_pins.tap_pin_failures(last["pins"], 256) == [],
           f"hold {label}: the non-finite served table is recorded under its sha with verified pins")
    _, cb, db, rb, pb, fb, _ = runs["before"]
    ck(pb is None and cb["hold_prerequisite"] is None and db["checks"][-1]["stopped_by"] == "host"
       and cb["reason"].startswith(f"non-finite served table at update {k} (exact validity FAIL); host refused"),
       "before: the check at k refused by master stops the run before the prerequisite is ever due")
    _, ca, da, ra, pa, fa, _ = runs["after"]
    ck(pa is not None and pa.get("passed") is True and pa.get("step") == fa and pa.get("state_unchanged") is True
       and (ca["hold_prerequisite"] or {}).get("passed") is True and da["checks"][-1]["stopped_by"] == "host",
       "after: the forced prerequisite PASSED at its update (hold-prerequisite.json) and the later check at k "
       "diverged", prerequisite=None if pa is None else {k2: pa.get(k2) for k2 in ("step", "passed")})
    _, ct, dt, rt, pt, ft, at_t = runs["at"]
    head_t = rt["failed_bounds"][0]
    last_t = dt["checks"][-1]
    ck(pt is not None and pt.get("step") == ft and score_cells.MASTER_NONFINITE_REFUSAL in (pt.get("error") or "")
       and ct["hold_prerequisite"] is None,
       "at: the prerequisite's in-step observe (tap in-step routing -> HoldPrerequisite.handle) hit master's "
       "non-finite refusal; hold-prerequisite.json records the error", prerequisite_error=(pt or {}).get("error"))
    ck(last_t["stopped_by"] == "step" and last_t["table_key"] == f"stop{at_t}" and last_t["stopped_in_update"] == at_t + 1
       and head_t == served_pins.RECEIPT_ERROR_PREFIX + last_t["host_error"]
       and score_cells.MASTER_NONFINITE_REFUSAL in head_t
       and ct["reason"] == (f"non-finite served table at update {at_t} (exact validity FAIL); the run stopped inside "
                            f"update {at_t + 1}: {head_t}"),
       "at: the tap's step-region read after the prerequisite's refusal records the in-update stop (DIVERGED)",
       reason=ct["reason"])

    # score_cells: the hold prefixes are INCOMPLETE; forged full-protocol (2400-update) hold copies re-verify
    entry = {"card": _synthetic_admitted_atoms_card(), "path": "(synthetic control card)", "sha256": None}
    calls = []

    def scorer(identity, tbl, sha):
        calls.append(identity)
        return exact_eval.score_table(identity, tbl, sha)

    acquire_sha = common.sha256_file(card)
    out_a = runs["after"][0]
    rec = score_cells.score_cell(common.ID_R8H, "unified_v20", out_a, entry, scorer, acquire_card_sha256=acquire_sha)
    ck(rec["status"] == "INCOMPLETE" and "verdict" not in rec and not calls,
       "score_cells: a real DIVERGED hold prefix is INCOMPLETE (never scored)", status=rec["status"])
    for label in ("after", "at"):
        src, _, _, _, _, _, at = runs[label]
        forged, recipe, nposts = _forge_full_protocol_diverged(src, f"c10-forged-hold-{label}", at, default=2400)
        rec = score_cells.score_cell(common.ID_R8H, recipe, forged, entry, scorer, acquire_card_sha256=acquire_sha)
        ev.setdefault("forged_records", {})[label] = {k2: v for k2, v in rec.items() if k2 != "cohort"}
        want = "in_update" if label == "at" else "protocol_check"
        ck(nposts == common.CHECKS and rec["status"] == "DIVERGED" and rec["verdict"] == "FAIL"
           and rec.get("stop_kind") == want and rec["diverged_step"] == at
           and rec.get("validity", {}).get("valid") is False,
           f"score_cells: forged full-protocol hold copy ({label}) re-verifies DIVERGED/FAIL ({want})",
           status=rec["status"], reason=rec.get("reason"))
        wrong = score_cells.score_cell(common.ID_R8H, recipe, forged, entry, scorer, acquire_card_sha256="0" * 64)
        ck(wrong["status"] == "INVALID", f"forged hold copy ({label}) with another acquire card is INVALID")


# ---------------------------------------------------------------- test suite + hygiene
def run_tests():
    """Every tests/test_*.py in a fresh process (prescribed pytest flags); counts only, raw output not stored."""
    results = {}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(MASTER))
    for path in sorted((V3 / "tests").glob("test_*.py")):
        rel = str(path.relative_to(V3))
        cmd = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "-rs", rel]
        started = time.time()
        try:
            proc = subprocess.run(cmd, cwd=str(V3), env=env, capture_output=True, text=True, timeout=230)
            text, code = proc.stdout + proc.stderr, proc.returncode
        except subprocess.TimeoutExpired:
            text, code = "TIMEOUT", None
        summary = next((line.strip("= ") for line in reversed(text.splitlines())
                        if re.search(r"\d+ (passed|failed|skipped|error)", line)), text.splitlines()[-1:] or "")
        counts = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|skipped|errors?|xfailed|xpassed)", summary)}
        failures = [line for line in text.splitlines() if line.startswith(("FAILED", "ERROR"))][:20]
        results[path.name] = {"exit_code": code, "summary": summary, "counts": counts, "failures": failures,
                              "seconds": round(time.time() - started, 1)}
        log("pytest", file=path.name, exit_code=code, summary=summary)
    total = {}
    for r in results.values():
        for k, v in r["counts"].items():
            total[k] = total.get(k, 0) + v
    return {"command": f"cd {V3} && {ENV_CMD} python -m pytest -p no:cacheprovider -q tests/<file>",
            "per_file": results, "total": total,
            "all_exit_zero": all(r["exit_code"] == 0 for r in results.values())}


def master_snapshot():
    snap = {}
    for root, dirs, files in os.walk(MASTER):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            path = os.path.join(root, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            snap[path] = (st.st_mtime_ns, st.st_size)
    return snap


SPEC_A = V3 / "SPEC-A.md"
MARKER = "NOT-EVIDENCE.txt"
MARKER_TEXT = ("NOT EVIDENCE. Step-A plumbing outputs (master ring8 prefixes of <= 100 updates, synthetic or forged "
               "control cells). They are never scored: score_cells lists runs/_stepA_* as ignored run directories and "
               "never ingests them (fixer finding R4-5). Host receipts here carry master sampled outcomes that are "
               "not this policy's result. Regenerable: delete freely.\n")


def write_markers():
    """Fixer finding R4-5: a NOT-EVIDENCE marker in every step-A plumbing root (rewritten on each run)."""
    for root in (OUT_ROOT, V3 / "runs" / "_stepA_prefix"):
        root.mkdir(parents=True, exist_ok=True)
        (root / MARKER).write_text(MARKER_TEXT)


def master_newer_than_spec_a():
    """Fixer finding R4-1: every master worktree file (excluding .git) whose mtime is newer than v3/SPEC-A.md, the
    equivalent of `find MASTER -newer SPEC-A.md -not -path '*/.git/*'`. Path -> (mtime_ns, size)."""
    ref = SPEC_A.stat().st_mtime_ns
    snap = master_snapshot()
    return {path: v for path, v in snap.items() if v[0] > ref}


def source_shas():
    out = {}
    for rel in ("controls/run_controls.py", "lib/common.py", "lib/exact_eval.py", "lib/line3_law.py", "lib/tables.py",
                "lib/tap.py", "lib/served_pins.py", "lib/gap_v3.py", "lib/rank_v3.py", "lib/score_cells.py",
                "lib/board_v3.py", "lib/h1_host.py", "run/run_exact_vector.py", "run/run_g1d_v3.py", "run/run_h1.py",
                "tests/conftest.py", "controls/capacity.py"):
        path = V3 / rel
        out[rel] = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", help="comma-separated control numbers (default: all 1-10); merged into controls-A.json")
    parser.add_argument("--tests", action="store_true", help="also run every tests/test_*.py in a fresh process")
    parser.add_argument("--probe", choices=("master_first", "v3_first"), help=argparse.SUPPRESS)
    parser.add_argument("--probe-out", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.probe:
        return probe(args.probe, Path(args.probe_out))
    common = setup()
    numbers = sorted(CONTROLS) if not args.only else [int(x) for x in args.only.split(",") if x.strip()]
    unknown = [n for n in numbers if n not in CONTROLS]
    if unknown:
        parser.error(f"unknown control(s) {unknown}; known: {sorted(CONTROLS)}")
    before = master_snapshot()
    newer_before = master_newer_than_spec_a()
    write_markers()
    started = time.time()
    log("controls_start", controls=numbers, tests=args.tests, out_root=str(OUT_ROOT))
    previous = read_json(JSON_OUT) if (args.only and JSON_OUT.exists()) else {}
    entries = {e["id"]: e for e in previous.get("controls", [])}
    for number in numbers:
        entries[number] = run_one(number)
        print(json.dumps({"control": number, "name": entries[number]["name"],
                          "status": entries[number]["status"]}), flush=True)
    tests = run_tests() if args.tests else previous.get("test_suite")
    after = master_snapshot()
    written = sorted(p for p, v in after.items() if before.get(p) != v)
    removed = sorted(p for p in before if p not in after)
    newer_after = master_newer_than_spec_a()
    newer_pre = sorted(p for p in newer_after if newer_before.get(p) == newer_after[p])
    newer_new = sorted(p for p in newer_after if newer_before.get(p) != newer_after[p])
    import numpy
    import torch
    doc = {
        "schema": SCHEMA, "spec": "v3/SPEC-A.md section 6 (semantic controls), step A",
        "binding": ["D7", "D4", "D2 (synthetic only)", "D3", "D1", "rulings 1-3"],
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "master_commit": common.MASTER_COMMIT, "master_worktree": str(MASTER),
        "environment": {"python": platform.python_version(), "torch": str(torch.__version__),
                        "numpy": numpy.__version__, "torch_threads": torch.get_num_threads(),
                        "media": {m: importlib.util.find_spec(m) is not None for m in ("matplotlib", "PIL")},
                        "dont_write_bytecode": sys.dont_write_bytecode},
        "sources_sha256": source_shas(), "outputs_root": str(OUT_ROOT), "log": str(LOG_PATH),
        "status_legend": "PASS = every sub-check held; FAIL = a sub-check did not hold (real result); "
                         "BLOCKED = not measurable here (reason in evidence.blocked)",
        "controls": [entries[k] for k in sorted(entries)],
        "summary": {s: sorted(k for k, e in entries.items() if e["status"] == s) for s in ("PASS", "FAIL", "BLOCKED")},
        "test_suite": tests,
        "hygiene": {"master_files_written_or_changed_during_this_run": written[:50],
                    "master_files_removed_during_this_run": removed[:50],
                    "master_files_newer_than_spec_a": {
                        "reference": f"{SPEC_A} mtime (find {MASTER} -newer SPEC-A.md, .git excluded)",
                        "count": len(newer_after), "pyc_count": sum(p.endswith(".pyc") for p in newer_after),
                        "pre_existing_before_this_run": [os.path.relpath(p, MASTER) for p in newer_pre][:50],
                        "appeared_or_changed_during_this_run": [os.path.relpath(p, MASTER) for p in newer_new][:50],
                        "note": "pre-existing stray bytecode is reported, never deleted (the master worktree is "
                                "read-only for step A; removal is the owner's call)"},
                    "markers": [str(OUT_ROOT / MARKER), str(V3 / "runs" / "_stepA_prefix" / MARKER)],
                    "elapsed_seconds": round(time.time() - started, 1)},
    }
    common.write_json(JSON_OUT, _safe(doc))
    log("controls_done", summary=doc["summary"], master_writes=len(written), json=str(JSON_OUT),
        master_newer_than_spec_a=len(newer_after), master_newer_during_run=len(newer_new))
    print(json.dumps({"controls_json": str(JSON_OUT), "summary": doc["summary"], "master_writes": len(written)}),
          flush=True)
    return 0 if not doc["summary"]["FAIL"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

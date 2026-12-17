"""Placement-r3 dev harness: shared paths, prereg/checkout/ledger refusals, write guard and read barrier, recipe
overrides, read-only telemetry and the private-child launcher. Adapted from placement/v2/dev/run/devlib.py (copied,
then edited; the v2 files are never edited).

DIAGNOSTIC only: every r3 dev cell is on a selection task (ring8, g1d, proxy; pre-H1 = "selection task observed at the
v5 readout 2026-12-17") and is never a selection input. Every cell runs in a child process whose stdout/stderr go to
logs/private/<cell>.log. Nobody opens logs/private/* or *.events.log (the orchestrator is bound by the same barrier):
the proxy and pre-H1 hosts import H1 modules for execution only, so the children run with PYTHONWARNINGS=ignore and
quiet_warnings() (a warning never prints a source line) and tracebacklimit 0. Telemetry is read-only: no_grad, no RNG
draw, no result keys; it is verified per update (global RNG state and G state unchanged by the telemetry code).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

B = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline")
W = B.parents[1] / "work"
CK = W / "wt-placement-r3"
DEV = B / "placement" / "r3" / "dev"
RUN = DEV / "run"
SMOKE = DEV / "smoke"
V3, V4, V5 = B / "v3", B / "v4", B / "v5"
V2DEV = B / "placement" / "v2" / "dev"
DEV_PROTO = B / "placement" / "understand" / "dev-proto"
DEV_PROTO_CELL_REL = "../../understand/dev-proto/dev_cell.py"   # run by vec_child; pinned in PREREG.sha256
PROXY_CARD = V4 / "declarations" / "api-line1d-proxy-exact.json"
PROXY_CARD_SHA256 = "5535d6364131df8754cf3c0343bc17ce641df234892b251b787e32740df8f6f9"
PREH1_CARD = V5 / "preh1" / "api-line1d-preh1-exact.json"
PREH1_CARD_SHA256 = "7702dc2eaa9457ac24a9cf55b5b14aa83d43fe505d2f76834bd347f654e94e5a"
V5_LEDGER = V5 / "logs" / "preh1-observations.jsonl"          # read only: must keep 4 lines and this sha256
V5_LEDGER_LINES = 4
V5_LEDGER_SHA256 = "d577198214e38bb15a1b0f94808db67b27927e34496568fd4ab586ec4e67600b"
DEV_LEDGER_NAME = "preh1-dev-observations.jsonl"               # <root>/logs/<this>: the r3 dev pre-H1 ledger
TASK_IDS = {"ring8": "api-ring8-acquire-exact", "g1d": "api-gaussian1d-acquisition-v3", "proxy": "api-line1d-proxy-exact",
            "preh1": "api-line1d-preh1-exact"}
TOTAL = {"ring8": 1200, "g1d": 1000, "proxy": 1200, "preh1": 1200}
DENSE_FROM = {"ring8": 1050, "g1d": 875, "proxy": 1050, "preh1": 1050}   # per-update public log lines from here
KINDS = {"vec": ("ring8", "g1d"), "proxy": ("proxy",), "preh1": ("preh1",)}
CHILD = {"vec": "vec_child.py", "proxy": "proxy_child.py", "preh1": "preh1_child.py"}
STAGES = ("start", "guard", "checkout", "patch", "telemetry", "run", "write", "done")
EXIT_HARNESS, EXIT_GUARD = 2, 3                            # INVALID harness exit codes
EXIT_BLOCKED = 4                                           # recipe validation refused the arm's override
TIMEOUT_S = {"ring8": 3600, "g1d": 1800, "proxy": 1800, "preh1": 1800}
NON_FAIL = ("ERROR", "INVALID", "TIMEOUT", "BLOCKED", "INCOMPLETE")
RETRYABLE = ("ERROR", "TIMEOUT")          # no numerical outcome: one retry with identical inputs (--retry)
# Read-only roots (AGENTS + owner rules) and the information barrier (never opened or listed by any harness process).
# The H1 card/law files cannot be in BARRIER: the frozen proxy/pre-H1 hosts import them, for execution only.
READ_ONLY = (V3, V4, V5, B / "policy", B / "placement" / "v2", CK)
BARRIER = (B / "v6", B / "placement" / "preh2")


def quiet_warnings():
    """Barrier hygiene for every child: no warning prints its source line, even if library code re-enables warnings
    or routes them through logging (both use warnings.formatwarning / showwarning)."""
    import warnings
    warnings.simplefilter("ignore")
    warnings.formatwarning = lambda message, category, *a, **k: f"warning: {category.__name__}\n"
    warnings.showwarning = lambda message, category, *a, **k: sys.stderr.write(f"warning: {category.__name__}\n")


CHILD_ENV = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONWARNINGS": "ignore"}


# ---------------------------------------------------------------- small helpers
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def json_sha256(value) -> str:
    """sha256 of canonical JSON (the v3/v4/v5 common.json_sha256 rule)."""
    return sha256_bytes(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode())


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, default=_jsonable) + "\n")
    os.replace(tmp, path)


def _jsonable(x):
    if hasattr(x, "tolist"):
        return x.tolist()
    if isinstance(x, Path):
        return str(x)
    return repr(x)


def git_head(root=CK):
    out = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip()


def git_clean(root=CK):
    out = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=normal"],
                         capture_output=True, text=True)
    return out.returncode == 0 and out.stdout.strip() == ""


def parse_sets(items):
    """--set k=v pairs -> dict; v is JSON (0.10 -> float, true -> bool), else a string."""
    out = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"--set needs k=v, got {item!r}")
        k, v = item.split("=", 1)
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


# ---------------------------------------------------------------- pre-registration, checkout and ledger refusals
def prereg_lines(dev=DEV):
    """{relative path: sha256} from PREREG.sha256 (empty if missing)."""
    s = Path(dev) / "PREREG.sha256"
    return dict(line.split()[::-1] for line in s.read_text().splitlines() if line.strip()) if s.exists() else {}


def prereg(dev=DEV):
    """(arms dict, arms sha, predictions sha, failures): every line of PREREG.sha256 (ARMS.json, PREDICTIONS.json, the
    frozen harness files run/*.py, the runtime recipe v4-PY.txt and the executed dev-proto/dev_cell.py) must match, and
    ARMS/PREDICTIONS must both be listed."""
    dev = Path(dev)
    a, p, s = dev / "ARMS.json", dev / "PREDICTIONS.json", dev / "PREREG.sha256"
    asha, psha = sha256_file(a), sha256_file(p)
    want = prereg_lines(dev)
    bad = [] if s.exists() else ["PREREG.sha256 missing"]
    if want.get("ARMS.json") != asha:
        bad.append("ARMS.json")
    if want.get("PREDICTIONS.json") != psha:
        bad.append("PREDICTIONS.json")
    for rel, sha in want.items():
        if rel not in ("ARMS.json", "PREDICTIONS.json") and (not (dev / rel).is_file() or sha256_file(dev / rel) != sha):
            bad.append(rel)
    listed = {r for r in want if r.startswith("run/")}
    bad += [f"unlisted harness file {r}" for r in sorted(f"run/{q.name}" for q in (dev / "run").glob("*.py"))
            if r not in listed]
    return json.loads(a.read_text()), asha, psha, bad


def checkout_failures(commit):
    """Refusals for the dev checkout: HEAD must be the declared commit and the tree clean (untracked included)."""
    bad = []
    head = git_head()
    if head != commit:
        bad.append(f"HEAD {head[:12]} != declared commit {str(commit)[:12]}")
    if not git_clean():
        bad.append("checkout tree is not clean")
    return bad, head


def v5_ledger_state():
    """(lines, sha256) of the read-only v5 pre-H1 ledger."""
    data = V5_LEDGER.read_bytes()
    return len([x for x in data.decode().splitlines() if x.strip()]), sha256_bytes(data)


def v5_ledger_ok():
    lines, sha = v5_ledger_state()
    return {"ok": lines == V5_LEDGER_LINES and sha == V5_LEDGER_SHA256, "lines": lines, "sha256": sha}


def arm_spec(arms, arm_id):
    for a in arms["arms"]:
        if a["id"] == arm_id:
            return a
    raise SystemExit(f"arm {arm_id!r} is not in ARMS.json")


# ---------------------------------------------------------------- write guard and read barrier (all children)
def _roots(paths):
    return tuple(os.path.realpath(p) + os.sep for p in paths)


_FORBIDDEN = _roots(READ_ONLY)
_BARRIER = _roots(BARRIER)
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


def _under(path, roots):
    if isinstance(path, int) or path is None:
        return False
    try:
        p = os.path.realpath(os.path.abspath(os.fsdecode(path)))
    except Exception:  # noqa: BLE001
        return False
    return (p + os.sep).startswith(roots)


def _forbidden(path):
    return _under(path, _FORBIDDEN)


def install_write_guard(status_writer, forbidden=None, barrier=None):
    """Refuse any write under a read-only root (v3, v4, v5, policy, placement/v2, the checkout) and any open or listing
    under a barrier root (v6, placement/preh2): write child-status (stage kept) and exit 3 immediately. ``forbidden``
    and ``barrier`` (path tuples) exist for the guard smoke test only."""
    fr = _roots(forbidden) if forbidden is not None else _FORBIDDEN
    br = _roots(barrier) if barrier is not None else _BARRIER
    busy = [False]

    def hook(event, args):
        if busy[0]:
            return
        reads = ()
        if event == "open":
            flags = args[2] if len(args) > 2 else 0
            mode = args[1]
            write = (isinstance(flags, int) and flags & _WRITE_FLAGS) or (isinstance(mode, str) and any(c in mode for c in "wax+"))
            targets = (args[0],) if write else ()
            reads = (args[0],)
        elif event in ("os.listdir", "os.scandir"):
            targets, reads = (), args[:1]
        elif event == "os.rename":
            targets = args[:2]
        elif event in ("os.remove", "os.rmdir", "os.mkdir", "os.truncate", "os.chmod", "os.utime", "os.chown",
                       "os.symlink", "os.link", "shutil.rmtree"):
            targets = args[1:2] if event in ("os.symlink", "os.link") else args[:1]
        elif event == "shutil.copyfile" or event == "shutil.copytree":
            targets = args[1:2]
        else:
            return
        busy[0] = True
        try:
            if any(_under(t, fr) for t in targets) or any(_under(t, br) for t in reads):
                status_writer(EXIT_GUARD)
                os._exit(EXIT_GUARD)
        finally:
            busy[0] = False

    sys.addaudithook(hook)
    _GUARD_WRITER[0] = status_writer


_GUARD_WRITER = [None]


def guard_torch_writes():
    """torch.save opens ASCII paths in C++ (no audit event): apply the same refusal at its zip-writer boundary."""
    import torch.serialization as ser
    init = ser._open_zipfile_writer_file.__init__

    def checked(self, name):
        if _forbidden(name):
            if _GUARD_WRITER[0] is not None:
                _GUARD_WRITER[0](EXIT_GUARD)
            os._exit(EXIT_GUARD)
        init(self, name)

    ser._open_zipfile_writer_file.__init__ = checked


# ---------------------------------------------------------------- child status (no exception text)
class ChildStatus:
    def __init__(self, cell_dir):
        self.path = Path(cell_dir) / "child-status.json"
        self.stage = "start"
        self.error_type = None
        self.harness_frames = []

    def set(self, stage):
        assert stage in STAGES
        self.stage = stage

    def fail(self, exc):
        """Record the exception class name and the frames inside this harness (run/*.py) only."""
        self.error_type = type(exc).__name__
        frames = traceback.extract_tb(exc.__traceback__, limit=200)
        self.harness_frames = [f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames
                               if Path(f.filename).resolve().parent == RUN.resolve()]

    def write(self, exit_code):
        rec = {"exit": int(exit_code), "stage": self.stage}
        if self.error_type:
            rec.update(error_type=self.error_type, harness_frames=self.harness_frames)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(rec) + "\n")
        os.replace(tmp, self.path)


def require_checkout(status, commit):
    """Dev checkout first on sys.path; particlegan imported from inside it; HEAD == the declared commit; tree clean.
    Exit 2 (INVALID harness) otherwise."""
    if str(CK) not in sys.path[:1]:
        sys.path.insert(0, str(CK))
    import particlegan
    guard_torch_writes()
    where = Path(particlegan.__file__).resolve()
    head = git_head()
    if not where.is_relative_to(CK.resolve()) or head != commit or not git_clean():
        status.write(EXIT_HARNESS)
        raise SystemExit(EXIT_HARNESS)
    return head


# ---------------------------------------------------------------- recipe overrides (public API; validation runs)
class OverrideRefused(ValueError):
    """The arm's override was refused (recipe validation or a host-keyword clash): the cell is BLOCKED, not ERROR."""


def install_overrides(recipe_name, overrides):
    """Every get_recipe/get_recipe_fields(recipe_name, ...) call also receives ``overrides``; Recipe(...) then
    validates them. The overrides are validated once up front (get_recipe draws no RNG); a refusal there, or a host
    keyword that names the same field with a different value, raises OverrideRefused (child exit 4 = BLOCKED).
    Used only by the DW control arm (R3 runs the preset with no override)."""
    if not overrides:
        return
    import particlegan
    import particlegan.recipes as R
    try:
        R.get_recipe(recipe_name, **overrides)
    except ValueError:
        raise OverrideRefused("recipe validation refused the override") from None
    orig = R.get_recipe_fields

    def get_recipe_fields(name="gan", *, trainer=None, **kw):
        if name == recipe_name:
            clash = {k for k in overrides if k in kw and kw[k] != overrides[k]}
            if clash:
                raise OverrideRefused(f"dev override clashes with a host keyword: {sorted(clash)}")
            kw = {**kw, **overrides}
        return orig(name, trainer=trainer, **kw)

    R.get_recipe_fields = get_recipe_fields
    if getattr(particlegan, "get_recipe_fields", None) is orig:
        particlegan.get_recipe_fields = get_recipe_fields


# ---------------------------------------------------------------- telemetry (read-only)
class Telemetry:
    """Per-update, wrapper-side record of each GANTrainer update (DESIGN 6.2):
    step; applied fit lr (+ exact expected value); every base group lr; per-group (G, prior) displacement of the base
    step, the fit and anything after the fit; _placement.updates; 2-D origin; T_sha256 (float64 bytes); rows_sha256
    (post-fit placed rows, float32 bytes); proxy S. Full records -> cells/<cell>/telemetry.jsonl; one public line per
    10 updates and every update from DENSE_FROM -> logs/<cell>.log; proxy and pre-H1 T/rows -> telemetry.npz."""

    def __init__(self, cell, task, cell_dir, public_log, *, recipe_name, overrides, status):
        self.cell, self.task, self.dir = cell, task, Path(cell_dir)
        self.recipe_name, self.overrides, self.status = recipe_name, dict(overrides or {}), status
        self.dense_from = DENSE_FROM[task]
        self.store = task in ("proxy", "preh1")   # T and post-fit rows per update -> telemetry.npz
        self.trainers = []            # id(trainer) order of construction
        self.headers = []
        self.cur = None               # per-update scratch
        self.T, self.rows, self.steps = [], [], []
        self.faults = 0
        self.rng_ok = self.gstate_ok = True
        self.records = 0
        self.t0 = time.time()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.full = open(self.dir / "telemetry.jsonl", "a", buffering=1)
        self.pub = open(public_log, "a", buffering=1)

    # -- install
    def install(self):
        import torch
        from particlegan import training as TR
        from torch.optim.optimizer import register_optimizer_step_pre_hook
        cls, tel = TR.GANTrainer, self
        orig_init, orig_step, orig_fit = cls.__init__, cls._step, cls._placement_fit

        def __init__(trainer, *a, **k):
            orig_init(trainer, *a, **k)
            tel.on_init(trainer)

        def _step(trainer, *a, **k):
            tel.pre_step(trainer)
            out = orig_step(trainer, *a, **k)
            tel.post_step(trainer, out)
            return out

        def _placement_fit(trainer, *a, **k):
            tel.mark(trainer, "fit_in")
            out = orig_fit(trainer, *a, **k)
            tel.mark(trainer, "fit_out")
            return out

        cls.__init__, cls._step, cls._placement_fit = __init__, _step, _placement_fit
        register_optimizer_step_pre_hook(self.opt_hook)
        self._torch = torch

    # -- helpers
    def _groups(self, trainer):
        from particlegan.priors import unwrap_prior
        g = [p for p in trainer.G.parameters() if p.requires_grad]
        pr = [p for p in unwrap_prior(trainer.prior).parameters() if p.requires_grad] if trainer.prior is not None else []
        return {"G": g, "prior": pr}

    def _snap(self, trainer):
        return {k: [p.detach().clone() for p in v] for k, v in self._groups(trainer).items()}

    @staticmethod
    def _disp(a, b):
        if a is None or b is None:
            return None
        out = {}
        for k in a:
            sq, mx = 0.0, 0.0
            for x, y in zip(a[k], b[k]):
                d = (y.double() - x.double())
                sq += float(d.square().sum())
                mx = max(mx, float(d.abs().max())) if d.numel() else mx
            out[k] = {"l2": math.sqrt(sq), "max": mx}
        return out

    def _index(self, trainer):
        try:
            return self.trainers.index(id(trainer))
        except ValueError:
            return -1

    # -- hooks
    def on_init(self, trainer):
        torch = self._torch
        try:
            self.trainers.append(id(trainer))
            r = trainer.recipe
            observed = {k: getattr(r, k, None) for k in self.overrides}
            ok = all(observed[k] == v for k, v in self.overrides.items())
            unsafe = any(isinstance(m, (torch.nn.modules.batchnorm._BatchNorm, torch.nn.modules.dropout._DropoutNd))
                         for m in trainer.G.modules())
            pol = trainer.policy
            hdr = {"trainer": len(self.trainers) - 1, "recipe_name": getattr(r, "name", None),
                   "resolved_recipe_sha256": _recipe_sha(r), "recipe": r.to_dict(),
                   "overrides_requested": self.overrides, "overrides_observed": observed, "overrides_ok": bool(ok),
                   "placement": trainer._placement is not None, "placement_fit": trainer._placement_opt is not None,
                   "placement_lr": getattr(r, "placement_lr", None), "placement_lr_hold": getattr(r, "placement_lr_hold", None),
                   "placement_radial_centred": getattr(r, "placement_radial_centred", None),
                   "total_steps": r.total_steps, "lr_anneal_start": r.lr_anneal_start, "lr_floor": r.lr_floor,
                   "network_lr_floor": r.network_lr_floor, "placement_lr_floor": getattr(r, "placement_lr_floor", None),
                   "initial_lrs": pol.initial_lrs, "roles": [list(x) for x in pol.roles],
                   "optimizers": [type(o).__name__ for o in pol.optimizers],
                   "gradient_response": trainer._gradient_response is not None,
                   "g_has_bn_or_dropout": unsafe, "torch": torch.__version__, "threads": torch.get_num_threads(),
                   "python": platform.python_version(), "platform": platform.platform(),
                   "numpy": __import__("numpy").__version__, "scipy": _dist_version("scipy"),
                   "executable": sys.executable,
                   "particlegan_file": sys.modules["particlegan"].__file__}
            self.headers.append(hdr)
            write_json(self.dir / "telemetry-header.json", {"cell": self.cell, "task": self.task, "trainers": self.headers})
            self._emit_pub({"event": "trainer", "trainer": hdr["trainer"], "recipe": hdr["recipe_name"],
                            "recipe_sha256": hdr["resolved_recipe_sha256"][:16], "overrides_ok": hdr["overrides_ok"],
                            "placement": hdr["placement"]})
        except Exception as exc:  # noqa: BLE001
            self._fault(exc, "init")
            return
        if not ok:
            # The requested override did not reach the trainer: INVALID harness (exit 2) before any update.
            self.status.set("telemetry")
            self.status.write(EXIT_HARNESS)
            os._exit(EXIT_HARNESS)

    def pre_step(self, trainer):
        try:
            self.cur = {"trainer": trainer, "k": trainer.completed_steps, "pre": self._snap(trainer),
                        "fit_in": None, "fit_out": None, "opt_lrs": {}, "opt_varied": False, "fit_hook_lrs": set()}
        except Exception as exc:  # noqa: BLE001
            self.cur = None
            self._fault(exc, "pre")

    def mark(self, trainer, where):
        if self.cur is None or self.cur["trainer"] is not trainer:
            return
        try:
            self.cur[where] = self._snap(trainer)
            if where == "fit_out":
                self.cur["fit_lr"] = [g["lr"] for g in trainer._placement_opt.param_groups]
        except Exception as exc:  # noqa: BLE001
            self._fault(exc, where)

    def opt_hook(self, optimizer, args, kwargs):
        cur = self.cur
        if cur is None:
            return None
        try:
            trainer = cur["trainer"]
            if optimizer is trainer._placement_opt:
                cur["fit_hook_lrs"].update(g["lr"] for g in optimizer.param_groups)
                return None
            for i, o in enumerate(trainer.policy.optimizers):
                if optimizer is o:
                    lrs = [g["lr"] for g in optimizer.param_groups]
                    prev = cur["opt_lrs"].get(i)
                    if prev is None:
                        cur["opt_lrs"][i] = lrs
                    elif prev != lrs:
                        cur["opt_varied"] = True
        except Exception as exc:  # noqa: BLE001
            self._fault(exc, "opt_hook")
        return None

    def post_step(self, trainer, result):
        cur, self.cur = self.cur, None
        if cur is None or cur["trainer"] is not trainer:
            return
        torch = self._torch
        rng0 = torch.get_rng_state()
        try:
            gstate0 = {k: v.detach().clone() for k, v in trainer.G.state_dict().items()}
            with torch.no_grad():
                rec = self._record(trainer, cur, result)
            g_ok = all(torch.equal(gstate0[k], v) for k, v in trainer.G.state_dict().items())
            r_ok = torch.equal(rng0, torch.get_rng_state())
            rec["telemetry_rng_ok"], rec["telemetry_gstate_ok"] = bool(r_ok), bool(g_ok)
            self.rng_ok &= r_ok
            self.gstate_ok &= g_ok
            self.full.write(json.dumps(rec, default=_jsonable) + "\n")
            self.records += 1
            s = rec["step"]
            if s % 10 == 0 or s >= self.dense_from or s == 1:
                self._emit_pub(_public_line(rec))
        except Exception as exc:  # noqa: BLE001
            self._fault(exc, "post")

    def _record(self, trainer, cur, result):
        import numpy as np
        from particlegan.recipes import placement_lr_scale
        torch = self._torch
        r = trainer.recipe
        step, k = trainer.completed_steps, cur["k"]
        end = self._snap(trainer)
        fit_in, fit_out = cur["fit_in"], cur["fit_out"]
        disp = {"base": self._disp(cur["pre"], fit_in if fit_in is not None else end),
                "fit": self._disp(fit_in, fit_out), "post": self._disp(fit_out, end) if fit_out is not None else None}
        nominal = [[g["lr"] for g in o.param_groups] for o in trainer.policy.optimizers]
        captured = [cur["opt_lrs"].get(i) for i in range(len(nominal))]
        rec = {"trainer": self._index(trainer), "step": step, "k": k,
               "base_lrs": captured if all(c is not None for c in captured) else nominal,
               "base_lr_source": "step_hook" if all(c is not None for c in captured) else "param_groups",
               "base_lrs_nominal": nominal, "base_lr_varied_within_update": cur["opt_varied"], "disp": disp}
        if trainer._placement_opt is not None and cur.get("fit_lr") is not None:
            expected = r.placement_lr * placement_lr_scale(r, k)
            hook = sorted(cur["fit_hook_lrs"])
            rec.update(fit_lr=cur["fit_lr"][0], fit_lr_expected=expected,
                       fit_lr_exact=bool(all(x == expected for x in cur["fit_lr"]) and hook == [expected]),
                       fit_hook_lrs=hook)
        pl = trainer._placement
        T = None
        if pl is not None:
            rec["updates"] = pl.updates
            if pl.table is not None:
                T = pl.table.detach().to("cpu", torch.float64).contiguous()
                rec["T_sha256"] = sha256_bytes(T.numpy().tobytes())
                if T.shape[1] >= 2:
                    o = pl._origin()
                    rec["origin"] = [float(x) for x in o]
                    rec["origin_nonzero"] = bool(o.any())
            rec["last_residual"] = getattr(pl, "last_residual", None)
        if isinstance(result, dict) and "placement" in result:
            rec["fit_loss0"] = float(result["placement"])
        rows = None
        unsafe = rec["trainer"] < 0 or self.headers[rec["trainer"]]["g_has_bn_or_dropout"]
        if unsafe:
            rec["rows_unavailable"] = "generator has batch-norm/dropout (a forward would change state)"
        else:
            try:
                _, codes = trainer._placement_codes()
                rows = trainer._postprocess(trainer.prior, trainer.G.forward(codes)).flatten(1)
                rows = rows.detach().to("cpu", torch.float32).contiguous()
                rec["rows_sha256"] = sha256_bytes(rows.numpy().tobytes())
            except Exception as exc:  # noqa: BLE001  (not a fault: rows are only gated for placement arms)
                rows, rec["rows_unavailable"] = None, type(exc).__name__
        if self.task == "proxy" and rows is not None and T is not None:
            x, t = rows.numpy()[:, 0].astype(np.float64), T.numpy()[:, 0]
            n = x < -0.6
            rec["S"] = float((x[n] - t[n]).std() / 0.15) if n.any() else None
            rec["n_narrow"] = int(n.sum())
        if self.store and rec["trainer"] == 0:
            self.steps.append(step)
            self.T.append(None if T is None else T.numpy().copy())
            self.rows.append(None if rows is None else rows.numpy().copy())
        rec["t"] = round(time.time() - self.t0, 3)
        return rec

    def _emit_pub(self, rec):
        self.pub.write(json.dumps({"cell": self.cell, **rec}, default=_jsonable) + "\n")

    def _fault(self, exc, where):
        self.faults += 1
        self.full.write(json.dumps({"telemetry_fault": where, "error_type": type(exc).__name__}) + "\n")
        self._emit_pub({"event": "telemetry_fault", "where": where, "error_type": type(exc).__name__})

    def close(self):
        import numpy as np
        out = {"cell": self.cell, "task": self.task, "records": self.records, "faults": self.faults,
               "rng_ok": bool(self.rng_ok), "gstate_ok": bool(self.gstate_ok), "trainers": len(self.trainers),
               "resolved_recipe_sha256": self.headers[0]["resolved_recipe_sha256"] if self.headers else None,
               "overrides_ok": all(h["overrides_ok"] for h in self.headers) if self.headers else None}
        if self.store and self.steps:
            arrays = {"steps": np.asarray(self.steps, dtype=np.int64)}
            if all(t is not None for t in self.T):
                arrays["T"] = np.stack(self.T)
            if all(x is not None for x in self.rows):
                arrays["rows"] = np.stack(self.rows)
            np.savez(self.dir / "telemetry.npz", **arrays)
            out["npz_sha256"] = sha256_file(self.dir / "telemetry.npz")
        self.full.close()
        out["jsonl_sha256"] = sha256_file(self.dir / "telemetry.jsonl")
        out["telemetry_ok"] = bool(self.faults == 0 and self.rng_ok and self.gstate_ok and self.records > 0
                                   and out["overrides_ok"] is not False)
        write_json(self.dir / "telemetry-summary.json", out)
        self._emit_pub({"event": "telemetry_done", "records": self.records, "faults": self.faults,
                        "telemetry_ok": out["telemetry_ok"]})
        self.pub.close()
        return out


def _recipe_sha(recipe):
    return json_sha256(recipe.to_dict())


def _dist_version(name):
    """Installed distribution version without importing it (no import side effects)."""
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:  # noqa: BLE001
        return None


def _public_line(rec):
    d = rec.get("disp") or {}

    def g(part, group):
        v = (d.get(part) or {}).get(group)
        return None if v is None else float(f"{v['l2']:.4g}")

    out = {"step": rec["step"], "fit_lr": rec.get("fit_lr"), "fit_lr_exact": rec.get("fit_lr_exact"),
           "S": None if rec.get("S") is None else round(rec["S"], 4), "updates": rec.get("updates"),
           "dG_base": g("base", "G"), "dG_fit": g("fit", "G"), "dP_base": g("base", "prior"), "dP_fit": g("fit", "prior"),
           "loss0": None if rec.get("fit_loss0") is None else float(f"{rec['fit_loss0']:.4g}"),
           "T": (rec.get("T_sha256") or "")[:12] or None, "rows": (rec.get("rows_sha256") or "")[:12] or None,
           "t": rec.get("t")}
    if "origin_nonzero" in rec:
        out["origin_nonzero"] = rec["origin_nonzero"]
    return out


# ---------------------------------------------------------------- parent: launch one cell as a private child
PREH1_LABEL = "selection task observed at the v5 readout 2026-12-17"
CONTAMINATION = {TASK_IDS["ring8"]: "selection task (B-dev, v4, v2 dev, v5)", TASK_IDS["g1d"]: "selection task (B-dev, v4, v2 dev, v5)",
                 TASK_IDS["proxy"]: "selection task: observed at the v4 readout 2026-12-16; BA chosen on it",
                 TASK_IDS["preh1"]: PREH1_LABEL}


INJECT_FAULTS = ("before_ledger", "after_ledger")   # smoke-only pre-H1 faults (retry/ledger smoke case)


def _ledger_lines_for(ledger, out_dir, attempt=None):
    """Lines of the dev pre-H1 ledger that name this cell's out dir (parallel cells never interfere); with ``attempt``,
    only that attempt's lines (lines without an attempt tag are attempt 1)."""
    if not ledger.exists():
        return 0
    want = str(Path(out_dir).resolve())
    n = 0
    for x in ledger.read_text().splitlines():
        if x.strip():
            e = json.loads(x)
            if e.get("out") == want and (attempt is None or e.get("attempt", 1) == attempt):
                n += 1
    return n


def ledger_check(kind, status, before, after):
    """The dev ledger holds exactly this attempt's lines: none before; after, one for a pre-H1 cell that produced a run
    outcome (COMPLETE/DIVERGED/INCOMPLETE), zero or one for a pre-H1 cell that stopped without one (the child may stop
    before or after its run_start append), zero for every other task; no other line for this out dir appeared."""
    want = ({1} if status in ("COMPLETE", "DIVERGED", "INCOMPLETE") else {0, 1}) if kind == "preh1" else {0}
    return (before["attempt"] == 0 and after["attempt"] in want
            and after["all"] - before["all"] == after["attempt"] - before["attempt"])


def _k_invalid(root, key, diag_path):
    """'K0'/'K1' if the scorer's last K file lists this cell's item as a failed control and was computed on this exact
    DIAGNOSTIC.json, else None."""
    for k in ("K0", "K1"):
        p = Path(root) / "scores" / f"{k}.json"
        if p.exists():
            s = json.loads(p.read_text())
            if key in (s.get("failed") or []) and (s.get("diagnostic_sha256") or {}).get(key) == sha256_file(diag_path):
                return k
    return None


def _archive_previous(a, root, cell, cell_dir, arms_sha, preds_sha, pre, task_key):
    """--retry / --rerun-invalid: check the previous attempt is eligible, move cells/<cell> to
    archive/<cell>__attempt<n>-<status> (never deleted) and return (next attempt, retries used, invalid-runs entry)."""
    diag_path = cell_dir / "DIAGNOSTIC.json"
    prev = json.loads(diag_path.read_text()) if diag_path.exists() else {}
    pst, pattempt, used = prev.get("status"), int(prev.get("attempt", 1)), int(prev.get("retries_used", 0))
    entry = None
    if a.retry:
        same = ({k: prev.get(k) for k in ("recipe", "overrides_requested", "steps_requested", "label", "arms_sha256",
                                          "predictions_sha256", "prereg")}
                == {"recipe": a.recipe_name, "overrides_requested": a.overrides_requested,
                    "steps_requested": a.steps, "label": a.label, "arms_sha256": arms_sha,
                    "predictions_sha256": preds_sha, "prereg": pre})
        if pst not in RETRYABLE or used != 0 or not same:
            raise SystemExit(f"refused: {cell_dir} exists; --retry needs a first ERROR/TIMEOUT (status {pst}, retries "
                             f"used {used}) and identical inputs (identical: {same})")
        used += 1
    elif a.rerun_invalid:
        kfile = None if pst == "INVALID" else _k_invalid(root, task_key, diag_path)
        changed = sorted(r for r in set(pre) | set(prev.get("prereg") or {}) if pre.get(r) != (prev.get("prereg") or {}).get(r))
        if pst != "INVALID" and kfile is None:
            raise SystemExit(f"refused: {cell_dir} is not INVALID (status {pst}; no K0/K1 control failure on it)")
        if not changed or any(not r.startswith("run/") for r in changed) or \
                (prev.get("arms_sha256"), prev.get("predictions_sha256")) != (arms_sha, preds_sha):
            raise SystemExit(f"refused: an INVALID rerun needs a run/ fix re-frozen in PREREG.sha256 with ARMS and "
                             f"PREDICTIONS unchanged (changed: {changed})")
        entry = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cell": cell, "previous_attempt": pattempt,
                 "previous_status": pst, "previous_stage": prev.get("stage"), "previous_exit": prev.get("exit"),
                 "invalid_source": kfile or "launcher", "fix": a.rerun_invalid, "prereg_changed": changed,
                 "prereg_before": prev.get("prereg"), "prereg_after": pre}
    else:
        raise SystemExit(f"refused: {cell_dir} exists (one run per cell; a first ERROR/TIMEOUT may be retried once with "
                         f"--retry; an INVALID cell is rerun with --rerun-invalid FIX after the run/ fix)")
    dest = root / "archive" / f"{cell}__attempt{pattempt}-{str(pst).lower()}"
    if dest.exists():
        raise SystemExit(f"refused: {dest} exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(cell_dir, dest)
    if entry is not None:
        entry["archived_to"] = str(dest)
        p = root / "INVALID-RUNS.json"
        log = json.loads(p.read_text()) if p.exists() else {"schema": "placement-r3-invalid-runs-v1", "runs": []}
        log["runs"].append(entry)
        write_json(p, log)
    return pattempt + 1, used, entry


def launch(kind, argv=None):
    """Parent for one cell (kind 'vec' = ring8/g1d via dev_cell.py, 'proxy' = v4 run_proxy, 'preh1' = the v5 pre-H1
    host through run/preh1_child.py). Refuses before creating anything unless: every PREREG.sha256 line matches
    (ARMS.json, PREDICTIONS.json, run/*.py, v4-PY.txt, dev-proto/dev_cell.py); the checkout is clean at ARMS
    checkout.commit; the read-only v5 pre-H1 ledger has its 4 lines and declared sha256; step-2 arms find
    <root>/scores/K0.json status PASS, with synthetic matching the label and arms_sha256 == this ARMS.json. An existing
    cell is refused unless --retry (a first ERROR/TIMEOUT, identical inputs) or --rerun-invalid FIX (an INVALID cell
    after a re-frozen run/ fix; logged in <root>/INVALID-RUNS.json); either archives the previous attempt under
    <root>/archive/. Returns 0 for a numerical outcome (or a smoke INCOMPLETE), else 1."""
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=KINDS[kind])
    ap.add_argument("--arm", required=True, help="arm id from ARMS.json (recipe and overrides come from it)")
    ap.add_argument("--cell", help="cell name (default <task>__<arm>, smoke <task>__<arm>-smoke)")
    ap.add_argument("--root", type=Path, default=DEV, help="output root (default dev/; smoke: a dir under dev/smoke/)")
    ap.add_argument("--label", default="dev", choices=["dev", "smoke"])
    ap.add_argument("--steps", type=int, help="prefix budget (smoke only)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--retry", action="store_true", help="retry a first ERROR/TIMEOUT once with identical inputs")
    g.add_argument("--rerun-invalid", metavar="FIX", help="rerun an INVALID cell after its run/ fix (FIX: what changed)")
    ap.add_argument("--inject-fault", choices=INJECT_FAULTS, help="smoke only, pre-H1 only: raise before/after the "
                    "dev-ledger append (exercises ERROR classification and --retry)")
    a = ap.parse_args(argv)
    root = a.root.resolve()
    arms, asha, psha, bad = prereg()
    if bad:
        raise SystemExit(f"refused: PREREG.sha256 does not match {bad}")
    pre = prereg_lines()
    commit = arms["checkout"]["commit"]
    cbad, head = checkout_failures(commit)
    if cbad:
        raise SystemExit(f"refused: {cbad}")
    led0 = v5_ledger_ok()
    if not led0["ok"]:
        raise SystemExit(f"refused: the v5 pre-H1 ledger changed ({led0})")
    smoke = a.label == "smoke"
    if not smoke and (a.steps or root != DEV.resolve() or a.cell or a.inject_fault):
        raise SystemExit("refused: dev cells take --task/--arm only (full budget, root dev/, cell <task>__<arm>, no fault)")
    if smoke and (not a.steps or not root.is_relative_to(SMOKE.resolve()) or root == SMOKE.resolve()):
        raise SystemExit("refused: smoke cells need --steps and a --root inside dev/smoke/")
    if a.inject_fault and kind != "preh1":
        raise SystemExit("refused: --inject-fault exists for the pre-H1 smoke case only")
    if a.rerun_invalid is not None and not a.rerun_invalid.strip():
        raise SystemExit("refused: --rerun-invalid needs a description of the run/ fix")
    spec = arm_spec(arms, a.arm)
    if a.task not in spec["tasks"]:
        raise SystemExit(f"refused: arm {a.arm} does not run on {a.task}")
    recipe, overrides = spec["recipe"], dict(spec["overrides"])
    if kind == "preh1" and overrides:
        raise SystemExit("refused: the pre-H1 host executes the named recipe exactly (no overrides)")
    step = spec["step"][a.task]
    if step != 1:
        k0p = root / "scores" / "K0.json"
        k0 = json.loads(k0p.read_text()) if k0p.exists() else {}
        if k0.get("status") != "PASS" or k0.get("synthetic") is not smoke or k0.get("arms_sha256") != asha:
            raise SystemExit(f"refused: step-{step} cells need {k0p} status PASS, synthetic {smoke} and this ARMS.json "
                             f"sha256 (found status {k0.get('status')}, synthetic {k0.get('synthetic')}, arms "
                             f"{str(k0.get('arms_sha256'))[:12]}); run step 1, then score_dev.py score")
    cell = a.cell or f"{a.task}__{a.arm}" + ("-smoke" if smoke else "")
    cell_dir, logs, private = root / "cells" / cell, root / "logs", root / "logs" / "private"
    attempt, retries_used, invalid_entry = 1, 0, None
    if cell_dir.exists() and any(cell_dir.iterdir()):
        a.recipe_name, a.overrides_requested = recipe, overrides
        attempt, retries_used, invalid_entry = _archive_previous(a, root, cell, cell_dir, asha, psha, pre,
                                                                 f"{a.task}__{a.arm}")
    elif a.retry or a.rerun_invalid:
        raise SystemExit(f"refused: {cell_dir} does not exist (nothing to retry or rerun)")
    logs.mkdir(parents=True, exist_ok=True)
    private.mkdir(parents=True, exist_ok=True)
    cell_dir.mkdir(parents=True, exist_ok=True)
    dev_ledger = logs / DEV_LEDGER_NAME
    out_dir = cell_dir / "out"
    dl0 = {"attempt": _ledger_lines_for(dev_ledger, out_dir, attempt), "all": _ledger_lines_for(dev_ledger, out_dir)}
    pub = logs / f"{cell}.log"
    priv = private / (f"{cell}.log" if attempt == 1 else f"{cell}.attempt{attempt}.log")
    cmd = [sys.executable, "-B", str(RUN / CHILD[kind]), cell, recipe, "--task", a.task, "--root", str(root),
           "--commit", commit, "--label", a.label, "--attempt", str(attempt)]
    for k, v in overrides.items():
        cmd += ["--set", f"{k}={json.dumps(v)}"]
    if a.steps:
        cmd += ["--steps", str(a.steps)]
    if a.inject_fault:
        cmd += ["--inject-fault", a.inject_fault]
    control_only = bool(spec.get("control_only"))
    recipe_label = recipe + "".join(f" + {k}={json.dumps(v)}" for k, v in overrides.items()) + \
        (f" ({a.arm} control only)" if control_only else "")
    started = time.time()
    with open(pub, "a", buffering=1) as f:
        f.write(json.dumps({"cell": cell, "event": "cell_start", "label": a.label, "synthetic": smoke, "arm": a.arm,
                            "recipe": recipe, "recipe_label": recipe_label, "overrides": overrides, "attempt": attempt,
                            "steps": a.steps, "commit": head[:9], "inject_fault": a.inject_fault}) + "\n")
    env = dict(os.environ, **CHILD_ENV)
    status = None
    with open(priv, "ab") as out:
        try:
            proc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, env=env, cwd=str(RUN),
                                  timeout=TIMEOUT_S[a.task])
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code, status = None, "TIMEOUT"
    cs_path = cell_dir / "child-status.json"
    cs = json.loads(cs_path.read_text()) if cs_path.exists() else {"exit": code, "stage": None}
    cj = out_dir / "cell.json"
    cellj = json.loads(cj.read_text()) if cj.exists() else None
    tsum_p = cell_dir / "telemetry-summary.json"
    tsum = json.loads(tsum_p.read_text()) if tsum_p.exists() else None
    led1 = v5_ledger_ok()
    dl1 = {"attempt": _ledger_lines_for(dev_ledger, out_dir, attempt), "all": _ledger_lines_for(dev_ledger, out_dir)}
    if status is None:
        if code in (EXIT_HARNESS, EXIT_GUARD):
            status = "INVALID"
        elif code == EXIT_BLOCKED:
            status = "BLOCKED"
        elif code != 0 or cellj is None:
            status = "ERROR"
        else:
            status = str(cellj.get("status"))
            if tsum is None or not tsum.get("telemetry_ok"):
                status = "INVALID"
    dev_ledger_ok = ledger_check(kind, status, dl0, dl1)
    if not led1["ok"] or not dev_ledger_ok:
        status = "INVALID"     # the v5 ledger moved, or the dev ledger does not hold exactly this attempt's lines
    hdr_p = cell_dir / "telemetry-header.json"
    hdr = json.loads(hdr_p.read_text())["trainers"][0] if hdr_p.exists() else {}
    data = [p for p in (out_dir / "exact-tap.json", out_dir / "exact-tables.npz", out_dir / "raw-draws.json",
                        out_dir / "raw-draws.npz") if p.exists()]
    diag = {"diagnostic": True, "never_selection_input": True, "synthetic": smoke,
            "selection_contaminated": CONTAMINATION, "label": a.label, "cell": cell, "arm": a.arm, "task": a.task,
            "role": spec.get("role"), "control_only": control_only, "recipe_label": recipe_label,
            "identity": TASK_IDS[a.task], "step": step, "recipe": recipe, "overrides_requested": overrides,
            "overrides_observed": hdr.get("overrides_observed"), "resolved_recipe_sha256": hdr.get("resolved_recipe_sha256"),
            "runner_recipe_sha256": (cellj or {}).get("resolved_recipe_sha256") or (cellj or {}).get("recipe_sha256"),
            "seed": (cellj or {}).get("seed"),
            "checkout": {"worktree": str(CK), "branch": arms["checkout"]["branch"], "commit": git_head(),
                         "declared": commit, "clean": git_clean(), "label": f"DEV:{git_head()[:9]}"},
            "mechanism": "placement revision r2 unchanged (r3 is a base-schedule change, not a placement revision)",
            "arms_sha256": asha, "predictions_sha256": psha, "prereg_ok": True, "prereg": pre,
            "prereg_sha256": sha256_file(DEV / "PREREG.sha256"),
            "v5_ledger": {"before": led0, "after": led1},
            "dev_ledger": {"path": str(dev_ledger), "attempt": attempt, "cell_lines_before": dl0["attempt"],
                           "cell_lines_after": dl1["attempt"], "out_lines_before": dl0["all"],
                           "out_lines_after": dl1["all"], "ok": dev_ledger_ok},
            "runtime": {k: hdr.get(k) for k in ("python", "torch", "numpy", "scipy", "threads", "platform", "executable")},
            "status": status, "exit": code, "stage": cs.get("stage"), "attempt": attempt, "retry": bool(a.retry),
            "retries_used": retries_used, "rerun_invalid": invalid_entry is not None, "inject_fault": a.inject_fault,
            "error_type": cs.get("error_type"), "harness_frames": cs.get("harness_frames"),
            "steps_requested": a.steps, "completed_updates": (cellj or {}).get("completed_updates"),
            "runner_status": (cellj or {}).get("status"), "runner_verdict_field": (cellj or {}).get("verdict"),
            "telemetry": tsum, "cell_json": str(cj) if cj.exists() else None,
            "cell_json_sha256": sha256_file(cj) if cj.exists() else None,
            "data_files": {p.name: sha256_file(p) for p in data},
            "private_log": str(priv), "public_log": str(pub), "started": started, "finished": time.time()}
    write_json(cell_dir / "DIAGNOSTIC.json", diag)
    summary = {"cell": cell, "exit": code, "status": status, "stage": cs.get("stage"), "attempt": attempt,
               "synthetic": smoke, "cell_json": diag["cell_json"], "diagnostic": str(cell_dir / "DIAGNOSTIC.json")}
    with open(pub, "a", buffering=1) as f:
        f.write(json.dumps({"cell": cell, "event": "cell_done", **{k: summary[k] for k in ("exit", "status", "stage")},
                            "attempt": attempt, "v5_ledger_ok": led1["ok"], "dev_ledger_ok": dev_ledger_ok,
                            "elapsed": round(time.time() - started, 1)}) + "\n")
    print(json.dumps(summary), flush=True)
    ok = ("COMPLETE", "DIVERGED") + (("INCOMPLETE",) if smoke else ())
    return 0 if status in ok else 1


def child_args(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cell")
    ap.add_argument("recipe")
    ap.add_argument("--task", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--label", required=True, choices=["dev", "smoke"])
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--steps", type=int)
    ap.add_argument("--attempt", type=int, default=1)
    ap.add_argument("--inject-fault", choices=INJECT_FAULTS)
    a = ap.parse_args(argv)
    if a.inject_fault and a.label != "smoke":
        raise SystemExit(EXIT_HARNESS)
    a.root = a.root.resolve()
    a.overrides = parse_sets(a.set)
    a.cell_dir = a.root / "cells" / a.cell
    a.public_log = a.root / "logs" / f"{a.cell}.log"
    return a

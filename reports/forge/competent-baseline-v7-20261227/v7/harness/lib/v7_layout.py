"""v7 layout (SPEC-v7 §9): paths, the import rule, canonical JSON receipts with sha256 sidecars, tailable JSONL logs,
O-relative paths and the protected-tree guard.

Import rule. v7 modules live in ``v7/harness/lib`` (names end in ``_v7`` or start with ``v7_``; disjoint from v6/v6.1).
v6/v6.1 code is reused only by import, and only these stdlib-only modules: ``v6/lib/{preh2_tsa,preh2_beacon,
preh2_chain}.py`` and ``v6.1/lib/stream_v61.py`` (``regenerate`` and ``fold`` only; ``check`` is never called, SPEC §6).
Their directories are appended to ``sys.path`` (after the v7 dirs), so nothing v7 is shadowed. Nothing imported here
loads ``common``, ``h1_host``, ``line3_law`` or any v3/v4/v5 module (information barrier; itests check it in a fresh
process). Run with ``python -B`` (``v6/py.txt``): an import never writes ``__pycache__`` into a frozen tree.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HLIB = Path(__file__).resolve().parent
HARNESS = HLIB.parent
V7 = HARNESS.parent
O = V7.parent
V6, V61 = O / "v6", O / "v6.1"
REUSE_DIRS = (V6 / "lib", V61 / "lib")
for _p in REUSE_DIRS:
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
for _p in (HLIB,):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import preh2_beacon as B  # noqa: E402  (v6, stdlib only)
import preh2_chain as C  # noqa: E402  (v6, stdlib only)
import preh2_tsa as TSA  # noqa: E402  (v6, stdlib only)

PY_TXT = V6 / "py.txt"
# fix pass 4 item 5: the pinned TSA trust anchor (DigiCert Trusted Root G4, the root of timestamp.digicert.com's chain,
# copied from the OS bundle; never the OS bundle itself). R0 binds its sha (tsa_ca_sha256 and inputs_sha256).
TSA_CA = V7 / "declarations" / "tsa-ca-digicert-trusted-root-g4.pem"
NUMERIC_DISTS = ("torch", "numpy", "scipy")
ENV_DISTS = (*((d, d) for d in NUMERIC_DISTS), ("matplotlib", "matplotlib"), ("pillow", "PIL"))   # (dist, package)
CHECKOUT = Path("/path/to/work/wt-candidate-v6")
REUSED = {"preh2_tsa": V6 / "lib" / "preh2_tsa.py", "preh2_beacon": V6 / "lib" / "preh2_beacon.py",
          "preh2_chain": V6 / "lib" / "preh2_chain.py", "stream_v61": V61 / "lib" / "stream_v61.py"}
# sha256 of every reused module at build time (itests: test_reuse); a different byte means the reuse is not the tested code
REUSED_SHA256 = {
    "preh2_tsa": "c4d97bf76d39f8bdb33997ccd4d35fe3217642d9dbf5469ff48c117cd23362c3",
    "preh2_beacon": "ff0e47df1435057ae69c3726f8830c2c6be5c843957c4f66c79119fa900c020c",
    "preh2_chain": "d367aa2eb54c79aea845cd97235fe87741e59bdb6ea0f87de4414ae9f55c5ca4",
    "stream_v61": "387a62eb83fdc32752ffefc7bea0eae0dbbbb22cae5cbd3595814afe010f7958",
}


def reuse_problems():
    """Reused v6/v6.1 modules must be the bytes this build was tested on and must be the loaded files."""
    bad = [n for n, p in REUSED.items() if sha256_file(p) != REUSED_SHA256[n]]
    for n, p in REUSED.items():
        m = sys.modules.get(n)
        if m is not None and Path(m.__file__).resolve() != p.resolve():
            bad.append(f"{n} loaded from {m.__file__}")
    return bad
LOGS = V7 / "logs"
PROTECTED = tuple(O / d for d in ("v3", "v4", "v5", "v6", "v6.1", "policy", "placement"))
SPENT_LEDGERS = tuple(O / p for p in ("v5/logs/preh1-observations.jsonl", "v6/logs/preh1-observations.jsonl",
                                      "v6/logs/preh2-observations.jsonl", "v6/logs/preh2-events.jsonl",
                                      "v5/logs/selection-attempts.jsonl", "v6/logs/selection-attempts.jsonl"))
canonical = C.canonical


class Refused(RuntimeError):
    """A v7 gate refused. Never repaired; reported and stopped."""


class Transient(Refused):
    """E28 (fix pass 7 B): an infrastructure failure, not an answer about the object: a verifier, openssl or child
    process that could not run, timed out or returned unreadable output. Always retryable; never converted into a
    final label (BLOCKED, ABANDONED, INVALID) by any gate."""


# ---------------------------------------------------------------- E28 (fix pass 7 A): atomic, resumable writes
def discard_dir(d):
    """E32 (fix pass 8 B): remove a staging directory crash-safely: first one atomic rename to a dot-named
    ``.done-<name>-<ns>`` sibling (never scanned, never read back), then delete it. A kill during the delete leaves
    only a ``.done-*`` leftover (swept by sweep_done); the staging name itself vanishes in one step."""
    d = Path(d)
    if d.exists():
        t = d.with_name(f".done-{d.name.lstrip('.')}-{time.time_ns()}")
        os.rename(d, t)
        _fsync_dir(d.parent)
    sweep_done(d.parent)


def sweep_done(parent):
    """Delete ``.done-*`` leftovers of discard_dir in ``parent`` (dead staging; harmless if a kill repeats)."""
    import shutil  # noqa: PLC0415
    for t in sorted(Path(parent).glob(".done-*")) if Path(parent).is_dir() else ():
        shutil.rmtree(t, ignore_errors=True)


def _fsync_dir(d):
    try:
        fd = os.open(str(d), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def atomic_write(path, data, *, exclusive=False):
    """The one writer helper: ``data`` goes to a temp file in the same directory (``.<name>.tmp-*``: dot-named, so no
    directory scan counts it), is fsynced, then published in one step: ``os.replace`` (derived files), or, with
    ``exclusive``, ``os.link`` (FileExistsError if ``path`` exists: exclusive create). A kill leaves either nothing or
    the complete file; a stale temp file is ignored."""
    import tempfile
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = data.encode() if isinstance(data, str) else bytes(data)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if exclusive:
            os.link(tmp, path)
        else:
            os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    _fsync_dir(path.parent)
    return sha256_bytes(data)


def write_once(path, data):
    """Exclusive create with idempotent retry: absent -> written (True); present with the same bytes -> nothing to do
    (False); present with different bytes -> Refused (never rewritten)."""
    path = Path(path)
    data = data.encode() if isinstance(data, str) else bytes(data)
    for _ in range(2):
        if path.exists():
            if path.read_bytes() != data:
                raise Refused(f"{path.name} exists with different bytes (never rewritten)")
            return False
        try:
            atomic_write(path, data, exclusive=True)
            return True
        except FileExistsError:
            continue
    raise Refused(f"{path.name}: concurrent writers")


def protocol_files(d):
    """The non-hidden regular files of a directory (temp, staging and quarantined files are dot-named)."""
    d = Path(d)
    return sorted(p for p in d.iterdir() if p.is_file() and not p.name.startswith(".")) if d.is_dir() else []


def utc(t=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def json_sha256(v):
    return sha256_bytes(canonical(v).encode())


def rel(p, base=None):
    """O-relative path (``base`` overrides O, used by tmp worlds); never absolute."""
    return os.path.relpath(Path(p).resolve(), Path(base or O).resolve())


def absolute_paths(obj, path=""):
    """Every string in ``obj`` that looks like an absolute path (records and board must be O-relative)."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += absolute_paths(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += absolute_paths(v, f"{path}[{i}]")
    elif isinstance(obj, str) and (obj.startswith("/") or obj.startswith("~") or "/Users/" in obj):
        out.append(path)
    return out


# ---------------------------------------------------------------- receipts: canonical JSON + sha256 sidecar
def sidecar(path):
    return Path(path).with_suffix(".sha256")


def write_receipt(path, doc):
    """Write canonical JSON + ``<stem>.sha256`` (``<sha>  <name>`` lines), both atomically (E28). Different existing
    bytes are refused (never rewritten); identical bytes are a resumable retry: the sidecar line is (re)added, so a
    kill between the receipt and its sidecar is completed by running the same step again. Returns the sha256."""
    path = Path(path)
    text = canonical(doc) + "\n"
    sha = sha256_bytes(text.encode())
    try:
        write_once(path, text)
    except Refused:
        raise Refused(f"{path.name} exists with different bytes (a receipt is never rewritten)") from None
    _sidecar_add(path, sha)
    return sha


def complete_receipt(path):
    """E28: bind an existing canonical receipt whose sidecar line is missing (a kill between the atomic receipt write
    and its sidecar). The receipt itself is complete (atomic publish); returns its sha256."""
    path = Path(path)
    raw = path.read_bytes()
    try:
        ok = canonical(json.loads(raw)) + "\n" == raw.decode()
    except ValueError:
        ok = False
    if not ok:
        raise Refused(f"{path.name} is not a canonical receipt")
    sha = sha256_bytes(raw)
    _sidecar_add(path, sha)
    return sha


def _sidecar_add(path, sha, name=None):
    """Add one ``<sha>  <name>`` line (idempotent); the sidecar is replaced atomically (E28). A different sha already
    bound to the same name is refused."""
    side = sidecar(path)
    lines = side.read_text().splitlines() if side.exists() else []
    name = name or Path(path).name
    entry = f"{sha}  {name}"
    if entry in lines:
        return
    if any(ln.split(None, 1)[1:] == [name] for ln in lines if ln.strip()):
        raise Refused(f"{side.name} already binds another {name}")
    atomic_write(side, "\n".join([*lines, entry]) + "\n")


def sidecar_map(path):
    side = sidecar(path)
    if not side.is_file():
        return {}
    return {name: sha for sha, name in (ln.split(None, 1) for ln in side.read_text().splitlines() if ln.strip())}


def read_receipt(path, schema=None):
    """(doc, sha256) of a receipt whose bytes are canonical, whose sidecar binds it and whose schema matches."""
    path = Path(path)
    if not path.is_file():
        raise Refused(f"{path.name} missing")
    raw = path.read_text()
    sha = sha256_bytes(raw.encode())
    if sidecar_map(path).get(path.name) != sha:
        raise Refused(f"{sidecar(path).name} does not bind {path.name}")
    try:
        doc = json.loads(raw)
    except ValueError:
        raise Refused(f"{path.name} is not JSON") from None
    if canonical(doc) + "\n" != raw:
        raise Refused(f"{path.name} is not canonical JSON")
    if schema and doc.get("schema") != schema:
        raise Refused(f"{path.name} schema {doc.get('schema')!r} != {schema!r}")
    return doc, sha


# ---------------------------------------------------------------- bound code (R0 code_sha256, step-C manifest, gates)
# v6 code the v7 runners/scorers/holdout binding execute by import (O2/O3): every module in these dirs is bound.
V6_EXECUTED_DIRS = tuple(O / "v6" / d for d in ("lib", "harness/lib", "harness/run", "run", "controls"))


def bound_code():
    """{O-relative path: sha256} of every v7 harness/declarations/selection/lib/holdout module (+ the declared runner
    diffs ``*.v7.diff``; every v6 module the runners/scorers execute, V6_EXECUTED_DIRS; v7/lib/h1_host.py is a link hashed as its v6 target bytes) and the reused v6/v6.1 files."""
    dirs = (HARNESS, V7 / "declarations", V7 / "selection", V7 / "lib", V7 / "holdout" / "lib",
            *V6_EXECUTED_DIRS)
    files = sorted(p for d in dirs if d.is_dir() for pat in ("*.py", "*.v7.diff") for p in d.rglob(pat)
                   if "__pycache__" not in p.parts)
    out = {rel(p): sha256_file(p) for p in files}
    out.update({rel(p): sha256_file(p) for p in REUSED.values()})
    return dict(sorted(out.items()))


def code_changes(recorded, now=None, allow=()):
    """Paths whose sha differs between ``recorded`` and ``now`` (default: the current bound code), minus ``allow``."""
    now = bound_code() if now is None else now
    return sorted(k for k in set(recorded) | set(now) if recorded.get(k) != now.get(k) and k not in set(allow))


# v6-pinned modules outside bound_code() that bound v6 code loads by its own sha checks (declared; item 10)
V6_PINNED = {}


def loaded_code_problems(r0doc, modules=None):
    """Item 10 (fix pass 3): every loaded module whose file is under O must be bound by R0 with its current bytes:
    R0 code_sha256, admission_code_sha256, a ``*.py`` of inputs_sha256 (v6/preh2 code) or V6_PINNED. A sidecar
    module that R0 does not bind -> a problem."""
    allowed = {(k, v) for d in (r0doc.get("code_sha256"), r0doc.get("admission_code_sha256"),
                                {k: v for k, v in (r0doc.get("inputs_sha256") or {}).items() if k.endswith(".py")},
                                V6_PINNED) for k, v in (d or {}).items()}
    o, out = O.resolve(), set()
    for name, m in list((modules if modules is not None else sys.modules).items()):
        f = getattr(m, "__file__", None)
        if not isinstance(f, str) or not Path(f).is_absolute():      # builtins / frozen / relative (torch._ops)
            continue
        q = Path(f).resolve()
        if q.is_relative_to(o) and (rel(q), sha256_file(q)) not in allowed:
            out.add(f"{name}: {rel(q)}")
    return sorted(out)


def environment():
    """python/torch/numpy/scipy versions of the running interpreter (R0 ``environment``)."""
    import importlib.metadata as md
    import platform
    out = dict(python=platform.python_version())
    for d in NUMERIC_DISTS:
        try:
            out[d] = md.version(d)
        except md.PackageNotFoundError:
            out[d] = None
    return out


def environment_files():
    """E23 (fix pass 5 item 10): sha256 of the running interpreter binary and, per numeric dist (torch/numpy/scipy)
    and per media dist (matplotlib, Pillow: py.txt pins them by range only; fix pass 6 item 10), of its installed
    RECORD manifest (the wheel's per-file hashes) and its package ``__init__.py``. R0 pins these; inputs_problems
    re-hashes them at every gate and child start, so a different version in the range is refused."""
    import importlib.metadata as md
    out = {"interpreter": sha256_file(Path(sys.executable).resolve())}
    for d, pkg in ENV_DISTS:
        try:
            dist = md.distribution(d)
        except md.PackageNotFoundError:
            out[f"{d}/RECORD"] = None
            continue
        rec, init = Path(getattr(dist, "_path", "")) / "RECORD", Path(dist.locate_file(f"{pkg}/__init__.py"))
        out[f"{d}/RECORD"] = sha256_file(rec) if rec.is_file() else None
        out[f"{d}/__init__.py"] = sha256_file(init) if init.is_file() else None
    return dict(sorted(out.items()))


def interpreter():
    """argv prefix of the pinned interpreter for every child (v6/py.txt, split without a shell; fix pass 4 item 5),
    forced offline (fix pass 6 item 10: ``UV_OFFLINE=1`` after ``env`` and ``--offline`` after ``uv run``, as
    v7/py.sh does; the v6 line itself has neither). No py.txt -> Refused (never ``sys.executable``)."""
    import shlex
    if not PY_TXT.is_file():
        raise Refused(f"no pinned interpreter ({rel(PY_TXT)} missing)")
    argv = shlex.split(PY_TXT.read_text())
    if argv[:1] != ["env"] or "run" not in argv:
        raise Refused(f"{rel(PY_TXT)} is not an 'env ... uv run ...' line")
    argv.insert(1, "UV_OFFLINE=1")
    argv.insert(argv.index("run") + 1, "--offline")
    return argv


def inputs_problems(r0doc, *, root=None, cafile=TSA_CA):
    """Fix pass 4 item 5: every R0 ``inputs_sha256`` entry (O-relative path under ``root``) re-hashed; the TSA trust
    anchor in use is R0's ``tsa_ca_sha256``; the running interpreter's python/torch/numpy/scipy == R0 ``environment``.
    Run before any token_time (queue) and at every child start (code_guard)."""
    out, root = [], Path(root or O)
    ins = r0doc.get("inputs_sha256") or {}
    if not ins:
        out.append("R0 binds no inputs")
    for k, want in sorted(ins.items()):
        p = root / k
        if not p.is_file():
            out.append(f"input {k} missing")
        elif sha256_file(p) != want:
            out.append(f"input {k} changed since R0")
    if not cafile or not Path(cafile).is_file() or sha256_file(cafile) != r0doc.get("tsa_ca_sha256"):
        out.append("the TSA trust anchor in use is not R0's tsa_ca_sha256")
    env = r0doc.get("environment") or {}
    now = environment()
    if not env or any(env.get(k) != now.get(k) for k in ("python", *NUMERIC_DISTS)):
        out.append(f"environment {now} != R0 {env}")
    pinned, files = r0doc.get("environment_files") or {}, environment_files()
    if not pinned or files != pinned:
        out.append(f"interpreter/numeric-stack files differ from R0 environment_files "
                   f"{sorted(k for k in set(pinned) | set(files) if pinned.get(k) != files.get(k))}")
    return out


def code_guard(rule_receipt, modules=None, *, root=None, cafile=TSA_CA):
    """Children (scorers, floor wrapper, holdout binding) refuse unless the bound code equals R0's (except R0's
    post-R0 allowlist), every loaded module under O is bound (loaded_code_problems) and R0's inputs, TSA anchor and
    environment still hold (inputs_problems). Returns the R0 sha."""
    doc, sha = read_receipt(rule_receipt, "v7-rule-receipt-v1")
    changed = code_changes(doc.get("code_sha256") or {}, allow=doc.get("post_r0_allowlist", ()))
    loaded = loaded_code_problems(doc, modules)
    ins = inputs_problems(doc, root=root, cafile=cafile)
    if changed or loaded or ins:
        raise Refused(f"code guard: bound code changed since R0 {changed[:8]}; unbound loaded modules {loaded[:8]}; "
                      f"inputs {ins[:8]}")
    return sha


# ---------------------------------------------------------------- run lock, deterministic errors
DETERMINISTIC = (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, AssertionError, AttributeError)
# E41: a scoring exception of these types is a function of the cell's bytes: the cell is INVALID. Any other exception
# (resource, environment, I/O) is Transient, in every scorer (E52).

LAUNCH_FD = "V7_LAUNCH_FD"
_RUN_LOCKS = []                      # fds of the held run locks: open until this process exits


def run_lock(out):
    """E48: the RUNNER's POSIX record lock (dot-named sibling of the out dir)."""
    return Path(out).with_name(f".{Path(out).name}.run.lock")


def hold_run_lock(out):
    """E48 (fix pass 10): the runner process (holdout_v7 run, floor_v7 main) takes its own run lock first thing, then
    closes its copy of the queue's launch flock, so its liveness is its own: not uv's (its parent), not a queue's, not
    a grandchild's (a POSIX lock is not inherited by a fork). Held until this process exits; the fd is never closed
    (closing ANY fd of the file in this process would release the lock, so nothing else here opens it). Without the
    out dir's parent (the queue creates it) there is no launch to protect. Refused if another runner holds it."""
    import fcntl
    if Path(out).parent.is_dir():
        fd = os.open(run_lock(out), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            raise Refused(f"another runner of {Path(out).name} is still running (run lock held)") from None
        _RUN_LOCKS.append(fd)
    launch = os.environ.pop(LAUNCH_FD, None)
    if launch is not None:
        with contextlib.suppress(OSError):
            os.close(int(launch))


def child_lock(out):
    """E33: the per-attempt LAUNCH lock (flock; dot-named sibling of the out dir, never scanned). Taken by the queue in
    _launch and inherited by the child until the runner holds its own run lock (E48, hold_run_lock)."""
    return Path(out).with_name(f".{Path(out).name}.child.lock")


def child_live(out):
    """True while the launch flock (queue -> runner hand-over) or the runner's own run lock is held: liveness is the
    runner process's, never a queue pid, the uv parent or a grandchild (E33, E48)."""
    import fcntl  # noqa: PLC0415
    p = child_lock(out)
    if p.exists():
        with open(p, "a") as fh:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    q = run_lock(out)
    if q.exists():
        with open(q, "a") as fh:
            try:
                fcntl.lockf(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.lockf(fh.fileno(), fcntl.LOCK_UN)
    return False


# ---------------------------------------------------------------- tailable JSONL logs
class JLog:
    """One JSON object per line, flushed per event: ``tail -f v7/logs/<name>.log``."""

    def __init__(self, path, clean=None):
        self.path = Path(path)
        self.clean = clean or (lambda v: v)

    def __call__(self, event, **kw):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(dict(utc=utc(), event=event, **{k: self.clean(v) for k, v in kw.items()}), sort_keys=True,
                          default=str)
        with open(self.path, "a") as f:
            f.write(line + "\n")
            f.flush()
        return line


# ---------------------------------------------------------------- protected trees and spent ledgers
def tree_state(roots=PROTECTED, extra=()):
    """{O-relative path: (size, mtime_ns)} of every file under ``roots`` plus sha256 of the spent ledgers and ``extra``
    (cheap stat listing; ledgers by content)."""
    out = {}
    for r in roots:
        r = Path(r)
        if r.is_dir():
            for p in r.rglob("*"):
                if p.is_file() or p.is_symlink():
                    st = p.lstat()
                    out[rel(p)] = (st.st_size, st.st_mtime_ns)
    for p in (*SPENT_LEDGERS, *extra):
        p = Path(p)
        out["sha:" + rel(p)] = sha256_file(p) if p.is_file() else None
    return out


def tree_changes(before, after):
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def module_map(modules=None):
    """{module name: O-relative file} of loaded modules under O (fresh-process import-order controls)."""
    out = {}
    for n, m in list((modules or sys.modules).items()):
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().is_relative_to(O.resolve()):
            out[n] = rel(f)
    return out


def barrier_problems(modules=None):
    """Information barrier: no H1 law/host module and nothing from v3/v4/v5 may be loaded by v7 code."""
    bad = []
    for n, f in module_map(modules).items():
        if any(s in n for s in ("line3", "h1_host", "h1tests")) or f.split("/")[0] in ("v3", "v4", "v5"):
            bad.append(f"{n}: {f}")
    return bad

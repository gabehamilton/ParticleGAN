"""Policy v4 shared constants and helpers (competent-baseline next selection, outside Git, no checkout edits).

Binding sources: placement/design/DECISION.md section 4, placement/design/OWNER-DECISIONS-placement-2026-12-16.md
(D3-D6), placement/design/BUILD-BRIEF.md (Track 2), v4/SPEC-B.md.

Changes from v3/lib/common.py (SPEC-B section 1):
  * The execution checkout is DECLARED, not hard-coded (v3 README known gap 1). ``MASTER``/``MASTER_COMMIT`` come from
    the v4 policy (``checkouts.candidate``: worktree, 40-hex commit, source digest) and ``ensure_master_on_path``
    verifies, once per process and before anything is imported from it: ``git rev-parse HEAD`` equals the declared
    commit, the tree is clean (``git status --porcelain`` empty, untracked files included), the source digest of
    particlegan/, benchmarks/toy_audit/ and experiments/forge/ equals the declared one, and ``particlegan.__file__``
    resolves inside the checkout. Any failure raises CheckoutError; nothing falls back to another checkout.
  * Review fix (root of trust): the policy path is fixed (no environment override) and the policy is used only if the
    bound step-B manifest (declarations/step-B/manifest.json + manifest.sha256) records its sha256 in ``files`` and its
    ``build`` block equals the policy's ``checkouts.candidate``. ``freeze_chain`` binds step B to step C after the
    freeze and re-hashes the step-B files and the bound harness code.
  * ``V3`` names the harness root (this v4 directory) so the runners copied byte-for-byte from v3 (their sha256 is the
    runner_sha256 their frozen cards bind) write runs/ and logs/ here. The read-only v3 archive is ``V3_ARCHIVE``.
  * The proxy identity ``api-line1d-proxy-exact`` (D5) is added; carried v3 cells keep their source label 03ab6ad13.
Import this module from every v4 file instead of re-declaring paths, identity ids or hashing.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]                   # .../competent-baseline/v4
V4 = ROOT
V3 = ROOT       # harness root under its v3 name: byte-identical v3 runners read common.V3 / "runs" and / "logs"
O = ROOT.parent                                              # .../competent-baseline
V3_ARCHIVE = O / "v3"                                        # read-only archive (carried cells, records, manifests)
POLICY_PATH = O / "policy" / "policy-calibrated-v4.json"     # written once by declarations/make_declarations.py
POLICY_SCHEMA = "competent-baseline-policy-v4"
DECL_DIR = V4 / "declarations"                               # step-C manifest (cards)
STEP_B_DIR = DECL_DIR / "step-B"                             # step-B manifest (policy, candidates, carried, anchors)
MANIFEST_SCHEMA_V4 = "competent-baseline-v4-manifest-v1"
DEFAULT_RECIPE_EXPECTED = "unified_v20"

# Identity ids. ring8/g1d/H1 unchanged from v3 (their cards are copied byte for byte); the proxy is new (D5).
ID_R8A = "api-ring8-acquire-exact"        # gating selection identity, pure-atom cohort, exact scoring
ID_R8H = "api-ring8-hold-exact"           # stability only (non-gating), pure-atom cohort, exact scoring
ID_G1D = "api-gaussian1d-acquisition-v3"  # gating selection identity, continuous cohort, sampled scoring
ID_H1 = "api-line3-shapes-exact"          # competent-baseline confirmation stage (never a Forge "holdout")
ID_PROXY = "api-line1d-proxy-exact"       # D5: gating proxy 1-D zero-sigma table identity (law differs from H1)
MASTER_CASE = {ID_R8A: "api-ring8-acquire", ID_R8H: "api-ring8-hold", ID_G1D: "api-gaussian1d-acquisition"}

ROWS = 256                     # declared table rows for every pure-atom identity
CHECKS = 24                    # post-update metric observations
TERMINAL = 5                   # sustained window (last 5 checks)
SEED = 0                       # protocol seed
TABLE_DTYPE = "<f4"            # tables are hashed as little-endian float32 C-order bytes

# Carried v3 cells keep their original source label (DECISION section 4.1); they are never executed in v4.
CARRIED_SOURCE_COMMIT = "03ab6ad137bbc519f9ebe3217d55690718a15888"
CARRIED_SOURCE_LABEL = "03ab6ad13"
SOURCE_DIRS = ("particlegan", "benchmarks/toy_audit", "experiments/forge")   # bytes bound by the source digest


class CheckoutError(RuntimeError):
    """The declared execution checkout is missing, unverified or not the one being imported (never repaired)."""


# ---------------------------------------------------------------- declared checkout (policy)
MASTER = None              # Path of the declared execution checkout (candidate commit) or None before the freeze
MASTER_COMMIT = None       # 9-character source label written into cells (v3: "03ab6ad13")
MASTER_COMMIT_FULL = None  # 40-hex commit
MASTER_SOURCE_SHA256 = None
_VERIFIED = None           # verification report once ensure_master_on_path succeeded in this process
_POLICY_ERROR = None       # why the policy on disk was not used (raised by ensure_master_on_path)


def load_policy(path=None):
    """The v4 policy document (schema checked) or raise CheckoutError."""
    path = Path(path) if path else POLICY_PATH
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise CheckoutError(f"v4 policy unreadable at {path}: {type(error).__name__}: {error}") from None
    if not isinstance(doc, dict) or doc.get("schema") != POLICY_SCHEMA:
        raise CheckoutError(f"{path}: schema {doc.get('schema') if isinstance(doc, dict) else None!r} != "
                            f"{POLICY_SCHEMA!r}")
    return doc


def declared_checkout(policy):
    """(worktree Path, 40-hex commit, source sha256) of policy['checkouts']['candidate']; raises CheckoutError."""
    entry = ((policy or {}).get("checkouts") or {}).get("candidate") or {}
    tree, commit, source = entry.get("worktree"), entry.get("commit"), entry.get("source_sha256")
    if not (isinstance(tree, str) and tree and isinstance(commit, str) and len(commit) == 40
            and all(c in "0123456789abcdef" for c in commit) and isinstance(source, str) and len(source) == 64):
        raise CheckoutError("policy checkouts.candidate needs worktree, a 40-hex commit and a 64-hex source_sha256")
    return Path(tree), commit, source


def configure(worktree, commit, source_sha256):
    """Declare the execution checkout for this process (from the policy, or make_declarations before it exists).
    Verification happens in ensure_master_on_path; a configured checkout cannot be swapped after verification."""
    global MASTER, MASTER_COMMIT, MASTER_COMMIT_FULL, MASTER_SOURCE_SHA256, _POLICY_ERROR
    if _VERIFIED is not None and (Path(worktree).resolve() != MASTER or commit != MASTER_COMMIT_FULL):
        raise CheckoutError("the verified checkout of this process cannot be replaced")
    MASTER, MASTER_COMMIT_FULL = Path(worktree).resolve(), str(commit)
    MASTER_COMMIT, MASTER_SOURCE_SHA256, _POLICY_ERROR = MASTER_COMMIT_FULL[:9], source_sha256, None
    return MASTER


def bound_policy_checkout(path=None, step_b=None):
    """declared_checkout of the frozen policy after its root of trust: the bound step-B manifest (``step_b``, default
    declarations/step-B) must record the policy's sha256 in ``files`` and carry a ``build`` block equal to the policy's
    checkouts.candidate (worktree, commit, source_sha256). Raises CheckoutError."""
    path, step_b = Path(path or POLICY_PATH), Path(step_b or STEP_B_DIR)
    policy = load_policy(path)
    checkout = declared_checkout(policy)
    try:
        man, _ = bound_manifest(step_b, MANIFEST_SCHEMA_V4)
    except ManifestError as error:
        raise CheckoutError(f"policy {path} has no root of trust: {error}") from None
    sha = sha256_file(path)
    if man.get("step") != "B" or manifest_entry(man, path) != sha:
        raise CheckoutError(f"policy {path} sha256 {sha[:16]} is not the entry of the step-B manifest {step_b}")
    entry, build = policy["checkouts"]["candidate"], man.get("build") or {}
    keys = ("worktree", "commit", "source_sha256")
    if any(entry.get(k) != build.get(k) for k in keys):
        raise CheckoutError(f"policy checkouts.candidate {[entry.get(k) for k in keys]} != step-B manifest build "
                            f"{[build.get(k) for k in keys]}")
    return checkout


def configure_from_policy(path=None, step_b=None):
    """Declare the checkout of this process from the frozen, step-B-bound policy (at import, with the defaults). A
    missing policy (before the freeze) or an unbound one declares nothing; ensure_master_on_path then refuses with
    the reason. Nothing falls back to another checkout."""
    global MASTER, MASTER_COMMIT, MASTER_COMMIT_FULL, MASTER_SOURCE_SHA256, _POLICY_ERROR
    if _VERIFIED is not None:
        raise CheckoutError("the verified checkout of this process cannot be replaced")
    MASTER = MASTER_COMMIT = MASTER_COMMIT_FULL = MASTER_SOURCE_SHA256 = _POLICY_ERROR = None
    path = Path(path or POLICY_PATH)
    if not path.exists():
        return None
    try:
        return configure(*bound_policy_checkout(path, step_b))
    except CheckoutError as error:
        _POLICY_ERROR = str(error)
        return None


def source_sha256(root):
    """sha256 over sorted 'relative-path sha256' lines of every *.py under SOURCE_DIRS (v3 run_h1.master_source_sha256
    rule, unchanged; read only)."""
    root = Path(root)
    lines = []
    for rel in SOURCE_DIRS:
        for path in sorted((root / rel).rglob("*.py")):
            if "__pycache__" not in path.parts:
                lines.append(f"{path.relative_to(root).as_posix()} {sha256_file(path)}")
    if not lines:
        raise CheckoutError(f"no sources under {root} {SOURCE_DIRS}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _git(root, *args):
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise CheckoutError(f"git {' '.join(args)} failed in {root}: {error}") from None


def verify_checkout(root, commit, source=None):
    """Git-level checks of a declared checkout: HEAD == commit, clean tree (untracked files included), source digest.
    Returns the report dict; raises CheckoutError naming the first failure."""
    root = Path(root).resolve()
    if not (root / "particlegan" / "__init__.py").is_file():
        raise CheckoutError(f"{root} is not a ParticleGAN checkout (no particlegan/__init__.py)")
    head = _git(root, "rev-parse", "HEAD").strip()
    if head != commit:
        raise CheckoutError(f"{root}: HEAD {head} != declared commit {commit}")
    dirty = _git(root, "status", "--porcelain", "--untracked-files=normal").strip()
    if dirty:
        raise CheckoutError(f"{root}: tree is not clean: {dirty.splitlines()[:3]}")
    digest = source_sha256(root)
    if source is not None and digest != source:
        raise CheckoutError(f"{root}: source digest {digest} != declared {source}")
    return dict(worktree=str(root), commit=head, clean=True, source_sha256=digest)


def check_import_root(root):
    """particlegan must be imported from inside ``root`` (no other installation may shadow the checkout)."""
    import particlegan
    where = Path(particlegan.__file__).resolve()
    if not where.is_relative_to(Path(root).resolve()):
        raise CheckoutError(f"particlegan imported from {where}, outside the declared checkout {root}")
    return str(where)


def ensure_master_on_path():
    """Put the declared, verified checkout first on sys.path (benchmarks/, lib/, experiments/ live there). Verifies
    once per process (see module docstring); raises CheckoutError before the freeze or on any mismatch."""
    global _VERIFIED
    if MASTER is None:
        raise CheckoutError(_POLICY_ERROR or f"no declared execution checkout: the v4 policy {POLICY_PATH} does not "
                            "exist (run declarations/make_declarations.py at the freeze) and none was configured")
    p = str(MASTER)
    if _VERIFIED is None:
        report = verify_checkout(MASTER, MASTER_COMMIT_FULL, MASTER_SOURCE_SHA256)
        if "particlegan" in sys.modules:
            report["particlegan_file"] = check_import_root(MASTER)
        if p not in sys.path:
            sys.path.insert(0, p)
        report["particlegan_file"] = check_import_root(MASTER)
        _VERIFIED = report
    elif p not in sys.path:
        sys.path.insert(0, p)
    return p


def verified():
    """The verification report of this process (None until ensure_master_on_path succeeded)."""
    return None if _VERIFIED is None else dict(_VERIFIED)


# One module instance whether imported as `common` or `lib.common` (v3 runners use both spellings): the declared
# checkout and its verification are per process, never per spelling.
sys.modules.setdefault("common", sys.modules[__name__])
sys.modules.setdefault("lib.common", sys.modules[__name__])


# ---------------------------------------------------------------- hashing / json (unchanged from v3)
def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def table_bytes(table) -> bytes:
    a = np.ascontiguousarray(np.asarray(table), dtype=TABLE_DTYPE)
    return a.tobytes(order="C")


def table_sha256(table) -> str:
    """Hash of a served table (P x d) as float32 C-order bytes, plus its shape, so (256,1) != (128,2)."""
    a = np.asarray(table)
    h = hashlib.sha256(json.dumps(list(a.shape)).encode())
    h.update(table_bytes(a))
    return h.hexdigest()


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def json_sha256(value) -> str:
    return sha256_bytes(canonical_json(value).encode())


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, allow_nan=False) + "\n")
    os.replace(tmp, path)
    return sha256_file(path)


def finite(x) -> bool:
    return isinstance(x, (int, float)) and math.isfinite(x)


# ---------------------------------------------------------------- sha-bound manifests (v4 gap fix 2)
class ManifestError(ValueError):
    """A manifest that is missing, unbound by its .sha256 line, of the wrong schema, or that does not bind a file."""


def bound_manifest(directory, schema=None):
    """(manifest dict, sha256) of <directory>/manifest.json, which <directory>/manifest.sha256 ("<sha256>  manifest.json")
    must bind; ``schema`` (if given) must match. Raises ManifestError."""
    directory = Path(directory)
    mp, sp = directory / "manifest.json", directory / "manifest.sha256"
    if not mp.is_file() or not sp.is_file():
        raise ManifestError(f"{directory}: manifest.json / manifest.sha256 missing")
    sha = sha256_file(mp)
    line = sp.read_text().split()
    if line != [sha, "manifest.json"]:
        raise ManifestError(f"{sp} does not bind manifest.json (sha256 {sha[:16]})")
    try:
        doc = json.loads(mp.read_text())
    except ValueError as error:
        raise ManifestError(f"{mp} unreadable: {error}") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("files"), dict):
        raise ManifestError(f"{mp}: no files map")
    if schema is not None and doc.get("schema") != schema:
        raise ManifestError(f"{mp}: schema {doc.get('schema')!r} != {schema!r}")
    return doc, sha


def manifest_entry(doc, path):
    """The sha256 a manifest's files map records for ``path`` (keys are relative to O), or None."""
    path = Path(path).resolve()
    for key, value in doc.get("files", {}).items():
        if (O / key).resolve() == path:
            return value
    return None


def require_bound_file(path, directory, schema=None):
    """sha256 of ``path`` after checking that the bound manifest in ``directory`` records exactly that sha."""
    doc, man_sha = bound_manifest(directory, schema)
    sha = sha256_file(path)
    recorded = manifest_entry(doc, path)
    if recorded != sha:
        raise ManifestError(f"{path}: sha256 {sha[:16]} is not the manifest entry {str(recorded)[:16]} "
                            f"({Path(directory) / 'manifest.json'})")
    return sha, man_sha


def freeze_chain(decl_dir=None, step_b=None):
    """(step-C manifest, its sha, step-B sha) after checking the post-freeze chain (review fix): the bound step-C
    manifest in ``decl_dir`` records the sha256 of the bound step-B manifest (``step_b``, default decl_dir/step-B),
    every step-B ``files`` entry still has its sha256 (policy, candidates, carried, anchors, card copies), and every
    step-C ``bound_code`` file still has its sha256 (no harness code, evaluator or scorer changed after the
    thresholds were frozen). Raises ManifestError naming the first break."""
    decl_dir = Path(decl_dir or DECL_DIR)
    c, c_sha = bound_manifest(decl_dir, MANIFEST_SCHEMA_V4)
    b, b_sha = bound_manifest(Path(step_b or decl_dir / "step-B"), MANIFEST_SCHEMA_V4)
    if c.get("step") != "C" or b.get("step") != "B":
        raise ManifestError(f"freeze chain: steps {c.get('step')!r}/{b.get('step')!r} != 'C'/'B'")
    if c.get("step_b_manifest_sha256") != b_sha:
        raise ManifestError(f"freeze chain: step-C records step-B manifest {str(c.get('step_b_manifest_sha256'))[:16]}, "
                            f"the bound step-B manifest is {b_sha[:16]}")
    for what, entries in (("step-B file", b["files"]), ("bound code", c.get("bound_code") or {})):
        for key, sha in entries.items():
            if not (O / key).is_file() or sha256_file(O / key) != sha:
                raise ManifestError(f"freeze chain: {what} {key} changed after the freeze (or missing)")
    return c, c_sha, b_sha


configure_from_policy()     # at import: the frozen, bound policy (or nothing before the freeze)


# Outcome labels (AGENTS.md: keep numerical FAIL distinct from everything else). Unchanged from v3.
OUTCOMES = ("PASS", "FAIL", "BLOCKED", "INELIGIBLE", "ERROR", "INVALID", "INCOMPLETE", "TIMEOUT", "NOT_MEASURED",
            "PREREQ_FAIL", "DIVERGED")
NUMERICAL_FAIL_STATUSES = ("DIVERGED",)   # non-COMPLETE cell statuses that are numerical FAILs

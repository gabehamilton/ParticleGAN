"""Policy v3 shared constants and helpers (competent-baseline, outside Git, no master edits).

Binding sources: design/OWNER-RULINGS-2026-12-15.md, design/OWNER-DECISIONS-v3-2026-12-15.md, v3/SPEC-A.md.
Import this module from every v3 file instead of re-declaring paths, identity ids or hashing.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

V3 = Path(__file__).resolve().parents[1]                     # .../competent-baseline/v3
O = V3.parent                                                # .../competent-baseline
W = Path("/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work")
MASTER = W / "wt-master-0181"                                # detached at origin/master 03ab6ad13 (ParticleGAN 0.18.1)
MASTER_COMMIT = "03ab6ad13"
DEFAULT_RECIPE_EXPECTED = "unified_v20"

# Identity ids (D7, D1). Toy-audit identities outside the Forge board.
ID_R8A = "api-ring8-acquire-exact"        # gating selection identity, pure-atom cohort, exact scoring
ID_R8H = "api-ring8-hold-exact"           # stability only (non-gating), pure-atom cohort, exact scoring
ID_G1D = "api-gaussian1d-acquisition-v3"  # gating selection identity, continuous cohort, sampled scoring
ID_H1 = "api-line3-shapes-exact"          # competent-baseline confirmation stage (never a Forge "holdout")
MASTER_CASE = {ID_R8A: "api-ring8-acquire", ID_R8H: "api-ring8-hold", ID_G1D: "api-gaussian1d-acquisition"}

ROWS = 256                     # declared table rows for every pure-atom identity
CHECKS = 24                    # post-update metric observations
TERMINAL = 5                   # sustained window (last 5 checks)
SEED = 0                       # protocol seed
TABLE_DTYPE = "<f4"            # tables are hashed as little-endian float32 C-order bytes


def ensure_master_on_path():
    """Put the master 0.18.1 worktree first on sys.path (benchmarks/, lib/, experiments/ live there)."""
    p = str(MASTER)
    if p not in sys.path:
        sys.path.insert(0, p)
    return p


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


# Outcome labels (AGENTS.md: keep numerical FAIL distinct from everything else).
# DIVERGED (amendment B-0) is a numerical FAIL: at a protocol check the served output the identity scores held a
# non-finite value with every served-law pin verified, and the host (or the runner) stopped on it. A NaN can never
# pass validity (SPEC-A 2), so the deterministic seed-0 run's terminal window can never PASS.
OUTCOMES = ("PASS", "FAIL", "BLOCKED", "INELIGIBLE", "ERROR", "INVALID", "INCOMPLETE", "TIMEOUT", "NOT_MEASURED",
            "PREREQ_FAIL", "DIVERGED")
NUMERICAL_FAIL_STATUSES = ("DIVERGED",)   # non-COMPLETE cell statuses that are numerical FAILs

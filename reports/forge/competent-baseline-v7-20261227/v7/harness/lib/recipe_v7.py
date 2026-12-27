"""recipe_v7 (SPEC-v7 §2.2, review fix 1, 8, 13): recipe_dict_sha256 by the v6 census rule, git facts, consumption keys.

Census rule (v6 ``preh2_draw.resolve``/``check_r4``, the v5 rule): sha256 of canonical JSON (sort_keys, no NaN,
(",", ":")) of the JSON round-trip of ``get_recipe(name).to_dict()``, resolved in a FRESH process whose ``particlegan``
is imported from the checkout (refused otherwise), with the checkout's HEAD equal to the FC commit and a clean tree.
Git dates are recorded, never trusted (the RFC 3161 token is the only time evidence).

Host-owned keys: task hosts pass these when they resolve a recipe (observed on every archived v6 r4 host receipt:
batch_size, num_particles, total_steps, z_dim; G1D also prior_kind, standardize). A cell's host receipt recipe is bound
to FC by ``core_sha256`` = the census dict without these keys; batch_size is checked against the frozen stream
contract separately.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import v7_layout as L

Refused = L.Refused
CENSUS_RULE = "json_sha256(json round-trip of get_recipe(name).to_dict()) in a fresh process on the FC checkout (v5/v6)"
HOST_KEYS = ("batch_size", "num_particles", "prior_kind", "standardize", "total_steps", "z_dim")
CONSUMPTION_PATTERNS = ("batch", "seed", "iter", "shuffle", "sample")
RESOLVE = r"""
import json, sys
repo, names = sys.argv[1], json.loads(sys.argv[2])
sys.path.insert(0, repo)
import particlegan
from particlegan import get_recipe
rt = lambda d: json.loads(json.dumps(d))
print(json.dumps(dict(file=particlegan.__file__, recipes={n: rt(get_recipe(n).to_dict()) for n in names})))
"""


def git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {p.stderr.strip()[:300]}")
    return p.stdout.strip()


def checkout_facts(repo, commit):
    """HEAD == commit and a clean tree, else Refused. Dates recorded, not trusted."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit or ""):
        raise Refused(f"commit {commit!r} is not a 40-hex commit")
    if git(repo, "rev-parse", "HEAD") != commit:
        raise Refused(f"checkout HEAD is not the FC commit {commit[:12]}")
    if git(repo, "status", "--porcelain"):
        raise Refused("checkout is dirty")
    return dict(commit=commit, tree=git(repo, "rev-parse", f"{commit}^{{tree}}"),
                committer_unix=int(git(repo, "show", "-s", "--format=%ct", commit)),
                author_unix=int(git(repo, "show", "-s", "--format=%at", commit)),
                note="git dates recorded, not trusted")


def core(d):
    return {k: v for k, v in d.items() if k not in HOST_KEYS}


def core_sha256(d):
    return L.json_sha256(core(d))


def consumption_keys(d):
    return sorted(k for k in d if any(p in k.lower() for p in CONSUMPTION_PATTERNS))


def resolve(repo, commit, names):
    """{git, rule, recipes: {name: {recipe_dict_sha256, recipe_core_sha256, resolved}}} by the census rule."""
    facts = checkout_facts(repo, commit)
    env = dict(os.environ, PYTHONPATH=str(Path(repo).resolve()), PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([*L.interpreter(), "-c", RESOLVE, str(Path(repo).resolve()), json.dumps(list(names))],
                       capture_output=True, text=True, timeout=600, env=env, cwd=str(repo))
    if p.returncode != 0:
        raise Refused(f"fresh-process recipe resolution failed: {p.stderr.strip()[-400:]}")
    out = json.loads(p.stdout.strip().splitlines()[-1])
    if not Path(out["file"]).resolve().is_relative_to(Path(repo).resolve()):
        raise Refused(f"particlegan resolved from {out['file']}, not the FC checkout")
    recipes = {n: dict(recipe_dict_sha256=L.json_sha256(d), recipe_core_sha256=core_sha256(d), resolved=d)
               for n, d in out["recipes"].items()}
    return dict(git=facts, rule=CENSUS_RULE, recipes=recipes)


def census_problems(fc, resolved):
    """FC rows (candidates + r4) whose census sha or core sha differ from a fresh resolution."""
    rows = [*fc["candidates"], fc["calibration_reference"]]
    out = []
    for c in rows:
        r = resolved["recipes"].get(c["name"])
        if r is None or r["recipe_dict_sha256"] != c["recipe_dict_sha256"] \
                or r["recipe_core_sha256"] != c.get("recipe_core_sha256"):
            out.append(f"{c['name']}: recipe_dict_sha256 does not resolve to the FC value at {fc['checkout']['commit'][:12]}")
    return out

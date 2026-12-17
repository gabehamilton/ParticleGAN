"""v5 wrapper of the byte-identical proxy runner run/run_proxy.py (SPEC-v5 section 11 D1; critique I8).

    python -B run/run_proxy_v5.py --recipe NAME --out DIR [--log NAME]     # tail -f v5/logs/<NAME>.log

run_proxy.py hard-codes the v4 manifest schema and reads its own declarations dir, and editing it would break the
card's host.runner_sha256. This wrapper refuses unless:
  * the bound v5 policy declares the checkout (common.bound_policy_checkout) at V5_COMMIT and this process verified it
    (common.ensure_master_on_path), with particlegan imported from inside it (no stage-P fallback, D5);
  * the v5 freeze chain holds (common.freeze_chain) and the bound step-B carried.json records the v4 step-C manifest
    sha that O/v4/declarations/manifest.json has now;
  * the v4 proxy card bytes equal the v5 step-C-bound copy (v5/declarations/api-line1d-proxy-exact.json).
It then calls run_proxy.run(card=O/v4/declarations/api-line1d-proxy-exact.json, manifest_dir=O/v4/declarations, ...):
the manifest that genuinely binds these card bytes, so the cell records manifest_sha256 = the v4 step-C sha as the
carried v4 PX cells do (they differ only in checkout_commit and in runner.common_sha256, which the scorer never reads).

run_proxy imports run_h1 for media_dependencies and diverged_evidence. In v5 that name would resolve to the changed
v5 H1 runner, so ``sys.modules["run_h1"]`` is pre-seeded with a shim holding run_preh1's verbatim copies of the v4
functions (tested equal to v4/run/run_h1.py's source); the real run_h1 is never imported here. After the run the
wrapper writes v5-wrapper.json beside cell.json (wrapper, runner, shim and manifest shas; not read by the scorer).
"""
from __future__ import annotations

import argparse
import json
import sys
import types
from pathlib import Path

sys.dont_write_bytecode = True
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

V5_COMMIT = "db0d8cd532ef845076cd5a343724a823ad703f6a"
V4_DECL = common.V4_ARCHIVE / "declarations"
V4_CARD = V4_DECL / f"{common.ID_PROXY}.json"
V5_CARD = common.DECL_DIR / f"{common.ID_PROXY}.json"
WRAPPER_SCHEMA = "v5-proxy-wrapper-v1"


class ProxyV5Refused(RuntimeError):
    """The v5 proxy wrapper refused before anything was created."""


def preflight(policy=None, step_b=None, decl_dir=None, v4_decl=None):
    """Checks above (nothing written). Returns {commit, v5_step_c_sha256, v4_step_c_sha256, card_sha256}."""
    try:
        _, commit, _ = common.bound_policy_checkout(policy, step_b)
    except common.CheckoutError as error:
        raise ProxyV5Refused(f"no bound v5 policy: {error}") from None
    if commit != V5_COMMIT:
        raise ProxyV5Refused(f"the bound v5 policy declares {commit}, not {V5_COMMIT}")
    try:
        common.ensure_master_on_path()
    except common.CheckoutError as error:
        raise ProxyV5Refused(f"checkout not verified: {error}") from None
    if common.MASTER_COMMIT_FULL != commit:
        raise ProxyV5Refused(f"this process verified {common.MASTER_COMMIT_FULL}, not the policy commit {commit}")
    try:
        _, c_sha, _ = common.freeze_chain(decl_dir, step_b)
        carried = Path(step_b or common.STEP_B_DIR) / "carried.json"
        common.require_bound_file(carried, carried.parent, common.MANIFEST_SCHEMA)
        _, v4_sha = common.bound_manifest(v4_decl or V4_DECL, common.MANIFEST_SCHEMA_V4)
    except common.ManifestError as error:
        raise ProxyV5Refused(f"v5 freeze chain / v4 manifest: {error}") from None
    bound = (json.loads(carried.read_text()).get("v4_archive") or {}).get("step_c_manifest_sha256")
    if bound != v4_sha:
        raise ProxyV5Refused(f"the v5 chain binds v4 step-C {str(bound)[:16]}, the v4 manifest is {v4_sha[:16]}")
    card = Path(v4_decl or V4_DECL) / V4_CARD.name
    copy = Path(decl_dir or common.DECL_DIR) / V5_CARD.name
    if not copy.is_file() or common.sha256_file(card) != common.sha256_file(copy):
        raise ProxyV5Refused("the v4 proxy card bytes are not the v5-bound copy")
    return dict(commit=commit, v5_step_c_sha256=c_sha, v4_step_c_sha256=v4_sha, card_sha256=common.sha256_file(card))


def h1_shim():
    """A ``run_h1`` module with only media_dependencies and diverged_evidence (run_preh1's verbatim v4 copies)."""
    import run_preh1
    shim = types.ModuleType("run_h1")
    shim.__doc__ = "v5 shim for run_proxy: run_preh1's verbatim copies of v4/run/run_h1.py functions"
    shim.media_dependencies = run_preh1.media_dependencies
    shim.diverged_evidence = run_preh1.diverged_evidence
    shim.SOURCE = str(Path(run_preh1.__file__).resolve())
    return shim


def install_shim():
    current = sys.modules.get("run_h1")
    if current is not None and getattr(current, "SOURCE", None) is None:
        raise ProxyV5Refused("the H1 runner is already imported in this process; the proxy wrapper refuses")
    if current is None:
        sys.modules["run_h1"] = h1_shim()
    return sys.modules["run_h1"]


def run(out, recipe_name, *, log_name=None):
    checks = preflight()
    shim = install_shim()
    import run_proxy
    cell = run_proxy.run(V4_CARD, out, recipe_name, log_name=log_name, manifest_dir=V4_DECL)
    sidecar = dict(schema=WRAPPER_SCHEMA, wrapper_sha256=common.sha256_file(__file__),
                   run_proxy_sha256=common.sha256_file(run_proxy.__file__),
                   run_h1_shim=dict(source="run/run_preh1.py", sha256=common.sha256_file(shim.SOURCE)),
                   card="v4/declarations/api-line1d-proxy-exact.json", **checks)
    common.write_json(Path(out) / "v5-wrapper.json", sidecar)
    return cell


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--recipe", required=True, help="registered recipe name (explicit; 'auto' refused)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--log", default=None, help="log name under v5/logs/ (default run_proxy__<recipe>)")
    args = parser.parse_args(argv)
    try:
        cell = run(args.out, args.recipe, log_name=args.log)
    except ProxyV5Refused as error:
        print(json.dumps({"event": "refused", "reason": str(error)}), flush=True)
        return 3
    print(json.dumps({"cell": str(args.out / "cell.json"), "status": cell["status"], "verdict": cell["verdict"]}),
          flush=True)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

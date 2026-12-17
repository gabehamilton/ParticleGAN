"""Cell runner for the gating proxy identity `api-line1d-proxy-exact` (policy v4, D5; SPEC-B section 3).

Runs ONE explicitly named recipe at seed 0 on the proxy host (lib/proxy_host.py) through h1_host.exact_run (the H1
loop, unchanged), and writes <out>/cell.json. Refuses before anything is created when: the card is not the frozen,
ADMITTED proxy card; its bytes are not the entry of the frozen v4 step-C manifest (declarations/manifest.json, bound by
manifest.sha256); the output dir exists and is not empty; the recipe is 'auto' or unknown; matplotlib/Pillow are
missing. The checkout is the policy-declared, verified one (common.ensure_master_on_path).

    python -B run/run_proxy.py --card declarations/api-line1d-proxy-exact.json --recipe NAME --out DIR [--log NAME]
    tail -f v4/logs/<NAME>.log            # one JSON line per event

DIVERGED (amendment B-0, as H1): a run the host stopped on a non-finite served table is written as DIVERGED / FAIL.
Exit 1 only for ERROR (the selection queue records every status; a missing cell.json is NO_CELL).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
V4 = Path(__file__).resolve().parents[1]
for _p in (V4 / "lib", V4 / "run"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

common.ensure_master_on_path()

CELL_SCHEMA = "v4-proxy-cell-v1"
DECL = V4 / "declarations"
MANIFEST_SCHEMA = "competent-baseline-v4-manifest-v1"
BOUND_SOURCES = ("run/run_proxy.py", "lib/common.py", "lib/h1_host.py", "lib/proxy_host.py", "lib/proxy_law.py",
                 "lib/exact_eval.py", "lib/gap_v3.py", "lib/served_pins.py")
HOST_CLASS = "proxy_host.ProxyFixture"


def load_card(card_path, manifest_dir=DECL):
    """(card, file sha, manifest sha): frozen ADMITTED proxy card whose bytes the bound step-C manifest records."""
    import proxy_host
    card_path = Path(card_path)
    file_sha, man_sha = common.require_bound_file(card_path, manifest_dir, MANIFEST_SCHEMA)
    card = json.loads(card_path.read_text())
    proxy_host.validate_card(card)
    return card, file_sha, man_sha


def run(card_path, out, recipe_name, *, steps=None, log_name=None, manifest_dir=DECL, fixture_class=None):
    """One proxy cell. ``fixture_class``/``manifest_dir`` exist for synthetic plumbing tests only; the CLI never sets
    them, and the scorer refuses any cell whose host_class is not proxy_host.ProxyFixture."""
    import torch
    torch.set_num_threads(1)
    import h1_host
    import proxy_host
    import run_h1
    fixture_class = fixture_class or proxy_host.ProxyFixture
    if fixture_class is proxy_host.ProxyFixture and (
            type(proxy_host.ProxyFixture.__dict__.get("exact_scorer")) is not staticmethod
            or proxy_host.ProxyFixture.exact_scorer is not proxy_host.score_proxy_table):
        raise ValueError("ProxyFixture.exact_scorer is not the provenance-guarded proxy scorer")
    if recipe_name in (None, "", "auto"):
        raise ValueError("the proxy recipe is named explicitly ('auto' refused)")
    from particlegan import get_recipe
    get_recipe(recipe_name)
    card, card_sha, man_sha = load_card(card_path, manifest_dir)
    run_h1.media_dependencies()
    case = proxy_host.proxy_case(fixture_class.law)
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} exists and is not empty (no overwrite of evidence)")
    steps = case["default_steps"] if steps is None else int(steps)
    if not 1 <= steps <= case["default_steps"]:
        raise ValueError(f"steps must be in [1, {case['default_steps']}]")
    prefix = steps < case["default_steps"]
    runs = (common.V4 / "runs").resolve()
    if prefix and out.resolve().is_relative_to(runs / common.ID_PROXY):
        raise ValueError("prefix outputs must not be written under the real identity directory")
    log = h1_host.JsonlLog(common.V4 / "logs" / f"{log_name or f'run_proxy__{recipe_name}'}.log")
    started = time.time()
    log({"event": "cell_start", "identity": common.ID_PROXY, "recipe": recipe_name, "out": str(out), "steps": steps,
         "prefix": prefix, "checkout": common.MASTER_COMMIT_FULL})
    out.mkdir(parents=True, exist_ok=True)
    header = {"card_sha256": card_sha, "card_json_sha256": common.json_sha256(card), "manifest_sha256": man_sha,
              "law_sha256": case["law_sha256"], "sampling_law": case["sampling"], "host_class": HOST_CLASS}
    receipt = h1_host.exact_run(
        case, out / "host", build=lambda: proxy_host.build_proxy(case, device="cpu", seed=case["protocol_seed"],
                                                                 recipe_name=recipe_name, card=card,
                                                                 fixture_class=fixture_class),
        steps=steps, seed=case["protocol_seed"], device="cpu", log=log, exact_dir=out, exact_header=header,
        v3_paths=BOUND_SOURCES)
    cell = write_cell(out, case, receipt, recipe_name, card_path, card_sha, card, man_sha, prefix, started,
                      fixture_class)
    log({"event": "cell_done", "status": cell["status"], "verdict": cell["verdict"],
         "completed_updates": cell["completed_updates"], "cell": str(out / "cell.json")})
    return cell


def write_cell(out, case, receipt, recipe_name, card_path, card_sha, card, man_sha, prefix, started, fixture_class):
    import run_h1
    out = Path(out)
    status = receipt["status"]
    diverged = run_h1.diverged_evidence(out, receipt)
    if status != "COMPLETE" and diverged is not None:
        status = "DIVERGED"
    elif status == "COMPLETE" and prefix:
        status = "INCOMPLETE"
    verdict = receipt["verdict"] if status == "COMPLETE" else "FAIL" if status == "DIVERGED" else status
    tap = {name: common.sha256_file(out / name) for name in ("exact-tap.json", "exact-tables.npz")
           if (out / name).exists()}
    cell = {"schema": CELL_SCHEMA, "identity": common.ID_PROXY, "cohort": "atoms", "status": status,
            "verdict": verdict, "execution_status": receipt["status"], "prefix": prefix,
            "diverged_step": diverged[0] if diverged else None, "fail_kind": "diverged_nonfinite" if diverged else None,
            "reason": diverged[1] if diverged else (None if status == "COMPLETE" else
                                                    (receipt.get("failed_bounds") or [None])[0]),
            "seed": case["protocol_seed"], "steps": receipt["protocol"]["updates"],
            "default_steps": case["default_steps"], "completed_updates": receipt.get("completed_updates"),
            "observation_steps": [o["step"] for o in receipt.get("observations", [])],
            "failed_bounds": receipt.get("failed_bounds", [])[:10],
            "receipt": "host/receipt.json", "receipt_sha256": common.sha256_file(out / "host" / "receipt.json"),
            "tap_files_sha256": tap, "recipe_requested": recipe_name, "recipe_name": recipe_name,
            "resolved_recipe": receipt.get("recipe"),
            "resolved_recipe_sha256": common.json_sha256(receipt["recipe"]) if receipt.get("recipe") else None,
            "card": {"path": str(Path(card_path).resolve()), "file_sha256": card_sha,
                     "json_sha256": common.json_sha256(card)},
            "manifest_sha256": man_sha, "law_sha256": case["law_sha256"],
            "host_class": f"{fixture_class.__module__}.{fixture_class.__qualname__}",
            "runner": {"source_sha256": common.sha256_file(__file__),
                       "common_sha256": common.sha256_file(common.V4 / "lib" / "common.py")},
            "master_commit": common.MASTER_COMMIT, "checkout_commit": common.MASTER_COMMIT_FULL,
            "scored": False, "started": started, "finished": time.time()}
    if receipt["status"] == "BLOCKED" or status == "BLOCKED":
        cell.update(blocked_failures=receipt.get("blocked_failures"),
                    blocked_pin_classes=receipt.get("blocked_pin_classes"))
    common.write_json(out / "cell.json", cell)
    return cell


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", required=True, type=Path, help="frozen admitted api-line1d-proxy-exact card")
    parser.add_argument("--recipe", required=True, help="registered recipe name (explicit; 'auto' refused)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--log", default=None, help="log name under v4/logs/ (default run_proxy__<recipe>)")
    args = parser.parse_args(argv)
    cell = run(args.card, args.out, args.recipe, log_name=args.log)
    print(json.dumps({"cell": str(args.out / "cell.json"), "status": cell["status"], "verdict": cell["verdict"]}),
          flush=True)
    return 1 if cell["status"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())

import sys
sys.tracebacklimit = 0  # before any other import (tracebacks never carry source lines)
"""Private child for one pre-H1 dev cell (api-line1d-preh1-exact; DIAGNOSTIC; "selection task observed at the v5 readout
2026-12-17"). Launched only by dev_preh1_cell.py with stdout/stderr -> logs/private/<cell>.log.

Thin wrapper around the frozen v5 pre-H1 code, imported READ-ONLY and never edited: v5/run/run_preh1.py (load_card,
media_dependencies, append_ledger, BOUND_SOURCES, write_cell), v5/lib/preh1_host.py (preh1_case, freeze_chain,
build_preh1, PreH1Fixture with its provenance-guarded preh1_law scorer) and h1_host.exact_run (the tap). Why a wrapper:
run_preh1.run refuses any ledger but v5/logs/preh1-observations.jsonl for the real fixture, refuses recipes outside the
v5 frozen candidate set and logs under v5/logs/. This child makes exactly the run_preh1.run calls, in its order, with
only these declared differences:
  1. ledger: <root>/logs/preh1-dev-observations.jsonl (the v5 ledger must keep 4 lines and its sha256: checked here
     before and after, and by the launcher and the scorer);
  2. recipe check: the recipe is the ARMS.json arm's (checked by the launcher), not the v5 frozen candidate set
     (candidates_sha256 = None in the cell and ledger line);
  3. event log: logs/private/<cell>.events.log (not v5/logs/);
  4. checkout: the r3 dev checkout, verified by v5 common.ensure_master_on_path; source labels DEV:<sha>;
  5. a prefix (--steps) is allowed only with --label smoke (outputs under dev/smoke/, synthetic: true);
  6. read-only telemetry (devlib.Telemetry) on the trainer;
  7. the ledger line carries the launcher's attempt number (a retry appends its own line for the same out path);
  8. --inject-fault (smoke only) raises before or after the ledger append, to exercise ERROR and --retry.
Write guard (v3/v4/v5/policy/placement-v2/checkout) and read barrier (v6, placement/preh2) are installed first.

    python -B run/preh1_child.py <cell> <recipe> --task preh1 --root DIR --commit SHA --label dev|smoke [--steps N]
"""
import time  # noqa: E402
from pathlib import Path  # noqa: E402

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402


class PreH1DevRefused(ValueError):
    """Refused before anything was created (never a numerical result)."""


def run_dev(a, head, asha):
    """run_preh1.run with the declared differences (module docstring). Returns the cell dict."""
    import torch
    torch.set_num_threads(1)
    import common
    import h1_host
    import preh1_host
    import run_preh1
    fixture_class = preh1_host.PreH1Fixture
    if (type(fixture_class.__dict__.get("exact_scorer")) is not staticmethod
            or fixture_class.exact_scorer is not preh1_host.score_preh1_table):
        raise PreH1DevRefused("PreH1Fixture.exact_scorer is not the provenance-guarded pre-H1 scorer")
    ledger = a.root / "logs" / devlib.DEV_LEDGER_NAME
    if ledger.resolve() == common.PREH1_LEDGER.resolve() or ledger.resolve() == devlib.V5_LEDGER.resolve():
        raise PreH1DevRefused("the dev run never writes the v5 pre-H1 ledger")
    if a.recipe in (None, "", "auto"):
        raise PreH1DevRefused("the pre-H1 recipe is named explicitly ('auto' refused)")
    from particlegan import get_recipe
    get_recipe(a.recipe)
    if devlib.sha256_file(devlib.PREH1_CARD) != devlib.PREH1_CARD_SHA256:
        raise PreH1DevRefused("pre-H1 card bytes differ from the declared card")
    card, card_sha, man_sha = run_preh1.load_card(devlib.PREH1_CARD, common.PREH1_DIR, fixture_class.law)
    run_preh1.media_dependencies()
    case = preh1_host.preh1_case(fixture_class.law)
    out = a.cell_dir / "out"
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} exists and is not empty (no overwrite of evidence)")
    steps = case["default_steps"] if a.steps is None else int(a.steps)
    if not 1 <= steps <= case["default_steps"]:
        raise ValueError(f"steps must be in [1, {case['default_steps']}]")
    prefix = steps < case["default_steps"]
    if prefix and a.label != "smoke":
        raise PreH1DevRefused("a prefix is run only as a smoke test (label smoke)")
    try:
        _, chain_c_sha, step_b_sha = preh1_host.freeze_chain(common.PREH1_DIR)
    except common.ManifestError as error:
        raise PreH1DevRefused(f"pre-H1 freeze chain broken: {error}") from error
    if chain_c_sha != man_sha:
        raise PreH1DevRefused("the card's step-C manifest is not the freeze chain's")
    if not devlib.v5_ledger_ok()["ok"]:
        raise PreH1DevRefused("the v5 pre-H1 ledger changed")
    if a.inject_fault and a.label != "smoke":
        raise PreH1DevRefused("injected faults exist for smoke only")
    if a.inject_fault == "before_ledger":
        raise RuntimeError("injected smoke fault before the dev-ledger append")
    started = time.time()
    host_class = f"{fixture_class.__module__}.{fixture_class.__qualname__}"
    entry = run_preh1.append_ledger(ledger, {
        "utc": run_preh1._utc(), "event": "run_start", "identity": common.ID_PREH1, "recipe": a.recipe,
        "out": str(out.resolve()), "card_sha256": card_sha, "manifest_sha256": man_sha,
        "step_b_manifest_sha256": step_b_sha, "candidates_sha256": None, "candidates_manifest_sha256": None,
        "pid": __import__("os").getpid(), "host_class": host_class, "steps": steps,
        "dev": "placement-r3", "label": a.label, "synthetic": a.label == "smoke", "arms_sha256": asha,
        "checkout_commit": head, "attempt": a.attempt})
    if a.inject_fault == "after_ledger":
        raise RuntimeError("injected smoke fault after the dev-ledger append")
    jsonl = h1_host.JsonlLog(a.root / "logs" / "private" / f"{a.cell}.events.log")
    marks = {"host_class": host_class, "synthetic": a.label == "smoke", "dev": "placement-r3"}

    def log(event):
        jsonl({**event, **marks})
    log({"event": "cell_start", "identity": common.ID_PREH1, "recipe": a.recipe, "out": str(out), "steps": steps,
         "prefix": prefix, "checkout": common.MASTER_COMMIT_FULL, "ledger": str(ledger)})
    out.mkdir(parents=True, exist_ok=True)
    header = {"card_sha256": card_sha, "card_json_sha256": common.json_sha256(card), "manifest_sha256": man_sha,
              "law_sha256": case["law_sha256"], "sampling_law": case["sampling"], "host_class": run_preh1.HOST_CLASS}
    receipt = h1_host.exact_run(
        case, out / "host", build=lambda: preh1_host.build_preh1(case, device="cpu", seed=case["protocol_seed"],
                                                                 recipe_name=a.recipe, card=card,
                                                                 fixture_class=fixture_class),
        steps=steps, seed=case["protocol_seed"], device="cpu", log=log, exact_dir=out, exact_header=header,
        v3_paths=run_preh1.BOUND_SOURCES)
    cell = run_preh1.write_cell(out, case, receipt, a.recipe, devlib.PREH1_CARD, card_sha, card, man_sha, prefix,
                                started, fixture_class, entry, None, step_b_sha)
    log({"event": "cell_done", "status": cell["status"], "verdict": cell["verdict"],
         "completed_updates": cell["completed_updates"], "cell": str(out / "cell.json")})
    if not devlib.v5_ledger_ok()["ok"]:
        raise PreH1DevRefused("the v5 pre-H1 ledger changed during the run")
    return cell


def main():
    devlib.quiet_warnings()
    a = devlib.child_args()
    status = devlib.ChildStatus(a.cell_dir)
    tel, code = None, 1
    try:
        status.set("guard")
        devlib.install_write_guard(lambda c: status.write(c))
        status.set("checkout")
        head = devlib.require_checkout(status, a.commit)
        for p in (devlib.V5 / "run", devlib.V5 / "lib"):
            if str(p) not in sys.path:
                sys.path.insert(1, str(p))
        import common   # v5/lib/common.py (frozen)
        if Path(common.__file__).resolve() != (devlib.V5 / "lib" / "common.py").resolve():
            status.write(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        try:
            common.configure(devlib.CK, head, common.source_sha256(devlib.CK))
            common.ensure_master_on_path()      # HEAD == head, clean tree, source digest, particlegan root
        except common.CheckoutError:
            status.write(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        status.set("patch")
        common.MASTER_COMMIT, common.MASTER_COMMIT_FULL = f"DEV:{head[:9]}", f"DEV:{head}"
        if a.overrides:
            raise devlib.OverrideRefused("the pre-H1 host executes the named recipe exactly (no overrides)")
        asha = devlib.sha256_file(devlib.DEV / "ARMS.json")
        status.set("telemetry")
        tel = devlib.Telemetry(a.cell, a.task, a.cell_dir, a.public_log, recipe_name=a.recipe, overrides={},
                               status=status)
        tel.install()
        status.set("run")
        cell = run_dev(a, head, asha)
        code = 1 if cell.get("status") == "ERROR" else 0
        status.set("write")
        tel.close()
        devlib.write_json(a.cell_dir / "child-modules.json",
                          {"checkout_head": head, "master_commit_label": common.MASTER_COMMIT, "label": a.label,
                           "synthetic": a.label == "smoke", "child_sha256": devlib.sha256_file(__file__),
                           "v5_code_sha256": {n: devlib.sha256_file(devlib.V5 / n) for n in
                                              ("run/run_preh1.py", "lib/preh1_host.py", "lib/preh1_law.py",
                                               "lib/common.py")}})
        status.set("done")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    except devlib.OverrideRefused as e:
        status.fail(e)
        code = devlib.EXIT_BLOCKED
    except PreH1DevRefused as e:   # refused before any training: INVALID harness, never FAIL
        status.fail(e)
        code = devlib.EXIT_HARNESS
    except BaseException as e:  # noqa: BLE001
        status.fail(e)
        code = 1
        print(f"{type(e).__name__}", file=sys.stderr)
    status.write(code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())

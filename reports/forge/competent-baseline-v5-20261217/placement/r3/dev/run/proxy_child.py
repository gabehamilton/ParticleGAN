import sys
sys.tracebacklimit = 0  # 1. before any other import (DESIGN 6.2, D4)
"""Private child for one proxy dev cell (DIAGNOSTIC; D4/C2). Launched only by dev_proxy_cell.py with stdout/stderr ->
logs/private/<cell>.log (orchestrator only). Executes v4's frozen run_proxy.run (and the modules it imports) without
opening any source. Steps: 1 tracebacklimit 0; 2 write guard (v3/v4/v5 writes -> exit 3); 3 dev checkout first on
sys.path, particlegan inside it, HEAD verified by common.verify_checkout (else exit 2); 4 in-memory patches:
common.MASTER / MASTER_COMMIT(_FULL) = DEV:<sha>, runner event-log root -> logs/private/<cell>.events.log, output root
-> cells/<cell>/out (BOUND_SOURCES stays bound to the frozen v4 files: the runner only hashes them before/after);
5 telemetry; 6 run_proxy.run(frozen card, out, recipe) with the frozen step-C manifest; 7 cells/<cell>/child-status.json
= {exit, stage} (no exception text; plus the error class name and frames inside run/ only).

    python -B run/proxy_child.py <cell> <recipe> --task proxy --root DIR --commit SHA --label dev|smoke [--set k=v] [--steps N]
"""
from pathlib import Path  # noqa: E402

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402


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
        for p in (devlib.V4 / "lib", devlib.V4 / "run"):
            if str(p) not in sys.path:
                sys.path.insert(1, str(p))
        import common  # v4/lib/common.py (frozen; declares the policy checkout at import, verified below)
        try:
            common.configure(devlib.CK, head, common.source_sha256(devlib.CK))
            common.ensure_master_on_path()      # HEAD == head, clean tree, source digest, particlegan root
        except common.CheckoutError:
            status.write(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        status.set("patch")
        common.MASTER_COMMIT, common.MASTER_COMMIT_FULL = f"DEV:{head[:9]}", f"DEV:{head}"
        import run_proxy
        import h1_host
        events = a.root / "logs" / "private" / f"{a.cell}.events.log"
        orig_log = h1_host.JsonlLog
        if isinstance(orig_log, type):
            class _PrivateLog(orig_log):
                def __init__(self, path, *args, **kw):
                    super().__init__(events, *args, **kw)
            h1_host.JsonlLog = _PrivateLog
        else:
            h1_host.JsonlLog = lambda path, *args, **kw: orig_log(events, *args, **kw)
        devlib.install_overrides(a.recipe, a.overrides)
        status.set("telemetry")
        tel = devlib.Telemetry(a.cell, a.task, a.cell_dir, a.public_log, recipe_name=a.recipe, overrides=a.overrides,
                               status=status)
        tel.install()
        status.set("run")
        if devlib.sha256_file(devlib.PROXY_CARD) != devlib.PROXY_CARD_SHA256:
            status.write(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        cell = run_proxy.run(devlib.PROXY_CARD, a.cell_dir / "out", a.recipe, steps=a.steps)
        code = 1 if cell.get("status") == "ERROR" else 0
        status.set("write")
        tel.close()
        devlib.write_json(a.cell_dir / "child-modules.json",
                          {"checkout_head": head, "master_commit_label": common.MASTER_COMMIT, "label": a.label,
                           "synthetic": a.label == "smoke", "child_sha256": devlib.sha256_file(__file__)})
        status.set("done")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    except devlib.OverrideRefused as e:   # DESIGN 6.3: a refused override is BLOCKED, not ERROR
        status.fail(e)
        code = devlib.EXIT_BLOCKED
    except BaseException as e:  # noqa: BLE001
        status.fail(e)
        code = 1
        print(f"{type(e).__name__}", file=sys.stderr)
    status.write(code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())

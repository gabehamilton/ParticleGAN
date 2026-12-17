import sys
sys.tracebacklimit = 0  # before any other import (tracebacks never carry source lines)
"""Private child for one ring8/g1d dev cell (DIAGNOSTIC). Launched only by dev_cell.py, stdout/stderr ->
logs/private/<cell>.log. Runs placement/understand/dev-proto/dev_cell.py UNCHANGED (runpy) after installing, in order:
write guard + read barrier, dev-checkout check (HEAD == --commit, clean), dev_cell.py sha256 == its PREREG.sha256 line
(else exit 2), recipe overrides (public get_recipe path; none
for R3), read-only telemetry. Copied from placement/v2/dev/run/vec_child.py; edits: --commit/--label, no barrier-module
list.

    python -B run/vec_child.py <cell> <recipe> --task ring8|g1d --root DIR --commit SHA --label dev|smoke [--steps N]
"""
import runpy  # noqa: E402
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
        proto_sha = devlib.sha256_file(devlib.DEV_PROTO / "dev_cell.py")
        if proto_sha != devlib.prereg_lines().get(devlib.DEV_PROTO_CELL_REL):
            status.write(devlib.EXIT_HARNESS)   # the executed dev-proto runner is not the PREREG-pinned one
            return devlib.EXIT_HARNESS
        status.set("patch")
        devlib.install_overrides(a.recipe, a.overrides)
        status.set("telemetry")
        tel = devlib.Telemetry(a.cell, a.task, a.cell_dir, a.public_log, recipe_name=a.recipe, overrides=a.overrides,
                               status=status)
        tel.install()
        import torch
        torch.set_num_threads(1)
        status.set("run")
        argv = [str(devlib.DEV_PROTO / "dev_cell.py"), "--checkout", str(devlib.CK), "--task", a.task,
                "--recipe", a.recipe, "--out", str(a.cell_dir / "out")]
        if a.steps:
            argv += ["--steps", str(a.steps)]
        sys.argv = argv
        try:
            runpy.run_path(argv[0], run_name="__main__")
            code = 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        status.set("write")
        tel.close()
        devlib.write_json(a.cell_dir / "child-modules.json",
                          {"checkout_head": head, "label": a.label, "synthetic": a.label == "smoke",
                           "child_sha256": devlib.sha256_file(__file__),
                           "dev_proto_sha256": {"dev_cell.py": proto_sha}})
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

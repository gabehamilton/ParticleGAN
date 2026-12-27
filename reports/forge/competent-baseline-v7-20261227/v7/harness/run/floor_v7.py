"""v7 floor/anchor runner wrapper (BUILD-v7 O2): one cell of a spent identity on the FC checkout, executed by the v6
runners IN PLACE (imported, never edited) on the v7 root.

    ${=PYC} v7/harness/run/floor_v7.py --identity ID --recipe NAME --out v7/runs/<anchors|floor>/<ID>/<NAME> [--log N]
    tail -f v7/logs/<runner log>.log           # one JSON line per event (run_exact_vector/run_g1d_v3/run_proxy/...)

Refuses (exit 3, nothing created, no ledger line) unless:
  * --out is exactly v7/runs/<phase>/<identity>/<recipe> with phase anchors or floor (holdouts are wired separately),
    and is absent or empty; the identity is one of the six spent identities;
  * floor: the recipe is in FC (candidates + r4); anchors: (identity, recipe) is in run_selection_v7.ANCHORS;
  * the re-rooted v6 common (O/v7/lib/common.py: runs/, logs/ and the PRE1/PRE2 ledgers under v7) is the process's
    ``common`` and the FC checkout verifies (HEAD == FC commit, clean, particlegan imported from it);
  * floor: the recipe resolves in this process to its FC recipe_dict_sha256 (census rule);
  * first attempt (--out .../<recipe>): PRE1/PRE2 have no earlier line for the recipe in the v7 ledger;
  * rerun (--out .../<recipe>__rerun<k>, SPEC §7): k <= 2 and exactly k earlier attempts with cell.json; an owner
    decision file (--rerun-decision, O-relative or absolute under O; --rerun-decision-sha256) naming RERUN, the
    identity and the recipe as whole tokens, not used by an earlier attempt (v7-wrapper.json); EVERY earlier attempt's
    cell.json ERROR or INCOMPLETE with no terminal number written (ledger_v7.prior_cell); PRE1/PRE2: exactly k earlier
    ledger lines (an aborted line without a cell needs an owner decision outside this wrapper). PRE2 also passes the
    decision to the runner copy, whose v6 rerun rule (run_preh2.rerun_refusal) applies unchanged. The consumed-prefix
    check of SPEC §7 is score_cells_v7.rerun_problems at scoring.
Runners: R8A/R8H run_exact_vector (R8H --card = v6/declarations acquire card), G1D run_g1d_v3, PX run_proxy (v4 card
and v4 step-C manifest in place, card bytes == the v6-bound copy; the run_h1 shim = run_preh1's verbatim copies, as
v6), PRE1 run_preh1 (frozen_candidates rebound to the FC field: DECLARED), PRE2 the v7 copy run_preh2.py
(run_preh2.py.v7.diff; FIELD = FC). BOUND_SOURCES are rebound to the same bytes relative to the v7 root
(records_v7.rebind_sources). Writes only under v7 (cell dir, v7/logs); afterwards ``v7-wrapper.json`` beside the cell
(executed module files + shas, FC sha, checkout, environment, H1 barrier, spent v5/v6 ledgers before/after); exit 4 if
a spent ledger changed or the H1 runner loaded. PX/PRE1/PRE2 load line3_law/h1_host (v6 wiring, declared).
"""
from __future__ import annotations

import argparse
import os
import importlib.metadata as md
import json
import platform
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
V7 = Path(__file__).resolve().parents[2]
for _p in (V7 / "selection", V7 / "harness" / "lib"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import v7_layout as L  # noqa: E402
import commit_v7 as CM  # noqa: E402
import records_v7 as RC  # noqa: E402
import stream_v7 as S  # noqa: E402
import ledger_v7 as LG  # noqa: E402
from run_selection_v7 import ANCHORS  # noqa: E402

Refused = L.Refused
SCHEMA = "v7-wrapper-v1"
PHASES = ("anchors", "floor")
ENV_DISTS = ("torch", "numpy", "scipy", "matplotlib", "Pillow")
MAX_RERUNS = 2                       # = run_preh2.MAX_RERUNS (v6 rule)
DECISION_ROOT = L.O                  # owner decision files live under O (v7/owner); itests patch it in-process only
CAFILE = L.TSA_CA                    # the pinned TSA trust anchor (decision tokens); itests patch it in-process only
CARD_R8A = RC.V6_DECL / f"{S.ID_R8A}.json"
CARD_PX = RC.V4_DECL / f"{S.ID_PX}.json"
CARD_PRE1 = RC.PREH1_DIR / f"{S.ID_PRE1}.json"
CARD_PRE2 = RC.PREH2_DIR / f"{S.ID_PRE2}.json"


def refused(reason):
    print(json.dumps({"event": "refused", "reason": str(reason)}), flush=True)
    return 3


def preflight(identity, recipe, out, *, v7=V7):
    """Pure checks (nothing written). Returns the context; raises Refused."""
    v7 = Path(v7).resolve()
    out = Path(out).resolve()
    if not out.is_relative_to(v7 / "runs"):
        raise Refused(f"--out would write outside v7/runs: {out}")
    parts = out.relative_to(v7 / "runs").parts
    m = RC.RERUN.match(parts[2]) if len(parts) == 3 else None
    rerun = int(m["k"]) if m and m["recipe"] == recipe else 0
    if len(parts) != 3 or parts[0] not in PHASES or parts[1] != identity or parts[2] not in (
            recipe, f"{recipe}__rerun{rerun}"):
        raise Refused(f"--out must be v7/runs/<anchors|floor>/{identity}/{recipe} (holdouts are wired separately)")
    if identity not in S.FLOOR:
        raise Refused(f"{identity} is not a spent floor identity")
    if out.exists() and any(out.iterdir()):
        raise Refused(f"{out.name}: output exists and is not empty (no overwrite of evidence)")
    fc_path = v7 / "commit" / "FIELD-COMMIT.json"
    fc, fc_sha = L.read_receipt(fc_path, CM.SCHEMA_FC)
    committed = {c["name"]: c["recipe_dict_sha256"] for c in [*fc["candidates"], fc["calibration_reference"]]}
    phase = parts[0]
    if phase == "floor" and recipe not in committed:
        raise Refused(f"recipe {recipe!r} is not in FC (candidates + r4)")
    if phase == "anchors" and (identity, recipe) not in set(ANCHORS):
        raise Refused(f"({identity}, {recipe}) is not a declared anchor")
    return dict(phase=phase, identity=identity, recipe=recipe, out=out, v7=v7, fc=fc, fc_sha256=fc_sha,
                fc_path=fc_path, commit=fc["checkout"]["commit"], expected=committed.get(recipe), rerun=rerun)


def rerun_check(ctx, decision, decision_sha256):
    """SPEC §7 for a ``__rerun<k>`` attempt (see the module docstring); None for a first attempt. Pure: reads the
    earlier attempts' cell.json/v7-wrapper.json and the decision file; writes nothing. Raises Refused."""
    k = ctx["rerun"]
    if not k:
        if decision or decision_sha256:
            raise Refused("a rerun decision applies only to a <recipe>__rerun<k> output dir")
        return None
    if k > MAX_RERUNS:
        raise Refused(f"at most {MAX_RERUNS} reruns per cell")
    prior = RC.attempt_dirs(ctx["v7"] / "runs", ctx["phase"], ctx["identity"], ctx["recipe"])
    if len(prior) != k:
        raise Refused(f"__rerun{k} needs exactly {k} earlier attempts (found {len(prior)})")
    if not decision or not decision_sha256:
        raise Refused("a rerun needs --rerun-decision and --rerun-decision-sha256 (owner)")
    p = Path(decision) if Path(decision).is_absolute() else L.O / decision
    if not p.resolve().is_relative_to(Path(DECISION_ROOT).resolve()) or not p.is_file() or L.sha256_file(p) != decision_sha256:
        raise Refused("the rerun decision file (under O) does not match its sha256")
    # fix pass 4 item 2: a TSA-stamped owner file (sidecar + token), token strictly before this attempt
    snap = LG.owner_file(p, decision_sha256, (LG.RERUN_TOKEN, ctx["identity"], ctx["recipe"]), cafile=CAFILE,
                         before=time.time())
    for d in prior:     # E22 (fix pass 5 item 6): no cell.json + a wrapper run_start line = INCOMPLETE (E16)
        status, terminal = LG.prior_cell(d / "cell.json", run_ledger(ctx))
        if str(status).upper() not in LG.RERUN_FROM or terminal:
            raise Refused(f"{d.name}: rerun only after {LG.RERUN_FROM} with no terminal number written (got "
                          f"{status}, terminal_written={terminal})")
        side = d / RC.WRAPPER_SIDECAR
        used = (json.loads(side.read_text()).get("rerun") or {}) if side.is_file() else {}
        if used.get("decision_sha256") == decision_sha256:
            raise Refused("this owner decision was already used for an earlier rerun")
    return dict(k=k, decision=os.path.relpath(p.resolve(), L.O.resolve()), decision_sha256=decision_sha256,
                decision_tsr_sha256=snap["tsr_sha256"], decision_gen_time_unix=snap["gen_time_unix"],
                prior=[L.rel(d) for d in prior])


def run_ledger(ctx):
    """The wrapper's own hash-chained run ledger (``run_start`` per launched attempt; E16 applied to the floor)."""
    return Path(ctx["v7"]) / "logs" / "floor-runs.jsonl"


def census(common, recipe):
    """The v5/v6 census rule in this process (run_preh2.resolved_sha): json_sha256 of the JSON round-trip."""
    from particlegan import get_recipe
    return common.json_sha256(json.loads(json.dumps(get_recipe(recipe).to_dict())))


def ledger_lines(path, recipe):
    p = Path(path)
    lines = [json.loads(s) for s in p.read_text().splitlines() if s.strip()] if p.is_file() else []
    return [x for x in lines if x.get("recipe") == recipe]


def bind(ctx, worktree):
    """Re-rooted common + FC checkout + census + the PRE1/PRE2 ledger rule; still nothing written."""
    common = RC.bind_v6(worktree, ctx["commit"])
    if ctx["phase"] == "floor":
        got = census(common, ctx["recipe"])
        if got != ctx["expected"]:
            raise Refused(f"census: {ctx['recipe']} resolves to {got[:16]} at the FC commit, FC has "
                          f"{ctx['expected'][:16]}")
    led = RC.ledgers(ctx["v7"])
    for ident, key in ((S.ID_PRE1, "pre1"), (S.ID_PRE2, "pre2")):
        n = len(ledger_lines(led[key], ctx["recipe"])) if ctx["identity"] == ident else 0
        if n != (ctx["rerun"] or 0):
            raise Refused(f"{S.SHORT[ident]}: the v7 ledger has {n} line(s) for {ctx['recipe']}; this attempt needs "
                          f"{ctx['rerun'] or 0} (a rerun needs a __rerun<k> dir and an owner decision)")
    return common


def guard(ctx):
    """Item 10 (fix pass 3): after the runner's imports and before it runs, the bound code equals R0's and every loaded
    module under O is bound by R0 (v7_layout.code_guard)."""
    L.code_guard(Path(ctx["v7"]) / "rule" / "RULE-RECEIPT.json")


def run_real(ctx, log):
    """Dispatch to the v6 runner of the identity (by import). Returns the exit code."""
    ident, recipe, out = ctx["identity"], ctx["recipe"], ctx["out"]
    if ident in (S.ID_R8A, S.ID_R8H, S.ID_G1D):
        argv = ["--recipe", recipe, "--out", str(out)] + (["--log", log] if log else [])
        if ident == S.ID_G1D:
            import run_g1d_v3 as runner
        else:
            import run_exact_vector as runner
            argv = ["--identity", ident] + argv + (["--card", str(CARD_R8A)] if ident == S.ID_R8H else [])
        guard(ctx)
        try:
            return runner.main(argv) or 0
        except SystemExit as stop:              # argparse refusals of the v6 runner (before anything is created)
            return stop.code if isinstance(stop.code, int) else 2
    if ident == S.ID_PX:
        if L.sha256_file(CARD_PX) != L.sha256_file(RC.V6_DECL / CARD_PX.name):
            raise Refused("the v4 proxy card bytes are not the v6-bound copy")
        install_shim()
        import run_proxy
        run_proxy.BOUND_SOURCES = RC.rebind_sources(run_proxy.BOUND_SOURCES, run_proxy.__file__)
        guard(ctx)
        cell = run_proxy.run(CARD_PX, out, recipe, log_name=log, manifest_dir=RC.V4_DECL)
    elif ident == S.ID_PRE1:
        import run_preh1
        names = [c["name"] for c in [*ctx["fc"]["candidates"], ctx["fc"]["calibration_reference"]]]
        run_preh1.frozen_candidates = lambda candidates_dir=None: (names, ctx["fc_sha256"], ctx["fc_sha256"])
        run_preh1.BOUND_SOURCES = RC.rebind_sources(run_preh1.BOUND_SOURCES, run_preh1.__file__)
        guard(ctx)
        cell = run_preh1.run(CARD_PRE1, out, recipe, log_name=log, manifest_dir=RC.PREH1_DIR)
    else:
        p2 = RC.import_preh2_copy(ctx["fc"], ctx["fc_sha256"])
        p2.BOUND_SOURCES = RC.rebind_sources(p2.BOUND_SOURCES, p2.__file__)
        rr = ctx.get("rerun_info") or {}
        guard(ctx)
        cell = p2.run(CARD_PRE2, out, recipe, candidates_dir=ctx["fc_path"], log_name=log, manifest_dir=RC.PREH2_DIR,
                      rerun_decision=rr.get("decision"), rerun_decision_sha256=rr.get("decision_sha256"))
    return 1 if cell["status"] == "ERROR" else 0


def install_shim():
    """v6 run_proxy_v6.install_shim: ``run_h1`` = run_preh1's verbatim v4 media_dependencies/diverged_evidence."""
    import types
    import run_preh1
    cur = sys.modules.get("run_h1")
    if cur is not None and getattr(cur, "SOURCE", None) is None:
        raise Refused("the H1 runner is already imported in this process")
    if cur is None:
        shim = types.ModuleType("run_h1")
        shim.media_dependencies, shim.diverged_evidence = run_preh1.media_dependencies, run_preh1.diverged_evidence
        shim.SOURCE = str(Path(run_preh1.__file__).resolve())
        sys.modules["run_h1"] = shim
    return sys.modules["run_h1"]


def h1_barrier():
    h1 = sys.modules.get("run_h1")
    return ["the H1 runner run_h1 is loaded"] if h1 is not None and getattr(h1, "SOURCE", None) is None else []


def environment():
    out = dict(python=platform.python_version())
    for d in ENV_DISTS:
        try:
            out[d] = md.version(d)
        except md.PackageNotFoundError:
            out[d] = None
    return out


def spent_ledgers():
    return {L.rel(p): (L.sha256_file(p) if p.is_file() else None) for p in L.SPENT_LEDGERS}


def write_sidecar(ctx, worktree, before, rc):
    out = Path(ctx["out"])
    if not out.is_dir():
        return None
    mods = {n: dict(path=f, sha256=L.sha256_file(L.O / f)) for n, f in sorted(L.module_map().items())}
    c = sys.modules.get("common")
    doc = dict(schema=SCHEMA, wrapper=L.rel(__file__), wrapper_sha256=L.sha256_file(__file__), phase=ctx["phase"],
               identity=ctx["identity"], recipe=ctx["recipe"], field_commit_sha256=ctx["fc_sha256"],
               checkout=dict(worktree=L.rel(worktree), commit=ctx["commit"],
                             verified=(c.verified() or {}).get("commit") if c else None),
               modules=mods, archive_modules=sorted(n for n, f in mods.items() if f["path"].split("/")[0] in
                                                    ("v3", "v4", "v5")),
               line3_law_modules=sorted(n for n in sys.modules if n.split(".")[-1] == "line3_law"),
               h1_barrier=h1_barrier(), declared_imports=RC.DECLARED_IMPORTS, environment=environment(),
               environment_files=L.environment_files(),               # E23: compared with R0's at scoring
               rerun=ctx.get("rerun_info"),
               spent_ledgers_before=before, spent_ledgers_after=spent_ledgers(), runner_returncode=rc)
    L.atomic_write(out / RC.WRAPPER_SIDECAR, json.dumps(doc, indent=1, sort_keys=True) + "\n")   # E28
    return doc


def main(argv=None, *, v7=V7, worktree=None, runner=None):
    """``v7``/``worktree``/``runner`` exist for synthetic itests (in-process); the CLI never sets them, and a
    non-real v7 tree without an injected runner refuses (real runners execute only in the real v7 tree)."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--identity", required=True)
    ap.add_argument("--recipe", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--log", default=None, help="runner log name under v7/logs/")
    ap.add_argument("--rerun-decision", default=None, help="owner decision file (reruns only; SPEC §7)")
    ap.add_argument("--rerun-decision-sha256", default=None)
    a = ap.parse_args(argv)
    worktree = Path(worktree or L.CHECKOUT)
    try:
        L.hold_run_lock(a.out)                        # E48: the runner's own lock, before anything else
        ctx = preflight(a.identity, a.recipe, a.out, v7=v7)
        ctx["rerun_info"] = rerun_check(ctx, a.rerun_decision, a.rerun_decision_sha256)
        bind(ctx, worktree)
        if runner is None and ctx["v7"] != V7.resolve():
            raise Refused("synthetic v7 world: real runners execute only in the real v7 tree")
    except Refused as e:
        return refused(e)
    before = spent_ledgers()
    started = L.utc()
    rel_out = L.rel(Path(ctx["out"]).resolve())
    L.C.append_jsonl(run_ledger(ctx), dict(event="run_start", identity=ctx["identity"], recipe=ctx["recipe"],
                                           out=rel_out, utc=started, pid=os.getpid()))

    def end(rc):              # E33 (fix pass 8 D): the runner's own chained run_end (pid, start, cell present)
        L.C.append_jsonl(run_ledger(ctx), dict(event="run_end", identity=ctx["identity"], recipe=ctx["recipe"],
                                               out=rel_out, utc=L.utc(), pid=os.getpid(), started=started,
                                               returncode=rc, cell=(Path(ctx["out"]) / "cell.json").is_file()))
    try:
        rc = (runner or run_real)(ctx, a.log)
    except Refused as e:
        end(3)
        return refused(e)
    except Exception as e:  # noqa: BLE001
        end(None)
        if type(e).__name__ in ("PreH1RunRefused", "PreH2RunRefused", "ManifestError", "FileExistsError"):
            return refused(f"{type(e).__name__}: {e}")
        raise
    doc = write_sidecar(ctx, worktree, before, rc)    # E46: the sidecar first; run_end then marks the attempt done
    end(rc)
    bad = h1_barrier() + ([] if spent_ledgers() == before else ["a spent v5/v6 ledger changed"])
    print(json.dumps({"cell": L.rel(Path(ctx["out"]) / "cell.json"), "returncode": rc, "sidecar": doc is not None,
                      "barrier": bad}), flush=True)
    return 4 if bad else rc


if __name__ == "__main__":
    raise SystemExit(main())

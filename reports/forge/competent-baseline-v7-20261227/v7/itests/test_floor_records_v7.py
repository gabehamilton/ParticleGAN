"""O2: floor wrapper (harness/run/floor_v7.py), floor_job_cmd, records loader (records_v7) and writers (result_v7) in
tmp worlds. No real runner, no training, no real TSA/drand. Runner processes for PX/PRE1/PRE2 load line3_law/h1_host
(v6 wiring, declared in records_v7.DECLARED_IMPORTS); the loader/writer path loads neither (fresh-process control)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import ledger_v7 as LG
import recipe_v7 as RV
import records_v7 as RC
import result_v7 as RW
import run_selection_v7 as RS
import stream_v7 as S
import v7help as H

V7 = L.V7
RUN = V7 / "harness" / "run"
ITESTS = V7 / "itests"
FAIL_CELL = ("candB", S.ID_R8H)
VALID_ANCHORS = lambda w: dict(status="VALID", reason=None, count=9)  # noqa: E731  (synthetic anchors verdict)

LAUNCHER = """import json, sys
from pathlib import Path
sys.path[:0] = [{run!r}, {itests!r}]
import floor_v7 as F
import v7help as H
import stream_v7 as S
V7, REPO, STUB = {v7!r}, {repo!r}, {stub!r}


def stub(ctx, log):
    out = Path(ctx["out"]); (out / "host").mkdir(parents=True)
    rec = dict(H.recipe_of(ctx["recipe"]), batch_size=128)
    (out / "host" / "receipt.json").write_text(json.dumps(dict(completed_updates=1200, seed=0, recipe=rec,
        reproducibility=dict(batch_sequence_sha256=H.CHAIN[-1], initial_models=H.INIT))))
    bad = (ctx["recipe"], ctx["identity"]) == {fail!r}
    (out / "cell.json").write_text(json.dumps(dict(status="COMPLETE", verdict="FAIL" if bad else "PASS",
        terminal_passes=0 if bad else 5, v1=[0.0, 0.5], v1_e=0.5, master_commit=ctx["commit"][:9])))
    return 0

raise SystemExit(F.main(sys.argv[1:], v7=V7, worktree=REPO, runner=stub if STUB else None))
"""


def launcher(tmp, v7, repo, stub=True):
    p = Path(tmp) / f"launch_{'stub' if stub else 'none'}.py"
    p.write_text(LAUNCHER.format(run=str(RUN), itests=str(ITESTS), v7=str(v7), repo=str(repo), stub=stub,
                                 fail=FAIL_CELL))
    return p


def world(tmp, wrong=None):
    """tmp v7 with an FC receipt (no token: the wrapper reads FC, the queue gate checks the chain) over a fake repo."""
    v7 = Path(tmp) / "v7"
    repo, head = H.fake_repo(Path(tmp) / "repo")
    co = RV.checkout_facts(repo, head)
    cands = [H.cand(n, head, **({"recipe_dict_sha256": H.h("other")} if n == wrong else {})) for n in ("candA", "candB")]
    L.write_receipt(v7 / "commit" / "FIELD-COMMIT.json", H.fc_doc(H.h("r0"), checkout=co, candidates=cands))
    return v7, repo


def tree(p):
    """Every path but the empty run-lock files (E48: the runner's first action, before any check)."""
    return sorted(str(q.relative_to(p)) for q in Path(p).rglob("*") if not q.name.endswith(".run.lock"))


def wrap(tmp, v7, repo, identity, recipe, out, stub=False):
    r = subprocess.run([sys.executable, "-B", str(launcher(tmp, v7, repo, stub)), "--identity", identity, "--recipe",
                        recipe, "--out", str(out)], capture_output=True, text=True, timeout=200)
    return r.returncode, r.stdout + r.stderr


def spent():
    return {L.rel(p): L.sha256_file(p) if p.is_file() else None for p in L.SPENT_LEDGERS}


@pytest.mark.parametrize("case", ["not_in_fc", "outside_v7", "holdout_phase", "non_empty", "census", "no_runner",
                                  "bad_identity", "not_anchor"])
def test_wrapper_refuses_nothing_created(tmp_path, case):
    v7, repo = world(tmp_path, wrong="candA" if case == "census" else None)
    runs = v7 / "runs"
    ident, recipe, out = S.ID_R8A, "candA", runs / "floor" / S.ID_R8A / "candA"
    if case == "not_in_fc":
        recipe, out = "candZ", runs / "floor" / S.ID_R8A / "candZ"
    elif case == "outside_v7":
        out = tmp_path / "elsewhere" / S.ID_R8A / "candA"
    elif case == "holdout_phase":
        ident, out = "preH", runs / "preH" / "preH" / "candA"
    elif case == "non_empty":
        out.mkdir(parents=True)
        (out / "x").write_text("evidence")
    elif case == "bad_identity":
        ident, out = "api-ring16", runs / "floor" / "api-ring16" / "candA"
    elif case == "not_anchor":
        out = runs / "anchors" / S.ID_R8A / "candA"
    launcher(tmp_path, v7, repo, stub=False)
    before, led = tree(tmp_path), spent()
    rc, text = wrap(tmp_path, v7, repo, ident, recipe, out, stub=False)
    assert rc == 3, text
    ev = json.loads(text.strip().splitlines()[-1])
    assert ev["event"] == "refused"
    want = dict(not_in_fc="not in FC", outside_v7="outside v7/runs", holdout_phase="holdouts are wired separately",
                non_empty="not empty", census="census", no_runner="synthetic v7 world",
                bad_identity="not a spent floor identity", not_anchor="not a declared anchor")[case]
    assert want in ev["reason"], ev
    assert tree(tmp_path) == before
    assert spent() == led


def test_floor_job_cmd_argv_and_holdouts_refuse(tmp_path):
    out = tmp_path / "o"
    argv = RS.floor_job_cmd("floor", S.ID_G1D, "candA", out)
    assert argv[:-7] == RS.interpreter() and argv[-7:] == [str(RS.FLOOR_SCRIPT), "--identity", S.ID_G1D, "--recipe",
                                                           "candA", "--out", str(out)]
    assert RS.FLOOR_SCRIPT == RUN / "floor_v7.py" and RS.FLOOR_SCRIPT.is_file()
    assert RS.interpreter()[0] != "sh" and (RS.interpreter()[-1] == "-B" or L.PY_TXT.is_file())
    assert RS.floor_job_cmd("anchors", S.ID_R8A, "minimal", out)[-1] == str(out)
    for phase in ("preH", "H"):
        with pytest.raises(L.Refused, match="anchors/floor only"):
            RS.floor_job_cmd(phase, phase, "candA", out)


@pytest.fixture
def qw(tmp_path, tsa):
    v7 = tmp_path / "v7"
    H.world_r0_fc(v7, tsa)
    L.write_receipt(v7 / "declarations" / "stream-refs.json",
                    dict(schema="v7-stream-refs-v1", status="OK", stream_references=H.REFS))
    return RS.World(v7, cafile=tsa.cafile, repo=tmp_path / "repo", anchors_fn=VALID_ANCHORS, inputs_root=tmp_path)


def scorer(identity, recipe, cell_dir):
    return json.loads((Path(cell_dir) / "cell.json").read_text())


def test_floor_queue_loader_selection_result_end_to_end(qw, tmp_path, tsa):
    led = spent()
    job = RS.make_floor_job_cmd(python=[sys.executable, "-B"], script=launcher(tmp_path, qw.v7, qw.repo))
    res = RS.run_phase(qw, "floor", job_cmd=job)
    assert len(res) == 18 and all(rc == 0 for _, _, rc in res), res
    side = json.loads((qw.runs / "floor" / S.ID_PX / "candA" / RC.WRAPPER_SIDECAR).read_text())
    assert side["field_commit_sha256"] == L.read_receipt(qw.fc)[1] and side["runner_returncode"] == 0
    assert side["h1_barrier"] == [] and side["line3_law_modules"] == [] and side["checkout"]["verified"]
    assert side["spent_ledgers_before"] == side["spent_ledgers_after"] and spent() == led
    assert "common" in side["modules"] and side["modules"]["common"]["path"] == "v7/lib/common.py"
    assert side["environment_files"] == L.environment_files()                # E23: compared with R0's at scoring
    runs = [json.loads(x) for x in (qw.v7 / "logs" / "floor-runs.jsonl").read_text().splitlines()]
    assert any(x["event"] == "run_start" and x["identity"] == S.ID_PX for x in runs)   # E22: run_start line

    # floor stage: loader -> score_all -> floor-records.json + RESULT
    rec = RC.build_records(qw.v7, scorers={"floor": scorer})
    shas = RW.write_stage(qw.v7, rec, "floor")
    s, d = CM.floor_outcome(L.read_receipt(qw.fc)[0], rec)
    assert s == ["candA"] and "candB" in json.dumps(d)
    assert L.read_receipt(qw.v7 / "selection" / "floor-records.json")[1] == shas["floor-records.json"]

    # pre-H stage: synthetic holdout cells (identity == phase), loader -> selection.json + RESULT
    for n, v in (("candA", "PASS"), (CM.R4, "PASS")):
        d_ = qw.runs / "preH" / "preH" / n
        (d_ / "host").mkdir(parents=True)
        (d_ / "host" / "receipt.json").write_text(json.dumps(dict(
            completed_updates=1200, seed=0, recipe=dict(H.recipe_of(n), batch_size=128),
            reproducibility=dict(batch_sequence_sha256=H.CHAIN[-1], initial_models=H.INIT))))
        (d_ / "cell.json").write_text(json.dumps(dict(status="COMPLETE", verdict=v, terminal_passes=5, v1=[0.0, 0.4],
                                                      v1_e=0.4)))
    # item 3: holdout status / allowed come from the freeze check and the law ledger, not from the caller
    H.write_json(qw.holdout["preH"] / "draw-result.json", {"status": "ACCEPTED"})
    led = qw.ledger["preH"]
    LG.open_law(led, "preH", H.h("law"), ["candA", CM.R4])
    for n in ("candA", CM.R4):
        LG.start(led, [n], out=L.rel(qw.runs / "preH" / "preH" / n, qw.v7.parent))
    kw = dict(scorers={"floor": scorer, "preH": scorer}, phases=("floor", "preH"), refs=H.REFS,
              holdout_status_fn=lambda v7, k: "ADMITTED")
    with pytest.raises(L.Refused, match="derives"):
        RC.build_records(qw.v7, allowed={"preH": {"candA": 2, CM.R4: 1}}, **kw)
    with pytest.raises(L.Refused, match="derives"):
        RC.build_records(qw.v7, holdout={"preH": "ADMITTED", "H": "ADMITTED"}, **kw)
    blocked = RC.build_records(qw.v7, **dict(kw, holdout_status_fn=lambda v7, k: "NOT_ADMITTED"))
    assert blocked["selection"]["status"] == "BLOCKED"
    norefs = RC.build_records(qw.v7, **dict(kw, refs=None))              # no frozen stream-ref => INVALID, no crash
    assert "no bound stream reference" in json.dumps(norefs)
    rec2 = RC.build_records(qw.v7, holdout={"preH": "ADMITTED"}, allowed={"preH": {"candA": 1, CM.R4: 1}, "H": {}},
                            **kw)
    shas2 = RW.write_stage(qw.v7, rec2, "preH")
    selj = qw.v7 / "selection" / "selection.json"
    assert selj.read_text() == L.canonical(rec2["selection"]) + "\n"
    assert L.json_sha256(rec2["selection"]) == rec2["selection_digest"] and shas2["selection.json"]
    assert rec2["selection"]["status"] == "SELECTED_PRE_H", rec2["selection"]
    fl = qw.v7 / "commit" / "FLOOR-COMMIT.json"
    fcdoc, fc_sha = L.read_receipt(qw.fc)
    L.write_receipt(fl, CM.build_floor_commit(fc_doc=fcdoc, field_commit_sha256=fc_sha,
                                              floor_records=qw.v7 / "selection" / "floor-records.json",
                                              survivors=s, dropped=d, created="x", selection_deadline_unix=2 ** 31))
    sr = qw.v7 / "selection" / "SELECTION-RECEIPT.json"
    L.write_receipt(sr, CM.build_selection_receipt(fc_doc=fcdoc, field_commit_sha256=fc_sha,
                                                   floor_commit_sha256=L.read_receipt(fl)[1],
                                                   preh_law_sha256=H.h("law"),
                                                   records=qw.v7 / "selection" / "records.json", created="x",
                                                   h_run_deadline_unix=2 ** 31))
    H.stamp(sr, tsa)
    assert LG.check_selection_json(selj, sr, cafile=tsa.cafile)["status"] == "SELECTED_PRE_H"
    md = (qw.v7 / "selection" / RW.RESULT).read_text()
    assert "v7/selection/records.json" in md and shas2["records.json"] in md and "candA" in md and "candB" in md
    assert "leaderboard" in md.lower() and "recommend" in md.lower() and "margin" in md.lower()
    assert str(tmp_path) not in md and str(L.O) not in md                # O-relative pointers only
    with pytest.raises(L.Refused):                                     # tampered digest refused
        RW.write_stage(tmp_path / "other", dict(rec2, selection_digest=H.h("x")), "preH")


def test_ledger_facts_derive_h_started_and_rerun_allowed(tmp_path, tsa):
    """Kills 3b/3c: build_records derives h_started from the H ledger START and allowed = 1 START + each RERUN line;
    a caller value that disagrees is refused. A published ABANDONED label is the holdout status."""
    v7 = tmp_path / "v7"
    pre, hl = v7 / "logs" / "law-preH-observations.jsonl", v7 / "logs" / "law-H-observations.jsonl"
    law = H.h("law")
    LG.open_law(pre, "preH", law, ["candA", CM.R4])
    LG.start(pre, ["candA"], out="v7/runs/preH/preH/candA")
    assert RC.ledger_facts(v7) == dict(allowed={"preH": {"candA": 1}, "H": {}}, h_started=False, h_decision=None,
                                         h_pending=None, h_late=False)
    H.write_json(v7 / "runs" / "preH" / "preH" / "candA" / "cell.json", dict(status="ERROR", terminal_passes=None))
    dec, sha = H.owner_file(tmp_path / "dec" / "R.md", f"RERUN candA on {law}\n", tsa)
    LG.rerun(pre, "candA", prior_dir=v7 / "runs" / "preH" / "preH" / "candA", decision=dec, decision_sha256=sha,
             out="v7/runs/preH/preH/candA__rerun1", cafile=tsa.cafile)
    LG.open_law(hl, "H", H.h("law-H"), ["candA", CM.R4], other_ledgers=[pre])
    LG.start(hl, ["candA", CM.R4], out={"candA": "v7/runs/H/H/candA", CM.R4: f"v7/runs/H/H/{CM.R4}"})
    facts = RC.ledger_facts(v7)
    assert facts == dict(allowed={"preH": {"candA": 2}, "H": {"candA": 1, CM.R4: 1}}, h_started=True, h_decision=None,
                     h_pending=None, h_late=False)
    world(tmp_path / "w")                                                 # an FC for build_records
    import shutil
    shutil.copytree(tmp_path / "w" / "v7" / "commit", v7 / "commit")
    kw = dict(scorers={}, phases=(), refs=H.REFS, consumption_={}, holdout_status_fn=lambda v, k: "ADMITTED")
    for bad in (dict(h_started=False), dict(allowed={"preH": {"candA": 1}, "H": {"candA": 1, CM.R4: 1}})):
        with pytest.raises(L.Refused, match="derives"):
            RC.build_records(v7, **kw, **bad)
    H.write_json(v7 / "selection" / "ABANDONED-preH.json", dict(status="ABANDONED"))
    H.write_json(v7 / "holdout" / "preH" / "draw" / "draw-result.json", dict(status="ACCEPTED"))
    assert RC.holdout_statuses(v7, lambda v, k: "ADMITTED") == {"preH": "ABANDONED"}


def test_attempt_dirs_count_started_dirs_and_refuse_gaps(tmp_path):
    """E16: a started attempt dir without cell.json is an attempt (INCOMPLETE, no number); k has no gaps."""
    runs = tmp_path / "runs"
    base = runs / "preH" / "preH"
    (base / "candA").mkdir(parents=True)                                  # started, never wrote cell.json
    assert [p.name for p in RC.attempt_dirs(runs, "preH", "preH", "candA")] == ["candA"]
    rec = RC.incomplete_record("preH", "candA", base / "candA")
    assert rec["status"] == "INCOMPLETE" and rec["terminal_passes"] is None and rec["verdict"] is None
    (base / "candA__rerun2").mkdir()
    with pytest.raises(L.Refused, match="gap"):
        RC.attempt_dirs(runs, "preH", "preH", "candA")
    (base / "candA__rerun1").mkdir()
    assert [p.name for p in RC.attempt_dirs(runs, "preH", "preH", "candA")] == ["candA", "candA__rerun1",
                                                                                "candA__rerun2"]
    (base / "candB__rerun1").mkdir()
    with pytest.raises(L.Refused, match="gap"):
        RC.attempt_dirs(runs, "preH", "preH", "candB")


def test_loader_reruns_and_missing_scorer(tmp_path):
    runs = tmp_path / "runs"
    for name in ("candA", "candA__rerun2", "candA__rerun1", "candAB__rerun1", "candA__rerunx"):
        (runs / "floor" / S.ID_G1D / name).mkdir(parents=True)
        (runs / "floor" / S.ID_G1D / name / "cell.json").write_text("{}")
    got = [p.name for p in RC.attempt_dirs(runs, "floor", S.ID_G1D, "candA")]
    assert got == ["candA", "candA__rerun1", "candA__rerun2"]
    with pytest.raises(L.Refused, match="no scorer"):
        RC.load_attempts(runs, dict(preference_order=["candA"], calibration_reference=dict(name=CM.R4)),
                         scorers={}, phases=("floor",))


def _anchor_world(tmp_path, damage=None):
    v7 = tmp_path / "v7"
    runs, commit, fc_sha = v7 / "runs", "a" * 40, H.h("fc")
    refs = dict(schema=RC.ANCHORS_SCHEMA, environment=dict(python="3.12.0", torch="2.15.0", numpy="2.5.5",
                                                            scipy="1.18.1"), anchors=[])
    for ident, cand in RS.ANCHORS:
        fp = dict(checks={"100": H.h(f"{ident}{cand}")}, verdict="PASS")
        refs["anchors"].append(dict(identity=ident, candidate=cand, fingerprint=fp))
        d = runs / "anchors" / ident / cand
        d.mkdir(parents=True)
        (d / "fp.json").write_text(json.dumps(fp))
        (d / "cell.json").write_text(json.dumps(dict(master_commit=commit[:9])))
        (d / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(field_commit_sha256=fc_sha, h1_barrier=[],
                                                            environment=refs["environment"])))
    d = runs / "anchors" / S.ID_G1D / "minimal"
    if damage == "fingerprint":
        (d / "fp.json").write_text(json.dumps(dict(checks={"100": H.h("damaged")}, verdict="PASS")))
    elif damage == "commit":
        (d / "cell.json").write_text(json.dumps(dict(master_commit="b" * 9)))
    elif damage == "fc":
        (d / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(field_commit_sha256=H.h("other"), h1_barrier=[],
                                                            environment=refs["environment"])))
    elif damage == "env":
        (d / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(field_commit_sha256=fc_sha, h1_barrier=[],
                                                            environment=dict(refs["environment"], torch="9"))))
    elif damage == "missing":
        (d / "fp.json").unlink()
    elif damage == "refs":
        refs["anchors"].pop()
    return RC.verify_anchors(runs, commit=commit, fc_sha256=fc_sha, anchors=list(RS.ANCHORS), refs_doc=refs,
                             fingerprint=lambda i, p: json.loads((Path(p) / "fp.json").read_text()),
                             compare=lambda ref, got: ([] if ref == got else ["fingerprint differs"], {}))


@pytest.mark.parametrize("damage", [None, "fingerprint", "commit", "fc", "env", "missing", "refs"])
def test_anchor_fingerprint_check(tmp_path, damage):
    r = _anchor_world(tmp_path, damage)
    assert r["status"] == ("VALID" if damage is None else "INVALID"), r["reason"]
    assert r["count"] == len(RS.ANCHORS)


def test_preh2_copy_is_v6_plus_declared_diff(tmp_path):
    v6 = L.O / "v6" / "run" / "run_preh2.py"
    out = tmp_path / "run_preh2.py"
    subprocess.run(["patch", "-s", "-o", str(out), str(v6), str(RUN / "run_preh2.py.v7.diff")], check=True,
                   cwd=tmp_path, capture_output=True)
    assert out.read_bytes() == (RUN / "run_preh2.py").read_bytes()
    assert L.sha256_file(v6) == "2258ebd81c48d55d9faf0e91481c74530ecc39937dcd76a3cb49fd5673a6d671"


def test_unchanged_copies_sha_equal():
    assert L.sha256_file(V7 / "lib" / "common.py") == L.sha256_file(L.O / "v6" / "lib" / "common.py") == \
        RC.V6_COMMON_SHA256
    assert os.readlink(V7 / "lib" / "h1_host.py") == "../../v6/lib/h1_host.py"     # link, not a copy (not read)


def test_rebind_sources_same_bytes():
    got = RC.rebind_sources(["lib/common.py", "lib/preh2_beacon.py"], str(L.O / "v6" / "run" / "run_proxy.py"))
    assert got[0] == "lib/common.py"
    assert (V7 / got[1]).resolve() == (L.O / "v6" / "lib" / "preh2_beacon.py").resolve() or \
        L.sha256_file(V7 / got[1]) == L.sha256_file(L.O / "v6" / "lib" / "preh2_beacon.py")


def test_fresh_process_loader_loads_no_h1_or_line3(tmp_path):
    code = (f"import sys; sys.path[:0] = [{str(V7 / 'harness' / 'lib')!r}, {str(V7 / 'selection')!r}]\n"
            "import json, v7_layout as L, records_v7, result_v7\n"
            "bad = [n for n in sys.modules if any(s in n for s in ('line3', 'h1_host', 'h1tests', 'run_h1'))]\n"
            "print(json.dumps(dict(bad=bad, common='common' in sys.modules, barrier=L.barrier_problems(),"
            " v6=sorted(f for f in L.module_map().values() if not f.startswith('v7/')))))")
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=120, cwd=tmp_path)
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["bad"] == [] and got["common"] is False and got["barrier"] == [], r.stdout + r.stderr
    assert not [f for f in got["v6"] if "/run/" in f or "score_cells" in f or "host" in f], got   # no runner/scorer


def test_sidecar_env_problems(tmp_path):
    """E23 (item 10): a floor cell's wrapper sidecar must carry R0's environment_files exactly; missing sidecar,
    a differing file hash or an R0 without the pin -> a problem (INVALID at scoring)."""
    pin = L.environment_files()
    assert RC.sidecar_env_problems(tmp_path, pin)[0].startswith("no readable")
    (tmp_path / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(environment_files=pin)))
    assert RC.sidecar_env_problems(tmp_path, pin) == []
    assert "interpreter" in RC.sidecar_env_problems(tmp_path, dict(pin, interpreter=H.h("other")))[0]
    assert RC.sidecar_env_problems(tmp_path, {})


def _real_anchor_world(tmp_path):
    """Item 12: a tmp v7 whose FC names the real FC checkout HEAD and one archived v6 anchor cell
    (R8A/minimal, v6/runs/_anchors) copied in with a v7 wrapper sidecar; R0 binds the real code (code_guard)."""
    import shutil
    v7 = tmp_path / "v7"
    head = H.git(L.CHECKOUT, "rev-parse", "HEAD")
    co = RV.checkout_facts(L.CHECKOUT, head)
    import make_declarations_v7 as MD
    r0_sha = L.write_receipt(v7 / "rule" / "RULE-RECEIPT.json",       # real inputs: the child's code_guard re-hashes
                             H.r0_doc(inputs_sha256={p: L.sha256_file(L.O / p) for p in MD.INPUT_FILES}))
    fc_sha = L.write_receipt(v7 / "commit" / "FIELD-COMMIT.json", H.fc_doc(r0_sha, checkout=co))
    src = L.O / "v6" / "runs" / "_anchors" / S.ID_R8A / "minimal"
    d = v7 / "runs" / "anchors" / S.ID_R8A / "minimal"
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("v6-wrapper.json"))
    env = json.loads(RC.ANCHOR_REFS.read_text())["environment"]
    (d / RC.WRAPPER_SIDECAR).write_text(json.dumps(dict(field_commit_sha256=fc_sha, h1_barrier=[],
                                                        environment={k: env.get(k) for k in RC.NUMERIC_ENV},
                                                        environment_files=L.environment_files())))
    return v7, d


def _anchors_cli(v7):
    p = subprocess.run([sys.executable, "-B", str(RS.RECORDS_SCRIPT), "anchors", "--v7", str(v7), "--worktree",
                        str(L.CHECKOUT)], capture_output=True, text=True, timeout=600)
    out = json.loads(p.stdout.strip().splitlines()[-1])
    return p.returncode, out


def test_real_anchors_cli_detects_wrong_fingerprint(tmp_path):
    """Item 12: the real ``records_v7.py anchors`` child (v6 fingerprint rule by import, on the FC checkout) on a
    one-anchor fixture: the archived cell is fingerprint-equal; a damaged per-check sha is a fingerprint problem for
    that anchor (the other 8 anchors are missing, so the overall verdict is INVALID either way)."""
    v7, d = _real_anchor_world(tmp_path)
    rc, out = _anchors_cli(v7)
    assert rc == 3 and out["status"] == "INVALID" and out["count"] == len(RS.ANCHORS), out
    row = next(r for r in out["anchors"] if (r["identity"], r["candidate"]) == (S.ID_R8A, "minimal"))
    assert row["problems"] == [], row
    side = d / RC.WRAPPER_SIDECAR                                          # E23: a run under another stack
    keep = side.read_text()
    side.write_text(json.dumps(dict(json.loads(keep), environment_files=dict(L.environment_files(),
                                                                              interpreter=H.h("other")))))
    rc, out = _anchors_cli(v7)
    row = next(r for r in out["anchors"] if (r["identity"], r["candidate"]) == (S.ID_R8A, "minimal"))
    assert any("environment_files differ" in x for x in row["problems"]), row
    side.write_text(keep)
    others = [r for r in out["anchors"] if r is not row]
    assert others and all(any("unreadable" in x for x in r["problems"]) for r in others)
    tap = json.loads((d / "exact-tap.json").read_text())
    key = next(k for k in ("checks", "check_list", "tables") if isinstance(tap.get(k), list) and tap[k])
    tap[key][0]["table_sha256"] = H.h("damaged")
    (d / "exact-tap.json").write_text(json.dumps(tap))
    rc, out = _anchors_cli(v7)
    row = next(r for r in out["anchors"] if (r["identity"], r["candidate"]) == (S.ID_R8A, "minimal"))
    assert rc == 3 and any("per-check sha256 differ" in x for x in row["problems"]), row

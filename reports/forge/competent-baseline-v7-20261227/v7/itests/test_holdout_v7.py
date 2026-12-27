"""O3 (DESIGN-O3 option B): v6 stage-P byte copies + the holdout_v7 binding, on SYNTHETIC laws in tmp v7 worlds.

Binding tests run in fresh child processes (one holdout per process; the child has no PYTEST_CURRENT_TEST, so the
copy's preh2_law reads the BOUND draw path, which is the point). The synthetic law is drawn by the unchanged rule
(preh2_draw.draw) from sha256(b"synthetic-v7-holdout-<kind>") into tmp/v7/holdout/<kind>/draw: never the real draw,
no beacon, no TSA. The admission is TEST-ONLY forced (attainability skipped), as v6 synhelp.admitted_syn_card."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import draw_v7 as D7
import v7_layout as L

V7 = L.O / "v7"
HL = V7 / "holdout" / "lib"
sys.path.insert(0, str(HL))
import holdout_v7 as HV  # noqa: E402  (module level imports no stage-P module)


def test_copies_are_v6_bytes(tmp_path):
    for copy, src in HV.COPIES.items():
        assert L.sha256_file(L.O / copy) == L.sha256_file(L.O / src), copy
    for copy, src in HV.DIFFED.items():     # declared diffs: v6 bytes + <copy>.v7.diff == the copy, byte for byte
        out = tmp_path / Path(copy).name
        subprocess.run(["patch", "-s", "-o", str(out), str(L.O / src), str(L.O / f"{copy}.v7.diff")], check=True,
                       capture_output=True)
        assert out.read_bytes() == (L.O / copy).read_bytes(), copy
        assert "parents[1]" not in (L.O / copy).read_text().split("import common", 1)[0], copy
    assert sorted(p.name for p in HL.glob("*.py")) == sorted(
        [Path(c).name for c in [*HV.COPIES, *HV.DIFFED] if c.startswith("v7/holdout/")] + ["holdout_v7.py"])
    assert not (V7 / "holdout" / "run").exists()   # the runner is the one shared v7 copy (harness/run, declared diff)


def test_identities_and_paths():
    assert HV.IDENTITIES == D7.IDENTITY
    p = HV.paths("H")
    assert p["draw"] == V7 / "holdout" / "H" / "draw" / "draw-result.json"
    assert p["ledger"] == V7 / "logs" / "holdout-H-runs.jsonl"
    assert "stage-P" not in " ".join(sys.modules) and not any(m in sys.modules for m in HV.STAGE_P)


def test_rebind_sources_same_bytes():
    tree = ast.parse(HV.RUNNER.read_text())
    src = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
               and getattr(n.targets[0], "id", "") == "BOUND_SOURCES")
    out = HV.rebind_sources(src, HV.RUNNER)
    assert len(out) == len(src)
    for s, r in zip(src, out):
        p = (V7 / r).resolve()
        if s.startswith("run/"):
            assert p == HV.RUNNER
        else:
            assert L.sha256_file(p) == L.sha256_file(L.O / "v6" / s), (s, r)
    assert "holdout/lib/preh2_host.py" in out and "holdout/lib/preh2_law.py" in out and "lib/common.py" in out
    with pytest.raises(HV.Refused, match="no v7/v6 file"):
        HV.rebind_sources(("lib/nope.py",), HV.RUNNER)


def _commit():
    return subprocess.run(["git", "-C", str(L.CHECKOUT), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def _child(code, *args, timeout=900):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and k != "PREH2_TEST_DRAW_RESULT"}
    pre = f"import sys; sys.path.insert(0, {str(HL)!r}); sys.path.insert(0, {str(V7 / 'harness' / 'lib')!r})\n"
    p = subprocess.run([sys.executable, "-B", "-c", pre + code, *map(str, args)], capture_output=True, text=True,
                       env=env, timeout=timeout)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


BIND = r"""
import json, sys
from pathlib import Path
import holdout_v7 as HV
v7, kind, co = Path(sys.argv[1]), sys.argv[2], tuple(sys.argv[3:5])
out = {}
if kind == "early":
    import types
    sys.modules["preh2_law"] = types.ModuleType("preh2_law")   # any stage-P module already in the process
    try:
        HV.bind("preH", v7=v7, checkout=co)
    except HV.Refused as e:
        out["early"] = str(e)
    print(json.dumps(out)); raise SystemExit
ns = HV.bind(kind, v7=v7, checkout=co)
c, Lw, A = ns["common"], ns["law"], ns["admit"]
out.update(id=c.ID_PREH2, dir=str(c.PREH2_DIR), step_b=str(c.PREH2_STEP_B), ledger=str(c.PREH2_LEDGER),
           schema=c.PREH2_MANIFEST_SCHEMA, draw=str(Lw.DRAW_RESULT), refused=list(Lw.REFUSED_IDS),
           common=c.__file__, patched=A.fresh_process_control.__module__, log=str(A.LOG), v6=str(A.V6),
           mods={m: sys.modules[m].__file__ for m in ("preh2_law", "preh2_host", "admit_preh2", "declare_preh2",
                                                      "receipt_preh2")})
try:
    HV.bind("H" if kind == "preH" else "preH", v7=v7, checkout=co)
except HV.Refused as e:
    out["second"] = str(e)
print(json.dumps(out))
"""


@pytest.mark.parametrize("kind", ["preH", "H"])
def test_bind_per_kind_fresh_process(tmp_path, kind):
    v7 = tmp_path / "v7"
    r = _child(BIND, v7, kind, L.CHECKOUT, _commit(), timeout=300)
    d = v7 / "holdout" / kind
    assert r["id"] == D7.IDENTITY[kind] and r["dir"] == str(d) and r["step_b"] == str(d / "step-B")
    assert r["ledger"] == str(v7 / "logs" / f"holdout-{kind}-runs.jsonl") and r["schema"] == HV.MANIFEST_SCHEMA
    assert r["draw"] == str(d / "draw" / "draw-result.json")
    assert r["log"] == str(v7 / "logs" / f"holdout-{kind}-admission.log")      # from the bound common, not patched
    assert r["common"] == str(V7 / "lib" / "common.py") and r["patched"] == "admit_preh2" and r["v6"] == str(V7)
    assert all(Path(f).parent == HL for f in r["mods"].values())
    assert HV.PRE2_ID in r["refused"] and (D7.IDENTITY["preH"] in r["refused"]) == (kind == "H")
    assert "already bound" in r["second"]
    assert not v7.exists()                      # binding writes nothing


def test_bind_refuses_after_early_import(tmp_path):
    assert "before the binding" in _child(BIND, tmp_path / "v7", "early", L.CHECKOUT, _commit(), timeout=300)["early"]


FLOW = r"""
import hashlib, json, os, sys
from pathlib import Path
import holdout_v7 as HV
v7, kind, checkout, commit = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
ns = HV.bind(kind, v7=v7, checkout=(checkout, commit))
c, Lw, H, R = ns["common"], ns["law"], ns["host"], ns["receipt"]
import preh2_draw as D, gap_v3
p = ns["paths"]
out = {}
R4, R3 = "t4_nash_v3_placement_r4", "t4_nash_v3_placement_r3"
def put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    c.write_json(path, doc)
    path.with_suffix(".sha256").write_text(f"{c.sha256_file(path)}  {path.name}\n")
    return path
# synthetic world: R0 / anchor / FC stand-ins and a synthetic preh2-law-draw-v1 law under the v7 identity
import stream_v7 as S, v7_layout as VL
contract = S.stream_contract()                       # the real R0 contract values (PRE2 card; same family)
r0 = v7 / "rule" / "RULE-RECEIPT.json"
sys.path.insert(0, str(HV.V7 / "declarations"))
import make_declarations_v7 as MD                    # R0 code binding as make_declarations_v7.r0 (children code_guard)
r0_sha = VL.write_receipt(r0, dict(schema="v7-rule-receipt-v1", synthetic=True, stream_contract=contract,
                                   code_sha256=VL.bound_code(),
                                   admission_code_sha256={q: VL.sha256_file(VL.O / q) for q in MD.ADMISSION_CODE},
                                   inputs_sha256={q: VL.sha256_file(VL.O / q) for q in MD.INPUT_FILES},
                                   tsa_ca_sha256=VL.sha256_file(VL.TSA_CA), environment=VL.environment(),
                                   environment_files=VL.environment_files()))
INIT = {"D": "d" * 64, "G": "e" * 64, "prior": "f" * 64}
refs_path = v7 / "declarations" / "stream-refs.json"
VL.write_receipt(refs_path, dict(schema="v7-stream-refs-v1", status="OK", rule_receipt_sha256=r0_sha,
                                 stream_references={S.ID_PRE2: dict(initial_models=INIT, initial_models_source="syn")}))
owner = put(v7 / "owner" / "OWNER-DECISIONS-v7.md", dict(synthetic="owner decisions"))
anchor = put(HV.anchor_path(kind, v7), dict(synthetic=True))
from particlegan import get_recipe
MIN = c.json_sha256(json.loads(json.dumps(get_recipe("minimal").to_dict())))     # the census rule (resolved_sha)
fc_doc = dict(synthetic=True, checkout=dict(commit=commit),
              candidates=[dict(name=R3, recipe_dict_sha256="a" * 64), dict(name="minimal", recipe_dict_sha256=MIN)],
              calibration_reference=dict(name=R4, recipe_dict_sha256="b" * 64))
fc = put(v7 / "commit" / "FIELD-COMMIT.json", fc_doc)
# a REVERIFIABLE synthetic draw (fix pass 4 item 3: check() re-verifies it in this process): the real archived v6
# PRE2 beacon block (real BLS), seed = seed_v7(this R0, its randomness, kind), the real exclusion set from the bound
# files, the unchanged draw rule; nothing is fetched
import draw_v7 as D7
f7 = D7.real_draw_fns()
beacon = D7._beacon_block(json.loads((VL.O / D7.PRE2_KEY).read_text())["beacon"])
r0doc = VL.read_receipt(r0)[0]
def make_draw(k, preh_path=None):
    p2, ph, _, inputs = D7.bound_law_refs(k, r0doc, pre2_draw=VL.O / D7.PRE2_KEY, preh_draw=preh_path,
                                          law_refs_fn=f7["law_refs_fn"])
    refs = D7.exclusion_refs(k, f7["base_refs_fn"](), p2, f7["mirror"], ph)
    seed = D7.seed_v7(r0_sha, beacon["randomness"], k)
    res = f7["draw_fn"](seed, refs, identity=HV.IDENTITIES[k])
    assert res["status"] == "ACCEPTED", res.get("rejected_counts")
    doc = dict(rule="v7-law-draw-v1", kind=k, status="ACCEPTED", identity=HV.IDENTITIES[k],
               result_sha256=VL.json_sha256(res), gate=dict(r_star=beacon["round"], synthetic=True),
               rule_receipt_sha256=r0_sha, recipes=[R3, "minimal", R4], beacon=beacon, seed_sha256=seed.hex(),
               exclusions=sorted(refs), exclusions_sha256=D7.exclusions_sha256(refs), inputs=inputs, result=res,
               reason=None, synthetic=True)
    path = v7 / "holdout" / k / "draw" / "draw-result.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    VL.write_receipt(path, doc)                      # canonical + sidecar, as draw_v7.draw writes it
    return path, res
preh = None
if kind == "H":     # the H exclusion and wrong-law sets need the accepted pre-H draw in the same tmp world
    preh, _ = make_draw("preH")
_, res = make_draw(kind, preh)
law, cat = Lw.DECLARED(), Lw.CATALOG()
out["law_bound"] = law.sha256() == res["law_sha256"] and str(Lw.DRAW_RESULT) == str(p["draw"])
out["law_name"] = law.name
out["draw_problems"] = HV.draw_problems(ns, rule_receipt=r0)
wrong = HV.wrong_laws(ns, preh)
out["wrong"] = sorted(wrong)
cand = dict(commit=commit, worktree=os.path.relpath(checkout, c.O), source_sha256=c.MASTER_SOURCE_SHA256,
            label=commit[:9], role="FC checkout (read only)")
card = HV.card(ns, draw_path=p["draw"], rule_receipt=r0, fc=fc_doc, fc_sha256=(fc, c.sha256_file(fc)),
               recipes=[R3, "minimal", R4], r4_host_sha256="c" * 64, law=law, catalog=cat, candidate=cand)
card["synthetic"] = True
gap_v3.check_card(card, "exact")
der, adm, _, _, _ = HV.admit(ns, card, law, wrong=wrong, attainability=False, fresh_process=False)
out["derived_admitted"] = bool(der["admitted"])
forced = dict(gap_v3._jsonable(adm), admitted=True, failures=[], label=None,
              fabricated="TEST ONLY: attainability skipped, admission forced")
card_path, c_sha = HV.freeze(ns, card, der, forced, build=dict(commit=commit), frozen_utc="2026-12-20T00:00:00Z")
try:
    HV.freeze(ns, card, der, forced, build=dict(commit=commit), frozen_utc="x")
except HV.Refused as e:
    out["refreeze"] = str(e)
try:
    HV.freeze_receipt(ns, rule_receipt=r0, anchor=anchor, field_commit=fc, frozen_utc="x", owner_doc=owner)
except HV.Refused as e:
    out["receipt_without_ref"] = str(e)
out["check_before"] = HV.check(ns, rule_receipt=r0)
sr_doc, _ = HV.stream_ref(ns, rule_receipt=r0, stream_refs=refs_path, checkout=checkout)
out["stream_ref"] = dict(budget=sr_doc["reference"]["update_budget"], n=len(sr_doc["reference"]["prefix_chain"]),
                         init=sr_doc["reference"]["initial_models"] == INIT, law=sr_doc["law_sha256"] == res["law_sha256"])
rec = HV.freeze_receipt(ns, rule_receipt=r0, anchor=anchor, field_commit=fc, frozen_utc="2026-12-20T00:00:00Z",
                        owner_doc=owner)
out["snapshot_bound"] = rec["owner_doc"]["path"].endswith("OWNER-DECISIONS-snapshot.md")
owner.write_text("owner appended a line\n")          # the mutable owner file changes: the receipt still verifies
out["check"] = HV.check(ns, rule_receipt=r0)
out["status"] = HV.status(kind, v7, out["check"])
out["status_bare_list"] = HV.status(kind, v7, list(out["check"]))      # kills 1c: an unchecked list is never ADMITTED
# item 9: the freeze receipt's anchor and FC shas must be the current ones
saved = anchor.read_bytes()
anchor.write_bytes(saved + b" ")
out["moved_anchor_check"] = HV.check(ns, rule_receipt=r0)
anchor.write_bytes(saved)
# item 3: check() re-verifies the draw (a forged beacon signature in the stored draw is seen)
dsaved = p["draw"].read_bytes()
dd = json.loads(dsaved)
dd["beacon"] = dict(dd["beacon"], signature="00" * 96)
p["draw"].unlink()
p["draw"].with_suffix(".sha256").unlink()            # E28: a sidecar never rebinds a name to other bytes
VL.write_receipt(p["draw"], dd)                      # a well-formed (canonical, sidecar-bound) forged draw
out["forged_draw_check"] = HV.check(ns, rule_receipt=r0)
out["forged_status"] = HV.status(kind, v7, out["forged_draw_check"])
p["draw"].write_bytes(dsaved)
p["draw"].with_suffix(".sha256").write_text(f"{c.sha256_file(p['draw'])}  {p['draw'].name}\n")
out["receipt_ok"] = R.verify(p["receipt"], p["dir"]) == []
out["state"] = gap_v3.card_state(json.loads(card_path.read_text()))[0]
# damage: a changed frozen card breaks the chain and the receipt
saved = card_path.read_bytes()
card_path.write_bytes(saved + b" ")
out["damaged_receipt"] = bool(R.verify(p["receipt"], p["dir"]))
out["damaged_check"] = HV.check(ns, rule_receipt=r0)
card_path.write_bytes(saved)
saved = p["stream_ref"].read_bytes()
p["stream_ref"].write_bytes(saved + b" ")
out["damaged_ref_check"] = HV.check(ns, rule_receipt=r0)
p["stream_ref"].write_bytes(saved)
# the runner: the shared v7 copy with FIELD = FC; BOUND_SOURCES rebound; preflight refusals (nothing trains)
rp = HV.runner(ns, HV.field_of(fc, [R3, "minimal", R4], c_sha))
out["bound_sources"] = list(rp.BOUND_SOURCES)
card_doc, _, _ = rp.load_card(card_path, p["dir"], law)
out["runner_card"] = card_doc["id"]
for name in ("gan", R3, R4):   # gan: outside the FC; R3/R4: the synthetic census/host shas refuse
    try:
        rp.run(card_path, v7 / "runs" / name, name, candidates_dir=fc.parent, manifest_dir=p["dir"], receipt=p["receipt"])
    except Exception as e:
        out[f"run_{name}"] = f"{type(e).__name__}: {e}"
out["ledger_exists"] = p["ledger"].exists()
out["control10"] = ns["admit"].fresh_process_control(score=True)   # the copy's own control 10 (no patch)
# blocker 2: a 2-update SYNTHETIC plumbing cell through the real runner copy + h1_host.exact_run with the rebound
# BOUND_SOURCES (v3_paths resolved against common.V3 = v7); a synthetic fixture class (never the real host) and a
# synthetic ledger, as v6 test_run_preh2. The cell is INCOMPLETE by construction (prefix) and never a number.
assert rp.resolved_sha("minimal") == MIN
Syn = type("SynHoldout", (H.PreH2Fixture,), dict(__module__="itest_holdout"))
cell_dir = v7 / "runs" / kind / kind / "minimal"
syn_ledger = v7 / "logs" / "syn-holdout-runs.jsonl"
cell = rp.run(card_path, cell_dir, "minimal", candidates_dir=fc.parent, steps=2, manifest_dir=p["dir"],
              receipt=p["receipt"], ledger=syn_ledger, fixture_class=Syn, log_name=str(v7 / "logs" / "syn-run"))
out.update(cell_status=cell["status"], cell_dir=str(cell_dir), syn_ledger=str(syn_ledger), fc=str(fc),
           man_sha=c_sha, v3=str(c.V3), host_class=cell.get("host_class"), real_ledger=p["ledger"].exists(),
           v3_source=json.loads((cell_dir / "host" / "receipt.json").read_text()).get("v3_source"),
           v3_expected={s: c.sha256_file(c.V3 / s) for s in rp.BOUND_SOURCES}, ledger_path=str(p["ledger"]))
print(json.dumps(out))
"""


@pytest.mark.slow
@pytest.mark.parametrize("kind", ["preH", "H"])
def test_synthetic_admission_freeze_receipt_runner(tmp_path, kind):
    v7 = tmp_path / "v7"
    r = _child(FLOW, v7, kind, L.CHECKOUT, _commit())
    assert r["law_bound"] and r["law_name"] == D7.IDENTITY[kind]
    assert r["wrong"] == sorted(["h1", "preh1", "pre2", *(["preh"] if kind == "H" else [])])
    assert "never rewritten" in r["refreeze"]
    assert r["receipt_ok"] and r["state"] == "ADMITTED" and r["damaged_receipt"]
    # items 1, 2, 5: no receipt without the stream reference; check() is clean only after the receipt; the mutable
    # owner file is bound as a snapshot (editing it afterwards does not break the receipt); damage is seen
    assert "no holdout stream reference" in r["receipt_without_ref"]
    assert r["check_before"] == ["no stream-ref.json"]
    assert r["stream_ref"] == dict(budget=1200, n=1200, init=True, law=True), r["stream_ref"]
    assert r["draw_problems"] == [], r["draw_problems"]
    assert r["snapshot_bound"] and r["check"] == [] and r["status"] == "ADMITTED"
    assert r["status_bare_list"] == "BLOCKED"
    assert any("freeze receipt anchor is not the current" in x for x in r["moved_anchor_check"]), r["moved_anchor_check"]
    assert r["forged_draw_check"][0].startswith("draw reverify:") and r["forged_status"] == "BLOCKED"
    assert any("freeze receipt" in x for x in r["damaged_check"]), r["damaged_check"]
    assert any("stream reference" in x for x in r["damaged_ref_check"]), r["damaged_ref_check"]
    assert r["runner_card"] == D7.IDENTITY[kind]
    assert "holdout/lib/preh2_law.py" in r["bound_sources"]
    assert "not in the v7 field commitment" in r["run_gan"], r["run_gan"]
    for n in ("t4_nash_v3_placement_r3", "t4_nash_v3_placement_r4"):   # refused before any training or ledger line
        assert "resolves differently from the FC census" in r[f"run_{n}"], r[f"run_{n}"]
    assert not r["ledger_exists"]
    assert r["control10"]["passed"], r["control10"]
    assert r["control10"]["after"]["h1"] == r["control10"]["before"]["h1"]
    # blocker 2: exact_run accepted the rebound sources; every recorded source sha is present and equal to the bytes
    assert r["cell_status"] == "INCOMPLETE" and r["host_class"] == "itest_holdout.SynHoldout"
    assert r["v3_source"] == r["v3_expected"] and len(r["v3_source"]) == 9, r["v3_source"]
    assert {k for k in r["v3_source"] if k.startswith("../v6/")} and {k for k in r["v3_source"] if
                                                                       k.startswith("holdout/lib/")}
    for k, sha in r["v3_source"].items():
        if k.startswith(("../v6/", "holdout/lib/", "lib/")):
            assert sha == L.sha256_file(L.O / "v6" / "lib" / Path(k).name), k
    assert not r["real_ledger"]
    _scoring_controls(r, kind, v7)


def _scorer(kind, r, v7):
    import records_v7 as RC
    py = ["env", "-u", "PYTEST_CURRENT_TEST", "-u", "PREH2_TEST_DRAW_RESULT", sys.executable, "-B"]
    extra = ["--v7", str(v7), "--checkout", str(L.CHECKOUT), "--commit", _commit(), "--fc", r["fc"],
             "--manifest-sha256", r["man_sha"]]
    return RC.holdout_scorer(kind, python=py, extra=extra)


def _cli(kind, r, v7, cmd):
    """``holdout_v7.py <cmd>`` (check) in a fresh process on the synthetic world; returns its last JSON line."""
    argv = ["env", "-u", "PYTEST_CURRENT_TEST", "-u", "PREH2_TEST_DRAW_RESULT", sys.executable, "-B",
            str(HL / "holdout_v7.py"), cmd, "--kind", kind, "--v7", str(v7), "--checkout", str(L.CHECKOUT),
            "--commit", _commit(), "--fc", r["fc"], "--manifest-sha256", r["man_sha"]]
    p = subprocess.run(argv, capture_output=True, text=True, timeout=600)
    return json.loads(p.stdout.strip().splitlines()[-1])


def _run_cli(kind, r, v7, out, recipe="minimal"):
    """``holdout_v7.py run`` in a fresh process; returns its output (it must refuse: nothing trains)."""
    argv = ["env", "-u", "PYTEST_CURRENT_TEST", "-u", "PREH2_TEST_DRAW_RESULT", sys.executable, "-B",
            str(HL / "holdout_v7.py"), "run", "--kind", kind, "--recipe", recipe, "--out", str(out), "--v7", str(v7),
            "--checkout", str(L.CHECKOUT), "--commit", _commit(), "--fc", r["fc"], "--manifest-sha256", r["man_sha"]]
    cj = Path(out, "cell.json")
    before = cj.read_bytes() if cj.exists() else None
    p = subprocess.run(argv, capture_output=True, text=True, timeout=600)
    assert p.returncode != 0 and (cj.read_bytes() if cj.exists() else None) == before, (p.stdout[-500:], p.stderr[-500:])
    return p.stdout + p.stderr


def _scoring_controls(r, kind, v7):
    """Blocker 1: the holdout scorer (records_v7.holdout_scorer -> holdout_v7 score, fresh process) on the synthetic
    cell: the synthetic host is INVALID; with the host class and ledger line made to look real, the prefix cell scores
    INCOMPLETE (no number); a flipped cell.json (COMPLETE/PASS) is INVALID, never PASS; another identity is INVALID;
    a holdout without a frozen card scores nothing (no fallback to the v6 PRE2 card or scorer)."""
    sc = _scorer(kind, r, v7)
    cell_dir = Path(r["cell_dir"])
    cp = cell_dir / "cell.json"
    ident = D7.IDENTITY[kind]
    rec = sc(kind, "minimal", cell_dir)
    assert rec["status"] == "INVALID" and "host_class" in rec["reason"], rec
    keep = cp.read_text()
    cell = json.loads(keep)
    cp.write_text(json.dumps(dict(cell, host_class="preh2_host.PreH2Fixture")))
    Path(r["ledger_path"]).write_text(Path(r["syn_ledger"]).read_text())      # the run's line, in the holdout ledger
    rec = sc(kind, "minimal", cell_dir)         # no law-ledger START: a direct run is never counted (item 1)
    assert rec["status"] == "INVALID" and "law ledger" in rec["reason"], rec
    assert "law ledger not open" in _run_cli(kind, r, v7, cell_dir.parent / "minimal")   # item 1: no direct run
    import ledger_v7 as LG
    law = json.loads((v7 / "holdout" / kind / "draw" / "draw-result.json").read_text())["result"]["law_sha256"]
    LG.open_law(v7 / "logs" / f"law-{kind}-observations.jsonl", kind, law, ["minimal", "x"] if kind == "H" else ["minimal"])
    LG.start(v7 / "logs" / f"law-{kind}-observations.jsonl", ["minimal", "x"] if kind == "H" else ["minimal"],
             out=({"minimal": os.path.relpath(cell_dir, v7.parent), "x": os.path.relpath(cell_dir.parent / "x", v7.parent)}
                  if kind == "H" else os.path.relpath(cell_dir, v7.parent)))
    rec = sc(kind, "minimal", cell_dir)
    assert rec["status"] == "INCOMPLETE" and rec.get("verdict") in (None, "INCOMPLETE"), rec
    # fix pass 5 item 1 (positive end-to-end): the real ``check`` CLI (fresh process: code_guard, real draw functions,
    # loaded_code_problems) is ADMITTED, and ``run`` on the START's out dir passes start_problems + check + code_guard
    # and reaches the runner, which refuses only because that cell already exists (nothing trains)
    ck = _cli(kind, r, v7, "check")
    assert ck.get("status") == "ADMITTED" and ck.get("problems") == [], ck
    out = _run_cli(kind, r, v7, cell_dir)
    assert "holdout run refused" not in out and "code guard" not in out and '"refused"' in out, out
    # a START for minimal does not cover another out dir (exact equality, not a prefix), nor an unstarted recipe
    assert "is not the output dir" in _run_cli(kind, r, v7, cell_dir.parent / "elsewhere")
    assert "is not the output dir" in _run_cli(kind, r, v7, cell_dir / "minimal")
    assert "no ledger START for gan" in _run_cli(kind, r, v7, cell_dir.parent / "gan", recipe="gan")
    assert "v1" not in rec or rec["v1"] is None
    cp.write_text(json.dumps(dict(cell, host_class="preh2_host.PreH2Fixture", status="COMPLETE", verdict="PASS")))
    rec = sc(kind, "minimal", cell_dir)
    assert rec["status"] == "INVALID", rec
    cp.write_text(keep)
    assert sc("api-line1d-preh2-exact", "minimal", cell_dir)["status"] == "INVALID"
    other = "H" if kind == "preH" else "preH"
    if not (v7 / "holdout" / other / f"{D7.IDENTITY[other]}.json").exists():
        rec = _scorer(other, r, v7)(other, "minimal", cell_dir)
        assert rec["status"] == "INVALID" and "nothing is scored" in rec["reason"], rec
    Path(r["ledger_path"]).unlink()
    rec = sc(kind, "minimal", cell_dir)         # no holdout ledger line -> INVALID (provenance), never the prefix label
    assert rec["status"] == "INVALID" and rec.get("identity") in (ident, kind), rec


def test_status_needs_checked_result(tmp_path):
    """Kills 1c: status() is ADMITTED only for an empty Checked (check() ran), never for a bare empty list."""
    d = HV.paths("preH", tmp_path / "v7")["draw"]
    assert HV.status("preH", tmp_path / "v7", HV.Checked()) == "NOT_DRAWN"
    d.parent.mkdir(parents=True)
    d.write_text(json.dumps(dict(status="ACCEPTED")))
    assert HV.status("preH", tmp_path / "v7", []) == "BLOCKED"
    assert HV.status("preH", tmp_path / "v7", HV.Checked()) == "ADMITTED"
    assert HV.status("preH", tmp_path / "v7", HV.Checked(["card NOT_ADMITTED"])) == "NOT_ADMITTED"
    assert HV.status("preH", tmp_path / "v7", HV.Checked(["x"])) == "BLOCKED"
    d.write_text(json.dumps(dict(status="BLOCKED")))
    assert HV.status("preH", tmp_path / "v7", HV.Checked()) == "BLOCKED"


def _check_world(tmp_path, monkeypatch, draw_bad=()):
    """A minimal holdout tree for check() unit tests: draw_problems and law_of_draw stubbed (check stops after the
    anchor/FC comparison), receipt.verify clean, card ADMITTED."""
    import types
    v7 = tmp_path / "v7"
    p = HV.paths("preH", v7)
    for k in ("draw", "card", "stream_ref"):
        p[k].parent.mkdir(parents=True, exist_ok=True)
        p[k].write_text("{}")
    anchor, fc = HV.anchor_path("preH", v7), v7 / "commit" / "FIELD-COMMIT.json"
    for f in (anchor, fc):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f.name)
    p["receipt"].write_text(json.dumps(dict(anchor=dict(sha256=HV._sha(anchor)), field_commit=dict(sha256=HV._sha(fc)))))
    for q in (p["receipt"], p["stream_ref"], p["dir"] / "manifest.json"):     # E28: a complete (DONE) freeze
        q.write_text(q.read_text() if q.exists() else "{}")
        q.with_suffix(".sha256").write_text(f"{HV._sha(q)}  {q.name}\n")
    monkeypatch.setitem(sys.modules, "gap_v3", types.SimpleNamespace(card_state=lambda c: ("ADMITTED",)))
    monkeypatch.setattr(HV, "draw_problems", lambda ns, rule_receipt: list(draw_bad))

    def no_law(ns, path):
        raise KeyError("stub")
    monkeypatch.setattr(HV, "law_of_draw", no_law)
    ns = dict(kind="preH", v7=v7, paths=p, receipt=types.SimpleNamespace(verify=lambda a, b: []))
    return ns, anchor, fc


def test_check_reverifies_draw_first(tmp_path, monkeypatch):
    """Item 11 (check_reverify, fast): check() starts from the in-process draw re-verification; its problems are
    never dropped."""
    ns, _, _ = _check_world(tmp_path, monkeypatch, draw_bad=["draw reverify: bls"])
    out = HV.check(ns, rule_receipt=tmp_path / "R0.json")
    assert out[0] == "draw reverify: bls" and isinstance(out, HV.Checked)
    ns, _, _ = _check_world(tmp_path / "b", monkeypatch)
    assert not any(x.startswith("draw reverify") for x in HV.check(ns, rule_receipt=tmp_path / "R0.json"))


def test_check_anchor_and_fc_are_current(tmp_path, monkeypatch):
    """Item 11 (check_anchor, fast): the freeze receipt's anchor and FC shas must be the current files'."""
    ns, anchor, fc = _check_world(tmp_path, monkeypatch)
    ok = HV.check(ns, rule_receipt=tmp_path / "R0.json")
    assert not any("freeze receipt" in x for x in ok), ok
    anchor.write_text("moved")
    assert any("freeze receipt anchor is not the current FLOOR-COMMIT.json" in x
               for x in HV.check(ns, rule_receipt=tmp_path / "R0.json"))
    anchor.write_text(anchor.name)
    fc.write_text("other FC")
    assert any("freeze receipt field_commit is not the current" in x
               for x in HV.check(ns, rule_receipt=tmp_path / "R0.json"))


def test_start_problems_exact_out(tmp_path):
    """Item 11 (start_exact, fast): ``run`` needs a START whose out IS the given dir (no prefix, child or sibling
    match), a started recipe, and for __rerun<k> the k-th RERUN line with this decision."""
    import ledger_v7 as LG
    v7 = tmp_path / "v7"
    p = HV.paths("preH", v7)
    law = "a" * 64
    p["draw"].parent.mkdir(parents=True)
    p["draw"].write_text(json.dumps(dict(result=dict(law_sha256=law))))
    LG.open_law(p["law_ledger"], "preH", law, ["candA", "candB"])
    out = v7 / "runs" / "preH" / "preH" / "candA"
    LG.start(p["law_ledger"], ["candA"], out=os.path.relpath(out, v7.parent))
    ns = dict(kind="preH", v7=v7, paths=p)
    assert HV.start_problems(ns, "candA", out) == []
    for bad in (out / "candA", out.parent / "candAx", v7 / "runs" / "elsewhere" / "candA"):
        assert "is not the output dir" in HV.start_problems(ns, "candA", bad)[0], bad
    assert "no ledger START for candB" in HV.start_problems(ns, "candB", out.parent / "candB")[0]
    assert "no RERUN line 1" in HV.start_problems(ns, "candA", out.parent / "candA__rerun1", "d" * 64)[0]


def test_freeze_receipt_refusal_writes_nothing(tmp_path, monkeypatch):
    """Fix pass 4 item 8: every check runs before any write; a NOT_ADMITTED (or broken-chain) refusal leaves no owner
    snapshot behind, so a later freeze is not stuck on "exists (never rewritten)"."""
    import types
    p = HV.paths("preH", tmp_path / "v7")
    p["stream_ref"].parent.mkdir(parents=True, exist_ok=True)
    p["stream_ref"].write_text("{}")
    p["card"].parent.mkdir(parents=True, exist_ok=True)
    p["card"].write_text("{}")
    owner = tmp_path / "OWNER.md"
    owner.write_text("owner")
    monkeypatch.setitem(sys.modules, "gap_v3", types.SimpleNamespace(card_state=lambda c: ("NOT_ADMITTED",)))
    ns = dict(kind="preH", paths=p, common=None, receipt=None,
              host=types.SimpleNamespace(freeze_chain=lambda d: ({}, "c" * 64, "b" * 64)))
    kw = dict(rule_receipt=owner, anchor=owner, field_commit=owner, frozen_utc="t", owner_doc=owner)
    with pytest.raises(HV.Refused, match="NOT_ADMITTED"):
        HV.freeze_receipt(ns, **kw)
    assert not p["owner_snapshot"].exists() and not p["receipt"].exists()

    def broken(d):
        raise HV.Refused("chain broken")
    ns["host"] = types.SimpleNamespace(freeze_chain=broken)
    with pytest.raises(HV.Refused, match="chain broken"):
        HV.freeze_receipt(ns, **kw)
    assert not p["owner_snapshot"].exists()


def test_combine_rule():
    bad = lambda i, n, st, why, **kw: dict(identity=i, candidate=n, status=st, reason=why, **kw)  # noqa: E731
    PASS = dict(status="COMPLETE", verdict="PASS")
    assert HV.combine(bad, "x", "r", PASS, dict(status="COMPLETE", verdict="PASS"), "VALID", "") == PASS
    assert HV.combine(bad, "x", "r", PASS, dict(status="COMPLETE", verdict="FAIL"), "VALID", "")["status"] == "INVALID"
    fail = dict(status="COMPLETE", verdict="FAIL")
    r = HV.combine(bad, "x", "r", fail, dict(status="COMPLETE", verdict="FAIL"), "INVALID", "ledger")
    assert r["status"] == "INVALID" and r["underlying"]["verdict"] == "FAIL"          # never FAIL without provenance
    assert HV.combine(bad, "x", "r", dict(status="ERROR"), dict(status="COMPLETE"), "VALID", "")["status"] == "INVALID"
    d = dict(status="DIVERGED", verdict="FAIL")
    assert HV.combine(bad, "x", "r", d, dict(status="DIVERGED", verdict="FAIL"), "VALID", "") == d


def test_admission_code_binds_holdout():
    import make_declarations_v7 as MD
    assert set(MD.ADMISSION_CODE) == {"v5/lib/preh1_draw.py", "v6/lib/preh2_draw.py", "v6/lib/preh2_law.py",
                                     *HV.BOUND_CODE}
    assert MD.POST_R0_ALLOWLIST == ()
    assert set(HV.bound_code()) == set(HV.BOUND_CODE)
    bc = L.bound_code()
    for r in ("v7/holdout/lib/holdout_v7.py", "v7/holdout/lib/preh2_law.py", "v7/lib/common.py",
              "v7/harness/run/run_preh2.py.v7.diff"):
        assert r in bc, r


def test_holdout_job_cmd():
    import run_selection_v7 as RS
    argv = RS.make_holdout_job_cmd(python=["py"])("H", D7.IDENTITY["H"], "rX", "/o")
    assert argv == ["py", str(HL / "holdout_v7.py"), "run", "--kind", "H", "--recipe", "rX", "--out", "/o"]
    with pytest.raises(L.Refused, match="preH/H only"):
        RS.make_holdout_job_cmd(python=["py"])("floor", "x", "rX", "/o")


LOADED = r"""
import json, sys
from pathlib import Path
import holdout_v7 as HV
v7, kind, co = Path(sys.argv[1]), sys.argv[2], tuple(sys.argv[3:5])
ns = HV.bind(kind, v7=v7, checkout=co)
rp = HV.runner(ns, lambda _=None: {})
sys.path.insert(0, str(HV.V7 / "declarations"))
import v7_layout as L, make_declarations_v7 as MD, records_v7, score_cells_v7, draw_v7, ledger_v7  # noqa
doc = dict(code_sha256=L.bound_code(), admission_code_sha256={p: L.sha256_file(L.O / p) for p in MD.ADMISSION_CODE},
           inputs_sha256={p: L.sha256_file(L.O / p) for p in MD.INPUT_FILES})
ok = L.loaded_code_problems(doc)
# fix pass 5 item 1: the real draw functions (v6 preh2_draw -> v5 preh1_draw, ...) and the selection/records/result
# modules the real holdout gates load are bound too; without v5/lib/preh1_draw.py in R0 they would not be
fns = draw_v7.real_draw_fns()
sys.path.insert(0, str(HV.V7 / "selection"))
import run_selection_v7, result_v7, rank_v7  # noqa
ok += L.loaded_code_problems(doc)
loaded = sorted(L.module_map().values())
unbound = L.loaded_code_problems(dict(doc, admission_code_sha256={p: s for p, s in doc["admission_code_sha256"].items()
                                                                   if p != "v5/lib/preh1_draw.py"}))
sys.path.insert(0, str(HV.V7 / "itests"))
import v7help  # noqa  (a sidecar module under O that R0 does not bind)
bad = L.loaded_code_problems(doc)
n = len(L.module_map())
print(json.dumps(dict(ok=ok, bad=bad, n=n, loaded=loaded, unbound=unbound)))
"""


@pytest.mark.parametrize("kind", ["preH", "H"])
def test_loaded_modules_are_all_bound(tmp_path, kind):
    """Item 10 (fix pass 3): in a bound holdout child (copies, runner, v6 host code) plus the v7 scorers, every loaded
    module under O is bound by an R0 built like make_declarations_v7.r0 (code, admission code, input shas); the
    negative control (an unbound sidecar module, itests/v7help) is reported."""
    r = _child(LOADED, tmp_path / "v7", kind, L.CHECKOUT, _commit(), timeout=300)
    assert r["n"] > 20 and r["ok"] == [], r["ok"]
    assert "v5/lib/preh1_draw.py" in r["loaded"] and "v6/lib/preh2_draw.py" in r["loaded"], r["loaded"]
    assert any("preh1_draw" in x for x in r["unbound"]), r["unbound"]          # item 1: the binding is load-bearing
    assert any(x.startswith("v7help: v7/itests/v7help.py") for x in r["bad"]), r["bad"]


def _guard_r0(path, **kw):
    import make_declarations_v7 as MD
    doc = dict(schema="v7-rule-receipt-v1", code_sha256=L.bound_code(), admission_code_sha256={},
               inputs_sha256={p: L.sha256_file(L.O / p) for p in MD.INPUT_FILES},
               tsa_ca_sha256=L.sha256_file(L.TSA_CA), environment=L.environment(),
               environment_files=L.environment_files())
    doc.update(kw)
    L.write_receipt(path, doc)
    return path


def test_code_guard_refuses_changed_or_unbound(tmp_path):
    """code_guard (children): a bound file whose bytes differ from R0, or an unbound loaded module, refuses."""
    r0 = _guard_r0(tmp_path / "R0.json")
    bc = L.bound_code()
    assert L.code_guard(r0, modules={})
    k = "v7/harness/lib/rank_v7.py"
    r1 = _guard_r0(tmp_path / "R1.json", code_sha256=dict(bc, **{k: L.sha256_bytes(b"x")}))
    with pytest.raises(L.Refused, match="rank_v7"):
        L.code_guard(r1, modules={})
    fake = type(sys)("sidecar")
    fake.__file__ = str(V7 / "itests" / "v7help.py")
    with pytest.raises(L.Refused, match="sidecar"):
        L.code_guard(r0, modules={"sidecar": fake})


def test_code_guard_rehashes_inputs_ca_and_environment(tmp_path, monkeypatch):
    """Kills 8b/8c (item 5): children re-hash every R0 input, require R0's pinned TSA CA and the running versions."""
    import make_declarations_v7 as MD
    r0 = _guard_r0(tmp_path / "R0.json")
    k = MD.INPUT_FILES[0]
    bad = _guard_r0(tmp_path / "R1.json", inputs_sha256={k: L.sha256_bytes(b"x")})
    with pytest.raises(L.Refused, match="inputs.*changed since R0"):
        L.code_guard(bad, modules={})
    nothing = _guard_r0(tmp_path / "R2.json", inputs_sha256={})
    with pytest.raises(L.Refused, match="binds no inputs"):
        L.code_guard(nothing, modules={})
    other_ca = tmp_path / "ca.pem"
    other_ca.write_text("not the pinned CA")
    with pytest.raises(L.Refused, match="TSA trust anchor"):
        L.code_guard(r0, modules={}, cafile=other_ca)
    env = L.environment()
    monkeypatch.setattr(L, "environment", lambda: dict(env, torch="0.0"))
    with pytest.raises(L.Refused, match="environment"):
        L.code_guard(r0, modules={})


def test_pinned_tsa_ca_and_interpreter():
    """Item 5: the TSA trust anchor is the pinned DigiCert root file (not the OS bundle); children run the pinned
    v6/py.txt interpreter, never sys.executable."""
    import shlex
    assert L.TSA_CA.is_file() and "BEGIN CERTIFICATE" in L.TSA_CA.read_text()
    assert L.sha256_file(L.TSA_CA) != L.sha256_file("/etc/ssl/cert.pem")
    argv, line = L.interpreter(), shlex.split(L.PY_TXT.read_text())
    assert sys.executable not in argv and argv[1] == "UV_OFFLINE=1"            # fix pass 6 item 10: offline children
    assert argv[argv.index("run") + 1] == "--offline" and [x for x in argv if x not in ("UV_OFFLINE=1", "--offline")] \
        == line and "--offline" not in line
    ef = L.environment_files()                                                 # fix pass 6 item 10: range-pinned media
    assert {f"{d}/RECORD" for d in ("torch", "numpy", "scipy", "matplotlib", "pillow")} <= set(ef)
    assert "--with-editable" in line and any(x.startswith("Pillow>=") for x in line) and \
        any(x.startswith("matplotlib>=") for x in line)


ROOTS = r"""
import json, sys
from pathlib import Path
import holdout_v7 as HV
v7, kind, co = Path(sys.argv[1]), sys.argv[2], tuple(sys.argv[3:5])
before = list(sys.path)
ns = HV.bind(kind, v7=v7, checkout=co)
import receipt_preh2, admit_preh2, declare_preh2, preh2_chain
rp = HV.runner(ns, lambda _=None: {})
src = (HV.HERE / "admit_preh2.py").read_text()
argv = src.split("def fresh_process_control", 1)[1].split("capture_output", 1)[0]
print(json.dumps(dict(receipt=receipt_preh2.__file__, admit=admit_preh2.__file__, declare=declare_preh2.__file__,
                      runner=rp.__file__, chain=preh2_chain.__file__, log=str(admit_preh2.LOG),
                      declare_v6=str(declare_preh2.V6), runner_v6=str(rp.V6), receipt_v6=str(receipt_preh2.V6),
                      fresh_argv=argv, added=[p for p in sys.path if p not in before],
                      missing=[p for p in sys.path if p not in before and not Path(p).exists()])))
"""


@pytest.mark.parametrize("kind", ["preH", "H"])
def test_copy_roots_fresh_process(tmp_path, kind):
    """Item 11 (fix pass 3): the copies' roots come from the bound common: admit's LOG, FRESH's lib (holdout_v7.py
    fresh -> this lib) and the imported receipt_preh2 resolve to the intended files without bind() patching any module
    attribute; no missing directory is put on sys.path."""
    v7 = tmp_path / "v7"
    r = _child(ROOTS, v7, kind, L.CHECKOUT, _commit(), timeout=300)
    assert r["receipt"] == str(HL / "receipt_preh2.py") and r["admit"] == str(HL / "admit_preh2.py")
    assert r["declare"] == str(HL / "declare_preh2.py") and r["runner"] == str(HV.RUNNER)
    assert r["chain"] == str(L.O / "v6" / "lib" / "preh2_chain.py")
    assert r["log"] == str(v7 / "logs" / f"holdout-{kind}-admission.log")
    assert r["declare_v6"] == str(L.O / "v6") and r["runner_v6"] == r["receipt_v6"] == str(V7)
    assert 'HOLDOUT_LIB / "holdout_v7.py"), "fresh"' in r["fresh_argv"] and "V6 / \"lib\"" not in r["fresh_argv"]
    assert not r["missing"], r["missing"]
    assert not any(a.startswith(str(V7 / "holdout" / "run")) or a.endswith(("harness/preh2", "holdout/controls"))
                   for a in r["added"]), r["added"]

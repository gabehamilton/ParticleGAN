"""make_declarations_v7 and run_selection_v7 in tmp worlds (local TSA, fake beacon/draw, fake runner); barrier,
forbidden fallback and fresh-process import-order controls."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import ledger_v7 as LG
import make_declarations_v7 as MD
import recipe_v7 as RV
import run_selection_v7 as RS
import stream_v7 as S
import v7help as H

FAKE_RUNNER = ("import sys, time, pathlib; p = pathlib.Path(sys.argv[1]); p.mkdir(parents=True, exist_ok=True); "
               "(p / 'cell.json').write_text('{\"finished\": %d}' % time.time()); print('ran', p.name)")  # E39


def slow(tsa):
    """Token transport that waits past the TSA's 1 s accuracy, so consecutive tokens are strictly ordered."""
    import time

    def post(url, query):
        time.sleep(1.05)
        return tsa.post(url, query)
    return post


def fake_cmd(phase, identity, recipe, out):
    return [sys.executable, "-B", "-c", FAKE_RUNNER, str(out)]


@pytest.fixture
def tlog(tmp_path, monkeypatch):
    monkeypatch.setattr(MD, "LOG", L.JLog(tmp_path / "decl.log"))
    return tmp_path / "decl.log"


# ---------------------------------------------------------------- declarations
FDL = int(time.time()) + 86400            # E19: an FC floor deadline within R0's 7-day cap after the FC token


def _cands(d, repo_dir):
    """Candidate files + a synthetic git checkout; returns the checkout path."""
    repo, head = H.fake_repo(repo_dir)
    H.write_json(d / "FIELD.json", dict(preference_order=["candA", "candB"], calibration_reference=dict(name=CM.R4),
                                        entry_stop_rule=dict(text=H.STOP_RULE,
                                                             sha256=L.sha256_bytes(H.STOP_RULE.encode()),
                                                             frozen_before_arm1=True),
                                        arm_counts=dict(total=5, discarded=3), floor_deadline_unix=FDL))
    for n in ("candA", "candB"):
        H.write_json(d / n / "ARMS.json", dict(parent="t4_nash_v3_placement", delta={"lr": 0.02}, commit=head, arms=2))
    H.candidate_files(d)
    return repo


def _pin(monkeypatch):
    """The synthetic checkout's r4 resolves to H.R4_SHA; pin R0 to it (the real pin is asserted separately)."""
    monkeypatch.setattr(MD, "r4_pin", lambda root=None: dict(name=CM.R4, recipe_dict_sha256=H.R4_SHA, source="test"))


def _decl(tmp_path, tsa, monkeypatch, entry=True):
    """Synthetic checkout + candidates, R0 (stamped; checkout commit = its HEAD), stamped entry/stop rule."""
    _pin(monkeypatch)
    repo = _cands(tmp_path / "cands", tmp_path / "repo")
    MD.r0(created="x", out_dir=tmp_path / "rule", post=slow(tsa), cafile=tsa.cafile, checkout=repo)
    if entry:
        MD.entry(created="x", text=H.STOP_RULE, cand_dir=tmp_path / "cands", post=slow(tsa), cafile=tsa.cafile)
    return tmp_path / "rule" / "RULE-RECEIPT.json", repo


def test_r0_fc_from_real_cards(tmp_path, tsa, tlog):
    repo = _cands(tmp_path / "cands", tmp_path / "repo")
    sha, tok = MD.r0(created="2026-12-19T00:00:00Z", out_dir=tmp_path / "rule", post=slow(tsa), cafile=tsa.cafile,
                     checkout=repo)
    doc, _ = L.read_receipt(tmp_path / "rule" / "RULE-RECEIPT.json", CM.SCHEMA_R0)
    assert doc["update_budgets"][S.ID_R8H] == 2400 and doc["update_budgets"]["preH"] == 1200
    assert doc["stream_contract"]["preH"] == dict(update_budget=1200, batch_size=128, seed=0)
    assert sorted(doc["spent_laws"]) == sorted(MD.SPENT_LAWS.values()) and not CM._round_keys(doc)
    assert doc["code_sha256"] == L.bound_code() and doc["post_r0_allowlist"] == []
    assert sorted(doc["admission_code_sha256"]) == sorted(MD.ADMISSION_CODE)
    assert "v7/harness/lib/commit_v7.py" in doc["code_sha256"] and "v6.1/lib/stream_v61.py" in doc["code_sha256"]
    # item 9 / E15: R0 binds the data inputs (real files, current bytes), the pinned TSA CA, the checkout commit,
    # the versions; E17: the v6 r4 pin; E13: the floor-deadline cap
    ins = doc["inputs_sha256"]
    assert set(ins) == set(MD.INPUT_FILES) and D.PRE2_KEY in ins
    assert all(ins[p] == L.sha256_file(L.O / p) for p in MD.INPUT_FILES)
    assert doc["tsa_ca_sha256"] == L.sha256_file(tsa.cafile) and doc["checkout_commit"] == H.git(repo, "rev-parse",
                                                                                                    "HEAD")
    assert doc["r4_pin"]["recipe_dict_sha256"] == "a4b7500d7000692324d7bbdbdedc1e53b3a584a856b7f2e44d65d5c873100990"
    assert doc["draw"]["floor_deadline_cap_seconds"] == 7 * 86400
    assert doc["environment"] == L.environment() and doc["environment"]["torch"] == "2.15.0"
    assert doc["draw"]["delays_seconds"] == MD.DRAW_DELAYS
    assert L.inputs_problems(doc, cafile=tsa.cafile) == []
    MD.entry(created="x", text=H.STOP_RULE, cand_dir=tmp_path / "cands", post=slow(tsa), cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="R0's r4 pin"):                  # synthetic r4 != the real v6 r4
        MD.fc(created="x", rule_receipt=tmp_path / "rule" / "RULE-RECEIPT.json", cand_dir=tmp_path / "cands",
              out_dir=tmp_path / "commit", repo=repo, post=slow(tsa), cafile=tsa.cafile)
    assert all(json.loads(x)["event"] for x in tlog.read_text().splitlines())       # tailable JSONL


def test_fc_binds_scope_entry_rule_and_pin(tmp_path, tsa, tlog, monkeypatch):
    r0, repo = _decl(tmp_path, tsa, monkeypatch)
    base = H.git(repo, "rev-parse", "HEAD")
    (repo / "particlegan" / "training.py").write_text("# a mechanism\n")
    H.git(repo, "add", "-A")
    H.git(repo, "commit", "-qm", "candidate mechanism")
    head = H.git(repo, "rev-parse", "HEAD")
    for n in ("candA", "candB"):
        H.write_json(tmp_path / "cands" / n / "ARMS.json", dict(parent="t4_nash_v3_placement", delta={"lr": 0.02},
                                                                commit=head, arms=2))
    MD.fc(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
          post=slow(tsa), cafile=tsa.cafile)
    fcp = tmp_path / "commit" / "FIELD-COMMIT.json"
    fc, _ = L.read_receipt(fcp, CM.SCHEMA_FC)
    assert fc["preference_order"] == ["candA", "candB"]
    assert fc["candidates"][0]["recipe_dict_sha256"] == L.json_sha256(H.recipe_of("candA"))
    assert fc["calibration_reference"]["recipe_dict_sha256"] == H.R4_SHA
    assert fc["checkout"]["commit"] == head and "committer_unix" in fc["checkout"]
    assert fc["floor_deadline_unix"] == FDL                                  # E7: FC declares the deadline
    assert fc["scope"] == dict(base_commit=base, changed=["particlegan/training.py"], allowed=list(MD.SCOPE_ALLOWED),
                               outside=["particlegan/training.py"])
    ent = tmp_path / "cands" / "ENTRY-STOP-RULE.json"
    assert fc["entry_stop_rule"]["receipt_sha256"] == L.read_receipt(ent)[1]
    assert CM.entry_rule_problems(fcp, ent, cafile=tsa.cafile) == []
    assert fc["arm_counts"]["reported"].startswith("self-reported")
    assert CM.chain_problems(r0, fcp, cafile=tsa.cafile) == []


def test_fc_refuses_commit_not_descending_from_r0(tmp_path, tsa, tlog, monkeypatch):
    r0, repo = _decl(tmp_path, tsa, monkeypatch)
    H.git(repo, "checkout", "-q", "--orphan", "other")
    H.git(repo, "commit", "-qm", "unrelated root")
    head = H.git(repo, "rev-parse", "HEAD")
    for n in ("candA", "candB"):
        H.write_json(tmp_path / "cands" / n / "ARMS.json", dict(parent="p", delta={"lr": 0.02}, commit=head, arms=2))
    with pytest.raises(L.Refused, match="does not descend from the R0 checkout commit"):
        MD.fc(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
              cafile=tsa.cafile)


def test_fc_refuses_unstamped_entry_rule(tmp_path, tsa, tlog, monkeypatch):
    r0, repo = _decl(tmp_path, tsa, monkeypatch, entry=False)
    with pytest.raises(L.Refused, match="ENTRY-STOP-RULE"):
        MD.fc(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
              cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="no TSA transport"):                    # E27: refused before writing
        MD.entry(created="x", text=H.STOP_RULE, cand_dir=tmp_path / "cands")
    assert not (tmp_path / "cands" / "ENTRY-STOP-RULE.json").exists()
    L.write_receipt(tmp_path / "cands" / "ENTRY-STOP-RULE.json", CM.build_entry_rule(text=H.STOP_RULE, created="x"))
    with pytest.raises(L.Refused, match="no token"):
        MD.fc(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
              cafile=tsa.cafile)


def test_r0_refuses_dirty_checkout(tmp_path, tsa, tlog):
    repo = _cands(tmp_path / "cands", tmp_path / "repo")
    (repo / "x.txt").write_text("dirty")
    with pytest.raises(L.Refused, match="dirty"):
        MD.r0(created="x", out_dir=tmp_path / "rule", checkout=repo)


def test_fc_refuses_recipe_not_census_or_split_commits(tmp_path, tsa, tlog, monkeypatch):
    r0, repo = _decl(tmp_path, tsa, monkeypatch)
    H.write_json(tmp_path / "cands" / "candB" / "RECIPE.json", dict(H.recipe_of("candB"), lr=0.5))
    kw = dict(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", repo=repo, cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="candB: RECIPE.json is not get_recipe"):
        MD.fc(out_dir=tmp_path / "c1", **kw)
    H.write_json(tmp_path / "cands" / "candB" / "ARMS.json", dict(parent="p", delta={"lr": 1}, commit="1" * 40, arms=1))
    with pytest.raises(L.Refused, match="different commits"):
        MD.fc(out_dir=tmp_path / "c2", **kw)


def test_fc_refuses_untimestamped_r0(tmp_path, tsa, tlog):
    repo = _cands(tmp_path / "cands", tmp_path / "repo")
    with pytest.raises(L.Refused, match="no TSA transport"):                    # E27: loud, nothing written
        MD.r0(created="x", out_dir=tmp_path / "rule", checkout=repo)
    assert not (tmp_path / "rule" / "RULE-RECEIPT.json").exists()
    L.write_receipt(tmp_path / "rule" / "RULE-RECEIPT.json", H.r0_doc(checkout_commit=H.git(repo, "rev-parse", "HEAD")))
    with pytest.raises(L.Refused, match="no token"):
        MD.fc(created="x", rule_receipt=tmp_path / "rule" / "RULE-RECEIPT.json", cand_dir=tmp_path / "cands",
              out_dir=tmp_path / "commit", repo=repo, post=slow(tsa), cafile=tsa.cafile)


def test_spent_law_shas_pinned_to_sources():
    """Each hard-coded spent law sha equals its source constant (text match only; nothing is imported)."""
    import re
    for k, (path, key) in MD.SPENT_SOURCES.items():
        text = (L.O / path).read_text()
        m = re.search(rf'"?{key}"?\s*[:=]\s*"([0-9a-f]{{64}})"', text)
        assert m and m.group(1) == MD.SPENT_LAWS[k], k


def _fake_refs(monkeypatch):
    def ref(ident, budget, batch_size, seed, **k):
        return dict(update_budget=budget, batch_sequence_sha256=H.h(ident), batch_size=batch_size, seed=seed)
    monkeypatch.setattr(MD.S, "reference", ref)
    monkeypatch.setattr(MD.S, "api_vectors_case", lambda *a, **k: {})


def test_step_b_c_synthetic(tmp_path, tsa, tlog, monkeypatch):
    r0, repo = _decl(tmp_path, tsa, monkeypatch)
    _fake_refs(monkeypatch)
    contract = L.read_receipt(r0)[0]["stream_contract"]
    good = {i: dict(completed_updates=contract[i]["update_budget"], batch_sequence_sha256=H.h(i), initial_models=H.INIT,
                    recipe_batch_size=128, seed=0) for i in S.FLOOR}
    bad = dict(good, **{S.ID_PRE1: dict(good[S.ID_PRE1], completed_updates=600)})
    out = MD.step_b(rule_receipt=r0, out_dir=tmp_path / "b1", controls=bad)
    assert out["status"] == "BLOCKED" and out["control"]["results"][S.ID_PRE1]["cell_label"] == "INCOMPLETE"
    noinit = dict(good, **{S.ID_R8A: dict(good[S.ID_R8A], initial_models=None)})
    out = MD.step_b(rule_receipt=r0, out_dir=tmp_path / "b0", controls=noinit)     # no digests -> BLOCKED
    assert out["status"] == "BLOCKED" and "initial-model" in out["control"]["results"][S.ID_R8A]["problems"][0]
    refs = tmp_path / "decl" / "stream-refs.json"
    ok = MD.step_b(rule_receipt=r0, out_dir=tmp_path / "decl", controls=good)
    assert ok["status"] == "OK" and ok["stream_references"][S.ID_R8A]["initial_models"] == H.INIT
    MD.fc(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
          post=slow(tsa), cafile=tsa.cafile)
    fc = tmp_path / "commit" / "FIELD-COMMIT.json"
    kw = dict(rule_receipt=r0, field_commit=fc, created="x", cand_dir=tmp_path / "cands", ledgers_dir=tmp_path / "lg",
              repo=repo)
    with pytest.raises(L.Refused, match="BLOCKED at step B"):
        MD.step_c(stream_refs=tmp_path / "b1" / "stream-refs.json", out_dir=tmp_path / "c0", **kw)
    (tmp_path / "lg").mkdir()
    (tmp_path / "lg" / "law-preH-observations.jsonl").write_text("")
    with pytest.raises(L.Refused, match="law ledger exists"):
        MD.step_c(stream_refs=refs, out_dir=tmp_path / "c1", **kw)
    (tmp_path / "lg" / "law-preH-observations.jsonl").unlink()
    moved = dict(L.bound_code(), **{"v7/harness/lib/rank_v7.py": H.h("edited")})
    with pytest.raises(L.Refused, match="changed since R0.*rank_v7"):
        MD.step_c(stream_refs=refs, out_dir=tmp_path / "c1", code_fn=lambda: moved, **kw)
    man = MD.step_c(stream_refs=refs, out_dir=tmp_path / "c2", **kw)
    assert man["status"] == "OK" and man["bound_code"] == L.bound_code()
    assert set(man["batch_consumption"]) == {"candA", "candB", CM.R4}
    assert set(man["batch_consumption"][CM.R4]) == {*S.FLOOR, "preH", "H"}
    H.write_json(tmp_path / "cands" / "candB" / "RECIPE.json", dict(H.recipe_of("candB"), batch_size=64))
    with pytest.raises(L.Refused, match="not the committed"):
        MD.step_c(stream_refs=refs, out_dir=tmp_path / "c3", **kw)


def test_step_c_allowlist_and_consumption_blocked(tmp_path, tsa, tlog, monkeypatch):
    """A change to a file on R0's post-R0 allowlist is accepted; a candidate whose resolved recipe changes a
    consumption key vs r4 is BLOCKED for every identity."""
    rec = "v7/harness/lib/rank_v7.py"
    r0 = tmp_path / "rule" / "RULE-RECEIPT.json"
    contract = S.stream_contract()
    repo, base = H.fake_repo(tmp_path / "repo")
    L.write_receipt(r0, H.r0_doc(contract=contract, post_r0_allowlist=[rec], checkout_commit=base,
                                 tsa_ca_sha256=L.sha256_file(tsa.cafile)))
    H.stamp(r0, tsa)
    _fake_refs(monkeypatch)
    good = {i: dict(completed_updates=contract[i]["update_budget"], batch_sequence_sha256=H.h(i), initial_models=H.INIT,
                    recipe_batch_size=128, seed=0) for i in S.FLOOR}
    MD.step_b(rule_receipt=r0, out_dir=tmp_path / "decl", controls=good)
    recipes = json.loads((repo / "particlegan" / "recipes.json").read_text())
    recipes["candB"]["critic_batches"] = 2
    (repo / "particlegan" / "recipes.json").write_text(json.dumps(recipes))
    H.git(repo, "commit", "-qam", "candB consumes more batches")
    d = tmp_path / "cands"
    _cands(d, tmp_path / "repo2")
    head = H.git(repo, "rev-parse", "HEAD")
    for n in ("candA", "candB"):
        H.write_json(d / n / "ARMS.json", dict(parent="p", delta={"lr": 0.02}, commit=head, arms=2))
    H.write_json(d / "candB" / "RECIPE.json", recipes["candB"])
    MD.entry(created="x", text=H.STOP_RULE, cand_dir=d, post=slow(tsa), cafile=tsa.cafile)
    MD.fc(created="x", rule_receipt=r0, cand_dir=d, out_dir=tmp_path / "commit", repo=repo, post=slow(tsa),
          cafile=tsa.cafile)
    moved = dict(L.bound_code(), **{rec: H.h("edited")})
    man = MD.step_c(rule_receipt=r0, field_commit=tmp_path / "commit" / "FIELD-COMMIT.json",
                    stream_refs=tmp_path / "decl" / "stream-refs.json", created="x", cand_dir=d,
                    ledgers_dir=tmp_path / "lg", repo=repo, out_dir=tmp_path / "c", code_fn=lambda: moved)
    assert man["status"] == "BLOCKED" and man["blocked"] == ["candB"]
    assert man["batch_consumption"]["candB"][S.ID_R8A] == ["critic_batches 2 != r4 None"]


@pytest.mark.slow
def test_step_b_real_streams_all_six_ok(tmp_path, tsa, tlog):
    """Read-only regeneration on the real cards and archived v6 COMPLETE cells: all six spent identities OK (line1d
    hosts PX, PRE1, PRE2 regenerated by line1d_v7 in a fresh child), so step B is no longer BLOCKED (O1)."""
    repo, _ = H.fake_repo(tmp_path / "repo")
    MD.r0(created="x", out_dir=tmp_path / "rule", post=slow(tsa), cafile=tsa.cafile, checkout=repo)
    out = MD.step_b(rule_receipt=tmp_path / "rule" / "RULE-RECEIPT.json", out_dir=tmp_path / "decl")
    res = out["control"]["results"]
    assert {i: res[i]["label"] for i in S.FLOOR} == {i: "OK" for i in S.FLOOR}, res
    assert out["status"] == "OK" and out["unwired"] == {}
    for i in (S.ID_PX, S.ID_PRE1, S.ID_PRE2):
        assert out["stream_references"][i]["method"].startswith("line1d_v7.digests")


# ---------------------------------------------------------------- queue
VALID_ANCHORS = lambda w: dict(status="VALID", reason=None, count=9)  # noqa: E731  (synthetic anchors verdict)

@pytest.fixture
def qw(tmp_path, tsa):
    v7 = tmp_path / "v7"
    H.world_r0_fc(v7, tsa)
    return RS.World(v7, cafile=tsa.cafile, repo=tmp_path / "repo", anchors_fn=VALID_ANCHORS,
                    holdout_check_fn=H.ADMITTED, draw_fns=H.draw_fns, inputs_root=tmp_path)


def _qlog(w):
    return [json.loads(x) for x in (w.logs / "selection-queue.log").read_text().splitlines()]


def test_queue_refuses_without_runner_and_writes_nothing(qw):
    with pytest.raises(L.Refused, match="no runner bound"):
        RS.run_phase(qw, "anchors")
    assert not any(e["event"] == "start" for e in _qlog(qw)) and not qw.runs.exists()
    assert RS.gate(qw, "anchors")[1]["spent"] == [H.h("spent")]                 # R0 spent_laws reach the queue


def test_queue_anchors_floor_tailable_and_skip(qw):
    assert len(RS.run_phase(qw, "anchors", job_cmd=fake_cmd)) == 9
    assert len(RS.run_phase(qw, "floor", job_cmd=fake_cmd)) == 18          # 2 candidates + r4, 6 identities
    assert RS.run_phase(qw, "anchors", job_cmd=fake_cmd) == []             # existing cell.json: skipped
    ev = [e["event"] for e in _qlog(qw)]
    assert ev.count("start") == 27 and ev.count("phase_done") == 3
    assert (qw.logs / "selection" / f"anchors__{S.ID_R8A}__minimal.stdout").read_text().split("\n", 1)[1].startswith("ran")  # E36 header


@pytest.mark.parametrize("damage,match", [
    ("recipe", "RECIPE.json is not the committed"), ("predictions", "PREDICTIONS.json is not the committed"),
    ("code", "bound code changed"), ("census_dirty", "dirty"), ("census_moved", "HEAD"),
    ("manifest_blocked", "BLOCKED"),
])
def test_gate_rechecks_recipe_code_and_census(qw, damage, match):
    """Every gate (here: anchors) re-hashes RECIPE.json/PREDICTIONS.json, compares bound code with the manifest and
    R0, and re-resolves the census at the FC commit."""
    RS.gate(qw, "anchors")
    repo = qw.repo
    if damage == "recipe":                                                   # edited after step C
        H.write_json(qw.cand_dir / "candA" / "RECIPE.json", dict(H.recipe_of("candA"), lr=0.5))
    elif damage == "predictions":
        (qw.cand_dir / "candB" / "PREDICTIONS.json").write_text("{}")
    elif damage == "code":
        qw.code_fn = lambda: dict(L.bound_code(), **{"v7/harness/lib/rank_v7.py": H.h("x")})
    elif damage == "census_dirty":
        (repo / "particlegan" / "recipes.json").write_text("{}")
    elif damage == "census_moved":
        (repo / "x.txt").write_text("x")
        H.git(repo, "add", "x.txt")
        H.git(repo, "commit", "-qm", "move")
    elif damage == "manifest_blocked":
        m = qw.manifest
        doc = dict(L.read_receipt(m)[0], status="BLOCKED")
        m.unlink()
        L.sidecar(m).unlink()
        L.write_receipt(m, doc)
    with pytest.raises(L.Refused, match=match):
        RS.gate(qw, "anchors")


def test_gate_census_value_mismatch(qw):
    """Same commit, clean tree, but FC's sha is not what the checkout resolves (tautology control for (ii))."""
    calls = []

    def resolver(repo, commit, names):
        out = RV.resolve(repo, commit, names)
        out["recipes"]["candB"]["recipe_dict_sha256"] = H.h("other")
        calls.append(names)
        return out
    qw.resolver = resolver
    with pytest.raises(L.Refused, match="candB: recipe_dict_sha256 does not resolve"):
        RS.gate(qw, "floor")
    assert calls == [["candA", "candB", CM.R4]]


def _draw(w, kind, **kw):
    """draw, then the holdout's freeze receipt (stage order, E20 preflight; its content is the holdout's own)."""
    out = RS.draw(w, kind, fns=H.draw_fns(), **kw)
    H.write_json(w.holdout[kind].parent / "FREEZE-RECEIPT.json", dict(synthetic=kind))
    return out


def _preh_world(qw, tsa, **kw):
    return H.write_floor_commit(qw.v7, qw.fc, tsa, **kw)


def test_queue_preh_and_h(qw, tsa, tmp_path):
    with pytest.raises(L.Refused, match="floor commit chain"):
        RS.gate(qw, "preH")
    fl = _preh_world(qw, tsa)
    with pytest.raises(L.Refused, match="missing"):
        RS.gate(qw, "preH")                                                # no draw yet
    law = _draw(qw, "preH")["result"]["law_sha256"]
    seen = []

    def cmd(phase, identity, recipe, out):            # E26: every argv is built before any ledger write
        seen.append(qw.ledger["preH"].exists())
        return fake_cmd(phase, identity, recipe, out)
    RS.run_phase(qw, "preH", job_cmd=cmd)
    assert seen == [False, False, False]
    q = L.C.entries(qw.queue_runs["preH"])                 # run_start immediately before each subprocess, run_end after
    assert [x["event"] for x in q] == ["run_start", "run_end"] * 3 and [x["recipe"] for x in q[::2]] == [
        "candA", "candB", CM.R4] and all(x["cell"] for x in q[1::2])
    st = LG.state(qw.ledger["preH"])
    assert st["allowed"] == ["candA", "candB", CM.R4] and [s["recipes"] for s in st["starts"]] == [
        ["candA"], ["candB"], [CM.R4]]
    assert RS.barrier_problems(qw, [law]) == []
    with pytest.raises(L.Refused, match="selection chain"):
        RS.gate(qw, "H")
    sr, sel, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    assert _draw(qw, "H", approval=appr, approval_sha256=sha)["status"] == "ACCEPTED"
    with pytest.raises(L.Refused, match="owner approval"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd)
    assert not qw.abandoned["H"].exists()                                   # a usage error is not a holdout state
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    hst = LG.state(qw.ledger["H"])
    assert [s["recipes"] for s in hst["starts"]] == [["candA", CM.R4]]
    assert json.loads((qw.lock_dir / "H-RUN-LOCK.json").read_text())["recipes"] == ["candA", CM.R4]
    # a second H phase run: no second lock or START; existing cells are skipped (no new child)
    assert RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha) == []
    assert len(LG.state(qw.ledger["H"])["starts"]) == 1


def test_selection_receipt_must_bind_accepted_preh_law(qw, tsa):
    fl = _preh_world(qw, tsa)
    _draw(qw, "preH")
    sr, _, _ = H.write_selection(qw.v7, qw.fc, fl, H.h("some-other-law"), tsa)
    with pytest.raises(L.Refused, match="accepted pre-H law"):
        RS.gate(qw, "H")


def test_prewritten_holdout_cell_without_start_refused(qw, tsa):
    fl = _preh_world(qw, tsa)
    _draw(qw, "preH")
    H.write_json(RS.out_dir(qw, "preH", "preH", "candB") / "cell.json", {"status": "COMPLETE"})
    with pytest.raises(L.Refused, match="without a ledger START"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert not LG.state(qw.ledger["preH"])["starts"]


def test_no_survivor_no_preh(qw, tsa):
    _preh_world(qw, tsa, fail=[("candA", S.ID_R8H), ("candB", S.ID_PX)])
    with pytest.raises(L.Refused, match="no floor survivor"):
        RS.gate(qw, "preH")
    assert not qw.ledger["preH"].exists()


def test_tampered_draw_result_refused_at_gate(qw, tsa):
    fl = _preh_world(qw, tsa)
    _draw(qw, "preH")
    p = qw.holdout["preH"] / "draw-result.json"
    doc = json.loads(p.read_text())
    doc["seed_sha256"] = H.h("forged")
    p.unlink()
    L.sidecar(p).unlink()
    L.write_receipt(p, doc)
    with pytest.raises(L.Refused, match="verify_draw"):
        RS.gate(qw, "preH")
    assert not qw.abandoned["preH"].exists()
    with pytest.raises(L.Refused, match="verify_draw"):                    # E14: refusal after R* is published
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    ab = json.loads(qw.abandoned["preH"].read_text())
    assert ab["status"] == "ABANDONED" and "non-confirmation" in ab["label"] and "draw-result.json" not in ab["reason"]
    with pytest.raises(L.Refused, match="ABANDONED"):
        RS.gate(qw, "preH")
    assert not qw.ledger["preH"].exists()


def test_gate_reverifies_bls_and_recorded_inputs(qw, tsa):
    """Kills 6f/6e: the queue gate re-runs reverify_draw: a BLS verifier that rejects the stored rounds refuses;
    a draw result whose recorded inputs differ from the bound files refuses."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    RS.gate(qw, "preH")

    def reject(rounds):
        raise L.B.BeaconError("BLS signature does not verify (test)")
    qw.draw_fns = lambda: H.draw_fns(bls=reject)
    with pytest.raises(L.Refused, match="reverify_draw.*BLS"):
        RS.gate(qw, "preH")
    qw.draw_fns = H.draw_fns
    p = qw.holdout["preH"] / "draw-result.json"
    doc = json.loads(p.read_text())
    doc["inputs"]["pre2_draw"]["sha256"] = H.h("other")
    p.unlink()
    L.sidecar(p).unlink()
    L.write_receipt(p, doc)
    with pytest.raises(L.Refused, match="reverify_draw"):
        RS.gate(qw, "preH")


def test_gate_recorded_floor_commit_and_live_attestations(qw, tsa):
    """Kills 4e: the draw's recorded floor_commit_sha256 must equal the current floor commit even with the recorded
    attestation snapshot intact. E14: a later duplicate live attestation does not affect gates after the accepted
    draw (they verify the recorded snapshot)."""
    fl = _preh_world(qw, tsa)
    _draw(qw, "preH")
    H.attest(qw.v7, "FLOOR-COMMIT", fl, tsa, text=f"ATTEST FLOOR-COMMIT {H.h('late')}\n")
    assert RS.gate(qw, "preH")[0]
    p = qw.holdout["preH"] / "draw-result.json"
    doc = json.loads(p.read_text())
    doc["gate"]["floor_commit_sha256"] = H.h("other-floor")
    p.unlink()
    L.sidecar(p).unlink()
    L.write_receipt(p, doc)
    with pytest.raises(L.Refused, match="recorded another floor commit"):
        RS.gate(qw, "preH")


def test_gate_reverifies_r0_inputs_ca_and_environment(qw, tsa, monkeypatch):
    """Kills 8b/8c: every gate re-hashes R0's inputs, compares the pinned TSA CA and the running environment."""
    RS.gate(qw, "anchors")
    pre2 = qw.pre2_draw
    pre2.write_text(H.PRE2_TEXT + " ")
    with pytest.raises(L.Refused, match="R0 inputs.*" + D.PRE2_KEY.replace(".", r"\.")):
        RS.gate(qw, "anchors")
    H.pre2_file(qw.v7)
    monkeypatch.setattr(L, "environment", lambda: dict(H.ENV, torch="0.0"))
    with pytest.raises(L.Refused, match="R0 inputs.*torch"):
        RS.gate(qw, "anchors")
    monkeypatch.undo()
    qw.cafile = str(L.TSA_CA)
    with pytest.raises(L.Refused, match="R0 inputs.*TSA"):
        RS.gate(qw, "anchors")


@pytest.mark.parametrize("bad", ["scope", "entry", "late_entry", "r4"])
def test_gate_refuses_fc_scope_base_or_entry_rule(tmp_path, tsa, bad, monkeypatch):
    """Every gate (not only make_declarations fc) checks FC scope base == R0 checkout commit (E15), the stamped
    entry/stop rule receipt FC binds and that its token precedes FC's (E18), and FC r4 == R0's r4 pin (E17)."""
    v7 = tmp_path / "v7"
    if bad == "r4":
        H.world_r0_fc(v7, tsa, r0_kw=dict(r4_pin=dict(name=CM.R4, recipe_dict_sha256="9" * 64, source="x")))
    elif bad == "late_entry":
        H.world_r0_fc(v7, tsa)
        real = CM.token_time

        def late(p, **k):
            t = real(p, **k)
            return t + 10 ** 6 if Path(p).name == "ENTRY-STOP-RULE.json" else t
        monkeypatch.setattr(CM, "token_time", late)
    elif bad == "scope":
        H.world_r0_fc(v7, tsa, scope=dict(base_commit="1" * 40, changed=[], allowed=[], outside=[]))
    else:
        H.world_r0_fc(v7, tsa, entry_stop_rule=dict(text=H.STOP_RULE, sha256=L.sha256_bytes(H.STOP_RULE.encode()),
                                                    frozen_before_arm1=True, receipt_sha256="0" * 64))
    w = RS.World(v7, cafile=tsa.cafile, repo=tmp_path / "repo", anchors_fn=VALID_ANCHORS,
                 holdout_check_fn=H.ADMITTED, draw_fns=H.draw_fns, inputs_root=tmp_path)
    with pytest.raises(L.Refused, match=dict(scope="scope base", r4="r4 pin").get(bad, "entry/stop rule")):
        RS.gate(w, "anchors")


def test_h_gate_refuses_approval_stamped_at_or_after_r_star2(qw, tsa, tmp_path, monkeypatch):
    """E14: at the H gate the approval token must be strictly earlier than t(R*2) (not only at draw time). E26: an
    approval problem is not a holdout-object failure, so the refusal is retryable (no ABANDONED)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    _, sel, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    assert _draw(qw, "H", approval=appr, approval_sha256=sha)["status"] == "ACCEPTED"
    real = RS._accepted_draw

    def early(w, kind, *a):
        d, g = real(w, kind, *a)
        return d, (dict(g, t_r_star=0) if kind == "H" else g)
    monkeypatch.setattr(RS, "_accepted_draw", early)
    with pytest.raises(L.Refused, match="before"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert not qw.ledger["H"].exists() and not qw.abandoned["H"].exists()


def test_h_gate_refuses_when_h_not_admitted(qw, tsa, tmp_path):
    """Kills 1b: the H gate needs the H holdout ADMITTED (not only pre-H)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    _, sel, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    assert _draw(qw, "H", approval=appr, approval_sha256=sha)["status"] == "ACCEPTED"
    qw.holdout_check_fn = lambda w, kind: dict(kind=kind, status="ADMITTED" if kind == "preH" else "NOT_ADMITTED",
                                               problems=[])
    with pytest.raises(L.Refused, match="H holdout not admitted"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert not qw.ledger["H"].exists() and not (qw.lock_dir / "H-RUN-LOCK.json").exists()


def test_preh_not_admitted_refuses_before_open_law(qw, tsa):
    """Item 1: pre-H with no ADMITTED/frozen card => the gate refuses; the law is NOT opened or retired, and
    no ABANDONED is written (E71: NOT_ADMITTED is BLOCKED)."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    seen = []

    def not_admitted(w, kind):
        seen.append(kind)
        return dict(kind=kind, status="NOT_ADMITTED", problems=["no card"])
    qw.holdout_check_fn = not_admitted
    with pytest.raises(L.Refused, match="not admitted"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert seen == ["preH"] and not qw.ledger["preH"].exists() and not qw.runs.exists()
    assert not qw.abandoned["preH"].exists()


def test_real_holdout_check_refuses_without_card(qw, tsa):
    """Item 1 (no stub): the real ``holdout_v7.py check`` child on a world with an accepted draw but no card reports
    NOT_ADMITTED, so run_phase refuses and the ledger has no line."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    qw.holdout_check_fn = RS.real_holdout_check
    with pytest.raises(L.Refused, match="not admitted"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert not qw.ledger["preH"].exists()
    ev = [e for e in _qlog(qw) if e["event"] == "holdout_check"]
    assert ev and ev[-1]["status"] != "ADMITTED"


def test_reissued_floor_commit_refused_at_gate(qw, tsa):
    """Item 4: after the pre-H draw the floor commit is replaced (and re-attested) => the gate refuses."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    for q in qw.floor_commit.parent.glob("FLOOR-COMMIT*"):
        q.unlink()
    H.write_floor_commit(qw.v7, qw.fc, tsa, fail=[("candB", S.ID_PX)])
    with pytest.raises(L.Refused, match="FLOOR-COMMIT|floor commit"):
        RS.gate(qw, "preH")


def test_start_without_cell_is_skipped_and_rerun_wired(qw, tsa, tmp_path):
    """Item 6 / E26: a START with no cell and no run_start (the queue died before the launch) is relaunched under the
    same START; a START + queue run_start with no cell (a killed child) is skipped and logged (needs_rerun) while the
    others are not re-run. A prior ERROR cell + an owner RERUN decision runs ``<recipe>__rerun1`` with the decision on
    argv."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    LG.open_law(qw.ledger["preH"], "preH", law, ["candA", "candB", CM.R4])
    LG.start(qw.ledger["preH"], ["candA"], out=L.rel(RS.out_dir(qw, "preH", "preH", "candA"), qw.v7.parent))
    res = RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert [r for _, r, _ in res] == ["candA", "candB", CM.R4]
    assert any(e["event"] == "resume" and e["recipe"] == "candA" for e in _qlog(qw))
    assert [s["recipes"] for s in LG.state(qw.ledger["preH"])["starts"]] == [["candA"], ["candB"], [CM.R4]]
    (RS.out_dir(qw, "preH", "preH", "candA") / "cell.json").unlink()            # a killed child: run_start, no cell
    out_a = RS.out_dir(qw, "preH", "preH", "candA")                              # E33 D.2: the RUNNER's run_start
    L.C.append_jsonl(qw.run_ledger["preH"], dict(event="run_start", out=L.rel(out_a, qw.v7.parent), out_abs=str(out_a)))
    assert RS.run_phase(qw, "preH", job_cmd=fake_cmd) == []
    assert any(e["event"] == "skip" and e["recipe"] == "candA" and "needs_rerun" in e["reason"] for e in _qlog(qw))
    H.write_json(RS.out_dir(qw, "preH", "preH", "candA") / "cell.json", dict(status="ERROR", terminal_passes=None))
    dec, _ = H.owner_file(qw.v7 / "owner" / "RERUN-candA.md", f"RERUN candA on {law}\n", tsa)
    argvs = []

    def cmd(phase, identity, recipe, out):
        argvs.append(out)
        return fake_cmd(phase, identity, recipe, out)
    with pytest.raises(L.Refused, match="sha256"):
        RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=H.h("x"), job_cmd=cmd)
    assert not LG.state(qw.ledger["preH"])["reruns"]          # E26: argv was built first, but no RERUN line written
    argvs.clear()
    RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=L.sha256_file(dec), job_cmd=cmd)
    assert [p.name for p in argvs] == ["candA__rerun1"]
    st = LG.state(qw.ledger["preH"])
    assert [(x["recipe"], x["out"].endswith("candA__rerun1")) for x in st["reruns"]] == [("candA", True)]
    H.write_json(argvs[0] / "cell.json", dict(status="INCOMPLETE", terminal_passes=None))
    with pytest.raises(L.Refused, match="already used"):
        RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=L.sha256_file(dec), job_cmd=cmd)


def test_rerun_after_start_without_cell_run_start(qw, tsa):
    """E16: START + runner run_start line + no cell.json = INCOMPLETE (no terminal number): one owner rerun runs
    ``__rerun1``; the attempts come from the ledger (no gaps)."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    LG.open_law(qw.ledger["preH"], "preH", law, ["candA", "candB", CM.R4])
    out = RS.out_dir(qw, "preH", "preH", "candA")
    LG.start(qw.ledger["preH"], ["candA"], out=L.rel(out, qw.v7.parent))
    dec, sha = H.owner_file(qw.v7 / "owner" / "RERUN-candA.md", f"RERUN candA on {law}\n", tsa)
    with pytest.raises(L.Refused, match="no runner run_start"):
        RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=sha, job_cmd=fake_cmd)
    L.C.append_jsonl(qw.run_ledger["preH"], dict(event="run_start", out=os.path.relpath(out, L.O)))
    RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=sha, job_cmd=fake_cmd)
    st = LG.state(qw.ledger["preH"])
    assert [(x["prior_status"], x["out"].endswith("candA__rerun1")) for x in st["reruns"]] == [("INCOMPLETE", True)]


def test_close_h_not_run_needs_stamped_decision(qw, tsa, tmp_path):
    """E14: H_NOT_RUN is a TSA-stamped owner file naming H_NOT_RUN, token strictly before t(R*2)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    plain = tmp_path / "plain.md"
    plain.write_text("H_NOT_RUN\n")
    with pytest.raises(L.Refused, match="does not bind|not a stamped owner file"):
        RS.close_h_not_run(qw, decision=plain, decision_sha256=L.sha256_file(plain))
    dec, sha = H.owner_file(qw.v7 / "owner" / "d1" / "H.md", "decline\n", tsa)
    with pytest.raises(L.Refused, match="H_NOT_RUN"):
        RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    dec, sha = H.owner_file(qw.v7 / "owner" / "d2" / "H.md", "H_NOT_RUN\n", tsa)
    RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    assert LG.state(qw.ledger["H"])["closed"] == "H_NOT_RUN"


def test_control_iv_barrier_grep(qw):
    qw.qlog("oops", path="v7/holdout/preH/draw-result.json")            # E28 G: the queue log redacts holdout paths
    assert RS.barrier_problems(qw) == [] and "draw-result" not in (qw.logs / "selection-queue.log").read_text()
    with open(qw.logs / "selection-queue.log", "a") as fh:               # an unredacted writer is still caught
        fh.write(json.dumps(dict(event="oops", path="v7/holdout/preH/draw-result.json")) + "\n")
    assert RS.barrier_problems(qw)
    with pytest.raises(L.Refused, match="barrier"):
        RS.run_phase(qw, "anchors", job_cmd=fake_cmd)


@pytest.mark.parametrize("where", ["selection-queue.log", "selection/preH.log", "declarations.log"])
def test_control_iv_law_sha_only(qw, where):
    """The law sha alone (no path pattern) anywhere scanned under v7/logs is a breach (kills dropping the law pattern).
    Child stdout files under logs/selection/ are exempt (E44, test_fix9)."""
    law = H.h("drawn-law")
    assert RS.barrier_problems(qw, [law]) == []
    p = qw.logs / where
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(dict(event="x", note=f"value {law}")) + "\n")
    bad = RS.barrier_problems(qw, [law])
    assert bad and all(law[:16] in b for b in bad)
    assert RS.barrier_problems(qw, ["not-hex"])[0].startswith("law sha is not hex")


def test_barrier_finds_accepted_law_without_being_told(qw, tsa):
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    (qw.logs / "selection").mkdir(parents=True, exist_ok=True)
    (qw.logs / "selection" / "floor-notes.log").write_text(f"saw {law}\n")       # E44: not a child .stdout
    assert RS.barrier_problems(qw)
    LG.open_law(qw.ledger["preH"], "preH", law, ["candA"])                # the ledger itself is not scanned
    (qw.logs / "selection" / "floor-notes.log").unlink()
    assert RS.barrier_problems(qw) == []


# ---------------------------------------------------------------- import order, reuse, barrier
ENTRIES = ["commit_v7", "draw_v7", "ledger_v7", "stream_v7", "rank_v7", "score_cells_v7", "board_v7", "recipe_v7",
           "make_declarations_v7", "run_selection_v7"]
ALLOWED_REUSE = {"preh2_tsa": "v6/lib/preh2_tsa.py", "preh2_beacon": "v6/lib/preh2_beacon.py",
                 "preh2_chain": "v6/lib/preh2_chain.py", "stream_v61": "v6.1/lib/stream_v61.py"}


@pytest.mark.parametrize("order", [ENTRIES, ENTRIES[::-1]])
def test_fresh_process_import_order(tmp_path, order):
    v7 = L.V7
    code = (f"import sys, json; sys.path[:0] = {[str(v7 / 'harness' / 'lib'), str(v7 / 'declarations'), str(v7 / 'selection')]}\n"
            f"for m in {order}: __import__(m)\n"
            "import v7_layout as L\n"
            "print(json.dumps(dict(map=L.module_map(), barrier=L.barrier_problems(), reuse=L.reuse_problems())))")
    p = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, cwd=tmp_path, timeout=120)
    assert p.returncode == 0, p.stderr[-800:]
    out = json.loads(p.stdout.splitlines()[-1])
    assert out["barrier"] == [] and out["reuse"] == []
    outside_v7 = {n: f for n, f in out["map"].items() if not f.startswith("v7/")}
    assert outside_v7 == ALLOWED_REUSE
    assert not any(n in out["map"] for n in ("common", "line3_law", "h1_host", "preh2_draw", "preh1_draw"))


FORBIDDEN_IMPORTS = {"run_preh1", "run_preh2", "receipt_preh2", "receipt_preh1", "score_cells_v6", "score_cells",
                     "h1_v61", "line3_law", "h1_host", "common", "run_h1", "make_declarations", "run_selection",
                     "v6_layout", "preh1_host", "preh2_host", "proxy_host"}
# The declared exception (BUILD-v7.md "O1/O2/O3 build"): the floor runner wrapper, the records loader and the PRE2
# floor runner copy (v6/run/run_preh2.py + declared diff) run in their own processes and must import the v6
# runners/scorers/hosts (and the v7-rooted ``common`` byte copy) to execute them.
FORBIDDEN_IMPORT_ALLOW = ("harness/run/floor_v7.py", "harness/lib/records_v7.py", "harness/run/run_preh2.py")


def forbidden_imports(paths, root=L.V7, allow=FORBIDDEN_IMPORT_ALLOW):
    """[(file, module)] of forbidden imports in ``paths`` (allowlisted v7-relative files skipped) and the lazy
    ``preh2_draw`` importers."""
    import ast
    bad, lazy = [], []
    for p in paths:
        r = Path(p).resolve().relative_to(Path(root).resolve()).as_posix()
        for node in ast.walk(ast.parse(Path(p).read_text())):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            for n in names:
                if n.split(".")[0] in FORBIDDEN_IMPORTS and r not in allow:
                    bad.append((r, n))
                if n == "preh2_draw":
                    lazy.append(Path(p).name)
    return bad, lazy


def test_reuse_shas_and_no_forbidden_imports():
    """AST: v7 code imports no v6 runner/scorer/ledger writer, no H1 module and no ``common``, except the declared
    allowlist (floor runner wrapper, records loader). The one lazy import of v6 ``preh2_draw`` (draw_v7.real_draw_fns,
    phases D1/D2 only) is the other declared exception."""
    assert L.reuse_problems() == []
    paths = [*L.HARNESS.rglob("*.py"), *(L.V7 / "declarations").glob("*.py"), *(L.V7 / "selection").glob("*.py")]
    bad, lazy = forbidden_imports(paths)
    assert bad == []
    assert lazy == ["draw_v7.py"]


def test_forbidden_import_allowlist_is_exact(tmp_path):
    """Any file outside the allowlist importing a forbidden module still fails; the allowlist is exactly three paths."""
    for rel in ("harness/lib/other_v7.py", "harness/run/floor2_v7.py", "selection/x.py"):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("import common\nfrom h1_host import x\n")
        assert forbidden_imports([f], root=tmp_path)[0] == [(rel, "common"), (rel, "h1_host")]
    ok = tmp_path / "harness/run/floor_v7.py"
    ok.write_text("import common\n")
    assert forbidden_imports([ok], root=tmp_path)[0] == []
    assert FORBIDDEN_IMPORT_ALLOW == ("harness/run/floor_v7.py", "harness/lib/records_v7.py",
                                      "harness/run/run_preh2.py")


def test_v7_lib_links_are_v6_bytes():
    """v7/lib holds the v7-rooted byte copy of common.py and a symlink h1_host.py -> v6/lib/h1_host.py (hashed only,
    never read); both equal the v6 bytes."""
    assert L.sha256_file(L.V7 / "lib" / "common.py") == L.sha256_file(L.V6 / "lib" / "common.py")
    link = L.V7 / "lib" / "h1_host.py"
    assert link.is_symlink() and link.resolve() == (L.V6 / "lib" / "h1_host.py").resolve()
    assert L.sha256_file(link) == L.sha256_file(L.V6 / "lib" / "h1_host.py")


def test_v7_sources_write_only_under_v7():
    """Static: no v7 module names a v3-v6.1 write target (the session guard checks the trees dynamically)."""
    for p in L.HARNESS.rglob("*.py"):
        for ln in p.read_text().splitlines():
            if "write_text" in ln or "open(" in ln and '"a"' in ln:
                assert "V6 /" not in ln and "V61 /" not in ln, f"{p.name}: {ln}"


def test_floor_gate_requires_valid_anchors(qw):
    """Blocker 3a: the floor phase refuses unless the anchors verdict is VALID (records_v7.verify_anchors_real in the
    real queue); INVALID or unreadable anchors start nothing."""
    for verdict in (dict(status="INVALID", reason="R8A/candA: fingerprint differs"), dict(), dict(status="valid")):
        qw.anchors_fn = lambda w, v=verdict: v
        with pytest.raises(L.Refused, match="floor needs VALID anchors"):
            RS.run_phase(qw, "floor", job_cmd=lambda *a: (_ for _ in ()).throw(AssertionError("job started")))
    assert not (qw.runs / "floor").exists()
    assert RS.World().anchors_fn is RS.real_anchors


# ---------------------------------------------------------------- fix pass 5
def test_preflight_is_retryable_never_abandoned(qw, tsa, monkeypatch):
    """E20 (item 2): after an ACCEPTED pre-H draw, operator/environment faults (missing freeze receipt = stage order,
    a different interpreter/numeric stack) are plain retryable refusals: no ABANDONED label; once fixed the phase
    runs. A holdout-object failure after the selection receipt exists never writes ABANDONED-preH."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    fr = qw.holdout["preH"].parent / "FREEZE-RECEIPT.json"
    keep = fr.read_bytes()
    fr.unlink()
    with pytest.raises(L.Refused, match="preflight .retryable.: stage order"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    fr.write_bytes(keep)
    real = L.environment_files()
    monkeypatch.setattr(L, "environment_files", lambda: dict(real, interpreter=H.h("other python")))
    with pytest.raises(L.Refused, match="preflight .retryable.: R0 inputs / interpreter"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    monkeypatch.undo()
    assert not qw.abandoned["preH"].exists()
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)                                 # retried: runs
    assert len(LG.state(qw.ledger["preH"])["starts"]) == 3


def test_no_abandoned_preh_after_selection_receipt(qw, tsa):
    """E20: a pre-H gate refusal after the selection receipt exists is a refusal, never ABANDONED-preH."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    p = qw.holdout["preH"] / "draw-result.json"
    doc = json.loads(p.read_text())
    p.unlink()
    L.sidecar(p).unlink()
    L.write_receipt(p, dict(doc, seed_sha256=H.h("forged")))
    with pytest.raises(L.Refused, match="verify_draw"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert not qw.abandoned["preH"].exists()


def test_h_preflight_one_decision_and_approval_sha(qw, tsa, tmp_path):
    """E20/E21: the H phase preflight needs the approval file with exactly the given sha (typo -> retryable refusal)
    and exactly one H decision file (an H_NOT_RUN file beside an approval refuses)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    sr, sel, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    _draw(qw, "H", approval=appr, approval_sha256=sha)
    with pytest.raises(L.Refused, match="preflight .retryable.: the approval file"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha[:-1] + "0")
    qw.attest_dir.mkdir(parents=True, exist_ok=True)
    (qw.attest_dir / "PLAIN.md").write_text("H_NOT_RUN\n")                   # E26: unstamped -> ignored
    assert RS.h_decision_files(qw, appr) == [Path(appr).resolve()]
    nr, nsha = H.owner_file(qw.attest_dir / "H-NOT-RUN.md", "H_NOT_RUN\n", tsa)
    with pytest.raises(L.Refused, match="exactly one H decision file"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert not qw.abandoned["H"].exists() and not LG.state(qw.ledger["H"])["starts"]
    H.owner_file(qw.attest_dir / "WITHDRAW-1.md", f"WITHDRAW {nsha}\n", tsa)    # an honest correction
    assert RS.h_decision_files(qw, appr) == [Path(appr).resolve()]


def test_close_h_not_run_one_decision_before_draw_and_reverified(qw, tsa, tmp_path):
    """E21 (item 7): H_NOT_RUN is refused when another H decision file exists or once an H draw result exists; the
    CLOSE line records the decision path, sha and token sha, and records re-verify them (an edited file refuses)."""
    import records_v7 as RC
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    dec, sha = H.owner_file(qw.attest_dir / "H-NOT-RUN.md", "H_NOT_RUN\n", tsa)
    sel_sha = L.sha256_file(qw.selection_json)
    H.owner_file(qw.attest_dir / "APPROVE-OLD.md", f"APPROVE H for candA {H.h('old')}\n", tsa)   # E26: superseded
    assert RS.h_decision_files(qw, dec) == [Path(dec).resolve()]
    other, osha = H.owner_file(qw.attest_dir / "APPROVE.md", f"APPROVE H for candA {sel_sha}\n", tsa)
    with pytest.raises(L.Refused, match="exactly one H decision file"):
        RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    for q in (other, other.with_suffix(".sha256"), other.with_suffix(".tsr")):
        q.unlink()
    hd = qw.holdout["H"] / "draw-result.json"
    hd.parent.mkdir(parents=True, exist_ok=True)
    hd.write_text("{}")
    with pytest.raises(L.Refused, match="H draw result exists"):
        RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    hd.unlink()
    RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    row = json.loads(qw.ledger["H"].read_text().splitlines()[-1])
    assert row["decision"]["sha256"] == sha and row["decision"]["tsr_sha256"] and row["decision"]["path"].endswith(
        "H-NOT-RUN.md")
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_decision"] == "H_NOT_RUN"
    Path(dec).write_text("H_NOT_RUN edited\n")
    with pytest.raises(L.Refused, match="does not re-verify"):
        RC.ledger_facts(qw.v7, cafile=tsa.cafile)


def test_h_pending_then_lapsed_from_selection_deadline(qw, tsa):
    """E22 (item 8): with a selection receipt and no H result, records say pending before the declared H run
    deadline and lapsed (non-confirmation) after it; without a selection receipt nothing is pending."""
    import records_v7 as RC
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_pending"] is None
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    sr, _, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    dl = L.read_receipt(sr)[0]["h_run_deadline_unix"]
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=dl - 1)["h_pending"] is True
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile, now=dl)["h_pending"] is False


def test_gate_recomputes_fc_scope(qw, monkeypatch):
    """E23 (item 9): the gate recomputes the scope diff + ancestry against R0's commit and refuses an FC whose
    recorded scope differs (the FC's own scope is never trusted)."""
    real = CM.scope
    monkeypatch.setattr(CM, "scope", lambda *a: dict(real(*a), changed=["particlegan/training.py"],
                                                     outside=["particlegan/training.py"]))
    with pytest.raises(L.Refused, match="FC scope differs"):
        RS.gate(qw, "floor")


def test_scope_needs_descent_from_r0_commit(tmp_path):
    repo, base = H.fake_repo(tmp_path / "repo")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "x.md").write_text("x\n")
    H.git(repo, "add", "-A")
    H.git(repo, "commit", "-qm", "docs")
    head = H.git(repo, "rev-parse", "HEAD")
    assert CM.scope(repo, base, head)["changed"] == ["docs/x.md"] and CM.scope(repo, base, head)["outside"] == []
    with pytest.raises(L.Refused, match="does not descend"):
        CM.scope(repo, head, base)


def test_fc_deadline_checked_right_after_token(tmp_path, tsa, tlog, monkeypatch):
    """E19 (item 3), E27: MD.fc pre-checks the FC floor deadline before the token (plain refusal, nothing written) and
    validates it against its own token and R0's cap right after stamping (BLOCKED, logged)."""
    r0, repo = _decl(tmp_path, tsa, monkeypatch)
    f = tmp_path / "cands" / "FIELD.json"
    now = int(time.time())
    kw = dict(created="x", rule_receipt=r0, cand_dir=tmp_path / "cands", out_dir=tmp_path / "commit", repo=repo,
              post=slow(tsa), cafile=tsa.cafile)
    for dl in (now - 5, now + 8 * 86400):
        H.write_json(f, dict(json.loads(f.read_text()), floor_deadline_unix=dl))
        with pytest.raises(L.Refused, match="checked before the token") as e:
            MD.fc(**kw)
        assert not isinstance(e.value, CM.Blocked) and not (tmp_path / "commit" / "FIELD-COMMIT.json").exists()
    H.write_json(f, dict(json.loads(f.read_text()), floor_deadline_unix=now + 7 * 86400 + 100))
    monkeypatch.setattr(MD, "_now", lambda: now + 1000)                     # the pre-check passes; the token is real
    with pytest.raises(CM.Blocked, match="FC floor deadline"):
        MD.fc(**kw)
    assert any(json.loads(x)["event"] == "blocked" for x in tlog.read_text().splitlines())


def test_r0_declares_24h_delays_and_window():
    """Owner addendum 2: D1 = D2 = 24 h; W = 3600 s (>= the beacon delay)."""
    assert MD.DRAW_DELAYS == {"preH": 86400, "H": 86400} and MD.ATTEST_WINDOW == 3600 >= L.B.DELAY


def test_bound_drivers_floor_selection_owner_file(tmp_path, tsa, tlog):
    """Item 4: floor-commit, selection-receipt and owner-file drivers (no hand-written receipt at a time-critical
    step): deadlines validated (after t(R*); within token + cap), tokens checked against the earlier deadline, owner
    files never overwritten, ATTEST text bound to the receipt sha."""
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa, floor_deadline_unix=int(time.time()) + 3000)
    fc_sha = L.read_receipt(fc)[1]
    L.write_receipt(v7 / "selection" / "floor-records.json", H.floor_records(tmp_path / "fr.json", fcdoc, fc_sha, ()))
    r1 = CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0]
    t1 = L.B.round_time(r1)
    with pytest.raises(L.Refused, match="needs --selection-deadline-unix"):
        MD.floor_commit(created="x", selection_deadline_unix=None, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    for bad in (t1, t1 + H.CAP + 1):                                          # E27: (t(R*1), t(R*1) + cap]
        with pytest.raises(L.Refused, match="anchored on t\\(R\\*1\\).*checked before the token"):
            MD.floor_commit(created="x", selection_deadline_unix=bad, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="no TSA transport"):
        MD.floor_commit(created="x", selection_deadline_unix=t1 + 1000, v7=v7, cafile=tsa.cafile)
    assert not (v7 / "commit" / "FLOOR-COMMIT.json").exists()
    sha, t = MD.floor_commit(created="x", selection_deadline_unix=t1 + 1000, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    fl = v7 / "commit" / "FLOOR-COMMIT.json"
    assert L.read_receipt(fl)[1] == sha and L.read_receipt(fl)[0]["selection_deadline_unix"] == t1 + 1000
    p, asha, gt = MD.owner_decision(name="ATTEST-FLOOR-COMMIT.md", attest="FLOOR-COMMIT", v7=v7, post=slow(tsa),
                                    cafile=tsa.cafile)
    assert p.read_text() == f"ATTEST FLOOR-COMMIT {sha}\n" and gt >= t
    assert CM.owner_file(p, asha, ("ATTEST", "FLOOR-COMMIT", sha), cafile=tsa.cafile)["gen_time_unix"] == gt
    with pytest.raises(L.Refused, match="never rewritten"):
        MD.owner_decision(name="ATTEST-FLOOR-COMMIT.md", text="x\n", v7=v7, post=slow(tsa), cafile=tsa.cafile)
    with pytest.raises(L.Refused, match="unknown anchor"):
        MD.owner_decision(name="A.md", attest="NOPE", v7=v7, post=slow(tsa), cafile=tsa.cafile)
    law = H.h("preh-law")
    dr = v7 / "holdout" / "preH" / "draw" / "draw-result.json"
    L.write_receipt(dr, dict(status="BLOCKED"))
    with pytest.raises(L.Refused, match="no selection receipt"):
        MD.selection_receipt(created="x", h_run_deadline_unix=2 ** 40, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    dr.unlink()
    L.sidecar(dr).unlink()
    L.write_receipt(dr, dict(status="ACCEPTED", result=dict(law_sha256=law)))
    H.floor_records(v7 / "selection" / "records.json", fcdoc, fc_sha, preh={"candA": "PASS", "candB": "FAIL"})
    t2 = L.B.round_time(CM.r_star_for("H", r0=r0, fc=fc, floor=fl, cafile=tsa.cafile)[0])
    for bad in (t2, t2 + H.CAP + 1):                                          # E27: (t(R*2), t(R*2) + cap]
        with pytest.raises(L.Refused, match="anchored on t\\(R\\*2\\)"):
            MD.selection_receipt(created="x", h_run_deadline_unix=bad, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    H.floor_records(v7 / "selection" / "records.json", fcdoc, fc_sha, preh={"candB": "PASS"})   # candA not run
    with pytest.raises(L.Refused, match="UNDETERMINED: a selection receipt is stamped only"):  # E26 item 3
        MD.selection_receipt(created="x", h_run_deadline_unix=t2 + 3600, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    assert not (v7 / "selection" / "SELECTION-RECEIPT.json").exists()
    H.floor_records(v7 / "selection" / "records.json", fcdoc, fc_sha, preh={"candA": "PASS", "candB": "FAIL"})
    ssha, st = MD.selection_receipt(created="x", h_run_deadline_unix=t2 + 3600, v7=v7, post=slow(tsa),
                                    cafile=tsa.cafile)
    sdoc = L.read_receipt(v7 / "selection" / "SELECTION-RECEIPT.json")[0]
    assert sdoc["h_run_deadline_unix"] == t2 + 3600 and sdoc["preh_law_sha256"] == law and st <= t1 + 1000


# ---------------------------------------------------------------- fix pass 6 (ERRATA-v7 E26, E27)
def _h_ready(qw, tsa, tmp_path, preh=None):
    """pre-H drawn and run, selection receipt + approval, H drawn (ACCEPTED). Returns (approval, sha, selection)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    _, sel, _ = H.write_selection(qw.v7, qw.fc, fl, law, tsa, preh=preh)
    appr, sha = H.approval(tmp_path, tsa, f"APPROVE H once for candA; selection.json {L.sha256_file(sel)}")
    assert _draw(qw, "H", approval=appr, approval_sha256=sha)["status"] == "ACCEPTED"
    return appr, sha, sel


def test_runner_derived_and_no_runner_writes_nothing(qw, tsa):
    """E26 (a): the job_cmd is derived from the phase and a mismatched --runner is refused; with no runner every argv
    fails BEFORE the law is opened or any START / run_start is written."""
    assert RS.runner_for("floor") is RS.floor_job_cmd and RS.runner_for("H") is RS.holdout_job_cmd
    assert RS.runner_for("rerun", "preH") is RS.holdout_job_cmd and RS.runner_for("draw") is RS.no_runner
    for args in (("preH", None, "floor"), ("anchors", None, "holdout"), ("rerun", "H", "floor"), ("draw", "H", "floor")):
        with pytest.raises(L.Refused):
            RS.runner_for(*args)
    assert RS.main(["preH", "--runner", "floor"]) == 2                     # refused before World() or any write
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    with pytest.raises(L.Refused, match="no runner bound"):
        RS.run_phase(qw, "preH")
    assert not qw.ledger["preH"].exists() and not qw.queue_runs["preH"].exists() and not qw.runs.exists()
    with pytest.raises(L.Refused, match="no argv list"):
        RS.run_phase(qw, "preH", job_cmd=lambda *a: "python run.py")
    assert not qw.ledger["preH"].exists()


def test_h_lock_without_start_resumes_only_its_own(qw, tsa, tmp_path):
    """E26 (a): an H lock written by a queue that died before the H START is resumed (same recipes, selection.json
    sha and approval sha); a lock for another approval refuses."""
    appr, sha, sel = _h_ready(qw, tsa, tmp_path)
    other, osha = H.owner_file(tmp_path / "o" / "APPROVE-2.md", f"APPROVE H candA {L.sha256_file(sel)}\n", tsa)
    kw = dict(selected="candA", r4=CM.R4, selection_json=sel, selection_receipt=qw.selection_receipt,
              cafile=tsa.cafile)
    LG.acquire_h_lock(qw.lock_dir, approval=other, approval_sha256=osha, **kw)
    with pytest.raises(L.Refused, match="another selection/approval"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert not LG.state(qw.ledger["H"])["starts"]
    (qw.lock_dir / LG.LOCK_NAME).chmod(0o644)
    (qw.lock_dir / LG.LOCK_NAME).unlink()
    LG.acquire_h_lock(qw.lock_dir, approval=appr, approval_sha256=sha, **kw)
    res = RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert [r for _, r, _ in res] == ["candA", CM.R4] and len(LG.state(qw.ledger["H"])["starts"]) == 1
    assert any(e["event"] == "h_lock_resume" for e in _qlog(qw))


def test_rerun_line_never_launched_is_relaunched(qw, tsa):
    """E26 (a): a RERUN line whose child was never launched (no run_start, no cell) is relaunched with its own
    decision, without a second RERUN line; another decision is refused."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    out = RS.out_dir(qw, "preH", "preH", "candA")
    (out / "cell.json").unlink()                                               # killed child: INCOMPLETE
    dec, sha = H.owner_file(qw.v7 / "owner" / "RERUN-candA.md", f"RERUN candA on {law}\n", tsa)
    r1 = RS.out_dir(qw, "preH", "preH", "candA__rerun1")
    LG.rerun(qw.ledger["preH"], "candA", prior_dir=out, decision=dec, decision_sha256=sha,
             out=L.rel(r1, qw.v7.parent), run_ledger=[qw.run_ledger["preH"], qw.queue_runs["preH"]], cafile=tsa.cafile)
    dec2, sha2 = H.owner_file(qw.v7 / "owner" / "RERUN-candA-2.md", f"RERUN candA on {law}\n#2\n", tsa)
    with pytest.raises(L.Refused, match="never launched"):
        RS.rerun(qw, "preH", "candA", decision=dec2, decision_sha256=sha2, job_cmd=fake_cmd)
    RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=sha, job_cmd=fake_cmd)
    assert (r1 / "cell.json").is_file() and len(LG.state(qw.ledger["preH"])["reruns"]) == 1
    assert any(e["event"] == "resume" and "RERUN" in e["reason"] for e in _qlog(qw))


@pytest.mark.parametrize("case", ["scope", "census", "check_crash", "check_missing", "check_mixed", "blocked",
                                  "check_empty", "object", "not_admitted"])
def test_only_holdout_object_failures_abandon(qw, tsa, monkeypatch, case):
    """E26 (b): after an ACCEPTED pre-H draw, _common (git scope, census), a crashed check child, a missing file, a
    mixed or empty problem list, a NOT_ADMITTED card (E74) and a Blocked are retryable (no ABANDONED, no ledger line); only object-only
    problems (here a bad freeze receipt) publish ABANDONED."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")

    def check(problems, status="BLOCKED"):
        return lambda w, kind: dict(kind=kind, status=status, problems=problems)
    if case == "scope":
        monkeypatch.setattr(CM, "scope", lambda *a: (_ for _ in ()).throw(L.Refused("git merge-base failed")))
    elif case == "census":
        qw.resolver = lambda *a: (_ for _ in ()).throw(L.Refused("fresh-process recipe resolution failed"))
    elif case == "check_crash":
        qw.holdout_check_fn = check(["holdout check exit 1: Traceback (most recent call last)"])
    elif case == "check_missing":
        qw.holdout_check_fn = check(["no card.json"])
    elif case == "check_mixed":
        qw.holdout_check_fn = check(["card PENDING", "loaded code: torch/RECORD changed"])
    elif case == "check_empty":
        qw.holdout_check_fn = check([])
    elif case == "blocked":
        qw.holdout_check_fn = lambda w, kind: (_ for _ in ()).throw(CM.Blocked("child BLOCKED"))
    elif case == "object":
        qw.holdout_check_fn = check(["freeze receipt: signature does not verify", "card PENDING"])
    else:
        qw.holdout_check_fn = check(["card NOT_ADMITTED"], "NOT_ADMITTED")
    with pytest.raises(L.Refused) as e:
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    final = case == "object"
    assert isinstance(e.value, RS.HoldoutFailure) == final and qw.abandoned["preH"].exists() == final
    assert not qw.ledger["preH"].exists()


def test_h_run_deadline_refuses_and_late_h_is_lapsed(qw, tsa, tmp_path, monkeypatch):
    """E27 (b): at or after h_run_deadline_unix the H gate refuses (retryable, no ABANDONED, no lock, no START);
    an H START or cell at or after the deadline makes the records H_LAPSED (h_late)."""
    import records_v7 as RC
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    dl = L.read_receipt(qw.selection_receipt)[0]["h_run_deadline_unix"]
    lead = RS.run_lead(qw, "H")                                                   # E34
    monkeypatch.setattr(RS, "_now", lambda: dl - lead)
    with pytest.raises(L.Refused, match="H_LAPSED"):
        RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert not qw.abandoned["H"].exists() and not qw.ledger["H"].exists() and not (qw.lock_dir / LG.LOCK_NAME).exists()
    monkeypatch.setattr(RS, "_now", lambda: dl - lead - 1)
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    st = LG.state(qw.ledger["H"])
    times = RC.h_times(qw.v7, st, "candA")
    assert len(times) == 2 and RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_late"] is False
    doc = L.read_receipt(qw.selection_receipt)[0]
    for late, want in ((max(times) + 1, False), (max(times), True), (min(times), True)):
        qw.selection_receipt.unlink()
        L.sidecar(qw.selection_receipt).unlink()
        L.write_receipt(qw.selection_receipt, dict(doc, h_run_deadline_unix=late))
        assert RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_late"] is want


def test_close_h_not_run_needs_selected_pre_h_receipt(qw, tsa):
    """E26 (c): H_NOT_RUN needs a SELECTED_PRE_H selection receipt (here PREH_FAIL: no H to decline)."""
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    H.write_selection(qw.v7, qw.fc, fl, law, tsa, preh={"candA": "FAIL", "candB": "FAIL"})
    dec, sha = H.owner_file(qw.attest_dir / "H-NOT-RUN.md", "H_NOT_RUN\n", tsa)
    with pytest.raises(L.Refused, match="needs a SELECTED_PRE_H selection receipt"):
        RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    assert not qw.ledger["H"].exists()


def test_margin_boundary_close_and_gate_approval(qw, tsa, tmp_path, monkeypatch):
    """Item 9: owner tokens exactly 60 s before t(R*2) are accepted, 59 s refused: H_NOT_RUN (close) and the H gate
    approval."""
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    agt = CM.owner_file(appr, sha, (), cafile=tsa.cafile)["gen_time_unix"]
    real = RS._accepted_draw
    for m, ok in ((59, False), (60, True)):
        monkeypatch.setattr(RS, "_accepted_draw", lambda w, kind, *a, m=m: (
            lambda d, g: (d, dict(g, t_r_star=agt + m) if kind == "H" else g))(*real(w, kind, *a)))
        if ok:
            assert RS.gate(qw, "H", approval=appr, approval_sha256=sha)[0] == [("H", "candA"), ("H", CM.R4)]
        else:
            with pytest.raises(L.Refused, match="at least 60 s before"):
                RS.gate(qw, "H", approval=appr, approval_sha256=sha)
    monkeypatch.setattr(RS, "_accepted_draw", real)
    (qw.holdout["H"] / "draw-result.json").rename(tmp_path / "h-draw.json")   # H_NOT_RUN is decided before the H draw
    dec, dsha = H.owner_file(qw.attest_dir / "H-NOT-RUN.md", "H_NOT_RUN\n", tsa)
    gt = CM.owner_file(dec, dsha, (), cafile=tsa.cafile)["gen_time_unix"]
    monkeypatch.setattr(RS.CM, "r_star_for", lambda *a, **k: (777, 0, 0, {}))
    monkeypatch.setattr(RS, "h_decision_files", lambda w, given=None: [Path(given).resolve()])
    for m, ok in ((59, False), (60, True)):
        monkeypatch.setattr(L.B, "round_time", lambda r, m=m: gt + m)
        if ok:
            RS.close_h_not_run(qw, decision=dec, decision_sha256=dsha)
        else:
            with pytest.raises(L.Refused, match="at least 60 s before"):
                RS.close_h_not_run(qw, decision=dec, decision_sha256=dsha)
            assert not LG.state(qw.ledger["H"])["closed"]
    assert LG.state(qw.ledger["H"])["closed"] == "H_NOT_RUN"


def test_close_line_refuses_a_restamped_decision(qw, tsa):
    """Item 9: the CLOSE line binds the decision's token sha: a re-stamped decision (a new, valid token over the same
    bytes, sidecar rebound) no longer re-verifies against the CLOSE line."""
    import records_v7 as RC
    fl = _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    H.write_selection(qw.v7, qw.fc, fl, law, tsa)
    dec, sha = H.owner_file(qw.attest_dir / "H-NOT-RUN.md", "H_NOT_RUN\n", tsa)
    RS.close_h_not_run(qw, decision=dec, decision_sha256=sha)
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_decision"] == "H_NOT_RUN"
    tsr, side = Path(dec).with_suffix(".tsr"), L.sidecar(dec)
    tsr.unlink()
    side.write_text("".join(ln + "\n" for ln in side.read_text().splitlines() if not ln.endswith(".tsr")))
    time.sleep(1.05)
    rec = L.TSA.timestamp(sha, tsr, url="http://127.0.0.1/t", cafile=tsa.cafile, post=tsa.post)
    L._sidecar_add(dec, rec["tsr_sha256"], tsr.name)
    assert CM.owner_file(dec, sha, ("H_NOT_RUN",), cafile=tsa.cafile)["tsr_sha256"] == rec["tsr_sha256"]
    with pytest.raises(L.Refused, match="does not re-verify"):
        RC.ledger_facts(qw.v7, cafile=tsa.cafile)


def test_post_token_deadline_checks(tmp_path, tsa, tlog, monkeypatch):
    """Item 9 / E27 (c): the checks after the token still hold when the pre-check passed: a floor commit token after
    the FC floor deadline and a selection receipt token after the selection deadline are BLOCKED (logged)."""
    v7 = tmp_path / "v7"
    now = int(time.time())
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa, floor_deadline_unix=now + 3000)
    fc_sha = L.read_receipt(fc)[1]
    L.write_receipt(v7 / "selection" / "floor-records.json", H.floor_records(tmp_path / "fr.json", fcdoc, fc_sha, ()))
    t1 = L.B.round_time(CM.r_star_for("preH", r0=r0, fc=fc, cafile=tsa.cafile)[0])
    real = CM.token_time
    late = {}
    monkeypatch.setattr(CM, "token_time", lambda p, **k: late.get(Path(p).name) or real(p, **k))
    late["FLOOR-COMMIT.json"] = fcdoc["floor_deadline_unix"] + 1
    with pytest.raises(CM.Blocked, match="later than the FC floor deadline"):
        MD.floor_commit(created="x", selection_deadline_unix=t1 + 1000, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    late.clear()
    dr = v7 / "holdout" / "preH" / "draw" / "draw-result.json"
    L.write_receipt(dr, dict(status="ACCEPTED", result=dict(law_sha256=H.h("law"))))
    H.floor_records(v7 / "selection" / "records.json", fcdoc, fc_sha, preh={"candA": "PASS", "candB": "FAIL"})
    t2 = L.B.round_time(CM.r_star_for("H", r0=r0, fc=fc, floor=v7 / "commit" / "FLOOR-COMMIT.json",
                                      cafile=tsa.cafile)[0])
    late["SELECTION-RECEIPT.json"] = t1 + 1001
    with pytest.raises(CM.Blocked, match="later than the selection deadline"):
        MD.selection_receipt(created="x", h_run_deadline_unix=t2 + 3600, v7=v7, post=slow(tsa), cafile=tsa.cafile)
    assert sum(json.loads(x)["event"] == "blocked" for x in tlog.read_text().splitlines()) == 2


def test_stage_records_do_not_freeze_early(tmp_path, tsa):
    """E26 (d): before the stage deadline, records --stage refuses while an attempt is open (started without a cell;
    ERROR with no terminal number and attempts left), the floor is undetermined, or H is pending/undetermined; after
    the deadline the stage freezes as it stands."""
    import records_v7 as RC
    v7 = tmp_path / "v7"
    r0, fc, fcdoc = H.world_r0_fc(v7, tsa)
    fdl = fcdoc["floor_deadline_unix"]
    ok = dict(selection=dict(status="UNDETERMINED", floor={"candA": "FLOOR_PASS", "candB": "FLOOR_PASS"}))
    t = fdl - H.LEAD["preH"] - 1                                                     # inside the window (E61)
    assert len(RC.stage_open_problems(v7, "floor", ok, now=t)) == 2 * len(S.FLOOR)     # every candidate, not r4
    for i in S.FLOOR:
        for n in ("candA", "candB", CM.R4):
            H.write_json(v7 / "runs" / "floor" / i / n / "cell.json", dict(status="COMPLETE", verdict="PASS",
                                                                           terminal_passes=5))
    assert RC.stage_open_problems(v7, "floor", ok, now=t) == []
    d = v7 / "runs" / "floor" / S.ID_R8A / "candA"
    (d / "cell.json").unlink()
    assert "started, no cell.json" in RC.stage_open_problems(v7, "floor", ok, now=t)[0]
    H.write_json(d / "cell.json", dict(status="ERROR", terminal_passes=None))
    assert "rerunnable (1/3" in RC.stage_open_problems(v7, "floor", ok, now=t)[0]
    assert RC.stage_open_problems(v7, "floor", ok, now=fdl) == []                   # deadline passed: freeze
    H.write_json(d / "cell.json", dict(status="COMPLETE", verdict="PASS", terminal_passes=5))
    assert RC.stage_open_problems(v7, "floor", ok, now=t) == []
    und = dict(selection=dict(floor={"candA": "FLOOR_UNDETERMINED", "candB": "FLOOR_PASS"}))
    assert RC.stage_open_problems(v7, "floor", und, now=t) == ["floor UNDETERMINED for ['candA']"]
    fl = H.write_floor_commit(v7, fc)
    sr, _, _ = H.write_selection(v7, fc, fl, H.h("law"))
    hdl = L.read_receipt(sr)[0]["h_run_deadline_unix"]
    hl = v7 / "logs" / "law-H-observations.jsonl"
    LG.open_law(hl, "H", H.h("hlaw"), ["candA", CM.R4])
    LG.start(hl, ["candA", CM.R4], out={r: f"v7/runs/H/H/{r}" for r in ("candA", CM.R4)})
    sel = dict(selection=dict(status="H_CONFIRMED"))
    assert [p.split(":")[0] for p in RC.stage_open_problems(v7, "H", sel)] == ["H/candA", f"H/{CM.R4}"]
    for r in ("candA", CM.R4):
        H.write_json(v7 / "runs" / "H" / "H" / r / "cell.json", dict(status="COMPLETE", terminal_passes=5))
    assert RC.stage_open_problems(v7, "H", sel) == []
    assert RC.stage_open_problems(v7, "H", dict(selection=dict(status="H_PENDING"))) == ["selection H_PENDING"]
    assert RC.stage_open_problems(v7, "H", dict(selection=dict(status="H_PENDING")), now=hdl) == []


# ---------------------------------------------------------------- fix pass 7 (E28): overlap, deadlines, redaction
def test_overlapping_queues_launch_each_job_once(qw, monkeypatch):
    """E28 C: two overlapping queue calls (separate lock descriptors) launch every anchors job exactly once (the
    calls meet at the first liveness check: without the queue lock both pass it; with it the wait times out)."""
    import threading
    real_live, meet = RS.child_live, threading.Barrier(2, timeout=3)

    def live(*a):
        r = real_live(*a)
        try:
            meet.wait()
        except threading.BrokenBarrierError:
            pass
        return r
    monkeypatch.setattr(RS, "child_live", live)
    slow_runner = "import time; time.sleep(0.2); " + FAKE_RUNNER
    cmd = lambda phase, i, r, out: [sys.executable, "-B", "-c", slow_runner, str(out)]  # noqa: E731
    errs = []

    def go():
        try:
            RS.run_phase(qw, "anchors", job_cmd=cmd)
        except Exception as e:                                                   # pragma: no cover
            errs.append(e)
    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs, errs
    q = L.C.entries(qw.queue_runs_floor)
    assert sum(x["event"] == "run_start" for x in q) == 9 == sum(x["event"] == "run_end" for x in q)


def test_live_launch_is_skipped_dead_one_relaunched(qw):
    """E28 C as amended by E33 (fix pass 8 D.1): liveness is the CHILD's lock, never a queue pid. A launch whose
    child lock is held is skipped; once released (child gone, empty out dir, no runner run_start) it is relaunched
    even though the queue line names a live pid (this process)."""
    jobs = RS._gate(qw, "anchors")[0]
    ident, recipe = jobs[0]
    out = RS.out_dir(qw, "anchors", ident, recipe)
    held = RS._launch(qw, "anchors", ident, recipe, out, ["x"], qw.queue_runs_floor)   # the child lock is held
    assert RS.child_live(out)
    assert len(RS.run_phase(qw, "anchors", job_cmd=fake_cmd)) == 8 and not (out / "cell.json").exists()
    held.close()                                                                   # the child is gone
    assert not RS.child_live(out)
    assert len(RS.run_phase(qw, "anchors", job_cmd=fake_cmd)) == 1 and (out / "cell.json").exists()


def test_torn_h_lock_without_start_is_replaced(qw, tsa, tmp_path):
    """E28 A: an unparseable H lock (torn by a pre-E28 writer) with no H START is replaced; then START once."""
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    qw.lock_dir.mkdir(parents=True, exist_ok=True)
    (qw.lock_dir / LG.LOCK_NAME).write_text('{"recipes": ["cand')
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert json.loads((qw.lock_dir / LG.LOCK_NAME).read_text())["recipes"] == ["candA", CM.R4]
    assert len(LG.state(qw.ledger["H"])["starts"]) == 1
    assert any(e["event"] == "h_lock_torn_replaced" for e in _qlog(qw))


def test_preh_deadline_guard_start_launch_rerun(qw, tsa, monkeypatch):
    """E28 F: pre-H refuses OPEN/START/launch/RERUN at or after selection_deadline_unix - 60 (nothing written); one
    second earlier it runs."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    dl = L.read_receipt(qw.floor_commit)[0]["selection_deadline_unix"]
    lead = RS.run_lead(qw, "preH")                        # E34: R0's run lead, not 60 s
    monkeypatch.setattr(RS, "_now", lambda: dl - lead)
    with pytest.raises(L.Refused, match="pre-H run window closed"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert not qw.ledger["preH"].exists() and not qw.abandoned["preH"].exists()
    clock = [dl - lead - 1]
    monkeypatch.setattr(RS, "_now", lambda: clock[0])
    real = RS._run_child

    def child(*a, **k):                                   # the window closes after the first launch
        rc = real(*a, **k)
        clock[0] = dl - lead
        return rc
    monkeypatch.setattr(RS, "_run_child", child)
    with pytest.raises(L.Refused, match="pre-H run window closed"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert [s["recipes"] for s in LG.state(qw.ledger["preH"])["starts"]] == [["candA"]]
    out = RS.out_dir(qw, "preH", "preH", "candA")
    (out / "cell.json").unlink()
    dec, dsha = H.owner_file(qw.v7 / "owner" / "RERUN-candA.md", f"RERUN candA on {law}\n", tsa)
    with pytest.raises(L.Refused, match="pre-H run window closed"):
        RS.rerun(qw, "preH", "candA", decision=dec, decision_sha256=dsha, job_cmd=fake_cmd)
    assert not LG.state(qw.ledger["preH"])["reruns"]


def test_h_deadline_checked_per_launch_and_rerun_m10(qw, tsa, tmp_path, monkeypatch):
    """M10 as amended by E39: the H clock is checked where the START (one line for both recipes) and a RERUN are
    written, not per launch: the window closing after the first launch still launches r4 under the same START
    (lateness is the cells' times, h_times); a new RERUN after the window is refused."""
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    dl = L.read_receipt(qw.selection_receipt)[0]["h_run_deadline_unix"] - RS.run_lead(qw, "H")   # E34
    clock = [dl - 1]
    monkeypatch.setattr(RS, "_now", lambda: clock[0])
    real = RS._run_child

    def child(*a, **k):
        rc = real(*a, **k)
        clock[0] = dl
        return rc
    monkeypatch.setattr(RS, "_run_child", child)
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    assert (RS.out_dir(qw, "H", "H", "candA") / "cell.json").exists()
    assert (RS.out_dir(qw, "H", "H", CM.R4) / "cell.json").exists() and len(LG.state(qw.ledger["H"])["starts"]) == 1
    (RS.out_dir(qw, "H", "H", CM.R4) / "cell.json").unlink()
    rg = RS._gate

    def gate(*a, **k):                                    # the gate passes; the deadline falls right after it
        clock[0] = dl - 1
        r = rg(*a, **k)
        clock[0] = dl
        return r
    monkeypatch.setattr(RS, "_gate", gate)
    with pytest.raises(L.Refused, match="H_LAPSED"):
        RS.rerun(qw, "H", CM.R4, decision=tmp_path / "none.md", decision_sha256="0" * 64, job_cmd=fake_cmd,
                 approval=appr, approval_sha256=sha)
    assert not LG.state(qw.ledger["H"])["reruns"]


def test_h_times_selected_only_no_mtime(qw, tsa, tmp_path):
    """E28 E: H lateness uses the SELECTED candidate's START/RERUN lines and its cells' completion times (E54); r4's
    never count and a file mtime is never a completion time."""
    import records_v7 as RC
    appr, sha, _ = _h_ready(qw, tsa, tmp_path)
    RS.run_phase(qw, "H", job_cmd=fake_cmd, approval=appr, approval_sha256=sha)
    st = LG.state(qw.ledger["H"])
    sel = RC.h_times(qw.v7, st, "candA")
    assert len(sel) == 2 and len(RC.h_times(qw.v7, st)) == 4
    (RS.out_dir(qw, "H", "H", CM.R4) / "cell.json").write_text(json.dumps(dict(finished=2 ** 32)))
    assert RC.h_times(qw.v7, st, "candA") == sel and max(RC.h_times(qw.v7, st)) > max(sel)
    doc = L.read_receipt(qw.selection_receipt)[0]
    qw.selection_receipt.unlink()
    L.sidecar(qw.selection_receipt).unlink()
    L.write_receipt(qw.selection_receipt, dict(doc, h_run_deadline_unix=max(sel) + 1))
    assert RC.ledger_facts(qw.v7, cafile=tsa.cafile)["h_late"] is False
    os.utime(RS.out_dir(qw, "H", "H", "candA") / "cell.json", (2 ** 33, 2 ** 33))   # a late mtime is ignored
    assert RC.h_times(qw.v7, st, "candA") == sel


def test_refusal_text_is_redacted_and_never_breaches(qw, tsa):
    """E28 G: a queue refusal naming holdout paths and the accepted law is redacted in the queue log; a later phase's
    barrier grep stays clean."""
    _preh_world(qw, tsa)
    law = _draw(qw, "preH")["result"]["law_sha256"]
    msg = f"refused: {qw.v7}/holdout/preH/draw/draw-result.json has law {law}"
    assert law not in qw.redact(msg) and "holdout/preH/" not in qw.redact(msg)
    qw.qlog("refused", reason=msg, transient=True)
    assert RS.barrier_problems(qw, [law]) == []
    RS.run_phase(qw, "preH", job_cmd=fake_cmd)                                 # the later phase is not blocked


def test_abandoned_label_kill_before_sidecar_completed(qw, tsa):
    """E28 A: an ABANDONED label published without its sidecar line (kill) is bound by the next gate, which still
    refuses (final)."""
    _preh_world(qw, tsa)
    _draw(qw, "preH")
    qw.holdout_check_fn = lambda w, kind: dict(kind=kind, status="BLOCKED",
                                               problems=["freeze receipt: signature does not verify"])
    with pytest.raises(RS.HoldoutFailure):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    a = qw.abandoned["preH"]
    sha = L.read_receipt(a)[1]
    L.sidecar(a).unlink()
    with pytest.raises(L.Refused, match="ABANDONED"):
        RS.run_phase(qw, "preH", job_cmd=fake_cmd)
    assert L.read_receipt(a)[1] == sha

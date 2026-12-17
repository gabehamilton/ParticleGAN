"""v5 build tests (SPEC-v5 section 13; critique I1-I11). Synthetic worlds, tmp freeze chains and archived v4/v3 cells
re-scored read only; nothing runs a candidate cell, an anchor, the real pre-H1 law or H1."""
from __future__ import annotations

import ast
import copy
import dataclasses
import inspect
import json
import shlex
import shutil
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

import common
import make_declarations as M
import run_proxy_v5 as RPV
import run_selection as RS
import score_cells as SC
import v5world as WD
from conftest import C4, C5, O, V5, W, WT4, WT5
from synhelp import write_json

R8A, R8H, G1D, H1, PX, PRE = WD.R8A, WD.R8H, WD.G1D, WD.H1, WD.PX, WD.PRE
V2, PARENT = M.V2, M.V2_PARENT
V4RUNS = O / "v4" / "runs"
FROZEN = WD.FROZEN
LATER = "2026-12-18T00:00:00+00:00"


@pytest.fixture
def otmp():
    d = WD.otmp()
    yield d
    WD.cleanup(d)


def bindb(directory, files, **extra):
    return WD.bindv(directory, files, "B", **extra)


# ---------------------------------------------------------------- 1. archive, copies, stage-P chain
def test_byte_copies_equal_v4():
    for rel in ("lib/tap.py", "lib/rank_v3.py", "lib/proxy_law.py", "lib/proxy_host.py", "lib/board_v3.py",
                "run/run_exact_vector.py", "run/run_g1d_v3.py", "run/run_proxy.py"):
        assert (V5 / rel).read_bytes() == (O / "v4" / rel).read_bytes(), rel


def test_v4_archive_pinned():
    arch = M.v4_archive()
    assert arch["status"] == "NO_COMPETENT" and arch["step_c_manifest_sha256"] == M.PIN["v4_step_c"]
    assert arch["records"] == dict(path="v4/selection/records.json", sha256=M.PIN["v4_records"])


def test_preh1_chain_valid_and_pinned():
    st = SC.preh1_chain_status()
    assert st["status"] == "VALID", st["reasons"]
    assert (st["receipt_sha256"], st["step_b_manifest_sha256"], st["step_c_manifest_sha256"]) == (
        M.PIN["preh1_receipt"], M.PIN["preh1_step_b"], M.PIN["preh1_step_c"])
    assert common.sha256_file(common.PREH1_DIR / f"{PRE}.json") == M.PIN["preh1_card"]


def test_prefix_file_is_the_stage_p_prefix_on_the_v5_checkout():
    assert M.prefix_problems() == []
    assert str(WT5) in (V5 / "py-v5.txt").read_text() and "wt-candidate-v4" not in (V5 / "py-v5.txt").read_text()


# ---------------------------------------------------------------- 2. source delta and field (critique I3, defect a)
def test_delta_allow_list():
    ok = list(M.ALLOWED_DELTA) + ["docs/api.md", "tests/test_control_law.py", "experiments/forge/README.md"]
    assert M.delta_problems(ok) == []
    for bad in ("particlegan/models.py", "experiments/forge/queue.py", "benchmarks/toy_audit/api_run.py",
                "benchmarks/toy_audit/README.md", "lib/anything.json"):
        assert M.delta_problems(ok + [bad]) == [bad]


def test_source_delta_c4_c5_is_allow_listed():
    d = M.source_delta(WT5)
    assert d["changed_source_py"] and set(d["changed_source_py"]) <= set(M.ALLOWED_DELTA)


def _field():
    names = ["a", PARENT]
    v4 = {"a": {"name": "a", "lr": 1.0}, PARENT: {"name": PARENT, "lr": 2.0, "placement": "fit"}}
    census = {n: {"recipe_dict_sha256": common.json_sha256(d)} for n, d in v4.items()}
    attrs = {n: dict(M.RECIPE_DEFAULTS) for n in names}
    v2 = dict(v4[PARENT], name=V2, **M.DELTA)
    return dict(names=names, census=census, v4_dicts=v4, v5_dicts=copy.deepcopy(v4), v5_attrs=attrs, v2_dict=v2,
                defaults=dict(M.RECIPE_DEFAULTS, lr=0.5))


def test_field_rows_accepts_the_declared_field():
    rows = M.field_rows(**_field())
    assert [r["name"] for r in rows] == ["a", PARENT, V2] and rows[-1]["delta_vs_parent"] == M.DELTA


@pytest.mark.parametrize("damage,why", [
    (lambda f: f["v5_dicts"]["a"].update(lr=1.5), "changed"),
    (lambda f: f["v5_dicts"]["a"].update(placement_lr_hold=0.0), "added"),
    (lambda f: f["v5_dicts"]["a"].pop("lr"), "removed"),
    (lambda f: f["v5_attrs"]["a"].update(placement_lr_hold=0.1), "new attributes"),
    (lambda f: f["census"]["a"].update(recipe_dict_sha256="0" * 64), "census"),
    (lambda f: f["v2_dict"].update(lr=9.0), "delta"),
    (lambda f: f["v2_dict"].update(placement_lr_hold=0.0), "delta"),          # I2 damage: the hold dropped
    (lambda f: f["v2_dict"].pop("placement"), "removed keys"),
    (lambda f: f["defaults"].update(placement_radial_centred=True), "defaults"),
])
def test_field_rows_refuses(damage, why):
    f = _field()
    damage(f)
    with pytest.raises(M.Refused, match=why):
        M.field_rows(**f)


# ---------------------------------------------------------------- 3. expected recipes and the prefix control (I2, I3)
def test_expected_recipes_rule():
    parents = {i: {"recipe": {"name": PARENT, "x": i}} for i in M.V2_IDS}
    px = {r: {"recipe": {"name": r, "y": r}} for r in M.PREH1_CELLS if r != V2}
    e = M.expected_recipes(parents, px)
    for i in M.V2_IDS:
        assert e[i] == {V2: {"name": V2, "x": i, **M.DELTA}}
    assert e[PRE][V2] == {"name": V2, "y": PARENT, **M.DELTA}
    assert all(e[PRE][r] == px[r]["recipe"] for r in M.PREH1_CELLS[1:])


# ---------------------------------------------------------------- 3a. step-B pre-H1 host resolution (review C1)
def _pre_expected():
    parents = {i: M._receipt(V4RUNS / i / PARENT) for i in M.V2_IDS}
    pxr = {r: M._receipt(V4RUNS / PX / r) for r in M.PREH1_CELLS if r != V2}
    return M.expected_recipes(parents, pxr)[PRE]


def _resolver(drop=()):
    """The option rule of preh1_host.PreH1Fixture.__init__ (case resources + total_steps when continuous_policy is
    None), with ``drop`` options removed (damage; dropping all three is the pre-fix step-B resolution)."""
    import preh1_host
    from particlegan import get_recipe
    case = preh1_host.preh1_case()

    def resolve(r):
        o = dict(num_particles=case["particles"], z_dim=case["z_dim"], batch_size=case["batch_size"])
        if get_recipe(r).continuous_policy is None:
            o["total_steps"] = case["default_steps"]
        return get_recipe(r, **{k: v for k, v in o.items() if k not in drop})
    return resolve


def test_preh1_host_resolution_on_the_real_v4_receipts():
    """The real pre-H1 host (construction only: nothing sampled, trained or written) resolves the 4 PRE recipes to
    exactly the frozen expectation built from the carried v4 receipts; a changed expectation is caught."""
    from benchmarks.toy_audit import api_run
    exp = _pre_expected()
    assert list(exp) == M.PREH1_CELLS
    assert M.preh1_resolution_problems(exp, M.preh1_host_recipe, api_run.json_value) == []
    assert M.preh1_resolution_problems(exp, _resolver(), api_run.json_value) == []
    bad = dict(exp, **{V2: dict(exp[V2], placement_lr_hold=0.0)})
    assert M.preh1_resolution_problems(bad, M.preh1_host_recipe, api_run.json_value) == [V2]


@pytest.mark.parametrize("drop", [("num_particles",), ("z_dim",), ("batch_size",),
                                  ("num_particles", "z_dim", "batch_size")])
def test_preh1_host_resolution_refuses_without_a_host_resource(drop):
    from benchmarks.toy_audit import api_run
    assert M.preh1_resolution_problems(_pre_expected(), _resolver(drop), api_run.json_value) == M.PREH1_CELLS


@pytest.mark.slow
@pytest.mark.skipif(common.PREH1_LEDGER.exists(), reason="the pre-H1 ledger exists (step B refuses then)")
def test_build_all_in_memory(tmp_path, monkeypatch):
    """build_all (every step-B check and document; nothing written) completes on the real checkout, archives and v4
    receipts. Stubbed: check_v2_delta (about 140 s; RUN step 0 and step B run it for real) and the re-derivation
    (real pre-H1 law; test_rederive_is_law_parametric_on_syn). Damage: the pre-fix resolution refuses."""
    import receipt_preh1
    monkeypatch.setattr(M, "LOG", tmp_path / "declarations.log")
    monkeypatch.setattr(receipt_preh1, "check_v2_delta", lambda *a, **k: [])
    monkeypatch.setattr(M, "rederivation", lambda: dict(result="equal", stub=True))
    a = SimpleNamespace(candidate_worktree=WT5, candidate_commit=C5, v2_repo=W / "wt-placement-v2", v2_base=C4)
    want = {M.DECL / f"{i}.json" for i in M.CARD_IDS} | {M.POLICY} | {
        M.STEP_B / f"{n}.json" for n in ("candidates", "carried", "anchors", "preh1")}
    state = lambda: {p: p.exists() for p in [*want, M.STEP_B / "manifest.json"]}  # noqa: E731
    before = state()
    out, extras = M.build_all(a)
    assert set(out) == want and state() == before
    docs = {p.name: json.loads(b) for p, b in out.items() if p.parent == M.STEP_B}
    cand = docs["candidates.json"]
    assert (cand["count"], docs["carried.json"]["count"], docs["anchors.json"]["count"]) == (40, 156, 9)
    assert cand["preh1_cells"] == M.PREH1_CELLS and set(cand["expected_resolved_recipes"]) == {R8A, G1D, PX, R8H, PRE}
    assert set(json.loads(M.V2_SUMMARY.read_text())["selected_hold_labels"]) <= set(cand["labels"][V2])
    assert all(SC.absolute_paths(docs[n]) == [] for n in ("candidates.json", "carried.json", "anchors.json"))
    assert json.loads(out[M.POLICY])["owner_documents"] == M.owner_documents()
    assert extras["build"]["commit"] == C5 and extras["source_delta"]["head"] == C5
    monkeypatch.setattr(M, "preh1_host_recipe", _resolver(("num_particles", "z_dim", "batch_size")))
    with pytest.raises(M.Refused, match="pre-H1 host-resolved recipe differs"):
        M.build_all(a)
    assert state() == before


def test_owner_documents_present_and_missing_refused(tmp_path):
    docs = M.owner_documents()
    assert len(docs) == len(M.OWNER_DOCS) and not any(k.startswith("/") for k in docs)
    with pytest.raises(M.Refused, match="missing"):
        M.owner_documents([*M.OWNER_DOCS, tmp_path / "absent.md"])


@pytest.fixture(scope="module")
def real_prefix():
    from particlegan import Recipe
    from particlegan.recipes import placement_lr_scale
    parents = {i: M._receipt(V4RUNS / i / PARENT) for i in M.V2_IDS}
    pxr = {r: M._receipt(V4RUNS / PX / r) for r in M.PREH1_CELLS if r != V2}
    exp = M.expected_recipes(parents, pxr)
    fps = {i: SC.fingerprint(i, V4RUNS / i / PARENT) for i in M.PREFIX_IDS}
    defaults = {f.name: f.default for f in dataclasses.fields(Recipe) if f.default is not dataclasses.MISSING}
    return exp, fps, placement_lr_scale, defaults, M.prefix_control(exp, fps, placement_lr_scale, defaults)


def test_prefix_control_on_the_v4_parent_cells(real_prefix):
    exp, fps, _, _, pc = real_prefix
    assert pc[R8A]["checks"] == [] and "diagnostic" in pc[R8A]["note"]
    for i in (G1D, PX, PRE):
        k = pc[i]["engage_step"]
        assert k and pc[i]["checks"] and all(int(s) < k for s in pc[i]["checks"]), (i, pc[i])
    for i in (G1D, PX):
        assert pc[i]["reference_checks"] == {s: fps[i]["checks"][s] for s in pc[i]["checks"]}
        assert pc[i]["source"] == f"v4/runs/{i}/{PARENT}"
    assert "reference_checks" not in pc[PRE] and PARENT in pc[PRE]["source"]


def test_engage_step_uses_the_real_placement_lr_scale(real_prefix):
    exp, fps, scale, defaults, pc = real_prefix
    want = exp[G1D][V2]
    parent = {k: v for k, v in want.items() if k not in M.DELTA} | {"name": PARENT}
    steps = max(int(s) for s in fps[G1D]["checks"])
    k = M.engage_step(want, parent, steps, scale, defaults)
    ns = lambda d: SimpleNamespace(**(defaults | d))  # noqa: E731
    assert k == pc[G1D]["engage_step"]
    assert all(scale(ns(want), j) == scale(ns(parent), j) for j in range(k)) and scale(ns(want), k) != scale(ns(parent), k)
    assert M.engage_step(dict(want, placement_lr_hold=0.0), parent, steps, scale, defaults) is None


# ---------------------------------------------------------------- 4. new-cell controls (I2 recipe, I3 stream/prefix)
WANT = {"name": V2, "lr": 1.0, **M.DELTA}
REP = {"initial_models": {"G": "g0", "D": "d0", "prior": "p0"}, "batch_sequence_sha256": "b0"}
CHECKS = {"0": "a0", "50": "a50", "100": "a100"}


def _decl(identity=PX):
    return dict(expected_resolved_recipes={identity: {V2: WANT}},
                stream_references={identity: {V2: dict(REP, source="v4/runs/x/parent")}},
                prefix_control={identity: dict(checks=["0", "50"], engage_step=60,
                                               reference_checks={"0": "a0", "50": "a50"}, source="the v4 parent")})


def _cell(d, identity=PX, name=V2, *, recipe=WANT, rep=REP, checks=CHECKS, status="COMPLETE", **extra):
    write_json(d / "cell.json", dict(identity=identity, candidate=name, status=status, **extra))
    write_json(d / "host" / "receipt.json", {k: v for k, v in dict(recipe=recipe, reproducibility=rep).items()
                                             if v is not None})
    write_json(d / "exact-tap.json", dict(checks=[dict(step=int(s), table_sha256=v) for s, v in checks.items()]))
    return d


def test_new_cell_controls_clean(tmp_path):
    assert SC.new_cell_problems(PX, V2, _cell(tmp_path / "c"), _decl()) == []
    assert SC.new_cell_problems(PX, V2, _cell(tmp_path / "late", checks=dict(CHECKS, **{"100": "zz"})), _decl()) == []


@pytest.mark.parametrize("kw,why", [
    (dict(recipe=dict(WANT, placement_lr_hold=0.0)), "receipt.recipe differs"),       # I2 damage: hold 0.0
    (dict(recipe=None), "no resolved recipe"),
    (dict(resolved_recipe=dict(WANT, placement_radial_centred=False)), "cell.resolved_recipe differs"),
    (dict(recipe_extra=True), "receipt.recipe differs"),
    (dict(rep=dict(REP, initial_models={"G": "g1", "D": "d0", "prior": "p0"})), "initial_models"),
    (dict(rep=dict(REP, batch_sequence_sha256="b1")), "batch_sequence_sha256"),
    (dict(checks=dict(CHECKS, **{"50": "zz"})), "prefix control: check 50"),
    (dict(checks={"0": "a0"}), "prefix control: no check 50"),
])
def test_new_cell_controls_damage(tmp_path, kw, why):
    if kw.pop("recipe_extra", False):
        kw["recipe"] = dict(WANT, sneaky=1)
    problems = SC.new_cell_problems(PX, V2, _cell(tmp_path / "c", **kw), _decl())
    assert any(why in p for p in problems), problems


def test_new_cell_controls_refuse_undeclared_cells(tmp_path):
    assert "not a declared new v5 cell" in SC.new_cell_problems(PX, "minimal", _cell(tmp_path / "c"), _decl())[0]


def test_preh1_set_controls(tmp_path):
    runs = tmp_path / "runs"
    decl = dict(prefix_control={PRE: dict(checks=["0", "50"], engage_step=60)})
    for r in M.PREH1_CELLS:
        _cell(runs / PRE / r, PRE, r, recipe={"name": r}, checks=CHECKS)
    assert SC.preh1_set_problems(runs, decl) == {r: [] for r in M.PREH1_CELLS}
    _cell(runs / PRE / "unified_v20", PRE, "unified_v20", recipe={"name": "unified_v20"},
          rep=dict(REP, batch_sequence_sha256="other"))
    out = SC.preh1_set_problems(runs, decl)
    assert all(any("matched-host breach" in p for p in out[r]) for r in M.PREH1_CELLS)
    _cell(runs / PRE / "unified_v20", PRE, "unified_v20", recipe={"name": "unified_v20"})
    _cell(runs / PRE / V2, PRE, V2, recipe={"name": V2}, checks=dict(CHECKS, **{"0": "zz"}))
    out = SC.preh1_set_problems(runs, decl)
    assert any("check 0 differs" in p for p in out[V2]) and out[PARENT] == []


# ---------------------------------------------------------------- 5. anchors (I1, I2)
def _fp():
    return dict(status="COMPLETE", checks={"0": "a", "50": "b"}, initial_models={"G": "g"}, batch_sequence_sha256="s",
                recipe={"name": "r", "lr": 1.0}, initial_state_sha256="i")


@pytest.mark.parametrize("change,ok", [
    ({}, True),
    (dict(recipe={"name": "r", "lr": 1.0, "placement_lr_hold": 0.0, "placement_radial_centred": False}), True),
    (dict(recipe={"name": "r", "lr": 1.0, "placement_lr_hold": 0.1}), False),
    (dict(recipe={"name": "r", "lr": 2.0}), False),
    (dict(recipe=None), False),
    (dict(checks={"0": "a", "50": "c"}), False),
    (dict(status="DIVERGED"), False),
    (dict(batch_sequence_sha256="t"), False),
    (dict(initial_state_sha256="other"), True),                    # informational only
])
def test_compare_fingerprints(change, ok):
    problems, notes = SC.compare_fingerprints(_fp(), dict(_fp(), **change))
    assert (problems == []) is ok, problems
    assert "extra_recipe_keys" in notes


def test_v4_anchor_references_reproduce_and_placement_anchors_are_added():
    doc = M.anchors_doc()
    assert doc["count"] == 9 and [a["candidate"] for a in doc["anchors"][6:]] == [PARENT] * 3
    v4 = json.loads((O / "v4" / "declarations" / "step-B" / "anchors.json").read_text())["anchors"]
    assert [a["fingerprint"] for a in doc["anchors"][:6]] == [a["fingerprint"] for a in v4]


def test_verify_anchors_on_archived_v4_cells_and_damage(tmp_path):
    rows = [dict(identity=i, candidate=PARENT, fingerprint=SC.fingerprint(i, V4RUNS / i / PARENT))
            for i in (R8A, G1D, PX)]

    def declare(rs):
        p = write_json(tmp_path / "step-B" / "anchors.json", dict(schema=SC.ANCHORS_SCHEMA, anchors=rs))
        bindb(tmp_path / "step-B", [p])
        return p
    p = declare(rows)
    ok = SC.verify_anchors(p, V4RUNS, commit=C4)
    assert ok["status"] == "VALID" and ok["count"] == 3, ok["reason"]
    assert SC.verify_anchors(p, V4RUNS, commit=C5)["status"] == "INVALID"            # ran on another checkout
    bad = copy.deepcopy(rows)
    step = sorted(bad[2]["fingerprint"]["checks"], key=int)[-1]
    bad[2]["fingerprint"]["checks"][step] = "0" * 64
    assert "per-check sha256 differ" in SC.verify_anchors(declare(bad), V4RUNS, commit=C4)["reason"]
    p = declare(rows)
    p.write_text(p.read_text().replace(PARENT, PARENT, 1) + " ")                     # bytes changed after binding
    assert "not bound" in SC.verify_anchors(p, V4RUNS, commit=C4)["reason"]


# ---------------------------------------------------------------- 6. carried cells (section 5)
@pytest.fixture(scope="module")
def carried_real():
    return M.carried_doc(M.v4_archive())


def test_carried_split_and_relative_dirs(carried_real):
    assert carried_real["count"] == 156 and carried_real["split"] == {"v3-via-v4": 114, "v4-proxy": 39,
                                                                       "v4-placement": 3}
    assert not SC.absolute_paths(carried_real)


@pytest.fixture(scope="module")
def v4_cards():
    cards, man = SC.load_cards(O / "v4" / "declarations", schema=common.MANIFEST_SCHEMA_V4)
    assert man["status"] == "BOUND"
    return cards


def _subset(doc):
    seen, out = set(), []
    for e in doc["cells"]:
        if (e["set"], e["identity"]) not in seen and e["status"] == "COMPLETE":
            seen.add((e["set"], e["identity"]))
            out.append(e)
    return out


@pytest.mark.slow
def test_carried_rescore_equals_v4_records_and_tamper(tmp_path, carried_real, v4_cards):
    sub = _subset(carried_real)
    assert {e["set"] for e in sub} == {"v3-via-v4", "v4-proxy", "v4-placement"} and len(sub) >= 5

    def declare(cells):
        p = write_json(tmp_path / "step-B" / "carried.json", dict(carried_real, cells=cells, count=len(cells)))
        bindb(tmp_path / "step-B", [p])
        return p
    recs, summ = SC.score_carried(v4_cards, SC._default_score_table(), declare(sub))
    assert summ["status"] == "VALID", summ["invalid"]
    assert all(r["carried"] and r["source_label"] for r in recs) and len(recs) == len(sub)
    tampered = copy.deepcopy(sub)
    tampered[0]["v4_record_json_sha256"] = "0" * 64
    tampered[1]["cell_json_sha256"] = "0" * 64
    recs, summ = SC.score_carried(v4_cards, SC._default_score_table(), declare(tampered))
    assert summ["status"] == "PARTIAL_INVALID" and len(summ["invalid"]) == 2
    p = declare(sub)
    p.write_text(p.read_text() + " ")
    assert SC.score_carried(v4_cards, SC._default_score_table(), p)[1]["status"] == "INVALID"


def test_carried_compare_flags_a_changed_rescore(tmp_path, carried_real, v4_cards, monkeypatch):
    """Review C2: the bindings hold (cell and v4 record shas match) but the re-score differs from the v4 record on one
    compared field -> PARTIAL_INVALID naming that field; the unchanged re-score is VALID. score_cell is stubbed to
    return the v4 record (the real re-score is test_carried_rescore_equals_v4_records_and_tamper)."""
    v4 = {(c["identity"], c["candidate"]): c
          for c in json.loads((O / "v4" / "selection" / "records.json").read_text())["cells"]}
    sub = _subset(carried_real)[:3]
    p = write_json(tmp_path / "step-B" / "carried.json", dict(carried_real, cells=sub, count=len(sub)))
    bindb(tmp_path / "step-B", [p])
    monkeypatch.setattr(SC, "score_cell", lambda i, n, *a, **k: copy.deepcopy(v4[(i, n)]))
    assert SC.score_carried(v4_cards, None, p)[1]["status"] == "VALID"
    for field in SC.CARRIED_COMPARE:
        monkeypatch.setattr(SC, "score_cell", lambda i, n, *a, _f=field, **k: dict(copy.deepcopy(v4[(i, n)]),
                                                                                  **{_f: "syn-changed"}))
        recs, summ = SC.score_carried(v4_cards, None, p)
        assert summ["status"] == "PARTIAL_INVALID" and len(summ["invalid"]) == len(sub), field
        assert all(r["status"] == "INVALID" and r["carried_mismatch"] == [field] for r in recs), field


@pytest.mark.slow
def test_px_scorer_ignores_common_sha256_but_reads_the_runner_sha(tmp_path, v4_cards):
    """Critique I8: v5 PX cells differ from v4 ones in runner.common_sha256 only; the scorer never reads it."""
    src = V4RUNS / PX / "minimal"
    kw = dict(label=C4[:9], px_manifest=M.PIN["v4_step_c"])
    ref = SC.score_cell(PX, "minimal", src, v4_cards[PX], SC._default_score_table(), **kw)
    assert ref["status"] == "COMPLETE"
    for field, same in (("common_sha256", True), ("source_sha256", False)):
        d = tmp_path / field / "minimal"
        shutil.copytree(src, d)
        cell = json.loads((d / "cell.json").read_text())
        cell["runner"][field] = "0" * 64
        write_json(d / "cell.json", cell)
        got = SC.score_cell(PX, "minimal", d, v4_cards[PX], SC._default_score_table(), **kw)
        assert (SC.carried_compare(got, ref) == []) is same, got.get("reason")


@pytest.mark.slow
@pytest.mark.parametrize("case", ["manifest", "commit", "label", "npz", "name", "host_class"])
def test_px_cell_controls_on_a_copy(tmp_path, v4_cards, case):
    """Forbidden fallbacks and damage on a tmp copy of an archived v4 PX cell: each gives INVALID, never FAIL."""
    d = tmp_path / "minimal"
    shutil.copytree(V4RUNS / PX / "minimal", d)
    kw, recipe = dict(label=C4[:9], px_manifest=M.PIN["v4_step_c"]), "minimal"
    if case == "manifest":
        cell = json.loads((d / "cell.json").read_text())
        write_json(d / "cell.json", dict(cell, manifest_sha256="0" * 64))
    elif case == "commit":
        kw["commit"] = C5                            # as a new v5 cell: it ran on 38ce16c39
    elif case == "label":
        kw["label"] = C5[:9]
    elif case == "npz":
        b = bytearray((d / "exact-tables.npz").read_bytes())
        b[len(b) // 2] ^= 1
        (d / "exact-tables.npz").write_bytes(bytes(b))
    elif case == "host_class":                     # review C3: another host class (all else intact)
        cell = json.loads((d / "cell.json").read_text())
        write_json(d / "cell.json", dict(cell, host_class="synhelp.SynProxy"))
    else:
        recipe = "unified_v20"                       # requested name != recorded name
    got = SC.score_cell(PX, recipe, d, v4_cards[PX], SC._default_score_table(), **kw)
    assert got["status"] == "INVALID" and got.get("verdict") is None, got
    if case == "host_class":
        assert "host_class" in got["reason"], got["reason"]


def test_dispatch_routes_pre_only_to_the_preh1_scorer(monkeypatch):
    import exact_eval
    import preh1_law
    import proxy_law
    seen = []
    for mod, tag in ((preh1_law, "pre"), (proxy_law, "px"), (exact_eval, "exact")):
        monkeypatch.setattr(mod, "score_table", lambda *a, _t=tag: seen.append(_t))
    for i in (PRE, PX, H1, R8A):
        SC.dispatch_score_table(i, None, None)
    assert seen == ["pre", "px", "exact", "exact"]


def test_px_damage_flips_the_verdict_and_a_bad_sha_is_refused(v4_cards):
    """SPEC 13.4 (PX; PRE is stage-P test_damage_control_flips_on_syn): moving narrow-component rows of the PX witness
    to the other mode flips the frozen joint gate to FAIL through the v5 dispatch; a wrong table sha is refused."""
    import gap_v3
    import numpy as np
    import proxy_law
    law = proxy_law.DECLARED
    T = np.ascontiguousarray(proxy_law.build(proxy_law.WITNESS, law).astype(common.TABLE_DTYPE))
    gate = lambda X: gap_v3.joint_gate(v4_cards[PX]["card"], SC.dispatch_score_table(PX, X, common.table_sha256(X)))  # noqa
    assert gate(T)["passed"]
    flips = None
    for k in range(1, 129):
        D = T.copy()
        D[:k, 0] = np.float32(law.means[1])
        if not gate(D)["passed"]:
            flips = k
            break
    assert flips is not None
    with pytest.raises(ValueError):
        SC.dispatch_score_table(PX, T, "0" * 64)


def test_pre_provenance_refuses_synthetic_hosts_and_other_checkouts(tmp_path):
    card = json.loads((common.PREH1_DIR / f"{PRE}.json").read_text())
    cell = dict(identity=PRE, master_commit=C5[:9], checkout_commit=C5, host_class="synhelp.SynPreH1",
                runner=dict(source_sha256=card["host"]["runner_sha256"]))
    ctx = dict(ledger=tmp_path / "ledger.jsonl", step_b_utc=FROZEN)
    for c, pre, why in ((cell, ctx, "pre-H1 provenance: host_class"), (cell, None, "frozen_utc"),
                        (dict(cell, checkout_commit=None), ctx, "checkout_commit"),
                        (dict(cell, checkout_commit=C4), ctx, "checkout_commit"),
                        (dict(cell, runner={}), ctx, "runner sha")):
        with pytest.raises(SC._Reject, match=why):
            SC.provenance(PRE, card, c, label=C5[:9], commit=C5, preh1=pre)


# ---------------------------------------------------------------- 7. pre-H1 ledger reconciliation (I7, defect h)
def _line(recipe, out, utc=LATER):
    return dict(utc=utc, event="run_start", identity=PRE, recipe=recipe, out=str(Path(out).resolve()))


def _ledger(path, *lines):
    path.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in lines))
    return path


def _scored(runs, recipe, line):
    write_json(runs / PRE / recipe / "cell.json", dict(identity=PRE, status="COMPLETE", ledger_entry=line))


def test_reconcile_ledger(tmp_path):
    runs, plan = tmp_path / "runs", M.PREH1_CELLS
    led, att = tmp_path / "ledger.jsonl", tmp_path / "attempts.jsonl"
    v2 = _line(V2, runs / PRE / V2)
    _scored(runs, V2, v2)
    rec = lambda: SC.reconcile_ledger(_ledger(led, *lines), att, runs, plan, FROZEN)  # noqa: E731
    lines = [v2]
    assert rec()["status"] == "VALID" and rec()["matches"][0]["match"] == "cell"
    ref = _line("unified_v20", runs / PRE / "unified_v20")
    lines = [ref, v2]
    assert "first ledger line" in " ".join(rec()["reasons"])
    lines = [v2, ref]
    r = rec()                                   # a reference without a cell or attempt: an anomaly, not fatal
    assert r["status"] == "VALID" and r["anomalies"] and r["order"] == [V2, "unified_v20"]
    lines = [v2, _line("minimal", runs / PRE / "minimal")]
    assert any("not a plan-(b)" in a for a in rec()["anomalies"])
    early = dict(v2, utc="2026-12-17T11:00:00+00:00")
    _scored(runs, V2, early)
    lines = [early]
    assert any("not after the v5 step-C" in x for x in rec()["reasons"])
    _scored(runs, V2, v2)
    lines = []
    assert any("without a matching ledger line" in x for x in rec()["reasons"])
    lines = [dict(v2, out=str(tmp_path / "elsewhere"))]
    assert rec()["status"] == "INVALID"


def test_run_job_attempts_reconcile_with_the_ledger(otmp, monkeypatch):
    """I7 rehearsal: a crashed v2 attempt (ledger line, partial dir, no cell) is moved aside with its resolved out; a
    killed queue's leftover is moved with its out; the retry's cell matches; the ledger reconciles VALID."""
    monkeypatch.setattr(RS, "LOGQ", otmp / "queue.log")
    monkeypatch.setattr(RS, "LOGD", otmp / "selection")
    runs, failed, att, led = otmp / "runs", otmp / "failed", otmp / "attempts.jsonl", otmp / "ledger.jsonl"
    out = runs / PRE / ".." / PRE / V2                       # unresolved spelling: attempts record the resolved out
    seen = []

    def crash(cmd, **kw):
        seen.append(cmd)
        with led.open("a") as f:
            f.write(json.dumps(_line(V2, out), sort_keys=True) + "\n")
        out.mkdir(parents=True, exist_ok=True)
        (out / "partial.log").write_text("x")
        return SimpleNamespace(returncode=1)
    r = RS.run_job("preh1", PRE, V2, out, runner=crash, failed_root=failed, attempts_log=att)
    assert r[2] == "NO_CELL (rc=1)" and Path(r[4]) == failed / PRE / V2 / "attempt-1"
    assert "run_preh1.py" in seen[0][2] and str(RS.PRE_CARD) in seen[0]
    ev = [json.loads(x) for x in att.read_text().splitlines()]
    assert ev[-1]["event"] == "attempt" and ev[-1]["status"] == "NO_CELL" and ev[-1]["out"] == str(out.resolve())
    with led.open("a") as f:                                 # a killed queue: ledger line + leftover, no attempt line
        f.write(json.dumps(_line(V2, out), sort_keys=True) + "\n")
    out.mkdir(parents=True)
    (out / "partial.log").write_text("y")

    def ok(cmd, **kw):
        line = _line(V2, out, utc="2026-12-18T00:00:09+00:00")
        with led.open("a") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")
        write_json(out / "cell.json", dict(identity=PRE, status="COMPLETE", ledger_entry=line))
        return SimpleNamespace(returncode=0)
    r = RS.run_job("preh1", PRE, V2, out, runner=ok, failed_root=failed, attempts_log=att)
    assert r[2] == "COMPLETE (rc=0)"
    ev = [json.loads(x) for x in att.read_text().splitlines()]
    assert [e["event"] for e in ev] == ["attempt", "moved_leftover", "attempt"]
    assert ev[1]["out"] == str(out.resolve()) and ev[1]["to"].endswith("attempt-2")
    assert RS.run_job("preh1", PRE, V2, out, runner=ok, failed_root=failed, attempts_log=att)[2] == "SKIPPED_EXISTING"
    rec = SC.reconcile_ledger(led, att, runs, M.PREH1_CELLS, FROZEN)
    assert rec["status"] == "VALID", rec["reasons"]
    assert [m["match"] for m in rec["matches"]] == ["no_cell_attempt", "no_cell_attempt", "cell"]


# ---------------------------------------------------------------- 8. paths (v4 gap 2; I7)
def test_relativize_and_absolute_paths():
    x = {str(O / "v5" / "runs"): [str(O), f"see {O / 'v4' / 'x.json'}", str(O.parent.parent / "work" / "wt")]}
    r = SC.relativize(x)
    assert r == {"v5/runs": [".", "see v4/x.json", "../../work/wt"]} and SC.absolute_paths(r) == []
    assert sorted(SC.absolute_paths({"a": "at /tmp/x", "b": ["~/y"], "/k": 1})) == [
        ("$.<key>", "/k"), ("$.a", "/tmp/x"), ("$.b[0]", "~/y")]
    assert SC.absolute_paths("R8A/G1D and a / b, ratio 1/2") == []
    for s, tok in (("see `/Users/x/y`", "/Users/x/y"), ("a|/home/x", "/home/x"), ("x;/tmp/y", "/tmp/y"),
                   ("{/private/z}", "/private/z"), ("~/a", "~/a")):        # review C5: after `, |, ; and {
        assert [t for _, t in SC.absolute_paths(s)] == [tok], s
    for s in ("https://github.com/x/y", "+/-0.1", "../../work/wt", "v4/runs/x", "and/or"):
        assert SC.absolute_paths(s) == [], s


# ---------------------------------------------------------------- 9. queue phases and gates (I1, I11)
def test_plan_phases():
    cands = ["minimal", V2]
    carried = {(i, "minimal") for i in RS.CELL_IDENTITIES}
    anchors = [(R8A, "minimal"), (G1D, PARENT)]
    pre = M.PREH1_CELLS
    assert RS.PHASES == ("anchors", "preh1-v2", "preh1-refs", "cells")
    assert RS.plan("anchors", cands, carried, anchors, pre) == [
        ("anchor", R8A, "minimal", RS.ANCHOR_RUNS / R8A / "minimal"),
        ("anchor", G1D, PARENT, RS.ANCHOR_RUNS / G1D / PARENT)]
    assert RS.plan("preh1-v2", cands, carried, anchors, pre) == [("preh1", PRE, V2, RS.RUNS / PRE / V2)]
    assert [j[2] for j in RS.plan("preh1-refs", cands, carried, anchors, pre)] == pre[1:]
    assert [(j[1], j[2]) for j in RS.plan("cells", cands, carried, anchors, pre)] == [
        (R8A, V2), (G1D, V2), (PX, V2), (R8H, V2)]
    with pytest.raises(RS.Refused):
        RS.plan("all", cands, carried, anchors, pre)


def test_job_commands():
    out = Path("/x")
    assert RS.job_cmd(PX, V2, out, "l")[2].endswith("run/run_proxy_v5.py")
    assert RS.job_cmd(G1D, V2, out, "l")[2].endswith("run/run_g1d_v3.py")
    assert RS.job_cmd(R8H, V2, out, "l")[-2:] == ["--card", str(RS.ACQ_CARD)]
    assert RS.job_cmd(PRE, V2, out, "l")[3:5] == ["--card", str(RS.PRE_CARD)]
    assert all("auto" not in RS.job_cmd(i, V2, out, "l") for i in (R8A, G1D, PX, PRE, R8H))


@pytest.mark.parametrize("argv", [[], ["--phase", "all"], ["--phase", "cells", "--workers", "5"],
                                  ["--phase", "preh1-v2", "--workers", "2"], ["--phase", "cells", "--workers", "0"]])
def test_main_argument_refusals(argv):
    with pytest.raises(SystemExit):
        RS.main(argv)


@pytest.mark.skipif(common.POLICY_PATH.exists(), reason="the v5 policy exists (after step B)")
def test_queue_and_proxy_wrapper_refuse_without_a_v5_policy(tmp_path, monkeypatch):
    """D5/I6: no policy -> no stage-P fallback; the queue and the proxy wrapper refuse before anything is created."""
    monkeypatch.setattr(RS, "LOGQ", tmp_path / "queue.log")
    assert RS.main(["--phase", "anchors", "--workers", "1"]) == RS.EXIT_REFUSED
    assert json.loads((tmp_path / "queue.log").read_text())["event"] == "refused"
    with pytest.raises(RS.Refused, match="no bound v5 policy"):
        RS.preflight("cells")
    assert RPV.main(["--recipe", V2, "--out", str(tmp_path / "px")]) == 3 and not (tmp_path / "px").exists()


def test_proxy_wrapper_refuses_another_policy_commit(tmp_path):
    pol = write_json(tmp_path / "policy.json", dict(schema=common.POLICY_SCHEMA, checkouts=dict(candidate=dict(
        worktree=str(WT4), commit=C4, source_sha256="1" * 64))))
    bindb(tmp_path / "step-B", [pol], build=dict(worktree=str(WT4), commit=C4, source_sha256="1" * 64))
    with pytest.raises(RPV.ProxyV5Refused, match="not db0d8cd5"):
        RPV.preflight(pol, tmp_path / "step-B")
    pol.write_text(pol.read_text() + " ")
    with pytest.raises(RPV.ProxyV5Refused, match="no bound v5 policy"):
        RPV.preflight(pol, tmp_path / "step-B")
    with pytest.raises(RS.Refused, match="unknown phase"):
        RS.preflight("all")


def test_preh1_order_gate(tmp_path):
    pre, led, runs, failed = M.PREH1_CELLS, tmp_path / "ledger.jsonl", tmp_path / "runs", tmp_path / "failed"
    gate = lambda phase: RS.preh1_order_gate(phase, pre, led, runs, failed)  # noqa: E731
    gate("preh1-v2")
    _ledger(led, {"recipe": V2})
    gate("preh1-v2")                                           # the one disclosed v2 retry
    _ledger(led, {"recipe": V2}, {"recipe": V2})
    with pytest.raises(RS.Refused, match="started 2 times without a cell; the one retry is used"):
        gate("preh1-v2")                                       # review C6: no third observation
    _ledger(led, {"recipe": V2})
    for k in (1, 2):
        (failed / PRE / V2 / f"attempt-{k}").mkdir(parents=True)
    with pytest.raises(RS.Refused, match="one retry is used"):
        gate("preh1-v2")                                       # two moved-aside attempts are two starts
    _ledger(led, {"recipe": V2}, {"recipe": "unified_v20"})
    with pytest.raises(RS.Refused, match="v2"):
        gate("preh1-v2")
    for phase in ("preh1-refs", "cells"):                      # review C5: cells needs v2's pre-H1 cell too
        with pytest.raises(RS.Refused, match="preh1-v2 first"):
            gate(phase)
    write_json(runs / PRE / V2 / "cell.json", {})
    gate("preh1-refs")
    gate("cells")
    _ledger(led, {"recipe": V2}, {"recipe": "unified_v20"}, {"recipe": "unified_v20"})
    with pytest.raises(RS.Refused, match="unified_v20: started 2 times"):
        gate("preh1-refs")
    write_json(runs / PRE / "unified_v20" / "cell.json", {})
    gate("preh1-refs")                                         # a finished reference is skipped, not retried
    gate("cells")                                              # the cells phase observes nothing pre-H1


@pytest.fixture
def preflight_stubs(monkeypatch):
    """Every preflight check before the phase gates stubbed to pass (each is tested on its own); the gates record."""
    calls = []
    monkeypatch.setattr(common, "bound_policy_checkout", lambda *a, **k: (str(WT5), C5, "0" * 64))
    monkeypatch.setattr(common, "freeze_chain", lambda *a, **k: None)
    monkeypatch.setattr(common, "require_bound_file", lambda *a, **k: None)
    monkeypatch.setattr(SC, "preh1_chain_status", lambda *a, **k: dict(status="VALID", reasons=[]))
    monkeypatch.setattr(SC, "load_frozen_candidates", lambda p: dict(
        status="BOUND", candidates=["minimal", V2], sha256="0" * 64, decl=dict(preh1_cells=M.PREH1_CELLS)))
    monkeypatch.setattr(SC, "_step_b_bound", lambda p, schema: (dict(cells=[], anchors=[]), "0" * 64))
    monkeypatch.setattr(RS, "preh1_order_gate", lambda phase, pre, *a, **k: calls.append(("order", phase)))
    monkeypatch.setattr(RS, "anchors_carried_gate", lambda carried=True: calls.append(("gate", carried)))
    return calls


@pytest.mark.parametrize("phase,want", [
    ("anchors", []), ("preh1-v2", [("order", "preh1-v2"), ("gate", True)]),
    ("preh1-refs", [("order", "preh1-refs"), ("gate", True)]), ("cells", [("order", "cells"), ("gate", False)])])
def test_preflight_wires_the_phase_gates(preflight_stubs, phase, want):
    """Review C3: preflight calls the order gate and the anchors(/carried) gate for every phase after anchors."""
    assert RS.preflight(phase)[4] == M.PREH1_CELLS and preflight_stubs == want
    preflight_stubs.clear()
    RS.preflight(phase, gates=False)
    assert preflight_stubs == want[:1]


def test_anchors_carried_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(RS, "LOGQ", tmp_path / "queue.log")
    monkeypatch.setattr(SC, "verify_anchors", lambda **k: dict(status="INVALID", reason="syn mismatch"))
    with pytest.raises(RS.Refused, match="anchors INVALID: syn mismatch"):
        RS.anchors_carried_gate()
    monkeypatch.setattr(SC, "verify_anchors", lambda **k: dict(status="VALID", count=9))
    monkeypatch.setattr(SC, "load_cards", lambda *a, **k: ({}, dict(bound_code={})))
    monkeypatch.setattr(SC, "_default_score_table", lambda: None)
    monkeypatch.setattr(SC, "score_carried", lambda *a, **k: ([], dict(status="PARTIAL_INVALID", invalid=["x"])))
    with pytest.raises(RS.Refused, match="carried re-score PARTIAL_INVALID"):
        RS.anchors_carried_gate()
    monkeypatch.setattr(SC, "score_carried", lambda *a, **k: ([], dict(status="VALID", cells=156)))
    RS.anchors_carried_gate()
    assert json.loads((tmp_path / "queue.log").read_text().splitlines()[-1])["event"] == "gate_ok"
    monkeypatch.setattr(SC, "score_carried", lambda *a, **k: pytest.fail("the cells gate re-scores nothing"))
    RS.anchors_carried_gate(carried=False)                      # review C5: the cells phase, anchors only
    assert json.loads((tmp_path / "queue.log").read_text().splitlines()[-1])["carried"] is None
    monkeypatch.setattr(SC, "verify_anchors", lambda **k: dict(status="INVALID", reason="syn mismatch"))
    with pytest.raises(RS.Refused, match="anchors INVALID"):
        RS.anchors_carried_gate(carried=False)


def test_import_root_in_process():
    assert RS.import_root_problems(WT5) == []
    assert RS.import_root_problems(WT4)


# ---------------------------------------------------------------- 10. step C and the bound code (I4, I5, D7)
def test_step_c_checks(tmp_path):
    f = write_json(tmp_path / "x.json", {"a": 1})
    code = {"v5/lib/a.py": "0" * 64}
    docs = [write_json(tmp_path / "OWNER.md", {"owner": 1})]
    sb, led = tmp_path / "step-B", tmp_path / "ledger.jsonl"
    bindb(sb, [f], bound_code=code, owner_documents=M.owner_documents(docs))
    chk = lambda c=code, **k: M.step_c_checks(sb, led, c, docs=docs, **k)  # noqa: E731
    assert chk()[0]["step"] == "B"
    for other in ({**code, "v5/lib/b.py": "1" * 64}, {"v5/lib/a.py": "1" * 64}, {}):
        with pytest.raises(M.Refused, match="I5"):
            chk(other)
    led.write_text("")
    chk()
    led.write_text('{"recipe": "x"}\n')
    with pytest.raises(M.Refused, match="not empty"):
        chk()
    assert chk(check=True)[0]["step"] == "B"                   # review C4: --step-c --check repeatable after runs
    led.unlink()
    with pytest.raises(M.Refused, match="owner documents changed"):  # review C3: a document added or dropped
        M.step_c_checks(sb, led, code, docs=[*docs, f])
    docs[0].write_text("{}")
    for check in (False, True):                                # review C3: an owner document edited after step B
        with pytest.raises(M.Refused, match="owner documents changed"):
            chk(check=check)
    write_json(docs[0], {"owner": 1})
    chk()
    f.write_text("{}")
    with pytest.raises(M.Refused, match="changed since step B"):
        chk()
    WD.bindv(sb, [f], "C", bound_code=code)
    with pytest.raises(M.Refused, match="step"):
        chk()


def test_bound_code_scope():
    code = M.bound_code()
    assert M.UNBOUND_CODE == ("v5/lib/board_v5.py",) and "v5/lib/board_v5.py" not in code
    for k in ("v5/lib/score_cells.py", "v5/lib/rank_v5.py", "v5/lib/common.py", "v5/run/run_h1.py",
              "v5/run/run_proxy_v5.py", "v5/run/run_preh1.py", "v5/selection/run_selection.py",
              "v5/declarations/make_declarations.py", "v5/preh1/receipt_preh1.py", "v5/controls/capacity.py"):
        assert code[k] == common.sha256_file(O / k), k
    assert not any(k.startswith("/") or "itests" in k or "tests/" in k for k in code)


# ---------------------------------------------------------------- 11. competence, selection and the H1 gate
def test_rank_v5_competence():
    cells = {t: WD.rec(t, "c") for t in SC.GATING}
    assert SC.rank_v5.competent(cells)[0] is True
    assert SC.rank_v5.competent({**cells, PRE: None})[0] is None                       # plan (b): not determined
    assert SC.rank_v5.competent({**cells, PRE: WD.rec(PRE, "c", "FAIL")})[0] is False
    assert SC.rank_v5.competent({**cells, PX: WD.rec(PX, "c", "FAIL"), PRE: None})[0] is False
    assert SC.rank_v5.competent({**cells, PRE: WD.rec(PRE, "c", status="BLOCKED")})[0] is None


def test_world_no_competent(otmp, monkeypatch):
    out, _ = WD.build(otmp, monkeypatch, "no_competent")
    sel, c = out["selection"], out["candidates"]
    assert sel["status"] == "NO_COMPETENT" and sel["selected"] is None
    assert c["minimal"]["preh1_note"] == SC.PLAN_B_NOT_RUN and c["atlas"]["preh1_note"] == SC.PLAN_B_INELIGIBLE
    assert c["atlas"]["competent"] == "INELIGIBLE" and c[PARENT]["preh1_note"].startswith("reference")
    assert c[V2]["competent"] is False and c[V2]["labels"] == WD.LABELS[V2] and c["minimal"]["pareto"] is None
    assert out["candidate_set"]["labelled"] == sorted(WD.LABELS)
    assert SC.absolute_paths(out) == [] and out["preh1"]["status"] == "VALID"


def test_world_undetermined(otmp, monkeypatch):
    out, _ = WD.build(otmp, monkeypatch, "undetermined")
    assert out["selection"]["status"] == "UNDETERMINED" and out["selection"]["undetermined"] == [V2]
    assert out["candidates"][V2]["cells"][PRE] == "NOT_RUN" and out["candidates"][V2]["preh1_note"] == "NOT_RUN"


def test_world_selected_and_h1_gate(otmp, monkeypatch):
    import run_h1 as RH
    out, p = WD.build(otmp, monkeypatch, "selected")
    sel = out["selection"]
    assert sel["status"] == "SELECTED" and sel["selected"] == V2 and sel["selected_labels"] == WD.LABELS[V2]
    assert RH.verify_selection is SC.verify_selection_v5 and RH.SelectionRefused is SC.SelectionRefused
    kw = dict(candidates=p["cand"], preh1_status=WD.PRE_VALID)
    got = SC.verify_selection_v5(V2, p["records"], p["decl"], lambda: out, **kw)
    assert got["selected"] == V2 and got["selected_labels"] == WD.LABELS[V2]
    assert got["selection_json_sha256"] == out["selection_digest"]
    with pytest.raises(SC.SelectionRefused, match="H1 runs only the SELECTED"):
        SC.verify_selection_v5("minimal", p["records"], p["decl"], **kw)
    with pytest.raises(SC.SelectionRefused, match="fresh re-score"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], lambda: dict(out, selection_digest="0"), **kw)
    with pytest.raises(SC.SelectionRefused, match="pre-H1 chain"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], candidates=p["cand"],
                               preh1_status=dict(status="INVALID", reasons=["syn"]))
    r = json.loads(p["records"].read_text())
    r["candidates"][PARENT]["labels"] = {"family": "relabelled"}
    write_json(p["records"], r)
    with pytest.raises(SC.SelectionRefused, match="labels differ"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], **kw)


def test_world_selection_refused_for_other_outcomes(otmp, monkeypatch):
    out, p = WD.build(otmp, monkeypatch, "no_competent")
    kw = dict(candidates=p["cand"], preh1_status=WD.PRE_VALID)
    with pytest.raises(SC.SelectionRefused, match="'NO_COMPETENT'"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], **kw)
    out, p = WD.build(otmp / "c4", monkeypatch, "selected", commit=C4)
    with pytest.raises(SC.SelectionRefused, match="not the bound v5 policy commit"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], **kw)
    WD.bindv(p["decl"], [], "C", bound_code={}, step_b_manifest_sha256="0" * 64)
    with pytest.raises(SC.SelectionRefused, match="freeze chain"):
        SC.verify_selection_v5(V2, p["records"], p["decl"], **kw)


@pytest.mark.parametrize("kw,why", [
    (dict(anchors="INVALID"), "anchors not reproduced"),
    (dict(carried="PARTIAL_INVALID"), "carried cells PARTIAL_INVALID"),
    (dict(carried="INVALID"), "carried cells INVALID"),
    (dict(preh1_status=dict(status="INVALID", reasons=["syn receipt"])), "pre-H1 chain or receipt"),
    ("ledger", "pre-H1 ledger"),
])
def test_world_fatal_status_makes_the_selection_invalid(otmp, monkeypatch, kw, why):
    """Review C2: each fatal status goes through score_all; the same world is SELECTED without it."""
    if kw == "ledger":                                         # a v2 line with no cell and no attempt
        kw = dict(ledger_lines=[_line(V2, otmp / "runs" / PRE / V2)])
    out, _ = WD.build(otmp, monkeypatch, "selected", **kw)
    sel = out["selection"]
    assert sel["status"] == "INVALID" and sel["selected"] is None and why in sel["headline"], sel


def test_world_label_change_changes_the_digest(otmp, monkeypatch):
    a, _ = WD.build(otmp / "a", monkeypatch, "selected")
    labels = dict(WD.LABELS, **{V2: dict(WD.LABELS[V2], mechanism="relabelled")})
    b, _ = WD.build(otmp / "b", monkeypatch, "selected", labels=labels)
    assert b["selection"]["selected_labels"]["mechanism"] == "relabelled"
    assert a["selection_digest"] != b["selection_digest"]


def test_world_invalid_new_cell_blocks_selection(otmp, monkeypatch):
    """A new v5 cell failing a v5 control (here: no frozen expected recipe) makes the selection INVALID."""
    _cell(otmp / "runs" / PX / V2, PX, V2)
    monkeypatch.setattr(SC, "score_cell", lambda i, n, *a, **k: WD.rec(i, n, carried=False, source_label=C5[:9]))
    out, _ = WD.build(otmp, monkeypatch, "selected")
    assert out["selection"]["status"] == "INVALID" and "INVALID new v5 cell" in out["selection"]["headline"]
    assert any(c["identity"] == PX and c["candidate"] == V2 and c["status"] == "INVALID" for c in out["cells"])


def test_h1_lock_chain_paths():
    import run_h1 as RH
    locks = [RH.lock_path(RH.LOCK_DIR), RH.V4_LOCK, RH.V3_LOCK]
    assert locks == [V5 / "confirmation" / RH.LOCK_NAME, O / "v4" / "confirmation" / RH.LOCK_NAME,
                     O / "v3" / "confirmation" / RH.LOCK_NAME]
    assert RH.RECORDS_SCHEMA == SC.SCHEMA and RH.MANIFEST_SCHEMA == common.MANIFEST_SCHEMA_V5
    assert not any(p.exists() for p in locks)


@pytest.mark.parametrize("which", ["v3", "v4", "v5"])
def test_h1_locks_refuse_before_any_write(tmp_path, which):
    import run_h1 as RH
    lk, v3, v4 = tmp_path / "lock", tmp_path / "v3.json", tmp_path / "v4.json"
    target = {"v3": v3, "v4": v4, "v5": RH.lock_path(lk)}[which]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("{}")
    before = sorted(p.name for p in tmp_path.rglob("*"))
    with pytest.raises(RH.LockRefused):
        RH.run(tmp_path / "card.json", tmp_path / "out", recipe_name=V2, lock_dir=lk, log_path=tmp_path / "h1.log",
               v3_lock=v3, v4_lock=v4)
    assert sorted(p.name for p in tmp_path.rglob("*")) == before


# ---------------------------------------------------------------- 12. the run_h1 shim (I8)
def _v4_function_source(name):
    src = (O / "v4" / "run" / "run_h1.py").read_text()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(src, node)


def test_shim_holds_the_v4_functions_verbatim():
    import run_preh1
    shim = RPV.h1_shim()
    for name in ("media_dependencies", "diverged_evidence"):
        assert getattr(shim, name) is getattr(run_preh1, name)
        assert inspect.getsource(getattr(shim, name)).rstrip() == _v4_function_source(name)
    assert shim.SOURCE == str(V5 / "run" / "run_preh1.py")


def test_install_shim(monkeypatch):
    monkeypatch.setitem(sys.modules, "run_h1", types.ModuleType("run_h1"))
    with pytest.raises(RPV.ProxyV5Refused, match="already imported"):
        RPV.install_shim()
    monkeypatch.delitem(sys.modules, "run_h1")
    assert RPV.install_shim().SOURCE.endswith("run_preh1.py")
    assert RPV.install_shim() is sys.modules["run_h1"]


# ---------------------------------------------------------------- 13. synthetic re-derivation (section 12 step B.2)
@pytest.mark.slow
def test_rederive_is_law_parametric_on_syn():
    import admit_preh1 as A
    import preh1_law
    import synhelp
    law = synhelp.syn()[0]
    card, scorer = synhelp.syn_card(), preh1_law.synthetic_scorer(law)
    _, der, _ = synhelp.admitted_syn_card()
    refs = {"tables": {n: {"table_sha256": sha} for n, (_, sha) in A.build_refs(card, law).items()}}
    assert M.rederive(card, law, scorer, refs, der) == []
    bad = copy.deepcopy(refs)
    bad["tables"]["witness"]["table_sha256"] = "0" * 64
    assert "reference table shas differ" in M.rederive(card, law, scorer, bad, der)[0]
    assert any("gates" in x for x in M.rederive(card, law, scorer, refs, dict(der, gates={})))
    other = synhelp.syn(1)[0]                                              # the wrong law
    assert M.rederive(card, other, preh1_law.synthetic_scorer(other), refs, der)


# ---------------------------------------------------------------- 14. fresh processes (I6, I8, I10)
PATHS = [str(V5 / d) for d in ("lib", "run", "preh1", "selection", "declarations")]


def _fresh(prefix, code):
    head = f"import sys, json; sys.path[:0] = {PATHS!r}\n"
    cmd = shlex.split((V5 / prefix).read_text()) + ["-c", head + code]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(V5 / "itests"), timeout=200)
    assert res.returncode == 0, res.stderr[-2000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


@pytest.mark.slow
def test_fresh_candidate_block_first_configures_v5():
    out = _fresh("py-v5.txt", (
        "import common; before = common.MASTER_COMMIT_FULL\n"
        "import make_declarations as M; c = M.candidate_block(M.V4_WORKTREE.parent / 'wt-candidate-v5', M.C5)\n"
        "import preh1_host, score_cells, run_selection, run_proxy_v5, particlegan\n"
        "print(json.dumps(dict(before=before, after=common.MASTER_COMMIT_FULL, pg=particlegan.__file__,\n"
        "    roots=run_selection.import_root_problems(c['worktree']), dflt=c['default_recipe'])))"))
    assert out["before"] == C4                      # the hazard: the stage-P fallback configured at import
    assert out["after"] == C5 and out["pg"].startswith(str(WT5)) and out["roots"] == []
    assert out["dflt"] == "unified_v20"


@pytest.mark.slow
def test_fresh_preh1_import_before_candidate_block_refuses():
    out = _fresh("py-v5.txt", (
        "import preh1_host, common, make_declarations as M\n"
        "try:\n    M.candidate_block(M.V4_WORKTREE.parent / 'wt-candidate-v5', M.C5); r = 'configured'\n"
        "except M.Refused as e:\n    r = 'refused: ' + str(e)\n"
        "print(json.dumps(dict(r=r, commit=common.MASTER_COMMIT_FULL)))"))
    assert out["r"].startswith("refused") and "cannot be replaced" in out["r"] and out["commit"] == C4


@pytest.mark.slow
def test_fresh_run_h1_import_has_no_side_effect_and_proxy_gets_the_shim():
    out = _fresh("py-v5.txt", (
        "from pathlib import Path\n"
        f"V5 = Path({str(V5)!r}); snap = lambda: sorted((str(p), p.stat().st_mtime_ns) for p in V5.rglob('*')\n"
        "    if p.is_file() and '/itests/' not in str(p) and not p.name.startswith('itests-')\n"
        "    and not (p.parent == V5 and p.suffix == '.md'))   # operator docs may be edited concurrently\n"
        "import common, sys\n"
        f"common.configure({str(WT5)!r}, {C5!r}, common.source_sha256({str(WT5)!r}))\n"
        "before = snap(); import run_h1, score_cells; after = snap()\n"
        "same = sorted(set(before) ^ set(after)) or (run_h1.verify_selection is score_cells.verify_selection_v5)\n"
        "del sys.modules['run_h1']\n"
        "import run_proxy_v5; shim = run_proxy_v5.install_shim(); import run_proxy\n"
        "print(json.dumps(dict(same=same, shim=sys.modules['run_h1'] is shim, src=shim.SOURCE,\n"
        "    real_loaded=hasattr(sys.modules['run_h1'], 'run'))))"))
    assert out == dict(same=True, shim=True, src=str(V5 / "run" / "run_preh1.py"), real_loaded=False)


@pytest.mark.slow
def test_fresh_prefixes_dry_import():
    """I10 step 0: the v5 prefix imports the pinned stack from wt-candidate-v5; the stage-P prefix PYC does not."""
    code = ("import torch, numpy, scipy, particlegan, run_selection\n"
            "print(json.dumps(dict(torch=torch.__version__, numpy=numpy.__version__, scipy=scipy.__version__,\n"
            f"    pg=particlegan.__file__, roots=run_selection.import_root_problems({str(WT5)!r}))))")
    v5 = _fresh("py-v5.txt", code)
    assert (v5["torch"].split("+")[0], v5["numpy"], v5["scipy"]) == ("2.15.0", "2.5.5", "1.18.1")
    assert v5["pg"].startswith(str(WT5)) and v5["roots"] == []
    pc = _fresh("py.txt", code)
    assert pc["pg"].startswith(str(WT4)) and pc["roots"]


# ---------------------------------------------------------------- 15. after the freeze (skipped before step C)
@pytest.mark.frozen
def test_frozen_declarations():
    sb = common.STEP_B_DIR
    _, c_sha, b_sha = common.freeze_chain()
    b, _ = common.bound_manifest(sb, common.MANIFEST_SCHEMA_V5)
    c, _ = common.bound_manifest(common.DECL_DIR, common.MANIFEST_SCHEMA_V5)
    assert c["bound_code"] == b["bound_code"] and "v5/lib/board_v5.py" not in c["bound_code"]
    carried = json.loads((sb / "carried.json").read_text())
    assert carried["count"] == 156 and carried["split"] == {"v3-via-v4": 114, "v4-proxy": 39, "v4-placement": 3}
    anchors = json.loads((sb / "anchors.json").read_text())
    v4 = json.loads((O / "v4" / "declarations" / "step-B" / "anchors.json").read_text())["anchors"]
    assert anchors["count"] == 9 and [a["fingerprint"] for a in anchors["anchors"][:6]] == [
        a["fingerprint"] for a in v4]
    assert common.bound_policy_checkout()[1] == C5
    cset = SC.load_frozen_candidates(sb / "candidates.json")
    assert cset["status"] == "BOUND" and cset["count"] == 40 and cset["decl"]["preh1_cells"] == M.PREH1_CELLS
    assert set(cset["decl"]["expected_resolved_recipes"]) == {R8A, G1D, PX, R8H, PRE}


@pytest.mark.frozen
def test_frozen_preflight_wires_the_gates(monkeypatch):
    """Review C3: the real preflight on the frozen state; the gates are recorded, not run."""
    calls = []
    monkeypatch.setattr(RS, "preh1_order_gate", lambda phase, pre, *a, **k: calls.append(("order", phase)))
    monkeypatch.setattr(RS, "anchors_carried_gate", lambda carried=True: calls.append(("gate", carried)))
    for phase in RS.PHASES:
        cands, carried, anchors, _, pre = RS.preflight(phase)
        assert (len(cands), len(carried), len(anchors), pre) == (40, 156, 9, M.PREH1_CELLS)
    assert calls == [("order", "preh1-v2"), ("gate", True), ("order", "preh1-refs"), ("gate", True),
                     ("order", "cells"), ("gate", False)]


@pytest.mark.frozen
@pytest.mark.slow
def test_frozen_full_carried_rescore():
    cards, man = SC.load_cards()
    recs, summ = SC.score_carried(cards, SC._default_score_table(), bound_code=man["bound_code"])
    assert summ["status"] == "VALID" and summ["cells"] == 156, summ.get("invalid")

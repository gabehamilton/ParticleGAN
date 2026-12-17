"""Policy v4 tests (SPEC-B section 8): the declared checkout (gap 1), the five other PR #2 gap fixes, carried-cell and
anchor binding on the real v3 cells (read only), the proxy identity on SYNTHETIC laws only, rank_v4, the declaration
helpers and the v4 board.

Never freezes, never runs the selection or H1, never scores or trains anything on the declared proxy law: proxy
metric, admission and host-plumbing tests use proxy_law.ProxyLaw instances with other parameters (SYN), the H1 card is
a synthetic one, and every H1 call is refused before its lock."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.dont_write_bytecode = True
V4 = Path(__file__).resolve().parents[1]
for _p in (V4 / "lib", V4 / "run", V4 / "controls", V4 / "admission"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

common.ensure_master_on_path()
import board_v4  # noqa: E402
import gap_v3  # noqa: E402
import proxy_host  # noqa: E402
import proxy_law  # noqa: E402
import rank_v4  # noqa: E402
import run_admission as RA  # noqa: E402
import run_h1  # noqa: E402
import run_proxy  # noqa: E402
import score_cells as S  # noqa: E402
import test_board_v3 as TB  # noqa: E402
from test_board_v3 import world  # noqa: E402,F401  (fixture)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MD = _load("make_declarations_v4", V4 / "declarations" / "make_declarations.py")
RS = _load("run_selection_v4", V4 / "selection" / "run_selection.py")
R8A, R8H, G1D, PX, H1 = common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_PROXY, common.ID_H1
# A synthetic proxy law: every parameter differs from proxy_law.DECLARED (which no test scores, admits or trains on).
SYN = proxy_law.ProxyLaw(means=(-1.0, 2.0), sds=(0.2, 0.5), masses=(0.4, 0.6), boundary=-0.1)


def _cell(r, identity, candidate):
    return next(c for c in r["cells"] if c["identity"] == identity and c["candidate"] == candidate)


def _bind(directory, files, step, **extra):
    """A v4 manifest in ``directory`` binding ``files`` (absolute keys) + manifest.sha256."""
    directory = Path(directory)
    common.write_json(directory / "manifest.json", dict(schema=S.MANIFEST_SCHEMA_V4, step=step, files={
        str(Path(f).resolve()): common.sha256_file(f) for f in files}, **extra))
    (directory / "manifest.sha256").write_text(f"{common.sha256_file(directory / 'manifest.json')}  manifest.json\n")


def _step_b_kw(tmp, cards):
    """score_all keyword paths of the step-B declarations TB.score wrote (cards/step-B, as in production)."""
    sb = cards / "step-B"
    return dict(frozen_candidates=sb / "candidates.json", anchors_path=sb / "anchors.json",
                anchor_runs=tmp / "anchor-runs", carried_path=sb / "carried.json")


def _rescore(runs, cards, **kw):
    c, m = S.load_cards(cards)
    return S.score_all(runs, c, m, None, score_table=TB.fake_score_table, default_recipe="unified_v20", **kw)


# ================================================================ gap 1: the declared, verified checkout
def _git_repo(tmp_path):
    root = tmp_path / "repo"
    (root / "particlegan").mkdir(parents=True)
    (root / "particlegan" / "__init__.py").write_text("X = 1\n")

    def git(*args):
        return subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                              check=True, capture_output=True, text=True).stdout
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "init")
    return root, git("rev-parse", "HEAD").strip()


def test_verify_checkout_refuses_wrong_commit_dirty_tree_and_digest(tmp_path):
    root, head = _git_repo(tmp_path)
    report = common.verify_checkout(root, head)
    assert report["clean"] and report["commit"] == head and len(report["source_sha256"]) == 64
    assert common.verify_checkout(root, head, report["source_sha256"])["commit"] == head
    with pytest.raises(common.CheckoutError, match="HEAD"):
        common.verify_checkout(root, "0" * 40)
    with pytest.raises(common.CheckoutError, match="source digest"):
        common.verify_checkout(root, head, "0" * 64)
    (root / "particlegan" / "extra.py").write_text("")                 # untracked file
    with pytest.raises(common.CheckoutError, match="not clean"):
        common.verify_checkout(root, head)
    (root / "particlegan" / "extra.py").unlink()
    (root / "particlegan" / "__init__.py").write_text("X = 2\n")       # tracked edit
    with pytest.raises(common.CheckoutError, match="not clean"):
        common.verify_checkout(root, head)
    with pytest.raises(common.CheckoutError, match="not a ParticleGAN checkout"):
        common.verify_checkout(tmp_path, head)


def test_declared_checkout_is_verified_once_and_cannot_be_swapped(tmp_path):
    import particlegan
    report = common.verified()
    assert report["commit"] == common.MASTER_COMMIT_FULL and report["clean"] is True
    assert Path(particlegan.__file__).resolve().is_relative_to(common.MASTER)
    assert report["source_sha256"] == common.MASTER_SOURCE_SHA256 == common.source_sha256(common.MASTER)
    with pytest.raises(common.CheckoutError, match="cannot be replaced"):
        common.configure(tmp_path, "1" * 40, "2" * 64)
    with pytest.raises(common.CheckoutError, match="outside the declared checkout"):
        common.check_import_root(tmp_path)
    import importlib
    assert importlib.import_module("lib.common") is common          # one checkout state per process


def test_policy_shape_is_checked(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"schema": "competent-baseline-policy-v3"}))
    with pytest.raises(common.CheckoutError, match="schema"):
        common.load_policy(p)
    with pytest.raises(common.CheckoutError, match="40-hex"):
        common.declared_checkout({"checkouts": {"candidate": {"worktree": "/x", "commit": "abc",
                                                              "source_sha256": "0" * 64}}})


def _bound_policy(tmp_path, edit_policy=None, edit_build=None, bind=True):
    """(policy path, step-B dir): a policy declaring the fixture checkout and a step-B manifest binding it, as
    make_declarations writes them; ``edit_*`` forge one part, ``bind`` False writes no manifest."""
    cand = dict(worktree=str(common.MASTER), commit=common.MASTER_COMMIT_FULL,
                source_sha256=common.MASTER_SOURCE_SHA256)
    pol = {"schema": common.POLICY_SCHEMA, "checkouts": {"candidate": dict(cand)}}
    if edit_policy:
        edit_policy(pol["checkouts"]["candidate"])
    path, sb = tmp_path / "policy.json", tmp_path / "step-B"
    common.write_json(path, pol)
    build = dict(pol["checkouts"]["candidate"])
    if edit_build:
        edit_build(build)
    sb.mkdir()
    if bind:
        _bind(sb, [path], "B", build=build)
    return path, sb


def _fresh(code, *args, env=None):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **(env or {}))
    return subprocess.run([sys.executable, "-B", "-c", code, str(V4 / "lib"), *map(str, args)], env=env,
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("case,needle", [
    ("bound", "VERIFIED"),
    ("commit", "HEAD"),
    ("source", "source digest"),
    ("policy edited after binding", "is not the entry of the step-B manifest"),
    ("build differs", "!= step-B manifest build"),
    ("no manifest", "no root of trust"),
    ("no policy", "no declared execution checkout"),
])
def test_fresh_process_uses_only_a_bound_policy(tmp_path, case, needle):
    """Review fix (root of trust): a fresh process declares a checkout only from a policy the bound step-B manifest
    records (files entry) with build == checkouts.candidate, then verifies it on the first ensure_master_on_path."""
    edits = {"commit": dict(edit_policy=lambda c: c.update(commit="1" * 40)),
             "source": dict(edit_policy=lambda c: c.update(source_sha256="2" * 64)),
             "build differs": dict(edit_build=lambda b: b.update(commit="1" * 40)),
             "no manifest": dict(bind=False)}
    path, sb = _bound_policy(tmp_path, **edits.get(case, {}))
    if case == "policy edited after binding":
        pol = json.loads(path.read_text())
        pol["note"] = "edited"
        common.write_json(path, pol)
    if case == "no policy":
        path.unlink()
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import common\n"
            "common.configure_from_policy(sys.argv[2], sys.argv[3])\n"
            "try:\n    common.ensure_master_on_path(); print('VERIFIED')\n"
            "except common.CheckoutError as e:\n    print('REFUSED', e)\n")
    out = _fresh(code, path, sb)
    assert needle in out.stdout and out.stdout.startswith("VERIFIED" if case == "bound" else "REFUSED"), \
        out.stdout + out.stderr


def test_policy_environment_override_is_gone(tmp_path):
    """Review fix: COMPETENT_BASELINE_V4_POLICY (the old override) is ignored even when it names a bound fixture
    policy; only O/policy/policy-calibrated-v4.json (bound by declarations/step-B) declares the checkout."""
    path, sb = _bound_policy(tmp_path)
    assert "os.environ" not in (V4 / "lib" / "common.py").read_text()
    out = _fresh("import sys; sys.path.insert(0, sys.argv[1]); import common; print('MASTER', common.MASTER)",
                 env={"COMPETENT_BASELINE_V4_POLICY": str(path)})
    assert out.stdout.startswith("MASTER") and str(common.MASTER) not in out.stdout, out.stdout + out.stderr
    with pytest.raises(common.CheckoutError, match="cannot be replaced"):     # this process is verified already
        common.configure_from_policy(path, sb)


def test_no_hard_coded_execution_checkout_in_v4_code():
    """Gap 1: lib/, run/, selection/, admission/ and controls/ name no worktree; only the policy declares it
    (make_declarations names the read-only carried-source worktree for the v3 census check only)."""
    for sub in ("lib", "run", "selection", "admission", "controls"):
        for path in (V4 / sub).glob("*.py"):
            text = path.read_text()
            assert "wt-master-0181" not in text and "wt-placement" not in text, path


# ================================================================ gap 2: card bytes against the frozen manifest
def test_gap2_a_card_changed_after_binding_is_invalid(world):
    tmp, runs, cards = world
    r = TB.score(tmp, runs, cards)
    assert r["manifest"]["status"] == "BOUND" and r["selection"]["status"] == "SELECTED"
    p = cards / f"{R8A}.json"
    p.write_text(p.read_text() + " ")                                   # one byte, not re-bound
    c, m = S.load_cards(cards)
    assert c[R8A]["bound"] is False and "manifest entry" in c[R8A]["bound_reason"] and c[G1D]["bound"] is True
    r2 = S.score_all(runs, c, m, None, score_table=TB.fake_score_table, default_recipe="unified_v20",
                     **_step_b_kw(tmp, cards))
    a = _cell(r2, R8A, "candA")
    assert a["status"] == "INVALID" and "gap 2" in a["reason"] and "verdict" not in a
    assert r2["selection"]["status"] == "INVALID"
    (cards / "manifest.sha256").write_text("0" * 64 + "  manifest.json\n")
    c, m = S.load_cards(cards)
    assert m["status"] == "INVALID" and not any(v["bound"] for v in c.values())


def test_gap2_runners_refuse_an_unbound_card(tmp_path):
    card = tmp_path / f"{PX}.json"
    common.write_json(card, {"id": PX})
    with pytest.raises(common.ManifestError):
        run_proxy.load_card(card, manifest_dir=tmp_path)
    with pytest.raises(common.ManifestError):
        common.require_bound_file(card, tmp_path, S.MANIFEST_SCHEMA_V4)
    _bind(tmp_path, [card], "C")
    assert common.require_bound_file(card, tmp_path, S.MANIFEST_SCHEMA_V4)[0] == common.sha256_file(card)
    card.write_text(card.read_text() + " ")
    with pytest.raises(common.ManifestError, match="not the manifest entry"):
        common.require_bound_file(card, tmp_path, S.MANIFEST_SCHEMA_V4)


# ================================================================ gap 3: receipt case/seed/budget/steps vs the card
@pytest.mark.parametrize("edit,needle", [
    (lambda r: r.update(seed=1), "receipt seed 1"),
    (lambda r: r["case"].update(id="api-other"), "receipt case 'api-other'"),
    (lambda r: r["protocol"].update(default_updates=600, updates=600,                # self-consistent, not the card
                                    metric_evaluation_steps=[0] + [25 * i for i in range(1, 25)]),
     "receipt default_updates 600"),
    (lambda r: r["protocol"].update(metric_evaluation_steps=[0, 10] + [50 * i for i in range(2, 25)]),
     "receipt metric steps"),
])
def test_gap3_receipt_must_run_the_card_contract(world, edit, needle):
    tmp, runs, cards = world
    TB.rewrite_receipt(runs / R8A / "candA", edit)
    a = _cell(TB.score(tmp, runs, cards), R8A, "candA")
    assert a["status"] == "INVALID" and "receipt contract (gap 3)" in a["reason"] and needle in a["reason"], a


def test_gap3_cell_seed_must_be_zero(world):
    tmp, runs, cards = world
    d = runs / R8A / "candA"
    cell = json.loads((d / "cell.json").read_text())
    common.write_json(d / "cell.json", dict(cell, seed=7))
    a = _cell(TB.score(tmp, runs, cards), R8A, "candA")
    assert a["status"] == "INVALID" and "cell seed 7" in a["reason"]


# ================================================================ gap 4: digests required, a mismatch is INVALID
def test_gap4_missing_or_mismatched_digests_are_invalid(world):
    tmp, runs, cards = world
    d = runs / R8A / "candA"
    cell = json.loads((d / "cell.json").read_text())
    cell["tap"].pop("exact_tables_npz_sha256")
    common.write_json(d / "cell.json", cell)
    d2 = runs / R8A / "candD"
    (d2 / "host" / "goal.gif").write_bytes(b"gif")
    TB.rewrite_receipt(d2, lambda r: r.update(artifacts={"goal.gif": {"sha256": "0" * 64}}))
    pre = runs / R8H / "candA" / "cell.json"
    common.write_json(pre, {k: v for k, v in json.loads(pre.read_text()).items() if k != "hold_prerequisite"})
    r = TB.score(tmp, runs, cards)
    a, b, h = _cell(r, R8A, "candA"), _cell(r, R8A, "candD"), _cell(r, R8H, "candA")
    assert a["status"] == "INVALID" and "digests (gap 4)" in a["reason"] and "exact-tables.npz" in a["reason"]
    assert b["status"] == "INVALID" and "receipt artifact goal.gif: sha mismatch" in b["reason"]
    assert h["status"] == "INVALID" and "hold-prerequisite.json" in h["reason"] and h["original_status"] == "PREREQ_FAIL"
    assert all("verdict" not in c for c in (a, b, h))


def test_provenance_source_label_runner_sha_and_proxy_host_class(monkeypatch):
    card = TB.atoms_card(R8A)
    cell = dict(master_commit=common.MASTER_COMMIT, runner=dict(source_sha256=TB.RUNNER))
    S.provenance(R8A, card, cell, carried=False)
    with pytest.raises(S._Reject, match="runner sha"):
        S.provenance(R8A, card, dict(cell, runner=dict(source_sha256="e" * 64)), carried=False)
    monkeypatch.setattr(common, "MASTER_COMMIT", "5e53bb235")           # a candidate checkout label
    with pytest.raises(S._Reject, match="declared v4 checkout"):
        S.provenance(R8A, card, dict(cell, master_commit="03ab6ad13"), carried=False)
    S.provenance(R8A, card, dict(cell, master_commit="03ab6ad13"), carried=True)
    with pytest.raises(S._Reject, match="carried v3 cell"):
        S.provenance(R8A, card, dict(cell, master_commit="5e53bb235"), carried=True)
    new = dict(cell, master_commit="5e53bb235")
    pcard = dict(TB.atoms_card(PX), host=dict(case=dict(id=TB.CASE, default_steps=1200), runner_sha256=TB.RUNNER))
    with pytest.raises(S._Reject, match="host_class"):
        S.provenance(PX, pcard, dict(new, host_class="test_v4.SynProxy"), carried=False)
    S.provenance(PX, pcard, dict(new, host_class="proxy_host.ProxyFixture"), carried=False)
    with pytest.raises(S._Reject, match="runner sha"):                 # H1: the v4 step-C bound_code sha
        S.provenance(H1, {}, new, carried=False, bound_code={})
    S.provenance(H1, {}, new, carried=False, bound_code={"v4/run/run_h1.py": TB.RUNNER})


# ================================================================ gap 5: H1 lock only after a verified SELECTED record
@pytest.fixture()
def selected(world):
    import test_h1_host as TH
    tmp, runs, cards = world
    common.write_json(cards / f"{H1}.json", TH._synthetic_card())       # synthetic thresholds, never derived
    r = TB.score(tmp, runs, cards)
    assert r["selection"]["status"] == "SELECTED" and r["selection"]["selected"] == "candA"
    return tmp, runs, cards, tmp / "selection" / "records.json", r


def test_gap5_verify_selection_accepts_the_verified_record(selected):
    tmp, runs, cards, rp, r = selected
    v = run_h1.verify_selection("candA", rp, cards)
    assert v == dict(records_sha256=common.sha256_file(rp), selection_json_sha256=r["selection_digest"],
                     manifest_sha256=r["manifest"]["sha256"], selected="candA")
    assert r["selection_digest"] == S.selection_digest(r["selection"])
    assert run_h1.verify_selection("candA", rp, cards, rescore=lambda: r)["selected"] == "candA"
    with pytest.raises(run_h1.SelectionRefused, match="SELECTED candidate"):
        run_h1.verify_selection("candD", rp, cards)
    with pytest.raises(run_h1.SelectionRefused, match="fresh re-score"):
        run_h1.verify_selection("candA", rp, cards, rescore=lambda: dict(r, selection_digest="0" * 64))


@pytest.mark.parametrize("edit,needle", [
    (lambda x: x.update(schema="competent_baseline_v3_records"), "schema"),
    (lambda x: x["manifest"].update(sha256="0" * 64), "not the current step-C manifest"),
    (lambda x: x["anchors"].update(status="INVALID"), "anchors status"),
    (lambda x: x["carried"].update(status="PARTIAL_INVALID"), "carried status"),
    (lambda x: x.update(master_commit="5e53bb235"), "not the declared checkout"),
    (lambda x: x["selection"].update(headline="edited"), "selection_digest does not match"),
    (lambda x: x["candidates"]["candA"].update(competent=False), "different selection"),
])
def test_gap5_verify_selection_refusals(selected, edit, needle):
    tmp, runs, cards, rp, r = selected
    rec = json.loads(rp.read_text())
    edit(rec)
    bad = rp.with_name("tampered.json")
    common.write_json(bad, rec)
    with pytest.raises(run_h1.SelectionRefused, match=needle):
        run_h1.verify_selection("candA", bad, cards)


def test_gap5_run_refuses_before_the_lock_and_the_lock_records_the_digest(selected, tmp_path, monkeypatch):
    tmp, runs, cards, rp, r = selected
    h1card = cards / f"{H1}.json"
    monkeypatch.setattr(run_h1, "_resolve_recipe", lambda name, js: (name, None, None))   # synthetic names
    lock, log = tmp_path / "lockdir", tmp_path / "h1.log"
    kw = dict(lock_dir=lock, log_path=log, records_path=rp, manifest_dir=cards, v3_lock=None)
    with pytest.raises(run_h1.SelectionRefused):
        run_h1.run(h1card, tmp_path / "n1", recipe_name="candD", **kw)
    with pytest.raises(ValueError, match="JSON recipe"):
        run_h1.run(h1card, tmp_path / "n2", recipe_json=tmp_path / "r.json", **kw)
    with pytest.raises(ValueError, match="not bound"):
        run_h1.run(h1card, tmp_path / "n3", recipe_name="candA", **dict(kw, manifest_dir=tmp_path))
    v3lock = tmp_path / "v3" / run_h1.LOCK_NAME
    common.write_json(v3lock, {"status": "COMPLETE"})
    with pytest.raises(run_h1.LockRefused, match="v3 H1 lock"):
        run_h1.run(h1card, tmp_path / "n4", recipe_name="candA", **dict(kw, v3_lock=v3lock))
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        run_h1.run(h1card, existing, recipe_name="candA", **kw)
    assert not lock.exists() and not log.exists()
    seen = {}

    def no_lock(lock_dir, decision, inputs, out):                      # stop at the lock: nothing trains
        seen.update(inputs)
        raise RuntimeError("stopped at the lock")
    monkeypatch.setattr(run_h1, "acquire_lock", no_lock)
    with pytest.raises(RuntimeError, match="stopped at the lock"):
        run_h1.run(h1card, tmp_path / "fresh", recipe_name="candA", **kw)
    assert seen["selection"]["selection_json_sha256"] == r["selection_digest"]
    assert seen["card_manifest_sha256"] == r["manifest"]["sha256"] and seen["seed"] == 0
    assert seen["card_bound_sha256"] == common.sha256_file(h1card) and seen["master_commit"] == common.MASTER_COMMIT
    assert not (tmp_path / "fresh").exists()


def test_gap5_h1_cell_needs_the_recorded_selection_digest(world):
    tmp, runs, cards = world
    common.write_json(cards / f"{H1}.json", TB.atoms_card(H1))
    TB.make_h1_layout_cell(runs / H1 / "candA", np.random.default_rng(1))
    h = _cell(TB.score(tmp, runs, cards), H1, "candA")
    assert h["status"] == "INELIGIBLE" and "matching selection" in h["reason"]
    TB.bind_h1_selection(tmp, runs, cards, "candA")
    assert _cell(TB.score(tmp, runs, cards), H1, "candA")["status"] == "COMPLETE"
    d = runs / H1 / "candA" / "cell.json"
    cell = json.loads(d.read_text())
    cell["inputs"]["selection"]["selection_json_sha256"] = "0" * 64
    common.write_json(d, cell)
    assert _cell(TB.score(tmp, runs, cards), H1, "candA")["status"] == "INELIGIBLE"


def test_lock_and_records_locations_are_fixed():
    import inspect
    assert run_h1.LOCK_DIR == common.V4 / "confirmation" and run_h1.LOCK_SCHEMA == "v4-h1-run-lock-v1"
    assert run_h1.V3_LOCK == common.V3_ARCHIVE / "confirmation" / run_h1.LOCK_NAME
    assert run_h1.RECORDS == common.V4 / "selection" / "records.json"
    src = inspect.getsource(run_h1.main)
    assert "--lock" not in src and "--records" not in src and "--manifest" not in src


# ================================================================ gap 6: NO_CELL exits nonzero, fresh attempt dirs
def test_gap6_no_cell_attempts_move_aside_and_retry_fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(RS, "LOGD", tmp_path / "logs")
    monkeypatch.setattr(RS, "LOGQ", tmp_path / "queue.log")
    out, failed, ledger = tmp_path / "runs" / R8A / "x", tmp_path / "failed", tmp_path / "attempts.jsonl"
    calls = []

    def crash(cmd, **kw):
        calls.append(cmd)
        assert not out.exists()                                          # every attempt starts fresh
        out.mkdir(parents=True)
        (out / "partial.npz").write_bytes(b"x")
        return subprocess.CompletedProcess(cmd, 1)

    def ok(cmd, **kw):
        assert not out.exists() or not any(out.iterdir())
        common.write_json(out / "cell.json", {"status": "COMPLETE"})
        return subprocess.CompletedProcess(cmd, 0)
    kw = dict(failed_root=failed, attempts_log=ledger)
    r1 = RS.run_job("cell", R8A, "x", out, runner=crash, **kw)
    r2 = RS.run_job("cell", R8A, "x", out, runner=crash, **kw)
    assert r1[2] == "NO_CELL (rc=1)" and r1[4].endswith("attempt-1") and r2[4].endswith("attempt-2")
    assert (failed / R8A / "x" / "attempt-2" / "partial.npz").exists() and not out.exists()
    out.mkdir(parents=True)
    (out / "leftover.txt").write_text("crashed")                         # a leftover without cell.json
    r3 = RS.run_job("cell", R8A, "x", out, runner=ok, **kw)
    assert r3[2] == "COMPLETE (rc=0)" and (failed / R8A / "x" / "attempt-3" / "leftover.txt").exists()
    r4 = RS.run_job("cell", R8A, "x", out, runner=crash, **kw)
    assert r4[2] == "SKIPPED_EXISTING" and len(calls) == 2                # never re-run
    events = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert [e.get("status") or e["event"] for e in events] == ["NO_CELL", "NO_CELL", "moved_leftover", "COMPLETE"]


def test_gap6_main_exits_nonzero_on_no_cell(tmp_path, monkeypatch):
    monkeypatch.setattr(RS, "LOGQ", tmp_path / "queue.log")
    monkeypatch.setattr(RS, "preflight", lambda phase: (["a", "b"], set(), [(R8A, "minimal")], "0" * 64))
    monkeypatch.setattr(RS, "run_job", lambda k, i, r, o: (i, r, "NO_CELL (rc=1)" if (i, r) == (PX, "b") else
                                                            "COMPLETE (rc=0)", 0.0, str(o)))
    assert RS.main(["--workers", "2"]) == RS.EXIT_NO_CELL == 2
    done = json.loads((tmp_path / "queue.log").read_text().splitlines()[-1])
    assert done["event"] == "queue_done" and done["no_cell"] == [f"{PX}/b"]
    monkeypatch.setattr(RS, "run_job", lambda k, i, r, o: (i, r, "COMPLETE (rc=0)", 0.0, str(o)))
    assert RS.main([]) == 0
    with pytest.raises(SystemExit):
        RS.main(["--workers", "5"])


def test_plan_runs_anchors_first_and_never_executes_carried_cells():
    carried = {(i, "c1") for i in RS.NEW_IDENTITIES}
    jobs = RS.plan(["c1", "new"], carried, [(R8A, "t4_nash_v3"), (G1D, "minimal")])
    assert [j[0] for j in jobs[:2]] == ["anchor", "anchor"] and jobs[0][3] == RS.ANCHOR_RUNS / R8A / "t4_nash_v3"
    pairs = [(i, r) for _, i, r, _ in jobs[2:]]
    assert (PX, "c1") in pairs and (PX, "new") in pairs and not carried & set(pairs)
    assert {(i, "new") for i in RS.NEW_IDENTITIES} <= set(pairs)
    assert RS.plan(["c1"], carried, [(R8A, "t4_nash_v3")], phase="anchors") == jobs[:1]


# ================================================================ carried cells and anchors on the real v3 cells
@pytest.fixture(scope="module")
def v3_decl(tmp_path_factory):
    """v4 declarations built from the v3 archive (read only): byte copies of the three non-H1 v3 cards bound by a
    step-C manifest; carried.json and anchors.json bound by a step-B manifest."""
    tmp = tmp_path_factory.mktemp("v3decl")
    decl, sb = tmp / "decl", tmp / "decl" / "step-B"
    sb.mkdir(parents=True)
    cards = MD.v3_cards()
    for i in (R8A, R8H, G1D):
        (decl / f"{i}.json").write_bytes(cards[i])
    _bind(decl, [decl / f"{i}.json" for i in (R8A, R8H, G1D)], "C", bound_code={})
    common.write_json(sb / "carried.json", MD.carried())
    common.write_json(sb / "anchors.json", MD.anchors())
    _bind(sb, [sb / "carried.json", sb / "anchors.json"], "B")
    return decl, sb, S.load_cards(decl)[0]


def test_v3_card_copies_are_the_pinned_manifest_cards(v3_decl):
    decl, sb, cards = v3_decl
    assert all(cards[i]["bound"] for i in (R8A, R8H, G1D))
    for i in (R8A, R8H, G1D):
        assert cards[i]["sha256"] == common.sha256_file(common.V3_ARCHIVE / "declarations" / f"{i}.json")


def test_carried_cells_rescore_equal_to_their_v3_records(v3_decl, tmp_path):
    decl, sb, cards = v3_decl
    keys = {(R8A, "unified_v20"), (G1D, "unified_v20"), (R8H, "unified_v20"), (R8A, "atlas")}
    recs, summary = S.score_carried(cards, S._default_score_table(), sb / "carried.json", only=keys)
    by = {(c["identity"], c["candidate"]): c for c in recs}
    assert summary["status"] == "VALID" and set(by) == keys, summary
    assert by[R8A, "unified_v20"]["verdict"] == "FAIL" and by[G1D, "unified_v20"]["verdict"] == "PASS"
    assert by[R8H, "unified_v20"]["status"] == "PREREQ_FAIL" and by[R8A, "atlas"]["status"] == "BLOCKED"
    assert all(c["carried"] is True and c["source_label"] == "03ab6ad13" for c in recs)
    doc = json.loads((sb / "carried.json").read_text())                  # a carried entry with a wrong cell sha
    entry = next(e for e in doc["cells"] if (e["identity"], e["candidate"]) == (R8A, "unified_v20"))
    entry["cell_json_sha256"] = "0" * 64
    common.write_json(tmp_path / "carried.json", doc)
    _bind(tmp_path, [tmp_path / "carried.json"], "B")
    recs, summary = S.score_carried(cards, S._default_score_table(), tmp_path / "carried.json",
                                    only={(R8A, "unified_v20")})
    assert summary["status"] == "PARTIAL_INVALID" and recs[0]["status"] == "INVALID"
    assert "carried binding" in recs[0]["reason"]
    (tmp_path / "carried.json").write_text((tmp_path / "carried.json").read_text() + " ")   # unbound bytes
    assert S.score_carried(cards, S._default_score_table(), tmp_path / "carried.json")[1]["status"] == "INVALID"


def test_anchor_fingerprints_reproduce_and_mismatch_is_invalid(v3_decl, tmp_path, monkeypatch):
    decl, sb, cards = v3_decl
    res = S.verify_anchors(sb / "anchors.json", anchor_runs=common.V3_ARCHIVE / "runs")
    assert res["status"] == "VALID" and len(res["anchors"]) == 6, res["reason"]
    assert {(a["identity"], a["candidate"]) for a in res["anchors"]} == {
        (i, r) for i in (R8A, G1D) for r in ("t4_nash_v3", "minimal", "unified_v20")}
    doc = json.loads((sb / "anchors.json").read_text())
    one = doc["anchors"][0]
    step = sorted(one["fingerprint"]["checks"], key=int)[-1]
    one["fingerprint"]["checks"][step] = "0" * 64
    common.write_json(tmp_path / "anchors.json", dict(doc, anchors=[one], count=1))
    _bind(tmp_path, [tmp_path / "anchors.json"], "B")
    bad = S.verify_anchors(tmp_path / "anchors.json", anchor_runs=common.V3_ARCHIVE / "runs")
    assert bad["status"] == "INVALID" and "per-check sha256 differ" in bad["reason"]
    common.write_json(tmp_path / "anchors.json", dict(doc, anchors=[], count=0))
    _bind(tmp_path, [tmp_path / "anchors.json"], "B")
    assert S.verify_anchors(tmp_path / "anchors.json")["reason"] == "no anchors declared"
    monkeypatch.setattr(common, "MASTER_COMMIT", "5e53bb235")           # v3 cells did not run on the candidate
    res = S.verify_anchors(sb / "anchors.json", anchor_runs=common.V3_ARCHIVE / "runs")
    assert res["status"] == "INVALID" and "not the declared checkout" in res["reason"]


def test_score_all_refuses_to_select_without_valid_anchors(world):
    tmp, runs, cards = world
    TB.score(tmp, runs, cards)
    kw = dict(_step_b_kw(tmp, cards), anchors_path=cards / "step-B" / "missing.json", anchor_runs=tmp)
    r = _rescore(runs, cards, **kw)
    assert r["anchors"]["status"] == "INVALID" and r["selection"]["status"] == "INVALID"
    assert not [c for c in r["cells"] if c.get("verdict")]                # nothing scored past an INVALID anchor


def test_score_all_partial_invalid_carried_makes_the_selection_invalid(world):
    """Review fix (finding 1): one carried entry with a wrong cell sha -> carried PARTIAL_INVALID -> selection INVALID
    (the review probe got SELECTED candA, and a board with a winner)."""
    tmp, runs, cards = world
    assert TB.score(tmp, runs, cards)["selection"]["status"] == "SELECTED"
    sb, cdir = cards / "step-B", tmp / "v3-archive" / "candZ"
    shutil.copytree(runs / R8A / "candD", cdir)
    doc = json.loads((sb / "carried.json").read_text())
    doc["cells"] = [dict(identity=R8A, candidate="candZ", dir=str(cdir), cell_json_sha256="0" * 64,
                         record_json_sha256="0" * 64)]
    common.write_json(sb / "carried.json", doc)
    TB.step_b_decls(tmp, sb)                                             # re-bind step B ...
    TB.bind_cards(cards, sb)                                             # ... and step C (the chain holds)
    r = _rescore(runs, cards, **_step_b_kw(tmp, cards))
    assert r["freeze_chain"]["status"] == "VALID" and r["carried"]["status"] == "PARTIAL_INVALID"
    assert r["selection"]["status"] == "INVALID" and "carried cells PARTIAL_INVALID" in r["selection"]["headline"]
    assert r["selection"]["selected"] is None


def _chain_layout(tmp_path):
    """decl/ (step C) + decl/step-B (step B) bound as make_declarations and run_admission write them, with one step-B
    file and one bound code file. Returns (decl, step-B dir, step-B file, code file)."""
    decl, sb = tmp_path / "decl", tmp_path / "decl" / "step-B"
    sb.mkdir(parents=True)
    f, code = sb / "candidates.json", tmp_path / "code.py"
    common.write_json(f, {"x": 1})
    code.write_text("X = 1\n")
    _bind(sb, [f], "B")
    _bind(decl, [], "C", step_b_manifest_sha256=common.sha256_file(sb / "manifest.json"),
          bound_code={str(code.resolve()): common.sha256_file(code)})
    return decl, sb, f, code


def test_freeze_chain_binds_step_b_and_the_bound_code(tmp_path):
    """Review fix (finding 3): step C must record the bound step-B manifest; step-B files and bound code re-hash."""
    decl, sb, f, code = _chain_layout(tmp_path)
    c, c_sha, b_sha = common.freeze_chain(decl)
    assert c_sha == common.sha256_file(decl / "manifest.json") and b_sha == c["step_b_manifest_sha256"]
    code.write_text("X = 2\n")                                          # harness code changed after the freeze
    with pytest.raises(common.ManifestError, match="bound code"):
        common.freeze_chain(decl)
    decl, sb, f, code = _chain_layout(tmp_path / "2")
    common.write_json(f, {"x": 2})                                       # a step-B file rewritten, nothing rebound
    with pytest.raises(common.ManifestError, match="step-B file"):
        common.freeze_chain(decl)
    _bind(sb, [f], "B")                                                  # ... and step B rebound with its sidecar
    with pytest.raises(common.ManifestError, match="step-C records step-B manifest"):
        common.freeze_chain(decl)


def test_rebinding_step_b_after_the_freeze_breaks_every_consumer(selected, monkeypatch):
    """Review fix (finding 3): rewriting candidates.json + the step-B manifest + its sidecar (not step C) makes the
    selection INVALID, and the H1 gate and the selection queue refuse."""
    tmp, runs, cards, rp, r = selected
    sb = cards / "step-B"
    TB.freeze(tmp, runs, names=["candA"], sub=sb)
    TB.step_b_decls(tmp, sb)
    r2 = _rescore(runs, cards, **_step_b_kw(tmp, cards))
    assert r2["freeze_chain"]["status"] == "INVALID" and r2["selection"]["status"] == "INVALID"
    assert "freeze chain broken" in r2["selection"]["headline"]
    with pytest.raises(run_h1.SelectionRefused, match="freeze chain"):
        run_h1.verify_selection("candA", rp, cards)
    monkeypatch.setattr(RS, "DECL", cards)
    with pytest.raises(SystemExit, match="freeze chain"):
        RS.preflight("all")


# ================================================================ proxy identity (synthetic laws only)
def test_proxy_host_is_the_h1_card_host_and_the_law_is_independent():
    arch, shape = MD.h1_host_shape()                                    # reads only the H1 card's host block
    case = proxy_host.proxy_case()
    assert arch == proxy_host.HOST and {k: case[k] for k in MD.H1_SHAPE_KEYS} == shape
    src = Path(proxy_law.__file__).read_text() + Path(proxy_host.__file__).read_text()
    assert "import line3_law" not in src and "line3_law." not in src
    assert proxy_law.DECLARED.to_dict()["kind"] == "line1d_proxy_gauss2" and case["id"] == PX
    assert [g["metric"] for g in MD.proxy_gates()] == list(proxy_law.GATE_METRICS)


def test_synthetic_witness_passes_and_every_defect_moves_its_gate():
    W = proxy_law.build(proxy_law.WITNESS, SYN)
    m = proxy_law.exact_metrics(W, law=SYN)
    assert m["valid"] and m["cell_tv"] == 0 and m["outside_mass"] == 0 and m["cell_counts"] == list(SYN.alloc)
    for gate, names in proxy_law.CATCH.items():
        for name in names:
            d = proxy_law.exact_metrics(proxy_law.build(proxy_law.DEFECTS[name], SYN), law=SYN)
            assert d[gate[:-2]] > m[gate[:-2]], (name, gate)
    perm = np.random.default_rng(3).permutation(len(W))
    mp = proxy_law.exact_metrics(W[perm], law=SYN)
    assert all(mp[g] == m[g] for g in proxy_law.GATE_METRICS)
    bad = W.copy()
    bad[0, 0] = np.nan
    assert proxy_law.exact_metrics(bad, law=SYN)["valid"] is False
    o = proxy_law.oracle_metrics(SYN)
    assert o["source"] == "oracle_closed_form" and o["outside_mass"] < 1e-3 and o["cell_tv"] < 1 / 256
    with pytest.raises(ValueError):
        proxy_law.ProxyLaw(means=(-1.0, 2.0), sds=(0.2, 0.5), masses=(0.4, 0.6), boundary=1.0)   # inside a core


def test_proxy_score_table_guard(monkeypatch):
    monkeypatch.setattr(proxy_law, "DECLARED", SYN)                     # synthetic law behind the real guard
    T = np.ascontiguousarray(proxy_law.build(proxy_law.WITNESS, SYN).astype(np.float32))
    sha = common.table_sha256(T)
    m = proxy_law.score_table(PX, T, sha)
    assert m["valid"] and m["identity"] == PX and m["evaluator"] == proxy_law.EVALUATOR_VERSION
    with pytest.raises(ValueError, match="sha256 mismatch"):
        proxy_law.score_table(PX, T, "0" * 64)
    with pytest.raises(ValueError, match="dict"):
        proxy_law.score_table(PX, proxy_law.oracle_metrics(SYN), sha)
    with pytest.raises(ValueError, match="not the proxy identity"):
        proxy_law.score_table(R8A, T, sha)
    with pytest.raises(ValueError, match="shape"):
        proxy_law.score_table(PX, T[:128], common.table_sha256(T[:128]))
    T64 = T.astype(np.float64) + 1e-12
    with pytest.raises(ValueError, match="float32"):
        proxy_law.score_table(PX, T64, common.table_sha256(T64))
    assert S.dispatch_score_table(PX, T, sha)["identity"] == PX


@pytest.fixture()
def syn_admission(monkeypatch):
    """The step-B proxy card admitted on SYN (thresholds from the SYN witness + defects via gap_v3), attainability
    not run. Returns (card, derivation, admission, refs)."""
    card = MD.proxy_card({"commit": common.MASTER_COMMIT_FULL})
    assert card["thresholds"] is None and gap_v3.card_state(card)[0] == "NOT_FROZEN"
    monkeypatch.setattr(proxy_law, "DECLARED", SYN)
    der, adm, refs, metrics, fitted = RA.admit(card, SYN, proxy_law.score_table, attainability=False)
    return card, der, adm, refs


def test_synthetic_admission_dry_run_derives_controls_and_freezes(syn_admission):
    card, der, adm, refs = syn_admission
    assert der["admitted"] is True, der["admission"]
    ctrl = adm["semantic_controls"]
    assert ctrl["all_pass"] and ctrl["damage"]["flipping_k"] >= 1, ctrl
    assert adm["admitted"] is False and "attainability control not run" in adm["failures"]
    frozen = RA.freeze(card, der, adm, "a" * 64, "b" * 64)
    assert gap_v3.card_state(frozen)[0] == "NOT_ADMITTED"                # attainability is gating
    forced = RA.freeze(card, der, dict(adm, admitted=True, failures=[]), "a" * 64, "b" * 64)
    assert gap_v3.card_state(forced)[0] == "ADMITTED" and proxy_host.validate_card(forced) is forced
    for edit in (lambda c: c["evaluator"].update(file_sha256="0" * 64),     # review fix (finding 3b)
                 lambda c: c["host"].update(module_sha256="0" * 64),
                 lambda c: c["host"].update(runner_sha256="0" * 64),
                 lambda c: c["witness_code_sha256"].update({k: "0" * 64 for k in c["witness_code_sha256"]})):
        bad = json.loads(json.dumps(forced))
        edit(bad)
        with pytest.raises(proxy_host.ProxyRefusedError, match="code binding"):
            proxy_host.validate_card(bad)
    taus = {g["metric"]: g["tau"] for g in der["gates"]}
    assert set(taus) == set(proxy_law.GATE_METRICS) and all(t > 0 for t in taus.values())


def test_synthetic_attainability_plumbing(syn_admission):
    card, der, adm, refs = syn_admission
    _, adm2, _, _, fitted = RA.admit(card, SYN, proxy_law.score_table, capacity_steps=30)
    cap = adm2["attainability_control"]
    assert cap["declared_steps"] is False and fitted.shape == (256, 1) and cap["passed"] in (True, False)
    assert bool(adm2["admitted"]) == bool(cap["passed"])


class SynProxy(proxy_host.ProxyFixture):
    """Plumbing-only host on SYN (the scorer refuses its cells: host_class is not proxy_host.ProxyFixture)."""
    law = SYN


def test_proxy_runner_plumbing_on_a_synthetic_law(syn_admission, tmp_path):
    """run_proxy end to end on SYN for a 2-update prefix: bound card, cell layout, provenance fields. The real
    host is never trained here; a SynProxy cell is INVALID for the scorer."""
    card, der, adm, refs = syn_admission
    forced = RA.freeze(card, der, dict(adm, admitted=True, failures=[]), "a" * 64, "b" * 64)
    decl = tmp_path / "decl"
    common.write_json(decl / f"{PX}.json", forced)
    with pytest.raises(proxy_host.ProxyRefusedError):
        proxy_host.build_proxy(proxy_host.proxy_case(SYN), recipe_name="minimal", fixture_class=SynProxy)
    with pytest.raises(common.ManifestError):
        run_proxy.run(decl / f"{PX}.json", tmp_path / "c0", "minimal", steps=2, manifest_dir=decl,
                      fixture_class=SynProxy)
    _bind(decl, [decl / f"{PX}.json"], "C")
    with pytest.raises(ValueError, match="named explicitly"):
        run_proxy.run(decl / f"{PX}.json", tmp_path / "c0", "auto", steps=2, manifest_dir=decl,
                      fixture_class=SynProxy)
    cell = run_proxy.run(decl / f"{PX}.json", tmp_path / "cell", "minimal", steps=2, manifest_dir=decl,
                         fixture_class=SynProxy, log_name="test_v4__proxy_plumbing")
    assert cell["status"] == "INCOMPLETE" and cell["prefix"] is True and cell["seed"] == 0
    assert cell["host_class"] == f"{__name__}.SynProxy" and cell["master_commit"] == common.MASTER_COMMIT
    assert cell["runner"]["source_sha256"] == forced["host"]["runner_sha256"]
    assert cell["manifest_sha256"] == common.sha256_file(decl / "manifest.json")
    assert cell["law_sha256"] == proxy_host.proxy_case(SYN)["law_sha256"] != proxy_host.proxy_case()["law_sha256"]
    with pytest.raises(S._Reject, match="host_class"):
        S.provenance(PX, forced, cell, carried=False)


# ================================================================ rank_v4, declarations, board
def test_rank_v4_competence_needs_all_three_gating_identities():
    P, F = dict(status="COMPLETE", verdict="PASS"), dict(status="COMPLETE", verdict="FAIL")
    assert rank_v4.GATING == (R8A, G1D, PX)
    assert rank_v4.competent({R8A: P, G1D: P, PX: P})[0] is True
    assert rank_v4.competent({R8A: P, G1D: P, PX: F})[0] is False
    assert rank_v4.competent({R8A: P, G1D: P})[0] is None                 # proxy not run: not determined
    assert rank_v4.competent({R8A: P, G1D: P, PX: dict(status="INVALID")})[0] is None
    assert "master 0.18.1 at seed 0" not in rank_v4._relabel("no competent native baseline on master 0.18.1 at seed 0")


def test_declaration_constants_carry_the_owner_labels():
    labels = MD.NEW_LABELS["t4_nash_v3_placement"]
    assert labels["selection_contaminated"] == "ring8 (15 configs), g1d (3 configs)"
    assert labels["optimizer_budget"] == "base + 16 steps/update"
    assert labels["mechanism"] == "placement_target_table (fit mode)"
    assert MD.H1_PASS_WORDING == board_v4.H1_PASS_WORDING == (
        "competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration provisional, "
        "optimizer budget unequal")
    assert MD.ANCHOR_RECIPES == ("t4_nash_v3", "minimal", "unified_v20") and MD.ANCHOR_IDS == (R8A, G1D)


def test_candidates_refuse_a_checkout_without_the_placement_preset():
    """On the fixture checkout (master 0.18.1) the 38 v3 presets verify unchanged against the v3 census, and the
    candidate set is refused because t4_nash_v3_placement is not a preset there."""
    with pytest.raises(SystemExit, match="t4_nash_v3_placement is not a preset"):
        MD.candidates({"commit": common.MASTER_COMMIT_FULL})


def test_board_v4_renders_the_proxy_and_supersedes_the_v3_page(selected):
    tmp, runs, cards, rp, r = selected
    md, js, dest = tmp / "lb.md", tmp / "lb.json", tmp / "superseded"
    md.write_text("v3 page\n")
    js.write_text(json.dumps({"schema": board_v4.V3_SCHEMA}) + "\n")
    v3_bytes = js.read_bytes()
    out = board_v4.write_board(rp, md, js, supersede_dir=dest)
    assert (dest / "leaderboard-v3.md").read_text() == "v3 page\n" and (dest / "leaderboard-v3.json").read_bytes() \
        == v3_bytes and len(out["superseded"]) == 2
    j = json.loads(js.read_text())
    assert j["schema"] == board_v4.SCHEMA and j["selection_digest"] == r["selection_digest"]
    assert {b["candidate"]: b["labels"] for b in j["board"]}["candA"][PX] == "PASS"
    text = md.read_text()
    assert f"{PX} (gating, proxy)" in text and "Selection digest" in text and "Anchors:" in text
    assert board_v4.write_board(rp, md, js, supersede_dir=dest)["superseded"] == []   # a v4 page is not copied
    (dest / "leaderboard-v3.md").write_text("other\n")
    md.write_text("v3 page\n")
    js.write_bytes(v3_bytes)
    with pytest.raises(ValueError, match="different bytes"):
        board_v4.write_board(rp, md, js, supersede_dir=dest)
    with pytest.raises(ValueError):
        board_v4.write_board(rp, None, js)

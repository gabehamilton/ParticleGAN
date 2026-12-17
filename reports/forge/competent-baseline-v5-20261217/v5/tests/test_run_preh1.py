"""run_preh1: refusals before anything is created (including a broken freeze chain), ledger-first, no H1 lock, and a
2-update SYNTHETIC plumbing run whose log lines are marked synthetic and whose cell the scorer marks INVALID. Nothing
runs on the declared law (its only use here is a refused prefix)."""
import json

import pytest

import common
import preh1_host as H
import run_preh1 as R
import synhelp as S


@pytest.fixture(scope="module")
def syn_setup(tmp_path_factory):
    """tmp: fabricated-ADMITTED SYN card bound by a tmp pre-H1 freeze chain, and a bound candidate set."""
    return _setup(tmp_path_factory.mktemp("preh1run"))


def _setup(root, bound=()):
    card, _, _ = S.admitted_syn_card()
    card_path = S.write_json(root / "preh1" / f"{common.ID_PREH1}.json", card)
    S.bind_chain(root / "preh1", card_path, bound)
    cand = S.write_json(root / "stepB" / "candidates.json", dict(candidates=["minimal"]))
    S.bind(root / "stepB", [cand], schema=common.MANIFEST_SCHEMA, step="B")
    return dict(root=root, card=card, card_path=card_path, manifest=root / "preh1", candidates=root / "stepB")


def _canary(tmp_path):
    """A tmp byte copy of lib/h1_host.py bound in the tmp chain's step-B bound_code (edited to break the chain)."""
    canary = tmp_path / "bound-h1_host-copy.py"
    canary.write_bytes((common.V5 / "lib" / "h1_host.py").read_bytes())
    return canary


def _run(setup, out, recipe="minimal", **kw):
    law, _, _ = S.syn()
    kw.setdefault("fixture_class", S.fixture_class(law))
    kw.setdefault("ledger", setup["root"] / "ledger.jsonl")
    kw.setdefault("manifest_dir", setup["manifest"])
    kw.setdefault("candidates_dir", setup["candidates"])
    return R.run(setup["card_path"], out, recipe, log_name="test-syn-run_preh1", **kw)


@pytest.fixture(autouse=True)
def tmp_real_ledger(tmp_path, monkeypatch):
    """The real ledger path is redirected for every test here, so no ordering bug can ever write v5/logs."""
    monkeypatch.setattr(common, "PREH1_LEDGER", tmp_path / "real-ledger.jsonl")
    return common.PREH1_LEDGER


def test_refusals_before_anything_is_created(syn_setup, tmp_path):
    s = syn_setup
    ledger = tmp_path / "ledger.jsonl"
    with pytest.raises(R.PreH1RunRefused):
        _run(s, tmp_path / "o1", recipe="auto", ledger=ledger)
    with pytest.raises(ValueError):
        _run(s, tmp_path / "o2", recipe="zz_not_a_recipe", ledger=ledger)
    with pytest.raises(R.PreH1RunRefused):
        _run(s, tmp_path / "o3", recipe="gan", ledger=ledger)                   # not in the frozen set
    with pytest.raises(common.ManifestError):
        R.run(s["card_path"], tmp_path / "o4", "minimal", manifest_dir=tmp_path / "none",
              candidates_dir=s["candidates"], ledger=ledger, fixture_class=S.fixture_class(S.syn()[0]))
    with pytest.raises(common.ManifestError):                                    # before v5 step B: no candidate set
        _run(s, tmp_path / "o5", candidates_dir=tmp_path / "none", ledger=ledger)
    with pytest.raises(R.PreH1RunRefused):                                       # synthetic host -> real ledger
        _run(s, tmp_path / "o6", ledger=common.PREH1_LEDGER)
    with pytest.raises(R.PreH1RunRefused):                                       # real fixture -> other ledger
        R.run(s["card_path"], tmp_path / "o7", "minimal", manifest_dir=s["manifest"],
              candidates_dir=s["candidates"], ledger=ledger)
    with pytest.raises(H.PreH1RefusedError):                                     # SYN card on the real fixture
        R.run(s["card_path"], tmp_path / "o7", "minimal", manifest_dir=s["manifest"],
              candidates_dir=s["candidates"])
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x").write_text("x")
    with pytest.raises(FileExistsError):
        _run(s, busy, ledger=ledger, steps=2)
    assert not ledger.exists() and not common.PREH1_LEDGER.exists() and not R.common.PREH1_LEDGER.exists()
    assert not any((tmp_path / f"o{i}").exists() for i in range(1, 8))


def test_prefix_refused_on_the_real_fixture(tmp_path, monkeypatch):
    """A card that validates for the declared law (fabricated: SYN thresholds, declared_law_check of DECLARED) still
    cannot run a prefix on the real fixture; the refusal comes before the ledger line and before construction."""
    import preh1_law
    card, _, _ = S.admitted_syn_card()
    card["declared_law_check"]["preh1_law.DECLARED.sha256"] = preh1_law.DECLARED.sha256()
    path = S.write_json(tmp_path / "preh1" / f"{common.ID_PREH1}.json", card)
    S.bind(tmp_path / "preh1", [path])
    cand = S.write_json(tmp_path / "b" / "candidates.json", dict(candidates=["minimal"]))
    S.bind(tmp_path / "b", [cand], schema=common.MANIFEST_SCHEMA, step="B")
    built = []
    monkeypatch.setattr(H, "build_preh1", lambda *a, **k: built.append(1))
    with pytest.raises(R.PreH1RunRefused, match="prefix"):
        R.run(path, tmp_path / "out", "minimal", steps=2, manifest_dir=tmp_path / "preh1",
              candidates_dir=tmp_path / "b")
    assert not built and not common.PREH1_LEDGER.exists() and not (tmp_path / "out").exists()


def test_freeze_chain_break_refuses_before_the_ledger(tmp_path):
    """Review fix: a post-freeze edit to any step-B bound file (here a bound copy of h1_host.py), which the card's own
    code bindings do not cover, refuses the run before the ledger line, the log and the output dir."""
    canary = _canary(tmp_path)
    s = _setup(tmp_path / "chain", bound=[canary])
    canary.write_text(canary.read_text() + "\n# post-freeze edit\n")
    ledger, log = tmp_path / "ledger.jsonl", common.V5 / "logs" / "test-syn-run_preh1-chain.log"
    with pytest.raises(R.PreH1RunRefused, match="freeze chain broken.*bound-h1_host-copy"):
        R.run(s["card_path"], tmp_path / "out", "minimal", steps=2, manifest_dir=s["manifest"],
              candidates_dir=s["candidates"], ledger=ledger, fixture_class=S.fixture_class(S.syn()[0]),
              log_name=log.stem)
    assert not ledger.exists() and not log.exists() and not (tmp_path / "out").exists()


def test_two_update_syn_plumbing_cell_is_invalid(syn_setup, tmp_path):
    s = syn_setup
    confirmation = common.V5 / "confirmation"
    before = confirmation.exists()
    ledger = tmp_path / "ledger.jsonl"
    cell = _run(s, tmp_path / "cell", steps=2, ledger=ledger)
    assert cell["status"] == "INCOMPLETE" and cell["prefix"] and cell["completed_updates"] == 2
    assert cell["host_class"] == "synhelp.SynPreH1" and cell["recipe_name"] == "minimal"
    lines = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert lines == [cell["ledger_entry"]] and lines[0]["event"] == "run_start"
    assert cell["step_b_manifest_sha256"] == lines[0]["step_b_manifest_sha256"]
    log = [json.loads(x) for x in (common.V5 / "logs" / "test-syn-run_preh1.log").read_text().splitlines()]
    mine = [e for e in log if e.get("out") == str(tmp_path / "cell")]
    assert mine
    start = log.index(mine[0])
    assert all(e["synthetic"] is True and e["host_class"] == "synhelp.SynPreH1" for e in log[start:])
    assert {"cell_start", "start", "cell_done"} <= {e.get("event") for e in log[start:]}
    assert lines[0]["utc"] <= R._utc()
    receipt = json.loads((tmp_path / "cell" / "host" / "receipt.json").read_text())
    assert receipt["completed_updates"] == 2
    assert cell["law_object_sha256"] == S.syn()[0].sha256() != cell["draw"]["result_sha256"]
    status, why = R.cell_provenance(cell, s["card"], ledger=ledger, step_b_utc="2026-01-01T00:00:00+00:00",
                                    preh1_dir=s["manifest"])
    assert status == "INVALID" and "host_class" in why
    assert confirmation.exists() == before


def test_cell_provenance_rules(tmp_path):
    canary = _canary(tmp_path)
    s = _setup(tmp_path / "chain", bound=[canary])
    card = s["card"]
    c_sha = common.sha256_file(s["manifest"] / "manifest.json")
    b_sha = common.sha256_file(s["manifest"] / "step-B" / "manifest.json")
    entry = dict(utc="2027-01-02T00:00:00+00:00", event="run_start")
    ledger = tmp_path / "l.jsonl"
    ledger.write_text(json.dumps(entry) + "\n")
    cell = dict(host_class=R.HOST_CLASS, runner=dict(source_sha256=card["host"]["runner_sha256"]),
                card=dict(json_sha256=common.json_sha256(card)), manifest_sha256=c_sha, step_b_manifest_sha256=b_sha,
                ledger_entry=entry)
    kw = dict(ledger=ledger, step_b_utc="2027-01-01T00:00:00+00:00", preh1_dir=s["manifest"])
    assert R.cell_provenance(cell, card, **kw) == ("VALID", "")
    assert R.cell_provenance(cell, card, **dict(kw, step_b_utc="2027-01-03T00:00:00+00:00"))[0] == "INVALID"
    assert R.cell_provenance(dict(cell, ledger_entry=dict(entry, utc="x")), card, **kw)[0] == "INVALID"
    assert R.cell_provenance(dict(cell, runner=dict(source_sha256="0")), card, **kw)[0] == "INVALID"
    assert R.cell_provenance(dict(cell, step_b_manifest_sha256="0" * 64), card, **kw)[0] == "INVALID"
    assert R.cell_provenance(cell, card, **dict(kw, preh1_dir=tmp_path / "none"))[0] == "INVALID"
    canary.write_text(canary.read_text() + "\n# post-freeze edit\n")              # a bound file changed after the run
    status, why = R.cell_provenance(cell, card, **kw)
    assert status == "INVALID" and "freeze chain" in why

"""receipt_preh1 on a tmp freeze chain (fabricated SYN card) and the v2-delta precedence/barrier check on a tmp git
repository (critique I3)."""
import json
import os
import subprocess

import pytest

import common
import receipt_preh1 as RC
import synhelp as S

REGISTRY = dict(names=["minimal"], count=1, sha256=common.json_sha256(["minimal"]))


@pytest.fixture()
def chain(tmp_path):
    """tmp pre-H1 dir: step-B manifest (a stand-in card) and step-C manifest (fabricated ADMITTED SYN card)."""
    card, der, _ = S.admitted_syn_card()
    d = tmp_path / "preh1"
    sb = S.write_json(d / "step-B" / f"{common.ID_PREH1}.json", dict(card, thresholds=None))
    b_sha = S.bind(d / "step-B", [sb], step="B")
    card["admission"]["derivation"] = "derivation.json"
    cp = S.write_json(d / f"{common.ID_PREH1}.json", card)
    dp = S.write_json(d / "admission" / "derivation.json", dict(rule="synthetic", gates=len(der["gates"])))
    S.bind(d, [cp, dp], step="C", step_b_manifest_sha256=b_sha, frozen_utc=S.FAKE_UTC, build=dict(commit="f" * 40))
    return d


def _git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True,
                          env={**os.environ, **(env or {})}).stdout.strip()


def _repo(path):
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "t")
    old = {"GIT_COMMITTER_DATE": "2026-12-01T00:00:00Z", "GIT_AUTHOR_DATE": "2026-12-01T00:00:00Z"}
    _git(path, "commit", "-q", "--allow-empty", "-m", "base", env=old)
    return _git(path, "rev-parse", "HEAD")


def test_receipt_build_write_verify(chain, tmp_path):
    base = _repo(tmp_path / "repo")
    doc = RC.build(tmp_path / "repo", preh1_dir=chain, ledger=tmp_path / "none.jsonl", v5_step_b=tmp_path / "none",
                   registry=REGISTRY)
    assert doc["card_state"] == "ADMITTED" and doc["frozen_utc"] == S.FAKE_UTC and doc["ledger"]["lines"] == 0
    assert [base] == [sha for ref, sha, _ in doc["refs"]["snapshot"] if ref == "refs/heads/main"]
    assert "no recorded observation" in doc["claim"] and doc["build_commit"] == "f" * 40
    assert doc["v4_result"]["sha256"] == common.sha256_file(RC.V4_RESULT) and RC.V4_RESULT.name == "RESULT-v4.md"
    path = tmp_path / "FREEZE-RECEIPT.json"
    RC.write(doc, path)
    with pytest.raises(SystemExit):
        RC.write(doc, path)                                            # never rewritten
    assert RC.verify(path, chain) == []
    (chain / "admission" / "derivation.json").write_text("{}\n")
    assert RC.verify(path, chain)


def test_receipt_refusals(chain, tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("{}\n")
    kw = dict(preh1_dir=chain, registry=REGISTRY)
    with pytest.raises(SystemExit, match="observed"):
        RC.build(tmp_path, ledger=ledger, v5_step_b=tmp_path / "none", **kw)
    (tmp_path / "v5stepB").mkdir()
    with pytest.raises(SystemExit, match="step B"):
        RC.build(tmp_path, ledger=tmp_path / "none", v5_step_b=tmp_path / "v5stepB", **kw)
    card_path = chain / f"{common.ID_PREH1}.json"
    card_path.write_text(card_path.read_text().replace('"admitted": true', '"admitted": false'))
    with pytest.raises(SystemExit, match="chain"):
        RC.build(tmp_path, ledger=tmp_path / "none", v5_step_b=tmp_path / "none", **kw)


def test_receipt_refuses_a_chain_without_a_build_commit(tmp_path):
    card, _, _ = S.admitted_syn_card()
    d = tmp_path / "preh1"
    b_sha = S.bind(d / "step-B", [S.write_json(d / "step-B" / "c.json", dict(card, thresholds=None))], step="B")
    S.bind(d, [S.write_json(d / f"{common.ID_PREH1}.json", card)], step="C", step_b_manifest_sha256=b_sha,
           frozen_utc=S.FAKE_UTC)
    with pytest.raises(SystemExit, match="build commit"):
        RC.build(tmp_path, preh1_dir=d, ledger=tmp_path / "n", v5_step_b=tmp_path / "n", registry=REGISTRY)


def test_host_byte_equal_list_is_shared():
    import declare_preh1 as P
    assert P.HOST_BYTE_EQUAL is RC.HOST_BYTE_EQUAL == ("lib/toy_models.py", "particlegan/init.py")


def test_recipe_registry_is_parsed():
    reg = RC.recipe_registry()
    assert reg["count"] > 10 and "minimal" in reg["names"] and reg["names"] == sorted(reg["names"])


def test_check_v2_delta(chain, tmp_path):
    repo = tmp_path / "repo"
    base = _repo(repo)
    doc = RC.build(repo, preh1_dir=chain, ledger=tmp_path / "n", v5_step_b=tmp_path / "n", registry=REGISTRY)
    doc["build_commit"] = base                                      # the tmp repo's base stands in for 38ce16c39
    receipt = tmp_path / "R.json"
    RC.write(doc, receipt)
    rsha = common.sha256_file(receipt)
    late = {"GIT_COMMITTER_DATE": "2027-01-05T00:00:00Z", "GIT_AUTHOR_DATE": "2027-01-05T00:00:00Z"}
    early = {"GIT_COMMITTER_DATE": "2026-12-10T00:00:00Z", "GIT_AUTHOR_DATE": "2026-12-10T00:00:00Z"}
    msg = f"v2 delta\n\nPreh1-Freeze-Receipt: {rsha}\nPreh1-Barrier: attested\n"
    _git(repo, "checkout", "-q", "-b", "v2")
    _git(repo, "commit", "-q", "--allow-empty", "-m", msg, env=late)
    _git(repo, "commit", "-q", "--allow-empty", "-m", "more", env=late)
    assert RC.check_v2_delta(repo, base, "v2", receipt) == []
    assert any("not the bound admission commit" in b for b in RC.check_v2_delta(repo, "v2~1", "v2", receipt))
    _git(repo, "checkout", "-q", "-b", "v2-host", "v2")                # a v2 delta that edits the host's G/D module
    (repo / "lib").mkdir()
    (repo / "lib" / "toy_models.py").write_text("# changed\n")
    _git(repo, "add", "lib/toy_models.py")
    _git(repo, "commit", "-q", "-m", "edit host", env=late)
    assert any("not byte-equal" in b for b in RC.check_v2_delta(repo, base, "v2-host", receipt))
    _git(repo, "checkout", "-q", "-b", "v2-notrailer", base)
    _git(repo, "commit", "-q", "--allow-empty", "-m", "no trailer", env=late)
    bad = RC.check_v2_delta(repo, base, "v2-notrailer", receipt)
    assert any("Preh1-Freeze-Receipt" in b for b in bad) and any("Preh1-Barrier" in b for b in bad)
    _git(repo, "checkout", "-q", "-b", "v2-early", base)
    _git(repo, "commit", "-q", "--allow-empty", "-m", msg, env=early)
    assert any("not after frozen_utc" in b for b in RC.check_v2_delta(repo, base, "v2-early", receipt))
    snap = json.loads(receipt.read_text())                          # a delta commit that existed at the freeze
    head = _git(repo, "rev-parse", "v2")
    snap["refs"]["snapshot"].append(["refs/heads/v2", head, "2027-01-05T00:00:00Z"])
    receipt2 = tmp_path / "R2.json"
    receipt2.write_text(json.dumps(snap))
    msg2 = f"v2 delta\n\nPreh1-Freeze-Receipt: {common.sha256_file(receipt2)}\nPreh1-Barrier: attested\n"
    _git(repo, "checkout", "-q", "-b", "v2-reach", head)
    _git(repo, "commit", "-q", "--allow-empty", "-m", msg2, env=late)
    assert any("reachable" in b for b in RC.check_v2_delta(repo, base, "v2-reach", receipt2))

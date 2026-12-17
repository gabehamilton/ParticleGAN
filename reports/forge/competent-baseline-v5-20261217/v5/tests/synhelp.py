"""SYNTHETIC laws, cards and fixtures for the v5 pre-H1 plumbing tests (never the declared law).

SYN is drawn by the unchanged rule preh1-law-draw-v1 from a synthetic seed (sha256(b"synthetic-preh1-build-<i>")),
renamed "syn-preh1-build-<i>"; its card is the P2 card with the law, catalog and declared_law_check replaced by SYN's
and `synthetic: true`. `admitted_syn_card` is a TEST-ONLY fabricated ADMITTED card: the thresholds are SYN's real
gap_v3 derivation, but the attainability control is skipped and the flag forced, so it can only drive plumbing tests.
"""
from __future__ import annotations

import copy
import functools
import hashlib
import json
from pathlib import Path

import common
import gap_v3
import preh1_draw as D
import preh1_host
import preh1_law

SYN_INDEX = 0
FAKE_UTC = "2026-12-16T00:00:00Z"


@functools.lru_cache(maxsize=None)
def syn(i=SYN_INDEX):
    """(law, spec, derived) of the first accepted synthetic draw for seed index i."""
    result = D.draw(hashlib.sha256(b"synthetic-preh1-build-%d" % i).digest())
    assert result["status"] == "ACCEPTED"
    law = D.law_of(result["spec"], name=f"syn-preh1-build-{i}")
    assert law.sha256() != preh1_law.DRAW_LAW_SHA256
    return law, result["spec"], result["derived"]


def fixture_class(law, name="SynPreH1"):
    """A test-only PreH1Fixture subclass bound to ``law`` with the synthetic guarded scorer."""
    scorer = preh1_law.synthetic_scorer(law)
    return type(name, (preh1_host.PreH1Fixture,), dict(
        law=law, exact_scorer=staticmethod(lambda table, sha: dict(scorer(common.ID_PREH1, table, sha))),
        __module__=__name__))


def candidate():
    import conftest
    return dict(commit=conftest.FIXTURE[1], worktree=conftest.FIXTURE[0], source_sha256=conftest.FIXTURE[2],
                label=conftest.FIXTURE[1][:9], role="test fixture checkout")


def syn_card(i=SYN_INDEX):
    """The P2 card rebuilt for SYN (NOT_FROZEN)."""
    import declare_preh1 as P
    law, _, d = syn(i)
    doc = json.loads((P.DRAW_DIR / "draw-result.json").read_text())
    c = P.card(candidate(), doc)
    block = preh1_law.law_block(law)
    c["law"] = dict(block, law_sha256=common.json_sha256(block), law_object_sha256=law.sha256())
    c["declared_law_check"] = {"preh1_law.DECLARED.sha256": law.sha256(), "rule": "SYNTHETIC test card"}
    c["witness"], c["defects"], c["catch_map"] = d["witness"], copy.deepcopy(d["defects"]), dict(d["catch_map"])
    for g in c["gates"]:
        g["catches"] = list(d["catch_map"][g["metric"] + g["op"]])
        if g["metric"] == "min_mass_ratio":
            g["lattice"] = dict(g["lattice"], alloc=list(law.alloc))
        if g["metric"] == "comp_ks":
            g["eps_g"] = d["comp_ks_eps_g"]
    c["synthetic"] = True
    gap_v3.check_card(c, "exact")
    return c


def admitted_syn_card(i=SYN_INDEX):
    """(frozen fabricated-ADMITTED SYN card, derivation, admission). TEST ONLY (attainability skipped)."""
    import admit_preh1 as A
    law, _, _ = syn(i)
    c = syn_card(i)
    der, adm, _, _, _ = A.admit(c, law, preh1_law.synthetic_scorer(law), fixture_class(law), attainability=False,
                                fresh_process=False)
    assert der["admitted"], der["admission"]["failures"]
    forced = dict(gap_v3._jsonable(adm), admitted=True, failures=[], label=None,
                  fabricated="TEST ONLY: attainability skipped, admission forced")
    return A.freeze(c, der, forced, "0" * 64, "0" * 64, FAKE_UTC), der, adm


def bind(directory, files, *, schema=common.PREH1_MANIFEST_SCHEMA, step="C", **extra):
    """Write a bound manifest (manifest.json + manifest.sha256) in ``directory`` recording ``files``."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    man = dict(schema=schema, step=step, files={str(Path(f).resolve()): common.sha256_file(f) for f in files}, **extra)
    (directory / "manifest.json").write_text(json.dumps(man, indent=2, sort_keys=True) + "\n")
    (directory / "manifest.sha256").write_text(f"{common.sha256_file(directory / 'manifest.json')}  manifest.json\n")
    return common.sha256_file(directory / "manifest.json")


def bind_chain(preh1_dir, card_path, bound=()):
    """A tmp pre-H1 freeze chain (preh1_host.freeze_chain): step-B binds a NOT_FROZEN stand-in of the card and, as
    ``bound_code``, the real v5 BOUND_CODE (declare_preh1) plus the extra files ``bound``; step-C binds ``card_path``
    and records the step-B sha. Returns the step-C manifest sha."""
    import declare_preh1 as P
    preh1_dir = Path(preh1_dir)
    card = json.loads(Path(card_path).read_text())
    stand_in = write_json(preh1_dir / "step-B" / f"{common.ID_PREH1}.json", dict(card, thresholds=None))
    code = {str((common.V5 / r).resolve().relative_to(common.O)): common.sha256_file(common.V5 / r)
            for r in P.BOUND_CODE}
    code.update({str(Path(f).resolve()): common.sha256_file(f) for f in bound})
    b_sha = bind(preh1_dir / "step-B", [stand_in], step="B", bound_code=code)
    return bind(preh1_dir, [card_path], step="C", step_b_manifest_sha256=b_sha)


def write_json(path, doc):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return Path(path)

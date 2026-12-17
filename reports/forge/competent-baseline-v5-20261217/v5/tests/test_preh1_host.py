"""preh1_host: H1 host parity against h1_host.Line3Fixture itself (critique I6), the sampler differential and its
negative control (I7), and card refusals. Construction only: no step() on any law here."""
import copy
import json

import pytest
import torch

import common
import gap_v3
import h1_host
import line3_law
import preh1_host as H
import preh1_law
import synhelp as S
from experiments.forge.state import state_digest

H1_CARD = json.loads((common.V4_ARCHIVE / "declarations" / f"{common.ID_H1}.json").read_text())


def test_host_and_resources_equal_the_h1_card_host_block():
    assert H.HOST == H1_CARD["host"]["architecture"] == h1_host.HOST
    assert {k: H1_CARD["host"]["case"][k] for k in H.CASE_RESOURCES} == H.CASE_RESOURCES
    assert H.GATES == h1_host.H1_GATES == preh1_law.GATES and H.SAMPLING == h1_host.SAMPLING


def test_construction_parity_with_line3_fixture_on_syn():
    """Same seed and recipe: Line3Fixture(construction_only) and a PreH1Fixture subclass on SYN build equal G, D,
    prior and trainer state, the same recipe, HOST and case resources. Law-independent; nothing trains."""
    law, _, _ = S.syn()
    syn_cls = S.fixture_class(law)
    f = H.build_preh1(H.preh1_case(law), recipe_name="minimal", construction_only=True, fixture_class=syn_cls)
    g = h1_host.build_line3(recipe_name="minimal", construction_only=True)
    for part in ("G", "D", "prior"):
        assert state_digest(getattr(f.trainer, part).state_dict()) == state_digest(getattr(g.trainer, part).state_dict())
    assert state_digest(f.trainer.state_dict()) == state_digest(g.trainer.state_dict())
    assert f.recipe == g.recipe and f.metadata["host"] == g.metadata["host"]
    assert {k: f.metadata[k] for k in H.CASE_RESOURCES} == {k: g.metadata[k] for k in H.CASE_RESOURCES}
    assert (f.data_rng.initial_seed(), f.generator_data_rng.initial_seed()) == \
           (g.data_rng.initial_seed(), g.generator_data_rng.initial_seed())
    with pytest.raises(H.PreH1RefusedError):
        f.step()
    with pytest.raises(H.PreH1RefusedError):
        H.build_preh1(H.preh1_case(law), recipe_name="minimal", fixture_class=syn_cls)   # no card, not construction


def test_sampler_differential_and_negative_control():
    """I7: a SynPreH1 stream equals sample_line3(law=SYN) and differs from the H1 and the pre-H1 streams; a fixture
    wrongly bound to line3_law.DECLARED fails the core-fraction test."""
    import admit_preh1 as A
    law, _, _ = S.syn()
    syn_cls = S.fixture_class(law)
    gen = lambda: torch.Generator().manual_seed(0)  # noqa: E731
    s = syn_cls.sample(4096, gen()).numpy().tobytes()
    assert s == line3_law.sample_line3(4096, gen(), law=law).numpy().tobytes()
    assert s != line3_law.sample_line3(4096, gen()).numpy().tobytes()
    assert s != line3_law.sample_line3(4096, gen(), law=preh1_law.DECLARED).numpy().tobytes()
    assert H.PreH1Fixture.sample(64, gen()).numpy().tobytes() == \
        line3_law.sample_line3(64, gen(), law=preh1_law.DECLARED).numpy().tobytes()
    ok = A.sampler_control(syn_cls, law)
    assert ok["byte_equal_declared"] and ok["differs_from_h1"] and ok["within_4sd"] and ok["h1_stream_fails"]
    wrong = type("WrongH1", (H.PreH1Fixture,), dict(law=line3_law.DECLARED))
    bad = A.sampler_control(wrong, law)
    assert not bad["byte_equal_declared"] and not bad["within_4sd"]
    bad_decl = A.sampler_control(wrong, preh1_law.DECLARED)
    assert not bad_decl["within_4sd"]            # .5/.3/.2 stream against .35/.20/.45


def test_validate_card_refusals():
    law, _, _ = S.syn()
    card, _, _ = S.admitted_syn_card()
    assert H.validate_card(card, law) is card
    with pytest.raises(H.PreH1RefusedError):
        H.validate_card(card)                                   # declared_law_check is SYN's, not DECLARED's
    cases = []
    c = copy.deepcopy(card); c["id"] = common.ID_H1; cases.append(c)                       # noqa: E702
    c = copy.deepcopy(card); c["thresholds"] = None; cases.append(c)                       # noqa: E702  NOT_FROZEN
    c = copy.deepcopy(card); c["thresholds"]["admitted"] = False; cases.append(c)          # noqa: E702
    c = copy.deepcopy(card); c["gates"] = c["gates"][:-1]                                  # noqa: E702
    c["thresholds"]["gates"].pop("mix_ks<="); cases.append(c)
    c = copy.deepcopy(card); c["host"]["runner_sha256"] = "0" * 64; cases.append(c)        # noqa: E702
    c = copy.deepcopy(card); c["evaluator"]["guard_sha256"] = "0" * 64; cases.append(c)    # noqa: E702
    c = copy.deepcopy(card); c["draw"]["result_file_sha256"] = "0" * 64; cases.append(c)   # noqa: E702
    for c in cases:
        with pytest.raises((H.PreH1RefusedError, gap_v3.CardError)):
            H.validate_card(c, law)


def test_freeze_chain_refuses_without_manifests(tmp_path):
    with pytest.raises(common.ManifestError):
        H.freeze_chain(tmp_path)

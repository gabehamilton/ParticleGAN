"""stream_v7: budgets from cards, fixed-budget references, labels, step-B control (control i), no stream_v61.check."""
import hashlib

import pytest

import v7_layout as L
import stream_v7 as S
import stream_v61

INIT = {"G": "1", "D": "2"}
REF = dict(update_budget=1200, batch_sequence_sha256="a" * 64, initial_models=INIT)


@pytest.fixture(autouse=True)
def no_check(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("stream_v61.check must never be called (SPEC-v7 §6)")
    monkeypatch.setattr(stream_v61, "check", boom)


def test_budgets_from_cards():
    b = S.r0_budgets()
    assert b == {S.ID_R8A: 1200, S.ID_G1D: 1000, S.ID_PX: 1200, S.ID_PRE1: 1200, S.ID_PRE2: 1200, S.ID_R8H: 2400,
                 "preH": 1200, "H": 1200}


def test_budget_card_shape_refusals():
    with pytest.raises(L.Refused, match="exactly one"):
        S.budget_from_card({"id": "x", "host": {"case": {"default_steps": 5}, "master_case_declaration": {}}})
    with pytest.raises(L.Refused, match="default_steps"):
        S.budget_from_card({"id": "x", "host": {"case": {"default_steps": 0}}})


@pytest.mark.parametrize("facts,want", [
    (dict(completed_updates=1200, batch_sequence_sha256="a" * 64), "OK"),
    (dict(completed_updates=600, batch_sequence_sha256="a" * 64), "INCOMPLETE"),      # short run
    (dict(completed_updates=2400, batch_sequence_sha256="b" * 64), "INCOMPLETE"),     # v6 R8H split cannot recur
    (dict(completed_updates=1200, batch_sequence_sha256="b" * 64), "INVALID"),
    (dict(completed_updates=1200, batch_sequence_sha256=None), "INVALID"),
    (dict(completed_updates=None, batch_sequence_sha256="a" * 64), "INCOMPLETE"),
])
def test_control_i_labels(facts, want):
    assert S.label(dict(facts, initial_models=INIT), REF)[0] == want


def test_initial_models_required_exact_and_consumption_blocked():
    ok = dict(completed_updates=1200, batch_sequence_sha256="a" * 64, initial_models=INIT)
    assert S.label(ok, REF) == ("OK", [])
    assert S.label(dict(ok, initial_models={"G": "2"}), REF)[0] == "INVALID"
    assert S.label(dict(ok, initial_models=None), REF)[0] == "INVALID"
    lab, probs = S.label(ok, {k: v for k, v in REF.items() if k != "initial_models"})   # reference without digests
    assert lab == "INVALID" and "no initial-model digests" in probs[0]
    assert S.label(ok, REF, consumption_problems=["batch_size 64 != case 128"])[0] == "BLOCKED"


def test_consumption_per_identity_on_resolved_recipe():
    r4 = {"name": "r4", "batch_size": 2048, "lr": 0.01}
    cases = {"a": {"batch_size": 128, "protocol_seed": 0}, "b": {"batch_size": 64, "protocol_seed": 0}}
    contract = {"a": dict(batch_size=128, seed=0), "b": dict(batch_size=128, seed=0)}
    out = S.consumption_problems(dict(r4, lr=0.02), r4, {"lr": 0.02}, cases, contract)
    assert out["a"] == [] and out["b"] == ["card batch_size 64 != R0 128"]
    assert S.consumption_problems(r4, r4, {"batch_size": 64}, cases, contract)["a"] == ["delta touches batch_size"]
    got = S.consumption_problems(dict(r4, data_seed=3, critic_batches=2), dict(r4, data_seed=0), {"lr": 1}, cases,
                                 contract)["a"]
    assert got == ["critic_batches 2 != r4 None", "data_seed 3 != r4 0"]
    assert S.consumption_problems(r4, r4, None, {"a": {"batch_size": 128, "protocol_seed": 7}}, contract)["a"]


def test_unwired_source_refuses():
    with pytest.raises(L.Refused, match="no stream source"):
        S.reference(S.ID_PX, 1200, batch_size=128)
    import line1d_v7
    with pytest.raises(L.Refused, match="no line1d sampler"):
        line1d_v7.digests("R8A", 3, batch_size=8, seed=0)
    with pytest.raises(L.Refused, match="needs its accepted draw"):
        line1d_v7.digests("spec", 3, batch_size=8, seed=0)


# ---------------------------------------------------------------- synthetic host: COMPLETE run vs reference
class SynHost:
    """A synthetic host with the master step's stream (two generators, state_digest chain), no model."""

    def __init__(self, sample, budget, seed=0):
        import torch
        _, st = stream_v61.host(L.CHECKOUT)
        self.sd, self.sample, self.budget = st.state_digest, sample, budget
        self.d, self.g = torch.Generator().manual_seed(seed), torch.Generator().manual_seed(seed + 101)
        self.h, self.n = hashlib.sha256(b"toy-batches-v2").hexdigest(), 0

    def step(self):
        real, real_g = self.sample(8, self.d, self.n + 1), self.sample(8, self.g, self.n + 1)
        dig = self.sd({"critic": real, "generator": real_g})
        self.h = hashlib.sha256(bytes.fromhex(self.h) + bytes.fromhex(dig)).hexdigest()
        self.n += 1

    def facts(self):
        return dict(completed_updates=self.n, batch_sequence_sha256=self.h, initial_models=INIT, recipe_batch_size=8,
                    seed=0)


def _sample(n, rng, step):
    import torch
    return torch.randn(n, 1, generator=rng)


def test_control_i_synthetic_host_complete_and_short():
    ref = dict(S.reference("syn", 40, batch_size=8, sampler=_sample), initial_models=INIT)
    assert ref["prefix_chain"][-1] == ref["batch_sequence_sha256"] and len(ref["prefix_chain"]) == 40
    host = SynHost(_sample, 40)
    for _ in range(25):
        host.step()
    short = host.facts()
    assert S.label(short, ref, diverged=True) == ("OK", [])                  # a DIVERGED stop: prefix checked
    assert S.label(dict(short, completed_updates=24), ref, diverged=True)[0] == "INVALID"
    for _ in range(15):
        host.step()
    res = S.step_b_control({"syn": ref}, {"syn": host.facts()})
    assert res["syn"]["label"] == "OK"
    assert S.step_b_control({"syn": ref}, {"syn": short})["syn"] == dict(label="BLOCKED", cell_label="INCOMPLETE",
                                                                         problems=[S.label(short, ref)[1][0]])
    assert S.step_b_control({"syn": ref}, {})["syn"]["label"] == "BLOCKED"


def test_control_i_damaged_stream_invalid():
    """Deliberate damage: one perturbed batch -> equal length, unequal hash -> INVALID / BLOCKED at step B."""
    ref = dict(S.reference("syn", 20, batch_size=8, sampler=_sample), initial_models=INIT)

    def damaged(n, rng, step):
        x = _sample(n, rng, step)
        return x + (1e-3 if step == 7 else 0.0)
    host = SynHost(damaged, 20)
    for _ in range(20):
        host.step()
    assert S.label(host.facts(), ref)[0] == "INVALID"
    assert S.step_b_control({"syn": ref}, {"syn": host.facts()})["syn"]["label"] == "BLOCKED"


def test_sampler_loop_equals_stream_v61_regenerate():
    """The line1d loop is the api_vectors loop: on a registry case both give the same digests."""
    av, st = stream_v61.host(L.CHECKOUT)
    case = av._registry()["api-ring8-acquire"]
    a, _ = stream_v61.regenerate(case, 128, 0, 30, checkout=L.CHECKOUT)
    b = S.regenerate_sampler(lambda n, rng, step: av._target(case, n, rng, step), 128, 0, 30,
                             state_digest=st.state_digest)
    assert a == b


@pytest.mark.slow
@pytest.mark.parametrize("ident,master", [(S.ID_R8A, "api-ring8-acquire"), (S.ID_R8H, "api-ring8-hold"),
                                          (S.ID_G1D, "api-gaussian1d-acquisition")])
def test_control_i_real_archived_complete_runs(ident, master):
    """Read only: the fixed-budget reference (card budget) equals the archived v6 COMPLETE cell; R8H at 2400 too
    (the v6.1 length-aware branch is not needed); a reference at the wrong length labels the cell INCOMPLETE."""
    card = __import__("json").loads((L.O / S.DEV_CARDS[ident]).read_text())
    budget = S.budget_from_card(card)
    ref = S.reference(ident, budget, batch_size=128, case=S.api_vectors_case(master))
    facts = S.cell_facts(L.O / f"v6/runs/{ident}/t4_nash_v3_placement_r4")
    assert facts["completed_updates"] == budget and facts["recipe_batch_size"] == 128 and facts["seed"] == 0
    assert S.label(facts, ref)[0] == "INVALID"                                 # no initial-model digests yet
    ref["initial_models"] = facts["initial_models"]                           # step B: from the archived control
    assert S.label(facts, ref) == ("OK", [])
    if ident == S.ID_R8H:
        short = dict(S.reference(ident, 1200, batch_size=128, case=S.api_vectors_case(master)),
                     initial_models=facts["initial_models"])
        assert S.label(facts, short)[0] == "INCOMPLETE"


# ---------------------------------------------------------------- O1: line1d hosts (fresh child, read only)
LINE1D_CELLS = {S.ID_PX: ("PX", "v6/runs/api-line1d-proxy-exact/t4_nash_v3_placement_r4"),
                S.ID_PRE1: ("PRE1", "v6/runs/api-line1d-preh1-exact/t4_nash_v3_placement_r4"),
                S.ID_PRE2: ("PRE2", "v6/runs/preh2/t4_nash_v3_placement_r4")}


@pytest.mark.slow
@pytest.mark.parametrize("ident", sorted(LINE1D_CELLS))
def test_control_i_line1d_archived_complete_runs(ident):
    """Read only: the line1d reference (card budget, host sampler in a fresh child) equals the archived v6 COMPLETE r4
    cell; a perturbed seed or a short budget does not; the orchestrator process loads no law module."""
    import json
    import sys
    card = json.loads((L.O / S.DEV_CARDS[ident]).read_text())
    budget = S.budget_from_card(card)
    ref = S.reference(ident, budget, batch_size=128, line1d=LINE1D_CELLS[ident][0])
    facts = S.cell_facts(L.O / LINE1D_CELLS[ident][1])
    assert facts["completed_updates"] == budget == 1200 and facts["recipe_batch_size"] == 128 and facts["seed"] == 0
    ref["initial_models"] = facts["initial_models"]
    assert S.label(facts, ref) == ("OK", [])
    other = dict(S.reference(ident, budget, batch_size=128, seed=1, line1d=LINE1D_CELLS[ident][0]),
                 initial_models=facts["initial_models"])
    assert S.label(facts, other)[0] == "BLOCKED"                               # seed != frozen contract
    other["seed"] = 0                                                         # same contract, other stream
    assert S.label(facts, other) == ("INVALID", ["batch_sequence_sha256 missing or unequal to the fixed-budget "
                                                 "reference"])
    assert not [m for m in sys.modules if m in ("common", "line3_law", "proxy_law", "preh1_law", "preh2_law")]


def test_line1d_child_equals_in_process_loop():
    """The child's loop is regenerate_sampler's loop: on PX (closed-form sampler, no H1 module) for 5 updates the
    child digests equal stream_v7.regenerate_sampler with the same sampler loaded in a throwaway child."""
    import json
    import subprocess
    import sys
    import line1d_v7
    a = line1d_v7.digests("PX", 5, batch_size=16, seed=3)
    code = (f"import sys; sys.path[:0]=[{str(L.CHECKOUT)!r},{str(L.V6 / 'lib')!r},{str(L.V6 / 'harness' / 'lib')!r},{str(L.HLIB)!r}];"
            "import importlib.util as u; s=u.spec_from_file_location('common',"
            f"{str(line1d_v7.V7_COMMON)!r}); c=u.module_from_spec(s); sys.modules['common']=c; s.loader.exec_module(c);"
            "import proxy_law, stream_v7 as S, stream_v61, json;"
            "st=stream_v61.host(sys.path[0])[1];"
            "print(json.dumps(S.regenerate_sampler(lambda n,g,k: proxy_law.DECLARED.sample(n,g),16,3,5,"
            "state_digest=st.state_digest)))")
    p = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-500:]
    assert json.loads(p.stdout.strip().splitlines()[-1]) == a


def test_v7_common_is_a_byte_copy_rooted_in_v7():
    """v7/lib/common.py == v6/lib/common.py byte for byte; imported in a child its V6 root is v7 (every v6 write path
    lands under v7) while O and the archives stay correct."""
    import json
    import subprocess
    import sys
    import line1d_v7
    assert L.sha256_file(line1d_v7.V7_COMMON) == L.sha256_file(L.V6 / "lib" / "common.py")
    code = ("import importlib.util as u, sys, json; s=u.spec_from_file_location('common', sys.argv[1]);"
            "c=u.module_from_spec(s); sys.modules['common']=c; s.loader.exec_module(c);"
            "print(json.dumps({k: str(getattr(c, k)) for k in ('O','V6','V5_ARCHIVE','PREH2_LEDGER','PREH1_LEDGER')}))")
    p = subprocess.run([sys.executable, "-B", "-c", code, str(line1d_v7.V7_COMMON)], capture_output=True, text=True)
    d = json.loads(p.stdout.strip().splitlines()[-1])
    assert d["O"] == str(L.O) and d["V6"] == str(L.V7) and d["V5_ARCHIVE"] == str(L.O / "v5")
    assert d["PREH2_LEDGER"].startswith(str(L.V7 / "logs")) and d["PREH1_LEDGER"].startswith(str(L.V7 / "logs"))

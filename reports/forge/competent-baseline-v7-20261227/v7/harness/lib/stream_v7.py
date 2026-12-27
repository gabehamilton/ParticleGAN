"""stream_v7 (SPEC-v7 §6): fixed-budget stream references, cell stream labels and the step-B COMPLETE-run control.

* ``update_budget`` per identity is the card's declared full budget (``host.master_case_declaration.default_steps`` or
  ``host.case.default_steps``), frozen in R0; never "wherever a run stopped".
* reference = {update_budget, batch_sequence_sha256} regenerated at the full budget from the host's own data stream:
  api_vectors identities via v6.1 ``stream_v61.regenerate`` + ``fold`` (unchanged); line1d hosts (PX, PRE1, PRE2,
  pre-H, H) by ``line1d_v7.digests`` (fresh child process; the host's ``sample(n, generator)``; their ``step`` draws two
  batches from generators seeded ``seed`` and ``seed + 101`` and chains ``state_digest({"critic", "generator"})``
  exactly like api_vectors; itests prove the loops agree and equal the archived COMPLETE cells). Never harvested from a run; ``stream_v61.check`` is
  never called.
* labels: completed_updates != update_budget -> INCOMPLETE; equal length and missing/unequal hash -> INVALID; initial
  model digests missing from the reference or unequal -> INVALID (v6 exact equality; step B copies them from the
  archived COMPLETE r4 control cell); a run whose host receipt batch_size/seed differ from the frozen contract, or a
  recipe that changes batch consumption (step C, per identity) -> BLOCKED; a DIVERGED cell is checked on its consumed
  prefix (reference chain at completed_updates).
* step-B control: a COMPLETE run of each spent identity must have label OK against its reference, else BLOCKED.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import recipe_v7 as RV
import v7_layout as L

Refused = L.Refused
import stream_v61  # noqa: E402  (v6.1/lib; regenerate + fold only)

ID_R8A, ID_G1D, ID_PX = "api-ring8-acquire-exact", "api-gaussian1d-acquisition-v3", "api-line1d-proxy-exact"
ID_PRE1, ID_PRE2, ID_R8H = "api-line1d-preh1-exact", "api-line1d-preh2-exact", "api-ring8-hold-exact"
FLOOR = (ID_R8A, ID_G1D, ID_PX, ID_PRE1, ID_PRE2, ID_R8H)
SHORT = {ID_R8A: "R8A", ID_G1D: "G1D", ID_PX: "PX", ID_PRE1: "PRE1", ID_PRE2: "PRE2", ID_R8H: "R8H"}
DEV_CARDS = {ID_R8A: "v6/declarations/api-ring8-acquire-exact.json",
             ID_G1D: "v6/declarations/api-gaussian1d-acquisition-v3.json",
             ID_PX: "v6/declarations/api-line1d-proxy-exact.json",
             ID_PRE1: "v5/preh1/api-line1d-preh1-exact.json",
             ID_PRE2: "v6/preh2/api-line1d-preh2-exact.json",
             ID_R8H: "v6/declarations/api-ring8-hold-exact.json"}
HOLDOUT_BUDGET_SOURCE = ID_PRE2          # same family (owner decision 3): pre-H and H budgets = the PRE2 card budget
SOURCES = {ID_R8A: dict(kind="api_vectors"), ID_G1D: dict(kind="api_vectors"), ID_R8H: dict(kind="api_vectors"),
           ID_PX: dict(kind="line1d", line1d="PX", host="proxy_host.ProxyFixture.law.sample"),
           ID_PRE1: dict(kind="line1d", line1d="PRE1", host="preh1_host.PreH1Fixture.sample"),
           ID_PRE2: dict(kind="line1d", line1d="PRE2", host="preh2_host.PreH2Fixture.sample"),
           "preH": dict(kind="line1d", line1d="spec", host="v7/holdout/lib/preh2_host.PreH2Fixture.sample (pre-H law)"),
           "H": dict(kind="line1d", line1d="spec", host="v7/holdout/lib/preh2_host.PreH2Fixture.sample (H law)")}
OK, INCOMPLETE, INVALID, BLOCKED = "OK", "INCOMPLETE", "INVALID", "BLOCKED"


def _canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def card_case(card):
    h = card.get("host") or {}
    blocks = [b for b in (h.get("master_case_declaration"), h.get("case")) if isinstance(b, dict)]
    if len(blocks) != 1:
        raise Refused(f"{card.get('id')}: expected exactly one host case block, found {len(blocks)}")
    return blocks[0]


def budget_from_card(card):
    n = card_case(card).get("default_steps")
    if type(n) is not int or n <= 0:
        raise Refused(f"{card.get('id')}: no positive integer default_steps")
    return n


def r0_budgets(root=L.O, cards=DEV_CARDS):
    """{identity: update_budget} for the floor and both holdouts (same family as PRE2)."""
    return {i: v["update_budget"] for i, v in stream_contract(root, cards).items()}


def stream_contract(root=L.O, cards=DEV_CARDS):
    """R0 stream contract {identity: {update_budget, batch_size, seed}} from the cards; pre-H and H take the PRE2
    card's values (same family; ERRATA-v7 E3). Frozen in R0 before any draw."""
    out = {}
    for i, p in cards.items():
        card = json.loads((Path(root) / p).read_text())
        case = card_case(card)
        out[i] = dict(update_budget=budget_from_card(card), batch_size=case.get("batch_size"),
                      seed=case.get("protocol_seed", 0))
        if type(out[i]["batch_size"]) is not int or type(out[i]["seed"]) is not int:
            raise Refused(f"{i}: card has no integer batch_size/protocol_seed")
    out["preH"] = dict(out[HOLDOUT_BUDGET_SOURCE])
    out["H"] = dict(out[HOLDOUT_BUDGET_SOURCE])
    return out


# ---------------------------------------------------------------- regeneration
def regenerate_sampler(sample, batch_size, seed, n, *, state_digest):
    """[batch digest of update 1..n] for a host whose step draws sample(batch, data_rng), sample(batch, gen_rng)."""
    import torch
    data_rng = torch.Generator(device="cpu").manual_seed(seed)
    gen_rng = torch.Generator(device="cpu").manual_seed(seed + 101)
    out = []
    for step in range(1, n + 1):
        real = sample(batch_size, data_rng, step)
        real_g = sample(batch_size, gen_rng, step)
        out.append(state_digest({"critic": real, "generator": real_g}))
    return out


def reference(identity, budget, *, batch_size, seed=0, checkout=L.CHECKOUT, case=None, sampler=None, line1d=None,
              source=None):
    """{update_budget, batch_sequence_sha256, method} at the full budget. ``case`` (api_vectors registry case),
    ``sampler(n, generator, step)`` (in-process; synthetic hosts in itests) or ``line1d`` (PX | PRE1 | PRE2 | spec: the
    host's own sampler in a fresh child, line1d_v7; ``source`` = the law spec for PRE2/holdouts) must be given."""
    if type(budget) is not int or budget <= 0:
        raise Refused(f"{identity}: bad budget {budget!r}")
    if case is not None:
        digests, _ = stream_v61.regenerate(case, batch_size, seed, budget, checkout=checkout)
        method = "stream_v61.regenerate+fold (api_vectors._target)"
    elif line1d is not None:
        import line1d_v7
        digests = line1d_v7.digests(line1d, budget, batch_size=batch_size, seed=seed, checkout=checkout, source=source)
        method = f"line1d_v7.digests({line1d}) in a fresh process + stream_v61.fold (host sample)"
    elif sampler is not None:
        _, st = stream_v61.host(checkout)
        digests = regenerate_sampler(sampler, batch_size, seed, budget, state_digest=st.state_digest)
        method = "regenerate_sampler+stream_v61.fold (host sample)"
    else:
        raise Refused(f"{identity}: no stream source wired ({SOURCES.get(identity)})")
    if len(digests) != budget:
        raise Refused(f"{identity}: regenerated {len(digests)} != budget {budget}")
    chain = prefix_chain(digests)
    if chain[-1] != stream_v61.fold(digests):
        raise Refused(f"{identity}: prefix chain does not end at stream_v61.fold")
    return dict(update_budget=budget, batch_sequence_sha256=chain[-1], prefix_chain=chain, method=method,
                batch_size=batch_size, seed=seed)


def prefix_chain(digests):
    """Running batch-sequence hash after each update (h0 = sha256(b"toy-batches-v2"); h_k = sha256(h_k-1 || d_k)),
    so a DIVERGED cell's consumed prefix can be checked at its completed_updates."""
    h, out = hashlib.sha256(b"toy-batches-v2").hexdigest(), []
    for d in digests:
        h = hashlib.sha256(bytes.fromhex(h) + bytes.fromhex(d)).hexdigest()
        out.append(h)
    return out


def api_vectors_case(master_case, checkout=L.CHECKOUT):
    """The checkout's case dict for a VectorFixture identity (api_vectors registry, or api_gaussian1d for G1D, whose
    fixture subclasses VectorFixture and keeps its step/_target)."""
    av, _ = stream_v61.host(checkout)
    if master_case == "api-gaussian1d-acquisition":
        from benchmarks.toy_audit import api_gaussian1d
        if Path(api_gaussian1d.__file__).resolve() != (Path(checkout) / "benchmarks/toy_audit/api_gaussian1d.py").resolve():
            raise Refused("api_gaussian1d not imported from the checkout")
        return api_gaussian1d.list_cases()[0]
    return av._registry()[master_case]


# ---------------------------------------------------------------- labels
def cell_facts(cell_dir):
    """Stream and recipe facts of a run from its host receipt (never a reference source except the step-B control's
    initial-model digests)."""
    rc = json.loads((Path(cell_dir) / "host" / "receipt.json").read_text())
    rep = rc.get("reproducibility") or {}
    recipe = rc.get("recipe") if isinstance(rc.get("recipe"), dict) else {}
    return dict(completed_updates=rc.get("completed_updates"), batch_sequence_sha256=rep.get("batch_sequence_sha256"),
                initial_models=rep.get("initial_models"), seed=rc.get("seed"), recipe_name=recipe.get("name"),
                recipe_batch_size=recipe.get("batch_size"),
                recipe_core_sha256=RV.core_sha256(recipe) if recipe else None)


def label(facts, ref, *, consumption_problems=(), diverged=False):
    """(label, problems) of one cell against its fixed-budget reference. BLOCKED > INVALID > INCOMPLETE > OK. A
    DIVERGED cell (``diverged``) is checked on its consumed prefix: hash == reference chain at completed_updates."""
    if consumption_problems:
        return BLOCKED, [f"batch consumption changed: {list(consumption_problems)}"]
    probs = []
    for k, fk in (("batch_size", "recipe_batch_size"), ("seed", "seed")):
        if k in ref:
            if facts.get(fk) is None:
                probs.append(f"host receipt has no {fk}")
            elif facts[fk] != ref[k]:
                return BLOCKED, [f"run consumed {fk} {facts[fk]!r} != frozen {ref[k]!r}"]
    if ref.get("initial_models") is None:
        probs.append("reference carries no initial-model digests")
    elif _canon(facts.get("initial_models")) != _canon(ref["initial_models"]):
        probs.append("initial_models missing or different from the reference (v6 exact equality)")
    n, h = facts.get("completed_updates"), facts.get("batch_sequence_sha256")
    if diverged:
        chain = ref.get("prefix_chain") or []
        if type(n) is not int or not 0 < n <= ref["update_budget"] or len(chain) < n:
            probs.append(f"DIVERGED at {n!r}: no reference prefix to check")
        elif not h or h != chain[n - 1]:
            probs.append(f"DIVERGED cell's consumed prefix ({n} updates) differs from the reference")
        return (INVALID, probs) if probs else (OK, [])
    if probs:
        return INVALID, probs
    if type(n) is not int or n != ref["update_budget"]:
        return INCOMPLETE, [f"completed_updates {n!r} != update_budget {ref['update_budget']}"]
    if not h or h != ref.get("batch_sequence_sha256"):
        return INVALID, ["batch_sequence_sha256 missing or unequal to the fixed-budget reference"]
    return OK, []


def consumption_problems(resolved, r4_resolved, delta, cases, contract):
    """Step C, per identity: {identity: [problems]} for one recipe (candidate or r4). Uses the census-resolved recipe
    dict: a delta touching a consumption key, a consumption key (batch/seed/iterator/sampling, not host-owned) that
    differs from r4's, or a card whose batch_size/seed differ from the R0 stream contract -> BLOCKED."""
    base = [f"delta touches {k}" for k in (delta or {}) if any(p in k.lower() for p in RV.CONSUMPTION_PATTERNS)]
    keys = sorted(set(RV.consumption_keys(resolved)) | set(RV.consumption_keys(r4_resolved)))
    base += [f"{k} {resolved.get(k)!r} != r4 {r4_resolved.get(k)!r}" for k in keys
             if k not in RV.HOST_KEYS and resolved.get(k) != r4_resolved.get(k)]
    out = {}
    for ident, case in cases.items():
        c = contract.get(ident) or {}
        p = list(base)
        if case.get("batch_size") != c.get("batch_size"):
            p.append(f"card batch_size {case.get('batch_size')} != R0 {c.get('batch_size')}")
        if case.get("protocol_seed", 0) != c.get("seed"):
            p.append(f"card seed {case.get('protocol_seed', 0)} != R0 {c.get('seed')}")
        out[ident] = p
    return out


def step_b_control(refs, controls):
    """{identity: {label, problems}}; any label != OK means step B is BLOCKED. ``controls``: {identity: facts of a
    COMPLETE run} (archived COMPLETE cells or a synthetic host in tests)."""
    out = {}
    for ident, ref in refs.items():
        if ident not in controls:
            out[ident] = dict(label=BLOCKED, problems=["no COMPLETE-run control"])
            continue
        lab, probs = label(controls[ident], ref)
        out[ident] = dict(label=lab if lab == OK else BLOCKED, cell_label=lab, problems=probs)
    return out

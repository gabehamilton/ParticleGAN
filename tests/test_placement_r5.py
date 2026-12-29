"""Placement r5-r8: 1-D gap levels (placement_gap_levels), the prior and fit lr horizon caps (prior_lr_horizon_cap,
placement_lr_horizon_cap) and the best-iterate fit (placement_keep_best). Declared deltas: r5 = r4 + gap levels and
both caps at 950; r6 = r5 + keep-best; r7 = r4 + gap levels and keep-best; r8 = r7 + the prior cap at 950.

CPU, seed 0, synthetic fixture laws only; nothing here is scored or tuned."""
import hashlib
import json
import math

import numpy as np
import pytest
import torch

from particlegan import Recipe, get_recipe
from particlegan.placement import PlacementTable
from particlegan.recipes import NetworkLRTransition, learning_rate_scale, learning_rate_scales, placement_lr_scale
from placement_support import PRESET, PRESET_R4, PRESETS_R5_R8, accepted_names, build, digest, update_batches

R5, R6, R7, R8 = PRESETS_R5_R8
CAP = 950
DELTAS = {R5: (PRESET_R4, {"placement_gap_levels": True, "prior_lr_horizon_cap": CAP, "placement_lr_horizon_cap": CAP}),
          R6: (R5, {"placement_keep_best": True}),
          R7: (PRESET_R4, {"placement_gap_levels": True, "placement_keep_best": True}),
          R8: (R7, {"prior_lr_horizon_cap": CAP})}
R4_SHA256 = "a4b7500d7000692324d7bbdbdedc1e53b3a584a856b7f2e44d65d5c873100990"
# sha256 of the canonical JSON {name: get_recipe(name).to_dict()} over the 51 names of 4e86fdbb2.
BASE_NAMES_SHA256 = "0965649ace85801ed88e12524be5a38073d83854b4fd242635ad8714650db2b6"
FAST = dict(placement_memory=150, placement_fit_steps=2)


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _packet(name, **options):
    return json.loads(json.dumps(get_recipe(name, **options).to_dict()))


# ------------------------------------------------------------------ 1. presets and validation
def test_presets_are_their_parents_plus_the_declared_deltas_only():
    for name, (parent, delta) in DELTAS.items():
        a, b = _packet(parent), _packet(name)
        assert {key: b.get(key) for key in a.keys() | b.keys() if a.get(key) != b.get(key)} == {"name": name, **delta}
        recipe = get_recipe(name)
        assert Recipe.from_dict(recipe.to_dict()) == recipe


def test_every_pre_existing_preset_is_unchanged():
    names = [name for name in accepted_names() if name not in PRESETS_R5_R8]
    assert len(names) == 51 and set(accepted_names()) - set(names) == set(PRESETS_R5_R8)
    packets = {name: _packet(name) for name in names}
    assert _sha(packets[PRESET_R4]) == R4_SHA256 and _sha(packets) == BASE_NAMES_SHA256


def test_unsupported_values_and_combinations_are_refused():
    for key in ("prior_lr_horizon_cap", "placement_lr_horizon_cap"):
        for bad in (0, -1, 950.0, True):
            with pytest.raises(ValueError, match=f"{key} must be a positive integer or None"):
                get_recipe(PRESET_R4, **{key: bad})
        with pytest.raises(ValueError, match=f"{key} requires the scheduled cosine LR"):
            get_recipe(PRESET, lr_schedule="constant", **{key: CAP})
        with pytest.raises(ValueError, match=f"{key} requires the scheduled cosine LR"):
            get_recipe("e22", **{key: CAP})  # a continuous_policy preset
    for key in ("placement_gap_levels", "placement_keep_best"):
        for bad in (1, 0, None, "yes"):
            with pytest.raises(ValueError, match=f"{key} must be a boolean"):
                get_recipe(PRESET_R4, **{key: bad})
    with pytest.raises(ValueError, match="placement_gap_levels requires placement mode"):
        get_recipe("t4_nash_v3", placement_gap_levels=True)
    for key, value in (("placement_keep_best", True), ("placement_lr_horizon_cap", CAP)):
        with pytest.raises(ValueError, match=f"{key} requires fit mode"):
            get_recipe(PRESET, placement_lr=0.0, placement_fit_steps=1, **{key: value})
    get_recipe("t4_nash_v3", prior_lr_horizon_cap=CAP)  # a base-schedule field: no placement needed


# ------------------------------------------------------------------ 2. gap levels
def _table(rows, *batches, gap=True, dim=1):
    """A table of ``rows`` rows after one update per batch of 1-D values (or (N, dim) rows)."""
    table = PlacementTable(rows=0, memory=512, directions=8, bins=8192, inner_steps=2, sliced_step=1., radial_step=1.,
                           anchors=4, radial_scale=2., shifts=2, shift_rows=512, gap_levels=gap,
                           generator=torch.Generator().manual_seed(0))
    current = torch.linspace(-1, 1, rows * dim, dtype=torch.float64).view(rows, dim)
    for batch in batches:
        table.update([torch.as_tensor(batch, dtype=torch.float64).view(-1, dim)], current)
    return table


def _blocks(*blocks):
    """Midpoint lattices of ``count`` values on [start, start + 1]."""
    return torch.cat([start + (torch.arange(count, dtype=torch.float64) + .5) / count for start, count in blocks])


def _oracle(x, sd, n):
    """The reference rule on sorted points: segment edges (rows seen) and largest-remainder rows (exact integers)."""
    N = len(x)
    k = math.ceil(.5 * N / n)
    w = x[k:] - x[:-k]
    long = np.where(w > .1 * sd)[0]
    edges = [0]
    for g in np.split(long, np.where(np.diff(long) > k)[0] + 1) if len(long) else ():
        j = g[np.argmax(w[g])]
        left = int(j + np.argmax(np.diff(x[j:j + k + 1])) + 1)
        if left >= 8 * N / n and N - left >= 8 * N / n:
            edges.append(left)
    mass = np.diff([*edges, N]) * n
    rows = np.maximum(mass // N, 1)
    rows[np.argsort(-(mass - rows * N), kind="stable")[:n - rows.sum()]] += 1
    return [*edges, N], rows.tolist()


@pytest.mark.parametrize("law", ["normal", "uniform", "exponential", "overlapping"])
def test_no_cut_on_one_mode_keeps_the_default_levels_bit_for_bit(law):
    rng = np.random.default_rng(0)
    draw = {"normal": lambda: rng.normal(2, .5, 6400), "uniform": lambda: rng.uniform(0, 1, 6400),
            "exponential": lambda: rng.exponential(1, 6400),
            "overlapping": lambda: rng.normal(rng.choice([-1., 1.], 6400), .7)}[law]
    batches = [draw() for _ in range(3)]
    on, off = _table(64, *batches), _table(64, *batches, gap=False)
    assert on.allocation.tolist() == [64] and on._gap_levels() is None
    assert torch.equal(on.table, off.table) and torch.equal(on.hist, off.hist)


def test_separated_modes_get_whole_rows_and_their_own_midpoint_levels():
    counts, starts = (1250, 3250, 1900), (0., 3., 5.)  # 12.5, 32.5 and 19 rows of mass: the tie goes left
    x = _blocks(*zip(starts, counts))
    on, off = _table(64, x), _table(64, x, gap=False)
    assert on._segments().tolist() == [0, 1250, 4500, 6400] and on.allocation.tolist() == [13, 32, 19]
    mid = [(torch.arange(k, dtype=torch.float64) + .5) / k for k in (13, 32, 19)]
    a, b = torch.tensor([0, 1250, 4500]) / 6400., torch.tensor([1250, 4500, 6400]) / 6400.
    levels = torch.cat([lo + m * (hi - lo) for m, lo, hi in zip(mid, a.double(), b.double())])
    assert torch.allclose(on._gap_levels(), levels, rtol=0, atol=1e-15)
    placed = torch.cat([start + m for start, m in zip(starts, mid)])
    resolution = 1 / 1250 + float(on.width[0])
    assert (on.table.flatten().sort().values - placed).abs().max() < resolution
    assert (off.table.flatten().sort().values - placed).abs().max() > 5 * resolution  # control: the default levels


def test_gap_rule_matches_the_reference_simulation_on_random_mixtures():
    rng, n, raw_differs, segments = np.random.default_rng(0), 256, 0, set()
    for trial in range(300):
        m = rng.integers(1, 6)
        sd = np.exp(rng.uniform(math.log(.02), math.log(.6), m)) * (trial % 8 > 0)  # every eighth law: atoms
        c = rng.choice(m, int(rng.choice([256, 700, 2560, 20000])), p=rng.dirichlet(np.full(m, 3.)))
        x = np.sort(rng.uniform(-3, 3, m)[c] + sd[c] * rng.standard_normal(len(c)))
        if x[0] == x[-1]:
            continue
        table = _table(n, x)
        edges, rows, scale = table._segments().long().tolist(), table.allocation.tolist(), math.sqrt(table.variance())
        # Exactly the reference rule on the binned rows; on the raw rows the same up to the bin width.
        binned = np.repeat(np.arange(table.bins), table.hist[0].long().numpy())
        assert (edges, rows) == _oracle(binned, scale / float(table.width[0]), n)
        raw_edges, raw_rows = _oracle(x, scale, n)
        raw_differs += (len(edges) != len(raw_edges)
                        or max(abs(a - b) for a, b in zip(edges, raw_edges)) > .5 * len(x) / n
                        or max(abs(a - b) for a, b in zip(rows, raw_rows)) > 1)
        segments.add(len(rows))
    assert raw_differs <= 3 and segments >= {1, 2, 3, 4, 5}


def test_allocation_is_kept_until_a_full_row_or_the_segment_count_changes():
    def alone(first):  # the allocation a table without history gives the same rows
        return _table(64, _blocks((0., first), (3., 320))).allocation.tolist()

    table = _table(64, _blocks((0., 320), (3., 320)))
    assert table.allocation.tolist() == [32, 32]
    more = lambda *blocks: table.update([_blocks(*blocks)[:, None]], table.table)
    more((0., 20))  # 340 of 660: 32.97 rows, less than one off
    assert table.allocation.tolist() == [32, 32] and alone(340) == [33, 31]
    more((0., 1))  # 341 of 661: 33.02 rows
    assert table.allocation.tolist() == [33, 31]
    more((6., 120))  # a third segment: 341, 320 and 120 of 781
    assert table._segments().tolist() == [0, 341, 661, 781] and table.allocation.tolist() == [28, 26, 10]


@pytest.mark.parametrize("edges, rows", [([0, 3170, 3200, 6400], [31, 1, 32]), ([0, 30, 60, 6400], [1, 1, 62])])
def test_a_segment_never_gets_zero_rows(edges, rows):
    table = _table(64, _blocks((0., 640)))
    table._segments = lambda: torch.tensor(edges, dtype=torch.float64)
    levels = table._gap_levels()
    assert table.allocation.tolist() == rows and len(levels) == 64 and bool((levels.diff() > 0).all())


def test_gap_levels_are_inert_in_two_dimensions():
    x = torch.cat([torch.randn(400, 2, generator=torch.Generator().manual_seed(1)) * .05 + c for c in (-2, 0, 3)])
    on, off = _table(64, x, dim=2), _table(64, x, dim=2, gap=False)
    assert torch.equal(on.table, off.table) and on.allocation.tolist() == [64]


# ------------------------------------------------------------------ 3. lr caps
@pytest.mark.parametrize("total", [1000, 1200, 7000, CAP, 16])
def test_caps_anneal_the_prior_and_fit_lrs_exactly_as_the_network_lr(total):
    r4 = get_recipe(PRESET_R4, total_steps=total)
    capped = [learning_rate_scale(k, min(total, CAP), .6, .01) for k in range(total + 1)]
    full = [learning_rate_scale(k, total, .6, .01) for k in range(total + 1)]
    for name in PRESETS_R5_R8:
        recipe = get_recipe(name, total_steps=total)
        network, prior = zip(*(learning_rate_scales(k, recipe) for k in range(total + 1)))
        assert list(network) == [learning_rate_scales(k, r4)[0] for k in range(total + 1)] == capped
        assert list(prior) == (full if name == R7 else capped)
        assert [placement_lr_scale(recipe, k) for k in range(total + 1)] == (capped if name in (R5, R6) else full)
    # A caller-marked network transition leaves the prior on its own (capped) schedule.
    k = min(total, CAP)
    assert learning_rate_scales(k, get_recipe(R5, total_steps=total), network_transition=NetworkLRTransition(5)) == (1., .01)


@pytest.mark.parametrize("host", ("particle2d", "line1d"))
@pytest.mark.parametrize("name", PRESETS_R5_R8)
def test_the_caps_reach_the_applied_group_lrs_at_the_dev_budget(host, name):
    """As in test_placement_r4: each fresh trainer's clock is set to k; only the lrs applied by that update count."""
    total, prior_cap, fit_cap = 1200, None if name == R7 else CAP, CAP if name in (R5, R6) else None
    for k in (0, 570, 571, CAP - 1, CAP, total - 1):
        torch.manual_seed(0)
        trainer = build(name, host, total_steps=total, **FAST)
        trainer.completed_steps = k
        real, real_g = update_batches(host, 0)
        trainer.step(real, generator_real=real_g)
        scale = {"table": learning_rate_scale(k, prior_cap or total, .6, .01)}
        network = learning_rate_scale(k, CAP, .6, .01)
        groups = [(g["lr"], rate, role) for opt, rates, roles in zip(
            trainer.policy.optimizers, trainer.policy.initial_lrs, trainer.policy.roles)
            for g, rate, role in zip(opt.param_groups, rates, roles)]
        assert {"table", "generator", "critic"} <= {role for _, _, role in groups}
        assert [lr for lr, _, _ in groups] == [rate * scale.get(role, network) for _, rate, role in groups]
        fit = trainer._placement_opt.param_groups[0]["lr"]
        assert fit == 1e-2 * learning_rate_scale(k, fit_cap or total, .6, .01)
        if name in (R5, R6):  # every lr is at its peak through k = 570 and at 1% from k = 950
            assert (fit == 1e-2) == (scale["table"] == 1) == (network == 1) == (k <= 570)
            assert (fit == 1e-4) == (scale["table"] == .01) == (network == .01) == (k >= CAP)


# ------------------------------------------------------------------ 4. keep-best
def _watch(trainer, value=lambda term: term):
    """Record the term and the fit parameters at every evaluation of the next fits."""
    params, seen, error = trainer._placement_opt.param_groups[0]["params"], [], trainer._placement_error

    def recorded(generated, target):
        term = value(error(generated, target))
        seen.append((float(term), [p.detach().clone() for p in params]))
        return term

    trainer._placement_error = recorded
    return params, seen, error


def _term(trainer, error):
    with torch.no_grad():
        generated = trainer.G(trainer._placement_codes()[1])
        return float(error(generated, trainer._placement.table.to(generated.dtype)))


@pytest.mark.parametrize("host", ("particle2d", "mog1d", "line1d"))
@pytest.mark.parametrize("lr", (1e-2, 1.0))
def test_keep_best_restores_the_iterate_of_lowest_term(host, lr):
    trainer = build(R6, host, total_steps=16, placement_memory=150, placement_fit_steps=5, placement_lr=lr)
    params, seen, error = _watch(trainer)
    winners = []
    for update in range(16):
        seen.clear()
        real, real_g = update_batches(host, update)
        result = trainer.step(real, generator_real=real_g)
        terms = [term for term, _ in seen]
        best = terms.index(min(terms))
        winners.append(best)
        assert len(terms) == 6 and float(result["placement"]) == terms[0]
        assert all(torch.equal(p, q) for p, q in zip(params, seen[best][1]))
        assert _term(trainer, error) == pytest.approx(terms[best], rel=1e-6) and terms[best] <= terms[0]
        assert {float(s["step"]) for s in trainer._placement_opt.state_dict()["state"].values()} == {5. * (update + 1)}
    assert (0 in winners) if lr == 1.0 else (max(winners) > 0)  # a fit that only overshoots returns to its start


def test_keep_best_leaves_the_adam_state_as_run_and_ties_to_the_earliest():
    def one(name, value=lambda term: term):
        torch.manual_seed(0)
        trainer = build(name, "line1d", total_steps=16, placement_memory=150, placement_lr=1.0)
        params, seen, _ = _watch(trainer, value)
        real, real_g = update_batches("line1d", 0)
        trainer.step(real, generator_real=real_g)
        return trainer, params, seen

    (r5, last, _), (r6, kept, _) = one(R5), one(R6)
    assert digest(r5._placement_opt.state_dict()) == digest(r6._placement_opt.state_dict())
    assert not all(torch.equal(p, q) for p, q in zip(last, kept))
    _, params, seen = one(R6, lambda term: term - term.detach())  # value 0 at every iterate, real gradients
    assert {term for term, _ in seen} == {0.} and not torch.equal(seen[0][1][0], seen[-1][1][0])
    assert all(torch.equal(p, q) for p, q in zip(params, seen[0][1]))


# ------------------------------------------------------------------ 5. checkpoints
def _three_modes(update):
    """1-D batches of three separated modes; from update 900 on only the first one, so its mass grows."""
    g = torch.Generator().manual_seed(7000 + update)
    mode = torch.multinomial(torch.tensor([.5, .2, .3] if update < 900 else [1., 0., 0.]), 64, True, generator=g)
    x = torch.tensor([-2., 0., 1.5])[mode] + .1 * torch.randn(64, generator=g)
    return x[:32, None], x[32:, None]


@pytest.mark.parametrize("name", (R5, R6))
def test_exact_continuation_across_update_950_and_an_allocation_change(name):
    def fresh():
        return build(name, "line1d", total_steps=1000, **FAST)

    def advance(trainer, update):
        real, real_g = _three_modes(update)
        return trainer.step(real, generator_real=real_g)

    trainer, end = fresh(), 975
    states, results, allocations = {}, [], []
    for update in range(end):
        if update >= 930:
            states[update] = trainer.state_dict()
        results.append(advance(trainer, update))
        allocations.append(trainer._placement.allocation.tolist())
    changes = [u for u in range(931, end) if allocations[u] != allocations[u - 1]]
    assert changes and all(len(rows) == 3 for rows in allocations[930:])
    for split in sorted({changes[0], changes[0] + 1, CAP - 1, CAP, CAP + 1}):
        restored = fresh()
        restored.load_state_dict(states[split])
        assert restored._placement.allocation.tolist() == allocations[split - 1]
        assert digest([advance(restored, update) for update in range(split, end)]) == digest(results[split:])
        assert digest(restored.state_dict()) == digest(trainer.state_dict())


def test_gap_level_packets_are_schema_3_and_each_schema_refuses_the_other():
    x = _blocks((0., 640), (3., 640))
    on, off = _table(64, x), _table(64, x, gap=False)
    new, old = on.state_dict(), off.state_dict()
    assert (new["schema"], old["schema"]) == (3, 2) and set(new) - set(old) == {"allocation"}
    assert new["allocation"].tolist() == [32, 32]
    for table, state in ((on, old), (off, new), (_table(64), _table(64, gap=False).state_dict()),
                         (_table(64, gap=False), _table(64).state_dict()), (on, {**new, "schema": 2}),
                         (on, {k: v for k, v in new.items() if k != "allocation"})):
        with pytest.raises(ValueError, match="invalid placement checkpoint state"):
            table.check_state(state)
    for bad in ([32, 31], [64, 0], [65, -1], [], [32., 32.], [[32, 32]]):
        with pytest.raises(ValueError, match="invalid placement allocation"):
            on.check_state({**new, "allocation": torch.tensor(bad)})
    restored = _table(64)
    restored.load_state_dict(new)
    assert digest(restored.state_dict()) == digest(new)


def test_trainer_packets_follow_the_flag_and_the_recipes_do_not_mix():
    states = {}
    for name in (PRESET_R4, R5):
        trainer = build(name, "line1d", total_steps=16, **FAST)
        assert trainer.state_dict()["placement"]["schema"] == (2 if name == PRESET_R4 else 3)
        real, real_g = _three_modes(0)
        trainer.step(real, generator_real=real_g)
        states[name] = trainer.state_dict()
        assert ("allocation" in states[name]["placement"]) == (name == R5)
    for name, other in ((PRESET_R4, R5), (R5, PRESET_R4)):
        with pytest.raises(ValueError, match="recipe does not match"):
            build(name, "line1d", total_steps=16, **FAST).load_state_dict(states[other])
        with pytest.raises(ValueError, match="invalid placement checkpoint state"):
            build(name, "line1d", total_steps=16, **FAST).load_state_dict(
                {**states[name], "placement": states[other]["placement"]})

"""t4_nash_v3_placement_r4: r3 with the G/D anneal horizon capped at 950 updates. Declared delta vs
t4_nash_v3_placement_r3: network_lr_horizon_cap None -> 950 (G and D anneal over min(total_steps, 950) and hold at
1%; the prior keeps r3's full-budget cosine). A base-schedule change, not a placement revision.

CPU, seed 0, synthetic fixture laws only; nothing here is scored or tuned."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import torch

from particlegan import Recipe, get_recipe
from particlegan.recipes import learning_rate_scale, learning_rate_scales, placement_lr_scale
from placement_support import (FLAG_ON_HOSTS, PRESET, PRESET_R3, PRESET_R4, PRESET_V2, PRESETS_R5_R8, accepted_names, build,
                               digest, update_batches)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("fixtures") / "placement"
CAP = 950
R4_DELTA = {"network_lr_horizon_cap": CAP}
R3_DELTA = {"lr_floor": 0.01, "network_lr_floor": 0.01}
# sha256 of the canonical JSON {name: get_recipe(name).to_dict()} over 50 names: the 47 of master
# 0.20.1 (fc2311d77) and, from 090cfb28b, the parent, v2 and r3 presets; and of the parent, v2 and r3 packets alone.
BASE_NAMES_SHA256 = "d7c6ab1a25fbad280d57fd9441bdd5673d787d7c916d230f6fd39837eddd0155"
BASE_PACKETS_SHA256 = {PRESET: "6572e27f89ac38146d779c4a3cc2c7b68d31cb8fc988a600970d12159a4add00",
                       PRESET_V2: "bbd4d76c4b4a7469d6849c9508a003d2b9912b39a12f7078a97b7769a193f252",
                       PRESET_R3: "6c60c25c2622a30738ada2d02109e09031439a9acc61ee7831acdff815bb3e84"}
# Short runs exercise a cap below the budget through an explicit override of the preset's cap (950 >= 16 is inert).
TOTAL, SHORT_CAP = 16, 10
NET_FIRST_ANNEALED = 7  # .6 * 10 = 6: G/D at peak lr for k <= 6
NET_AT_FLOOR = 10  # G/D reach .01 at k = 10 and hold
PRIOR_FIRST_ANNEALED = 10  # .6 * 16 = 9.6: the prior is at peak lr for k <= 9, as in r3
FAST = dict(placement_memory=150, placement_fit_steps=2)


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _packet(name, **options):
    return json.loads(json.dumps(get_recipe(name, **options).to_dict()))


def _changed(a, b):
    return {key for key in a.keys() | b.keys() if a.get(key) != b.get(key)}


# ------------------------------------------------------------------ 1. declared delta
def test_r4_is_r3_plus_the_network_horizon_cap_only():
    parent, r3, r4 = _packet(PRESET), _packet(PRESET_R3), _packet(PRESET_R4)
    assert _changed(r3, r4) == {"name", *R4_DELTA} and r4["network_lr_horizon_cap"] == CAP
    assert r4["name"] == PRESET_R4 and r3["network_lr_horizon_cap"] is None
    assert _changed(parent, r4) == {"name", *R3_DELTA, *R4_DELTA}
    recipe = get_recipe(PRESET_R4)
    # Not a placement revision: no hold, no centring, the parent's fit settings.
    assert recipe.placement_lr_hold == 0.0 and recipe.placement_radial_centred is False
    assert (recipe.placement_weight, recipe.placement_lr, recipe.placement_lr_floor, recipe.placement_fit_steps) \
        == (1000.0, 1e-2, .01, 16)
    assert (recipe.lr_schedule, recipe.lr_anneal_start, recipe.lr_floor, recipe.resolved_network_lr_floor) \
        == ("cosine", .6, .01, .01)


def test_r4_delta_holds_under_the_frozen_v4_task_options():
    frozen = json.loads((FIXTURES / "v4_resolved_recipes.json").read_text())
    for row in frozen["tasks"].values():
        assert _packet(PRESET, **row["options"]) == row["recipe"]
        r3, r4 = _packet(PRESET_R3, **row["options"]), _packet(PRESET_R4, **row["options"])
        assert _changed(r3, r4) == {"name", *R4_DELTA} and r4["network_lr_horizon_cap"] == CAP


# ------------------------------------------------------------------ 2. every pre-existing preset unchanged
def test_every_pre_existing_preset_is_unchanged():
    names = [name for name in accepted_names() if name not in PRESETS_R5_R8]  # pinned in test_placement_r5.py
    assert len(names) == 51 and names.count(PRESET_R4) == 1
    packets = {name: _packet(name) for name in names if name != PRESET_R4}
    assert _sha(packets) == BASE_NAMES_SHA256
    assert {name: _sha(packets[name]) for name in BASE_PACKETS_SHA256} == BASE_PACKETS_SHA256


# ------------------------------------------------------------------ 3. validation accepts it
def test_recipe_validation_accepts_r4():
    frozen = json.loads((FIXTURES / "v4_resolved_recipes.json").read_text())
    for options in ({}, *(row["options"] for row in frozen["tasks"].values())):
        recipe = get_recipe(PRESET_R4, **options)
        assert Recipe.from_dict(recipe.to_dict()) == recipe
    build(PRESET_R4, "particle2d", total_steps=TOTAL, **FAST)  # GANTrainer accepts it on a placement host
    for bad in (0, -1, 950.0, True):
        with pytest.raises(ValueError, match="network_lr_horizon_cap"):
            get_recipe(PRESET_R4, network_lr_horizon_cap=bad)
    with pytest.raises(ValueError, match="horizon cap"):  # the cap needs the cosine schedule
        get_recipe(PRESET_R4, lr_schedule="constant")


# ------------------------------------------------------------------ 4. schedule (the library's own functions)
def test_network_anneal_boundaries_at_the_cap():
    assert learning_rate_scale(570, CAP, .6, .01) == 1.0 and learning_rate_scale(571, CAP, .6, .01) < 1.0
    assert learning_rate_scale(CAP, CAP, .6, .01) == .01


@pytest.mark.parametrize("total, prior_last_full", [(1200, 720), (1000, 600), (7000, 4200)])
def test_network_follows_the_capped_horizon_and_the_prior_the_full_budget(total, prior_last_full):
    r4, r3 = get_recipe(PRESET_R4, total_steps=total), get_recipe(PRESET_R3, total_steps=total)
    scales = [learning_rate_scales(k, r4) for k in range(total + 1)]
    network, prior = [n for n, _ in scales], [p for _, p in scales]
    assert network == [learning_rate_scale(k, min(total, CAP), .6, .01) for k in range(total + 1)]
    assert prior == [learning_rate_scale(k, total, .6, .01) for k in range(total + 1)]
    assert prior == [p for _, p in (learning_rate_scales(k, r3) for k in range(total + 1))]  # r3's prior
    assert all(n == 1.0 for n in network[:571]) and network[571] < 1.0
    assert all(a > b for a, b in zip(network[570:CAP + 1], network[571:CAP + 1])) and min(network[:CAP]) > .01
    assert all(n == .01 for n in network[CAP:])  # held at 1% from update 951 (k = 950) on
    assert all(p == 1.0 for p in prior[:prior_last_full + 1]) and prior[prior_last_full + 1] < 1.0
    assert prior[total] == .01
    # The placement fit schedule is r3's (the parent's: no hold; not a placement revision).
    assert all(placement_lr_scale(r4, k) == placement_lr_scale(r3, k) for k in range(total + 1))


@pytest.mark.parametrize("total", [CAP, TOTAL])
def test_the_cap_is_inert_when_total_steps_is_at_most_950(total):
    r4, r3 = get_recipe(PRESET_R4, total_steps=total), get_recipe(PRESET_R3, total_steps=total)
    assert [learning_rate_scales(k, r4) for k in range(total + 1)] == \
        [learning_rate_scales(k, r3) for k in range(total + 1)]


# ------------------------------------------------------------------ 5. real training with a cap below the budget
def _lockstep(host, arms):
    """arms: {label: (preset, overrides)}; one 16-update seed-0 run per arm on identical batches."""
    torch.manual_seed(0)  # trainer state carries the global CPU RNG, as in placement_support.run
    trainers = {label: build(name, host, total_steps=TOTAL, **FAST, **overrides)
                for label, (name, overrides) in arms.items()}
    rows = {label: [] for label in arms}
    for update in range(TOTAL):
        real, real_g = update_batches(host, update)
        for label, trainer in trainers.items():
            result = trainer.step(real, generator_real=real_g)
            state = trainer.state_dict()
            state.pop("recipe")  # the recipe packet differs by construction (name and the cap)
            rows[label].append({
                "state": digest(state), "result": digest(result),
                "fit_lr": trainer._placement_opt.param_groups[0]["lr"],
                "lrs": [g["lr"] for opt in trainer.policy.optimizers for g in opt.param_groups]})
    return trainers, rows


@pytest.mark.parametrize("host", FLAG_ON_HOSTS)
def test_capped_run_applies_the_capped_network_and_full_prior_schedules_then_leaves_r3(host):
    trainers, rows = _lockstep(host, {"r3": (PRESET_R3, {}),
                                      "r4": (PRESET_R4, {"network_lr_horizon_cap": SHORT_CAP})})
    r3, r4 = rows["r3"], rows["r4"]
    policy = trainers["r4"].policy
    initial = [rate for rates in policy.initial_lrs for rate in rates]
    roles = [role for row in policy.roles for role in row]
    assert [rate for rates in trainers["r3"].policy.initial_lrs for rate in rates] == initial
    assert "table" in roles and {"generator", "critic"} <= set(roles)
    # Applied lrs per group: the prior (table) row on the full budget, every G/D row on the capped horizon.
    assert [row["lrs"] for row in r4] == [
        [rate * learning_rate_scale(k, TOTAL if role == "table" else SHORT_CAP, .6, .01)
         for rate, role in zip(initial, roles)] for k in range(TOTAL)]
    net = [row["lrs"][roles.index("generator")] / initial[roles.index("generator")] for row in r4]
    prior = [row["lrs"][roles.index("table")] / initial[roles.index("table")] for row in r4]
    assert net[NET_FIRST_ANNEALED - 1] == 1.0 and net[NET_FIRST_ANNEALED] < 1.0
    assert all(scale == .01 for scale in net[NET_AT_FLOOR:])
    assert prior[PRIOR_FIRST_ANNEALED - 1] == 1.0 and prior[PRIOR_FIRST_ANNEALED] < 1.0
    assert [row["fit_lr"] for row in r4] == [row["fit_lr"] for row in r3]
    # Byte-identical to r3 through the last full-lr update (0-6); different from the first G/D-annealed update on.
    assert [a["state"] == b["state"] for a, b in zip(r3, r4)] == \
        [True] * NET_FIRST_ANNEALED + [False] * (TOTAL - NET_FIRST_ANNEALED)
    assert [a["result"] for a in r3[:NET_FIRST_ANNEALED]] == [b["result"] for b in r4[:NET_FIRST_ANNEALED]]
    assert any(a["result"] != b["result"] for a, b in zip(r3[NET_FIRST_ANNEALED:], r4[NET_FIRST_ANNEALED:]))


@pytest.mark.parametrize("host", FLAG_ON_HOSTS)
@pytest.mark.parametrize("total, prior_last_full", [(1200, 720), (1000, 600)])
def test_the_preset_cap_reaches_the_applied_group_lrs_at_the_dev_budgets(host, total, prior_last_full):
    """The preset's own cap (950) at the 1200/1000-update budgets, through GANTrainer.step -> UpdatePolicy.begin_step
    -> the recipe schedule hook, without running 1200 updates: each fresh trainer's clock is set to k (a test device;
    only the lrs applied by the one update that consumes k are asserted). G/D: initial x learning_rate_scale(k, 950);
    prior: initial x learning_rate_scale(k, total); every group equals r3's through k = 570, the prior always."""
    for k in (0, 570, 571, prior_last_full, prior_last_full + 1, CAP - 1, CAP, total - 1):
        applied = {}
        for name in (PRESET_R3, PRESET_R4):
            torch.manual_seed(0)
            trainer = build(name, host, total_steps=total, **FAST)
            trainer.completed_steps = k
            real, real_g = update_batches(host, 0)
            trainer.step(real, generator_real=real_g)
            assert trainer.completed_steps == k + 1
            applied[name] = [g["lr"] for opt in trainer.policy.optimizers for g in opt.param_groups]
        initial = [rate for rates in trainer.policy.initial_lrs for rate in rates]
        roles = [role for row in trainer.policy.roles for role in row]
        assert "table" in roles and {"generator", "critic"} <= set(roles)
        assert applied[PRESET_R4] == [rate * learning_rate_scale(k, total if role == "table" else CAP, .6, .01)
                                      for rate, role in zip(initial, roles)]
        same = [a == b for a, b in zip(applied[PRESET_R3], applied[PRESET_R4])]
        assert same == [role == "table" or k <= 570 for role in roles]


def test_r4_without_a_binding_cap_reproduces_r3_bit_for_bit():
    """Semantic control: the cap is the whole behavioural delta (cap None, or the preset's 950 >= 16 updates)."""
    assert _changed(_packet(PRESET_R3), _packet(PRESET_R4, network_lr_horizon_cap=None)) == {"name"}
    _, rows = _lockstep("particle2d", {"r3": (PRESET_R3, {}), "none": (PRESET_R4, {"network_lr_horizon_cap": None}),
                                       "preset": (PRESET_R4, {})})
    assert rows["none"] == rows["r3"] and rows["preset"] == rows["r3"]


# ------------------------------------------------------------------ 6. checkpoint continuation across the cap
SPLITS = (0, 6, 7, 9, 10, 11, 15)  # 6/7: G/D anneal start; 9/10: G/D reach the floor and the prior starts annealing

_FRESH = r"""
import json, sys, torch
from placement_support import PRESET_R4, build, digest, update_batches
host, folder, total, cap, splits = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), json.loads(sys.argv[5])
out = {}
for split in splits:
    trainer = build(PRESET_R4, host, total_steps=total, placement_memory=150, network_lr_horizon_cap=cap)
    trainer.load_state_dict(torch.load(f"{folder}/{split}.pt", weights_only=False))
    results = []
    for update in range(split, total):
        real, real_g = update_batches(host, update)
        results.append(trainer.step(real, generator_real=real_g))
    out[str(split)] = {"state": digest(trainer.state_dict()), "results": digest(results)}
print(json.dumps(out))
"""


def _fresh(*args, timeout=900):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "tests")])}
    done = subprocess.run([sys.executable, "-B", "-c", _FRESH, *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("host", FLAG_ON_HOSTS)
def test_r4_exact_continuation_in_a_fresh_process_across_the_network_anneal_and_cap_end(tmp_path, host):
    trainer = build(PRESET_R4, host, total_steps=TOTAL, placement_memory=150, network_lr_horizon_cap=SHORT_CAP)
    g = trainer.policy.roles[0].index("generator")
    results, net = [], []
    for update in range(TOTAL):
        if update in SPLITS:
            torch.save(trainer.state_dict(), tmp_path / f"{update}.pt")
        real, real_g = update_batches(host, update)
        results.append(trainer.step(real, generator_real=real_g))
        net.append(trainer.policy.opt_g.param_groups[g]["lr"] / trainer.policy.initial_lrs[0][g])
    assert net[NET_FIRST_ANNEALED - 1] == 1.0 and net[NET_FIRST_ANNEALED] < 1.0
    assert net[NET_AT_FLOOR - 1] > .01 and net[NET_AT_FLOOR] == .01
    expected = {str(s): {"state": digest(trainer.state_dict()), "results": digest(results[s:])} for s in SPLITS}
    assert _fresh(host, str(tmp_path), str(TOTAL), str(SHORT_CAP), json.dumps(SPLITS)) == expected


def test_checkpoint_recipe_check_binds_the_cap():
    """A capped r4 checkpoint is refused by a trainer whose cap differs, even under the same preset name, and by r3."""
    real, real_g = update_batches("particle2d", 0)
    trainer = build(PRESET_R4, "particle2d", total_steps=TOTAL, **FAST, network_lr_horizon_cap=SHORT_CAP)
    trainer.step(real, generator_real=real_g)
    state = trainer.state_dict()
    for cap in (None, CAP, SHORT_CAP + 1):
        with pytest.raises(ValueError, match="recipe does not match"):
            build(PRESET_R4, "particle2d", total_steps=TOTAL, **FAST, network_lr_horizon_cap=cap).load_state_dict(state)
    with pytest.raises(ValueError, match="recipe does not match"):
        build(PRESET_R3, "particle2d", total_steps=TOTAL, **FAST).load_state_dict(state)

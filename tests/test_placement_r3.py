"""t4_nash_v3_placement_r3: the dev arm BA as a declared preset. Declared delta vs t4_nash_v3_placement:
lr_floor and network_lr_floor 1.0 -> .01 (base G, D and prior lrs cosine-annealed from lr_anneal_start to 1%).
A base-schedule change, not a placement revision: the placement mechanism and its fit schedule are the parent's.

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
R3_DELTA = {"lr_floor": 0.01, "network_lr_floor": 0.01}
# sha256 of the canonical JSON {name: get_recipe(name).to_dict()} over 49 names: the 47 of master
# 0.20.1 (fc2311d77) and, from 090cfb28b, the parent and v2 presets; and of the parent and v2 packets alone.
BASE_NAMES_SHA256 = "65198610a03b92c313d861182a8bb32c97c13c03d61a8108f554b398ebb3177e"
BASE_PACKETS_SHA256 = {PRESET: "6572e27f89ac38146d779c4a3cc2c7b68d31cb8fc988a600970d12159a4add00",
                       PRESET_V2: "bbd4d76c4b4a7469d6849c9508a003d2b9912b39a12f7078a97b7769a193f252"}
TOTAL = 16  # anneal start .6 * 16 = 9.6: updates 0-9 run at the peak lr, update 10 is the first annealed one
FIRST_ANNEALED = 10
FAST = dict(placement_memory=150, placement_fit_steps=2)


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _packet(name, **options):
    return json.loads(json.dumps(get_recipe(name, **options).to_dict()))


def _changed(a, b):
    return {key for key in a.keys() | b.keys() if a.get(key) != b.get(key)}


# ------------------------------------------------------------------ 1. declared delta
def test_r3_is_the_parent_plus_the_two_floors_only():
    parent, r3 = _packet(PRESET), _packet(PRESET_R3)
    assert _changed(parent, r3) == {"name", *R3_DELTA}
    assert {key: r3[key] for key in R3_DELTA} == R3_DELTA
    assert r3["name"] == PRESET_R3 and parent["lr_floor"] == parent["network_lr_floor"] == 1.0
    recipe = get_recipe(PRESET_R3)
    # Not a placement revision: no hold, no centring, the parent's fit settings.
    assert recipe.placement_lr_hold == 0.0 and recipe.placement_radial_centred is False
    assert (recipe.placement_weight, recipe.placement_lr, recipe.placement_lr_floor, recipe.placement_fit_steps) \
        == (1000.0, 1e-2, .01, 16)
    assert recipe.lr_schedule == "cosine" and recipe.lr_anneal_start == .6 and recipe.network_lr_horizon_cap is None


def test_r3_delta_holds_under_the_frozen_v4_task_options():
    frozen = json.loads((FIXTURES / "v4_resolved_recipes.json").read_text())
    for row in frozen["tasks"].values():
        parent = _packet(PRESET, **row["options"])
        assert parent == row["recipe"] and _sha(parent) == row["recipe_sha256"]
        r3 = _packet(PRESET_R3, **row["options"])
        assert _changed(parent, r3) == {"name", *R3_DELTA} and {k: r3[k] for k in R3_DELTA} == R3_DELTA


# ------------------------------------------------------------------ 2. every other preset unchanged
def test_parent_v2_and_every_other_preset_are_unchanged():
    later = (PRESET_R4, *PRESETS_R5_R8)  # later presets pin this set in their own tests
    names = [name for name in accepted_names() if name not in later]
    assert len(names) == 50 and names.count(PRESET_R3) == 1
    packets = {name: _packet(name) for name in names if name != PRESET_R3}
    assert _sha(packets) == BASE_NAMES_SHA256
    assert {name: _sha(packets[name]) for name in BASE_PACKETS_SHA256} == BASE_PACKETS_SHA256


# ------------------------------------------------------------------ 3. validation accepts it
def test_recipe_validation_accepts_r3():
    frozen = json.loads((FIXTURES / "v4_resolved_recipes.json").read_text())
    for options in ({}, *(row["options"] for row in frozen["tasks"].values())):
        recipe = get_recipe(PRESET_R3, **options)
        assert Recipe.from_dict(recipe.to_dict()) == recipe
    build(PRESET_R3, "particle2d", total_steps=TOTAL, **FAST)  # GANTrainer accepts it on a placement host
    with pytest.raises(ValueError, match="network_lr_floor"):
        get_recipe(PRESET_R3, network_lr_floor=1.5)


# ------------------------------------------------------------------ 4. schedule (the library's own functions)
@pytest.mark.parametrize("total, last_full", [(1200, 720), (1000, 600), (7000, 4200), (TOTAL, FIRST_ANNEALED - 1)])
def test_base_lr_multiplier_is_one_before_the_anneal_start_then_cosine_to_the_floor(total, last_full):
    r3, parent = get_recipe(PRESET_R3, total_steps=total), get_recipe(PRESET, total_steps=total)
    scales = [learning_rate_scales(k, r3) for k in range(total + 1)]
    assert all(pair == (1.0, 1.0) for pair in scales[:last_full + 1])
    network = [n for n, p in scales[last_full + 1:]]
    assert all(n == p for n, p in scales) and all(n < 1.0 for n in network)
    assert all(a > b for a, b in zip(network, network[1:])) and min(network[:-1]) > .01
    assert scales[total] == (.01, .01)  # reaches the floor after the last update
    assert [n for n, _ in scales] == [learning_rate_scale(k, total, .6, .01) for k in range(total + 1)]
    assert all(learning_rate_scales(k, parent) == (1.0, 1.0) for k in range(total + 1))
    # The placement fit schedule is the parent's (no hold; not a placement revision).
    assert all(placement_lr_scale(r3, k) == placement_lr_scale(parent, k) for k in range(total + 1))


# ------------------------------------------------------------------ 5. real training: prefix identity, then divergence
def _lockstep(host, names, **overrides):
    torch.manual_seed(0)  # trainer state carries the global CPU RNG, as in placement_support.run
    trainers = {name: build(name, host, total_steps=TOTAL, **FAST, **overrides) for name in names}
    rows = {name: [] for name in names}
    for update in range(TOTAL):
        real, real_g = update_batches(host, update)
        for name, trainer in trainers.items():
            result = trainer.step(real, generator_real=real_g)
            state = trainer.state_dict()
            state.pop("recipe")  # the recipe packet differs by construction (name and the two floors)
            rows[name].append({
                "state": digest(state), "result": digest(result),
                "fit_lr": trainer._placement_opt.param_groups[0]["lr"],
                "base_lrs": [g["lr"] for opt in (trainer.opt_g, trainer.opt_d) for g in opt.param_groups]})
    return trainers, rows


@pytest.mark.parametrize("host", FLAG_ON_HOSTS)
def test_training_equals_the_parent_through_the_peak_lr_prefix_then_diverges(host):
    trainers, rows = _lockstep(host, (PRESET, PRESET_R3))
    parent, r3 = rows[PRESET], rows[PRESET_R3]
    initial = [rate for rates in trainers[PRESET_R3].policy.initial_lrs for rate in rates]
    assert [rate for rates in trainers[PRESET].policy.initial_lrs for rate in rates] == initial
    # Applied base lrs (G, D and prior rows): exactly initial * learning_rate_scale(k, 16, .6, .01) at every update.
    assert [row["base_lrs"] for row in r3] == [[rate * learning_rate_scale(k, TOTAL, .6, .01) for rate in initial]
                                               for k in range(TOTAL)]
    assert all(row["base_lrs"] == initial for row in parent)
    assert [row["fit_lr"] for row in r3] == [row["fit_lr"] for row in parent]
    # Byte-identical state through the peak-lr prefix (updates 0-9); different from the first annealed update on.
    assert [a["state"] == b["state"] for a, b in zip(parent, r3)] == \
        [True] * FIRST_ANNEALED + [False] * (TOTAL - FIRST_ANNEALED)
    assert [a["result"] for a in parent[:FIRST_ANNEALED]] == [b["result"] for b in r3[:FIRST_ANNEALED]]
    assert any(a["result"] != b["result"] for a, b in zip(parent[FIRST_ANNEALED:], r3[FIRST_ANNEALED:]))


def test_r3_with_parent_floors_reproduces_the_parent_bit_for_bit():
    """Semantic control: the floors are the whole behavioural delta."""
    assert _changed(_packet(PRESET), _packet(PRESET_R3, lr_floor=1.0, network_lr_floor=1.0)) == {"name"}
    _, parent = _lockstep("particle2d", (PRESET,))
    _, undone = _lockstep("particle2d", (PRESET_R3,), lr_floor=1.0, network_lr_floor=1.0)
    assert parent[PRESET] == undone[PRESET_R3]


# ------------------------------------------------------------------ 6. checkpoint continuation across the anneal start
SPLITS = (0, 5, 9, 10, 11, 15)  # 9: last peak-lr update; 10: first annealed update

_FRESH = r"""
import json, sys, torch
from placement_support import PRESET_R3, build, digest, update_batches
host, folder, total, splits = sys.argv[1], sys.argv[2], int(sys.argv[3]), json.loads(sys.argv[4])
out = {}
for split in splits:
    trainer = build(PRESET_R3, host, total_steps=total, placement_memory=150)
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
def test_r3_exact_continuation_in_a_fresh_process_across_the_anneal_start(tmp_path, host):
    trainer = build(PRESET_R3, host, total_steps=TOTAL, placement_memory=150)  # the preset's own 16 fit steps
    results, scales = [], []
    for update in range(TOTAL):
        if update in SPLITS:
            torch.save(trainer.state_dict(), tmp_path / f"{update}.pt")
        real, real_g = update_batches(host, update)
        results.append(trainer.step(real, generator_real=real_g))
        scales.append(trainer.opt_g.param_groups[0]["lr"] / trainer.policy.initial_lrs[0][0])
    assert scales[FIRST_ANNEALED - 1] == 1.0 and scales[FIRST_ANNEALED] < 1.0
    expected = {str(s): {"state": digest(trainer.state_dict()), "results": digest(results[s:])} for s in SPLITS}
    assert _fresh(host, str(tmp_path), str(TOTAL), json.dumps(SPLITS)) == expected


def test_checkpoint_recipe_check_binds_the_floors():
    """An r3 checkpoint is refused by a trainer whose floors differ, even under the same preset name."""
    real, real_g = update_batches("particle2d", 0)
    trainer = build(PRESET_R3, "particle2d", total_steps=TOTAL, **FAST)
    trainer.step(real, generator_real=real_g)
    state = trainer.state_dict()
    for overrides in ({"lr_floor": 1.0, "network_lr_floor": 1.0}, {"lr_floor": .05}, {"network_lr_floor": .05}):
        with pytest.raises(ValueError, match="recipe does not match"):
            build(PRESET_R3, "particle2d", total_steps=TOTAL, **FAST, **overrides).load_state_dict(state)
    with pytest.raises(ValueError, match="recipe does not match"):
        build(PRESET, "particle2d", total_steps=TOTAL, **FAST).load_state_dict(state)

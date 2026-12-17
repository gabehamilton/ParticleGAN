"""Placement revision r2 and the t4_nash_v3_placement_v2 preset: fit-lr hold, gated radial centring on the
quantized seen-data origin, and the schema-2 update counter (placement v2 DESIGN r1, tests 1-12; the digest
pins 13-14 are in test_placement_preset.py).

CPU, seed 0, synthetic fixture laws only; nothing here is scored or tuned."""
import hashlib
import inspect
import json
import math
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
import torch

from particlegan import get_recipe
from particlegan import placement as placement_module
from particlegan.placement import PlacementTable, _hist_quantile
from particlegan.recipes import learning_rate_scale, placement_lr_scale
from placement_support import IDEA, PRESET, PRESET_V2, ForgeRun, build, digest, update_batches

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("fixtures") / "placement"
V2_DELTA = {"placement_lr_hold": 0.10, "placement_radial_centred": True}
HOLD_LR = 1e-2 * V2_DELTA["placement_lr_hold"]
V1_PACKET = {"schema", "generator", "count", "cursor"}  # placement packet keys at 3ca4ab4d4 (schema 1)
V1_ACTIVE = V1_PACKET | {"table", "memory", "frame", "lo", "width", "hist", "moments"}
HOLD_PREFIX = {(0.22, 1200): 1053, (0.22, 1000): 878, (0.10, 1200): 1106, (0.10, 1000): 922}
TOLERANCE = 2e-3  # test 9: fixed before the build (unmeasured then); never relaxed


def _sha(recipe):
    return hashlib.sha256(json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ------------------------------------------------------------------ 1. preset delta and v4 identity
def test_v2_preset_is_the_v4_preset_plus_the_declared_delta_only():
    v4, v2 = get_recipe(PRESET).to_dict(), get_recipe(PRESET_V2).to_dict()
    changed = {key for key in v4.keys() | v2.keys() if v4.get(key) != v2.get(key)}
    assert changed == {"name", *V2_DELTA}
    assert {key: v2[key] for key in V2_DELTA} == V2_DELTA
    assert not set(V2_DELTA) & set(v4)  # both fields are default-omitted
    recipe = get_recipe(PRESET_V2)
    assert recipe.placement_lr == 1e-2 and recipe.placement_lr_floor == .01 and recipe.placement_fit_steps == 16


def test_v4_preset_still_resolves_to_its_frozen_evidence_recipes():
    frozen = json.loads((FIXTURES / "v4_resolved_recipes.json").read_text())
    assert {row["recipe_sha256"][:8] for row in frozen["tasks"].values()} == {"a935fcc2", "ce816c59"}
    for row in frozen["tasks"].values():
        v4 = json.loads(json.dumps(get_recipe(PRESET, **row["options"]).to_dict()))
        assert v4 == row["recipe"] and _sha(v4) == row["recipe_sha256"]
        v2 = json.loads(json.dumps(get_recipe(PRESET_V2, **row["options"]).to_dict()))
        assert {key for key in v4.keys() | v2.keys() if v4.get(key) != v2.get(key)} == {"name", *V2_DELTA}


# ------------------------------------------------------------------ 2. validation fails closed
@pytest.mark.parametrize("overrides, message", [
    ({"placement_lr_hold": float("nan")}, "placement_lr_hold must be a finite float"),
    ({"placement_lr_hold": 1.5}, "placement_lr_hold must be a finite float"),
    ({"placement_lr_hold": -0.1}, "placement_lr_hold must be a finite float"),
    ({"placement_lr_hold": True}, "placement_lr_hold must be a finite float"),
    ({"placement_lr": 0.0}, "requires fit mode"),
    ({"placement_lr_floor": 0.22}, "never engages"),
    ({"placement_lr_floor": 0.5}, "never engages"),
    ({"placement_radial_centred": 1}, "placement_radial_centred must be a boolean"),
    ({"placement_radial_centred": "true"}, "placement_radial_centred must be a boolean"),
    ({"placement_weight": 0.0}, "requires placement mode"),
])
def test_v2_fields_fail_closed(overrides, message):
    with pytest.raises(ValueError, match=message):
        get_recipe(PRESET_V2, **overrides)


def test_declared_arm_recipes_validate():
    """The dev arms' recipes are accepted (centring is inert, not refused, in 1-D)."""
    get_recipe(PRESET_V2, placement_lr_hold=0.10)
    get_recipe(PRESET, placement_radial_centred=True)
    get_recipe(PRESET_V2, placement_sliced_step=0.0)
    get_recipe(PRESET_V2, prior_kind="mog", standardize=False)


# ------------------------------------------------------------------ 3. hold schedule
def _hold_prefix_holds(scale):
    """v2 (and hold .10) equal v4 through the declared prefix, then equal the hold exactly."""
    for (hold, total), last in HOLD_PREFIX.items():
        v4 = get_recipe(PRESET, total_steps=total)
        v2 = get_recipe(PRESET_V2, total_steps=total, placement_lr_hold=hold)
        if any(scale(v2, k) != scale(v4, k) for k in range(last + 1)):
            return False
        if any(scale(v2, k) != hold for k in range(last + 1, total + 1)):
            return False
    return True


def test_hold_schedule_equals_v4_until_it_engages_then_holds():
    assert _hold_prefix_holds(placement_lr_scale)
    # Wrong-formula control: a floor-rescaled anneal (placement_lr_floor = hold) is not the clamp.
    floor_rescaled = lambda recipe, k: learning_rate_scale(  # noqa: E731
        k, recipe.total_steps, recipe.lr_anneal_start, max(recipe.placement_lr_floor, recipe.placement_lr_hold))
    assert not _hold_prefix_holds(floor_rescaled)


# ------------------------------------------------------------------ 4-5. applied lr, base lrs, state prefix
def _pair_run(**overrides):
    """v4 and v2 presets on particle2d, total 16 (hold engages at update 15), stepped in lockstep."""
    trainers = {name: build(name, "particle2d", total_steps=16, placement_memory=150, **overrides)
                for name in (PRESET, PRESET_V2)}
    rows = {name: [] for name in trainers}
    for update in range(16):
        real, real_g = update_batches("particle2d", update)
        for name, trainer in trainers.items():
            trainer.step(real, generator_real=real_g)
            state = trainer.state_dict()
            state.pop("recipe")  # the recipe packet differs by construction (name and the two fields)
            rows[name].append({"fit_lr": trainer._placement_opt.param_groups[0]["lr"],
                               "base_lrs": [g["lr"] for opt in (trainer.opt_g, trainer.opt_d) for g in opt.param_groups],
                               "state": digest(state), "origin": trainer._placement._origin().clone()})
    return trainers, rows


def test_applied_fit_lr_follows_the_hold_and_the_state_prefix_is_v4s():
    trainers, rows = _pair_run(placement_fit_steps=2)
    v4, v2 = rows[PRESET], rows[PRESET_V2]
    recipe = trainers[PRESET_V2].recipe
    # 4. the applied Adam lr is exactly 1e-2 * placement_lr_scale at every update; base lrs unchanged
    assert [row["fit_lr"] for row in v2] == [1e-2 * placement_lr_scale(recipe, k) for k in range(16)]
    assert v2[14]["fit_lr"] > HOLD_LR and v2[15]["fit_lr"] == HOLD_LR and v4[15]["fit_lr"] < HOLD_LR
    assert [row["fit_lr"] for row in v2[:15]] == [row["fit_lr"] for row in v4[:15]]
    assert [row["base_lrs"] for row in v2] == [row["base_lrs"] for row in v4]
    # 5. states (recipe packet aside) are v4's after updates 0-14 and differ after update 15
    assert [a["state"] == b["state"] for a, b in zip(v4, v2)] == [True] * 15 + [False]
    # The ring origin is zero at every update, so the centred _radial took the v4 path throughout.
    assert all(not bool(row["origin"].any()) for row in v2)


# ------------------------------------------------------------------ 6. packet, counter, refusals
def _v2(**overrides):
    return build(PRESET_V2, "particle2d", total_steps=16, placement_memory=150, placement_fit_steps=2, **overrides)


def _step(trainer, update):
    real, real_g = update_batches("particle2d", update)
    return trainer.step(real, generator_real=real_g)


def test_packet_counts_updates_and_refuses_other_updates_and_schema_1_before_mutation():
    trainer, states = _v2(), []
    for update in range(4):
        states.append(trainer.state_dict())
        assert states[-1]["placement"]["updates"] == trainer.completed_steps == update
        _step(trainer, update)
    v4 = build(PRESET, "particle2d", total_steps=16, placement_memory=150, placement_fit_steps=2)
    assert set(states[0]) == set(v4.state_dict())  # trainer keys equal v4's
    assert set(states[0]["placement"]) == V1_PACKET | {"updates"}
    assert set(states[2]["placement"]) == V1_ACTIVE | {"updates"}
    schema1 = {**{k: v for k, v in states[2]["placement"].items() if k != "updates"}, "schema": 1}
    cases = [({**states[2], "placement": states[1]["placement"]}, "another update"),
             ({**states[1], "placement": states[2]["placement"]}, "another update"),
             ({**states[2], "placement": schema1}, "schema 1"),
             ({**states[2], "placement": {**states[2]["placement"], "updates": 0}}, "update counter"),
             ({**states[2], "placement": {**states[2]["placement"], "updates": True}}, "update counter")]
    for state, message in cases:
        target = _v2()
        target.load_state_dict(states[3])
        before = digest(target.state_dict())
        with pytest.raises(ValueError, match=message):
            target.load_state_dict(state)
        assert digest(target.state_dict()) == before
    restored = _v2()
    restored.load_state_dict(states[2])
    assert restored._placement.updates == 2 and digest(restored.state_dict()) == digest(states[2])


def test_recipe_check_binds_the_centring_flag_and_the_hold():
    trainer = _v2()
    _step(trainer, 0)
    flat = _v2(placement_radial_centred=False)
    _step(flat, 0)
    for state, other in ((trainer.state_dict(), _v2(placement_radial_centred=False)),
                         (flat.state_dict(), _v2()),
                         (trainer.state_dict(), _v2(placement_lr_hold=0.22)),
                         (trainer.state_dict(), build(PRESET, "particle2d", total_steps=16, placement_memory=150,
                                                      placement_fit_steps=2))):
        with pytest.raises(ValueError, match="recipe does not match"):
            other.load_state_dict(state)


def test_forge_receipt_requires_one_table_update_per_completed_update(tmp_path):
    forge = ForgeRun(IDEA, "gaussian1d_smoke_v2", tmp_path / "run")
    forge.step()
    assert forge.run.receipt({}, save_state=False)["evidence"]["guards"]["hooks_exercised"] is True
    forge.trainer._placement.updates -= 1  # damage: the table missed an update
    assert forge.run.receipt({}, save_state=False)["evidence"]["guards"]["hooks_exercised"] is False


# ------------------------------------------------------------------ 7. fresh-process continuation (v2)
CONTINUATION = {"updates": 16, "total_steps": 16, "memory": 150, "scale_from": 6, "splits": (0, 2, 5, 9, 14, 15)}
FIT_STEPS = 16  # the preset's own fit budget: only the memory is reduced, as in the declared spec

_FRESH = r"""
import json, sys, torch
from placement_support import PRESET_V2, build, digest, update_batches
host, folder, spec, fit = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), int(sys.argv[4])
out = {}
for split in spec["splits"]:
    trainer = build(PRESET_V2, host, total_steps=spec["total_steps"], placement_memory=spec["memory"],
                    placement_fit_steps=fit)
    trainer.load_state_dict(torch.load(f"{folder}/{split}.pt", weights_only=False))
    results = []
    for update in range(split, spec["updates"]):
        real, real_g = update_batches(host, update, scale_from=spec["scale_from"])
        results.append(trainer.step(real, generator_real=real_g))
    out[str(split)] = {"state": digest(trainer.state_dict()), "results": digest(results)}
print(json.dumps(out))
"""


def _fresh(script, *args, timeout=900):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "tests")])}
    done = subprocess.run([sys.executable, "-B", "-c", script, *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("host", ["particle2d", "mog1d", "line1d", "particle2d_shift"])
def test_v2_exact_continuation_in_a_fresh_process_across_boundaries(tmp_path, host):
    spec = CONTINUATION
    trainer = build(PRESET_V2, host, total_steps=spec["total_steps"], placement_memory=spec["memory"],
                    placement_fit_steps=FIT_STEPS)
    results, widths, lrs, tables, origins = [], [], [], [], {}
    for update in range(spec["updates"]):
        if update in spec["splits"]:
            torch.save(trainer.state_dict(), tmp_path / f"{update}.pt")
            if trainer._placement.table is not None:
                origins[update] = trainer._placement._origin()
        tables.append(trainer._placement.table is not None)
        real, real_g = update_batches(host, update, scale_from=spec["scale_from"])
        results.append(trainer.step(real, generator_real=real_g))
        widths.append(trainer._placement.width.clone())
        lrs.append(trainer._placement_opt.param_groups[0]["lr"])
        assert trainer._placement.updates == trainer.completed_steps == update + 1
    assert tables[:2] == [False, True]                                             # activation at update 0
    assert [r["placement_wrapped"] for r in results].index(True) == 2              # FIFO wrap at update 2
    assert torch.equal(widths[4], widths[5]) and bool((widths[6] > widths[5]).all())  # range doubling at 6
    assert lrs[9] == 1e-2 and lrs[10] < 1e-2                                       # anneal starts at update 10
    assert lrs[14] > HOLD_LR and lrs[15] == HOLD_LR                              # hold engages at update 15
    if host == "particle2d_shift":  # the quantized origin flips between splits 5 and 14 (centring active)
        assert not bool(origins[5].any()) and bool(origins[14].all())
    elif host == "particle2d":
        assert not any(bool(o.any()) for o in origins.values())
    expected = {str(s): {"state": digest(trainer.state_dict()), "results": digest(results[s:])}
                for s in spec["splits"]}
    assert _fresh(_FRESH, host, str(tmp_path), json.dumps(spec), str(FIT_STEPS)) == expected


# ------------------------------------------------------------------ 8. import order
_IMPORT_ORDER = r"""
import importlib, json, sys
first, second = sys.argv[1:3]
importlib.import_module(first)
importlib.import_module(second)
from placement_support import PRESET_V2, run
print(json.dumps(run(PRESET_V2, "particle2d_shift", 12, total_steps=12, placement_memory=150, placement_fit_steps=2)))
"""


def test_import_order_does_not_change_the_v2_digest():
    from placement_support import run
    torch_threads = torch.get_num_threads()
    try:
        expected = run(PRESET_V2, "particle2d_shift", 12, total_steps=12, placement_memory=150, placement_fit_steps=2)
    finally:
        torch.set_num_threads(torch_threads)
    assert "error" not in expected
    for order in (("particlegan.placement", "particlegan.training"), ("particlegan.training", "particlegan.placement")):
        assert _fresh(_IMPORT_ORDER, *order) == expected


# ------------------------------------------------------------------ 9-12. radial step
def _radial_v4(self):
    """Frozen copy of PlacementTable._radial at 3ca4ab4d4 (placement v1, schema 1)."""
    T = self.table
    dim = T.shape[1]
    Y = self.memory[:self.count]
    scott = math.sqrt(self.variance()) * self.count ** (-1.0 / (dim + 4))
    rho = self.radial_scale * scott
    seeds = torch.randint(self.count, (self.anchors,), generator=self.generator)
    c = Y[seeds].clone()
    y_sq = Y.square().sum(1)
    stride = max(1, self.count // self.shift_rows)
    Ys, ys_sq = Y[::stride], y_sq[::stride]
    for step in range(self.shifts):
        # All but the last mean-shift iteration use the strided subsample; the
        # last one takes the in-ball mean of the whole memory.
        Yi, yi_sq = (Y, y_sq) if step == self.shifts - 1 else (Ys, ys_sq)
        d2 = c.square().sum(1, keepdim=True) + yi_sq[None] - 2 * c @ Yi.T
        inb = (d2 < rho * rho).to(Y.dtype)
        c = inb @ Yi / inb.sum(1, keepdim=True).clamp_min(1)
    d2 = (c.square().sum(1, keepdim=True) + y_sq[None] - 2 * c @ Y.T).clamp_min(0)
    idx = (d2.sqrt() * (self.bins / rho)).floor().long().clamp(max=self.bins)
    offs = torch.arange(self.anchors)[:, None] * (self.bins + 1)
    hist = torch.bincount((idx + offs).flatten(), minlength=self.anchors * (self.bins + 1))
    hist = hist.view(self.anchors, self.bins + 1)[:, :-1].to(torch.float64)
    c64 = c.to(torch.float64)
    dX = torch.cdist(c64, T)                                          # (A, n)
    disp = torch.zeros_like(T)
    cnt = torch.zeros(len(T), dtype=torch.float64)
    width = torch.full((1,), rho / self.bins, dtype=torch.float64)
    zero = torch.zeros(1, dtype=torch.float64)
    used = 0
    for a in range(self.anchors):
        sel = torch.nonzero(dX[a] < rho).flatten()
        if len(sel) == 0 or hist[a].sum() < len(sel):
            continue
        used += 1
        dx = dX[a, sel]
        lev = (dx.argsort().argsort().to(torch.float64) + .5) / len(sel)
        q = _hist_quantile(hist[a:a + 1], zero, width, lev[None])[0]
        ray = (T[sel] - c64[a]) / dx.clamp_min(1e-12)[:, None]
        disp[sel] += (q - dx)[:, None] * ray
        cnt[sel] += 1
    has = cnt > 0
    T = T.clone()
    T[has] += self.radial_step * disp[has] / cnt[has, None]
    self.table = T
    self.last_anchors_used = used


class V4Table(PlacementTable):
    _radial = _radial_v4


_TABLE_FRAME = r"Tc = T - o32\.double\(\) if shift else T"  # the table joins the centred frame


def _rebuilt_radial(replacement):
    """A test-local copy of PlacementTable._radial with the table-frame line replaced."""
    source = textwrap.dedent(inspect.getsource(PlacementTable._radial))
    damaged, count = re.subn(_TABLE_FRAME, replacement, source)
    assert count == 1
    scope = {"math": math, "torch": torch, "_hist_quantile": _hist_quantile}
    exec(compile(damaged, placement_module.__file__, "exec"), scope)  # noqa: S102 - test-local damaged copy
    return scope["_radial"]


class UncentredAnchorsTable(PlacementTable):
    """Damage control 12: centred anchors against the uncentred table (neither moved by the origin)."""
    _radial = _rebuilt_radial("Tc = T")


class AnchorsMovedBackTable(PlacementTable):
    """The r2 arithmetic through db0d8cd53: anchors moved back by the origin, cdist against the original table
    (PR 4 review M1). Wrong-formula control for the large-offset test below."""
    _radial = _rebuilt_radial("c64 = c64 + o32.double() if shift else c64; Tc = T")


def _probe(cls, offset, centred):
    """The f6 probe (pr3/repro/f6_radial_translation.py): a narrow two-cluster 2-D mode (.1 apart, sd .01),
    radial step only, data and table translated by ``offset`` and the output translated back."""
    table = cls(rows=0, memory=4096, directions=8, bins=512, inner_steps=1, sliced_step=0.0, radial_step=1.0,
                anchors=16, radial_scale=2.0, shifts=5, shift_rows=4096, generator=torch.Generator().manual_seed(0),
                centred=centred)
    g = torch.Generator().manual_seed(1)
    data = torch.tensor([[0., 0.], [0.1, 0.]]).repeat(256, 1) + .01 * torch.randn(512, 2, generator=g)
    current = data[:64].clone() + .02 * torch.randn(64, 2, generator=g)
    return table.update([data.double() + offset], (current + offset).double()) - offset


def _translation_error(cls, offset, centred=True):
    return float((_probe(cls, offset, centred) - _probe(cls, 0.0, centred)).abs().max())


@pytest.mark.parametrize("offset", [10.0, 1000.0])
def test_centred_radial_step_is_translation_invariant_on_a_narrow_off_origin_mode(offset):
    # 9. The probe's origin is non-zero even untranslated, so the shift branch runs at every offset.
    assert _translation_error(PlacementTable, offset) <= TOLERANCE
    # 11. Uncentred (the v1 step), the probe shows the defect: .020 at t = 1000 on the recorded runtime.
    if offset == 1000.0:
        assert _translation_error(PlacementTable, offset, centred=False) > 1e-2
    # 12. Damage control: centring without moving the anchors back fails this test.
    assert _translation_error(UncentredAnchorsTable, offset) > TOLERANCE


def _constant_coordinate_probe(cls, offset):
    """The f6 probe's mode on a constant second coordinate, translated there by ``offset``; 64 table rows, so
    torch.cdist takes its matmul path (> 25 rows). Returns the moved table translated back and the input table."""
    table = cls(rows=0, memory=4096, directions=8, bins=512, inner_steps=1, sliced_step=0.0, radial_step=1.0,
                anchors=16, radial_scale=2.0, shifts=5, shift_rows=4096, generator=torch.Generator().manual_seed(0),
                centred=True)
    g = torch.Generator().manual_seed(1)
    data = torch.tensor([[0., 0.], [0.1, 0.]]).repeat(256, 1) + .01 * torch.randn(512, 2, generator=g)
    data[:, 1] = 0.0
    current = (data[:64] + .02 * torch.randn(64, 2, generator=g)).double()
    move = torch.tensor([0.0, offset], dtype=torch.float64)
    moved = table.update([data.double() + move], current + move) - move
    assert bool(table._origin()[0]) and bool(table._origin()[1]) == bool(offset)  # the shift branch runs
    return moved, current


def test_centred_radial_step_keeps_table_distances_centred_at_a_large_offset():
    """PR 4 review M1: with the origin added back to the anchors, cdist's matmul path cancelled at a 2^20 offset of
    a constant coordinate (largest row move 3e7 instead of .011). Distances and rays are now taken on T - o."""
    base, current = _constant_coordinate_probe(PlacementTable, 0.0)
    assert 0 < float((base - current).abs().max()) < .02
    moved, _ = _constant_coordinate_probe(PlacementTable, 2.0 ** 20)
    assert float((moved - base).abs().max()) <= TOLERANCE
    # Wrong-formula control: the pre-fix arithmetic fails the same probe by orders of magnitude.
    wrong, _ = _constant_coordinate_probe(AnchorsMovedBackTable, 2.0 ** 20)
    assert float((wrong - base).abs().max()) > 1.0


def _drive(cls, law, updates, centred):
    table = cls(rows=0, memory=524288, directions=128, bins=8192, inner_steps=2, sliced_step=1.0, radial_step=1.0,
                anchors=64, radial_scale=2.0, shifts=5, shift_rows=16384,
                generator=torch.Generator().manual_seed(10), centred=centred)
    current = .01 * torch.randn(64, 2, generator=torch.Generator().manual_seed(1))
    trace = []
    for update in range(updates):
        current = table.update(list(law(update)), current)
        trace.append({"table": table.table.clone(), "stream": table.generator.get_state(),
                      "used": table.last_anchors_used, "origin": table._origin()})
    return trace


def _ring4(update, n=128):
    g = torch.Generator().manual_seed(2000 + update)

    def draw():
        k = torch.randint(4, (n,), generator=g).float() * (math.pi / 2)
        return 2.0 * torch.stack([k.cos(), k.sin()], 1) + .1 * torch.randn(n, 2, generator=g)

    return draw(), draw()


LAWS = {"ring4": _ring4, "particle2d": lambda update: update_batches("particle2d", update)}


@pytest.mark.parametrize("law", sorted(LAWS))
@pytest.mark.parametrize("centred", [True, False])
def test_radial_step_is_the_v4_step_bit_for_bit_while_the_origin_is_zero(law, centred):
    """10 (centred, origin zero at every update) and 11 (uncentred, every input): the v4 path bit for bit.
    12: the damaged centring is also bit-identical here (origin zero), so only test 9 can catch it."""
    reference = _drive(V4Table, LAWS[law], 12, centred)
    for cls in (PlacementTable, UncentredAnchorsTable):
        trace = _drive(cls, LAWS[law], 12, centred)
        for ref, row in zip(reference, trace):
            assert not bool(row["origin"].any())
            assert torch.equal(row["table"], ref["table"]) and torch.equal(row["stream"], ref["stream"])
            assert row["used"] == ref["used"] > 0


@pytest.mark.parametrize("offset", [0.0, 10.0, 1000.0])
def test_uncentred_radial_step_is_the_v4_step_on_the_translated_probe(offset):
    """11: with centred=False the probe output is the frozen v4 step's, including the translated cases."""
    assert torch.equal(_probe(PlacementTable, offset, False), _probe(V4Table, offset, False))

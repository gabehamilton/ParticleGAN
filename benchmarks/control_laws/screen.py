"""Bounded control-law screen on one public Adam recipe.

Protocol seed 0. The only trainer delta is ``control_law``. Architecture, data
law, batch sequence, initializer, prior, budget and evaluation cadence are
fixed within each task. This screen does not qualify a family and does not
retune gains.

Logs: ``.context/control-laws/screen.log`` and one JSONL per cell.
Tail: ``tail -F .context/control-laws/screen.log``
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import torch
from torch import nn

from particlegan import GANTrainer, get_recipe, init
from particlegan.control_law import LAWS

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / ".context" / "control-laws"
STEPS = 400
BATCH = 64
EVAL_N = 2048
EVAL_EVERY = 50
PARTICLES = 128
WIDTH = 32

# Frozen before any ranked run. Lower quality is better. A FAIL is a result.
PROTOCOL = {
    "seed": 0,
    "parent": "bcap_adam",
    "steps": STEPS,
    "batch": BATCH,
    "eval_n": EVAL_N,
    "eval_every": EVAL_EVERY,
    "particles": PARTICLES,
    "width": WIDTH,
    "z_dim": 2,
    "sigma_rel": 0.05,
    "tasks": {
        "gaussian": {
            "target": "N(0, 1)",
            "pass": {"mean_abs": 0.20, "std_low": 0.80, "std_high": 1.20, "ks": 0.08},
        },
        "bimodal": {
            "target": "0.5 N(-1.5, 0.25^2) + 0.5 N(1.5, 0.25^2)",
            "pass": {"hit": 0.25},
        },
        "tanh_rail": {
            "target": "N(0.8, 0.08^2) with a tanh generator head",
            "pass": {"mean_abs": 0.15, "rail_frac": 0.05, "std_low": 0.50, "std_high": 2.0},
        },
    },
}


def _sample_target(n, generator, task):
    if task == "gaussian":
        return torch.randn(n, 1, generator=generator)
    if task == "bimodal":
        component = torch.randint(0, 2, (n, 1), generator=generator)
        noise = torch.randn(n, 1, generator=generator) * 0.25
        center = torch.where(component == 0, -1.5, 1.5)
        return center + noise
    if task == "tanh_rail":
        return 0.8 + 0.08 * torch.randn(n, 1, generator=generator)
    raise ValueError(task)


def _phi(z):
    return 0.5 * (1.0 + torch.erf(z / math.sqrt(2.0)))


def _ks(samples, cdf):
    ordered = samples.detach().flatten().double().sort().values
    n = ordered.numel()
    values = cdf(ordered)
    index = torch.arange(1, n + 1, dtype=torch.float64)
    return float(torch.maximum((index / n - values).abs(), ((index - 1) / n - values).abs()).max())


def _score(samples, task):
    x = samples.detach().flatten().double()
    finite = bool(torch.isfinite(x).all())
    if not finite or not x.numel():
        return {"finite": False, "quality": math.inf, "passed": False}
    mean = float(x.mean())
    std = float(x.std(unbiased=False))
    if task == "gaussian":
        mean_abs = abs(mean)
        std_ratio = std / 1.0
        ks = _ks(x, lambda z: _phi(z))
        bounds = PROTOCOL["tasks"]["gaussian"]["pass"]
        passed = mean_abs <= bounds["mean_abs"] and bounds["std_low"] <= std_ratio <= bounds["std_high"] and ks <= bounds["ks"]
        quality = mean_abs + abs(std_ratio - 1.0) + ks
        return {"finite": True, "mean_abs": mean_abs, "std_ratio": std_ratio, "ks": ks,
                "quality": quality, "passed": passed}
    if task == "bimodal":
        left = float((x + 1.5).abs().le(0.75).double().mean())
        right = float((x - 1.5).abs().le(0.75).double().mean())
        ks = _ks(x, lambda z: 0.5 * _phi((z + 1.5) / 0.25) + 0.5 * _phi((z - 1.5) / 0.25))
        hit = PROTOCOL["tasks"]["bimodal"]["pass"]["hit"]
        passed = left >= hit and right >= hit
        quality = (hit - min(left, hit)) / hit + (hit - min(right, hit)) / hit + 0.25 * ks
        return {"finite": True, "left": left, "right": right, "ks": ks, "quality": quality, "passed": passed}
    mean_abs = abs(mean - 0.8)
    std_ratio = std / 0.08
    rail = float(x.abs().gt(0.98).double().mean())
    ks = _ks(x, lambda z: _phi((z - 0.8) / 0.08))
    bounds = PROTOCOL["tasks"]["tanh_rail"]["pass"]
    passed = (mean_abs <= bounds["mean_abs"] and rail <= bounds["rail_frac"]
              and bounds["std_low"] <= std_ratio <= bounds["std_high"])
    quality = mean_abs / 0.08 + abs(std_ratio - 1.0) + rail + ks
    return {"finite": True, "mean_abs": mean_abs, "std_ratio": std_ratio, "rail_frac": rail,
            "ks": ks, "quality": quality, "passed": passed}


def _models(task, recipe):
    generator = nn.Sequential(
        nn.Linear(recipe.z_dim, WIDTH), nn.LeakyReLU(0.2),
        nn.Linear(WIDTH, WIDTH), nn.LeakyReLU(0.2),
        nn.Linear(WIDTH, 1),
        nn.Tanh() if task == "tanh_rail" else nn.Identity(),
    )
    critic = nn.Sequential(
        nn.Linear(1, WIDTH), nn.LeakyReLU(0.2),
        nn.Linear(WIDTH, WIDTH), nn.LeakyReLU(0.2),
        nn.Linear(WIDTH, 1),
    )
    init.deterministic_orthogonal_(generator, seed=0)
    init.deterministic_orthogonal_(critic, seed=1)
    prior = recipe.make_prior(device="cpu", sigma=recipe.sigma_rel)
    init.deterministic_orthogonal_(prior, seed=2)
    return generator, critic, prior


def _log(handle, message):
    print(message, flush=True)
    handle.write(message + "\n")
    handle.flush()


def run_cell(law, task, steps, log):
    torch.manual_seed(0)
    torch.set_num_threads(1)
    recipe = get_recipe(
        "bcap_adam", control_law=law, num_particles=PARTICLES, z_dim=2, batch_size=BATCH,
        total_steps=steps, prior_kind="mog", sigma_rel=0.05, standardize=False,
    )
    generator, critic, prior = _models(task, recipe)
    trainer = GANTrainer(recipe, generator, critic, prior=prior, seed=0)
    data = torch.Generator().manual_seed(0)
    generator_data = torch.Generator().manual_seed(101)
    path = LOG_DIR / f"{law}__{task}.jsonl"
    signs = 0
    previous = None
    last = None
    started = time.perf_counter()
    with path.open("w") as stream:
        for step in range(1, steps + 1):
            real = _sample_target(BATCH, data, task)
            other = _sample_target(BATCH, generator_data, task)
            result = trainer.step(real, generator_real=other)
            gap = trainer.last_payoff_gap
            if gap is not None and previous is not None and gap * previous < 0:
                signs += 1
            if gap is not None:
                previous = gap
            record = {"step": step, "loss_d": float(result["loss_d"]), "loss_g": float(result["loss_g"]),
                      "gap": gap, "seconds": time.perf_counter() - started}
            if step % EVAL_EVERY == 0 or step == steps:
                with torch.no_grad():
                    samples = trainer.sample(EVAL_N, output_noise=False)
                last = _score(samples, task)
                record["eval"] = last
                _log(log, f"{law:16} {task:10} step {step:4d}/{steps} quality={last['quality']:.4f} pass={last['passed']}")
            stream.write(json.dumps(record) + "\n")
            stream.flush()
    oscillation = signs / max(steps - 1, 1)
    return {"law": law, "task": task, "steps": steps, "seconds": time.perf_counter() - started,
            "oscillation": oscillation, "terminal": last, "log": str(path)}


def _leaderboard(rows, steps):
    tasks = list(PROTOCOL["tasks"])
    rows = [row for row in rows if row["steps"] == steps]
    by = {(row["law"], row["task"]): row for row in rows}
    baseline = {task: by.get(("none", task), {}).get("terminal", {}).get("quality", math.inf) for task in tasks}
    lines = [
        "# Control-law screen",
        "",
        "Parent `bcap_adam`, protocol seed 0, one global gain set. Not a qualification.",
        f"Budget {steps} updates. Lower quality is better. Relative quality is the cell divided by `none`.",
        "",
        "| Law | Gaussian | Bimodal | Tanh rail | Mean relative | Oscillation | Passes |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    ranked = []
    for law in [item for item in LAWS if any(row["law"] == item for row in rows)]:
        cells = []
        relatives = []
        passes = 0
        oscillations = []
        shown = []
        for task in tasks:
            row = by.get((law, task))
            if row is None or row.get("terminal") is None:
                shown.append("—")
                continue
            quality = row["terminal"]["quality"]
            mark = "PASS" if row["terminal"]["passed"] else "FAIL"
            shown.append(f"{quality:.3f} {mark}")
            base = baseline[task]
            relatives.append(quality / base if base and math.isfinite(base) and base > 0 else quality)
            passes += int(row["terminal"]["passed"])
            oscillations.append(row["oscillation"])
            cells.append(quality)
        if not relatives:
            continue
        mean_rel = sum(relatives) / len(relatives)
        oscillation = sum(oscillations) / len(oscillations)
        ranked.append((mean_rel, law, shown, oscillation, passes, len(relatives)))
    for mean_rel, law, shown, oscillation, passes, done in sorted(ranked):
        while len(shown) < 3:
            shown.append("—")
        lines.append(f"| `{law}` | {shown[0]} | {shown[1]} | {shown[2]} | {mean_rel:.3f} | {oscillation:.3f} | {passes}/{done} |")
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--laws", nargs="*", default=[law for law in LAWS])
    parser.add_argument("--tasks", nargs="*", default=list(PROTOCOL["tasks"]))
    parser.add_argument("--steps", type=int, default=STEPS)
    args = parser.parse_args()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    report_dir = ROOT / "reports" / "forge" / "control-theory-gan-20261113"
    report_dir.mkdir(parents=True, exist_ok=True)
    board_path = report_dir / "leaderboard.md"
    rows_path = LOG_DIR / "rows.json"
    rows = json.loads(rows_path.read_text()) if rows_path.exists() else []
    done = {(row["law"], row["task"], row["steps"]) for row in rows}
    with (LOG_DIR / "screen.log").open("a") as log:
        _log(log, f"screen start laws={args.laws} tasks={args.tasks} steps={args.steps}")
        _log(log, f"tail {LOG_DIR / 'screen.log'}")
        for law in args.laws:
            for task in args.tasks:
                if (law, task, args.steps) in done:
                    _log(log, f"reuse {law} {task}")
                    continue
                row = run_cell(law, task, args.steps, log)
                rows.append(row)
                rows_path.write_text(json.dumps(rows, indent=2))
                board_path.write_text(_leaderboard(rows, args.steps))
                _log(log, f"board {board_path}")
    board_path.write_text(_leaderboard(rows, args.steps))
    print(board_path.read_text())


if __name__ == "__main__":
    sys.exit(main())

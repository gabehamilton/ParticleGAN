"""Score the placement-r3 dev round (DIAGNOSTIC; never a selection input). Adapted from placement/v2/dev/run/score_dev.py.

    python -B run/score_dev.py score [--root DIR]      # DIR default dev/; smoke roots live under dev/smoke/

Verdicts come only from the frozen v5 scorers (run/score_child.py, a private child under the write guard). This file
adds the pre-registered fidelity controls (ARMS.json):
  K0 (gates step 2): scorer replay of archived cells == declared values; proxy R3 == v2-dev BA (25 table hashes, every
     telemetry record except wall time, recipe delta {name}); proxy R3 == v2-dev C0 through check 700 / update 721 and
     first different at check 750 / update 722; base-lr validity (initial lr x learning_rate_scale(k, total, .6, .01),
     exact); fit lr exact; updates counter; telemetry ok; served rows == telemetry rows; checkout; v5 ledger; DW FAIL
     with no passing check (damaged target).
  K1 (step 2): ring8/g1d R3 == v2-dev C0 through check 700/584 and update 721/601, first different at 750/625 and
     722/602; pre-H1 R3 == the v5 pre-H1 parent cell through check 700, first different at 750; recipe delta
     {name, lr_floor, network_lr_floor}; base-lr validity; fit lr; updates; telemetry; rows; checkout; dev ledger.
A failed control on a numerical cell is INVALID harness, never FAIL. A cell without a numerical outcome (TIMEOUT,
BLOCKED, ERROR after its one retry) is reported under its own status, never as INVALID; a first ERROR/TIMEOUT is pending
(retryable). overall (decide): FAIL if any gating verdict is FAIL on a cell whose own and global K0 controls pass (the
stop rule), else INVALID for a control failure, else INCOMPLETE while a cell is absent or pending, else the non-numeric
status, else PASS. Smoke roots (prefix budgets) are checked on the available prefix only.
Writes <root>/scores/{cells/*.json, K0.json, K1.json, SUMMARY.json, SUMMARY.md}.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402
from devlib import B, CK, DEV, write_json  # noqa: E402

NUMERIC = ("COMPLETE", "DIVERGED")
GATING = ("proxy", "ring8", "g1d", "preh1")
NONNUM_ORDER = ("ERROR", "TIMEOUT", "BLOCKED", "INCOMPLETE")   # overall reports the first present
OPS = {"<=": lambda a, b: a <= b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b, ">": lambda a, b: a > b,
       "==": lambda a, b: a == b}


# ---------------------------------------------------------------- loading
def _tel(d):
    tel, p = {}, Path(d) / "telemetry.jsonl"
    if p.exists():
        for line in p.read_text().splitlines():
            r = json.loads(line)
            if r.get("trainer") == 0 and "step" in r:
                tel[r["step"]] = r
    return tel


def _hashes(out):
    out = Path(out)
    if (out / "raw-draws.json").exists():
        return {int(x["step"]): x["draws_sha256"] for x in json.loads((out / "raw-draws.json").read_text())["checks"]}
    if (out / "exact-tap.json").exists():
        tap = json.loads((out / "exact-tap.json").read_text())
        return {int(x["step"]): x["table_sha256"] for x in tap.get("records") or tap.get("checks") or []}
    return {}


def _json(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else None


def load_cell(d):
    d = Path(d)
    diag = _json(d / "DIAGNOSTIC.json")
    hdr = _json(d / "telemetry-header.json")
    return {"dir": d, "name": d.name, "diag": diag, "task": diag["task"], "arm": diag["arm"], "status": diag["status"],
            "tel": _tel(d), "hdr": (hdr or {}).get("trainers", [{}])[0], "trainers": len((hdr or {}).get("trainers", [])),
            "cell": _json(d / "out" / "cell.json") or {}, "hashes": _hashes(d / "out")}


def load_ref(spec):
    """A reference cell (v2-dev C0/BA or the v5 pre-H1 parent): hashes, telemetry and recipe dict."""
    d = B / spec["dir"]
    out = d / "out" if (d / "out").exists() else d
    hdr = (_json(d / "telemetry-header.json") or {}).get("trainers", [{}])[0]
    cell = _json(out / "cell.json") or {}
    recipe = hdr.get("recipe") or cell.get("resolved_recipe") or cell.get("recipe")
    return {"dir": d, "hashes": _hashes(out), "tel": _tel(d), "recipe": recipe}


# ---------------------------------------------------------------- scoring child
def run_score_child(req, root):
    tmp = root / "scores" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    (root / "logs" / "private").mkdir(parents=True, exist_ok=True)
    rq, rs = tmp / "score-request.json", tmp / "score-result.json"
    write_json(rq, req)
    if rs.exists():
        rs.unlink()
    with open(root / "logs" / "private" / "score.log", "ab") as f:
        p = subprocess.run([sys.executable, "-B", str(devlib.RUN / "score_child.py"), str(rs), str(rq)], stdout=f,
                           stderr=subprocess.STDOUT, cwd=str(devlib.RUN), env=dict(os.environ, **devlib.CHILD_ENV))
    res = _json(rs) or {"exit": p.returncode, "stage": None}
    res["returncode"] = p.returncode
    return res


# ---------------------------------------------------------------- controls
def recipe_delta(a, b):
    if a is None or b is None:
        return None
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def strip(r):
    return {k: v for k, v in r.items() if k != "t"}


def prefix_item(c, ref, checks, spec):
    """Table/draw hashes equal through spec.checks_through (and the telemetry records through spec.telemetry_through),
    first different exactly at spec.first_diff_check / first_diff_update, on the steps this cell has."""
    have = [s for s in checks if s in c["hashes"]]
    eq_through = spec["checks_through"]
    bad = [s for s in have if s <= eq_through and c["hashes"][s] != ref["hashes"].get(s)]
    first = next((s for s in have if c["hashes"][s] != ref["hashes"].get(s)), None)
    item = {"checks_through": eq_through, "checks_compared": len([s for s in have if s <= eq_through]),
            "checks_equal_ok": not bad and bool(have), "first_diff_check": first,
            "first_diff_check_expected": spec["first_diff_check"]}
    fd = spec["first_diff_check"]          # None: equal at every check
    reached = fd is not None and bool(have) and max(have) >= fd
    item["first_diff_check_ok"] = (first == fd) if reached else (first is None)
    if spec.get("telemetry_through") is not None:
        tt = spec["telemetry_through"]
        steps = sorted(c["tel"])
        tbad = [s for s in steps if s <= tt and (s not in ref["tel"] or strip(c["tel"][s]) != strip(ref["tel"][s]))]
        tfirst = next((s for s in steps if s not in ref["tel"] or strip(c["tel"][s]) != strip(ref["tel"][s])), None)
        fu = spec["first_diff_update"]
        treached = fu is not None and bool(steps) and max(steps) >= fu
        item.update(telemetry_through=tt, telemetry_compared=len([s for s in steps if s <= tt]),
                    telemetry_equal_ok=not tbad and bool(steps), telemetry_first_bad=tbad[0] if tbad else None,
                    first_diff_update=tfirst, first_diff_update_expected=fu,
                    first_diff_update_ok=(tfirst == fu) if treached else (tfirst is None))
    item["ok"] = all(v for k, v in item.items() if k.endswith("_ok"))
    return item


def lr_validity(c, total, start, floor):
    """Every applied base group lr == initial lr x learning_rate_scale(k, total, start, floor), exactly, captured at the
    optimizer step hook, constant within the update."""
    if str(CK) not in sys.path[:1]:
        sys.path.insert(0, str(CK))
    from particlegan.recipes import learning_rate_scale
    init = c["hdr"].get("initial_lrs")
    bad, dev = [], 0.0
    for s, r in sorted(c["tel"].items()):
        sc = learning_rate_scale(r["k"], total, start, floor)
        want = [[rate * sc for rate in row] for row in init]
        if r["base_lrs"] != want or r.get("base_lr_varied_within_update") or r.get("base_lr_source") != "step_hook":
            bad.append(s)
        for got, w in zip(r["base_lrs"], want):
            dev = max([dev] + [abs(g - x) / abs(x) for g, x in zip(got, w) if x])
    hdr = c["hdr"]
    hdr_ok = (hdr.get("total_steps") == total and hdr.get("lr_anneal_start") == start and hdr.get("lr_floor") == floor
              and hdr.get("network_lr_floor") == floor)
    return {"ok": bool(c["tel"]) and not bad and hdr_ok, "first_bad": bad[0] if bad else None, "max_rel_dev": dev,
            "header_schedule_ok": hdr_ok, "updates": len(c["tel"])}


def common_items(c, arms, smoke):
    """Items every r3 cell must satisfy: run status, telemetry, fit lr, updates counter, checkout, seed 0, runtime
    (torch and threads as declared), ledgers."""
    task, d = c["task"], c["diag"]
    n = d.get("steps_requested") or devlib.TOTAL[task]
    co = d.get("checkout") or {}
    label = f"DEV:{arms['checkout']['commit'][:9]}"
    statuses = NUMERIC + (("INCOMPLETE",) if smoke else ())
    tsum = d.get("telemetry") or {}
    fit = [s for s in c["tel"] if "fit_lr" in c["tel"][s]]
    out = {"status_ok": c["status"] in statuses and d.get("completed_updates") == n,
           "telemetry_ok": bool(tsum.get("telemetry_ok")) and c["trainers"] == 1 and len(c["tel"]) == n,
           "fit_lr_exact_ok": len(fit) == len(c["tel"]) > 0 and all(c["tel"][s]["fit_lr_exact"] for s in fit),
           "updates_counter_ok": bool(c["tel"]) and all(r.get("updates") == s for s, r in c["tel"].items()),
           "checkout_ok": co.get("commit") == arms["checkout"]["commit"] == co.get("declared") and co.get("clean") is True
           and c["cell"].get("master_commit") == label,
           "synthetic_ok": d.get("synthetic") is smoke,
           "seed_ok": arms["seed"] == 0 and c["cell"].get("seed") == 0 and d.get("seed") == 0,
           "runtime_ok": (d.get("runtime") or {}).get("torch") == arms["runtime"]["torch"]
           and (d.get("runtime") or {}).get("threads") == arms["runtime"]["threads"],
           "v5_ledger_ok": (d.get("v5_ledger") or {}).get("before", {}).get("ok") is True
           and (d.get("v5_ledger") or {}).get("after", {}).get("ok") is True,
           "dev_ledger_ok": (d.get("dev_ledger") or {}).get("ok") is True
           and (d.get("dev_ledger") or {}).get("cell_lines_before") == 0
           and (d.get("dev_ledger") or {}).get("cell_lines_after") == (1 if task == "preh1" else 0)}
    return out


def rows_item(sc, n_checks):
    off = (sc or {}).get("offsets") or {}
    eq = [s for s, v in off.items() if v.get("rows_equal_served")]
    return {"ok": len(off) == n_checks and len(eq) == n_checks, "checks": len(off), "equal": len(eq)}


def retry_pending(c):
    """A first ERROR/TIMEOUT: retryable once (--retry), so the cell is pending, not final."""
    return c["status"] in devlib.RETRYABLE and not c["diag"].get("retries_used", 0)


def nonnumeric_item(c):
    """A cell with no numerical outcome. INVALID (launcher: harness/guard exit, telemetry, ledger) is a failed control;
    a first ERROR/TIMEOUT is pending; TIMEOUT/BLOCKED/ERROR after the retry (and a dev INCOMPLETE) keep their status."""
    if c["status"] == "INVALID":
        return {"ok": False, "status": "INVALID"}
    if retry_pending(c):
        return {"ok": False, "status": c["status"], "pending": True}
    return {"ok": False, "status": c["status"], "nonnumeric": True}


def cell_item(c, arms, smoke, ref, ref_spec, recipe_ref, want_delta, sc, extra=None):
    task = c["task"]
    if c["status"] not in NUMERIC + (("INCOMPLETE",) if smoke else ()):
        return nonnumeric_item(c)
    it = common_items(c, arms, smoke)
    it["base_lr"] = lr_validity(c, devlib.TOTAL[task], .6, .01)
    if ref is not None:
        it["prefix"] = prefix_item(c, ref, arms["tasks"][task]["checks"], ref_spec)
    delta = recipe_delta(c["hdr"].get("recipe"), recipe_ref)
    it["recipe_delta"] = {"ok": delta == sorted(want_delta), "delta": delta, "expected": sorted(want_delta)}
    rq = c["diag"].get("overrides_requested") or {}
    it["overrides_ok"] = c["diag"].get("overrides_observed") == rq
    if task in ("proxy", "preh1"):
        n = len([s for s in c["hashes"] if s >= 1])
        it["rows_equal_served"] = rows_item(sc, n)
    rec = (sc or {}).get("v5") or {}
    it["scorer_ok"] = (rec.get("status") in NUMERIC) if not smoke else rec.get("status") != "ERROR"
    if extra:
        it.update(extra)
    it["ok"] = all((v if isinstance(v, bool) else v.get("ok")) for k, v in it.items() if k != "ok")
    return it


def status_of(items):
    """(status, failed controls, pending, {item: non-numeric status}). INVALID only for a failed control."""
    failed = sorted(k for k, v in items.items()
                    if not v.get("ok") and not v.get("pending") and not v.get("absent") and not v.get("nonnumeric"))
    pending = sorted(k for k, v in items.items() if v.get("pending") or v.get("absent"))
    nonnum = {k: v["status"] for k, v in sorted(items.items()) if v.get("nonnumeric")}
    status = ("INVALID" if failed else "INCOMPLETE" if pending else
              min(set(nonnum.values()), key=_nonnum_rank) if nonnum else "PASS")
    return status, failed, pending, nonnum


def _nonnum_rank(s):
    return NONNUM_ORDER.index(s) if s in NONNUM_ORDER else len(NONNUM_ORDER)


def damaged_target_item(dw, smoke):
    """DW (damaged target) must FAIL with no passing check (steps >= 1); on a smoke prefix only the checks count."""
    chk = [x for x in (dw.get("score") or {}).get("checks") or [] if x.get("step", 0) >= 1]
    return {"ok": bool(chk) and not any(x.get("passed") for x in chk) and (smoke or dw["verdict"] == "FAIL"),
            "verdict": dw["verdict"], "passing_checks": [x["step"] for x in chk if x.get("passed")]}


def runtime_item(cells, arms, ba_hdr=None):
    """Runtime record (numpy/scipy are unpinned in v4-PY.txt: recorded, compared with v2-dev BA for information).
    ok iff every listed cell ran the declared torch with the declared thread count."""
    obs = {c["name"]: (c["diag"].get("runtime") or {}) for c in cells}
    keys = ("python", "torch", "numpy", "scipy", "threads", "platform")
    ok = all(r.get("torch") == arms["runtime"]["torch"] and r.get("threads") == arms["runtime"]["threads"]
             for r in obs.values())
    out = {"ok": ok, "declared": arms["runtime"], "observed": {k: {f: r.get(f) for f in keys} for k, r in obs.items()}}
    if ba_hdr is not None:
        out["BA"] = {f: ba_hdr.get(f) for f in keys}
        out["same_numpy_as_BA"] = {k: r.get("numpy") == ba_hdr.get("numpy") for k, r in obs.items()}
    return out


def decide(k0, k1, gate):
    """overall from the K0/K1 items and the gating cells ({task: cell or None}); see the module docstring."""
    s0, f0, p0, n0 = status_of(k0)
    s1, f1, p1, n1 = status_of(k1)
    own = {**k0, **k1}
    glob = all(v.get("ok") for k, v in k0.items() if k != "proxy__R3")
    gv = {t: (None if c is None else c["verdict"]) for t, c in gate.items()}
    fails = sorted(t for t, v in gv.items() if v == "FAIL" and glob and (own.get(f"{t}__R3") or {}).get("ok"))
    nonnum = {**n0, **n1}
    for t, v in gv.items():
        if v not in (None, "PASS", "FAIL") and (own.get(f"{t}__R3") or {}).get("ok"):
            nonnum[f"{t}__R3"] = v       # a numerical run without a numerical verdict (e.g. smoke INCOMPLETE)
    if fails:
        overall = "FAIL"
    elif f0 or f1:
        overall = "INVALID"
    elif p0 or p1:
        overall = "INCOMPLETE"
    elif nonnum:
        overall = min(set(nonnum.values()), key=_nonnum_rank)
    else:
        overall = "PASS"
    verdicts = {t: ("INVALID" if v == "FAIL" and t not in fails else v) for t, v in gv.items()}
    return {"overall": overall, "K0": (s0, f0, p0, n0), "K1": (s1, f1, p1, n1), "fails": fails, "nonnumeric": nonnum,
            "gating_verdicts": gv, "valid_verdicts": verdicts}


def replay_items(res, arms):
    out = {}
    for name, spec in arms["references"]["scorer_replay"].items():
        if name.startswith("_"):
            continue
        got = ((res.get("cells") or {}).get(f"replay:{name}") or {}).get("v5") or {}
        exp = spec["expect"]
        obs = {"verdict": got.get("verdict"), "terminal_passes": got.get("terminal_passes"), "v1_e": got.get("v1_e"),
               "binding_gate": got.get("binding_gate"), "robust_lower": (got.get("robust") or {}).get("lower")}
        out[name] = {"ok": all(obs[k] == v for k, v in exp.items()), "expected": exp,
                     "observed": {k: obs[k] for k in exp}, "status": got.get("status"), "reason": got.get("reason")}
    return out


# ---------------------------------------------------------------- predictions
def value(c, metric, step):
    sc = c.get("score") or {}
    rec = sc.get("v5") or {}
    if metric == "verdict":
        return c["verdict"]
    if metric == "terminal_passes":
        return rec.get("terminal_passes")
    if metric == "robust_lower":
        return (rec.get("robust") or {}).get("lower")
    if metric == "check_passed":
        ck = next((x for x in sc.get("checks") or [] if x.get("step") == step), None)
        return None if ck is None else ck.get("passed")
    if metric.startswith("abs_offset:"):
        o = ((sc.get("offsets") or {}).get(str(step)) or {})
        if metric == "abs_offset:narrow":
            return None if o.get("narrow_offset") is None else abs(o["narrow_offset"])
        comp = (o.get("components") or {}).get(metric.split(":", 1)[1]) or {}
        return None if comp.get("offset") is None else abs(comp["offset"])
    ck = next((x for x in sc.get("checks") or [] if x.get("step") == step), None)
    return None if ck is None else (ck.get("metrics") or {}).get(metric)


def holds(cond, c):
    """(at every listed check, at any listed check); None never holds."""
    steps = cond.get("checks") or [None]
    vals = [value(c, cond["metric"], s) for s in steps]
    ok = [v is not None and OPS[cond["op"]](v, cond["value"]) for v in vals]
    return all(ok), any(ok), vals


def evaluate_predictions(preds, cells):
    out = {}
    for p in preds["predictions"]:
        c = cells.get(f"{p['task']}__{p['arm']}")
        if c is None or c["status"] not in NUMERIC:
            out[p["id"]] = {"outcome": "UNMEASURED", "status": None if c is None else c["status"]}
            continue
        fal = [holds(f, c) for f in p["falsify"]]
        con = [holds(f, c) for f in p["confirm"]]
        outcome = "FALSIFIED" if any(f[1] for f in fal) else "CONFIRMED" if all(x[0] for x in con) else "NEITHER"
        out[p["id"]] = {"outcome": outcome, "confirm_values": [x[2] for x in con]}
    return out


def labels(v, preds_eval, rules):
    """Interpretation labels from the valid gating verdicts ({task: verdict}; a FAIL masked by its controls is INVALID)."""
    out = []
    if all(x == "PASS" for x in v.values()):
        out.append(rules["all_pass"])
    if v["preh1"] == "FAIL":
        off = preds_eval.get("PRE-offset", {}).get("outcome")
        out.append(rules["preh1_fail_offset"] if off == "FALSIFIED" else rules["preh1_fail_other"])
    for t in ("ring8", "g1d", "proxy"):
        if v[t] == "FAIL":
            out.append(rules[f"{t}_fail"])
    return out


# ---------------------------------------------------------------- main scoring
def score(root=DEV):
    arms, asha, psha, bad = devlib.prereg()
    preds = json.loads((DEV / "PREDICTIONS.json").read_text())
    smoke = root.resolve() != DEV.resolve()
    commit = arms["checkout"]["commit"]
    cells = {}
    for d in sorted((root / "cells").iterdir()) if (root / "cells").exists() else []:
        if (d / "DIAGNOSTIC.json").exists():
            cells[d.name] = load_cell(d)
    scorable = NUMERIC + (("INCOMPLETE",) if smoke else ())
    req = {"commit": commit, "cells": []}          # the child refuses unless HEAD == the ARMS commit and clean
    for c in cells.values():
        if c["status"] in scorable:
            req["cells"].append({"name": c["name"], "dir": str(c["dir"] / "out"), "identity": devlib.TASK_IDS[c["task"]],
                                 "recipe": c["diag"]["recipe"], "label": f"DEV:{commit[:9]}", "commit": f"DEV:{commit}",
                                 "ledger": str(root / "logs" / devlib.DEV_LEDGER_NAME) if c["task"] == "preh1" else None,
                                 "telemetry_npz": str(c["dir"] / "telemetry.npz")})
    for name, spec in arms["references"]["scorer_replay"].items():
        if name.startswith("_"):
            continue
        req["cells"].append({"name": f"replay:{name}", "dir": str(B / spec["dir"]), "identity": spec["identity"],
                             "recipe": spec["recipe"], "label": spec["label"], "commit": spec["commit"],
                             "ledger": str(B / spec["ledger"]) if spec.get("ledger") else None, "telemetry_npz": None})
    res = run_score_child(req, root)
    child_ok = res.get("exit") == 0
    for c in cells.values():
        c["score"] = (res.get("cells") or {}).get(c["name"])
        rec = (c["score"] or {}).get("v5") or {}
        if c["status"] not in NUMERIC:
            c["verdict"] = c["status"]
        elif c["score"] is None:
            c["verdict"] = "ERROR"          # the scoring child failed: never read as FAIL
        else:
            c["verdict"] = rec.get("verdict") or rec.get("status") or "INVALID"
            if rec.get("status") not in NUMERIC:
                c["verdict"] = rec.get("status") or "INVALID"
        write_json(root / "scores" / "cells" / f"{c['name']}.json",
                   {"name": c["name"], "task": c["task"], "arm": c["arm"], "status": c["status"],
                    "verdict": c["verdict"], "synthetic": smoke, "score": c["score"]})
    refs = {k: load_ref(v) for k, v in arms["references"]["cells"].items()}
    ba_hdr = (_json(B / arms["references"]["cells"]["proxy__BA"]["dir"] / "telemetry-header.json") or {}).get(
        "trainers", [{}])[0]
    ctl = arms["controls"]
    sfx = "-smoke" if smoke else ""
    # ---- K0
    k0 = {"prereg": {"ok": not bad, "mismatch": bad}, "scoring_child": {"ok": child_ok, "exit": res.get("exit"),
                                                                        "stage": res.get("stage")},
          "v5_ledger": {"ok": devlib.v5_ledger_ok()["ok"] and bool((res.get("v5_ledger") or {}).get("ok"))
                        and bool((res.get("v5_ledger_after") or {}).get("ok")), **devlib.v5_ledger_ok()}}
    rp = replay_items(res, arms)
    k0["scorer_replay"] = {"ok": all(v["ok"] for v in rp.values()), "cells": rp}
    r3p, dw = cells.get(f"proxy__R3{sfx}"), cells.get(f"proxy__DW{sfx}")
    if r3p is None:
        k0["proxy__R3"] = {"ok": False, "absent": True}
    else:
        ba = refs["proxy__BA"]
        k0["proxy__R3"] = cell_item(r3p, arms, smoke, refs["proxy__C0"], ctl["prefix_vs_C0"]["proxy"],
                                    ba["recipe"], ["name"], r3p.get("score"),
                                    extra={"reproduces_BA": prefix_item(r3p, ba, arms["tasks"]["proxy"]["checks"],
                                                                         ctl["reproduces_BA"])})
    if dw is None:
        k0["proxy__DW"] = {"ok": False, "absent": True}
    else:
        k0["proxy__DW"] = cell_item(dw, arms, smoke, None, None, (r3p or {}).get("hdr", {}).get("recipe"),
                                    ["placement_sliced_step"], dw.get("score"),
                                    extra={"damaged_target_fails": damaged_target_item(dw, smoke)})
    step1 = [c for c in (r3p, dw) if c is not None]
    if step1:
        k0["runtime"] = runtime_item(step1, arms, ba_hdr)
    # ---- K1
    k1 = {}
    for task in ("ring8", "g1d", "preh1"):
        c = cells.get(f"{task}__R3{sfx}")
        if c is None:
            k1[f"{task}__R3"] = {"ok": False, "absent": True}
            continue
        ref = refs["preh1__v5_parent" if task == "preh1" else f"{task}__C0"]
        k1[f"{task}__R3"] = cell_item(c, arms, smoke, ref, ctl["prefix_vs_C0"][task], ref["recipe"],
                                      ["name", "lr_floor", "network_lr_floor"], c.get("score"))
    step2 = [c for t in ("ring8", "g1d", "preh1") for c in [cells.get(f"{t}__R3{sfx}")] if c is not None]
    if step2:
        k1["runtime"] = runtime_item(step2, arms)
    # ---- verdict and stop rule
    gate = {t: cells.get(f"{t}__R3{sfx}") for t in GATING}
    dec = decide(k0, k1, gate)
    for name, items in (("K0", k0), ("K1", k1)):
        st, failed, pending, nonnum = dec[name]
        # binds a scorer-side INVALID to the exact cell attempt (launcher --rerun-invalid checks it)
        dsha = {k: devlib.sha256_file(cells[k + sfx]["dir"] / "DIAGNOSTIC.json") for k in items if k + sfx in cells}
        write_json(root / "scores" / f"{name}.json",
                   {"diagnostic": True, "synthetic": smoke, "status": st, "failed": failed, "incomplete": pending,
                    "nonnumeric": nonnum, "items": items, "diagnostic_sha256": dsha, "arms_sha256": asha,
                    "predictions_sha256": psha})
    overall = dec["overall"]
    plain = {k.replace("-smoke", ""): v for k, v in cells.items()}
    pe = evaluate_predictions(preds, plain)
    summary = {"diagnostic": True, "never_selection_input": True, "synthetic": smoke,
               "label": "dev" if not smoke else "smoke (synthetic: outcomes mean nothing)",
               "arms_sha256": asha, "predictions_sha256": psha, "prereg_ok": not bad, "checkout_commit": commit,
               "K0": dec["K0"][0], "K0_failed": dec["K0"][1], "K1": dec["K1"][0], "K1_failed": dec["K1"][1],
               "nonnumeric": dec["nonnumeric"], "overall": overall, "stop_r3": overall == "FAIL",
               "stop_rule": preds["stop_rule"] if overall == "FAIL" else None,
               "gating_verdicts": dec["gating_verdicts"], "valid_gating_verdicts": dec["valid_verdicts"],
               "selection_contaminated": devlib.CONTAMINATION, "limits": arms["labels"],
               "cells": {k: {"status": c["status"], "verdict": c["verdict"], "attempt": c["diag"].get("attempt", 1),
                             "control_only": bool(c["diag"].get("control_only")),
                             "recipe_label": c["diag"].get("recipe_label") or c["diag"].get("recipe"),
                             **{f: ((c.get("score") or {}).get("v5") or {}).get(f)
                                for f in ("terminal_passes", "v1_e", "v1_step", "binding_gate")},
                             "robust_lower": (((c.get("score") or {}).get("v5") or {}).get("robust") or {}).get("lower")}
                         for k, c in cells.items()},
               "predictions": pe, "interpretation_labels": labels(dec["valid_verdicts"], pe, preds["interpretation_labels"]),
               "scoring_child": {k: res.get(k) for k in ("exit", "stage", "error_type", "cards", "px_manifest",
                                                         "v5_score_cells_sha256")}}
    summary["overall_prediction"] = {"claim": preds["overall"]["claim"], "probability": preds["overall"]["probability"],
                                     "outcome": {"PASS": "CONFIRMED", "FAIL": "FALSIFIED"}.get(overall, "UNMEASURED")}
    write_json(root / "scores" / "SUMMARY.json", summary)
    write_md(root, summary, cells)
    return summary


def write_md(root, s, cells):
    L = [f"# placement-r3 dev round: DIAGNOSTIC summary ({s['label']})", "",
         f"overall **{s['overall']}** | K0 {s['K0']} {s['K0_failed'] or ''} | K1 {s['K1']} {s['K1_failed'] or ''} | "
         f"stop_r3 {s['stop_r3']} | checkout {s['checkout_commit'][:9]}", "",
         f"ARMS {s['arms_sha256'][:16]} | PREDICTIONS {s['predictions_sha256'][:16]}", "",
         "| cell | status | verdict | terminal passes | v1_e (step) | binding | robust LCB | terminal metric |",
         "|---|---|---|---|---|---|---|---|"]
    for k, c in sorted(cells.items()):
        e = s["cells"][k]
        name = f"{k} (control only: {e['recipe_label']})" if e["control_only"] else k
        chk = {x["step"]: x for x in (c.get("score") or {}).get("checks") or []}
        term = [x for x in sorted(chk)[-5:]]
        tm = "/".join(f"{chk[t]['max_e']:.3f}" for t in term if chk[t].get("max_e") is not None)
        v1 = "" if e["v1_e"] is None else f"{e['v1_e']:.4f} ({e['v1_step']})"
        rl = "" if e["robust_lower"] is None else f"{e['robust_lower']:.4f}"
        L.append(f"| {name} | {c['status']} | {c['verdict']} | {e['terminal_passes'] if e['terminal_passes'] is not None else ''}"
                 f" | {v1} | {e['binding_gate'] or ''} | {rl} | max_e {tm} |")
    L += ["", "| prediction | outcome |", "|---|---|"] + [f"| {k} | {v['outcome']} |" for k, v in s["predictions"].items()]
    L += [f"| overall: {s['overall_prediction']['claim']} | {s['overall_prediction']['outcome']} |"]
    L += ["", f"labels: {s['interpretation_labels']}", "", f"stop rule: {s['stop_rule'] or 'not triggered'}"]
    if s["nonnumeric"]:
        L += ["", f"non-numeric outcomes (not FAIL, not INVALID): {s['nonnumeric']}"]
    L += ["", "## Interpretation limits", ""] + [f"- **{k}**: {v}" for k, v in s["limits"].items()]
    (root / "scores" / "SUMMARY.md").write_text("\n".join(L) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["score"])
    ap.add_argument("--root", type=Path, default=DEV)
    a = ap.parse_args(argv)
    root = a.root.resolve()
    if root != DEV.resolve() and not (root.is_relative_to(devlib.SMOKE.resolve()) and root != devlib.SMOKE.resolve()):
        raise SystemExit("refused: --root is dev/ or a directory inside dev/smoke/")
    out = score(root)
    print(json.dumps({k: out[k] for k in ("overall", "K0", "K0_failed", "K1", "K1_failed", "stop_r3", "gating_verdicts")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

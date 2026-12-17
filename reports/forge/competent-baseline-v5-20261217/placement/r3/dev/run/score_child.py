import sys
sys.tracebacklimit = 0  # before any other import
"""Private scoring child (launched by score_dev.py; stdout/stderr -> <root>/logs/private/score.log). Scores r3 dev cells
and the scorer-replay cells with the frozen v5 scorers, imported READ-ONLY: v5/lib/score_cells.score_cell (dispatch:
proxy_law for the proxy, preh1_law for pre-H1, exact_eval for ring8; rank_v3.exact_sustained for atoms, the g1d
robust rule rank_v3.robust_pass for gaussian1d), the v5 step-C bound cards (load_cards; frozen taus), the v4 proxy
step-C manifest sha from v5 step-B carried.json, and run_preh1.cell_provenance with the dev ledger for pre-H1.
Per-check metrics on every stored table (prefix cells too) use the same dispatch_score_table and rank_v3.check_key.
Coherent offsets x - T (served table vs telemetry placement target, row-aligned) per component: proxy narrow (T < -.6),
pre-H1 per cell of preh1_law.DECLARED.boundaries. Writes one JSON result; never any exception text.

    python -B run/score_child.py <result.json> <request.json>
request: {"commit": SHA, "cells": [{"name", "dir", "identity", "recipe", "label", "commit", "ledger", "telemetry_npz"}]}
"""
import json  # noqa: E402
from pathlib import Path  # noqa: E402

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devlib  # noqa: E402

KEEP = ("status", "verdict", "v1", "v1_e", "v1_step", "binding_gate", "terminal_passes", "terminal_steps", "U",
        "observed_verdict", "observed_sustained", "reason", "original_status", "kind", "tables_verified",
        "shas_verified", "receipt_metric_mismatches")


def per_check(identity, d, card, score_table, sc, rank_v3, np):
    """[{step, passed, binding, max_e, e, metrics}] for every stored check table / draw set (prefix cells too)."""
    out = []
    if card.get("cohort") == "continuous":
        p = d / "raw-draws.npz"
        if not p.exists():
            return out
        z = np.load(p)
        scorer = sc.g1d_scorer(sc.g1d_spec(card))
        suffix = "_view0_samples"
        steps = sorted(int(k[4:-len(suffix)]) for k in z.files if k.startswith("step") and k.endswith(suffix))
        for s in steps:
            m = scorer(np.asarray(z[f"step{s}{suffix}"]))
            k = rank_v3.check_key(card, m)
            out.append(dict(step=s, passed=bool(k["passed"]), binding=k["binding"], max_e=k["max_e"], e=k["e"],
                            metrics={g["metric"]: m.get(g["metric"]) for g in card["gates"]}))
        return out
    tp, zp = d / "exact-tap.json", d / "exact-tables.npz"
    if not tp.exists() or not zp.exists():
        return out
    tap = json.loads(tp.read_text())
    z = np.load(zp)
    for c in tap.get("records") or tap.get("checks") or []:
        s = int(c["step"])
        key = c.get("table_key") or f"step{s}"
        if key not in z.files:
            out.append(dict(step=s, missing=True))
            continue
        m = score_table(identity, z[key], c["table_sha256"])     # refuses a table whose sha differs from the tap
        k = rank_v3.check_key(card, m)
        out.append(dict(step=s, passed=bool(k["passed"]), binding=k["binding"], max_e=k["max_e"], e=k["e"],
                        table_sha256=c["table_sha256"],
                        metrics={g["metric"]: m.get(g["metric"]) for g in card["gates"]}))
    return out


def offsets(task, d, npz_path, np, law=None):
    """Per check (step >= 1, table and telemetry both present): rows == served table, and the coherent offset
    mean(x - T) / rms over each component's rows (component = the cell of T)."""
    zp = d / "exact-tables.npz"
    tp = d / "exact-tap.json"
    if not npz_path or not Path(npz_path).exists() or not zp.exists() or not tp.exists():
        return None
    tel = np.load(npz_path)
    if "T" not in tel.files or "rows" not in tel.files:
        return None
    idx = {int(s): i for i, s in enumerate(tel["steps"])}
    tab = np.load(zp)
    tap = json.loads(tp.read_text())
    res = {}
    for c in tap.get("records") or tap.get("checks") or []:
        s = int(c["step"])
        key = c.get("table_key") or f"step{s}"
        if s < 1 or s not in idx or key not in tab.files:
            continue
        served = np.asarray(tab[key])
        x = served[:, 0].astype(np.float64)
        t = np.asarray(tel["T"][idx[s]])[:, 0].astype(np.float64)
        rows = np.asarray(tel["rows"][idx[s]])[:, 0]
        e = x - t
        item = dict(rows_equal_served=bool(np.array_equal(rows.astype(np.float32), served[:, 0].astype(np.float32))),
                    rms_all=float(np.sqrt(np.mean(e ** 2))))
        if task == "proxy":
            n = t < -0.6
            item.update(narrow_rows=int(n.sum()), narrow_offset=float(e[n].mean()) if n.any() else None,
                        narrow_rms=float(np.sqrt(np.mean(e[n] ** 2))) if n.any() else None,
                        narrow_resid_rms=float(e[n].std()) if n.any() else None)
        else:
            b = np.asarray(law.boundaries, dtype=np.float64)
            ct, cx = np.searchsorted(b, t, side="right"), np.searchsorted(b, x, side="right")
            comp = {}
            for k, cmp in enumerate(law.components):
                m = ct == k
                comp[cmp.kind] = dict(rows=int(m.sum()), offset=float(e[m].mean()) if m.any() else None,
                                      rms=float(np.sqrt(np.mean(e[m] ** 2))) if m.any() else None,
                                      resid_rms=float(e[m].std()) if m.any() else None)
            item.update(components=comp, cell_changes=int((ct != cx).sum()))
        res[str(s)] = item
    return res


def main():
    devlib.quiet_warnings()
    out_path, req = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    res = {"exit": 1, "stage": "start"}

    def status_writer(code):
        res.update(exit=code)
        devlib.write_json(out_path, res)

    try:
        res["stage"] = "guard"
        devlib.install_write_guard(status_writer)
        res["stage"] = "checkout"
        head = devlib.git_head()
        if head != req["commit"] or not devlib.git_clean():
            status_writer(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        for p in (devlib.V5 / "run", devlib.V5 / "lib"):
            if str(p) not in sys.path:
                sys.path.insert(1, str(p))
        import common   # v5/lib/common.py (frozen)
        if Path(common.__file__).resolve() != (devlib.V5 / "lib" / "common.py").resolve():
            status_writer(devlib.EXIT_HARNESS)
            return devlib.EXIT_HARNESS
        common.configure(devlib.CK, head, common.source_sha256(devlib.CK))
        common.ensure_master_on_path()
        import numpy as np
        import score_cells as sc
        import rank_v3
        import preh1_law
        res["stage"] = "cards"
        cards, manifest = sc.load_cards()
        res["cards"] = {i: {"sha256": e["sha256"], "bound": e["bound"], "state": sc.card_state(e["card"])[0]}
                        for i, e in cards.items() if i in devlib.TASK_IDS.values()}
        res["manifest"] = {k: manifest.get(k) for k in ("status", "sha256", "frozen_utc", "reason")}
        carried = sc._read_step_b(sc.CARRIED, sc.CARRIED_SCHEMA)
        px_manifest = (carried.get("v4_archive") or {}).get("step_c_manifest_sha256")
        res["px_manifest"] = px_manifest
        res["v5_score_cells_sha256"] = devlib.sha256_file(devlib.V5 / "lib" / "score_cells.py")
        res["v5_ledger"] = devlib.v5_ledger_ok()
        score_table = sc._default_score_table()
        res["stage"] = "score"
        res["cells"] = {}
        for item in req["cells"]:
            ident, d = item["identity"], Path(item["dir"])
            ce = cards.get(ident)
            spec = sc.g1d_spec(ce["card"]) if ce and ce["card"].get("cohort") == "continuous" else None
            preh1 = dict(ledger=Path(item["ledger"]) if item.get("ledger") else None,
                         step_b_utc=manifest.get("frozen_utc"), preh1_dir=None)
            try:
                r = sc.score_cell(ident, item["recipe"], d, ce, score_table, spec,
                                  acquire_card_sha256=(cards.get(common.ID_R8A) or {}).get("sha256"),
                                  label=item["label"], commit=item.get("commit"),
                                  bound_code=manifest.get("bound_code"), px_manifest=px_manifest, preh1=preh1)
                rec = {k: r.get(k) for k in KEEP if k in r}
                rb = r.get("robust") or {}
                rec["robust"] = {k: rb.get(k) for k in ("lower", "rate", "level", "bar")} if rb else None
                rec["checks"] = [{k: c.get(k) for k in ("step", "passed", "binding", "max_e", "metrics")} for c in r.get("checks") or []]
            except Exception as e:  # noqa: BLE001  (a scoring crash is INVALID, never FAIL)
                rec = {"status": "INVALID", "reason": f"scoring error: {type(e).__name__}"}
            try:
                checks = per_check(ident, d, ce["card"], score_table, sc, rank_v3, np) if ce else []
                checks_error = None
            except Exception as e:  # noqa: BLE001
                checks, checks_error = [], type(e).__name__
            try:
                task = next(t for t, i in devlib.TASK_IDS.items() if i == ident)
                off = (offsets(task, d, item.get("telemetry_npz"), np, preh1_law.DECLARED)
                       if task in ("proxy", "preh1") else None)
                off_error = None
            except Exception as e:  # noqa: BLE001
                off, off_error = None, type(e).__name__
            res["cells"][item["name"]] = {"v5": rec, "checks": checks, "checks_error": checks_error,
                                          "offsets": off, "offsets_error": off_error}
        res["preh1_law"] = {"boundaries": list(preh1_law.DECLARED.boundaries),
                            "components": [c.kind for c in preh1_law.DECLARED.components],
                            "rows": int(preh1_law.DECLARED.rows)}
        res["v5_ledger_after"] = devlib.v5_ledger_ok()
        res["stage"], res["exit"] = "done", 0
    except SystemExit as e:
        res["exit"] = e.code if isinstance(e.code, int) else 1
    except BaseException as e:  # noqa: BLE001
        res["error_type"] = type(e).__name__
        res["exit"] = 1
        print(type(e).__name__, file=sys.stderr)
    devlib.write_json(out_path, res)
    return res["exit"]


if __name__ == "__main__":
    raise SystemExit(main())

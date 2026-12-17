"""Diagnostic only (never a selection input): per-observation pre-H1 metrics of the v5 cells, recomputed from the
recorded exact-tables.npz with the frozen preh1_law scorer."""
import json, sys
from pathlib import Path
import numpy as np
V5 = Path(sys.argv[1]); sys.path.insert(0, str(V5 / "lib"))
import preh1_law  # noqa: E402
KEYS = ("comp_ks", "comp_w1", "mix_ks", "mass_tv", "min_mass_ratio", "outlier_mass")
out = {}
for rec in sys.argv[2:]:
    d = V5 / "runs" / "api-line1d-preh1-exact" / rec
    tap = json.load(open(d / "exact-tap.json")); z = np.load(d / "exact-tables.npz")
    rows = []
    for r in tap["records"]:
        m = preh1_law.score_table(preh1_law.IDENTITY, z[f"step{r['step']}"], r["table_sha256"])
        rows.append({"step": r["step"], **{k: m.get(k) for k in KEYS}})
    out[rec] = rows
    print("==", rec)
    for row in rows[-8:]:
        print("  ", row["step"], " ".join(f"{k}={row[k]:.4f}" for k in KEYS if isinstance(row[k], float)))
json.dump(out, open(V5.parent / "placement" / "v5-diag" / "preh1-trajectory.json", "w"), indent=1)

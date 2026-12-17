# Read-only: per-component residual r = rows - T from stored v2 dev proxy telemetry (post-fit rows, per update).
# Compares coherent (mean) offset vs per-row spread for BA, V2G(CF), C0, V2P in the terminal window.
import json, sys, numpy as np
from pathlib import Path
D = Path(sys.argv[1])
out = {}
for arm in ["C0", "V2G", "V2P", "BA"]:
    z = np.load(D / f"proxy__{arm}" / "telemetry.npz")
    steps, T, X = z["steps"], z["T"][..., 0], z["rows"][..., 0]
    r = X - T
    res = {}
    for lo, hi in [(1000, 1200), (1151, 1200), (700, 999)]:
        sel = (steps >= lo) & (steps <= hi)
        mn, mw, sn, sw, rms = [], [], [], [], []
        for t in np.where(sel)[0]:
            nar = T[t] < -0.6
            mn.append(r[t][nar].mean()); mw.append(r[t][~nar].mean())
            sn.append(r[t][nar].std()); sw.append(r[t][~nar].std())
            rms.append(np.sqrt((r[t] ** 2).mean()))
        a = lambda v: [float(np.median(np.abs(v))), float(np.max(np.abs(v)))]
        res[f"{lo}-{hi}"] = {"n": int(sel.sum()), "narrow_mean_abs_med_max": a(mn), "wide_mean_abs_med_max": a(mw),
                             "narrow_spread_med_max": a(sn), "wide_spread_med_max": a(sw), "rms_med_max": a(rms)}
    out[arm] = res
print(json.dumps(out, indent=1))

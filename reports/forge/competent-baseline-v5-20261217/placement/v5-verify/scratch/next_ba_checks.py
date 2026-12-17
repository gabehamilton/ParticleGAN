# Read-only: residual r = rows - T at the 5 terminal check steps (post-update index s-1 holds step s), dev proxy arms.
import sys, numpy as np
from pathlib import Path
D = Path(sys.argv[1])
for arm in ["V2G", "BA"]:
    z = np.load(D / f"proxy__{arm}" / "telemetry.npz")
    steps, T, X = z["steps"], z["T"][..., 0], z["rows"][..., 0]
    row = []
    for s in (1000, 1050, 1100, 1150, 1200):
        t = int(np.where(steps == s)[0][0]); r = X[t] - T[t]; nar = T[t] < -0.6
        row.append(f"{s}: nar {r[nar].mean():+.4f} wide {r[~nar].mean():+.4f} rms {np.sqrt((r**2).mean()):.4f}")
    print(arm, "steps", int(steps.min()), int(steps.max())); print("  " + "\n  ".join(row))

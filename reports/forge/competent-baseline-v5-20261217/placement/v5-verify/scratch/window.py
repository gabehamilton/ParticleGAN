import json,sys
from pathlib import Path
import numpy as np
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib"))
import preh1_law, rank_v3
card=json.load(open(V5/"preh1/api-line1d-preh1-exact.json"))
R=V5/"runs/api-line1d-preh1-exact"
for rec in ["t4_nash_v3_placement_v2","t4_nash_v3_placement"]:
    tap=json.load(open(R/rec/"exact-tap.json")); z=np.load(R/rec/"exact-tables.npz")
    checks=[{"step":r["step"],"metrics":preh1_law.score_table(preh1_law.IDENTITY,z[f"step{r['step']}"],r["table_sha256"])} for r in tap["records"]]
    try:
        ws=rank_v3.window_summary(card,rank_v3.terminal_window(checks))
    except Exception as e:
        print("ERR",repr(e)); continue
    print(rec,"steps",ws["steps"],"v1",ws["v1"],"v1_step",ws["v1_step"],"binding",ws["binding_gate"],"passes",ws["terminal_passes"])
    print("  max_e per check",[round(c["max_e"],4) for c in ws["per_check"]], [c["binding"] for c in ws["per_check"]])

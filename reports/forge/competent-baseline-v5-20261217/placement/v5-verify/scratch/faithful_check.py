import json, sys, hashlib
from pathlib import Path
import numpy as np
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib"))
import preh1_law
card=json.load(open(V5/"preh1/api-line1d-preh1-exact.json"))
G=card["thresholds"]["gates"]
def passes(m):
    out={}
    for k,g in G.items():
        n=k.rstrip("<>=");v=m[n];t=g["tau"] if "tau" in g else g["raw_threshold"]
        out[n]=(v,g["raw_threshold"], v<=g["raw_threshold"] if "<=" in k else v>=g["raw_threshold"])
    return out
R=V5/"runs/api-line1d-preh1-exact"
res={}
Z={}
for rec in ["t4_nash_v3_placement_v2","t4_nash_v3_placement"]:
    d=R/rec; tap=json.load(open(d/"exact-tap.json")); z=np.load(d/"exact-tables.npz"); Z[rec]=(tap,z)
    rows=[]
    for r in tap["records"]:
        t=z[f"step{r['step']}"]
        sha=hashlib.sha256(np.ascontiguousarray(t.astype(np.float32)).tobytes()).hexdigest()
        m=preh1_law.score_table(preh1_law.IDENTITY,t,r["table_sha256"])
        p=passes(m)
        rows.append((r["step"],sha==r["table_sha256"],all(v[2] for v in p.values()),{k:round(v[0],5) for k,v in p.items()},[k for k,v in p.items() if not v[2]]))
    res[rec]=rows
    print("==",rec, "dtype/shape",z["step0"].dtype,z["step0"].shape)
    for x in rows: print(x)
print("== byte compare v2 vs placement per step")
a,b=Z["t4_nash_v3_placement_v2"][1],Z["t4_nash_v3_placement"][1]
for r in Z["t4_nash_v3_placement_v2"][0]["records"]:
    s=r["step"]; print(s, np.array_equal(a[f"step{s}"],b[f"step{s}"]), a[f"step{s}"].tobytes()==b[f"step{s}"].tobytes(), float(np.abs(a[f"step{s}"]-b[f"step{s}"]).max()))

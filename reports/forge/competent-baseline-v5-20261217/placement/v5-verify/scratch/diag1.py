import sys, json, numpy as np
from pathlib import Path
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib"))
import preh1_law, exact_eval, line3_law, tables
L=preh1_law.DECLARED; K=3; a=[90,51,115]; off=[0,90,141]
def per(x):
    """per-component stats given cell-assigned x (256,)"""
    m=exact_eval.line3_exact_metrics(x.reshape(-1,1).astype(np.float64),None,law=L,rows=256)
    return m
def comp_x(x):
    c=L.cell_index(x); return [np.sort(x[c==k]) for k in range(K)]
out={}
# oracle / witness
W=tables.line3_witness(tables.as_line3_law(L),256)
m=per(W[:,0]); print("witness",{k:m[k] for k in ("comp_ks_by_k","comp_w1_by_k","comp_ks","comp_w1","mix_ks")})
out["witness"]={k:m[k] for k in ("comp_ks_by_k","comp_w1_by_k","comp_ks","comp_w1","mix_ks","comp_w1_raw_by_k")}
card=json.load(open(V5/"preh1/api-line1d-preh1-exact.json"))
print("tau",card["thresholds"]["gates"]["comp_ks<="]["tau"],card["thresholds"]["gates"]["comp_w1<="]["tau"],card["thresholds"]["gates"]["mix_ks<="]["tau"])
print("witness in card:",json.dumps(card["admission"]["references"].get("witness",card["admission"]["references"]))[:600] if isinstance(card["admission"]["references"],dict) else "")
res={}
for rec in ["t4_nash_v3_placement_v2","t4_nash_v3_placement","t4_nash_v3","unified_v20"]:
    z=np.load(V5/"runs/api-line1d-preh1-exact"/rec/"exact-tables.npz")
    res[rec]={}
    for s in range(900,1201,50):
        x=z[f"step{s}"][:,0].astype(np.float64)
        m=per(x)
        res[rec][s]={k:m[k] for k in ("comp_ks_by_k","comp_w1_by_k","comp_w1_raw_by_k","comp_ks","comp_w1","mix_ks","cell_masses")}
        print(rec,s,"ks_k",np.round(m["comp_ks_by_k"],4),"w1n_k",np.round(m["comp_w1_by_k"],4),"mix",round(m["mix_ks"],4))
out["res"]=res
json.dump(out,open(sys.argv[2],"w"),indent=1,default=float)

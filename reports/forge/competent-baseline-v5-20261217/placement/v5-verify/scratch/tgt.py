import sys, json, numpy as np, torch
from pathlib import Path
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib"))
sys.path.insert(0, str(Path(sys.argv[2])))  # candidate checkout for lib.toy_models if needed
import preh1_law, exact_eval
rec=sys.argv[3]
d=V5/"runs/api-line1d-preh1-exact"/rec
s=torch.load(d/"host/final-state.pt",map_location="cpu",weights_only=False)
tr=s["trainer"]; pl=tr["placement"]
print("placement keys",list(pl.keys()), "updates",pl["updates"],"count",pl["count"], "table",pl["table"].shape)
print("G keys",list(tr["models"]["G"].keys())[:6]); print("prior keys",{k:tuple(v.shape) for k,v in tr["models"]["prior"].items()})
T=pl["table"][:,0].numpy().astype(np.float64)
np.save(sys.argv[4],T)
z=np.load(d/"exact-tables.npz")["step1200"][:,0].astype(np.float64)
print("T sorted?",bool(np.all(np.diff(T)>=0)), "corr rank", float(np.corrcoef(np.argsort(np.argsort(T)),np.argsort(np.argsort(z)))[0,1]))
print("served-vs-target: rms",float(np.sqrt(np.mean((z-T)**2))),"max",float(np.abs(z-T).max()))
L=preh1_law.DECLARED
for nm,x in (("served1200",z),("target T",T)):
    m=exact_eval.line3_exact_metrics(x.astype(np.float32).astype(np.float64).reshape(-1,1),None,law=L,rows=256)
    print(nm,"ks_k",np.round(m["comp_ks_by_k"],4),"w1_k",np.round(m["comp_w1_by_k"],4),"mix",round(m["mix_ks"],4),"cells",m["cell_masses"])

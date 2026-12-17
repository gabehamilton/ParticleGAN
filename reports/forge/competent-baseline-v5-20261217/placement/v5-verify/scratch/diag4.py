import sys, json, numpy as np
from pathlib import Path
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib"))
import proxy_law, exact_eval
P=proxy_law.DECLARED
print("proxy law",P.means,P.sds,P.masses,P.alloc,"gates tau: w1_rel .119044 log_sd .0446571 mix_ks .0203687")
from scipy import special
rows={}
for tag,base in (("v2","runs/api-line1d-proxy-exact/t4_nash_v3_placement_v2"),("placement_v1","runs/_anchors/api-line1d-proxy-exact/t4_nash_v3_placement")):
    z=np.load(V5/base/"exact-tables.npz"); rows[tag]=[]
    for s in range(1000,1201,50):
        x=z[f"step{s}"][:,0].astype(np.float64)
        m=proxy_law.exact_metrics(x.reshape(-1,1),None,law=P)
        c=P.cell_of(x); out=[]
        for k in range(2):
            xs=np.sort(x[c==k]); n=len(xs); ks=exact_eval.weighted_ks(xs,np.full(n,1/n),lambda t,k=k:P.cdf_k(k,t))
            q=P.quantile_k(k,(np.arange(n)+.5)/n); d=xs-q
            out.append((ks,float(d.mean()),float(xs.std()/P.sds[k]),n))
        print(tag,s,"w1_rel",np.round(m["comp_w1_rel_per"],4),"log_sd",np.round(m["comp_log_sd_per"],4),"mix_ks %.4f"%m["mix_ks"],"| KS_k",[round(o[0],4) for o in out],"shift_k",[round(o[1],4) for o in out],"shift/sd",[round(o[1]/P.sds[i],3) for i,o in enumerate(out)])
        rows[tag].append(dict(step=s,w1_rel=m["comp_w1_rel"],w1_rel_per=m["comp_w1_rel_per"],log_sd=m["comp_log_sd"],mix_ks=m["mix_ks"],ks_k=[o[0] for o in out],shift_k=[o[1] for o in out]))
json.dump(rows,open(sys.argv[2],"w"),indent=1,default=float)
# ideal witness in proxy law: KS per comp
Xw=proxy_law.proxy_witness(P); print("proxy witness type",type(Xw))

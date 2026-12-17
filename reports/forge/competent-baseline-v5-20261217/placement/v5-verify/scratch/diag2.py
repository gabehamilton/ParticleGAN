import sys, json, numpy as np
from pathlib import Path
from scipy import optimize
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib")); SC=Path(sys.argv[2])
import preh1_law, exact_eval, line3_law, tables, proxy_law
L=preh1_law.DECLARED; a=[90,51,115]; off=[0,90,141]; names=["uniform","normal","laplace"]
W=tables.line3_witness(tables.as_line3_law(L),256)[:,0]
def decomp(x):
    """per-component signed decomposition vs witness quantiles; x (256,) float64"""
    c=L.cell_index(x); out=[]
    for k in range(3):
        comp=L.components[k]; xs=np.sort(x[c==k]); n=len(xs); q=np.sort(W[off[k]:off[k]+a[k]])
        d=xs-q                                   # location units
        u=comp.cdf(xs)-(np.arange(n)+.5)/n       # cdf units
        r=np.arange(n)/(n-1)
        # KS exact via weighted_ks
        ks=exact_eval.weighted_ks(xs,np.full(n,1/n),comp.cdf)
        # argmax of |cdf discrepancy| in rank fraction and sign
        Fl=np.arange(n)/n; Fr=(np.arange(n)+1)/n; F=comp.cdf(xs)
        dev=np.maximum(Fr-F,F-Fl); sdev=np.where(Fr-F>=F-Fl,1,-1)  # +1: table CDF above law
        j=int(np.argmax(np.maximum(Fr-F,F-Fl)))
        # shift/scale in location: d = s0 + s1*(q-mean q)
        A=np.vstack([np.ones(n),q-q.mean()]).T; (s0,s1),*_=np.linalg.lstsq(A,d,rcond=None)
        res=d-A@np.array([s0,s1])
        e=Fr-F; # right-limit discrepancy
        out.append(dict(comp=names[k],n=n,ks=float(ks),w1n=None,mean_shift=float(d.mean()),
            sd_ratio=float(xs.std()/comp.sd),scale_slope=float(s1),affine_resid_rms=float(res.std()),
            d_rms=float(np.sqrt((d**2).mean())),d_first10pct=float(d[:max(1,n//10)].mean()),d_last10pct=float(d[-max(1,n//10):].mean()),
            ks_rows=float(ks*n),ks_argmax_rankfrac=float(j/(n-1)),ks_sign=int(sdev[j]),
            cdf_mean_dev=float(u.mean()),cdf_max_abs_u=float(np.abs(u).max()),
            peak_pdf=float(comp.max_pdf),lag1=float(np.corrcoef(d[:-1],d[1:])[0,1])))
    return out
if __name__=="__main__":
    res={}
    for rec in ("t4_nash_v3_placement_v2","t4_nash_v3_placement"):
        z=np.load(V5/"runs/api-line1d-preh1-exact"/rec/"exact-tables.npz"); res[rec]={}
        for s in range(1000,1201,50):
            x=z[f"step{s}"][:,0].astype(np.float64); res[rec][s]=decomp(x)
            print(rec,s)
            for r in res[rec][s]:
                print("  %-8s ks=%.4f (%.2f rows @rank %.2f sign %+d) shift=%+.4f sdratio=%.3f slope=%+.3f affres=%.4f drms=%.4f f10=%+.4f l10=%+.4f lag1=%.2f"%(r['comp'],r['ks'],r['ks_rows'],r['ks_argmax_rankfrac'],r['ks_sign'],r['mean_shift'],r['sd_ratio'],r['scale_slope'],r['affine_resid_rms'],r['d_rms'],r['d_first10pct'],r['d_last10pct'],r['lag1']))
    # witness and target T
    for nm,x in (("witness",W),("T_v2",np.load(SC/"T_v2.npy")),("T_pl",np.load(SC/"T_pl.npy"))):
        res[nm]=decomp(x.astype(np.float32).astype(np.float64)); print(nm,[ (r['comp'],round(r['ks'],4),round(r['mean_shift'],4),round(r['sd_ratio'],3)) for r in res[nm]])
    # ideal pooled midpoint-quantile table Q_mix((r+.5)/256) (law masses vs allocation)
    for label,wts in (("pooled_alloc",L.p),("pooled_declared",np.array(L.masses))):
        f=lambda t,u: float(line3_law.mixture_cdf(np.array([t]),law=L,weights=wts)[0]-u)
        Tid=np.array([optimize.brentq(f,-6,6,args=((r+.5)/256,),xtol=1e-13) for r in range(256)])
        m=exact_eval.line3_exact_metrics(Tid.astype(np.float32).astype(np.float64).reshape(-1,1),None,law=L,rows=256)
        print(label,"ks_k",np.round(m["comp_ks_by_k"],5),"w1_k",np.round(m["comp_w1_by_k"],5),"mix",m["mix_ks"],"cells",m["cell_masses"])
        res[label]={k:m[k] for k in ("comp_ks_by_k","comp_w1_by_k","mix_ks","cell_masses","comp_ks","comp_w1")}
    # sensitivity: KS gained per unit coherent shift = peak pdf (analytic)
    # coherent shift needed to reach tau
    tau_ks=0.0208742; tau_w1=0.0508271
    for k in range(3):
        c=L.components[k]; print(names[k],"sd",round(c.sd,4),"peak pdf",round(c.max_pdf,3),"shift-to-tau KS (loc units, from 0)",round(tau_ks/c.max_pdf,5),"=",round(tau_ks/c.max_pdf/c.sd,4),"sd; W1norm tau shift = ",round(tau_w1,4),"sd =",round(tau_w1*c.sd,5),"loc;  mean row spacing at peak",round(1/(a[k]*c.max_pdf),5))
    json.dump(res,open(sys.argv[3],"w"),indent=1,default=float)

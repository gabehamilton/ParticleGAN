import sys, json, numpy as np
from pathlib import Path
V5=Path(sys.argv[1]); sys.path.insert(0,str(V5/"lib")); SC=Path(sys.argv[2])
import preh1_law, exact_eval
L=preh1_law.DECLARED; names=["uniform","normal","laplace"]
def ks_by(x):
    m=exact_eval.line3_exact_metrics(x.astype(np.float32).astype(np.float64).reshape(-1,1),None,law=L,rows=256); return m["comp_ks_by_k"],m["comp_w1_by_k"]
for rec,tf in (("t4_nash_v3_placement_v2","T_v2.npy"),("t4_nash_v3_placement","T_pl.npy")):
    x=np.load(V5/"runs/api-line1d-preh1-exact"/rec/"exact-tables.npz")["step1200"][:,0].astype(np.float64); T=np.load(SC/tf)
    e=x-T; c=L.cell_index(T); c2=L.cell_index(x)
    print(rec,"rows whose cell differs between T and x:",int((c!=c2).sum()))
    ksx,w1x=ks_by(x); ksT,w1T=ks_by(T)
    # counterfactuals: replace error with only component-mean shift; or remove component-mean shift
    xs=T.copy(); xr=x.copy()
    for k in range(3):
        xs[c==k]+=e[c==k].mean(); xr[c==k]-=e[c==k].mean()
    ks_s,w1_s=ks_by(xs); ks_r,w1_r=ks_by(xr)
    # local (neighbour-averaged in T order) coherent error: smooth e along sorted T with window 11
    for k in range(3):
        idx=np.where(c==k)[0]; o=idx[np.argsort(T[idx])]; ek=e[o]
        sm=np.convolve(ek,np.ones(11)/11,mode="same")
        print("  %-8s n=%d e_mean=%+.4f e_rms=%.4f e_rms_after_mean=%.4f smooth11_rms=%.4f rowspacing_med=%.4f  KS: x=%.4f T=%.4f T+meanshift=%.4f x-meanshift=%.4f | W1n: x=%.4f T=%.4f T+shift=%.4f x-shift=%.4f"%(
          names[k],len(idx),ek.mean(),np.sqrt((ek**2).mean()),ek.std(),np.sqrt((sm[5:-5]**2).mean()),np.median(np.diff(np.sort(T[idx]))),
          ksx[k],ksT[k],ks_s[k],ks_r[k],w1x[k],w1T[k],w1_s[k],w1_r[k]))
        # fraction of rank swaps: rows whose order within component differs
        rt=np.argsort(np.argsort(T[idx])); rx=np.argsort(np.argsort(x[idx]))
        print("           rank displacement x vs T: mean|dr|=%.2f max=%d"%(np.abs(rt-rx).mean(),np.abs(rt-rx).max()))

import json, numpy as np
from scipy.stats import norm, uniform, laplace
V5='/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5/'
tap=json.load(open(V5+'runs/api-line1d-preh1-exact/t4_nash_v3_placement_v2/exact-tap.json'))
z=np.load(V5+'runs/api-line1d-preh1-exact/t4_nash_v3_placement_v2/exact-tables.npz')
cdfs=[uniform(-3.05,0.94).cdf, norm(-0.9,0.18).cdf, laplace(1.65,0.11).cdf]
bnd=[-1.86,0.40]; mass=[.35,.20,.45]
def ks(x,cdf):
    x=np.sort(x); n=len(x); F=cdf(x)
    return max(np.max(F-np.arange(n)/n), np.max((np.arange(n)+1)/n-F))
def mixcdf(x): return sum(m*c(x) for m,c in zip(mass,cdfs))
for s in (1000,1100,1200):
    X=z[f'step{s}'][:,0].astype(float) if f'step{s}' in z.files else None
    if X is None: print(z.files[:5]); break
    cells=[X[X<bnd[0]], X[(X>=bnd[0])&(X<bnd[1])], X[X>=bnd[1]]]
    print(s,[len(c) for c in cells],'comp_ks',[round(ks(c,cd),5) for c,cd in zip(cells,cdfs)],'mix_ks',round(ks(X,mixcdf),5))

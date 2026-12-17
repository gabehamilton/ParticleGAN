import sys, numpy as np
sys.path.insert(0,'/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5/lib')
sys.path.insert(0,'/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5')
import exact_eval as E
R='/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5/runs/'
for i in ['api-ring8-acquire-exact','api-ring8-hold-exact']:
    z=np.load(R+i+'/t4_nash_v3_placement_v2/exact-tables.npz')
    ks=sorted([k for k in z.files if k.startswith('step')],key=lambda s:int(s[4:]))
    for k in ks:
        s=int(k[4:])
        if s in (0,600,900,1000,1100,1150,1200,1300,1500,1800,2100,2400) or True:
            if s%100==0 or s>=1100:
                m=E.ring8_exact_metrics(z[k])
                print(i,s,round(m['max_radial_ks'],4),'thr .0366', 'covmax',round(m['max_cov_eigen'],3),'covmin',round(m['min_cov_eigen'],3))

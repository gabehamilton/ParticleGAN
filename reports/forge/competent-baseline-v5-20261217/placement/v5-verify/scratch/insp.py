import sys, torch, numpy as np
d=sys.argv[1]
o=np.load(d+"/host/observations.npz"); print({k:(o[k].shape,o[k].dtype) for k in o.files})
s=torch.load(d+"/host/final-state.pt",map_location="cpu",weights_only=False)
def walk(x,p="",depth=0):
    if isinstance(x,dict):
        for k,v in x.items():
            if depth<2: walk(v,p+"/"+str(k),depth+1)
            else: print(p+"/"+str(k),type(v).__name__)
    elif hasattr(x,'shape'): print(p,tuple(x.shape),x.dtype)
    else: print(p,type(x).__name__)
walk(s)

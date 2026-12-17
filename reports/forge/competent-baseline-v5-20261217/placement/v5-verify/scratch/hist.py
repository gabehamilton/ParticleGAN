import sys, torch
s=torch.load(sys.argv[1]+"/host/final-state.pt",map_location="cpu",weights_only=False)["trainer"]
p=s["placement"]; print("lo",p["lo"].tolist(),"width",p["width"].tolist(),"bins",p["hist"].shape,"range",(p["lo"]+p["width"]*p["hist"].shape[1]).tolist())
print("opt state keys", {k:(len(v) if hasattr(v,'__len__') else v) for k,v in s["placement_optimizer"].items()})
print("param_groups",[{k:v for k,v in g.items() if k!='params'} for g in s["placement_optimizer"]["param_groups"]])
print("lr base",s["initial_lrs"], [ (g.get('lr'),g.get('betas')) for g in s['optimizers'][0]['param_groups']] if isinstance(s['optimizers'][0],dict) else '')

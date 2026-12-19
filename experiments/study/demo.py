"""Embed official polygon outlines and held-out daily metrics in a standalone file."""
import json
from pathlib import Path
import numpy as np
from figures import get_maps, daily

regions,records=get_maps()
shapes=[]
for zone,record in regions.iterrows():
    location=records[zone][1].simplify(44,preserve_topology=True)
    for part in getattr(location,"geoms",[location]):
        shapes.append((zone,np.asarray(part.exterior.coords)))
extent=np.vstack([points for zone,points in shapes])
left,low=extent.min(axis=0)
right,high=extent.max(axis=0)
factor=540/(high-low)
width=round((right-left)*factor+12)
paths=[]
for zone,points in shapes:
    coords=(points-[left,high])*[factor,-factor]+6
    outline="M"+" ".join(f"{east:.1f},{north:.1f}" for east,north in coords)+"Z"
    paths.append({"zone":int(zone),"name":regions.at[zone,"name"],"path":outline,
                  "groups":(regions.loc[zone].iloc[1:].to_numpy(int)-1).tolist()})
pickup=np.loadtxt("data/pickup.txt",dtype=int)[-60:]
rush=np.loadtxt("data/rush.txt",dtype=int).reshape(-1,2,64)[-60:]
modes=[]
for method,key in zip([4,12,17],["cut","daily","peak"]):
    model=daily[(daily.rule==method)&(daily.month>=13)]
    assignment=np.eye(4,dtype=int)[regions[key].to_numpy()-1]
    windows=np.stack([pickup,rush[:,0],rush[:,1]],axis=1)@assignment
    assert len(model)==60
    for index,column in enumerate(["excess","morning","evening"]):
        load=windows[:,index]/windows[:,index].sum(axis=1,keepdims=True)
        np.testing.assert_allclose(np.maximum(0,np.max(abs(load-.25),axis=1)-.05),model[column],atol=1e-12)
    modes.append({"windows":windows.tolist(),"cut":model.cut.tolist()})
payload=json.dumps(dict(width=width,paths=paths,modes=modes),separators=(",",":")).replace("</","<\\/")
html=Path("demo.html.in").read_text(encoding="utf8")
Path("output/Manhattan.html").write_text(html.replace("__PAYLOAD__",payload),encoding="utf8")

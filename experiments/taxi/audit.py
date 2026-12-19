"""Independent recomputation from the edge list and published zone labels."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
p=Path(sys.argv[1]); keys=['lambda','method','seed']
initial=pd.read_csv(p/'initial.csv')
idx={z:i for i,z in enumerate(initial.zone)}
edges=pd.read_csv(p/'edges.csv'); d=edges.day.to_numpy()-1
a=edges.zone_i.map(idx).to_numpy();b=edges.zone_j.map(idx).to_numpy(); w=edges.trips.to_numpy()
den=np.bincount(d,weights=w)
scores=pd.read_csv(p/'days.csv').pivot(index=keys,columns='day',values='ratio')
runs=pd.read_csv(p/'runs.csv').set_index(keys)
labels=pd.read_csv(p/'labels.csv').set_index(keys)
assert len(labels)==len(runs)==len(scores)==242
B=int((p/'selected_budget.txt').read_text()); sizes=np.bincount(initial.balanced_spectral-1)
for key,row in labels.iterrows():
    lab=row.loc[[str(z) for z in initial.zone]].to_numpy(dtype=int)
    assert np.array_equal(np.bincount(lab),sizes)
    r=np.bincount(d,weights=w*(lab[a]!=lab[b]))/den
    assert np.max(abs(r-scores.loc[key].to_numpy()))<1e-10
    tr=d<21
    vol=(np.bincount(lab[a[tr]],w[tr])+np.bincount(lab[b[tr]],w[tr]))/(2*w[tr].sum())
    assert min(vol)>=.15-1e-12 and max(vol)<=.35+1e-12
    v=runs.loc[key];l=key[0]
    assert int(v.budget)==(0 if key[2]==-1 else B)
    assert np.allclose([v.train_J,v.test_mean,v.test_max,v.test_J],[(1-l)*r[:21].mean()+l*r[:21].max(),r[21:].mean(),r[21:].max(),(1-l)*r[21:].mean()+l*r[21:].max()],atol=1e-10,rtol=0)
print(p, 'verified 242 partitions / 7502 daily ratios, volumes, counts, budgets and objectives')

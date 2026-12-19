import csv,sys,time
from pathlib import Path
import numpy as np
from search import initialize,objective,rates,search,METHODS,State
P=Path(sys.argv[1])
def save(file,header,rows):
    with (P/file).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
ds=np.load(P/'daily.npz');W=ds['W'];ids=ds['ids'];n=len(ids)
den=W.sum(axis=(1,2))/2
M=W/den[:,None,None];train=M[:21]
mass=W[:21].sum(axis=(0,1)).astype(float);mass/=mass.sum()
raw,g0,rep=initialize(train,mass);start=State(train,g0,mass)
save('initial.csv',['zone','raw_spectral','balanced_spectral'],zip(ids,raw+1,g0+1))
ed=(W>0).sum(axis=(1,2))//2;active=(W.sum(axis=2)>0).sum(axis=1)
save('coverage.csv',['day','active','edges','density','trips'],zip(range(1,32),active,ed,ed/(n*(n-1)/2),den.astype(int)))
print(P,'nodes, repairs',n,rep,'raw shares',np.bincount(raw,weights=mass),'corrected',start.vol,'trips',int(den.sum()),flush=True)
pilot=[];gains=[];grid=[100,400,1600,6400];v0=objective(start.r,.5)
for B in grid:
    gain=[]
    for seed in [101,102,103]:
        for method in METHODS:
            g=search(train,mass,start,seed,B,.5,method)
            v=objective(rates(train,g),.5);gain.append(v0-v);pilot.append([B,seed,method,v])
    gains.append(np.median(gain)); print('pilot',B,gains[-1],flush=True)
save('pilot.csv',['budget','seed','method','train_J'],pilot)
B=next(b for b,g in zip(grid,gains) if g>=.6*max(gains)-1e-12)
(P/'selected_budget.txt').write_text(str(B)+'\n')
out=[];labels=[];daily=[]
for lam in [0,.5]:
    for method in ['spectral']+METHODS:
        for seed in ([-1] if method=='spectral' else range(20)):
            tic=time.perf_counter()
            g=g0 if seed==-1 else search(train,mass,start,seed,B,lam,method)
            sec=time.perf_counter()-tic
            r=rates(M,g);vol=np.bincount(g,weights=mass)
            out.append([lam,method,seed,0 if seed==-1 else B,objective(r[:21],lam),r[21:].mean(),r[21:].max(),objective(r[21:],lam),sec,*vol])
            labels.append([lam,method,seed,*g])
            daily.extend([lam,method,seed,i+1,v] for i,v in enumerate(r))
        print(lam,method,np.median([row[4:8] for row in out if row[:2]==[lam,method]],axis=0),flush=True)
save('runs.csv',['lambda','method','seed','budget','train_J','test_mean','test_max','test_J','seconds','vol0','vol1','vol2','vol3'],out)
save('labels.csv',['lambda','method','seed',*ids],labels)
save('days.csv',['lambda','method','seed','day','ratio'],daily)

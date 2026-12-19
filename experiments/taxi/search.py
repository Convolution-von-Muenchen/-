"""Equal-budget temporal graph partitioning. See README.md for the protocol."""
import numpy as np
EPS=1e-12
METHODS=['greedy','best5','kick','anneal','KL','beam']

def objective(r,lam):
    return (1-lam)*r.mean(axis=-1)+lam*r.max(axis=-1)

def rates(M,g):
    return .5*np.sum(M*(g[:,None]!=g[None,:]),axis=(1,2))

def initialize(M,mass):
    W=M.mean(axis=0)
    parts=[np.arange(len(W))]
    for level in range(2):
        halves=[]
        for ids in parts:
            A=W[np.ix_(ids,ids)]
            d=A.sum(axis=1)
            s=np.zeros_like(d); s[d>0]=1/np.sqrt(d[d>0])
            L=np.diag((d>0).astype(float))-s[:,None]*A*s
            f=np.linalg.eigh(L)[1][:,1]*s
            if f[np.argmax(abs(f))]<0: f=-f
            halves.extend(np.split(ids[np.argsort(f,kind='stable')],[len(ids)//2]))
        parts=halves
    raw=np.empty(len(W),dtype=int)
    for k,ids in enumerate(parts): raw[ids]=k
    g=raw.copy()
    a,b=np.triu_indices(len(g),1)
    def violation(x): return np.maximum(.15-x,0)+np.maximum(x-.35,0)
    repairs=0
    while True:
        vol=np.bincount(g,weights=mass,minlength=4)
        if violation(vol).sum()<EPS: return raw,g,repairs
        d=mass[b]-mass[a]
        gain=violation(vol[g[a]]+d)+violation(vol[g[b]]-d)-violation(vol[g[a]])-violation(vol[g[b]])
        gain[g[a]==g[b]]=np.inf
        k=gain.argmin()
        if gain[k]>=-EPS: raise ValueError('No improving volume repair')
        i,j=a[k],b[k];g[i],g[j]=g[j],g[i];repairs+=1

class State:
    def __init__(self,M,g,mass):
        self.g=g.copy();self.r=rates(M,g)
        self.vol=np.bincount(g,weights=mass,minlength=4)
        self.H=np.stack([M[:,:,g==i].sum(axis=2) for i in range(4)],axis=2)
        self.last=(-1,-1)
    def swap(self,p,M,mass):
        val,a,b,r=p
        c=object.__new__(State)
        i,j=self.g[a],self.g[b]
        c.g=self.g.copy(); c.g[a],c.g[b]=j,i
        c.r=r.copy();c.vol=self.vol.copy()
        c.vol[i]+=mass[b]-mass[a];c.vol[j]-=mass[b]-mass[a]
        delta=M[:,:,b]-M[:,:,a]
        c.H=self.H.copy();c.H[:,:,i]+=delta;c.H[:,:,j]-=delta
        c.last=(min(a,b),max(a,b))
        return c

def search(M,mass,start,seed,budget,lam,method):
    rng=np.random.default_rng(seed)
    used=0;pool=[];pos=0
    n=len(start.g); best=start; bestval=objective(best.r,lam)
    def options(s,k,locks=None):
        nonlocal used,pool,pos
        pairs=[]
        while len(pairs)<min(k,budget-used):
            if pos==len(pool): pool=rng.integers(n,size=(256,2));pos=0
            a,b=pool[pos];pos+=1
            i,j=s.g[a],s.g[b]
            if i==j or (locks is not None and (a in locks or b in locks)): continue
            vi=s.vol[i]+(mass[b]-mass[a]);vj=s.vol[j]-(mass[b]-mass[a])
            if min(vi,vj)<.15-EPS or max(vi,vj)>.35+EPS: continue
            pairs.append((a,b))
        a,b=np.asarray(pairs).T; i,j=s.g[a],s.g[b]; H=s.H
        d=H[:,a,i]-H[:,a,j]+H[:,b,j]-H[:,b,i]+2*M[:,a,b]
        r=s.r+d.T
        used+=len(a)
        return list(zip(objective(r,lam),a,b,r))
    def advance(s,p):
        nonlocal best,bestval
        c=s.swap(p,M,mass)
        if p[0]<bestval-EPS: best=c;bestval=p[0]
        return c
    s=start;front=[s]; stale=kicks=0;deadline=None
    if method=='anneal':
        cal=options(s,min(24,budget));v0=bestval
        uphill=[p[0]-v0 for p in cal if p[0]>v0+EPS]
        T0=(np.median(uphill) if uphill else .0001)/(-np.log(.25))
        p=min(cal,key=lambda p:p[0])
        if p[0]<v0-EPS:s=advance(s,p)
    while used<budget:
        if method=='KL':
            s=best;locks=set()
            for j in range(4):
                p=min(options(s,5,locks),key=lambda p:p[0]);s=advance(s,p);locks.update(p[1:3])
                if used==budget:break
        elif method=='beam':
            queue=[]
            for parent in front:
                queue.extend((p[0],parent,p) for p in options(parent,5))
                if used==budget:break
            nxt=[];seen=set()
            for val,parent,p in sorted(queue,key=lambda x:x[0]):
                a,b=p[1:3]
                if parent.last==(min(a,b),max(a,b)):continue
                g=parent.g.copy();g[a],g[b]=g[b],g[a];key=g.tobytes()
                if key in seen:continue
                seen.add(key);nxt.append(advance(parent,p))
                if len(nxt)==3:break
            front=nxt or [best]
        else:
            if method=='kick' and deadline is not None and used>=deadline:
                s=best;deadline=None;stale=0
            p=min(options(s,5 if method=='best5' else 1),key=lambda p:p[0])
            diff=p[0]-objective(s.r,lam);take=diff < -EPS
            if method=='anneal':
                T=T0*(.01**(used/budget))
                take=take or rng.random()<np.exp(-max(0,diff)/T)
            if method=='kick':
                if kicks==0 and stale>=30 and deadline is None:kicks=2;deadline=used+32
                if kicks:take=True;kicks-=1
            if take:s=advance(s,p);stale=0
            else:stale+=1
    assert used==budget
    assert np.array_equal(np.bincount(start.g),np.bincount(best.g))
    assert min(best.vol)>=.15-EPS and max(best.vol)<=.35+EPS
    assert np.max(abs(rates(M,best.g)-best.r))<1e-10
    return best.g

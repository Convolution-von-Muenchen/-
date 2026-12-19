"""Usage: python prepare.py ../intake/july.parquet ../intake/manhattan.npz
Optional third argument: NYC Open Data daily totals CSV (day,trips).
Dependencies for original data preparation only: duckdb, numpy.
"""
import csv,sys
from pathlib import Path
import numpy as np
import duckdb
root=Path(__file__).resolve().parent

def export(rows, folder):
    d,a,b,w=np.asarray(rows).astype(int).T
    W=np.zeros((31,263,263),dtype=np.int64)
    ok=(a!=b)&(a>=1)&(b>=1)&(a<=263)&(b<=263)
    np.add.at(W,(d[ok]-1,a[ok]-1,b[ok]-1),w[ok])
    W=W+W.transpose(0,2,1)
    ids=np.flatnonzero((W[:21].sum(axis=2)>0).all(axis=0))
    all_count=W.sum()//2
    W=W[:,ids][:,:,ids]
    day,i,j=np.where(np.triu(W,1)>0)
    p=root/folder
    p.mkdir(exist_ok=True)
    np.savez_compressed(p/'daily.npz',W=W.astype(np.int32),ids=ids+1)
    np.savetxt(p/'edges.csv',np.c_[day+1,ids[i]+1,ids[j]+1,W[day,i,j]],fmt='%d',delimiter=',',header='day,zone_i,zone_j,trips',comments='')
    print(folder,'nodes',len(ids),'cross-zone rides before/after cohort',all_count,W.sum()//2,flush=True)

if __name__=='__main__':
    path,man=sys.argv[1:3]
    rel=duckdb.read_parquet(path)
    # Local pickup date, as supplied by TLC (timestamps in its Parquet schemas may be tz-less).
    matrix=duckdb.sql("""select day(tpep_pickup_datetime),PULocationID,DOLocationID,count(*)
      from rel where tpep_pickup_datetime >= '2019-07-01' and tpep_pickup_datetime < '2019-08-01' group by all""").fetchall()
    actual=np.bincount([r[0] for r in matrix],weights=[r[3] for r in matrix])[1:].astype(int)
    if len(sys.argv)>3:
        c=list(csv.DictReader(open(sys.argv[3])))
        expected=np.array([int(r['trips']) for r in sorted(c,key=lambda r:int(r['day']))])
        print('daily differences parquet minus independent open-data snapshot',actual-expected,flush=True)
        np.savetxt(root/'source_totals.csv',np.c_[np.arange(1,32),actual,expected],fmt='%d',delimiter=',',header='day,parquet,open_data',comments='')
    export([r for r in matrix if None not in r], 'city')
    a,b,d,h,w=np.load(man)['arr_0'].T
    export(np.c_[d,a,b,w],'manhattan')

"""Independent rescoring. Segment 2019-11/12 was acquired only after locking rule 12."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components

OUT = Path("results")


def data(name):
    return np.loadtxt(f"data/{name}.txt",dtype=int)


def deviation(shares):
    return np.maximum(0, np.max(abs(shares-.25),axis=1)-.05)


def evaluate():
    calendar=data("calendar")
    months=calendar[:,0]
    weekday=pd.to_datetime(dict(year=2019+(months>12),month=(months-1)%12+1,day=calendar[:,1])).dt.day_of_week.to_numpy()<5
    pick=data("pickup")
    rush=data("rush").reshape(-1,2,64)
    adj=data("adj")
    od=data("od").reshape(-1,64,64)
    zones=data("zones")
    total=calendar[:,4]-calendar[:,5]
    assert np.array_equal(total,od.sum((1,2))-od.trace(axis1=1,axis2=2))
    assert np.array_equal(pick.sum(1),calendar[:,3])
    confirm=(months>=11)&(months<=12)
    periods={**{str(month):months==month for month in range(7,15)},'fall':(months==9)|(months==10),
             'confirm':confirm,'weekday':confirm&weekday,'weekend':confirm&~weekday,
             'future':months>12,'next_weekday':(months>12)&weekday,'next_weekend':(months>12)&~weekday}
    runs=np.loadtxt(OUT/"districts.txt")
    summary, daily, rows=[],[],[]
    baseline, selected=4,12
    for index,row in enumerate(runs):
        rule, beta, gamma, connected, lower, axis, steps = row[:7]
        stage = "start" if index+1<len(runs) and runs[index+1,0]==rule else "final"
        labels=row[11:].astype(int)
        assign=np.eye(4)[labels-1]
        parts=connected_components(adj*(labels[:,None]==labels[None,:]),directed=False,return_labels=False)
        assert not connected or parts==4
        shares=pick@assign/pick.sum(axis=1,keepdims=True)
        local_vol=pick[:31].sum(0)@assign/pick[:31].sum()
        assert np.all((assign.sum(0)>=5)&(assign.sum(0)<=36))
        assert np.max(abs(local_vol-.25))<=.25-lower+1e-10
        fragments=(adj*(labels[:,None]!=labels[None,:])).sum()/adj.sum()
        crossed=od[:,labels[:,None]!=labels[None,:]].sum(axis=1)
        rate=crossed/total
        excess=deviation(shares)
        peak=[deviation(period@assign/period.sum(axis=1,keepdims=True)) for period in rush.transpose(1,0,2)]
        base=.5*(rate[:31].mean()+rate[:31].max())
        loss=np.mean([excess[:31],peak[0][:31],peak[1][:31]]) if rule==17 else excess[:31].mean()
        objective=(0 if rule==18 else base)+beta*fragments+gamma*loss
        if rule in (1,2): objective=fragments
        np.testing.assert_allclose(row[7:11],[base,fragments,loss,.25-max(abs(local_vol-.25))],atol=1e-10,rtol=0)
        by_group=od@assign
        balance=.5*np.abs((od.sum(axis=2)@assign)-by_group.sum(axis=1)).sum(axis=1)
        for name,keep in periods.items():
            summary.append([int(rule),stage,name,int(steps),int(axis),parts,fragments,keep.sum(),
                            rate[keep].mean(),rate[keep].max(),crossed[keep].sum(),excess[keep].mean(),
                            int((excess[keep]>1e-12).sum()),int((excess[keep]>.02).sum()),
                            shares[keep].min(),shares[keep].max(),peak[0][keep].mean(),peak[1][keep].mean(),
                            np.mean(balance[keep]/calendar[keep,4]),objective])
        if stage=="final":
            rows.append(labels)
            for day in range(len(od)):
                daily.append([int(rule),*calendar[day,:2],rate[day],excess[day],*shares[day],peak[0][day],peak[1][day]])
    table=pd.DataFrame(summary,columns=("rule stage period steps axis pieces split days cut worst cross_count excess violations "
                     "large_violations low high morning evening net_fraction train_objective").split())
    assert table.groupby(['rule','stage','period']).size().max()==1
    assert (table[table.period=='7'].groupby('rule',sort=False).train_objective.diff().dropna()<=1e-10).all()
    table.to_csv(OUT/"traffic.csv",index=False)
    table=table[table.stage=='final']
    validation=table[(table.period=='8')&table.rule.between(4,12)&(table.excess<=.001)]
    winner=validation.sort_values(["cut","rule"]).iloc[0]
    assert winner.rule==selected
    print("August validation", validation[['rule','cut','excess']].round(6).to_string(index=False))
    pd.DataFrame(np.array(rows).T,index=zones).to_csv(OUT/"district_map.csv",index_label="zone")
    details=pd.DataFrame(daily,columns="rule month day cut excess load1 load2 load3 load4 morning evening".split())
    details.to_csv(OUT/"traffic_daily.csv",index=False)
    print(table[(table.period=='confirm')|((table.rule.isin([4,12])) &
        table.period.isin(['fall','weekday','weekend','11','12']))].drop(columns=['stage','train_objective']).round(5).to_string(index=False))
    rng=np.random.default_rng(1269)
    output=[]
    for reference in [baseline,1,3,7,17,18]:
        for period in ['fall','confirm','future']:
            chosen=periods[period]
            num=chosen.sum()
            starts=rng.integers(0,num-6,size=(5000,(num+6)//7))
            blocks=(starts[:,:,None]+np.arange(7)).reshape(5000,-1)[:,:num]
            for field in ["cut","excess","morning","evening"]:
                values=details[details.rule==selected][field].to_numpy()[chosen]-details[details.rule==reference][field].to_numpy()[chosen]
                output.append([reference,period,field,values.mean(),*np.quantile(values[blocks].mean(axis=1),[.025,.975])])
    intervals=pd.DataFrame(output,columns="vs period field change low high".split())
    print(intervals[intervals.vs==baseline].round(6).to_string(index=False))
    intervals.to_csv(OUT/"block_intervals.csv",index=False)
    fullcity(months)
    rolling(months,adj,od,total,pick,rush)


def rolling(months,adj,od,total,pick,rush):
    rows=[]
    for month,name in enumerate(['districts','aug','sep','oct','nov'],7):
        runs=np.loadtxt(OUT/f"{name}.txt")
        train=months==month
        test=months==month+1
        for num in (4,12,14,15,16,17,18):
            selected=runs[runs[:,0]==num]
            if not len(selected): continue
            row=selected[-1]
            labels=row[11:].astype(int)
            mask=labels[:,None]!=labels[None,:]
            assert connected_components(adj*(~mask),directed=False,return_labels=False)==4
            assign=np.eye(4)[labels-1]
            fractions=pick[train].sum(0)@assign/pick[train].sum()
            assert np.all((fractions>=.15)&(fractions<=.35))
            rate=od[:,mask].sum(1)/total
            gaps=[deviation(matrix@assign/matrix.sum(axis=1,keepdims=True))
                  for matrix in (pick,rush[:,0],rush[:,1])]
            loss=np.mean(np.vstack(gaps)[:,train]) if num==17 else gaps[0][train].mean()
            np.testing.assert_allclose(row[7:10],[(rate[train].mean()+rate[train].max())/2,
                                        adj[mask].sum()/adj.sum(),loss],rtol=0,atol=1e-10)
            rows.append([month,month+1,num,rate[test].mean(),*[gap[test].mean() for gap in gaps],
                         (gaps[0][test]>1e-12).sum()])
    rolling_table=pd.DataFrame(rows,columns="train test rule cut excess morning evening violations".split())
    rolling_table.to_csv(OUT/"rolling.csv",index=False)
    print(rolling_table.groupby("rule").mean().round(5).to_string())


def fullcity(months):
    results=pd.read_csv("../review/scores.csv")
    groups=pd.read_csv("../review/partitions.csv")
    assert groups.columns[3:].astype(int).tolist()==np.load("../taxi/city/daily.npz")["ids"].tolist()
    cuts=data("city_cross")
    endpoint=data("city_endpoint")
    assert np.array_equal(endpoint.sum(axis=1),cuts[:,0]*2)
    scores=cuts[:,1:]/cuts[:,:1]
    np.testing.assert_allclose(scores[21:31].mean(axis=0),results.test_mean,atol=1e-12)
    for name,mask in [("Aug",months==8),("fall",(months==9)|(months==10)),("confirm",(months>=11)&(months<=12)),("future",months>=13)]:
        results[name]=scores[mask].mean(axis=0)
        worst=[]
        for group in groups.iloc[:,3:].to_numpy(dtype=int):
            frac=endpoint[mask]@np.eye(4)[group]/endpoint[mask].sum(axis=1,keepdims=True)
            worst.append(np.max(abs(frac-.25),axis=1).mean())
        results[name+"_maxdev"]=worst
    results.to_csv(OUT/"city_transfer.csv",index=False)
    print(results[results.method=="kick"].groupby("beta")[["components","split_fraction","test_mean","Aug","fall","confirm","confirm_maxdev"]].median())
    print("record totals",data("calendar")[:,2:].sum(axis=0))


if __name__=="__main__":
    evaluate()

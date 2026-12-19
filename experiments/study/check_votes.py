"""Robustness to voter activity, support propensity, and large election pools."""
import numpy as np
import pandas as pd
from evaluate_social import DATA, OUT, load


def main():
    rng = np.random.default_rng(8546)
    votes = load(DATA, "votes")
    group = load(OUT, "wiki_groups")[:,3]
    ballot = np.zeros((votes[:,2].max()+1,600),int)
    np.add.at(ballot, (votes[:,2],votes[:,1]),votes[:,3])
    ballot = np.sign(ballot)
    year = np.zeros(len(ballot),int)
    year[votes[:,2]]=votes[:,0]
    total = abs(ballot).sum(1)
    train = ballot[(year<=2009)&(total>=4)]
    participation = np.abs(train).sum(0)
    share = (train>0).sum(0)/participation
    strata = np.asarray(pd.qcut(share,10,labels=False,duplicates="drop"))*5+np.asarray(pd.qcut(participation,5,labels=False,duplicates="drop"))
    partitions = np.tile(group,(1001,1))
    for key in np.unique(strata):
        positions=np.flatnonzero(strata==key)
        partitions[1:,positions]=rng.permuted(partitions[1:,positions],axis=1)
    print("training support rate by side",[(share[group==slot].mean(), participation[group==slot].mean()) for slot in (0,1)])
    result=[]
    for minimum in (4,8,12,20):
        test=ballot[(year>2009)&(total>=minimum)]
        source = partitions.astype(float)
        positive=(test>0).astype(float)
        negative=(test<0).astype(float)
        support=source@positive.T
        oppose=source@negative.T
        rest_support=positive.sum(1)-support
        rest_oppose=negative.sum(1)-oppose
        cross=support*rest_oppose+oppose*rest_support
        pairs=(support+oppose)*(rest_support+rest_oppose)
        within=support*oppose+rest_support*rest_oppose
        size=abs(test).sum(1)
        inside=size*(size-1)/2-pairs
        pooled=cross.sum(1)/pairs.sum(1)-within.sum(1)/inside.sum(1)
        valid=((support[0]+oppose[0])>=2)&((rest_support[0]+rest_oppose[0])>=2)
        gaps=cross[0,valid]/pairs[0,valid]-within[0,valid]/inside[0,valid]
        resample=rng.choice(gaps,size=(5000,len(gaps)),replace=True).mean(1)
        result.append([minimum,len(test),pooled[0],*np.quantile(pooled[1:],[.025,.975]),
                    (1+(pooled[1:]>=pooled[0]).sum())/1001,valid.sum(),gaps.mean(),*np.quantile(resample,[.025,.975])])
    table=pd.DataFrame(result,columns="min_ballots contests gap null_low null_high perm_p common_contests equal_gap boot_low boot_high".split())
    table.to_csv(OUT/"vote_stress.csv",index=False)
    print(table.round(5).to_string(index=False))


if __name__=="__main__":
    main()

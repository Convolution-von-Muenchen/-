"""Independent verification of local optimality, sampling denominators and printed metrics."""
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd
import networkx as nx

root = Path("results")


def data(key):
    return np.loadtxt("data/"+key+".txt",dtype=int)


def check_districts():
    borders=data("adj")
    graph=nx.from_numpy_array(borders)
    assert nx.is_connected(graph) and graph.number_of_edges()==138
    orders=data("od").reshape(-1,64,64)
    pickup=data("pickup")
    rush=data("rush").reshape(-1,2,64)
    margins=data("calendar")
    checked=0
    for month,source in enumerate(["districts","aug","sep","oct","nov"],7):
        train=margins[:,0]==month
        first,second=np.triu_indices(64,1)
        weights=orders[train][:,first,second]+orders[train][:,second,first]
        weights=weights/weights.sum(axis=1,keepdims=True)
        origin=pickup[train]
        matrix=np.loadtxt(root/(source+".txt"))
        for rule in np.unique(matrix[:,0]):
            row=matrix[matrix[:,0]==rule][-1]
            beta,gamma,connected,minimum=row[1:5]
            labels=row[11:].astype(int)
            loads=origin if rule!=17 else np.vstack([origin,*rush[train].transpose(1,0,2)])
            fractions=loads/loads.sum(axis=1,keepdims=True)
            def value(part):
                different=part[first]!=part[second]
                rate=weights[:,different].sum(axis=1)
                shares=np.stack([fractions[:,part==group].sum(axis=1) for group in range(1,5)])
                worst=np.maximum(0,np.max(abs(shares-.25),axis=0)-.05).mean()
                split=sum(part[left]!=part[right] for left,right in graph.edges)/138
                return (0 if rule==18 else .5*(rate.mean()+rate.max()))+beta*split+gamma*worst
            if rule<3:
                continue
            base=value(labels)
            for node,region in product(range(64),range(1,5)):
                previous=labels[node]
                if region==previous or (connected and not any(labels[other]==region for other in graph[node])):
                    continue
                changed=labels.copy()
                changed[node]=region
                feasible=True
                for affected in [previous,region]:
                    member=np.flatnonzero(changed==affected)
                    share=origin[:,member].sum()/origin.sum()
                    if not (5<=len(member)<=36 and minimum-1e-12<=share<=.5-minimum+1e-12):
                        feasible=False
                        break
                    if connected and not nx.is_connected(graph.subgraph(member)):
                        feasible=False
                        break
                if feasible:
                    assert value(changed)>=base-1e-10, (source,rule,node,region)
                    checked+=1
    print("legal changes checked",checked)


def check_printed():
    labels=pd.read_csv(root/"named_districts.csv",index_col=0)
    assert np.array_equal(labels.index,data("zones"))
    calendar=data("calendar")
    assert calendar.shape==(244,6)
    assert list(calendar.sum(axis=0)[2:])==[52641225,47802767,44387918,2660148]
    source=data("od").reshape(-1,64,64)[-60:]
    summary=pd.read_csv(root/"traffic.csv")
    for rule,key,expected in [(4,"cut",[54.54,6.74,15.81,7.29,60]),(12,"daily",[56.81,.21,8.15,.69,19]),(17,"peak",[58.51,.84,1.90,.00,18])]:
        assigned=labels[key].to_numpy()
        parts=[np.flatnonzero(assigned==num) for num in range(1,5)]
        within=sum(source[:,indices][:,:,indices].sum(axis=(1,2)) for indices in parts)
        rate=(calendar[-60:,4]-within)/(calendar[-60:,4]-calendar[-60:,5])
        values=[]
        for loads in [data("pickup")[-60:],*data("rush").reshape(-1,2,64)[-60:].transpose(1,0,2)]:
            local=np.array([loads[:,indices].sum(axis=1) for indices in parts])
            deviation=np.maximum(0,np.maximum(local.max(axis=0)/local.sum(axis=0)-.30,.20-local.min(axis=0)/local.sum(axis=0)))
            values.append(deviation)
        result=[rate.mean(),*[item.mean() for item in values]]
        published=summary[(summary.rule==rule)&(summary.stage=="final")&(summary.period=="future")].iloc[0]
        np.testing.assert_allclose(result,published[["cut","excess","morning","evening"]].to_numpy(float),atol=1e-12,rtol=0)
        assert [*np.round(np.array(result)*100,2),int((values[0]>1e-12).sum())]==expected
    print("Sample, map and traffic scores passed")


def check_social():
    school=data("class")
    out=np.loadtxt(root/"social_3.txt",dtype=int)
    for groups in out.T:
        used=groups>0
        assert used.sum()==327
        assert np.array_equal(np.equal.outer(groups[used],groups[used]),np.equal.outer(school[used],school[used]))
    assert (np.loadtxt(root/"wiki_groups.txt").sum(axis=0)==300).all()
    print("Classroom and voting checks passed")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--social", action="store_true")
    args=parser.parse_args()
    check_districts()
    check_printed()
    if args.social:
        check_social()

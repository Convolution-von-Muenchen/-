"""Verify external-label recovery, unlabelled baselines, missing edges and future voting."""
from pathlib import Path
import numpy as np
import pandas as pd
import networkx as nx
from scipy.sparse.csgraph import connected_components

DATA, OUT = Path("data"), Path("results")


def load(folder, name):
    return np.loadtxt(folder / (name + ".txt"), dtype=int)


def ari(truth, found):
    first, second = (np.unique(vector, return_inverse=True)[1] for vector in [truth, found])
    joint = np.bincount(first * (second.max()+1) + second)
    def pairs(counts):
        return (counts * (counts - 1)).sum() / 2
    rows = pairs(np.bincount(first))
    cols = pairs(np.bincount(second))
    chance = rows * cols / (len(first) * (len(first) - 1) / 2)
    return (pairs(joint) - chance) / ((rows + cols) / 2 - chance)


def louvain(weights, seed):
    graph = nx.from_numpy_array(weights)
    groups = nx.community.louvain_communities(graph, seed=seed)
    labels = np.zeros(len(weights), dtype=int)
    for index, group in enumerate(groups, 1):
        labels[list(group)] = index
    return labels


def community():
    truth = load(DATA, "class")
    mail_labels = load(DATA, "department")
    contact = load(DATA, "school").reshape(5, len(truth), len(truth))
    friends, mail = load(DATA, "friends"), load(DATA, "email")
    early = contact[:3].sum(axis=0)
    late = contact[3:].sum(axis=0)
    graphs = dict(day1_binary=contact[0]>0, day1_time=contact[0], days3_binary=early>0,
                  days3_time=early, days3_log=np.log1p(early), friends=friends+friends.T, days45_time=late,
                  mail_binary=(mail+mail.T)>0, mail_weight=mail+mail.T, mail_mutual=(mail*mail.T)>0)
    rows = []
    rng = np.random.default_rng(20261219)
    for index, (name, weight) in enumerate(graphs.items(), 1):
        actual = truth if index<8 else mail_labels
        active = weight.any(axis=1)
        block = weight[active][:, active].astype(float)
        target = actual[active]
        prediction = load(OUT, f"social_{index}")
        assert np.all((prediction>0) == active[:, None])
        for model, columns in [("spectral",prediction[active,:3].T),("regularized",prediction[active,3:].T),
                               ("louvain",[louvain(block,seed) for seed in range(10)])]:
            for trial, groups in enumerate(columns):
                within = (groups[:,None] == groups[None,:])
                share = block[within].sum()/block.sum()
                hold = np.nan
                if index<=6:
                    future = late[active][:,active]
                    hold = future[within].sum()/future.sum()
                rows.append([name, model, trial, len(groups),len(actual),len(np.unique(groups)),
                             ari(target, groups), share, hold])
    table = pd.DataFrame(rows,columns="graph method seed active total groups ARI retained future_retained".split())
    table.to_csv(OUT/"social_details.csv",index=False)
    medians = table.groupby(["graph","method"],sort=False).median().drop(columns="seed")
    medians.to_csv(OUT/"social_summary.csv")
    print(medians[['active','groups','ARI','future_retained']].round(4).to_string())
    for first,second,truth_vector in [(3,4,truth),(4,6,truth),(8,10,mail_labels)]:
        pair = [load(OUT, f"social_{num}") for num in [first,second]]
        joint = (pair[0][:,0]>0)&(pair[1][:,0]>0)
        print("common",first,second,joint.sum(),[np.median([ari(truth_vector[joint],labels) for labels in part[joint,:3].T]) for part in pair])
    missing = []
    upper = np.argwhere(np.triu(early>0,1))
    for trial in range(20):
        order = rng.permutation(len(upper))
        for fraction in [1,.5,.2,.1,.05,.02]:
            subset = upper[order[:round(len(upper)*fraction)]]
            graph = np.zeros_like(early)
            graph[tuple(subset.T)] = early[tuple(subset.T)]
            graph += graph.T.copy()
            used = graph.any(axis=1)
            block = graph[used][:,used]
            predicted = louvain(block,trial)
            missing.append([trial,fraction,len(subset),used.mean(),connected_components(block,directed=False,return_labels=False),
                            len(np.unique(predicted)),ari(truth[used],predicted),ari(rng.permutation(truth[used]),predicted)])
    missing = pd.DataFrame(missing, columns="trial fraction edges coverage components groups ARI shuffled_ARI".split())
    missing.to_csv(OUT/"sparsity.csv",index=False)
    print(missing.groupby('fraction').median().round(4).to_string())


def test_votes():
    votes = load(DATA,"votes")
    methods = ["unsigned_min","unsigned_max","signed_raw","signed_center","past_support"]
    groups = load(OUT,"wiki_groups").T
    assert groups.shape == (5,600) and (groups.sum(axis=1)==300).all()
    rng = np.random.default_rng(762)
    partitions = np.vstack([groups, *[rng.permutation(groups[0]) for trial in range(1000)]]).astype(float)
    matrix = np.zeros((votes[:,2].max()+1,600),int)
    np.add.at(matrix, (votes[:,2],votes[:,1]),votes[:,3])
    matrix = np.sign(matrix)
    years = np.zeros(len(matrix),int)
    years[votes[:,2]] = votes[:,0]
    valid = (np.abs(matrix).sum(axis=1)>=8)
    output = []
    for period, mask in [("training",years<=2009),("future",years>2009),("2010",years==2010),("2011_13",years>=2011)]:
        ballot = matrix[mask & valid]
        positives = (ballot>0).astype(float)
        negatives = (ballot<0).astype(float)
        support = partitions@positives.T
        oppose = partitions@negatives.T
        other_support = positives.sum(axis=1)-support
        other_oppose = negatives.sum(axis=1)-oppose
        cross_disagree = support*other_oppose+oppose*other_support
        cross_all = (support+oppose)*(other_support+other_oppose)
        all_disagree = positives.sum(axis=1)*negatives.sum(axis=1)
        counts = np.abs(ballot).sum(axis=1)
        total = counts*(counts-1)/2
        within = (all_disagree-cross_disagree).sum(axis=1)/(total-cross_all).sum(axis=1)
        across = cross_disagree.sum(axis=1)/cross_all.sum(axis=1)
        gap = across-within
        for index,name in enumerate(methods):
            output.append([period,name,len(ballot),counts.sum(),len(np.unique(np.where(ballot!=0)[1])),
                           within[index],across[index],gap[index],*np.quantile(gap[5:],[.025,.975]),
                           (1+(gap[5:]>=gap[index]).sum())/1001])
    result=pd.DataFrame(output,columns="period method contests ballots voters within across gap null_low null_high perm_p".split())
    result.to_csv(OUT/"wiki.csv",index=False)
    print(result.round(4).to_string(index=False))


if __name__=="__main__":
    community()
    test_votes()

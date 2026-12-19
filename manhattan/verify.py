"""Independent objective checks, exact-cover replication and dual-map validation."""

from collections import defaultdict
from itertools import combinations

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from .paths import BINARY, DATA, OUT

dates, weekend, raw, valid = np.loadtxt(DATA / "days.txt", int).T
weekend = weekend.astype(bool)
loads = np.loadtxt(DATA / "loads.txt", int).reshape(-1, 8, 64)
flows = np.loadtxt(DATA / "flows.txt", int).reshape(-1, 3, 64, 64)
adj = np.loadtxt(DATA / "adj.txt", int)
ids = np.arange(64)
train = np.arange(123)
periods = dict(
    train=train,
    validation=np.arange(123, 184),
    replay=np.arange(184, 244),
    stress=np.arange(244, 275),
)
names = pd.read_csv(DATA / "named_districts.csv")
assert np.array_equal(names.zone, np.loadtxt(DATA / "zones.txt", int))
assert np.array_equal(valid, loads[:, 0].sum(axis=1))
assert np.all(flows.sum(axis=3) <= loads[:, [0, 2, 4]])
assert np.array_equal(adj, adj.T) and adj.sum() == 276 and len(dates) == 275


def read(name):
    rawdata = np.fromfile(BINARY / (name + ".bin"), "<f8")
    shape = rawdata[:2].astype(int)
    if (
        len(shape) != 2
        or (shape < 1).any()
        or (shape != rawdata[:2]).any()
        or shape.prod() != len(rawdata) - 2
    ):
        raise ValueError(f"Invalid dimensions in {name}.bin")
    return rawdata[2:].reshape(*shape)


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=2e-11, rtol=0)


def align(reference, other):
    count = int(max(reference.max(), other.max()))
    match = np.eye(count)[reference - 1].T @ np.eye(count)[other - 1]
    source, target = linear_sum_assignment(-match)
    return source[np.argsort(target)][other - 1] + 1


def scores(groups, nodes=ids, days=train, classes=4, check=True):
    groups = np.atleast_2d(groups).astype(int)
    graph = adj[np.ix_(nodes, nodes)]
    flow = flows[days, 0][:, nodes][:, :, nodes].copy()
    diagonal = np.arange(len(nodes))
    flow[:, diagonal, diagonal] = 0
    weights = flow.reshape(len(days), -1).T.copy().astype(float)
    weights /= weights.sum(axis=0)
    quantities = loads[days][:, :, nodes]
    orders = quantities[:, 0].sum(axis=0)
    quantities = quantities[:, :6].reshape(-1, len(nodes)).astype(float)
    quantities /= quantities.sum(axis=1, keepdims=True)
    sample = weekend[days]
    summaries = []
    classcost = []
    small = len(nodes) < 64
    for start in range(0, len(groups), 256):
        batch = groups[start : start + 256]
        between = (batch[:, :, None] != batch[:, None, :]).reshape(len(batch), -1).astype(float)
        cuts = between @ weights
        worst = np.zeros((len(batch), len(quantities)))
        for label in range(1, classes + 1):
            mask = batch == label
            if check:
                size = mask.sum(axis=1)
                mass = mask @ orders / orders.sum()
                assert ((size >= (2 if small else 5)) & (size <= (7 if small else 36))).all()
                assert ((mass >= 0.6 / classes - 1e-12) & (mass <= 1.4 / classes + 1e-12)).all()
                reached = np.zeros_like(mask)
                reached[np.arange(len(batch)), mask.argmax(axis=1)] = True
                for step in range(len(nodes)):
                    updated = reached | ((reached @ graph > 0) & mask)
                    if np.array_equal(updated, reached):
                        break
                    reached = updated
                assert np.array_equal(mask, reached)
            worst = np.maximum(worst, abs(mask.astype(float) @ quantities.T - 1 / classes))
        border = between @ graph.ravel() / graph.sum()
        count, duration = worst.reshape(len(batch), -1, 2).transpose(2, 0, 1)
        excess = [np.maximum(count - 0.2 / classes, 0).mean(axis=1)]
        for tolerance in [0.02, 0.03, 0.2 / classes, 0.075, 0.1]:
            excess.append(np.maximum(duration - tolerance, 0).mean(axis=1))
        summaries.append(np.column_stack([cuts.mean(axis=1), cuts.max(axis=1), border, *excess]))
        split = []
        if sample.any() and not sample.all():
            for keep in [~sample, sample]:
                cost = (cuts[:, keep].mean(axis=1) + cuts[:, keep].max(axis=1) + border) / 2
                cost += 3 * np.maximum(duration[:, keep.repeat(3)] - 0.2 / classes, 0).mean(axis=1)
                split.append(cost * keep.mean())
            classcost.append(np.column_stack(split))
    return np.vstack(summaries), np.vstack(classcost) if classcost else None


def objective(table, rule):
    _, risk, beta, gamma, kind, _, cap = rule[:7]
    excess = table[:, int(kind) + 2]
    cost = (1 - risk) * table[:, 0] + risk * table[:, 1] + beta * table[:, 2] + gamma * excess
    return np.where(excess > cap + 1e-12, np.inf, cost)


def blocks_check(nodes, covers):
    graph = nx.from_numpy_array(adj[np.ix_(nodes, nodes)])
    mass = loads[train, 0][:, nodes].sum(axis=0)
    total = mass.sum()
    full = frozenset(graph.nodes)
    blocks = []
    for count in range(2, 8):
        for part in combinations(full, count):
            weight = mass[list(part)].sum()
            if 3 * total <= 20 * weight <= 7 * total and nx.is_connected(graph.subgraph(part)):
                blocks.append(frozenset(part))
    pairs = defaultdict(list)
    for first, second in combinations(blocks, 2):
        if first.isdisjoint(second):
            pairs[first | second].append((first, second))
    found = set()
    for union, options in pairs.items():
        if 0 in union:
            for first in options:
                for second in pairs.get(full - union, []):
                    found.add(frozenset((*first, *second)))
    actual = {
        frozenset(frozenset(np.flatnonzero(group == label)) for label in range(1, 5))
        for group in covers
    }
    assert len(actual) == len(covers) and actual == found


def check_small(destination=OUT):
    summary = []
    for index, case in enumerate(np.loadtxt(DATA / "cases.txt", int), 1):
        center, count, number = case[:3]
        nodes = case[3 : 3 + count] - 1
        covers = np.loadtxt(DATA / f"covers{index}.txt", int)
        assert number == len(covers)
        blocks_check(nodes, covers)
        values, _ = scores(covers, nodes)
        for record in read(f"small{index}"):
            start = 11 + 2 * count
            exact = objective(values, record).min()
            close(record[start], exact)
            costs = record[[9, 10, start + count + 3, -count - 1, start]]
            positions = [
                11,
                11 + count,
                start + count + 4,
                len(record) - count,
                start + 1,
            ]
            table, _ = scores(np.stack([record[pos : pos + count] for pos in positions]), nodes)
            close(objective(table, record), costs)
            assert (np.diff(costs) < 1e-10).all()
            summary.append(
                [
                    index,
                    center,
                    count,
                    number,
                    int(record[7]),
                    int(record[3]),
                    *costs,
                    *np.maximum(costs[:-1] / exact - 1, 0),
                ]
            )
    methods = ["initial", "single", "pair", "multi"]
    summary = pd.DataFrame(
        summary,
        columns=[
            "case",
            "center",
            "size",
            "covers",
            "starts",
            "gamma",
            *methods,
            "exact",
            *[key + "_gap" for key in methods],
        ],
    )
    summary.to_csv(destination / "exact.csv", index=False)
    gaps = summary.filter(like="_gap")
    print("Optimal hits", (gaps < 1e-10).sum().to_list())
    print(gaps.agg(["mean", "max"]))


def check_dual(groups, costs):
    work, rest = costs.T
    bound = (work + rest).min() + 1e-11
    first = np.flatnonzero(work + rest.min() <= bound)
    second = np.flatnonzero(rest + work.min() <= bound)
    print("Surviving pair grid", len(first), len(second))
    pairs = []
    for left in first:
        for right in second:
            base = work[left] + rest[right]
            if base <= bound:
                changes = np.count_nonzero(groups[left] != align(groups[left], groups[right]))
                pairs.append((base, changes))
    bases, changes = np.array(pairs).T
    for row in read("dual"):
        eta, limit, changed, base, penalized, weight = row[:6]
        selected = row[6:].reshape(2, 64).astype(int)
        assert changed == (selected[0] != selected[1]).sum() <= limit
        assert changed == (selected[0] != align(*selected)).sum()
        close(weight, (~weekend[train]).mean())
        close(scores(selected)[1].trace(), base)
        close(base + eta * changed / 64, penalized)
        close(np.min((bases + eta * changes / 64)[changes <= limit]), penalized)


def check_paths(records, days=train, classes=4):
    for record in records:
        groups = record[11:].reshape(2, 64)
        table, _ = scores(groups, days=days, classes=classes)
        close(objective(table, record), record[9:11])
        assert record[10] <= record[9] + 1e-10


def main(destination=OUT):
    check_small(destination)
    for prefix in ["static", "paired", "epsilon"]:
        check_paths(read(prefix))
    for index, (length, classes) in enumerate(
        [(7, 4), (14, 4), (30, 4), (60, 4), (123, 3), (123, 5)], 1
    ):
        check_paths(read("scale" + str(index)), train[-length:], classes)
    archive = read("archive")
    groups = archive[:, 9:].astype(int)
    table, costs = scores(groups)
    close(table, archive[:, :9])
    print(
        "Verified archive",
        len(groups),
        "maximum discrepancy",
        np.max(abs(table - archive[:, :9])),
    )
    for row in read("shared"):
        index = int(row[7]) - 1
        score = objective(table, row)
        close(row[9:], groups[index])
        close(row[8], score.min())
        close(row[8], score[index])
    for cap, number, best in read("limits"):
        feasible = table[:, 6] <= cap + 1e-12
        if not number:
            assert not feasible.any()
        else:
            assert feasible[int(number) - 1]
            close(best, table[feasible, 0].min())
            close(best, table[int(number) - 1, 0])
    check_dual(groups, costs)
    print("VERIFIED")


if __name__ == "__main__":
    main()

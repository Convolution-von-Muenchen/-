"""Independent two-move search and a second, frozen temporal evaluation."""

import argparse
from functools import lru_cache
from itertools import combinations

import networkx as nx
import numpy as np
import pandas as pd

from manhattan.verify import adj, align, names

from .prepare import INPUT, LOCAL, NEXT, OUTPUT
from .replay import WEIGHT, Planner, evaluate, independent, labels
from .seeds import feasible

GRAPH = nx.from_numpy_array(adj)


@lru_cache(maxsize=50000)
def connected(nodes):
    return nx.is_connected(GRAPH.subgraph(nodes))


def neighbors(labels, orders):
    """Build every distinct 1- or 2-node reassignment, including adjacent moves as a pair."""
    changes = []
    for index, label in enumerate(labels):
        for target in range(1, 5):
            if target != label:
                changes.append((index, target))
    count = len(labels)
    pairs = np.array(
        [(first, second) for first, second in combinations(changes, 2) if first[0] != second[0]]
    )
    options = np.tile(labels, (len(pairs) + len(changes), 1))
    nodes, destinations = np.array(changes).T
    options[np.arange(len(changes)), nodes] = destinations
    for update in pairs.transpose(1, 0, 2):
        options[np.arange(len(pairs)) + len(changes), update[:, 0]] = update[:, 1]
    assert len(options) == count * 3 + 9 * count * (count - 1) // 2
    potential = options[feasible(options, orders)]
    return np.stack(
        [
            plan
            for plan in potential
            if all(connected(tuple(np.flatnonzero(plan == group))) for group in range(1, 5))
        ]
    )


def expand(old, training, flow, dates, initial):
    steps = []
    audit = []
    additional = []
    current = initial.copy()
    orders = training[:, 0].sum(axis=0)
    zones = names.zone.to_numpy()
    for step in range(1, 101):
        options = neighbors(current, orders)
        additional.append(options)
        block = np.vstack([current, options])
        cost = evaluate(block, training, flow, dates)[:, :, 4].mean(axis=1)
        distance = np.count_nonzero(block != current, axis=1)
        for radius in (1, 2):
            local = cost[distance == radius]
            audit.append(
                [
                    step,
                    radius,
                    len(local),
                    (local < cost[0] - 1e-11).sum(),
                    local.min(initial=np.inf),
                ]
            )
        index = cost.argmin()
        chosen = block[index]
        changed = " ".join(str(zone) for zone in zones[chosen != current])
        steps.append([step, len(options), cost[0], *current, changed])
        if cost[0] - cost[index] <= 1e-11:
            break
        current = chosen
    else:
        raise ArithmeticError("Search did not settle")
    merged = np.vstack([old, *additional])
    ranks = (merged[:, :, None] == np.arange(1, 5)).argmax(axis=1).argsort(axis=1).argsort(axis=1)
    canonical = np.take_along_axis(ranks, merged - 1, axis=1)
    indices = np.unique(canonical, axis=0, return_index=True)[1]
    history = pd.DataFrame(
        steps, columns=["iteration", "feasible", "J", *map(str, zones), "next_changes"]
    )
    return merged[np.sort(indices)], history, np.array(audit)


def run(check=False):
    with np.load(INPUT / "taxi.npz") as source:
        load, od, days = [source[key][366:] for key in ("load", "od", "days")]
    groups, _ = labels()
    fit = evaluate(groups, load, od, days)
    allowed = feasible(groups, load[:, 0].sum(axis=0))
    seed = groups[np.argmin(np.where(allowed, fit[:, :, 4].mean(axis=1), np.inf))]
    extended, history, audit = expand(groups, load, od, days, seed)
    np.testing.assert_allclose(
        audit, np.loadtxt(INPUT / "baltamatica_neighborhood.txt"), atol=1e-11, rtol=0
    )
    np.testing.assert_allclose(
        history.iloc[:, :-1].to_numpy(float),
        np.loadtxt(INPUT / "baltamatica_trace.txt"),
        atol=1e-11,
        rtol=0,
    )
    if check:
        np.testing.assert_allclose(
            audit, np.loadtxt(LOCAL / "bt_neighborhood.txt"), atol=1e-11, rtol=0
        )
        reported = np.loadtxt(LOCAL / "bt_trace.txt", ndmin=2)
        np.testing.assert_allclose(
            history.iloc[:, :-1].to_numpy(float), reported, atol=1e-11, rtol=0
        )
        print("Matched every Baltamatica iteration.")
    print(
        "Refinement", history[["iteration", "feasible", "J", "next_changes"]].to_string(index=False)
    )
    print("Distinct plans", len(extended))
    with np.load(INPUT / "taxi_2026.npz") as source:
        assert source["days"][0] == 20260101 and source["days"][-1] == 20261031
        load = np.concatenate([load, source["load"]])
        od = np.concatenate([od, source["od"]])
        days = np.concatenate([days, source["days"]])
    values = evaluate(extended, load, od, days)
    monthly = np.add.reduceat(load[:, 0], np.unique(days // 100, return_index=True)[1], axis=0)
    rows = []
    assignment = names[["zone", "name"]].copy()
    for library, count in [("archive", len(groups)), ("expanded", len(extended))]:
        planner = Planner(extended[:count], values[:count], monthly)
        fixed = planner.costs(12, 12).argmin()
        if library == "archive":
            assert np.array_equal(seed, extended[fixed])
        else:
            assert np.array_equal(extended[fixed], history.iloc[-1, 3:-1].to_numpy(int))
        for mode, path in [
            ("fixed", [(fixed, 0)] * len(NEXT)),
            ("rolling", planner.path(12, len(monthly), 3, 0)),
        ]:
            previous = align(seed, extended[fixed])
            for month, (index, moved) in enumerate(path, 12):
                stamp = NEXT[month - 12]
                mask = days // 100 == int(stamp.strftime("%Y%m"))
                group = align(previous, extended[index])
                assert np.count_nonzero(group != previous) == moved
                previous = group
                if mode == "fixed":
                    assignment[library] = group
                else:
                    assignment[library + "_" + str(stamp)] = group
                observed = independent(group, load[mask], od[mask])
                np.testing.assert_allclose(values[index, month], observed, atol=1e-12, rtol=0)
                rows.append(
                    [
                        str(stamp),
                        library,
                        mode,
                        monthly[month].sum(),
                        *observed,
                        moved,
                        observed[-1] + WEIGHT * moved / 64,
                    ]
                )
    frame = pd.DataFrame(
        rows, columns="month library mode orders cut worst border E J changes score".split()
    )
    OUTPUT.mkdir(exist_ok=True)
    frame.to_csv(OUTPUT / "taxi_2026.csv", index=False)
    history.to_csv(OUTPUT / "refinement.csv", index=False)
    assignment.to_csv(OUTPUT / "assignments.csv", index=False)
    print(
        frame.groupby(["library", "mode"]).agg(
            {"orders": "sum", "cut": "mean", "E": "mean", "changes": "sum", "score": "mean"}
        )
    )
    return frame, history


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-baltamatica", action="store_true")
    run(parser.parse_args().check_baltamatica)

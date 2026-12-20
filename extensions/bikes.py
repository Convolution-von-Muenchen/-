"""Connected station groups and a finite-buffer inventory-restoration model."""

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.spatial import Delaunay

from .prepare import DAYS, LOCAL, OUTPUT

CAPS = (0, 5, 15, 30, np.inf)


def project(centers):
    return (centers - centers.mean(axis=0)) * [np.cos(np.deg2rad(centers[:, 1].mean())), 1]


def pool(centers, orders):
    """Enumerate balanced recursive splits of the 2024 training geometry only."""
    points = project(centers)
    tri = Delaunay(points)
    graph = nx.Graph()
    for simplex in tri.simplices:
        nx.add_cycle(graph, simplex)
    assert len(graph) == len(orders)
    angles = np.arange(24) * np.pi / 24
    axes = points @ np.stack([np.cos(angles), np.sin(angles)])

    def bisect(nodes):
        seen = set()
        for axis in axes.T:
            ranked = nodes[np.argsort(axis[nodes], kind="stable")]
            prefix = orders[ranked].cumsum()
            split = 1 + np.argmin(abs(prefix[:-1] - prefix[-1] / 2))
            first, second = ranked[:split], ranked[split:]
            if first.min() > second.min():
                first, second = second, first
            marker = tuple(np.sort(first))
            if marker not in seen:
                seen.add(marker)
                yield np.sort(first), np.sort(second)

    def children(nodes):
        options = []
        for first, second in bisect(nodes):
            if all(
                0.20 <= orders[section].sum() / orders.sum() <= 0.30
                and nx.is_connected(graph.subgraph(section))
                for section in (first, second)
            ):
                options.append((first, second))
        return options

    unique = set()
    for left, right in bisect(np.arange(len(points))):
        right_options = children(right)
        for first in children(left):
            for second in right_options:
                group = np.zeros(len(points), int)
                for region, nodes in enumerate(sorted(first + second, key=np.min)):
                    group[nodes] = region
                unique.add(tuple(group))
    return np.array(sorted(unique)), graph


def score(groups, od, net):
    """Count cross-group trips and minimum transfers under two reset schedules."""
    trips = od.sum(axis=0, dtype=float)
    score = np.zeros((len(groups), 3))
    for start in range(0, len(groups), 192):
        block = groups[start : start + 192]
        batch = score[start : start + len(block)]
        batch[:, 0] = trips.sum()
        for region in range(4):
            mask = (block == region).astype(float)
            batch[:, 0] -= ((mask @ trips) * mask).sum(axis=1)
            delta = (mask @ net.reshape(-1, len(trips)).T).reshape(len(mask), -1, 8)
            batch[:, 1] += abs(delta.sum(axis=2)).sum(axis=1) / 2
            batch[:, 2] += abs(delta).sum(axis=(1, 2)) / 2
    assert ((score[:, 0] >= score[:, 2]) & (score[:, 2] >= score[:, 1])).all()
    return score


def check_flow(demand, capacity):
    if demand.ndim != 2 or not demand.size or not np.issubdtype(demand.dtype, np.integer):
        raise ValueError("Expected a nonempty integer demand matrix")
    if demand.sum(axis=1).any():
        raise ValueError("Each time slot must conserve the size of the fleet")
    if capacity != np.inf and (not isinstance(capacity, (int, np.integer)) or capacity < 0):
        raise ValueError("A finite buffer must be a nonnegative integer")


def transport_lp(demand, capacity):
    """Minimize imports given signed end-of-period inventory and zero terminal drift."""
    check_flow(demand, capacity)
    slots, regions = demand.shape
    size = slots * regions
    diff = np.eye(size) - np.eye(size, k=-regions)
    cost = np.r_[np.zeros(size), np.ones(size)]
    mass = np.kron(np.eye(slots), np.ones((1, regions)))
    bounds = [(-capacity, capacity)] * (size - regions) + [(0, 0)] * regions + [(0, None)] * size
    result = linprog(
        cost,
        A_ub=np.c_[diff, -np.eye(size)],
        b_ub=-demand.ravel(),
        A_eq=np.c_[mass, np.zeros_like(mass)],
        b_eq=np.zeros(slots),
        bounds=bounds,
        method="highs",
    )
    if not result.success:
        raise ArithmeticError(result.message)
    stock = result.x[:size].reshape(slots, regions)
    imports = demand + np.diff(stock, axis=0, prepend=np.zeros((1, regions)))
    np.testing.assert_allclose(np.maximum(imports, 0).sum(), result.fun, atol=1e-8)
    np.testing.assert_allclose(stock.sum(axis=1), 0, atol=1e-8)
    assert np.max(abs(stock)) <= capacity + 1e-8 and np.max(abs(stock[-1])) < 1e-8
    return result.fun


def transport(demand, capacity):
    """Integer minimum-cost flow. Carry arcs represent signed stock plus capacity."""
    check_flow(demand, capacity)
    if capacity == 0:
        return int(np.abs(demand).sum() // 2)
    if np.isinf(capacity):
        return int(np.abs(demand.sum(axis=0)).sum() // 2)
    slots, regions = demand.shape
    graph = nx.DiGraph()
    for step in range(slots):
        hub = ("pool", step)
        for region in range(regions):
            site = (region, step)
            shift = capacity * ((step == slots - 1) - (step == 0))
            graph.add_node(site, demand=int(demand[step, region] + shift))
            graph.add_edge(site, hub, weight=1)
            graph.add_edge(hub, site, weight=0)
            if step:
                graph.add_edge((region, step - 1), site, capacity=2 * capacity, weight=0)
    return nx.network_simplex(graph)[0]


def main():
    with np.load(LOCAL / "bikes.npz") as dataset:
        net, od, centers = (dataset[name] for name in ("net", "od", "centers"))
    groups, graph = pool(centers, od[:366].sum(axis=(0, 2)))
    training = score(groups, od[:366], net[:366])
    winners = training.argmin(axis=0)
    replay = score(groups, od[366:], net[366:])
    OUTPUT.mkdir(exist_ok=True)
    diagnostics = []
    records = []
    results = []
    for season, pairs, values in [("2024", od[:366], training), ("2025", od[366:], replay)]:
        rates = pd.DataFrame(values / pairs.sum(), columns=["cross", "day", "slot"])
        corr = rates.corr(method="spearman")
        diagnostics.append(
            dict(
                year=season,
                maps=len(groups),
                stations=len(centers),
                edges=graph.number_of_edges(),
                orders=int(pairs.sum()),
                rho_day=corr.loc["cross", "day"],
                rho_slot=corr.loc["cross", "slot"],
            )
        )
    for method, index in zip(("cross", "day", "slot"), winners, strict=True):
        labels = groups[index]
        members = np.eye(4, dtype=int)[labels]
        assert all(
            nx.is_connected(graph.subgraph(np.flatnonzero(labels == region))) for region in range(4)
        )
        for season, volume, totals in [("2024", od[:366], training), ("2025", od[366:], replay)]:
            shares = volume.sum(axis=(0, 2)) @ members / volume.sum()
            records.append([season, method, index, *totals[index], *shares])
        target = net[366:] @ members
        cuts = od[366:] @ (members)
        daily = (cuts * (1 - members)).sum(axis=(1, 2))
        assert daily.sum() == replay[index, 0]
        for offset, demand in enumerate(target):
            efforts = [transport(demand, cap) for cap in CAPS]
            assert np.all(np.diff(efforts) <= 0) and efforts[0] <= daily[offset]
            for cap, effort in zip(CAPS[1:-1], efforts[1:-1], strict=True):
                assert abs(transport_lp(demand, cap) - effort) < 1e-7
            results.append(
                [
                    DAYS[366 + offset].strftime("%Y-%m-%d"),
                    method,
                    int(od[366 + offset].sum()),
                    int(daily[offset]),
                    *efforts,
                ]
            )
    info = pd.DataFrame(diagnostics)
    choices = pd.DataFrame(
        records, columns="year policy map cross day slot group1 group2 group3 group4".split()
    )
    frame = pd.DataFrame(results, columns="date policy rides cross b0 b5 b15 b30 unlimited".split())
    summary = frame.groupby("policy").sum(numeric_only=True)
    for row in choices[choices.year == "2025"].itertuples():
        assert (
            row.slot == summary.at[row.policy, "b0"]
            and row.day == summary.at[row.policy, "unlimited"]
        )
    info.to_csv(OUTPUT / "bike_pool.csv", index=False)
    choices.to_csv(OUTPUT / "bike_choices.csv", index=False)
    frame.to_csv(OUTPUT / "bike_replay.csv", index=False)
    print(info.to_string(index=False))
    print(choices.to_string(index=False))
    print(summary.to_string())


if __name__ == "__main__":
    main()

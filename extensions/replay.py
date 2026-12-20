"""Choose a switch-penalized policy in 2024, then replay one month at a time in 2025."""

from itertools import permutations

import numpy as np
import pandas as pd

from manhattan.paths import OUT
from manhattan.verify import adj, align, read

from .prepare import INPUT, MONTHS, OUTPUT

WEIGHT = 0.05
PERMUTATIONS = np.array(list(permutations(range(4))))
WINDOWS = (1, 3, 6)
FEES = (0, 0.025, 0.05, 0.1, 0.2)


def labels():
    groups = read("archive")[:, 9:].astype(np.int8)
    order = (groups[:, :, None] == np.arange(1, 5)).argmax(axis=1).argsort(axis=1).argsort(axis=1)
    normalized = np.take_along_axis(order, groups - 1, axis=1) + 1
    _, unique = np.unique(normalized, axis=0, return_index=True)
    rows = np.sort(unique)
    return groups[rows], rows + 1


def changes(previous, groups):
    """Minimum number of relabelled zones over all 24 team permutations."""
    counts = np.stack(
        [
            (groups[:, previous == region, None] == np.arange(1, 5)).sum(axis=1)
            for region in range(1, 5)
        ],
        axis=1,
    )
    matches = counts[:, np.arange(4), PERMUTATIONS].sum(axis=-1)
    return groups.shape[1] - matches.max(axis=1)


def evaluate(groups, load, od, days):
    """Return monthly cut, worst-day cut, geographic split, duration excess and J."""
    left, right = np.triu_indices(64, 1)
    edges = (od[:, left, right] + od[:, right, left]).astype(float)
    weights = (edges / edges.sum(axis=1, keepdims=True)).T.copy()
    quantities = load[:, 1:].reshape(-1, 64)
    share = (quantities / quantities.sum(axis=1, keepdims=True)).T.copy()
    months = days // 100
    first = np.unique(months, return_index=True)[1]
    sizes = np.diff(np.r_[first, len(days)])
    scores = np.empty((len(groups), len(first), 5))
    for offset in range(0, len(groups), 256):
        block = groups[offset : offset + 256]
        cut = (block[:, left] != block[:, right]).astype(float)
        daily = cut @ weights
        border = cut @ adj[left, right] / 138
        gap = np.zeros((len(block), share.shape[1]))
        for region in range(1, 5):
            gap = np.maximum(gap, abs((block == region).astype(float) @ share - 0.25))
        excess = np.maximum(gap - 0.05, 0).reshape(len(block), len(days), 3).mean(axis=2)
        target = scores[offset : offset + len(block)]
        target[:, :, 0] = np.add.reduceat(daily, first, axis=1) / sizes
        target[:, :, 1] = np.maximum.reduceat(daily, first, axis=1)
        target[:, :, 2] = border[:, None]
        target[:, :, 3] = np.add.reduceat(excess, first, axis=1) / sizes
        target[:, :, 4] = target[:, :, :3].sum(axis=2) / 2 + 3 * target[:, :, 3]
    return scores


class Planner:
    def __init__(self, groups, values, monthly):
        self.groups = groups
        self.values = values
        self.monthly = monthly
        self.cache = {}
        self.moves = {}

    def costs(self, month, length):
        if (month, length) not in self.cache:
            assert 0 <= month - length < month <= len(self.monthly)
            orders = self.monthly[month - length : month].sum(axis=0)
            allowed = np.ones(len(self.groups), bool)
            for region in range(1, 5):
                mass = (self.groups == region) @ orders
                allowed &= (20 * mass >= 3 * orders.sum()) & (20 * mass <= 7 * orders.sum())
            cost = self.values[:, month - length : month, 4].mean(axis=1)
            if not allowed.any():
                raise ValueError("No map meets the historical capacity constraint")
            self.cache[month, length] = np.where(allowed, cost, np.inf)
        return self.cache[month, length]

    def distances(self, previous):
        if previous not in self.moves:
            self.moves[previous] = changes(self.groups[previous], self.groups)
        return self.moves[previous]

    def path(self, start, stop, length, penalty):
        previous = int(np.argmin(self.costs(start, start)))
        path = []
        for month in range(start, stop):
            costs = self.costs(month, length)
            moved = self.distances(previous)
            best = int(np.argmin(costs + penalty * moved / 64))
            path.append((best, int(moved[best])))
            previous = best
        return path

    def validation(self):
        summary = []
        for length in WINDOWS:
            for penalty in FEES:
                path = self.path(6, 12, length, penalty)
                mean = np.mean(
                    [self.values[plan, month, 4] for month, (plan, _) in enumerate(path, 6)]
                )
                total = sum(step for plan, step in path)
                summary.append(
                    dict(
                        window=length,
                        penalty=penalty,
                        J=mean,
                        changes=total,
                        score=mean + WEIGHT * total / (64 * len(path)),
                    )
                )
        return pd.DataFrame(summary).sort_values(
            ["score", "changes", "window", "penalty"], ignore_index=True
        )


def independent(plan, load, od):
    blocks = [np.flatnonzero(plan == region) for region in range(1, 5)]
    within = sum(od[:, part, :][:, :, part].sum(axis=(1, 2)) for part in blocks)
    total = od[:, :, :64].sum(axis=(1, 2))
    cut = (total - within) / (total - np.trace(od, axis1=1, axis2=2))
    border = 1 - sum(adj[np.ix_(part, part)].sum() for part in blocks) / adj.sum()
    workload = np.stack([load[:, 1:, :][:, :, part].sum(axis=2) for part in blocks])
    shares = workload / workload.sum(axis=0)
    gap = np.maximum(0, np.maximum(shares.max(axis=0) - 0.30, 0.20 - shares.min(axis=0))).mean()
    return [cut.mean(), cut.max(), border, gap, (cut.mean() + cut.max() + border) / 2 + 3 * gap]


def main():
    with np.load(INPUT / "taxi.npz") as source:
        load, od, days = (source[field] for field in ["load", "od", "days"])
    assert len(days) == 731 and np.array_equal(load[:, 0], od.sum(axis=2))
    first = np.unique(days // 100, return_index=True)[1]
    monthly = np.add.reduceat(load[:, 0], first, axis=0)
    groups, rows = labels()
    assert len(groups) == 22283
    values = evaluate(groups, load, od, days)
    planner = Planner(groups, values, monthly)
    grid = planner.validation()
    OUTPUT.mkdir(exist_ok=True)
    grid["validation_tie"] = np.isclose(grid.score, grid.score.min(), rtol=0, atol=1e-12)
    for index, option in grid.iterrows():
        replay = planner.path(12, 24, int(option.window), option.penalty)
        grid.loc[index, "test_score"] = np.mean(
            [values[i, stamp, 4] + WEIGHT * h / 64 for stamp, (i, h) in enumerate(replay, 12)]
        )
        grid.loc[index, "test_changes"] = sum(h for _, h in replay)
    grid.to_csv(OUTPUT / "policy_grid.csv", index=False)
    winner = grid.iloc[0]
    fixed = int(planner.costs(12, 12).argmin())
    baseline = pd.read_csv(OUT / "districts.csv")
    paths = {}
    for key in ["count", "time"]:
        row = int(np.flatnonzero(changes(baseline[key].to_numpy(), groups) == 0)[0])
        paths["legacy_" + key] = [(row, 0)] * 12
    paths["fixed"] = [(fixed, 0)] * 12
    paths["rolling"] = planner.path(12, 24, 3, 0)
    paths["validated"] = planner.path(12, 24, int(winner.window), winner.penalty)
    paths["oracle"] = [(int(values[:, month, 4].argmin()), 0) for month in range(12, 24)]
    events = []
    for method, path in paths.items():
        previous = groups[fixed]
        for month, (index, moved) in enumerate(path, 12):
            stamp = MONTHS[month]
            selected = days // 100 == int(stamp.strftime("%Y%m"))
            actual = independent(groups[index], load[selected], od[selected])
            np.testing.assert_allclose(actual, values[index, month], rtol=0, atol=1e-12)
            if method in ("rolling", "validated", "fixed"):
                assert moved == np.count_nonzero(previous != align(previous, groups[index]))
            previous = groups[index]
            events.append(
                [
                    str(stamp),
                    method,
                    rows[index],
                    monthly[month].sum(),
                    *actual,
                    moved if method != "oracle" else np.nan,
                    actual[-1] + WEIGHT * moved / 64,
                ]
            )
    frame = pd.DataFrame(
        events, columns="month policy row orders cut worst border E J changes score".split()
    )
    frame.to_csv(OUTPUT / "taxi_monthly.csv", index=False)
    summary = frame.groupby("policy")[["cut", "worst", "border", "E", "J", "score"]].mean()
    summary["changes"] = frame.groupby("policy").changes.sum(min_count=1)
    summary.to_csv(OUTPUT / "taxi_summary.csv")
    print("Orders", monthly.sum(), monthly[12:].sum())
    print(grid.head().to_string(index=False))
    print(summary.round(6).to_string())


if __name__ == "__main__":
    main()

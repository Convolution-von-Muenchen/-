"""Check the search radius on two consecutive annual splits, after the main replay."""

from functools import lru_cache
from itertools import combinations, product

import numpy as np
import pandas as pd

from manhattan.verify import adj, align, names

from .followup import connected
from .prepare import INPUT, OUTPUT
from .replay import evaluate, independent, labels
from .seeds import feasible


@lru_cache(maxsize=3)
def moves(distance):
    return np.array(list(combinations(range(64), distance))), list(
        product([1, 2, 3], repeat=distance)
    )


def shell(current, orders, distance):
    """All feasible plans at precisely this Hamming distance, before relabelling."""
    positions, offsets = moves(distance)
    counts = adj @ (current[:, None] == np.arange(1, 5))
    original = current[positions]
    links = adj[positions[:, :, None], positions[:, None, :]]
    blocks = []
    for offset in offsets:
        target = (original - 1 + offset) % 4 + 1
        # No moved vertex may be isolated in its final group (size >= 5).
        degree = counts[positions, target - 1]
        for i in range(distance):
            adjacent = links[:, :, i]
            degree -= adjacent * (target == original[:, [i]])
            degree += adjacent * (target == target[:, [i]])
        keep = (degree > 0).all(axis=1)
        options = np.tile(current, (keep.sum(), 1))
        options[np.arange(len(options))[:, None], positions[keep]] = target[keep]
        blocks.append(options)
    pool = np.vstack(blocks)
    pool = pool[feasible(pool, orders)]
    keep = [
        all(connected(tuple(np.flatnonzero(group == label))) for label in range(1, 5))
        for group in pool
    ]
    return pool[np.array(keep, dtype=bool)]


def descent(seed, train, radius, cache):
    current = seed
    orders = train[0][:, 0].sum(axis=0)
    history = []
    for step in range(100):
        cost = evaluate(current[None, :], *train)[0, :, 4].mean()
        best = current
        value = cost
        count = 0
        for distance in range(1, radius + 1):
            key = (tuple(current), distance)
            if key not in cache:
                candidates = shell(current, orders, distance)
                if not len(candidates):
                    cache[key] = (0, np.inf, current)
                else:
                    scores = evaluate(candidates, *train)[:, :, 4].mean(axis=1)
                    index = np.argmin(scores)
                    cache[key] = (len(candidates), scores[index], candidates[index])
            number, minimum, choice = cache[key]
            count += number
            if minimum < value - 1e-11:
                value, best = minimum, choice
        history.append((step, count, cost, " ".join(map(str, names.zone[current != best]))))
        if cost - value <= 1e-11:
            return current, history
        current = best
    raise ArithmeticError("Failed to reach a local optimum")


def main():
    with np.load(INPUT / "taxi.npz") as data, np.load(INPUT / "taxi_2026.npz") as last:
        full = [np.concatenate([data[key], last[key]]) for key in ("load", "od", "days")]
    groups, _ = labels()
    steps = []
    results = []
    plans = names[["zone", "name"]].copy()
    for year in (2024, 2025):
        train = [x[full[-1] // 10000 == year] for x in full]
        test = [x[full[-1] // 10000 == year + 1] for x in full]
        allowed = feasible(groups, train[0][:, 0].sum(axis=0))
        costs = evaluate(groups[allowed], *train)[:, :, 4].mean(axis=1)
        seed = groups[allowed][costs.argmin()]
        cache = {}
        for radius in range(4):
            plan, history = descent(seed, train, radius, cache)
            for step in history:
                steps.append([year, radius, *step])
            plans[f"fit_{year}_r{radius}"] = align(seed, plan)
            score = evaluate(plan[None, :], *test)[0]
            for month, values in zip(np.unique(test[2] // 100), score, strict=True):
                observed = independent(plan, *[x[test[2] // 100 == month] for x in test[:2]])
                np.testing.assert_allclose(observed, values, atol=1e-12, rtol=0)
            moved = np.count_nonzero(align(seed, plan) != seed)
            results.append(
                [
                    year,
                    radius,
                    len(history) - 1,
                    moved,
                    history[-1][2],
                    len(score),
                    *score.mean(axis=0),
                ]
            )
            print(year, radius, history, flush=True)
    table = pd.DataFrame(
        results, columns="fit_year radius steps changes train_J months cut worst border E J".split()
    )
    trace = pd.DataFrame(steps, columns="fit_year radius step feasible J next_changes".split())
    table.to_csv(OUTPUT / "radius.csv", index=False)
    trace.to_csv(OUTPUT / "radius_trace.csv", index=False)
    plans.to_csv(OUTPUT / "radius_plans.csv", index=False)
    print(table.round(6).to_string(index=False))


if __name__ == "__main__":
    main()

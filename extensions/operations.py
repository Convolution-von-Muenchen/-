"""Two operational sensitivity checks with frozen bike maps. No ride-level exports."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from manhattan.paths import RAW

from .bike_followup import collect, fit
from .prepare import DAYS, LATER, OUTPUT


def myopic(demand, buffer):
    """Minimize transfers at the current reset, then equalize remaining imbalances."""
    if demand.sum(axis=1).any() or buffer < 0:
        raise ValueError("Unbalanced flows or negative buffer")
    stock = np.zeros(demand.shape[1], int)
    total = 0
    for step, flow in enumerate(demand):
        before = stock - flow
        limit = 0 if step + 1 == len(demand) else buffer
        after = before.clip(-limit, limit)
        residual = int(after.sum())
        # Correct the mass of the clipped vector. Each unit displaced absorbs
        # an unavoidable import/export at the opposite capacity bound.
        direction = int(np.sign(residual))
        for _ in range(abs(residual)):
            index = (direction * after).argmax()
            after[index] -= direction
        needed = np.maximum(after - before, 0).sum()
        lower = max(np.maximum(-limit - before, 0).sum(), np.maximum(before - limit, 0).sum())
        assert needed == lower and after.sum() == 0 and np.max(abs(after)) <= limit
        stock = after
        total += int(needed)
    return total


def fleet(start, end, origin, destination):
    """Daily minimum bikes with free within-group reuse and no inter-group dispatch."""
    if not len(start):
        return 0, 0
    # Stable order makes a returned bike available for a simultaneous departure.
    order = np.argsort(np.concatenate([end, start]), kind="stable")
    locations = np.concatenate([destination, origin])[order]
    direction = np.where(order < len(start), -1, 1)
    changes = np.eye(4, dtype=int)[locations] * direction[:, None]
    deficit = np.cumsum(changes, axis=0)
    required = deficit.max(axis=0, initial=0)
    pooled = np.cumsum(direction)
    assert pooled.min() >= 0 and pooled[-1] == 0 and required.sum() >= pooled.max()
    return int(required.sum()), int(pooled.max())


def main(directory):
    codes, centers, maps = fit()
    outcomes = []
    for year, calendar in [(2025, DAYS[366:]), (2026, LATER)]:
        rides = collect(directory, codes, centers, future=year == 2026)
        sets = {"core": rides[rides.known]}
        if year == 2026:
            sets["expanded"] = rides
        for sample, records in sets.items():
            groups = records.groupby("day").indices
            for offset in range(len(calendar)):
                block = records.iloc[groups.get(offset, [])]
                for policy, labels in maps.items():
                    a, b = labels[block.start], labels[block.end]
                    minimum, united = fleet(block.begin.to_numpy(), block.finish.to_numpy(), a, b)
                    net = np.zeros((8, 4), int)
                    np.add.at(net, (block.hour // 3, a), 1)
                    np.add.at(net, (block.hour // 3, b), -1)
                    current = myopic(net, 15)
                    outcomes.append(
                        [
                            str(calendar[offset].date()),
                            sample,
                            policy,
                            len(block),
                            current,
                            minimum,
                            united,
                        ]
                    )
    table = pd.DataFrame(outcomes, columns="date sample policy rides myopic15 fleet pooled".split())
    details = pd.concat(
        [
            pd.read_csv(OUTPUT / "bike_replay.csv").assign(sample="core"),
            pd.read_csv(OUTPUT / "bike_2026.csv"),
        ],
        ignore_index=True,
    )
    joined = table.merge(details, on=["date", "sample", "policy", "rides"], validate="one_to_one")
    assert len(table) == len(joined) == len(details)
    assert (joined.myopic15 >= joined.b15).all()
    table.to_csv(OUTPUT / "bike_operations.csv", index=False)
    print(
        joined.groupby([joined.date.str[:4], "sample", "policy"])[
            ["b15", "myopic15", "fleet", "pooled"]
        ]
        .mean()
        .round(3)
        .to_string()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW / "extension")
    main(parser.parse_args().raw)

"""Export 2025 fit inputs for Baltamatica without any follow-up observations."""

import numpy as np

from .prepare import INPUT, LOCAL
from .replay import labels


def feasible(groups, orders):
    valid = np.ones(len(groups), dtype=bool)
    for label in range(1, 5):
        member = groups == label
        size = member.sum(axis=1)
        weight = member @ orders
        valid &= (
            (size >= 5)
            & (size <= 36)
            & (20 * weight >= 3 * orders.sum())
            & (20 * weight <= 7 * orders.sum())
        )
    return valid


def main():
    groups, _ = labels()
    with np.load(INPUT / "taxi.npz") as data:
        dates, load, od = (data[field][366:] for field in ("days", "load", "od"))
    assert dates.min() == 20250101 and dates.max() == 20251231
    left, right = np.triu_indices(64, 1)
    mass = load[:, 0].sum(axis=0)
    tables = dict(
        mass=mass[None, :],
        months=dates // 100 % 100,
        duration=load[:, 1:].reshape(-1, 64),
        flows=od[:, left, right] + od[:, right, left],
        seeds=groups[feasible(groups, mass)],
    )
    LOCAL.mkdir(exist_ok=True)
    for name, table in tables.items():
        np.savetxt(LOCAL / (name + ".txt"), table, fmt="%d")


if __name__ == "__main__":
    main()

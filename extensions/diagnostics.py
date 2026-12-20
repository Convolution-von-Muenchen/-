"""Decompose taxi changes and resample paired bike outcomes in 7-day blocks."""

import numpy as np
import pandas as pd

from .followup import connected
from .prepare import INPUT, OUTPUT
from .replay import evaluate
from .seeds import feasible


def exchange():
    data = pd.read_csv(OUTPUT / "assignments.csv")
    with np.load(INPUT / "taxi.npz") as files:
        train = [files[name][366:] for name in ("load", "od", "days")]
    records = []
    orders = train[0][:, 0].sum(axis=0)
    for targets in [[], [161], [236], [161, 236]]:
        mask = data.zone.isin(targets)
        group = data.archive.where(~mask, data.expanded).to_numpy()
        assert feasible(group[None, :], orders)[0]
        assert all(connected(tuple(np.flatnonzero(group == g))) for g in range(1, 5))
        stats = evaluate(group[None, :], *train)[0].mean(axis=0)
        shares = [orders[group == g].sum() / orders.sum() for g in range(1, 5)]
        records.append([" ".join(map(str, targets)) or "original", *shares, *stats])
    return pd.DataFrame(
        records, columns="move share1 share2 share3 share4 cut worst border E J".split()
    )


def peaks():
    plans = pd.read_csv(OUTPUT / "radius_plans.csv")
    rows = []
    for year, file, start in [(2025, "taxi", 366), (2026, "taxi_2026", 0)]:
        with np.load(INPUT / (file + ".npz")) as files:
            load = files["load"][start:]
            days = files["days"][start:]
        for radius in [0, 2]:
            labels = plans[f"fit_{year - 1}_r{radius}"].to_numpy()
            volume = load @ np.eye(4)[labels - 1]
            shares = volume / volume.sum(axis=-1, keepdims=True)
            excess = np.maximum(np.abs(shares - 0.25).max(axis=-1) - 0.05, 0)
            for col, name in enumerate(["day", "morning", "evening"], start=1):
                values = excess[:, col]
                worst = values.argmax()
                rows.append(
                    [
                        year,
                        radius,
                        name,
                        len(days),
                        np.sum(values > 1e-12),
                        values.mean(),
                        np.quantile(values, 0.95),
                        values.max(),
                        days[worst],
                    ]
                )
    return pd.DataFrame(
        rows, columns="year radius window days violations mean p95 max date_of_max".split()
    )


def comparison():
    detail = pd.concat(
        [
            pd.read_csv(OUTPUT / "bike_replay.csv").assign(sample="core"),
            pd.read_csv(OUTPUT / "bike_2026.csv"),
        ]
    )
    joined = detail.merge(
        pd.read_csv(OUTPUT / "bike_operations.csv"),
        on=["date", "sample", "policy", "rides"],
        validate="one_to_one",
    )
    assert len(joined) == len(detail)
    rows = []
    for (year, sample), data in joined.groupby([joined.date.str[:4], "sample"]):
        a, b = [
            data[data.policy == policy].set_index("date").sort_index()
            for policy in ("cross", "slot")
        ]
        pd.testing.assert_series_equal(a.rides, b.rides)
        months = a.index.str[:7]
        n = len(a)
        rng = np.random.default_rng(20261220)
        starts = rng.integers(n, size=(4096, (n + 6) // 7))
        dates = ((starts[:, :, None] + np.arange(7)) % n).reshape(len(starts), -1)[:, :n]
        for field in [
            "cross",
            "hour",
            "b0",
            "six",
            "b5",
            "b15",
            "b30",
            "unlimited",
            "myopic15",
            "fleet",
        ]:
            if a[field].isna().all():
                continue
            values = a[field].to_numpy()
            alternate = b[field].to_numpy()
            saving = 1 - alternate[dates].sum(axis=1) / values[dates].sum(axis=1)
            low, high = np.quantile(saving, [0.025, 0.975])
            delta = (a[field] - b[field]).groupby(months).sum()
            rows.append(
                [
                    int(year),
                    sample,
                    field,
                    n,
                    a.rides.sum(),
                    values.sum(),
                    alternate.sum(),
                    1 - alternate.sum() / values.sum(),
                    low,
                    high,
                    len(delta),
                    sum(delta > 0),
                    sum(delta == 0),
                ]
            )
    return pd.DataFrame(
        rows,
        columns="year sample metric days rides cross_policy slot_policy reduction p025 p975 months wins ties".split(),
    )


def main():
    for name, function in [("exchange", exchange), ("peaks", peaks), ("bike_contrast", comparison)]:
        table = function()
        table.to_csv(OUTPUT / (name + ".csv"), index=False)
        print(table.round(5).to_string(index=False))


if __name__ == "__main__":
    main()

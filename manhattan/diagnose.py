"""Exploratory follow-up. Fixed vs sliding windows, plus a pooled morning decomposition."""

from itertools import combinations

import numpy as np
import pandas as pd
import shapefile
from shapely.geometry import shape

from .evaluate import daily, summarize
from .verify import (
    DATA,
    OUT,
    adj,
    align,
    close,
    dates,
    loads,
    names,
    objective,
    periods,
    read,
    scores,
)


def boundaries():
    with shapefile.Reader(str(DATA / "taxi_zones.zip")) as reader:
        shapes = {
            row.record.LocationID: shape(row.shape.__geo_interface__)
            for row in reader.iterShapeRecords()
        }
    zones = [shapes[zone] for zone in names.zone]
    np.testing.assert_allclose(
        [[zone.centroid.x, zone.centroid.y] for zone in zones],
        np.loadtxt(DATA / "centers.txt"),
        rtol=0,
        atol=0.000051,
    )
    for left, right in combinations(range(64), 2):
        shared = zones[left].boundary.intersection(zones[right].boundary).length
        assert bool(adj[left, right]) == (shared > 1)
    print("Verified 64 zones and 2016 possible borders")


def drift(destination=OUT):
    maps = pd.read_csv(destination / "districts.csv")
    out = []
    for name in ["count", "time", "budget"]:
        assignment = np.eye(4)[maps[name].to_numpy() - 1]

        def pooled(days):
            trips, seconds = loads[days][:, [2, 3]].sum(axis=0)
            return trips, seconds / trips

        def shares(trips, means):
            time = (trips * means) @ assignment
            return time / time.sum()

        before, durations = pooled(periods["train"])
        base = shares(before, durations)
        for stage, days in periods.items():
            after, updated = pooled(days)
            final = shares(after, updated)
            mix = (shares(after, durations) - base + final - shares(before, updated)) / 2
            minutes = (shares(before, updated) - base + final - shares(after, durations)) / 2
            close(final - base, mix + minutes)
            for group in range(4):
                out.append(
                    [
                        name,
                        stage,
                        group + 1,
                        base[group],
                        final[group],
                        mix[group],
                        minutes[group],
                    ]
                )
    pd.DataFrame(
        out,
        columns=[
            "plan",
            "period",
            "group",
            "train_share",
            "share",
            "origins",
            "duration",
        ],
    ).to_csv(destination / "drift.csv", index=False)


def rolling(destination=OUT):
    history = read("shared")[:2, -64:].astype(int)
    previous = history.copy()
    out = []
    months = dates // 100
    for index, month in enumerate([201911, 201912, 202001, 202002]):
        fit = np.flatnonzero(np.isin(months, np.unique(months)[index : index + 4]))
        test = np.flatnonzero(months == month)
        prefix = f"roll{index}_" if index else ""
        for kind, record in enumerate(read(prefix + "shared")[:2]):
            plan = record[-64:].astype(int)
            table, _ = scores(plan, days=fit)
            close(objective(table, record)[0], record[8])
            change = np.count_nonzero(align(previous[kind], plan) != previous[kind])
            previous[kind] = plan
            for scheme, labels in [("fixed", history[kind]), ("rolling", plan)]:
                data = summarize(daily(labels, test))
                out.append(
                    dict(
                        month=month,
                        scheme=scheme,
                        plan=["count", "time"][kind],
                        changes=change if scheme == "rolling" else 0,
                        fit_start=dates[fit[0]] if scheme == "rolling" else dates[0],
                        fit_end=dates[fit[-1]] if scheme == "rolling" else dates[122],
                        **data,
                    )
                )
    pd.DataFrame(out).to_csv(destination / "rolling.csv", index=False)
    print("DIAGNOSTICS_OK")


if __name__ == "__main__":
    boundaries()
    drift()
    rolling()

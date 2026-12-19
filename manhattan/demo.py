"""Embed the replay, complete polygon geometries and budget alternatives offline."""

import json

import numpy as np
import pandas as pd

from .evaluate import daily
from .figures import outlines
from .paths import DEMO
from .verify import OUT, align, close, loads, periods, read, weekend


def main():
    records = outlines()
    regions = pd.read_csv(OUT / "districts.csv", index_col=0)
    shapes = []
    for zone, record in regions.iterrows():
        location = records[zone].simplify(44, preserve_topology=True)
        for part in getattr(location, "geoms", [location]):
            shapes.append((zone, np.asarray(part.exterior.coords)))
    extent = np.vstack([points for zone, points in shapes])
    left, low = extent.min(axis=0)
    right, high = extent.max(axis=0)
    factor = 540 / (high - low)
    width = round((right - left) * factor + 12)
    paths = []
    for zone, points in shapes:
        coords = (points - [left, high]) * [factor, -factor] + 6
        outline = "M" + " ".join(f"{east:.1f},{north:.1f}" for east, north in coords) + "Z"
        paths.append(
            {
                "zone": int(zone),
                "name": regions.at[zone, "name"],
                "path": outline,
                "index": int(regions.index.get_loc(zone)),
            }
        )
    days = np.r_[periods["replay"], periods["stress"]]
    modes = []

    def add_mode(work, rest=None):
        if rest is None:
            rest = work
        group = np.stack([work, rest]).astype(int)
        actual = group[weekend[days].astype(int)]
        values = loads[days] @ np.eye(4, dtype=int)[actual - 1]
        data = daily(group, days)
        modes.append(
            dict(
                groups=(group - 1).tolist(),
                windows=values.tolist(),
                cut=data.cut.tolist(),
                changed=int((work != rest).sum()),
            )
        )
        return len(modes) - 1

    for key in ["old_peak", "count", "time", "budget"]:
        add_mode(regions[key].to_numpy())
    alternatives = []
    for key in ["two", "dual", "free"]:
        alternatives.append(
            add_mode(regions[key + "_work"].to_numpy(), regions[key + "_rest"].to_numpy())
        )
    budgets = []
    archive = read("archive")
    for rule in (
        pd.read_csv(OUT / "budget.csv")
        .query("feasible == True")
        .drop_duplicates("row")
        .itertuples()
    ):
        group = align(regions.time.to_numpy(), archive[rule.row - 1, 9:].astype(int))
        budgets.append(
            dict(
                mode=add_mode(group),
                cap=rule.level,
                cut=rule.train_cut,
                train=rule.train_E_time,
                replay=rule.replay_E_time,
            )
        )
        if rule.level == 0.01:
            close(group, regions.budget.to_numpy())
    payload = json.dumps(
        dict(
            width=width,
            paths=paths,
            modes=modes,
            alternatives=alternatives,
            budgets=budgets,
        ),
        separators=(",", ":"),
        allow_nan=False,
    ).replace("</", "<\\/")
    html = (DEMO / "template.html").read_text(encoding="utf8")
    (DEMO / "index.html").write_text(html.replace("__PAYLOAD__", payload), encoding="utf8")


if __name__ == "__main__":
    main()

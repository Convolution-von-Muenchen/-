"""Replay the frozen station groups with both a fixed and an expanded set of sites."""

import argparse
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from manhattan.paths import RAW

from .bikes import pool, score, transport, transport_lp
from .prepare import LATER, LOCAL, OUTPUT, records


def collect(directory, codes, centers, future=True):
    scale = np.array([np.cos(np.deg2rad(centers[:, 1].mean())), 1])
    tree = cKDTree(centers * scale)
    known = pd.Index(codes)
    frames = []
    coverage = []
    columns = "started_at ended_at start_station_id end_station_id start_lat start_lng end_lat end_lng".split()
    for month, path in records(".zip", directory, future):
        if month.year == 2024:
            continue
        with ZipFile(path) as bundle:
            [member] = [
                key
                for key in bundle.namelist()
                if key.endswith(".csv") and not key.startswith("__")
            ]
            with bundle.open(member) as stream:
                raw = pd.read_csv(
                    stream,
                    usecols=columns,
                    dtype={"start_station_id": "string", "end_station_id": "string"},
                )
        started = pd.to_datetime(raw.started_at, format="mixed")
        ended = pd.to_datetime(raw.ended_at, format="mixed")
        seconds = (ended - started).dt.total_seconds()
        keep = seconds.between(60, 7200) & (started.dt.to_period("M") == month)
        for side in ("start", "end"):
            keep &= raw[side + "_station_id"].str.startswith(("JC", "HB"), na=False)
        base = LATER[0] if future else pd.Timestamp("2025-01-01")
        table = pd.DataFrame(
            dict(
                day=(started[keep].dt.normalize() - base).dt.days,
                hour=started[keep].dt.hour,
                known=True,
                begin=started[keep],
                finish=ended[keep],
            )
        )
        for side in ("start", "end"):
            ids = known.get_indexer(raw.loc[keep, side + "_station_id"])
            fresh = ids < 0
            table["known"] = table["known"] & ~fresh
            coords = raw.loc[keep, [side + "_lng", side + "_lat"]].to_numpy()[fresh]
            if not np.isfinite(coords).all():
                raise ValueError("Missing location for a new station")
            ids[fresh] = tree.query(coords * scale)[1]
            table[side] = ids
        frames.append(table)
        coverage.append([str(month), len(raw), len(table), table.known.sum()])
    if future:
        pd.DataFrame(coverage, columns=["month", "raw", "expanded", "core"]).to_csv(
            OUTPUT / "bike_coverage_2026.csv", index=False
        )
    return pd.concat(frames, ignore_index=True)


def fit():
    with np.load(LOCAL / "bikes.npz") as data:
        centers, codes, net, od = [data[key] for key in ["centers", "codes", "net", "od"]]
    groups, _ = pool(centers, od[:366].sum(axis=(0, 2)))
    winners = score(groups, od[:366], net[:366]).argmin(axis=0)
    prior = pd.read_csv(OUTPUT / "bike_choices.csv")
    np.testing.assert_array_equal(winners, prior.loc[prior.year == 2024, "map"])
    return codes, centers, dict(zip(["cross", "day", "slot"], groups[winners], strict=True))


def main(directory):
    codes, centers, maps = fit()
    rides = collect(directory, codes, centers)
    outcomes = []
    for sample, frame in (("core", rides[rides.known]), ("expanded", rides)):
        for method, labels in maps.items():
            first = labels[frame.start]
            second = labels[frame.end]
            days = frame.day.to_numpy()
            counts = np.bincount(days, minlength=len(LATER))
            cuts = np.bincount(days[first != second], minlength=len(LATER))
            net = np.zeros((len(LATER), 24, 4), dtype=int)
            np.add.at(net, (days, frame.hour, first), 1)
            np.add.at(net, (days, frame.hour, second), -1)
            assert not net.sum(axis=2).any()
            for date, trip, cross, slots in zip(LATER, counts, cuts, net, strict=True):
                three = slots.reshape(8, 3, 4).sum(axis=1)
                six = slots.reshape(4, 6, 4).sum(axis=1)
                efforts = [
                    transport(slots, 0),
                    transport(three, 0),
                    transport(six, 0),
                    transport(three, np.inf),
                ]
                assert cross >= efforts[0] >= efforts[1] >= efforts[2] >= efforts[3]
                buffered = [transport(three, cap) for cap in (5, 15, 30)]
                assert np.all(np.diff([efforts[1], *buffered, efforts[-1]]) <= 0)
                np.testing.assert_allclose(
                    buffered, [transport_lp(three, cap) for cap in (5, 15, 30)], atol=1e-8, rtol=0
                )
                outcomes.append(
                    [str(date.date()), sample, method, trip, cross, *efforts, *buffered]
                )
    frame = pd.DataFrame(
        outcomes, columns="date sample policy rides cross hour b0 six unlimited b5 b15 b30".split()
    )
    frame.to_csv(OUTPUT / "bike_2026.csv", index=False)
    print(frame.groupby(["sample", "policy"]).sum(numeric_only=True).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW / "extension")
    main(parser.parse_args().raw)

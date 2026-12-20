"""Turn checksummed public months into daily aggregates. No ride-level exports."""

import argparse
import csv
from calendar import monthrange
from pathlib import Path
from zipfile import ZipFile

import duckdb
import numpy as np
import pandas as pd

from manhattan.download import ensure_source
from manhattan.paths import DATA, RAW, ROOT

BASE = Path(__file__).resolve().parent
INPUT = BASE / "data"
OUTPUT = BASE / "results"
LOCAL = ROOT / "tmp"
MONTHS = pd.period_range("2024-01", "2025-12", freq="M")
DAYS = pd.date_range("2024-01-01", "2025-12-31")
NEXT = pd.period_range("2026-01", "2026-10", freq="M")
LATER = pd.date_range("2026-01-01", "2026-10-31")


def records(kind, directory, future=False):
    with (INPUT / ("followup.csv" if future else "sources.csv")).open() as source:
        selected = [row for row in csv.DictReader(source) if row["file"].endswith(kind)]
    for month, row in zip(NEXT if future else MONTHS, selected, strict=True):
        assert month.strftime("%Y%m") in row["file"].replace("-", "")
        yield month, ensure_source(directory, row)


def taxi(directory, future=False):
    dates = LATER if future else DAYS
    database = duckdb.connect()
    database.execute("SET threads=4")
    zones = np.loadtxt(DATA / "zones.txt", int)
    mapping = np.full(266, 64)
    mapping[zones] = np.arange(64)
    load = np.zeros((len(dates), 4, 64), np.int64)
    od = np.zeros((len(dates), 64, 65), np.int32)
    for month, path in records(".parquet", directory, future):
        sql = """
          WITH valid AS (
            SELECT date_diff('day',?,tpep_pickup_datetime) AS stamp,
              PULocationID AS origin, DOLocationID AS destination,
              hour(tpep_pickup_datetime) AS hour_index,
              date_diff('second',tpep_pickup_datetime,tpep_dropoff_datetime) AS seconds
            FROM read_parquet(?)
            WHERE tpep_pickup_datetime>=? AND tpep_pickup_datetime<?
              AND PULocationID IN (SELECT unnest(?)) AND DOLocationID BETWEEN 1 AND 265
          )
          SELECT stamp,origin,destination,count(*),sum(seconds),
                 sum(if(hour_index>=7 AND hour_index<10,seconds,0)),
                 sum(if(hour_index>=16 AND hour_index<19,seconds,0))
          FROM valid WHERE seconds BETWEEN 60 AND 7200 GROUP BY ALL
        """
        result = database.execute(
            sql,
            [
                dates[0].date(),
                str(path),
                month.start_time.date(),
                (month + 1).start_time.date(),
                zones.tolist(),
            ],
        ).fetchnumpy()
        stamp, origin, dest, *data = np.stack(list(result.values())).astype(np.int64)
        origin = mapping[origin]
        assert len(np.unique(stamp)) == monthrange(month.year, month.month)[1]
        np.add.at(od, (stamp, origin, mapping[dest]), data[0])
        for col, array in enumerate(data):
            np.add.at(load[:, col], (stamp, origin), array)
        print(month, int(data[0].sum()), flush=True)
    np.testing.assert_array_equal(load[:, 0], od.sum(axis=2))
    assert (load.sum(axis=2) > 0).all()
    np.savez_compressed(
        INPUT / ("taxi_2026.npz" if future else "taxi.npz"),
        days=dates.strftime("%Y%m%d").to_numpy(int),
        load=load,
        od=od,
    )


def bikes(directory):
    columns = "started_at ended_at start_station_id end_station_id start_lat start_lng".split()
    frames = []
    audit = []
    for month, path in records(".zip", directory):
        with ZipFile(path) as source:
            [member] = [
                key
                for key in source.namelist()
                if key.endswith(".csv") and not key.startswith("__")
            ]
            with source.open(member) as stream:
                table = pd.read_csv(
                    stream,
                    usecols=columns,
                    dtype={"start_station_id": "string", "end_station_id": "string"},
                )
        begin = pd.to_datetime(table.started_at, format="mixed")
        duration = (pd.to_datetime(table.ended_at, format="mixed") - begin).dt.total_seconds()
        keep = (begin.dt.to_period("M") == month) & duration.between(60, 7200)
        for key in ("start_station_id", "end_station_id"):
            keep &= table[key].str.startswith(("JC", "HB"), na=False)
        audit.append([str(month), len(table), int(keep.sum())])
        sample = table[keep].copy()
        sample["day"] = (begin[keep].dt.normalize() - DAYS[0]).dt.days
        sample["slot"] = begin[keep].dt.hour // 3
        sample["month"] = str(month)
        frames.append(sample.drop(columns=["started_at", "ended_at"]))
    rides = pd.concat(frames, ignore_index=True)
    train = rides[rides.day < 366]
    stations = train.groupby("start_station_id")
    coverage = stations.month.nunique()
    codes = coverage[coverage >= 4].index
    centers = stations[["start_lng", "start_lat"]].median().loc[codes].to_numpy()
    assert np.isfinite(centers).all()
    rides = rides[rides.start_station_id.isin(codes) & rides.end_station_id.isin(codes)]
    assert rides.day.nunique() == len(DAYS)
    summary = pd.DataFrame(audit, columns=["month", "raw", "valid"])
    summary["internal"] = rides.groupby("month").size().reindex(summary.month).to_numpy()
    summary.to_csv(OUTPUT / "bike_coverage.csv", index=False)
    first, second = [
        codes.get_indexer(rides[key]) for key in ["start_station_id", "end_station_id"]
    ]
    node_count = len(codes)
    slots = np.zeros((len(DAYS), 8, node_count), np.int32)
    paired = np.zeros((len(DAYS), node_count, node_count), np.int32)
    np.add.at(slots, (rides.day, rides.slot, first), 1)
    np.add.at(slots, (rides.day, rides.slot, second), -1)
    np.add.at(paired, (rides.day, first, second), 1)
    assert paired.sum() == summary.internal.sum() and not slots.sum(axis=-1).any()
    np.testing.assert_array_equal(slots.sum(axis=1), paired.sum(axis=2) - paired.sum(axis=1))
    LOCAL.mkdir(exist_ok=True)
    np.savez_compressed(
        LOCAL / "bikes.npz", centers=centers, net=slots, od=paired, codes=codes.to_numpy(str)
    )
    print(node_count, summary.sum(numeric_only=True).to_dict())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["taxi", "bikes"])
    parser.add_argument("--raw", type=Path, default=RAW / "extension")
    args = parser.parse_args()
    OUTPUT.mkdir(exist_ok=True)
    if args.kind == "taxi":
        taxi(args.raw)
        taxi(args.raw, True)
    else:
        bikes(args.raw)

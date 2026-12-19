"""Rebuild the anonymous daily matrices from TLC Parquet files."""

import csv
from datetime import date, timedelta

import duckdb
import numpy as np

from .download import ensure_source
from .paths import DATA, RAW


def aggregate(raw_dir=RAW):
    raw_dir.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect()
    connection.execute("SET threads=4")
    zones = np.loadtxt(DATA / "zones.txt", dtype=int)
    mapping = np.full(266, 64)
    mapping[zones] = np.arange(64)
    calendar, quantities, trips = [], [], []
    with (DATA / "sources.csv").open() as source:
        files = list(csv.DictReader(source))
    for record in files:
        path = ensure_source(raw_dir, record)
        first = date.fromisoformat(record["url"][-15:-8] + "-01")
        stop = (first + timedelta(days=32)).replace(day=1)
        days = (stop - first).days
        sql = """
        WITH rides AS (
          SELECT day(tpep_pickup_datetime)-1 AS stamp, PULocationID AS origin, DOLocationID AS dest,
            date_diff('second',date_trunc('day',tpep_pickup_datetime),tpep_pickup_datetime) AS start_sec,
            date_diff('second',tpep_pickup_datetime,tpep_dropoff_datetime) AS duration
          FROM read_parquet(?)
          WHERE tpep_pickup_datetime>=? AND tpep_pickup_datetime<?
          AND PULocationID in (SELECT unnest(?)) AND DOLocationID BETWEEN 1 AND 265
        ), filtered AS (
          SELECT *, duration BETWEEN 60 AND 7200 AS ok FROM rides
        )
        SELECT stamp,origin,dest,count(*),count(*) FILTER(ok),sum(if(ok,duration,0)),
          count(*) FILTER(ok AND start_sec>=25200 AND start_sec<36000),
          sum(if(ok AND start_sec>=25200 AND start_sec<36000,duration,0)),
          count(*) FILTER(ok AND start_sec>=57600 AND start_sec<68400),
          sum(if(ok AND start_sec>=57600 AND start_sec<68400,duration,0)),
          sum(if(ok,greatest(0,least(36000,start_sec+duration)-greatest(25200,start_sec)),0)),
          sum(if(ok,greatest(0,least(68400,start_sec+duration)-greatest(57600,start_sec)),0))
        FROM filtered GROUP BY ALL
        """
        cells = connection.execute(sql, [str(path), first, stop, zones.tolist()]).fetchnumpy()
        matrix = np.stack(list(cells.values())).astype(np.int64)
        stamp, origin, dest = matrix[:3]
        origin, dest = mapping[origin], mapping[dest]
        totals = np.zeros((9, days, 64), dtype=np.int64)
        for index, values in enumerate(matrix[3:]):
            np.add.at(totals[index], (stamp, origin), values)
        od = np.zeros((3, days, 64, 65), dtype=np.int64)
        for slot, index in enumerate([4, 6, 8]):
            np.add.at(od[slot], (stamp, origin, dest), matrix[index])
            assert np.array_equal(od[slot].sum(axis=2), totals[1 + 2 * slot])
        for offset in range(days):
            current = first + timedelta(days=offset)
            calendar.append(
                [
                    int(current.strftime("%Y%m%d")),
                    int(current.weekday() >= 5),
                    totals[0, offset].sum(),
                    totals[1, offset].sum(),
                ]
            )
        quantities.append(totals[1:].transpose(1, 0, 2))
        trips.append(od[:, :, :, :64].transpose(1, 0, 2, 3))
        print("Aggregated", first, days)
    np.savetxt(DATA / "days.txt", calendar, fmt="%d")
    np.savetxt(DATA / "loads.txt", np.concatenate(quantities).reshape(-1, 64), fmt="%d")
    np.savetxt(DATA / "flows.txt", np.concatenate(trips).reshape(-1, 64), fmt="%d")


if __name__ == "__main__":
    aggregate()

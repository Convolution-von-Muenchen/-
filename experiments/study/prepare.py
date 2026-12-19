"""Build anonymous, numeric inputs from public files. Run from study/."""
import csv
import gzip
import argparse
import re
import sys
from pathlib import Path

import duckdb
import networkx as nx
import numpy as np
import shapefile
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from manhattan.download import ensure_source

RAW=ROOT/"raw"
DATA=Path("data")


def save(name, values, fmt="%d"):
    np.savetxt(DATA / (name + ".txt"), values, fmt=fmt)


def fetch(section):
    with (DATA/"sources.csv").open(encoding="utf8") as source:
        for record in csv.DictReader(source):
            group="taxi" if record["file"].endswith(".parquet") else "social"
            if section in ["all",group]:
                ensure_source(RAW,record)


def taxi():
    graph = nx.Graph()
    graph.add_nodes_from(np.load("../taxi/manhattan/daily.npz")["ids"])
    graph.add_edges_from(np.loadtxt("../review/city_adjacency.csv", skiprows=1, delimiter=",", dtype=int))
    manhattan = np.load("../taxi/manhattan/daily.npz")["ids"]
    ids = np.array(sorted(max(nx.connected_components(graph.subgraph(manhattan)), key=len)))
    assert len(ids) == 64
    save("zones", ids)
    save("adj", nx.to_numpy_array(graph, nodelist=ids))
    with shapefile.Reader(str(ROOT/"data/taxi_zones.zip")) as reader:
        centers = {row.record.LocationID: shape(row.shape.__geo_interface__).centroid for row in reader.iterShapeRecords()}
    save("centers", [[centers[zone].x, centers[zone].y] for zone in ids], "%.4f")
    city = np.load("../taxi/city/daily.npz")
    blocks, volumes, times = [], [], []
    rush, city_volumes, city_cross = [], [], []
    groups = np.loadtxt("../review/partitions.csv", skiprows=1, usecols=range(3,243), delimiter=",", dtype=int)
    upper = np.triu_indices(240, 1)
    masks = (groups[:,upper[0]]!=groups[:,upper[1]]).astype(float)
    duckdb.sql("SET threads=4")
    for month in range(7,15):
        start = f"2019-{month:02}-01" if month<=12 else f"2020-{month-12:02}-01"
        stop = f"2019-{month+1:02}-01" if month<12 else f"2020-{month-11:02}-01"
        filename = f"taxi{month:02}.parquet" if month<=12 else f"2020{month-12:02}.parquet"
        rides=duckdb.read_parquet(str(RAW/filename))
        rows = duckdb.sql(f"""SELECT day(tpep_pickup_datetime)-1 AS stamp, PULocationID, DOLocationID, count(*) AS trips
            FROM rides
            WHERE tpep_pickup_datetime >= '{start}' AND tpep_pickup_datetime < '{stop}'
            GROUP BY ALL""").fetchall()
        days = 29 if month==14 else 30 if month in (9,11) else 31
        cube = np.zeros((days, 266, 266), dtype=int)
        filtered = np.array([row for row in rows if None not in row and 1 <= row[1] <= 265 and 1 <= row[2] <= 265])
        cube[tuple(filtered[:, :3].T)] = filtered[:, 3]
        valid = cube[:, city["ids"]][:, :, city["ids"]]
        valid[:, np.arange(len(city["ids"])), np.arange(len(city["ids"]))] = 0
        valid = valid + valid.transpose(0, 2, 1)
        if month == 7:
            assert np.array_equal(valid, city["W"])
        pairs = valid[:,upper[0],upper[1]]
        city_cross.append(np.column_stack((pairs.sum(axis=1),pairs@masks.T)))
        city_volumes.append(valid.sum(axis=2))
        hourly = duckdb.sql(f"""SELECT day(tpep_pickup_datetime)-1, hour(tpep_pickup_datetime), PULocationID, count(*)
            FROM rides
            WHERE tpep_pickup_datetime >= '{start}' AND tpep_pickup_datetime < '{stop}'
            AND PULocationID BETWEEN 1 AND 265 AND DOLocationID BETWEEN 1 AND 265 GROUP BY ALL""").fetchall()
        timetable = np.zeros((days,24,266),int)
        timetable[tuple(np.array(hourly)[:,:3].T)] = np.array(hourly)[:,3]
        rush.append(np.stack([timetable[:,start:start+3,:][:,:,ids].sum(axis=1) for start in (7,16)],axis=1))
        local = cube[:, ids][:, :, ids]
        pickup = cube[:, ids].sum(axis=2)
        assert np.array_equal(pickup, timetable[:,:,ids].sum(axis=1))
        blocks.append(local)
        volumes.append(pickup)
        times.extend((month, day + 1, sum_in, allowed, internal, diagonal)
                     for day, (sum_in, allowed, internal, diagonal) in enumerate(zip(
                         np.bincount([row[0] for row in rows], [row[-1] for row in rows]).astype(int),
                         pickup.sum(axis=1), local.sum(axis=(1, 2)), local.trace(axis1=1, axis2=2))))
    local, pickup = np.concatenate(blocks), np.vstack(volumes)
    save("calendar", times)
    save("pickup", pickup)
    save("od", local.reshape(-1, len(ids)))
    save("rush",np.concatenate(rush).reshape(-1,len(ids)))
    save("city_cross",np.vstack(city_cross))
    save("city_endpoint",np.vstack(city_volumes))
    print("calendar columns: month,day,all_records,core_origins,core_both,within_same_zone")
    calendar = np.array(times)
    for month in range(7, 15):
        print(month, calendar[calendar[:, 0] == month, 2:].sum(axis=0))


def social():
    meta = np.loadtxt(RAW / "school.txt", dtype=str)
    student = {int(key): index for index, key in enumerate(meta[:, 0])}
    labels = np.unique(meta[:, 1], return_inverse=True)[1]
    contacts = np.loadtxt(RAW / "contacts.gz", usecols=(0, 1, 2), dtype=int)
    days = np.unique((contacts[:, 0] + 3600) // 86400, return_inverse=True)[1]
    assert days.max() == 4
    matrices = np.zeros((5, len(student), len(student)), int)
    first, second = (np.array([student[key] for key in col]) for col in contacts[:, 1:].T)
    np.add.at(matrices, (days, first, second), 1)
    matrices += matrices.transpose(0, 2, 1).copy()
    friends = np.zeros_like(matrices[0])
    for person, other in np.loadtxt(RAW / "friends.gz", dtype=int):
        friends[student[person], student[other]] = 1
    print("school", len(student), np.bincount(days), "friends", friends.sum())
    save("class", labels)
    save("school", matrices.reshape(-1, len(student)))
    save("friends", friends)
    members, departments = np.loadtxt(RAW / "dept.gz", dtype=int).T
    assert np.array_equal(members, np.arange(1005))
    links = np.loadtxt(RAW / "email.gz", dtype=int)
    mail = np.zeros((len(members), len(members)), dtype=int)
    mail[tuple(links.T)] = 1
    np.fill_diagonal(mail, 0)
    print("email", mail.sum(), "nonisolated", (mail + mail.T).any(axis=1).sum())
    save("email", mail)
    save("department", departments)


def votes():
    roster, records = {}, []
    with gzip.open(RAW / "wiki.gz", "rt", encoding="utf8") as stream:
        for voter, target, vote, year in re.findall(r"^SRC:([^\n]+)\nTGT:([^\n]+)\nVOT:(-?1)\nRES:[^\n]*\nYEA:(\d{4})", stream.read(), re.M):
            if voter != target:
                records.append((int(year), roster.setdefault(voter, len(roster)), roster.setdefault(target, len(roster)), int(vote)))
    records = np.array(records)
    train = records[records[:, 0] <= 2009]
    frequency = np.bincount(train[:, 1], minlength=len(roster))
    chosen = np.argsort(-frequency, kind="stable")[:600]
    mapping = np.full(len(roster), -1)
    mapping[chosen] = np.arange(len(chosen))
    subset = records[mapping[records[:, 1]] >= 0].copy()
    subset[:, 1] = mapping[subset[:, 1]]
    subset[:, 2] = np.unique(subset[:, [0, 2]], axis=0, return_inverse=True)[1].reshape(-1)
    raw = np.zeros((600, subset[:, 2].max()+1), dtype=int)
    subset_train = subset[subset[:, 0] <= 2009]
    np.add.at(raw, tuple(subset_train[:, 1:3].T), subset_train[:, 3])
    save("ballot", np.sign(raw[:, (raw != 0).sum(axis=0) >= 4]).T)
    save("votes", subset)
    print("signed records, selected", len(records), len(subset))
    print(np.unique(subset[:, 0], return_counts=True))
    for source in (records, subset):
        print("after 2009", np.sum(source[:, 0] > 2009))
    np.savetxt(DATA / "vote_counts.txt", np.array([[year, (records[:, 0] == year).sum(),
               (subset[:, 0] == year).sum()] for year in range(2003, 2014)]), fmt="%d")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("section",choices=["social","taxi","all"],default="all",nargs="?")
    parser.add_argument("--raw",type=Path,default=RAW)
    options=parser.parse_args()
    RAW=options.raw.resolve()
    fetch(options.section)
    if options.section in ["all","taxi"]:
        taxi()
    if options.section in ["all","social"]:
        social()
        votes()

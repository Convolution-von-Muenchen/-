"""Exploratory check for the city sample. Requires numpy, scipy, pyshp and shapely 2.
Run python check_geography.py with the supplied baseline and TLC map in data/.
"""
import csv
import sys
from pathlib import Path

import numpy as np
import shapefile
import shapely
from scipy.sparse.csgraph import connected_components
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
TAXI = HERE.parent / "taxi"
CITY = TAXI / "city"
sys.path.insert(0, str(TAXI))
from search import State, objective, rates, search


def polygons():
    with shapefile.Reader(str(HERE.parents[1] / "data/taxi_zones.zip")) as zones:
        return {
            item.record.LocationID: shapely.make_valid(shape(item.shape.__geo_interface__))
            for item in zones.iterShapeRecords()
        }


def neighbors(ids):
    zones = polygons()
    regions = np.array([zones[zone] for zone in ids])
    pairs = shapely.STRtree(regions).query(regions, predicate="intersects")
    left, right = pairs[:, pairs[0] < pairs[1]]
    borders = shapely.boundary(regions)
    shared = shapely.length(shapely.intersection(borders[left], borders[right]))
    kept = shared > 1.0
    left, right = left[kept], right[kept]
    np.savetxt(HERE / "city_adjacency.csv", np.column_stack((ids[left], ids[right])),
               fmt="%d", delimiter=",", header="zone_i,zone_j", comments="")
    adjacency = np.zeros((len(ids), len(ids)), dtype=bool)
    adjacency[left, right] = True
    return adjacency | adjacency.T


def main():
    with np.load(CITY / "daily.npz") as data:
        ids, trips = data["ids"], data["W"]
    initial = np.loadtxt(CITY / "initial.csv", delimiter=",", skiprows=1, dtype=int)
    assert np.array_equal(initial[:, 0], ids)
    start = initial[:, 2] - 1
    with (CITY / "labels.csv").open(encoding="utf8") as source:
        reader = csv.reader(source)
        assert [int(zone) for zone in next(reader)[3:]] == ids.tolist()
        published = {int(row[2]): np.array(row[3:], dtype=int) for row in reader
                     if float(row[0]) == 0.5 and row[1] == "kick"}
    daily = trips / (trips.sum(axis=(1, 2)) / 2)[:, None, None]
    volume = trips[:21].sum(axis=(0, 1)) / trips[:21].sum()
    adjacency = neighbors(ids)
    geography = adjacency / (adjacency.sum() / 2)
    print("Neighbor pairs", adjacency.sum() // 2, "base components",
          connected_components(adjacency, directed=False, return_labels=False))
    results = []
    groups = []

    def record(method, beta, seed, labels):
        differences = labels[:, None] != labels[None, :]
        components = connected_components(adjacency & ~differences, directed=False, return_labels=False)
        split = adjacency[differences].sum() / adjacency.sum()
        held_out = rates(daily[21:], labels)
        shares = np.bincount(labels, weights=volume)
        assert np.array_equal(np.bincount(labels), np.bincount(start))
        assert shares.min() >= .15 - 1e-12 and shares.max() <= .35 + 1e-12
        results.append([method, beta, seed, components, split, held_out.mean(),
                        held_out.max(), objective(held_out, .5)])
        groups.append([method, beta, seed, *labels])

    record("spectral", 0, -1, start)
    print("Initial", results[0])
    for beta in (0, 0.1, 0.5):
        training = daily[:21] + beta * geography
        state = State(training, start, volume)
        for seed in range(20):
            labels = search(training, volume, state, seed, 1600, .5, "kick")
            if beta == 0:
                assert np.array_equal(labels, published[seed])
            record("kick", beta, seed, labels)
        print("beta", beta, "medians", np.median([row[3:] for row in results[-20:]], axis=0))
        print("seed zero", results[-20])
    for name, columns, rows in [
        ("scores", ["components", "split_fraction", "test_mean", "test_max", "test_J"], results),
        ("partitions", ids, groups),
    ]:
        with (HERE / f"{name}.csv").open("w", encoding="utf8", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["method", "beta", "seed", *columns])
            writer.writerows(rows)


if __name__ == "__main__":
    main()

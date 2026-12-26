"""Validate a FastMatrixIO timing log and report ratios of mean durations."""
import csv
from itertools import permutations
from pathlib import Path
import statistics
import sys

path = Path(sys.argv[1])
with path.open(encoding="utf-8") as f:
    rows = [dict((k, float(v)) for k, v in row.items()) for row in csv.DictReader(f)]

stages = ["read_s", "prepare_s", "select_s", "search_s", "output_s"]
inputs = ["adj_s", "mass_s", "duration_s", "flows_s", "months_s", "seeds_s"]
assert len(rows) == 21
orders = set()
groups = {i: [] for i in range(1, 4)}
for trial in range(7):
    batch = rows[trial*3:trial*3+3]
    assert [r["position"] for r in batch] == [1, 2, 3]
    if trial:
        orders.add(tuple(r["method"] for r in batch))
    for r in batch:
        assert r["trial"] == trial
        assert abs(sum(r[s] for s in stages) - r["total_s"]) < 1e-9
        assert abs(sum(r[s] for s in inputs) - r["read_s"]) < 1e-9
        assert abs(r["search_s"] + r["select_s"] - r["core_s"]) < 1e-9
        assert all(r[k] >= 0 for k in stages + inputs)
        assert r["max_J_diff"] < 1e-11 and r["max_neighborhood_diff"] < 1e-11
        assert abs(r["final_J"] - .7282290348014915) < 1e-11
        if trial:
            groups[r["method"]].append(r)
assert orders == set(permutations((1, 2, 3)))
names = ["original", "flowcut", "flowcut_fastio"]
with path.with_name("summary.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["stage"] + [name + "_mean" for name in names] +
                    [name + "_median" for name in names] +
                    ["flowcut_over_combined", "original_over_combined", "min_flowcut_ratio",
                     "max_flowcut_ratio", "min_original_ratio", "max_original_ratio"])
    for stage in stages + ["core_s", "total_s"] + inputs:
        values = [[r[stage] for r in groups[i]] for i in range(1, 4)]
        a, b, c = map(statistics.mean, values)
        paired = [x / y for x, y in zip(values[1], values[2])]
        base = [x / y for x, y in zip(values[0], values[2])]
        writer.writerow([stage, a, b, c, *map(statistics.median, values),
                         b/c, a/c, min(paired), max(paired), min(base), max(base)])
        print(f"{stage:12} {a:10.6f} {b:10.6f} {c:10.6f} {b/c:7.2f}x {a/c:7.2f}x")
print("Max discrepancy vs original", max(r["max_J_diff"] for r in rows))

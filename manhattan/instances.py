"""Real contiguous 12/14-node benchmarks. Enumerate feasible connected exact covers."""

from itertools import combinations

import numpy as np

from .paths import DATA


def covers(adj, mass):
    size = len(mass)
    full = (1 << size) - 1
    neighbor = [sum(1 << int(index) for index in np.flatnonzero(row)) for row in adj]
    blocks = [[] for slot in range(size)]
    for count in range(2, min(7, size - 6) + 1):
        for members in combinations(range(size), count):
            share = mass[list(members)].sum()
            if not 0.15 - 1e-12 <= share <= 0.35 + 1e-12:
                continue
            mask = sum(1 << index for index in members)
            reached = 1 << members[0]
            while True:
                expanded = reached
                for index in members:
                    if reached & (1 << index):
                        expanded |= neighbor[index] & mask
                if reached == expanded:
                    break
                reached = expanded
            if reached == mask:
                blocks[members[0]].append((mask, list(members)))
    labels = np.zeros(size, int)

    def split(remaining, slot):
        if slot == 5:
            if not remaining:
                yield labels.copy()
            return
        if remaining.bit_count() < 2 * (5 - slot):
            return
        first = (remaining & -remaining).bit_length() - 1
        for mask, members in blocks[first]:
            if mask & remaining == mask:
                labels[members] = slot
                yield from split(remaining ^ mask, slot + 1)

    return list(split(full, 1))


def main():
    adj = np.loadtxt(DATA / "adj.txt", int)
    centers = np.loadtxt(DATA / "centers.txt")
    zones = np.loadtxt(DATA / "zones.txt", int)
    orders = np.loadtxt(DATA / "loads.txt", int).reshape(-1, 8, 64)[:123, 0, :].sum(axis=0)
    instances = []
    for count in [12, 14]:
        for start in [87, 79, 90, 161, 230, 141]:
            index = int(np.flatnonzero(zones == start)[0])
            distance = np.linalg.norm(centers - centers[index], axis=1)
            ids = [index]
            while len(ids) < count:
                options = adj[ids].any(axis=0)
                options[ids] = False
                ids.append(int(np.argmin(np.where(options, distance, np.inf))))
            ids = np.sort(ids)
            solutions = covers(adj[np.ix_(ids, ids)], orders[ids] / orders[ids].sum())
            print(count, start, len(solutions))
            if not solutions:
                raise ValueError("No feasible exact cover")
            instances.append([start, count, len(solutions), *(ids + 1), *([0] * (14 - count))])
            np.savetxt(DATA / f"covers{len(instances)}.txt", solutions, fmt="%d")
    np.savetxt(DATA / "cases.txt", instances, fmt="%d")


if __name__ == "__main__":
    main()

"""Forecast previously unobserved contacts without exporting pair-level results."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import expm
from scipy.stats import poisson

from manhattan.paths import ROOT

SOURCE = ROOT / "experiments/study/data"
OUTPUT = Path(__file__).parent / "results"
TIMES = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)


def metrics(scores, truth, limit=100):
    """Non-interpolated AP at distinct thresholds; expected hits for random tie breaks."""
    values, groups = np.unique(np.round(scores, 12), return_inverse=True)
    sizes = np.bincount(groups)[::-1]
    hits = np.bincount(groups, weights=truth)[::-1]
    if not truth.any() or len(truth) < limit:
        raise ValueError("Need positive observations and enough candidates")
    ap = (hits * (hits.cumsum() / sizes.cumsum())).sum() / hits.sum()
    slots = np.clip(limit - sizes.cumsum() + sizes, 0, sizes)
    precision = (slots * hits / sizes).sum() / limit
    return ap, precision


def approximate(norm, tau, pairs, reference, limit=100):
    """Stop once a nonnegative Poisson-tail bound separates ranks k and k+1."""
    power = np.eye(len(norm))
    coefficient = np.exp(-tau)
    series = coefficient * power
    exact = reference[pairs]
    for degree in range(1, 101):
        power = power @ norm
        coefficient *= tau / degree
        series += power * coefficient
        scores = series[pairs]
        error = float(np.max(abs(exact - scores)))
        bound = poisson.sf(degree, tau)
        assert error <= bound + 1e-12
        threshold = np.partition(scores, -limit - 1)[-limit - 1 :]
        gap = np.min(threshold[1:]) - threshold[0]
        if gap > bound + 1e-12:
            chosen = np.argpartition(scores, -limit)[-limit:]
            actual = np.argpartition(exact, -limit)[-limit:]
            assert set(chosen) == set(actual)
            return dict(degree=degree, tail=bound, gap=gap, max_error=error, certified=True)
    return dict(degree=degree, tail=bound, gap=gap, max_error=error, certified=False)


def replay(matrices, labels, backend=None):
    rows = []
    diagnostics = []
    tuned = None
    for day in (3, 4, 5):
        past = matrices[: day - 1].sum(axis=0)
        edges = (past > 0).astype(float)
        degree = edges.sum(axis=1)
        both = (degree[:, None] > 0) & (degree[None, :] > 0)
        fresh = np.triu((past == 0) & both, 1)
        same = labels[:, None] == labels
        following = matrices[day - 1] > 0
        neighbors = edges @ edges
        inv = 1 / np.maximum(1, degree)
        norm = edges * np.sqrt(np.outer(inv, inv))
        methods = {
            "neighbors": neighbors,
            "resources": (edges * inv) @ edges,
            "degree": np.outer(degree, degree),
            "jaccard": neighbors / np.maximum(1, degree[:, None] + degree - neighbors),
            "same_class": same.astype(float),
        }
        choices = []
        for index, tau in enumerate(TIMES):
            kernel = expm(tau * (norm - np.eye(len(labels))))
            if backend is not None:
                np.testing.assert_allclose(kernel, backend[day - 3, index], atol=2e-12, rtol=0)
            ap, precision = metrics(kernel[fresh], following[fresh])
            choices.append((ap, -tau, kernel))
            details = approximate(norm, tau, fresh, kernel)
            diagnostics.append(dict(day=day, tau=tau, AP=ap, P100=precision, **details))
        if day == 3:
            tuned = max(range(len(choices)), key=lambda index: choices[index][:2])
        methods["heat"] = choices[tuned][2]
        for scope, mask in [("all", fresh), ("within", fresh & same), ("between", fresh & ~same)]:
            truth = following[mask]
            for name, score in methods.items():
                ap, precision = metrics(score[mask], truth)
                rows.append(
                    dict(
                        day=day,
                        scope=scope,
                        method=name,
                        candidates=len(truth),
                        hits=truth.sum(),
                        prevalence=truth.mean(),
                        AP=ap,
                        P100=precision,
                    )
                )
    detail = pd.DataFrame(diagnostics)
    detail["selected"] = detail.tau == TIMES[tuned]
    return pd.DataFrame(rows), detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-baltamatica", action="store_true")
    args = parser.parse_args()
    matrices = np.loadtxt(SOURCE / "school.txt", int).reshape(5, 329, 329)
    labels = np.loadtxt(SOURCE / "class.txt", int)
    assert np.array_equal(matrices, matrices.transpose(0, 2, 1))
    assert np.trace(matrices, axis1=1, axis2=2).sum() == 0
    backend = None
    if args.check_baltamatica:
        backend = np.fromfile(ROOT / "tmp/school_heat.bin", "<f8").reshape(3, len(TIMES), 329, 329)
    scores, checks = replay(matrices, labels, backend)
    OUTPUT.mkdir(exist_ok=True)
    scores.to_csv(OUTPUT / "contacts.csv", index=False)
    checks.to_csv(OUTPUT / "heat.csv", index=False)
    print(scores.query("scope=='all'").round(5).to_string(index=False))
    print(checks[checks.selected].to_string(index=False))


if __name__ == "__main__":
    main()

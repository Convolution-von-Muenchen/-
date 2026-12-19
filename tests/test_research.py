"""Fast tests for the modeling conventions and the published interactive example."""

import json
import unittest
from itertools import permutations

import numpy as np
import pandas as pd

from manhattan.evaluate import daily, frontier
from manhattan.instances import covers
from manhattan.paths import DEMO, OUT
from manhattan.verify import align, dates, flows, loads, names, objective, periods, weekend


class PartitionTests(unittest.TestCase):
    def test_relabelling_never_counts_as_switch(self):
        labels = np.arange(1, 5).repeat(3)
        for permutation in permutations(range(1, 5)):
            permuted = np.array(permutation)[labels - 1]
            np.testing.assert_array_equal(align(labels, permuted), labels)
            permuted[0] = permuted[-1]
            self.assertEqual(np.count_nonzero(align(labels, permuted) != labels), 1)

    def test_exact_cover_of_path(self):
        chain = np.eye(8, k=1, dtype=int) + np.eye(8, k=-1, dtype=int)
        solutions = covers(chain, np.full(8, 1 / 8))
        np.testing.assert_array_equal(solutions, [[1, 1, 2, 2, 3, 3, 4, 4]])
        chain[0, 1] = chain[1, 0] = 0
        self.assertEqual(covers(chain, np.full(8, 1 / 8)), [])

    def test_frontier_discards_dominated_points_and_ties(self):
        table = np.zeros((5, 9))
        table[:, 0] = [0.60, 0.64, 0.57, 0.57, 0.61]
        table[:, 6] = [0.01, 0.01, 0.02, 0.02, 0.03]
        self.assertEqual(frontier(table), [0, 2])

    def test_duration_budget_is_inclusive(self):
        table = np.zeros((2, 9))
        table[:, 0] = [0.58, 0.53]
        table[:, 6] = [0.01, 0.0101]
        values = objective(table, [0, 0, 0, 0, 4, 0.05, 0.01])
        np.testing.assert_equal(values, [0.58, np.inf])

    def test_calendar_is_contiguous_and_disjoint(self):
        expected = pd.date_range("2019-07-01", "2020-03-31")
        np.testing.assert_equal(dates, expected.strftime("%Y%m%d").to_numpy(int))
        np.testing.assert_equal(weekend, expected.day_of_week >= 5)
        np.testing.assert_equal(np.concatenate(list(periods.values())), np.arange(len(dates)))
        rolling = pd.read_csv(OUT / "rolling.csv")
        self.assertTrue((rolling.fit_end // 100 < rolling.month).all())

    def test_cut_excludes_same_zone_and_load_includes_external_trips(self):
        day = 0
        plan = names.peak.to_numpy()
        matrix = flows[day, 0]
        self.assertGreater(loads[day, 0].sum(), matrix.sum())
        self.assertGreater(matrix.trace(), 0)
        within = sum(matrix[np.ix_(plan == label, plan == label)].sum() for label in range(1, 5))
        expected = (matrix.sum() - within) / (matrix.sum() - matrix.trace())
        observed = daily(plan, np.array([day])).iloc[0]
        self.assertAlmostEqual(observed["cut"], expected)
        shares = np.bincount(plan, weights=loads[day, 0])[1:] / loads[day, 0].sum()
        self.assertAlmostEqual(observed["count"], max(0, abs(shares - 0.25).max() - 0.05))

    def test_demo_matches_replay(self):
        page = (DEMO / "index.html").read_text("utf8")
        state, _ = json.JSONDecoder().raw_decode(page.split("const dataset=", 1)[1])
        self.assertEqual(len({part["zone"] for part in state["paths"]}), 64)
        self.assertEqual(
            [state["modes"][index]["changed"] for index in state["alternatives"]], [2, 4, 8]
        )
        sample = state["modes"][0]
        self.assertEqual(len(sample["windows"]), 91)
        counts, seconds = np.array(sample["windows"][41][4:6])
        self.assertEqual(int(counts.sum()), 35324)
        self.assertAlmostEqual(100 * counts.max() / counts.sum(), 29.27, places=2)
        self.assertAlmostEqual(100 * seconds.max() / seconds.sum(), 32.35, places=2)
        for mode in state["modes"]:
            groups = np.asarray(mode["groups"]) + 1
            days = np.r_[periods["replay"], periods["stress"]]
            np.testing.assert_allclose(mode["cut"], daily(groups, days)["cut"], atol=1e-12, rtol=0)
            np.testing.assert_array_equal(
                np.asarray(mode["windows"]).sum(axis=2), loads[days].sum(axis=2)
            )


if __name__ == "__main__":
    unittest.main()

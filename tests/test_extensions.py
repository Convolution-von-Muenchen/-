"""Offline tests of the extension algorithms, including exact toy problems."""

import unittest
from itertools import product

import numpy as np
import pandas as pd
from scipy.linalg import expm

from extensions.bikes import transport, transport_lp
from extensions.diagnostics import exchange
from extensions.operations import fleet, myopic
from extensions.prepare import OUTPUT
from extensions.replay import Planner, changes
from extensions.social import approximate, metrics


class MapTests(unittest.TestCase):
    def test_temporary_label_permutations_are_free(self):
        original = np.repeat(np.arange(1, 5), 16)
        swapped = 5 - original
        changed = swapped.copy()
        changed[0] = 1
        np.testing.assert_array_equal(changes(original, np.array([swapped, changed])), [0, 1])

    def test_path_uses_only_complete_past_months(self):
        original = np.repeat(np.arange(1, 5), 16)
        groups = np.array([original, np.roll(original, 1)])
        costs = np.ones((2, 5, 5))
        costs[1, 2:, 4] = 0
        loads = np.full((5, 64), 10)
        before = Planner(groups, costs.copy(), loads.copy()).path(2, 4, 1, 0.0)
        costs[:, 3:, :] = 10
        loads[3:, 0] = 1000000
        after = Planner(groups, costs, loads).path(2, 4, 1, 0.0)
        self.assertEqual(before, after)
        self.assertEqual(before, [(0, 0), (1, 4)])

    def test_pair_can_cross_a_strict_barrier(self):
        scores = exchange().J
        self.assertGreater(min(scores[1:3]), scores[0])
        self.assertLess(scores[3], scores[0])
        plans = pd.read_csv(OUTPUT / "radius_plans.csv")
        np.testing.assert_array_equal(plans.fit_2025_r2, plans.fit_2025_r3)
        self.assertEqual(sum(plans.fit_2025_r2 != plans.fit_2025_r0), 5)


class InventoryTests(unittest.TestCase):
    def test_exhaustive_integer_inventory_paths(self):
        demand = np.array([[3, -1, -2], [-2, 2, 0], [1, -3, 2]])
        possible = [s for s in product(range(-1, 2), repeat=3) if sum(s) == 0]
        zero = (0, 0, 0)
        optimum = min(
            np.maximum(0, demand + np.diff([zero, s, t, zero], axis=0)).sum()
            for s, t in product(possible, repeat=2)
        )
        self.assertEqual(optimum, transport(demand, 1))
        self.assertAlmostEqual(optimum, transport_lp(demand, 1))

    def test_reset_and_lookahead(self):
        rng = np.random.default_rng(52)
        for steps in (1, 2, 8):
            for _ in range(4):
                departures = rng.integers(0, 15, size=(steps, 4))
                flow = departures - departures[:, ::-1]
                costs = [transport(flow, b) for b in (0, 1, 4, 9, np.inf)]
                self.assertTrue((np.diff(costs) <= 0).all())
                self.assertEqual(costs[0], myopic(flow, 0))
                self.assertGreaterEqual(myopic(flow, 4), costs[2])
                self.assertAlmostEqual(costs[2], transport_lp(flow, 4))

    def test_reject_inconsistent_flows(self):
        for demand, b in [
            (np.array([[2, -1]]), 1),
            (np.array([[0, 0]]), -1),
            (np.array([[0.5, -0.5]]), 2),
        ]:
            with self.assertRaises(ValueError):
                transport(demand, b)

    def test_real_arrivals_and_simultaneous_reuse(self):
        self.assertEqual(fleet([], [], [], []), (0, 0))
        self.assertEqual(fleet([1, 2], [2, 3], [0, 1], [1, 0]), (1, 1))
        self.assertEqual(fleet([1, 2], [2, 3], [0, 0], [1, 1]), (2, 1))
        self.assertEqual(fleet([1, 2], [3, 4], [0, 1], [1, 0]), (2, 2))


class LinkTests(unittest.TestCase):
    def test_threshold_ties(self):
        scores = np.array([3.0, 2.0, 2.0, 1.0])
        truth = np.array([True, True, False, False])
        ap, precision = metrics(scores, truth, 2)
        self.assertAlmostEqual(ap, (1 + 2 / 3) / 2)
        self.assertEqual(precision, 0.75)
        self.assertEqual(metrics(np.ones(4), truth, 1), (0.5, 0.5))

    def test_stopping_rule_and_an_unresolved_tie(self):
        matrix = np.array([[0, 1, 0], [1, 0, 0], [0, 0, 0]], float)
        pairs = np.triu_indices(3, 1)
        exact = expm(matrix - np.eye(3))
        result = approximate(matrix, 1, pairs, exact, limit=1)
        self.assertTrue(result["certified"])
        self.assertLess(result["tail"], result["gap"])
        self.assertFalse(approximate(matrix, 1, pairs, exact, limit=2)["certified"])


if __name__ == "__main__":
    unittest.main()

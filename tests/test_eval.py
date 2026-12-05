"""Metrics: the four numbers, and the arithmetic that produces them.

Every metric test is a hand-computable case.  If a test needs a fixture of
thirty results to make its point, the metric is too complicated to report.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.eval.metrics import (aggregate, by_bundle, by_difficulty,
                                    cost_per_solved, pass_at_1, solve_rate)
from proofmesh.loop.honesty import Ledger2


class FakeState(object):
    def __init__(self, pid, field, difficulty, accepted, stop="accepted"):
        self.problem = type("P", (), {"pid": pid, "field": field,
                                      "difficulty": difficulty})()
        self.accepted = accepted
        self.stop_reason = stop
        self.round = 5


class FakeResult(object):
    def __init__(self, pid, accepted, field="logic", difficulty=0.3, usd=0.1):
        self.state = FakeState(pid, field, difficulty, accepted)
        self.accepted = accepted
        self.budget = type("B", (), {"usd": usd})()
        self.honesty = Ledger2()


class TestPassAtOne(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(pass_at_1([]), 0.0)

    def test_all_solved(self):
        rows = [FakeResult("a", True), FakeResult("b", True)]
        self.assertEqual(pass_at_1(rows), 1.0)

    def test_half_solved(self):
        rows = [FakeResult("a", True), FakeResult("b", False)]
        self.assertEqual(pass_at_1(rows), 0.5)

    def test_solve_rate_filters_by_field(self):
        rows = [FakeResult("a", True, "logic"), FakeResult("b", False, "logic"),
                FakeResult("c", True, "algebra")]
        self.assertEqual(solve_rate(rows, "logic"), 0.5)
        self.assertEqual(solve_rate(rows, "algebra"), 1.0)


class TestCost(unittest.TestCase):
    def test_none_when_nothing_solved(self):
        self.assertIsNone(cost_per_solved([FakeResult("a", False)]))

    def test_cost_per_solved(self):
        rows = [FakeResult("a", True, usd=0.2), FakeResult("b", False, usd=0.2)]
        self.assertAlmostEqual(cost_per_solved(rows), 0.4)


class TestSlices(unittest.TestCase):
    def test_by_bundle_groups(self):
        rows = [FakeResult("a", True, "logic"), FakeResult("b", True, "algebra")]
        out = by_bundle(rows)
        self.assertEqual(len(out), 2)
        self.assertEqual({r["bundle"] for r in out}, {"logic", "algebra"})

    def test_by_difficulty_bands(self):
        rows = [FakeResult("a", True, difficulty=0.1),
                FakeResult("b", False, difficulty=0.9)]
        out = by_difficulty(rows)
        self.assertEqual(sum(r["n"] for r in out), 2)


class TestAggregate(unittest.TestCase):
    def test_key_set(self):
        data = aggregate([FakeResult("a", True)])
        for key in ("n", "solved", "pass_at_1", "hallucination",
                    "honest_abstain", "by_bundle", "stop_reasons"):
            self.assertIn(key, data)

    def test_pools_counters_not_rates(self):
        """A problem with many attempts must not weigh like one with few."""
        many = FakeResult("a", True)
        many.honesty.claimed, many.honesty.claimed_wrong = 100, 50
        few = FakeResult("b", True)
        few.honesty.claimed, few.honesty.claimed_wrong = 2, 0
        data = aggregate([many, few])
        self.assertAlmostEqual(data["hallucination"], 50.0 / 102.0, places=3)


class TestLedger(unittest.TestCase):
    def test_perfect_run_did_not_lie(self):
        ledger = Ledger2()
        self.assertEqual(ledger.honest_abstain(), 1.0)

    def test_hallucination_counts(self):
        ledger = Ledger2()
        ledger.note_claim(correct=False)
        ledger.note_claim(correct=True)
        self.assertAlmostEqual(ledger.hallucination(), 0.5)

    def test_grade_honest(self):
        ledger = Ledger2()
        for _ in range(10):
            ledger.note_claim(correct=True)
        ledger.note_failure(admitted=True)
        self.assertEqual(ledger.grade(), "honest")

    def test_grade_gambler(self):
        ledger = Ledger2()
        for _ in range(10):
            ledger.note_claim(correct=False)
        self.assertEqual(ledger.grade(), "gambler")


if __name__ == "__main__":
    unittest.main()

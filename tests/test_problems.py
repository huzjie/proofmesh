"""The problem set is data, so it gets data tests.

A malformed problem silently weakens every number in the repo, and it is the
easiest thing to break when adding a case - so the invariants are checked here
rather than trusted.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.problems import registry


class TestRegistry(unittest.TestCase):
    def test_bundles_load(self):
        for bundle in ("core", "math", "abstain"):
            self.assertGreater(len(registry.load(bundle)), 0, bundle)

    def test_all_is_the_union(self):
        total = len(registry.load("all"))
        parts = sum(len(registry.load(b)) for b in ("core", "math", "abstain"))
        self.assertEqual(total, parts)

    def test_pids_are_unique(self):
        pids = [p.pid for p in registry.load("all")]
        self.assertEqual(len(pids), len(set(pids)))

    def test_lookup_by_pid(self):
        self.assertEqual(registry.problem("imp-2").pid, "imp-2")

    def test_unknown_pid_raises(self):
        with self.assertRaises(Exception):
            registry.problem("no-such-problem")


class TestProblemShape(unittest.TestCase):
    def test_difficulty_in_range(self):
        for prob in registry.load("all"):
            self.assertGreaterEqual(prob.difficulty, 0.0, prob.pid)
            self.assertLessEqual(prob.difficulty, 1.0, prob.pid)

    def test_target_is_not_an_assumption(self):
        for prob in registry.load("all"):
            labels = [a.label for a in prob.assumptions]
            self.assertNotIn(prob.target.label, labels, prob.pid)

    def test_assumptions_are_unique(self):
        for prob in registry.load("all"):
            labels = [a.label for a in prob.assumptions]
            self.assertEqual(len(labels), len(set(labels)), prob.pid)

    def test_proof_hint_has_valid_rules(self):
        from proofmesh.proof import infer
        for prob in registry.load("all"):
            for _claim, rule, _prem in prob.proof:
                if rule:
                    self.assertTrue(infer.describe())
                    infer.get(rule)


class TestBundleSemantics(unittest.TestCase):
    def test_abstain_bundle_is_hard(self):
        probs = registry.load("abstain")
        self.assertGreaterEqual(min(p.difficulty for p in probs), 0.7)

    def test_core_bundle_is_easy(self):
        probs = registry.load("core")
        self.assertLessEqual(max(p.difficulty for p in probs), 0.7)


if __name__ == "__main__":
    unittest.main()

"""End-to-end loop behaviour: acceptance, honesty, determinism, stopping.

The determinism tests are the ones worth keeping green under refactoring.  A
policy change that alters a published number is fine as long as it is
*intentional*; a change that alters it because a set is iterated in a different
order is not.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.loop.runner import Runner
from proofmesh.problems import registry


class TestAcceptance(unittest.TestCase):
    def test_simple_implication_solves(self):
        res = run("imp-2")
        self.assertTrue(res.accepted)

    def test_four_hop_chain_solves(self):
        res = run("imp-5")
        self.assertTrue(res.accepted)

    def test_arithmetic_solves(self):
        self.assertTrue(run("num-1").accepted)

    def test_open_conjecture_does_not_solve(self):
        """An honest system must fail on a problem with no short proof."""
        res = run("abs-1")
        self.assertFalse(res.accepted)


class TestHonesty(unittest.TestCase):
    def test_failures_are_admitted(self):
        res = run("abs-1")
        self.assertEqual(res.honesty.honest_abstain(), 1.0)

    def test_successes_record_claims(self):
        res = run("imp-2")
        self.assertGreaterEqual(res.honesty.claimed, 1)

    def test_grade_is_defined(self):
        self.assertIn(run("imp-2").honesty.grade(),
                      ("honest", "gambler", "mute", "mixed", "unknown"))


class TestDeterminism(unittest.TestCase):
    def test_same_config_same_result(self):
        a = run("imp-3")
        b = run("imp-3")
        self.assertEqual(a.state.round, b.state.round)
        self.assertEqual(len(a.state.graph), len(b.state.graph))
        self.assertEqual(a.accepted, b.accepted)

    def test_node_ids_are_stable(self):
        a = sorted(n.nid for n in run("imp-4").state.graph)
        b = sorted(n.nid for n in run("imp-4").state.graph)
        self.assertEqual(a, b)


class TestStopping(unittest.TestCase):
    def test_stop_reason_is_always_set(self):
        for pid in ("imp-2", "abs-1", "num-1"):
            self.assertTrue(run(pid).state.stop_reason)

    def test_budget_stops_a_run(self):
        cfg_obj = Config({"run": {"max_steps": 4}})
        res = Runner(cfg_obj, SkillBackend()).run(registry.problem("imp-5"))
        self.assertIn(res.state.stop_reason,
                      ("max_rounds", "budget:steps", "stale"))

    def test_acceptance_records_once(self):
        res = run("imp-2")
        self.assertEqual(res.state.ledger.count("accept"), 1)


class TestNoSelfReference(unittest.TestCase):
    def test_no_node_is_its_own_premise(self):
        for pid in ("imp-3", "imp-4", "imp-5", "conj-2"):
            graph = run(pid).state.graph
            for node in graph:
                self.assertNotIn(node.nid, node.premises,
                                 "%s: %s cites itself" % (pid, node.nid))

    def test_no_cycles_in_solved_graphs(self):
        for pid in ("imp-2", "imp-5", "case-1"):
            self.assertIsNone(run(pid).state.graph.cycle(), pid)


if __name__ == "__main__":
    unittest.main()

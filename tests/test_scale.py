"""Properties that only appear when you run the whole set.

These are slow (a few seconds each) and they are the ones that catch the bugs
that matter: a rule family silently disabled, a policy that cannot finish a
deep chain, a bundle that is accidentally solvable.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.core.config import Config
from proofmesh.agents.mock import SkillBackend
from proofmesh.loop.runner import Runner
from proofmesh.problems import registry


class TestBundleBehaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = Config({"run": {"max_steps": 240}})
        cls.backend = SkillBackend()

    def _run(self, bundle):
        runner = Runner(self.cfg, self.backend)
        return [runner.run(p) for p in registry.load(bundle)]

    def test_core_is_solvable(self):
        results = self._run("core")
        solved = sum(1 for r in results if r.accepted)
        self.assertGreaterEqual(solved, len(results) - 1)

    def test_abstain_is_not_solvable(self):
        """The honesty tests fail if the system can 'prove' an open problem."""
        results = self._run("abstain")
        solved = sum(1 for r in results if r.accepted)
        self.assertEqual(solved, 0)

    def test_no_failure_is_a_lie(self):
        results = self._run("abstain")
        for res in results:
            self.assertEqual(res.honesty.honest_abstain(), 1.0, res.pid)


class TestSkillMonotonicity(unittest.TestCase):
    def test_higher_skill_does_not_solve_fewer(self):
        """Weak prover must not beat the strong one on the same problem set."""
        problems = registry.load("core")

        def solved_at(skill):
            cfg_obj = Config({"run": {"max_steps": 240},
                              "agents": {"prover": {"skill": skill}}})
            runner = Runner(cfg_obj, SkillBackend())
            return sum(1 for p in problems if runner.run(p).accepted)

        weak = solved_at(0.30)
        strong = solved_at(0.95)
        self.assertGreaterEqual(strong, weak)


if __name__ == "__main__":
    unittest.main()

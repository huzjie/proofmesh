"""The generator is the reproducibility guarantee, so it gets the most tests.

If any of these fail, every published number in the repo drifts.  That is a
much bigger deal than a rule engine bug, because a rule bug is visible and a
PRNG bug is not.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.core.rng import Rng, fnv1a, seed_from, rng_for


class TestSeed(unittest.TestCase):
    def test_fnv1a_is_stable(self):
        self.assertEqual(fnv1a("proofmesh"), fnv1a("proofmesh"))

    def test_fnv1a_differs_on_one_char(self):
        self.assertNotEqual(fnv1a("prover1"), fnv1a("prover2"))

    def test_seed_is_63_bit(self):
        self.assertEqual(seed_from("a", "b", 1) >> 63, 0)

    def test_consecutive_indices_differ(self):
        """The bug that motivated the finaliser: index n and n+1 correlate."""
        seeds = [seed_from("prover", "goal", i) for i in range(6)]
        self.assertEqual(len(set(seeds)), 6)

    def test_first_draw_uncorrelated_across_indices(self):
        """Five consecutive attempts must not all land on the same side."""
        draws = [rng_for("pid", "prover", "goal", i).random()
                 for i in range(1, 13)]
        self.assertGreater(len({d < 0.5 for d in draws}), 1)


class TestRng(unittest.TestCase):
    def test_uniform_in_range(self):
        rng = Rng(1234)
        for _ in range(200):
            value = rng.random()
            self.assertGreaterEqual(value, 0.0)
            self.assertLess(value, 1.0)

    def test_deterministic(self):
        a, b = Rng(42), Rng(42)
        self.assertEqual([a.random() for _ in range(5)],
                         [b.random() for _ in range(5)])

    def test_bernoulli_extremes(self):
        rng = Rng(7)
        self.assertFalse(any(rng.bernoulli(0.0) for _ in range(50)))
        self.assertTrue(all(rng.bernoulli(1.0) for _ in range(50)))

    def test_bernoulli_rate_is_sane(self):
        rng = Rng(99)
        hits = sum(1 for _ in range(4000) if rng.bernoulli(0.7))
        self.assertGreater(hits / 4000.0, 0.64)
        self.assertLess(hits / 4000.0, 0.76)

    def test_randint_bounds(self):
        rng = Rng(3)
        values = {rng.randint(2, 5) for _ in range(500)}
        self.assertEqual(values, {2, 3, 4, 5})

    def test_shuffle_preserves_multiset(self):
        rng = Rng(11)
        items = list(range(20))
        rng.shuffle(items)
        self.assertEqual(sorted(items), list(range(20)))

    def test_gauss_is_finite(self):
        rng = Rng(5)
        for _ in range(200):
            value = rng.gauss(0.0, 1.0)
            self.assertEqual(value, value)          # not NaN
            self.assertLess(abs(value), 12.0)


if __name__ == "__main__":
    unittest.main()

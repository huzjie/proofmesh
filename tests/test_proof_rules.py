"""Rule engine: every rule gets a pass case and a fail case.

A rule that accepts everything and a rule that rejects everything both pass a
smoke test, so each rule is pinned from both sides.  The fail case uses the
*nearest* wrong input rather than an obviously wrong one - an obviously wrong
input proves nothing about the boundary.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.proof import infer
from proofmesh.proof.claim import Claim


def c(pred, args=(), label=None):
    return Claim(pred, args, "lemma", label)


class TestModusPonens(unittest.TestCase):
    def test_accepts(self):
        p = c("p", (), "p")
        imp = c("implies", ("p", "q"))
        q = c("q", (), "q")
        self.assertIsNone(infer.apply_rule("mp", [p, imp], q))

    def test_premise_order_is_significant(self):
        """``mp`` expects (atom, implication); swapping them is a shape error.

        Pinned as a test because "does order matter" is the first question a
        caller asks, and the answer is not obvious from the rule's name.
        """
        p = c("p", (), "p")
        imp = c("implies", ("p", "q"))
        q = c("q", (), "q")
        self.assertIsNotNone(infer.apply_rule("mp", [imp, p], q))

    def test_rejects_wrong_conclusion(self):
        p = c("p", (), "p")
        imp = c("implies", ("p", "q"))
        r = c("r", (), "r")
        self.assertIsNotNone(infer.apply_rule("mp", [p, imp], r))

    def test_rejects_wrong_antecedent(self):
        p = c("z", (), "z")
        imp = c("implies", ("p", "q"))
        q = c("q", (), "q")
        self.assertIsNotNone(infer.apply_rule("mp", [p, imp], q))

    def test_rejects_wrong_arity(self):
        self.assertIsNotNone(infer.apply_rule("mp", [c("p", (), "p")],
                                              c("q", (), "q")))


class TestChain(unittest.TestCase):
    def test_accepts(self):
        ab = c("implies", ("a", "b"))
        bc = c("implies", ("b", "c"))
        ac = c("implies", ("a", "c"))
        self.assertIsNone(infer.apply_rule("chain", [ab, bc], ac))

    def test_rejects_broken_link(self):
        ab = c("implies", ("a", "b"))
        cd = c("implies", ("c", "d"))
        ac = c("implies", ("a", "d"))
        self.assertIsNotNone(infer.apply_rule("chain", [ab, cd], ac))


class TestConjunction(unittest.TestCase):
    def test_intro(self):
        self.assertIsNone(infer.apply_rule("and_intro",
                                           [c("p", (), "p"), c("q", (), "q")],
                                           Claim("and", ("p", "q"), "lemma")))

    def test_elim_left(self):
        conj = Claim("and", ("p", "q"), "lemma")
        self.assertIsNone(infer.apply_rule("and_elim_l", [conj], c("p", (), "p")))

    def test_elim_rejects_wrong_side(self):
        conj = Claim("and", ("p", "q"), "lemma")
        self.assertIsNotNone(infer.apply_rule("and_elim_l", [conj],
                                              c("q", (), "q")))


class TestContrapositive(unittest.TestCase):
    def test_accepts(self):
        ab = c("implies", ("a", "b"))
        want = Claim("implies", ("not b", "not a"), "lemma")
        self.assertIsNone(infer.apply_rule("contrapositive", [ab], want))

    def test_rejects_unnegated(self):
        ab = c("implies", ("a", "b"))
        wrong = Claim("implies", ("b", "a"), "lemma")
        self.assertIsNotNone(infer.apply_rule("contrapositive", [ab], wrong))


class TestNumeric(unittest.TestCase):
    def test_true_equality(self):
        self.assertIsNone(infer.apply_rule("numeric", [],
                                           Claim("cmp", ("2", "==", "2"), "lemma")))

    def test_float_tolerance(self):
        self.assertIsNone(infer.apply_rule("numeric", [],
                                           Claim("cmp", ("0.1 + 0.2", "==", "0.3"),
                                                 "lemma")))

    def test_false_equality(self):
        self.assertIsNotNone(infer.apply_rule("numeric", [],
                                              Claim("cmp", ("2", "==", "3"), "lemma")))

    def test_ordering(self):
        self.assertIsNone(infer.apply_rule("numeric", [],
                                           Claim("cmp", ("2", "<", "3"), "lemma")))

    def test_rejects_garbage_operand(self):
        self.assertIsNotNone(infer.apply_rule("numeric", [],
                                              Claim("cmp", ("x + 1", "==", "2"),
                                                    "lemma")))


class TestRegistry(unittest.TestCase):
    def test_all_rules_described(self):
        table = infer.describe()
        self.assertGreaterEqual(len(table), 12)
        for row in table:
            self.assertIn("name", row)
            self.assertIn("arity", row)

    def test_unknown_rule_raises(self):
        with self.assertRaises(Exception):
            infer.get("no_such_rule")

    def test_arity_matches_callable(self):
        self.assertEqual(infer.arity("mp"), 2)
        self.assertEqual(infer.arity("and_elim_l"), 1)
        self.assertEqual(infer.arity("numeric"), 0)


if __name__ == "__main__":
    unittest.main()

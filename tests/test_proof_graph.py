"""Graph topology: closure, cycles, layers, and the self-reference guard.

The self-reference tests exist because that bug actually shipped once.  A node
whose premise is itself made ``closure`` report success for an unproved claim,
which is the single worst failure mode this project can have - a proof that
looks finished and is not.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.core.errors import SchemaError
from proofmesh.proof.claim import Claim
from proofmesh.proof.graph import ProofGraph


def giv(pred, args=()):
    return Claim(pred, args, "given")


def lem(pred, args=()):
    return Claim(pred, args, "lemma")


class TestClosure(unittest.TestCase):
    def test_assumptions_close(self):
        g = ProofGraph()
        node = g.add(giv("atom", ("p",)))
        self.assertIn(node.nid, g.closure())

    def test_step_closes_when_premises_close(self):
        g = ProofGraph()
        p = g.add(giv("atom", ("p",)))
        imp = g.add(lem("implies", ("p", "q")))
        q = g.add(lem("atom", ("q",)), "mp", (p.nid, imp.nid))
        self.assertIn(q.nid, g.closure())

    def test_open_node_does_not_close(self):
        """An unproved ``hypothesis`` node is not in the closure.

        ``lemma`` would be - it is in ``ASSUMABLE`` - so the node here has to
        be a hypothesis for the test to mean anything.
        """
        from proofmesh.proof.claim import Claim as C
        g = ProofGraph()
        g.add(giv("atom", ("p",)))
        g.add(C("atom", ("q",), "hypothesis"))
        self.assertEqual(len(g.closure()), 1)

    def test_step_with_unclosed_premise_stays_out(self):
        """A step whose premise is unproved does not close.

        The open node must be ``hypothesis``; ``lemma`` is in ``ASSUMABLE`` and
        would be available for free, which would make this test assert nothing.
        """
        from proofmesh.proof.claim import Claim as C
        g = ProofGraph()
        g.add(giv("atom", ("p",)))
        open_q = g.add(C("atom", ("q",), "hypothesis"))
        imp = g.add(C("implies", ("q", "r"), "hypothesis"))
        r = g.add(C("atom", ("r",), "hypothesis"), "mp",
                  (open_q.nid, imp.nid))
        self.assertNotIn(r.nid, g.closure())


class TestCycles(unittest.TestCase):
    def test_acyclic_graph_reports_none(self):
        g = ProofGraph()
        p = g.add(giv("atom", ("p",)))
        imp = g.add(lem("implies", ("p", "q")))
        g.add(lem("atom", ("q")), "mp", (p.nid, imp.nid))
        self.assertIsNone(g.cycle())

    def test_self_premise_rejected_on_add(self):
        g = ProofGraph()
        p = g.add(giv("atom", ("p",)))
        with self.assertRaises(SchemaError):
            g.close_with(p.nid, "mp", (p.nid,))

    def test_self_premise_stripped_through_add(self):
        """``add`` drops a self reference instead of raising.

        ``close_with`` raises - that is the explicit API and a self premise
        there is a bug in the caller.  ``add`` is the merge path and gets called
        with whatever a backend produced, so it sanitises instead: the node ends
        up with no premises rather than with a cycle.
        """
        from proofmesh.proof.claim import Claim as C
        g = ProofGraph()
        p = g.add(C("atom", ("p",), "hypothesis"))
        g.add(C("atom", ("p",), "hypothesis"), "mp", (p.nid,))
        self.assertEqual(g.nodes[p.nid].premises, ())


class TestLayers(unittest.TestCase):
    def test_root_is_layer_zero(self):
        g = ProofGraph()
        p = g.add(giv("atom", ("p",)))
        self.assertEqual(g.layers()[p.nid], 0)

    def test_chain_depth(self):
        g = ProofGraph()
        a = g.add(giv("atom", ("a",)))
        b = g.add(lem("implies", ("a", "b")))
        c = g.add(lem("atom", ("b",)), "mp", (a.nid, b.nid))
        self.assertEqual(g.layers()[c.nid], 1)


class TestIdentity(unittest.TestCase):
    def test_same_claim_is_one_node(self):
        g = ProofGraph()
        a = g.add(giv("atom", ("p",)))
        b = g.add(giv("atom", ("p",)))
        self.assertEqual(a.nid, b.nid)

    def test_placeholder_claims_do_not_collide(self):
        """Two probes for different labels must be different nodes."""
        g = ProofGraph()
        a = g.add(Claim("_probe", (), "hypothesis", "q"))
        b = g.add(Claim("_probe", (), "hypothesis", "r"))
        self.assertNotEqual(a.nid, b.nid)


if __name__ == "__main__":
    unittest.main()

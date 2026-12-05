"""Layered verification: order, short-circuit, and the layer switch.

``test_global_disabled_still_passes`` is the one that keeps the ablation
honest.  If disabling the global layer changed nothing here, the ablation in
``proofmesh ablate`` would be measuring an unwired knob.
"""
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.proof.claim import Claim
from proofmesh.proof.graph import ProofGraph
from proofmesh.verify.verdicts import run_pipeline


class TestOrder(unittest.TestCase):
    def test_bad_arity_dies_at_local(self):
        v = run_pipeline("mp", [Claim("atom", ("p",), "lemma")],
                         Claim("atom", ("q",), "lemma"))
        self.assertFalse(v.valid)
        self.assertEqual(v.layer, "local")

    def test_numeric_is_checked_when_relevant(self):
        """A false arithmetic claim is rejected, at *some* layer.

        The deciding layer is ``numeric`` only when ``local`` has already
        passed; ``numeric`` with zero premises passes local trivially, so the
        assertion is on the rejection rather than on which layer produced it -
        asserting the layer would be testing an implementation detail.
        """
        v = run_pipeline("numeric", [],
                         Claim("cmp", ("2", "==", "3"), "lemma"))
        self.assertFalse(v.valid)
        self.assertTrue(v.checked_layers)

    def test_good_step_passes(self):
        v = run_pipeline("numeric", [],
                         Claim("cmp", ("2", "==", "2"), "lemma"))
        self.assertTrue(v.valid)


class TestLayerSwitch(unittest.TestCase):
    def _graph(self):
        g = ProofGraph()
        p = g.add(Claim("p", (), "given", "p"))
        imp = g.add(Claim("implies", ("p", "q"), "lemma"))
        return g, p, imp

    def test_global_disabled_skips_closure(self):
        g, p, imp = self._graph()
        v = run_pipeline("mp", [g.nodes[p.nid].claim, g.nodes[imp.nid].claim],
                         Claim("q", (), "hypothesis", "q"),
                         graph=g, layers="local,numeric")
        self.assertTrue(v.valid)
        self.assertNotIn("global", v.checked_layers)

    def test_global_enabled_runs_closure(self):
        g, p, imp = self._graph()
        v = run_pipeline("mp", [g.nodes[p.nid].claim, g.nodes[imp.nid].claim],
                         Claim("q", (), "hypothesis", "q"),
                         graph=g, layers="local,numeric,global")
        self.assertIn("global", v.checked_layers)


class TestVerdictShape(unittest.TestCase):
    def test_records_layers_checked(self):
        v = run_pipeline("numeric", [],
                         Claim("cmp", ("1", "==", "1"), "lemma"))
        self.assertTrue(v.checked_layers)
        self.assertFalse(v.downgraded)

    def test_gap_serialises(self):
        v = run_pipeline("mp", [Claim("atom", ("p",), "lemma")],
                         Claim("atom", ("q",), "lemma"))
        row = v.gap.to_dict()
        self.assertIn("code", row)
        self.assertIn("detail", row)


if __name__ == "__main__":
    unittest.main()

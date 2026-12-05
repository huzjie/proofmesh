"""Run state, and the attempt bookkeeping that keeps a loop from looping.

Three counters, each guarding a different runaway:

``attempts``     per (subgoal label) - stops hammering one node
``gap_attempts`` per (node, gap code) - stops re-repairing one gap
``round``        global tick, the ceiling of last resort

Keeping them separate matters: a subgoal can be attempted six times and still
be worth one more try if each failure had a *different* gap code.  Collapsing
them into one counter is the most common way a research agent gets stuck.
"""
from ..core.ledger import Ledger
from ..proof.graph import ProofGraph


class RunState(object):
    def __init__(self, problem, graph=None, ledger=None):
        self.problem = problem
        self.graph = graph or ProofGraph(problem.pid)
        self.ledger = ledger or Ledger()
        self.attempts = {}
        self.gap_attempts = {}
        self.unreached = {}
        self.refuted = {}
        self.verdicts = []
        self.repairs = 0
        self.hallucinations = 0
        self.abstentions = 0
        self.refutations = 0
        self.scales = 0
        self.scaled = False
        self.round = 0
        self.stop_reason = None
        self.accepted = False
        self.best_gap_count = 10 ** 9

    # -- counts ---------------------------------------------------------
    def bump_attempt(self, label):
        self.attempts[label] = self.attempts.get(label, 0) + 1
        return self.attempts[label]

    def bump_gap(self, nid, code):
        key = "%s:%s" % (nid, code)
        self.gap_attempts[key] = self.gap_attempts.get(key, 0) + 1
        return self.gap_attempts[key]

    def gap_tries(self, nid, code):
        return self.gap_attempts.get("%s:%s" % (nid, code), 0)

    def tried_all(self, ceiling=6):
        """Every *actionable* open subgoal has burned its attempts.

        Actionable means: still open **and** not already assumed.  A given/axiom
        node is open in the topological sense (it has no rule) but there is
        nothing to do about it - it is free.  Counting those here would make
        ``tried_all`` return False forever, and counting them in the frontier
        would burn a full attempt budget trying to prove things that are
        already given.
        """
        opens = self.pending_nodes()
        if not opens:
            return False
        return all(self.attempts.get(n.claim.label, 0) >= ceiling for n in opens)

    def pending_nodes(self):
        """Open nodes that a prover could actually make progress on."""
        return [n for n in self.graph.open_nodes()
                if not n.claim.is_asumption_kind]

    # -- observation ----------------------------------------------------
    def note_verdict(self, verdict):
        self.verdicts.append(verdict)
        return verdict

    def note_gap_count(self, n):
        """Track the low-water mark of remaining gaps (best effort)."""
        if n < self.best_gap_count:
            self.best_gap_count = n

    # -- summary --------------------------------------------------------
    def summary(self):
        return {
            "pid": self.problem.pid,
            "accepted": self.accepted,
            "stop_reason": self.stop_reason,
            "rounds": self.round,
            "nodes": len(self.graph),
            "open": len(self.graph.open_nodes()),
            "repairs": self.repairs,
            "hallucinations": self.hallucinations,
            "abstentions": self.abstentions,
            "refutations": self.refutations,
            "scales": self.scales,
            "best_gap_count": (None if self.best_gap_count == 10 ** 9
                               else self.best_gap_count),
            "verdicts": len(self.verdicts),
        }

    def __repr__(self):
        return "<RunState %s round=%d nodes=%d>" % (
            self.problem.pid, self.round, len(self.graph))

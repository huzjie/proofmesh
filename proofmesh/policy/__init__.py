"""Control-plane policies: frontier, branching, refutation, repair, abstain.

Each policy is a small pure function over a ``Context`` (the graph, the
budget, the ledger, the open nodes) returning a decision.  Keeping them pure
is what makes ``bench --ablate`` possible: the same loop is re-run with one
policy swapped and every other input held fixed.
"""
from .frontier import FrontierPolicy, select  # noqa: F401

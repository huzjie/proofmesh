"""Verification pipeline: cheap gates first, expensive checks last.

The order is a cost decision, not a correctness one - every layer below the
first can reject a step, and the first layer that rejects it stops the chain.
Putting the cheap layer first is what keeps a loop affordable:

``local``   O(premises)  - structural preconditions only, no closure walk
``numeric`` O(1)         - re-evaluate arithmetic at a stated tolerance
``global``  O(graph)     - full closure, cycles, target reachability
``budget``  O(1)         - refuse verdicts that would exceed the audit quota

``verdicts`` folds them into one ``Verdict`` so the caller never has to know
which layer spoke.
"""
from .local import local_check  # noqa: F401
from .numeric import numeric_check  # noqa: F401
from .global_closure import global_check  # noqa: F401
from .budget import budget_gate  # noqa: F401
from .verdicts import Verdict, run_pipeline  # noqa: F401

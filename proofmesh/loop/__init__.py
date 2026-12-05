"""The control plane: one problem, one collective, one ledger.

Read ``runner.py`` first - it is the whole architecture in 200 lines.  The
supporting modules each own one decision:

``state``      the mutable run record (graph, attempts, verdicts, reasons)
``trajectory`` the recorded path, so a run can be replayed or diffed
``honesty``    the two-rate ledger (hallucination vs honest abstention)
``recovery``   what to do when a branch is dead
``stop``       the termination predicate, in one place
"""
from .runner import Runner, run_problem, run_set  # noqa: F401

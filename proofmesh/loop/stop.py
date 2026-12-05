"""The single termination predicate.

Every reason a run can end lives here, and every one of them produces a
*reason string* that lands in the ledger.  The alternative - scattered
``if`` statements returning early - is why so many agent runs cannot answer
"why did you stop".

Reasons:

``accepted``      the target is closed and every step checks
``budget:steps``  ran out of agent calls
``budget:usd``    ran out of money
``budget:wall``   ran out of clock
``max_rounds``    hit ``run.max_steps / 4`` iterations
``stale``         every open subgoal exhausted its attempts
``sealed``        no rule applies to anything available
``refuted``       the target was refuted and no repair survived
``empty``         the graph has no open node to work on
"""
from ..core.errors import BudgetExceeded

ACCEPTED = "accepted"
MAX_ROUNDS = "max_rounds"
STALE = "stale"
SEALED = "sealed"
REFUTED = "refuted"
EMPTY = "empty"


TERMINAL = (ACCEPTED, MAX_ROUNDS, STALE, SEALED, REFUTED, EMPTY)


def check(state, budget, cfg, sealed=False, refuted=False):
    """Return a reason string to stop, or ``None`` to continue."""
    if state.accepted:
        return ACCEPTED
    verdict = budget.verdict()
    if verdict != "ok":
        return "budget:" + verdict
    max_rounds = max(4, int(cfg.get("run.max_steps", 240)) // 4)
    if state.round >= max_rounds:
        return MAX_ROUNDS
    if not state.pending_nodes():
        # Nothing actionable is left: every remaining open node is an
        # assumption, which is free.  If the target is not accepted by now it
        # never will be, so stopping is the honest answer rather than spinning.
        return EMPTY
    if state.tried_all(ceiling=max(3, int(cfg.get("policy.max_attempts", 12)))):
        return STALE
    if sealed:
        return SEALED
    if refuted:
        return REFUTED
    return None


def is_honest(reason):
    """Honest means "stopped on evidence", not "stopped on budget"."""
    return reason in (STALE, SEALED, REFUTED, EMPTY)


def raise_for(reason):
    if reason in TERMINAL:
        raise BudgetExceeded("run ended: %s" % reason)

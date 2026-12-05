# 5. Refund the attempt budget when a goal is unreachable

**Status:** accepted

## Context

Each goal has a per-label attempt budget (`policy.max_attempts`).  On a multi-hop
chain, the outer goals are attempted, found unreachable (their premises are not
derived yet), and retried.  With a budget of 8 they exhaust it before the chain
finishes, and the run reports `stale` on a problem it was two rounds from
solving.

## Decision

When the prover reports "no rule composes the available nodes into this goal",
refund the attempt - but only for a bounded number of times (`unreachable_grace`).

## Consequences

**Good.** A four-hop chain finishes inside a per-goal budget that was sized for
one hop.  `imp-5` went from `stale` to `accepted` on this change alone.

**Good.** The refund is conditional on the *reason*, not on the goal, so a goal
that keeps failing for a real reason still pays.

**Bad, without the cap.** The first version refunded unconditionally and turned
the loop into an infinite one.  The cap exists because that happened.

**Related.** Opening a *new* subgoal also refunds the attempt, for the same
reason: it is progress, not a failure.  Re-opening an existing subgoal does not,
for the same reason the cap exists.

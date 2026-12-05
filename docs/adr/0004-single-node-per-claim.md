# 4. One node per claim

**Status:** accepted

## Context

Two agents can independently reach the same intermediate claim.  Options: allow
duplicate nodes and reconcile later, or key the graph by claim identity.

## Decision

Key the graph by claim identity.  A second arrival at an existing claim *upgrades*
an open node with a justification rather than creating a sibling.

## Consequences

**Good.** The closure computation is a simple fixed point over a set of node
ids, with no reconciliation step.  "Is this claim proved" is one dictionary
lookup.

**Good.** The frontier cannot waste rounds on a goal that another branch already
closed - it is the same node.

**Bad, and this actually bit.** Identity by `(pred, args)` makes *placeholder*
claims collide.  A backend that searches by rendering builds a scratch claim
carrying the target label with a stub predicate; two such claims for different
labels have the same `(pred, args)` and the graph resolves both to whichever
arrived first.  Closing `r` silently rewrote `q`.

The fix is the `is_placeholder` property: a claim whose predicate starts with `_`
includes its label in its identity, and a placeholder is never adopted over a
real claim once the step is verified.  The incident is recorded here because the
symptom - "the target stays open forever" - does not point anywhere near the
cause.

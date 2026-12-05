# 6. Two rates, never one score

**Status:** accepted

## Context

A benchmark needs a headline number.  The conventional choice is solve rate.

## Decision

Report solve rate, cost per solved, hallucination rate and honest abstain rate -
and refuse to compute the honesty pair when only one is available.

## Consequences

**Good.** The "assert everything" strategy is visibly penalised, and so is the
"assert nothing" strategy.  Both are cheap to implement and both look good on a
single metric.

**Good.** The `abstain` bundle becomes the most interesting row in the report
rather than an embarrassment: 0 claims, 192 failures, all admitted.

**Bad.** Four numbers do not fit on a slide.  This is accepted; a number that
survives being put on a slide but misleads is not worth having.

**The line.** `grade()` returns four labels, not a weighted score.  A score would
let a system trade hallucination against honesty, and that trade is precisely the
one a safety-conscious reader would want to forbid.

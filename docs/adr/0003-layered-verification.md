# 3. Layered verification, cheap first

**Status:** accepted

## Context

Every proposed step has to be checked.  The checks available have wildly
different costs: rule application is O(premises), arithmetic evaluation is O(1)
on a short expression, and full graph closure is O(V+E).

## Decision

Run them in order - local, numeric, global - and stop at the first rejection.

## Consequences

**Good.** Most bad steps die at the local layer for the price of one function
call.  The expensive closure walk runs only on steps that already look right,
which is a small fraction.

**Good.** The verdict records which layers ran (`checked_layers`), so the report
can say *where* verification is doing its work rather than only that it did.

**Bad.** The ordering creates a subtle failure mode: a step can be "valid"
having only passed the cheap layers.  That is why acceptance is gated separately
on a full global pass - the layer switch can skip the walk for a step, but never
for the final verdict.

**Ablation note.** `no_verify_global` disables the walk in both places. Disabling
it only in the pipeline would have produced a flat ablation row that looked like
evidence the layer does nothing.

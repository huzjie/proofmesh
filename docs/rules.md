# The rule set

Fifteen rules.  Each one is a function from premises plus a conclusion to either
`None` (it checks) or a `Gap`.  Nothing else - no side effects, no state, no
access to the graph.

A `Gap` is a small object with a `code`, a human-readable `detail`, and
optionally a `premise_index` naming which premise was at fault.  The code set is
closed on purpose: the repairer dispatches on it, so adding a code without
teaching the repairer about it produces a code nobody handles.

## Rules

| rule | arity | shape |
|---|---|---|
| `mp` | 2 | `A, A->B |- B` |
| `mt` | 2 | `not B, A->B |- not A` |
| `chain` | 2 | `A->B, B->C |- A->C` |
| `contrapositive` | 1 | `A->B |- not B->not A` |
| `and_intro` | 2 | `A, B |- A and B` |
| `and_elim_l` | 1 | `A and B |- A` |
| `and_elim_r` | 1 | `A and B |- B` |
| `or_intro_l` | 1 | `A |- A or B` |
| `or_intro_r` | 1 | `B |- A or B` |
| `case_split` | 3 | `A or B, A->C, B->C |- C` |
| `rewrite` | 2 | `A, A=B |- B` |
| `generalise` | 1 | `P(x) |- forall(P)` |
| `instantiate` | 1 | `forall(P) |- P(t)` |
| `numeric` | 0 | `a OP b` if the comparison holds |
| `axiom_use` / `lemma_use` | 0 | citation |

List them at runtime with `python -m proofmesh rules`.

## Gap codes

| code | meaning | who usually handles it |
|---|---|---|
| `arity` | wrong number of premises for the rule | repairer: re-pick the rule |
| `shape` | a premise is not the kind of claim the rule needs | repairer: re-pick the premise |
| `mismatch` | well-formed but the conclusion does not follow | repairer: try a different conclusion |
| `numeric` | arithmetic does not hold within tolerance | repairer: check the operands |
| `cycle` | the step would create a loop | policy: abandon the branch |
| `unknown_rule` | rule name is not registered | repairer: re-pick the rule |

## Comparing structure, not strings

Rules compare `(pred, args)`.  They fall back to the rendered label only where
the engine historically did - and that fallback is a documented wart, not a
feature.  The reason it matters: `Claim("implies", ("a","b"))` renders as
`implies(a,b)` while a textbook author writes `a -> b`.  A rule that compares
labels alone rejects half its valid inputs and the failure looks like a search
bug.

## Tolerance

`numeric` uses `verify.numeric_tolerance`, default `1e-9`.  It is deliberately
loose enough that `0.1 + 0.2 == 0.3` passes and tight enough that a 2% error
fails.  If you tighten it below `1e-15` you will start rejecting true
statements because of float representation, which is a memorable afternoon.

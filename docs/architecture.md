# Architecture

Six packages, one dependency direction.  Nothing in `core` imports anything else;
nothing in `proof` imports from `loop`; the CLI and the HTTP server are the only
places that know about all of it.

```
core     units, errors, rng, config, jsonio, miniyaml, ledger, budget
  |
proof    claim, infer (rules), graph, check
  |
verify   local -> numeric -> global
  |
policy   frontier, branch, refute, repair, abstain, context
  |
loop     state, runner, honesty, recovery, stop, trajectory
  |
agents   backend contract, deterministic mock, prompts, skills, traces
  |
eval / report / store / cli / serve
```

The arrow means "may import".  The direction is enforced by convention rather
than by a lint rule, and it has held because every layer has an obvious single
responsibility.

## The loop, in one paragraph

Seed a graph from the problem's assumptions.  Repeatedly: pick an open subgoal
using the frontier policy, ask the backend for one step, verify that step with
the layered pipeline, and either commit it or record a hallucination and attempt
a repair.  Occasionally try to refute the target, occasionally try to generalise
a proved case, and stop when the stop predicate returns a reason string.  The
target is accepted only when it has a justification *and* a full global check
finds no gap.

## Why the pieces are separate

**`proof` does not know about agents.**  The rule engine takes claims in and
returns a `Gap` or `None`.  That is why the same fifteen rules serve the mock,
a hypothetical language model, and the test suite without knowing any of them
exist.

**`verify` is layered because verification cost is not uniform.**  Checking that
`mp`'s antecedent matches its premise is O(1).  Checking that the whole graph
has no cycle and every node is reachable is O(V+E).  Most bad steps die at the
cheap layer, so the expensive one runs rarely.  The layering is not an
optimisation detail - it is why the loop can afford to verify every step.

**`policy` returns decisions, never mutations.**  A policy gets a read-only
`Context` and returns a node or a number.  When a policy could mutate the graph,
you could no longer answer "why did this run do that" from the ledger alone.

**`loop` is synchronous on purpose.**  Parallel proof search is a real technique
and this project does not use it.  Reproducibility from a seed is the feature;
concurrency would trade it for throughput the project does not need.

## Data flow for one step

```
policy.choose(ctx)               -> node n
backend.propose("prover", ...)   -> Proposal(claim, rule, premises, conf)
verify.run_pipeline(...)         -> Verdict(valid, layer, gap?)
  valid:    graph.close_with(n, rule, premises)
            check_target()       -> accepted?
  invalid:  ledger.record("verify", ok=False)
            repair_policy.next_gap() -> repaired or abstained
```

Every arrow in that diagram writes to the ledger, which is why the trajectory is
complete: there is no path through the loop that does not leave a record.

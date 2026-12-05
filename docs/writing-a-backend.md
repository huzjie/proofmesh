# Writing a backend

A backend is anything with a `propose` method.  That is the whole contract.

```python
class Backend(object):
    name = "base"
    def propose(self, role, problem, state, rng):
        ...
```

`role` is one of `prover`, `verifier`, `refuter`, `repairer`, `scaler`.  A
backend that only implements one role should return an abstention for the
others - not raise, because the loop does not treat an exception as an
abstention and the run will die.

`state` is a dict, and its keys depend on the role.  The prover receives:

| key | meaning |
|---|---|
| `target` | the label being proved |
| `available` | node ids that are already closed |
| `claims` | `{node_id: Claim}` for everything in the graph |
| `problem` | the `Problem` object |
| `layer` | topological depth of the target node |
| `try_index` | how many times this goal has been attempted |

`rng` is a deterministic `Rng` seeded from `(pid, role, target, try_index)`.  Use
it instead of `random` if you want your runs to reproduce.

## Two ways to return a step

A `Proposal` object:

```python
return Proposal(conclusion, rule_name, premises, confidence, note, role)
```

or a plain dict with the same fields.  `as_proposal` normalises either.  A dict
is easier to build when the values come from JSON, which is the usual case.

## Declining

```python
return {"abstain": True, "reason": "why"}
```

Abstaining is free and correct.  It is what a well-behaved backend does most of
the time, and the honest-abstain rate depends on it.

## The one performance rule

Return quickly and cheaply on the goals you cannot help with.  The loop will
hand you the same goal many times; a backend that spends three seconds deciding
it has nothing to say will make a thirty-problem benchmark take hours.

The deterministic mock in `proofmesh/agents/mock.py` is a working reference for
all five roles and about 500 lines.  Read it before writing your own.

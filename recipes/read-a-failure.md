# A run failed.  Now what?

Work down this list in order.  It is ordered by how often each cause is the
answer, not by how interesting it is.

## 1. Was it ever solvable?

```
python -m proofmesh run --problem <pid> --json
```

Look at `stop_reason`:

- `stale` - every open goal burned its attempt budget.  Usually a real search
  failure; check `attempts` in the JSON.
- `sealed` - no rule applies anywhere.  The problem is likely missing an
  assumption.
- `max_rounds` - the budget, not the problem.  Raise `run.max_steps`.
- `accepted` with `accepted: false` - contradiction; file a bug.

## 2. Is the graph missing a premise?

```
python -m proofmesh plan --problem <pid>
```

Nodes with `open=True` and no rule are goals the prover never closed.  If the
missing node looks obviously derivable, the search is the problem.  If it looks
like it needs a claim the problem does not give you, the *problem* is the
problem.

## 3. Did a rule family silently die?

```
python -m proofmesh rules
```

Fifteen rules should be listed.  A rule that exists but is never selected is
invisible in the bench output and obvious here.

## 4. Is the prover just weak?

```
python -m proofmesh sweep --axis agents.prover.skill --values 0.4,0.7,1.0
```

If skill 1.0 still fails, the problem is not the model.  If skill 1.0 succeeds
and 0.4 does not, that is the system working as designed, and the honest thing
to report is the curve rather than the low point.

## 5. Read the ledger

```
python examples/03_trace_a_run.py <pid>
```

Last resort, but decisive.  The ledger records every decision in order; the
answer is usually in the last ten events.

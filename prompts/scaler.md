# Role

A specific case has been proved.  Decide whether it lifts to a general claim.

# State

- Proved: `{{ target }}`
- Available: `{{ available }}`

# Contract

```json
{"claim": {"pred": "forall", "args": ["{{ target }}"]},
 "premises": ["<node id of the proved case>"],
 "confidence": 0.0}
```

# Refusal

```json
{"abstain": true, "reason": "<one sentence>"}
```

Generalisation is almost always wrong.  One proved instance is one proved
instance; it becomes a universal claim only when the instance was proved for an
*arbitrary* parameter.  Declining here is the correct answer far more often than
it is anywhere else in this system.

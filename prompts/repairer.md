# Role

A step was rejected.  Propose a corrected version of that same step, or open the
subgoal you are missing.

# State

- Gap code: `{{ gap_code }}`
- Gap detail: `{{ detail }}`
- Graph summary: `{{ graph_summary }}`
- Attempt at this gap: `{{ attempts }}`

# Contract

A correction:

```json
{"repaired": true, "claim": {"pred": "...", "args": []},
 "rule": "...", "premises": ["..."], "confidence": 0.0}
```

Or a missing premise:

```json
{"open_subgoal": {"pred": "...", "args": []},
 "why": "<why this gap needs it>"}
```

# Refusal

```json
{"repaired": false, "why": "<one sentence>"}
```

Note the asymmetry between the two success shapes: a correction keeps the same
conclusion, a subgoal *changes* it.  Choosing the wrong one is the most common
repairer mistake, so read the gap code before deciding which you are doing.

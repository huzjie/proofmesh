# Adding a problem

1. Decide which bundle it belongs to.  `core` is for short, solvable
   derivations; `math` for arithmetic; `abstain` for statements that look
   provable and are not.

2. Write it as a `Problem`.  Assumptions first, target last, and give the target
   the kind `target`:

```python
Problem(
    pid="my-1",
    title="one line a human can check",
    field="logic",
    assumptions=[
        Claim("p", (), "given", "p"),
        Claim("implies", ("p", "q"), "lemma"),
    ],
    target=Claim("q", (), "target", "q"),
    difficulty=0.2,
)
```

3. **Check that the target is not also an assumption.**  The validator will
   reject it, but it is worth saying out loud: a problem where the answer is
   given measures nothing.

4. Add it to the relevant bundle module, then run:

```
python -m proofmesh bench --bundle core
python -m unittest tests.test_problems
```

5. If pass@1 drops, do not lower the difficulty - investigate.  A new problem
   that the engine cannot solve is the most valuable thing you can add, provided
   you write down why.

## Difficulty, honestly

`difficulty` is not a measure of how hard the problem *is*; it is a knob that
discounts the prover's route-finding probability.  Setting it high to make a
problem "look hard" makes it unsolvable for reasons that have nothing to do with
the engine.  Set it to your honest estimate, and let the measured pass rate tell
you whether you were right.

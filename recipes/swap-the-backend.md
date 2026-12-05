# Swapping the deterministic mock for a real model

The backend contract is one method.

```python
class MyBackend(Backend):
    name = "my-model"

    def propose(self, role, problem, state, rng):
        ...
```

## The four steps

1. **Render a prompt.**  Use `proofmesh.agents.prompts.prover(problem, target,
   available, layer, attempt)`.  The four-section structure is load-bearing; do
   not reorder it.

2. **Call the model.**  Any client.  Keep the timeout short and treat a timeout
   as an abstention, not as a retry - a retry storm during a benchmark is how a
   $30 budget becomes a $300 one.

3. **Parse strictly.**  `json.loads` then validate the shape.  On anything
   unexpected, return `{"abstain": True, "reason": ...}`.  A parser that guesses
   turns your benchmark into a measure of the parser.

4. **Report honest confidence.**  The calibration curve is generated from these
   numbers.  A constant `0.95` produces a curve that is flat and wrong, and the
   report will say so.

## Two things to expect

**Your hallucination rate will be higher than you want.**  The deterministic
mock is calibrated to a mid-tier model; a strong model beats it on soundness and
a small one loses badly.  The number is the point.

**Latency will dominate.**  `run.max_wall_s` exists for this.  Set it before you
start, not after the first runaway.

## Verifying the swap

```
python -m proofmesh sweep --axis agents.prover.skill --bundle core
```

If your knob does not move the curve, the knob is not wired up.  That is worth
checking before running an experiment you intend to publish.

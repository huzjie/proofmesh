# 2. A deterministic mock backend, not a recorded corpus

**Status:** accepted

## Context

Benchmarking a multi-agent loop needs a model.  Options: call a real model
(expensive, slow, non-reproducible), replay recorded outputs (cheap and
reproducible, but frozen - it cannot answer a new question), or implement a
model substitute.

## Decision

A deterministic backend driven by a single `skill` scalar, with four *named*
error-injection modes.

## Consequences

**Good.** Runs are reproducible from a seed.  `sweep` can produce a real
capability curve because the knob is continuous.  Ablations are meaningful
because the "model" is identical across them.

**Good, unexpectedly.** Named error modes made the repairer's job measurable.
"Does the repairer fix `wrong_premise` faster than `bad_conclusion`" is a
question with an answer, which it would not be with random noise.

**Bad.** The mock is not a model.  Its skill curve is a *modelling assumption*,
not a measurement of any real system.  Any claim of the form "GPT-class models
would score X here" is unsupported by this repository, and the README says so.

**The trap we avoided.** The obvious implementation makes "wrong" mean "random
noise", which makes every policy look equally bad and the whole benchmark
worthless.  Real model errors are systematic - near-misses, wrong arity,
plausible-but-false - and the four named modes are those.

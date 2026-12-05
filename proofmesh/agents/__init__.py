"""Agent slots over a swappable backend.

The architecture is deliberately narrow: a backend implements exactly one
method, ``propose(role, problem, state, rng) -> dict``.  Everything else -
branching, refutation, repair, abstention - is control flow in ``loop``, not
a property of the model.  That separation is the whole point: the released
pattern puts a *collective* around a model, and a collective is only worth
building if the model can be swapped out without touching the orchestration.

Shipped backends:

* ``mock.SkillBackend`` - deterministic, parameterised by one ``skill`` knob
  in ``[0, 1]``.  Wrongness is a *specific* kind of wrongness (the wrong
  premise, a broken arity, a plausible-but-false arithmetic claim) so the
  repairer has something realistic to find.
* ``traces.TraceBackend`` - replays a recorded trajectory file.  Use this to
  drive the runtime from real published chains of thought: convert a JSONL of
  ``(problem, steps)`` and the rest of the pipeline is unchanged.
"""
from .backend import Backend, Proposal  # noqa: F401

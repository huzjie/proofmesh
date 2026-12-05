"""Problem sets: structure, then three bundles.

A ``Problem`` is a small object: given assumptions, a target, a difficulty in
``[0, 1]``, and an optional reference proof (the "trajectory" a released
model would publish).  The reference proof is what makes the benchmark
honest - it gives a ground truth for "did the loop actually prove it", so
success is never inferred from the prover's own claim.
"""
from .problem import Problem, ASSUMPTION, GOAL, STEP  # noqa: F401

"""Evaluation: turn a list of results into the numbers a report can quote.

The package is deliberately *frequentist and boring*.  Every number it produces
is a count divided by a count, so a reader can recompute it from the per-problem
rows without trusting this module at all.
"""
from .metrics import (aggregate, by_bundle, by_difficulty, calibration,
                      cost_per_solved, pass_at_1, solve_rate)
from .ablation import (ABLATIONS, run_ablation, summarise_ablation)
from .sweep import Sweep, run_sweep, curve

__all__ = [
    "aggregate", "by_bundle", "by_difficulty", "calibration",
    "cost_per_solved", "pass_at_1", "solve_rate",
    "ABLATIONS", "run_ablation", "summarise_ablation",
    "Sweep", "run_sweep", "curve",
]

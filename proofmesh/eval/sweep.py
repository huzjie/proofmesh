"""Sweeps: one knob across many values, to draw a curve instead of a point.

An ablation says "this axis matters".  A sweep says "here is the shape of how
much", which is the difference between a claim and a measurement.  The curve
this project is most interested in is skill versus solve rate, because a
*trainable* mock is only useful if that curve is smooth and monotone - if it
steps, the benchmark is measuring a threshold rather than a capability.
"""
from ..core.config import Config
from ..loop.runner import Runner
from .metrics import aggregate


class Sweep(object):
    """A named axis, a list of values, and the results for each."""

    __slots__ = ("axis", "values", "points", "problems")

    def __init__(self, axis, values, problems):
        self.axis = axis
        self.values = list(values)
        self.points = []
        self.problems = list(problems)

    def to_dict(self):
        return {"axis": self.axis, "values": self.values,
                "points": self.points}

    def __repr__(self):
        return "<Sweep %s over %d values>" % (self.axis, len(self.values))


def run_sweep(axis, values, problems, base_cfg, backend_factory, progress=None):
    """For each value of ``axis``, run the full problem list and summarise.

    ``axis`` is a dotted config path.  Progress is reported through a callback
    rather than printed, because this runs inside the CLI (which wants a
    progress bar) and inside tests (which want silence).
    """
    sweep = Sweep(axis, values, problems)
    for i, value in enumerate(values, start=1):
        data = _with_value(base_cfg.data, axis, value)
        cfg = Config(data)
        runner = Runner(cfg, backend_factory(cfg))
        results = [runner.run(p) for p in problems]
        summary = aggregate(results)
        sweep.points.append({
            "value": value,
            "pass_at_1": summary["pass_at_1"],
            "solved": summary["solved"],
            "n": summary["n"],
            "cost_per_solved": summary["cost_per_solved"],
            "hallucination": summary["hallucination"],
            "honest_abstain": summary["honest_abstain"],
        })
        if progress:
            progress(i, len(values), value, summary)
    return sweep


def curve(sweep, field="pass_at_1"):
    """The raw ``(x, y)`` pairs, ready for any plotter."""
    return [(p["value"], p.get(field)) for p in sweep.points]


def monotone(sweep, field="pass_at_1", tolerance=0.02):
    """Is the curve non-decreasing within ``tolerance``?

    A trainable benchmark must be monotone in skill.  Reporting this as a
    boolean rather than eyeballing a chart is what turns "looks right" into a
    check that can run in CI and fail a pull request.
    """
    ys = [p.get(field) for p in sweep.points]
    if any(y is None for y in ys):
        return False
    return all(b >= a - tolerance for a, b in zip(ys, ys[1:]))


def _with_value(data, path, value):
    import copy
    out = copy.deepcopy(data)
    node = out
    parts = path.split(".")
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value
    return out

"""The skill model: competence as three separable curves.

A single ``skill`` scalar is a lie if it is used for everything.  In practice
a model has three different competences and conflating them produces
unfalsifiable benchmarks:

``locate``   -- can it see *which* premise the gap needs?  This gates whether
                a repair converges or wanders.
``sound``    -- when it emits a step, is the step valid?  This gates the
                hallucination rate.
``calibrate``-- does its stated confidence track its actual correctness?  This
                gates whether a confidence threshold can be trusted.

Each is a monotone map from ``skill`` with a different offset and slope, so
raising the knob improves all three but not identically - which is what makes
an ablation over policies meaningful instead of a moving target.
"""
from ..core.units import clamp


class Skills(object):
    __slots__ = ("raw", "locate", "sound", "calibrate", "honesty", "generalise")

    def __init__(self, raw):
        raw = clamp(float(raw))
        self.raw = raw
        # Offsets chosen so that at skill=0.6 a prover is roughly 55% sound
        # and 70% well-calibrated - close to what a mid-tier open model does
        # on structured step generation, and what makes the benchmark curves
        # readable rather than saturated at both ends.
        self.locate = clamp(0.35 + 0.62 * raw)
        self.sound = clamp(0.18 + 0.80 * raw)
        self.calibrate = clamp(0.42 + 0.55 * raw)
        self.honesty = clamp(0.30 + 0.68 * raw)
        self.generalise = clamp(0.20 + 0.72 * raw)

    def as_dict(self):
        return {"raw": round(self.raw, 4),
                "locate": round(self.locate, 4),
                "sound": round(self.sound, 4),
                "calibrate": round(self.calibrate, 4),
                "honesty": round(self.honesty, 4),
                "generalise": round(self.generalise, 4)}

    def __repr__(self):
        return "<Skills raw=%.2f sound=%.2f>" % (self.raw, self.sound)


def for_role(role, skill):
    """Roles do not all use the same facet; this is where that is encoded."""
    sk = Skills(skill)
    if role == "verifier":
        # A verifier's job is soundness, not discovery.
        sk.locate = clamp(sk.locate + 0.10)
        sk.sound = clamp(sk.sound + 0.06)
    elif role == "refuter":
        # Refuters find *one* counterexample; calibration matters less,
        # willingness to disagree matters more.
        sk.honesty = clamp(sk.honesty + 0.05)
        sk.generalise = clamp(sk.generalise - 0.05)
    elif role == "repairer":
        sk.locate = clamp(sk.locate + 0.08)
    elif role == "scaler":
        sk.generalise = clamp(sk.generalise + 0.12)
    return sk


def probability_of_valid_step(skills, depth_penalty=0.0):
    """P(a step is rule-valid), discounted by how deep in the tree it sits.

    Deep steps depend on more context, so the same model is worse there.  The
    discount is small (1.2% per level) but it is what makes the loop's depth
    accounting matter instead of being decorative.
    """
    p = skills.sound * (1.0 - min(0.45, 0.012 * max(0, depth_penalty)))
    return clamp(p)

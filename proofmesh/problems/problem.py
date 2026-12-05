"""The problem object and its validator.

Fields, and why each one exists:

``pid``        stable id; appears in every log line and in the report table.
``assumptions`` what the problem hands you (each becomes a ``lemma`` node
               holding an explicit shape - implication, equality, forall).
``target``     the single claim that must end up in the closure.
``difficulty`` ``[0, 1]``, used by the prover mock to decide whether an
               attempt lands and by the frontier policy to weight depth.
``proof``      optional reference skeleton: a list of ``(claim, rule,
               premises)`` steps.  The scaler agent uses it to know what a
               generalised statement looks like; the benchmark uses it to
               decide the ground truth.
``depth_hint`` how deep the reference proof is; the loop's default budget is
               derived from it so a shallow problem is not given a deep
               problem's step allowance.
"""
from ..core.errors import SchemaError
from ..proof.claim import Claim

ASSUMPTION = "assumption"
GOAL = "goal"
STEP = "step"


class Problem(object):
    __slots__ = ("pid", "title", "field", "assumptions", "target",
                 "difficulty", "proof", "depth_hint", "tags")

    def __init__(self, pid, target, assumptions=(), difficulty=0.5,
                 title="", field="general", proof=(), depth_hint=None, tags=()):
        if not pid:
            raise SchemaError("problem needs a pid")
        self.pid = str(pid)
        self.title = title or self.pid
        self.field = field
        self.assumptions = tuple(assumptions)
        self.target = target
        self.difficulty = float(difficulty)
        if not (0.0 <= self.difficulty <= 1.0):
            raise SchemaError("difficulty must be in [0, 1] for %s" % pid)
        self.proof = tuple(proof)
        self.depth_hint = int(depth_hint if depth_hint is not None
                              else max(2, len(self.proof)))
        self.tags = tuple(tags)
        self._validate()

    def _validate(self):
        labels = set()
        for a in self.assumptions:
            if not isinstance(a, Claim):
                raise SchemaError("%s: assumption must be a Claim" % self.pid)
            if a.label in labels:
                raise SchemaError("%s: duplicate assumption %s" % (self.pid, a.label))
            labels.add(a.label)
        if self.target.label in labels:
            raise SchemaError("%s: target is also an assumption" % self.pid)
        if not self.assumptions:
            # A zero-assumption problem is legal (pure arithmetic) but rare;
            # require an explicit tag so it is a choice, not an accident.
            if "no-assumptions" not in self.tags:
                raise SchemaError("%s: no assumptions - tag it no-assumptions"
                                  % self.pid)

    @property
    def n_assumptions(self):
        return len(self.assumptions)

    def assumption_labels(self):
        return [a.label for a in self.assumptions]

    def to_dict(self):
        return {
            "pid": self.pid, "title": self.title, "field": self.field,
            "assumptions": [a.to_dict() for a in self.assumptions],
            "target": self.target.to_dict(),
            "difficulty": self.difficulty,
            "depth_hint": self.depth_hint,
            "tags": list(self.tags),
            "proof": [{"claim": c.to_dict(), "rule": r, "premises": list(p)}
                      for c, r, p in self.proof],
        }

    @classmethod
    def from_dict(cls, row):
        return cls(
            row["pid"], Claim.from_dict(row["target"]),
            [Claim.from_dict(a) for a in row.get("assumptions") or []],
            row.get("difficulty", 0.5), row.get("title", ""),
            row.get("field", "general"), (), row.get("depth_hint"),
            row.get("tags") or ())

    def __repr__(self):
        return "<Problem %s d=%.2f>" % (self.pid, self.difficulty)


def make(pid, given=(), target=None, difficulty=0.5, title="", field="general",
         tags=()):
    """Convenience builder used by the bundles."""
    from ..proof.claim import Claim
    return Problem(pid, target, given, difficulty, title, field, (), None, tags)

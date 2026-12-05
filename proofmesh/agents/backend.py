"""The backend protocol and the proposal record.

A ``Proposal`` is what a prover attempt returns.  It is intentionally close to
the wire format of a real agent: the model says "here is a claim, here is the
rule I used, these are the premises I think justify it".  Whether that is
true is not the model's decision - it is the checker's.
"""
from ..core.errors import AgentError
from ..proof.claim import Claim


class Proposal(object):
    __slots__ = ("claim", "rule", "premises", "confidence", "note", "role")

    def __init__(self, claim, rule=None, premises=(), confidence=0.5,
                 note="", role="prover"):
        if not isinstance(claim, Claim):
            raise AgentError("proposal claim must be a Claim")
        self.claim = claim
        self.rule = rule
        self.premises = tuple(premises)
        self.confidence = float(confidence)
        self.note = note
        self.role = role

    @property
    def is_claim_of_success(self):
        """True when the proposal asserts a complete justification.

        A prover that returns a claim with no rule is *proposing a subgoal*,
        which is legitimate and common; only a claim with a rule is asserting
        "this step is justified by these premises".
        """
        return self.rule is not None

    def to_dict(self):
        return {"claim": self.claim.to_dict(), "rule": self.rule,
                "premises": list(self.premises),
                "confidence": round(self.confidence, 4),
                "note": self.note, "role": self.role}

    def __repr__(self):
        return "<Proposal %s rule=%s %d prem>" % (
            self.claim.label, self.rule, len(self.premises))


class Backend(object):
    """Base class: subclasses implement ``propose``."""

    name = "backend"

    def propose(self, role, problem, state, rng):  # pragma: no cover
        raise NotImplementedError

    def describe(self):
        return {"name": self.name}

    def __repr__(self):
        return "<%s>" % self.__class__.__name__


def as_proposal(row, role="prover"):
    """Coerce a backend's dict row into a Proposal.

    Backends are allowed to be loose (that is what makes them easy to write),
    but the boundary between "model output" and "engine state" is typed.  Any
    row that cannot be coerced is rejected here rather than three layers
    deeper where the failure would look like a proof bug.
    """
    if isinstance(row, Proposal):
        return row
    if not isinstance(row, dict):
        raise AgentError("proposal must be a dict or Proposal, got %r"
                         % type(row).__name__)
    claim = row.get("claim")
    if isinstance(claim, dict):
        claim = Claim.from_dict(claim)
    if claim is None:
        raise AgentError("proposal missing claim")
    return Proposal(claim, row.get("rule"), row.get("premises") or (),
                    row.get("confidence", 0.5), row.get("note", ""),
                    row.get("role", role))

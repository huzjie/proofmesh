"""Claims and their kinds.

A claim is a short structured statement, not free text: ``(pred, args)`` with
a canonical rendering.  Three reasons this matters:

1. **Equality is structural**, so deduplicating two agents that reached the
   same subgoal is a dict lookup instead of a similarity threshold.
2. **Dependencies are explicit**, so a rule can require "the first premise is
   an implication" and check it - the classic failure of text-only proofs is
   that the same sentence can be read as a premise or a conclusion.
3. **Negation is first class**, which is what makes adversarial refutation
   cheap: the refuter's job is to produce ``¬claim`` and have it verified.
"""
from ..core.errors import SchemaError

GIVEN = "given"
AXIOM = "axiom"
LEMMA = "lemma"
HYPOTHESIS = "hypothesis"
TARGET = "target"

KINDS = (GIVEN, AXIOM, LEMMA, HYPOTHESIS, TARGET)

#: kinds a run may assume without proving them
ASSUMABLE = (GIVEN, AXIOM, LEMMA)


class Claim(object):
    __slots__ = ("pred", "args", "kind", "label")

    def __init__(self, pred, args=(), kind=HYPOTHESIS, label=None):
        pred = str(pred).strip()
        if not pred:
            raise SchemaError("claim predicate must be non-empty")
        if kind not in KINDS:
            raise SchemaError("claim kind must be one of %s, got %r"
                              % (", ".join(KINDS), kind))
        self.pred = pred
        self.args = tuple(args)
        self.kind = kind
        self.label = label or self._auto_label()

    def _auto_label(self):
        if not self.args:
            return self.pred
        return "%s(%s)" % (self.pred, ",".join(str(a) for a in self.args))

    # -- identity -------------------------------------------------------
    @property
    def key(self):
        """Structural identity, used by the graph's claim index.

        For a real claim this is ``(pred, args)``.  For a *placeholder* claim
        (predicate starting with ``_``) the label participates too, because a
        placeholder exists precisely to carry a label while its predicate and
        args are stubs - so ``_probe()`` for ``q`` and ``_probe()`` for ``r``
        would otherwise collide on the same key.  That collision is not
        hypothetical: it made the graph resolve every placeholder to whichever
        one was inserted first, so closing ``r`` silently rewrote ``q``.
        """
        if self.pred.startswith("_"):
            return (self.pred, self.args, self.label)
        return (self.pred, self.args)

    def __eq__(self, other):
        return isinstance(other, Claim) and self.key == other.key

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.key)

    # -- transforms -----------------------------------------------------
    def negated(self):
        """Structural negation.

        ``not p`` and ``p`` are the two names this has to be idempotent on,
        so the negation of ``not p(...)`` is ``p(...)`` rather than
        ``not not p(...)``.  Triple negation therefore normalises itself.
        """
        if self.pred.startswith("not "):
            return Claim(self.pred[4:], self.args, self.kind)
        return Claim("not " + self.pred, self.args, self.kind)

    def is_negation_of(self, other):
        return self.pred.startswith("not ") and self.pred[4:] == other.pred \
            and self.args == other.args

    def with_kind(self, kind):
        return Claim(self.pred, self.args, kind, self.label)

    def expect(self, premise_claim):
        """Mark this claim as derivable from ``premise_claim``.

        Convention used throughout the project: an implication that a
        problem *gives* you is written as ``hypothesis`` and promoted with
        ``.expect(...)`` so the graph knows it is an assumption rather than a
        goal.  Keeping the promotion explicit (instead of sniffing at the
        predicate name) is what lets the same rule set handle "prove A->B"
        and "assume A->B" without ambiguity.
        """
        if premise_claim is None:
            return self.assume()
        return self.with_kind(LEMMA)

    def assume(self):
        return self.with_kind(LEMMA)

    @property
    def is_asumption_kind(self):
        """True when this claim may be used without a proof.

        The property is *not* named ``assumable`` on purpose: a class-body
        assignment of the same name would rebind the module-level
        ``ASSUMABLE`` tuple to a ``property`` object, and every
        ``kind in ASSUMABLE`` anywhere in the codebase would then silently
        evaluate to False - the exact bug this comment exists to prevent.
        """
        return self.kind in ASSUMABLE

    @property
    def atomic(self):
        return self.pred not in ("implies", "iff")

    @property
    def is_placeholder(self):
        """True when this claim is a *label carrier*, not a real proposition.

        Backends search by rendering: they build a scratch claim whose
        ``label`` equals the target and whose predicate is a stub, then run the
        rule engine against it.  When such a claim is verified it must be
        committed as its *label*, never installed over the real claim - the
        stub predicate carries no arguments, so replacing a real claim with it
        destroys the structural identity the rest of the graph looks up by.
        """
        return self.pred.startswith("_")

    # -- serialisation --------------------------------------------------
    def to_dict(self):
        return {"pred": self.pred, "args": list(self.args),
                "kind": self.kind, "label": self.label}

    @classmethod
    def from_dict(cls, row):
        if not isinstance(row, dict) or "pred" not in row:
            raise SchemaError("bad claim: %r" % (row,))
        return cls(row["pred"], row.get("args") or (),
                   row.get("kind", HYPOTHESIS), row.get("label"))

    def __repr__(self):
        return "<Claim %s:%s>" % (self.kind, self.label)

    def __str__(self):
        return self.label


def given(pred, args=(), label=None):
    return Claim(pred, args, GIVEN, label)


def axiom(pred, args=(), label=None):
    return Claim(pred, args, AXIOM, label)


def lemma(pred, args=(), label=None):
    return Claim(pred, args, LEMMA, label)


def hypothesis(pred, args=(), label=None):
    return Claim(pred, args, HYPOTHESIS, label)


def target(pred, args=(), label=None):
    return Claim(pred, args, TARGET, label)


def implies(lhs, rhs, label=None):
    return Claim("implies", (lhs.label, rhs.label), HYPOTHESIS,
                 label or "(%s -> %s)" % (lhs.label, rhs.label))


def negation_of(claim):
    return claim.negated()

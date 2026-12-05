"""The inference rule set.

A rule is declared as data (name, arity, what it requires of each premise)
plus a tiny ``apply`` that returns the conclusion.  Applying a rule never
fails silently: if the premises do not currently support it, the rule returns
a ``Gap`` explaining which premise was wrong, and that gap is what the
checker reports and the repairer consumes.

This is the core design decision of the whole project.  A verifier that only
answers "valid / invalid" forces the loop to re-derive everything from
scratch on failure.  A verifier that answers "invalid because the second
premise of step 7 is a disjunction, not an implication" lets the loop repair
locally - which is where most of the cost saving in ``bench`` comes from.

Rules included (enough for propositional chains, arithmetic lemmas, and the
"case split + generalise" pattern the released trajectories use):

``mp``            modus ponens        A, A->B            |- B
``mt``            modus tollens       ¬B, A->B           |- ¬A
``chain``         transitivity        A->B, B->C         |- A->C
``contrapositive`` A->B                |- ¬B->¬A
``and_intro``     conjunction         A, B               |- A∧B
``and_elim_l``    left projection     A∧B                |- A
``and_elim_r``    right projection    A∧B                |- B
``or_intro_l``    disjunction         A                  |- A∨B
``case_split``    two cases           A∨B, A->C, B->C     |- C
``rewrite``       substitution        A, A=B             |- B
``generalise``    variable lift       P(x) for arbitrary x |- ∀x P(x)
``instantiate``   universal elim      ∀x P(x)            |- P(t)
``numeric``       arithmetic check    a OP b             |- (a OP b) if true
``axiom_use``     citation            axiom label        |- axiom
``lemma_use``     citation            lemma label        |- lemma
"""
from ..core.errors import RuleError
from .claim import Claim, ASSUMABLE


class Gap(object):
    """A located reason a step does not check out."""

    __slots__ = ("code", "detail", "premise_index")

    def __init__(self, code, detail, premise_index=None):
        self.code = code
        self.detail = detail
        self.premise_index = premise_index

    def to_dict(self):
        return {"code": self.code, "detail": self.detail,
                "premise_index": self.premise_index}

    def __repr__(self):
        return "<Gap %s %s>" % (self.code, self.detail)

    def __eq__(self, other):
        return isinstance(other, Gap) and self.code == other.code

    def __str__(self):
        where = "" if self.premise_index is None else " (premise %d)" % self.premise_index
        return "%s%s: %s" % (self.code, where, self.detail)


# Gap codes are a closed vocabulary so a report can count them.
CODES = (
    "premise_missing",     # a claimed premise is not in the graph
    "premise_unproved",    # it is in the graph but itself unproved
    "premise_not_usable",  # it is an open hypothesis, not an assumption
    "arity",               # wrong number of premises for the rule
    "shape",               # premise has the wrong predicate form
    "mismatch",            # the premises do not compose into the conclusion
    "numeric_false",       # arithmetic premise is false
    "not_assumable",       # citation target is not given/axiom/lemma
    "unknown_rule",        # rule name not in the registry
    "self_reference",      # the step cites its own conclusion
)


class Rule(object):
    __slots__ = ("name", "arity", "doc", "apply")

    def __init__(self, name, arity, doc, apply):
        self.name = name
        self.arity = arity
        self.doc = doc
        self.apply = apply

    def __call__(self, premises, conclusion):
        return self.apply(premises, conclusion)

    def __repr__(self):
        return "<Rule %s/%d>" % (self.name, self.arity)


def _is_implies(c):
    return c.pred == "implies" and len(c.args) == 2


def _is_and(c):
    return c.pred in ("and", "conj") and len(c.args) == 2


def _is_or(c):
    return c.pred in ("or", "disj") and len(c.args) == 2


# -- rule bodies ------------------------------------------------------
def _mp(premises, conclusion):
    if len(premises) != 2:
        return Gap("arity", "modus ponens takes 2 premises", None)
    a, ab = premises
    if not _is_implies(ab):
        return Gap("shape", "premise 2 must be an implication, got %s" % ab.pred, 1)
    if ab.args[0] != a.label:
        return Gap("mismatch", "implication antecedent %s does not match %s"
                   % (ab.args[0], a.label), 1)
    if ab.args[1] != conclusion.label:
        return Gap("mismatch", "conclusion %s is not the consequent %s"
                   % (conclusion.label, ab.args[1]), None)
    return None


def _mt(premises, conclusion):
    if len(premises) != 2:
        return Gap("arity", "modus tollens takes 2 premises", None)
    nb, ab = premises
    if not _is_implies(ab):
        return Gap("shape", "premise 2 must be an implication, got %s" % ab.pred, 1)
    if nb.label != "not " + ab.args[1]:
        return Gap("mismatch", "premise 1 must negate the consequent %s" % ab.args[1], 0)
    if conclusion.label != "not " + ab.args[0]:
        return Gap("mismatch", "conclusion must negate the antecedent", None)
    return None



def _expect_implies(conclusion, antecedent, consequent, rendered):
    """Accept a conclusion that is *the* implication, however it is labelled.

    Structure first (``pred`` + ``args``), rendered label second.  A caller that
    builds ``Claim("implies", (a, c))`` gets the auto label ``implies(a,c)``; a
    caller that writes the textbook form gets ``a -> c``.  Both describe the same
    step, so both pass.
    """
    if _is_implies(conclusion):
        if conclusion.args[0] == antecedent and conclusion.args[1] == consequent:
            return None
    if conclusion.label == rendered:
        return None
    return Gap("mismatch", "conclusion should be %s" % rendered, None)


def _chain(premises, conclusion):
    if len(premises) != 2:
        return Gap("arity", "chain takes 2 premises", None)
    ab, bc = premises
    if not (_is_implies(ab) and _is_implies(bc)):
        return Gap("shape", "both premises must be implications", 0)
    if ab.args[1] != bc.args[0]:
        return Gap("mismatch", "middle term differs: %s vs %s"
                   % (ab.args[1], bc.args[0]), 1)
    return _expect_implies(conclusion, ab.args[0], bc.args[1],
                           "%s -> %s" % (ab.args[0], bc.args[1]))


def _contrapositive(premises, conclusion):
    if len(premises) != 1:
        return Gap("arity", "contrapositive takes 1 premise", None)
    ab = premises[0]
    if not _is_implies(ab):
        return Gap("shape", "premise must be an implication", 0)
    return _expect_implies(conclusion,
                           "not " + ab.args[1], "not " + ab.args[0],
                           "not %s -> not %s" % (ab.args[1], ab.args[0]))


def _and_intro(premises, conclusion):
    if len(premises) != 2:
        return Gap("arity", "and_intro takes 2 premises", None)
    if not _is_and(conclusion):
        return Gap("shape", "conclusion must be a conjunction", None)
    want = tuple(sorted((premises[0].label, premises[1].label)))
    got = tuple(sorted(conclusion.args))
    if got != want:
        return Gap("mismatch", "conjunction parts %s != %s" % (got, want), None)
    return None


def _and_elim(side):
    def apply(premises, conclusion):
        if len(premises) != 1:
            return Gap("arity", "and_elim takes 1 premise", None)
        conj = premises[0]
        if not _is_and(conj):
            return Gap("shape", "premise must be a conjunction", 0)
        want = conj.args[0] if side == "l" else conj.args[1]
        if conclusion.label != want:
            return Gap("mismatch", "conclusion should be %s" % want, None)
        return None
    return apply


def _or_intro(premises, conclusion):
    if len(premises) != 1:
        return Gap("arity", "or_intro takes 1 premise", None)
    if not _is_or(conclusion):
        return Gap("shape", "conclusion must be a disjunction", None)
    if premises[0].label not in conclusion.args:
        return Gap("mismatch", "premise is not a disjunct of the conclusion", None)
    return None


def _case_split(premises, conclusion):
    if len(premises) != 3:
        return Gap("arity", "case_split takes 3 premises", None)
    disj, a2c, b2c = premises
    if not _is_or(disj):
        return Gap("shape", "premise 1 must be a disjunction", 0)
    if not (_is_implies(a2c) and _is_implies(b2c)):
        return Gap("shape", "premises 2 and 3 must be implications", 1)
    a, b = disj.args
    if sorted([a2c.args[0], b2c.args[0]]) != sorted([a, b]):
        return Gap("mismatch", "case antecedents do not cover the disjunction", 1)
    if a2c.args[1] != b2c.args[1]:
        return Gap("mismatch", "cases conclude different things", 2)
    if conclusion.label != a2c.args[1]:
        return Gap("mismatch", "conclusion must be the shared case result", None)
    return None


def _rewrite(premises, conclusion):
    if len(premises) != 2:
        return Gap("arity", "rewrite takes 2 premises", None)
    a, eq = premises
    if eq.pred not in ("eq", "equals"):
        return Gap("shape", "premise 2 must be an equality, got %s" % eq.pred, 1)
    if a.label not in eq.args:
        return Gap("mismatch", "premise 1 is not a side of the equality", 1)
    other = eq.args[1] if eq.args[0] == a.label else eq.args[0]
    if conclusion.label != other:
        return Gap("mismatch", "conclusion should be %s" % other, None)
    return None


def _generalise(premises, conclusion):
    if len(premises) != 1:
        return Gap("arity", "generalise takes 1 premise", None)
    p = premises[0]
    if not p.pred.startswith("forall") and not p.args:
        return Gap("shape", "generalise needs a claim with an explicit variable", 0)
    if conclusion.pred not in ("forall", "all"):
        return Gap("shape", "conclusion must be a forall", None)
    return None


def _instantiate(premises, conclusion):
    if len(premises) != 1:
        return Gap("arity", "instantiate takes 1 premise", None)
    forall = premises[0]
    if forall.pred not in ("forall", "all"):
        return Gap("shape", "premise must be a forall", 0)
    if conclusion.pred != forall.args[0]:
        return Gap("mismatch", "instance predicate %s != %s"
                   % (conclusion.pred, forall.args[0]), None)
    return None


#: Operands are evaluated by exactly one function so the local rule, the
#: numeric layer and the benchmark cannot disagree about what ``0.1+0.2``
#: means.  The parser is imported lazily to keep ``proof`` free of a hard
#: dependency on ``verify`` at import time.
TOLERANCE = 1e-9

_CMP = {
    "==": lambda a, b, t: abs(a - b) <= t,
    "!=": lambda a, b, t: abs(a - b) > t,
    "<": lambda a, b, t: a < b,
    "<=": lambda a, b, t: a <= b + t,
    ">": lambda a, b, t: a > b,
    ">=": lambda a, b, t: a + t >= b,
}


def eval_operand(text):
    """Number or small arithmetic expression -> float.

    Delegates to ``verify.numeric.value_of`` (a shunting-yard parser, never
    ``eval``) so untrusted proof text cannot reach the interpreter.
    """
    if isinstance(text, (int, float)):
        return float(text)
    from ..verify.numeric import value_of
    return value_of(text)


def _numeric(premises, conclusion, tolerance=TOLERANCE):
    """Check ``a OP b`` claims whose operands evaluate to numbers.

    The claim shape is ``("cmp", (a, op, b))``.  Only ``<``, ``<=``, ``>``,
    ``>=``, ``==``, ``!=`` are allowed; anything else is a shape gap, which is
    how a typo becomes a located error rather than a silently-passing step.
    """
    if premises:
        return Gap("arity", "numeric takes no premises", 0)
    if conclusion.pred not in ("cmp", "arith"):
        return Gap("shape", "numeric conclusion must be a cmp claim", None)
    if len(conclusion.args) != 3:
        return Gap("shape", "cmp needs (a, op, b)", None)
    a_text, op, b_text = conclusion.args
    if op not in _CMP:
        return Gap("shape", "unknown comparison %r" % (op,), None)
    try:
        a = eval_operand(a_text)
        b = eval_operand(b_text)
    except (TypeError, ValueError) as exc:
        return Gap("shape", "cannot evaluate operands: %s" % exc, None)
    if not _CMP[op](a, b, tolerance):
        return Gap("numeric_false", "%r %s %r beyond tolerance %g"
                   % (a, op, b, tolerance), None)
    return None


def _citation(premises, conclusion):
    if premises:
        return Gap("arity", "citation takes no premises", 0)
    if not conclusion.is_asumption_kind:
        return Gap("not_assumable", "%s is a %s, not given/axiom/lemma"
                   % (conclusion.label, conclusion.kind), None)
    return None


RULES = {}
for _name, _arity, _doc, _fn in (
    ("mp", 2, "modus ponens", _mp),
    ("mt", 2, "modus tollens", _mt),
    ("chain", 2, "implication transitivity", _chain),
    ("contrapositive", 1, "A->B gives -B->-A", _contrapositive),
    ("and_intro", 2, "conjunction introduction", _and_intro),
    ("and_elim_l", 1, "left conjunction elimination", _and_elim("l")),
    ("and_elim_r", 1, "right conjunction elimination", _and_elim("r")),
    ("or_intro_l", 1, "disjunction introduction", _or_intro),
    ("case_split", 3, "proof by cases", _case_split),
    ("rewrite", 2, "substitution of equals", _rewrite),
    ("generalise", 1, "universal generalisation", _generalise),
    ("instantiate", 1, "universal instantiation", _instantiate),
    ("numeric", 0, "arithmetic verification", _numeric),
    ("axiom_use", 0, "cite an axiom", _citation),
    ("lemma_use", 0, "cite a lemma", _citation),
):
    RULES[_name] = Rule(_name, _arity, _doc, _fn)


def get(name):
    rule = RULES.get(name)
    if rule is None:
        raise RuleError("unknown rule %r (have: %s)"
                        % (name, ", ".join(sorted(RULES))))
    return rule


def names():
    return sorted(RULES)


def apply_rule(name, premises, conclusion):
    """Apply a rule, returning ``None`` on success or a ``Gap``."""
    return get(name)(list(premises), conclusion)


def arity(name):
    return get(name).arity


def describe():
    return [{"name": r.name, "arity": r.arity, "doc": r.doc}
            for r in (RULES[k] for k in sorted(RULES))]

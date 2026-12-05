"""The core bundle: 12 hand-checked problems over the rule set.

Every problem here is solvable by the packaged rules with no arithmetic
trickery, which is the point - it is a *test fixture*, so if the loop cannot
solve one of these, the loop is broken and not the problem.

Shapes used:

* implication chain (mp, chain, contrapositive)
* conjunction / disjunction (and_intro, and_elim, or_intro, case_split)
* equality rewriting (rewrite)
* universal generalisation (generalise, instantiate)
* arithmetic verification (numeric)
"""
from ..proof.claim import Claim, given, lemma, hypothesis
from .problem import Problem

P = []


def _imp(a, b):
    return Claim("implies", (a, b))


def _and(a, b):
    return Claim("and", (a, b))


def _or(a, b):
    return Claim("or", (a, b))


def _cmp(a, op, b):
    return Claim("cmp", (a, op, b))


# 1 -> 4: pure implication chains of increasing length.
P.append(Problem(
    "imp-2", Claim("q"), [given("p"), lemma("implies", ("p", "q"))],
    0.20, "two-step modus ponens", "logic"))

P.append(Problem(
    "imp-3", Claim("r"),
    [given("p"), lemma("implies", ("p", "q")), lemma("implies", ("q", "r"))],
    0.32, "three-hop chain", "logic"))

P.append(Problem(
    "imp-4", Claim("s"),
    [given("p"), lemma("implies", ("p", "q")), lemma("implies", ("q", "r")),
     lemma("implies", ("r", "s"))],
    0.44, "four-hop chain", "logic"))

P.append(Problem(
    "imp-5", Claim("t"),
    [given("p"), lemma("implies", ("p", "q")), lemma("implies", ("q", "r")),
     lemma("implies", ("r", "s")), lemma("implies", ("s", "t"))],
    0.55, "five-hop chain", "logic"))

# contrapositive + mp
P.append(Problem(
    "contra-1", Claim("not a"),
    [lemma("implies", ("a", "b")), given("not b")],
    0.40, "modus tollens via contrapositive", "logic"))

# conjunction
P.append(Problem(
    "conj-1", Claim("and", ("p", "q")),
    [given("p"), given("q")],
    0.15, "conjunction introduction", "logic"))

P.append(Problem(
    "conj-2", Claim("r"),
    [given("p"), given("q"), lemma("and", ("p", "q"), label="(p and q)"),
     lemma("implies", ("(p and q)", "r"))],
    0.35, "conjunction then implication", "logic"))

# disjunction + case split
P.append(Problem(
    "case-1", Claim("c"),
    [lemma("or", ("a", "b")), lemma("implies", ("a", "c")),
     lemma("implies", ("b", "c"))],
    0.50, "proof by cases", "logic"))

P.append(Problem(
    "or-1", Claim("or", ("p", "q")),
    [given("p")],
    0.12, "disjunction introduction", "logic"))

# rewriting
P.append(Problem(
    "rewrite-1", Claim("q"),
    [given("p"), Claim("eq", ("p", "q"), "lemma", "p = q")],
    0.22, "substitution of equals", "algebra"))

# universal generalisation
P.append(Problem(
    "gen-1", Claim("forall", ("P",)),
    [given("P", ("x",))],
    0.45, "universal generalisation", "logic",
    tags=("arbitrary-x",)))

# arithmetic
P.append(Problem(
    "num-1", Claim("cmp", (2 * 3, "==", 6)),
    [], 0.08, "arithmetic verification", "arithmetic",
    tags=("no-assumptions",)))

P.append(Problem(
    "num-2", Claim("cmp", ("0.1 + 0.2", "==", 0.3)),
    [], 0.10, "float tolerance in proof checking", "arithmetic",
    tags=("no-assumptions", "float")))


def problems():
    return list(P)


def by_id(pid):
    for p in P:
        if p.pid == pid:
            return p
    raise KeyError(pid)

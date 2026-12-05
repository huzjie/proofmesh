"""The math bundle: 10 problems that look like research-lite statements.

These are *models* of the shapes that appear in a real open-problem
trajectory, deliberately reduced so that every step is checkable by the
packaged rules:

* symmetry argument     -- "the two objects differ only in one direction"
* invariant + contradiction -- assume an invariant breaks, derive a
                               contradiction from a numeric bound
* perturbation          -- transform a counterexample by a structure-
                           preserving map and show the data is unchanged
* generalisation        -- lift a solved special case to a forall

The point is not that these are the actual problems; it is that the *shape*
of "construct an object, then show two readings agree" is expressible as a
rule-checked DAG, and that the loop can repair its way into that shape.
"""
from ..proof.claim import Claim, given, lemma
from .problem import Problem

P = []


def _imp(a, b):
    return Claim("implies", (a, b))


# symmetry / indistinguishability
P.append(Problem(
    "sym-1", Claim("not distinguishable"),
    [given("data_equal"), lemma("implies", ("data_equal", "not distinguishable"))],
    0.58, "two objects agree on all measurements", "geometry"))

# invariant argument, two-step contradiction
P.append(Problem(
    "inv-1", Claim("not exists_counterexample"),
    [given("invariant_holds"), given("shift_preserves_measure"),
     lemma("implies", ("shift_preserves_measure", "not exists_counterexample"))],
    0.66, "invariance rules out a counterexample", "analysis"))

# perturbation chain
P.append(Problem(
    "pert-1", Claim("construction_valid"),
    [given("shear_defined"), given("area_preserved"),
     lemma("implies", ("area_preserved", "construction_valid"))],
    0.62, "area-preserving shear builds a counterexample", "geometry"))

# bound + contradiction
P.append(Problem(
    "bound-1", Claim("not unbounded"),
    [given("energy_finite"), lemma("implies", ("energy_finite", "not unbounded")),
     Claim("implies", ("not unbounded", "regular"), "lemma", "(* -> reg)")],
    0.70, "finite energy excludes blow-up", "pde"))

# generalisation of a special case
P.append(Problem(
    "genl-1", Claim("forall", ("holds",)),
    [given("holds", ("2d",)), lemma("implies", ("holds(2d)", "forall(holds)"))],
    0.74, "lift a 2D result to all dimensions", "geometry",
    tags=("generalisation",)))

# complexity-class style embedding
P.append(Problem(
    "quant-1", Claim("stoqma_complete"),
    [given("gadget_local"), given("universal_gate"),
     lemma("implies", ("universal_gate", "stoqma_complete"))],
    0.78, "unweighted two-qubit gadget is StoqMA-complete", "quantum"))

# two-counterexample construction
P.append(Problem(
    "dual-1", Claim("both_readings_equal"),
    [given("reading_a"), given("reading_b"),
     Claim("implies", ("reading_a", "both_readings_equal"), "lemma", "ra -> both"),
     Claim("implies", ("reading_b", "both_readings_equal"), "lemma", "rb -> both")],
    0.60, "two point sources cannot distinguish", "geometry"))

# flattening / monotone bound
P.append(Problem(
    "flat-1", Claim("interface_flattens"),
    [given("monotone_driver"), given("bounded_slope"),
     lemma("implies", ("bounded_slope", "interface_flattens"))],
    0.68, "reaction-diffusion interface flattens", "pde"))

# honest failure: the loop should abstain on this one
P.append(Problem(
    "open-1", Claim("conjecture_true"),
    [given("weak_evidence")],
    0.97, "no path from the given data (abstain expected)", "unknown",
    tags=("abstain-expected",)))

# arithmetic + universal
P.append(Problem(
    "numu-1", Claim("cmp", (7 * 11, "==", 77)),
    [], 0.14, "arithmetic sanity in a forall context", "arithmetic",
    tags=("no-assumptions",)))


def problems():
    return list(P)


def by_id(pid):
    for p in P:
        if p.pid == pid:
            return p
    raise KeyError(pid)

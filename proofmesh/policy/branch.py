"""Branch construction: turn a chosen subgoal into 1..k alternative readings.

Branching exists because a failure at a node is ambiguous.  It can mean "this
subgoal is false", "this subgoal is true but the prover picked the wrong
rule", or "this subgoal is fine and the *parent* was wrong".  Opening k
siblings under a fresh reading of the subgoal - different rule assumptions,
different premise order - is what lets the loop distinguish those cases
without a human.

The branches are named deterministically from the node id and the round so a
report can point at "n007-b2" and mean one thing.
"""
from ..proof.claim import Claim


def variants(claim, k=2, rng=None):
    """k distinct re-readings of one claim.

    Only two rewrites are legal without inventing structure: negate the
    antecedent side (for implications) and swap the conjunct order (for
    conjunctions).  Anything else would be a new problem, not a branch.
    """
    out = [("original", claim)]
    if k <= 1:
        return out
    if claim.pred == "implies" and len(claim.args) == 2:
        lhs, rhs = claim.args
        out.append(("contrapositive", Claim(
            "implies", ("not " + rhs, "not " + lhs),
            claim.kind, "not %s -> not %s" % (rhs, lhs))))
    if claim.pred in ("and", "conj") and len(claim.args) == 2:
        a, b = claim.args
        out.append(("swapped", Claim(claim.pred, (b, a), claim.kind,
                                     "%s and %s" % (b, a))))
    if claim.pred not in ("implies", "and", "conj"):
        out.append(("suffix", Claim(claim.pred + "_b", claim.args,
                                    claim.kind, claim.label + "_b")))
    return out[:max(1, k)]


def make(claim, k=2, round_index=1, rng=None):
    """Return ``[(tag, claim), ...]`` including the original first."""
    return variants(claim, k, rng)


def label_for(node_id, tag, round_index):
    return "%s-%s-r%d" % (node_id, tag, round_index)


def should_branch(n_open, max_width, base=2):
    if n_open >= max_width:
        return False
    return True

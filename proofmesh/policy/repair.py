"""Repair ordering and the give-up rule.

Two decisions, both of which change the cost curve more than the prover does:

**Order.**  Shallow-and-structural before deep-and-numeric.  A missing premise
three levels down cannot be fixed until the step that should have created it
exists, so repairing bottom-up wastes rounds.  See ``check.locate`` for the
priority table.

**Give-up.**  A gap attempted ``max_attempts`` times is abandoned and the
parent is re-read instead (a fresh branch), because repeating a failed repair
is the most common way a research loop burns a budget on one node.
"""
DEFAULT_MAX_ATTEMPTS = 3


def next_gap(report, attempts, max_attempts=DEFAULT_MAX_ATTEMPTS):
    """Pick the next gap to repair, skipping ones that are exhausted."""
    from ..proof.check import locate
    ranked = locate(report)
    for row in ranked:
        key = "%s:%s" % (row["nid"], row["code"])
        if attempts.get(key, 0) < max_attempts:
            return row
    return None


def burnt(report, attempts, max_attempts=DEFAULT_MAX_ATTEMPTS):
    """Gaps that have used their attempts - evidence a branch is dead."""
    from ..proof.check import locate
    return [row for row in locate(report)
            if attempts.get("%s:%s" % (row["nid"], row["code"]), 0) >= max_attempts]


def expected_rounds(attempts, max_attempts=DEFAULT_MAX_ATTEMPTS):
    """Remaining repair rounds implied by the attempt table."""
    return sum(max(0, max_attempts - v) for v in attempts.values())


def describe():
    return {"order": ["self_reference", "premise_missing", "arity", "shape",
                      "mismatch", "unknown_rule", "premise_unproved",
                      "premise_not_usable", "not_assumable", "numeric_false"],
            "max_attempts": DEFAULT_MAX_ATTEMPTS}

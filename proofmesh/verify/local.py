"""Layer 1: structural preconditions, no closure walk.

This is the layer that catches the majority of real model errors, because
most of them are *shape* errors: the wrong rule name, the wrong number of
premises, a premise that is not an implication.  It costs O(premises) and
needs no global state, so it can run before the graph is complete - which
means a bad step is rejected before it pollutes the frontier.
"""
from ..proof import infer


def local_check(rule_name, premises, conclusion):
    """Return ``None`` if the step is structurally plausible, else a Gap."""
    if rule_name is None:
        return infer.Gap("shape", "step has no rule", None)
    try:
        rule = infer.get(rule_name)
    except Exception:
        return infer.Gap("unknown_rule", "no rule named %r" % rule_name, None)
    if len(premises) != rule.arity:
        return infer.Gap("arity", "%s needs %d premises, got %d"
                         % (rule_name, rule.arity, len(premises)), None)
    if conclusion is None:
        return infer.Gap("shape", "step has no conclusion", None)
    try:
        return rule(list(premises), conclusion)
    except Exception as exc:  # a rule body must never crash the pipeline
        return infer.Gap("shape", "rule raised: %s" % exc, None)


def describe():
    return {"layer": "local", "cost": "O(premises)",
            "catches": ["unknown_rule", "arity", "shape", "mismatch"]}

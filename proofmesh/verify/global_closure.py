"""Layer 3: the whole-graph check.

Only this layer can answer "is the proof done", because only it sees all the
premises at once.  Two things it adds over the local layer:

* **cycle detection** - a step whose dependency chain loops back is not a
  proof, however valid each individual step looks
* **closure from assumptions** - reachability computed outward from what is
  given, so an unreachable node can never be counted as proved even if all
  its steps check

Delegates to ``proof.check`` to keep one implementation of these semantics.
"""
from ..proof import check as check_mod


def global_check(graph, target_claim=None, require_all_steps=True,
                 numeric_tolerance=1e-9):
    return check_mod.check(graph, target_claim, require_all_steps,
                           numeric_tolerance)


def reachable_from(graph, labels):
    """Sub-graph reachable from the assumptions - used by the partial credit."""
    keep = set()
    for node in graph:
        if node.claim.label in labels:
            keep.add(node.nid)
    changed = True
    while changed:
        changed = False
        for node in graph:
            if node.nid in keep:
                continue
            if any(p in keep for p in node.premises):
                keep.add(node.nid)
                changed = True
    return keep


def describe():
    return {"layer": "global", "cost": "O(V+E)",
            "catches": ["cycle", "unreachable_target", "open_subgoal"]}

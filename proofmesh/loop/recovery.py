"""What to do when a branch is dead.

Three moves, cheapest first:

``retry``   same node, fresh candidate draw (costs one prover call)
``branch``  re-read the node as k siblings (costs k prover calls, buys
            diversity)
``backtrack`` drop the branch and return to the nearest ancestor that still
            has untried branches (costs nothing, but can abandon good work)

The rule for picking one is the interesting part.  Retrying a node whose
failures all share a *gap code* is pointless - the same gap will recur.  But
retrying a node whose failures differ *is* useful, because it means the prover
is exploring rather than stuck.  So the decision keys on gap-code diversity,
not on attempt count alone.
"""
RETRY = "retry"
BRANCH = "branch"
BACKTRACK = "backtrack"


def gap_diversity(state, label):
    """Distinct gap codes seen for one subgoal."""
    codes = set()
    for key, count in state.gap_attempts.items():
        if count and key.startswith(label + ":"):
            codes.add(key.split(":", 1)[1])
    return len(codes)


def choose(state, label, max_attempts=3):
    tries = state.attempts.get(label, 0)
    if tries == 0:
        return RETRY
    diversity = gap_diversity(state, label)
    if tries >= max_attempts and diversity <= 1:
        return BACKTRACK
    if tries >= 2 and diversity >= 2:
        # Same node, different failures each time: the *reading* is wrong,
        # so vary the reading instead of the draw.
        return BRANCH
    if tries >= max_attempts:
        return BACKTRACK
    return RETRY


def ancestors(graph, nid, limit=4):
    """Nearest justified ancestors, for a backtrack target."""
    out = []
    seen = set()
    frontier = [nid]
    while frontier and len(out) < limit:
        cur = frontier.pop(0)
        node = graph.get(cur)
        if node is None:
            continue
        for pid in node.premises:
            if pid in seen:
                continue
            seen.add(pid)
            out.append(pid)
            frontier.append(pid)
    return out


def describe():
    return {"moves": [RETRY, BRANCH, BACKTRACK],
            "rule": "gap-code diversity, not attempt count, decides branch vs retry"}

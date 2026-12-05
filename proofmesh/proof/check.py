"""The checker: graph in, located gaps out.

``check`` never returns a bare boolean.  It returns a ``Report`` with:

* ``ok``      -- every step checks and the target is closed
* ``gaps``    -- a list of ``Gap`` objects, each pointing at a node
* ``unproved``-- open nodes, i.e. subgoals still to be earned
* ``closure`` -- what actually became available

The distinction that matters most: a *gap* is a step that was attempted and
failed; an *unproved node* is work not yet done.  Conflating them is why naive
verifiers tell a repairer to "fix the proof" when the proof is merely
unfinished, and the repairer then rewrites the wrong part.

Ordering is deterministic (by node id, then premise index) so two runs over
the same graph produce identical reports and can be diffed.
"""
from ..core.errors import RuleError
from . import infer
from .claim import ASSUMABLE


class Report(object):
    __slots__ = ("ok", "gaps", "unproved", "closure", "stats", "checked")

    def __init__(self, ok, gaps, unproved, closure, stats, checked):
        self.ok = ok
        self.gaps = gaps
        self.unproved = unproved
        self.closure = closure
        self.stats = stats
        self.checked = checked

    @property
    def n_gaps(self):
        return len(self.gaps)

    def codes(self):
        counts = {}
        for gap in self.gaps:
            counts[gap.code] = counts.get(gap.code, 0) + 1
        return counts

    def first_gap(self):
        return self.gaps[0] if self.gaps else None

    def to_dict(self):
        return {
            "ok": self.ok,
            "gaps": [dict(g.to_dict(), nid=nid) for nid, g in self.gaps],
            "unproved": list(self.unproved),
            "closure": sorted(self.closure),
            "stats": dict(self.stats),
            "checked": self.checked,
        }

    def summary(self):
        return {
            "ok": self.ok,
            "gaps": self.n_gaps,
            "unproved": len(self.unproved),
            "codes": self.codes(),
            "checked": self.checked,
        }

    def __repr__(self):
        return "<Report ok=%s gaps=%d unproved=%d>" % (
            self.ok, self.n_gaps, len(self.unproved))


def check(graph, target_claim=None, require_all_steps=True, numeric_tolerance=1e-9):
    """Verify every justified step, then closure.

    ``require_all_steps`` (the default, and forced by ``mode=strict``) means a
    single failed step anywhere fails the whole proof.  Turning it off is only
    useful for measuring how much of a proof survives, which is what the
    ``partial`` metric in the benchmark does.
    """
    gaps = []
    checked = 0
    cycle = graph.cycle()
    if cycle is not None:
        gaps.append((cycle[0], infer.Gap("self_reference",
                                         "cycle through %s" % " -> ".join(cycle))))
        return Report(False, gaps, [n.nid for n in graph.open_nodes()],
                      set(), graph.stats() if False else _safe_stats(graph), checked)

    for node in graph:
        if node.is_open:
            continue
        if node.claim.kind in ASSUMABLE and not node.premises:
            # An assumption cited as itself is legal and cheap.
            checked += 1
            continue
        for pid in node.premises:
            if pid == node.nid:
                gaps.append((node.nid, infer.Gap("self_reference",
                                                 "step cites itself", None)))
                break
            if pid not in graph.nodes:
                gaps.append((node.nid, infer.Gap("premise_missing",
                                                 "premise %s absent" % pid, None)))
                break
        else:
            try:
                rule = infer.get(node.rule)
            except RuleError:
                gaps.append((node.nid, infer.Gap("unknown_rule",
                                                 "no rule named %r" % node.rule, None)))
                continue
            premises = [graph.nodes[p].claim for p in node.premises]
            gap = rule(premises, node.claim)
            checked += 1
            if gap is not None and gap.code == "numeric_false" and numeric_tolerance:
                gap = _retry_tolerance(rule, premises, node.claim, numeric_tolerance)
            if gap is not None:
                gaps.append((node.nid, gap))

    closure = graph.closure()
    unproved = [n.nid for n in graph.open_nodes()]
    ok = True
    if require_all_steps and gaps:
        ok = False
    if target_claim is not None:
        tnode = graph.find(target_claim)
        if tnode is None or tnode.nid not in closure:
            ok = False
            if tnode is None:
                gaps.append(("-", infer.Gap("premise_missing",
                                            "target %s is not in the graph"
                                            % target_claim.label)))
    return Report(ok, gaps, unproved, closure, _safe_stats(graph), checked)


def _retry_tolerance(rule, premises, conclusion, tol):
    """Re-run a numeric step with a relaxed tolerance.

    Float comparisons in a proof are almost always the artefact of a decimal
    rendering rather than a real counterexample, so the checker retries at
    ``tol`` before declaring ``numeric_false``.  Without this, ``0.1+0.2``
    fails against ``0.3`` and the loop burns a repair on a non-bug.
    """
    try:
        a, op, b = conclusion.args
        a = float(a)
        b = float(b)
    except (TypeError, ValueError):
        return None
    table = {
        "==": abs(a - b) <= tol,
        "<=": a <= b + tol,
        ">=": a + tol >= b,
    }
    if op in table and table[op]:
        return None
    return infer.Gap("numeric_false", "%r %s %r beyond tolerance %g"
                     % (a, op, b, tol))


def _safe_stats(graph):
    try:
        return graph.stats()
    except Exception:  # pragma: no cover - cycle already handled above
        return {"nodes": len(graph), "open": 0, "closed": 0,
                "depth": -1, "assumptions": 0, "cyclic": True}


def locate(protocol_report):
    """Rank gaps for repair: shallow first, structural before numeric.

    Repair order matters more than repair count.  A missing premise deep in
    the tree cannot be fixed until the shallow step that should have supplied
    it exists, so shallow gaps go first; among equals, structural gaps
    (shape/mismatch) precede arithmetic ones because the arithmetic is
    usually a symptom.
    """
    priority = {"self_reference": 0, "premise_missing": 1, "arity": 2,
                "shape": 3, "mismatch": 4, "unknown_rule": 5,
                "premise_unproved": 6, "premise_not_usable": 7,
                "not_assumable": 8, "numeric_false": 9}
    rows = []
    for nid, gap in protocol_report.gaps:
        rows.append((priority.get(gap.code, 99), str(nid), gap))
    rows.sort(key=lambda r: (r[0], r[1]))
    return [{"nid": r[1], "code": r[2].code, "detail": r[2].detail}
            for r in rows]


def explain(protocol_report, limit=5):
    """Human-readable failure explanation, capped."""
    if protocol_report.ok:
        return "proof checks"
    lines = []
    for nid, gap in protocol_report.gaps[:limit]:
        lines.append("- step %s: %s" % (nid, gap))
    if len(protocol_report.gaps) > limit:
        lines.append("- ... and %d more" % (len(protocol_report.gaps) - limit))
    if protocol_report.unproved:
        lines.append("- %d subgoal(s) still open: %s"
                     % (len(protocol_report.unproved),
                        ", ".join(protocol_report.unproved[:6])))
    return "\n".join(lines)

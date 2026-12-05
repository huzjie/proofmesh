"""The composite verdict and the pipeline runner.

A ``Verdict`` carries more than a boolean: which layer decided, the gap if
any, and how much was actually checked.  That last field is what makes the
benchmark honest - a "valid" verdict from the local layer alone is weaker
evidence than a full global pass, and the report distinguishes them.
"""
from . import budget as budget_mod
from . import global_closure, local, numeric


LAYERS = ("local", "numeric", "global", "none")


class Verdict(object):
    __slots__ = ("valid", "layer", "gap", "checked_layers", "downgraded")

    def __init__(self, valid, layer, gap=None, checked_layers=(), downgraded=False):
        self.valid = bool(valid)
        self.layer = layer
        self.gap = gap
        self.checked_layers = tuple(checked_layers)
        self.downgraded = downgraded

    def to_dict(self):
        return {
            "valid": self.valid,
            "layer": self.layer,
            "gap": self.gap.to_dict() if self.gap is not None else None,
            "checked": list(self.checked_layers),
            "downgraded": self.downgraded,
        }

    def __bool__(self):
        return self.valid

    __nonzero__ = __bool__

    def __repr__(self):
        return "<Verdict %s by %s%s>" % (
            "valid" if self.valid else "invalid", self.layer,
            "" if self.gap is None else " %s" % self.gap.code)

    def __str__(self):
        if self.valid:
            return "valid (%s)" % "+".join(self.checked_layers)
        return "invalid at %s: %s" % (self.layer, self.gap)


ALL_LAYERS = ("local", "numeric", "global")


def _layers(spec):
    """Parse ``"local,numeric"`` (or a sequence, or ``None``) into a set."""
    if spec is None:
        return set(ALL_LAYERS)
    if isinstance(spec, (list, tuple, set, frozenset)):
        return set(str(x).strip() for x in spec)
    return set(p.strip() for p in str(spec).split(",") if p.strip())


def run_pipeline(rule_name, premises, conclusion, graph=None,
                 target_claim=None, numeric_tolerance=1e-9, quota=None,
                 require_all_steps=True, layers=None):
    """Run local -> numeric -> global, stopping at the first rejection.

    ``layers`` selects which layers participate.  It exists so that the
    ``no_verify_global`` ablation can actually remove the O(V+E) closure walk.
    """
    enabled = _layers(layers)
    checked = []

    if "local" in enabled:
        gap = local.local_check(rule_name, premises, conclusion)
        checked.append("local")
        if gap is not None:
            return Verdict(False, "local", gap, checked)
    else:
        checked.append("local:skipped")

    if ("numeric" in enabled and conclusion is not None
            and conclusion.pred in ("cmp", "arith")):
        gap = numeric.numeric_check(conclusion, numeric_tolerance)
        checked.append("numeric")
        if gap is not None:
            return Verdict(False, "numeric", gap, checked)

    if graph is None or "global" not in enabled:
        return Verdict(True, checked[-1] if checked else "none", None, checked)

    if quota is not None and not budget_mod.budget_gate(quota):
        return Verdict(True, checked[-1], None, checked, downgraded=True)

    report = global_closure.global_check(graph, target_claim,
                                         require_all_steps, numeric_tolerance)
    checked.append("global")
    first = report.first_gap()
    if not report.ok:
        return Verdict(False, "global", first[1] if first else None, checked)
    return Verdict(True, "global", None, checked)


def aggregate(verdicts):
    """Tally verdicts: how many decided at each layer."""
    out = {"total": 0, "valid": 0, "invalid": 0, "by_layer": {},
           "downgraded": 0}
    for v in verdicts:
        out["total"] += 1
        out["valid" if v.valid else "invalid"] += 1
        out["by_layer"][v.layer] = out["by_layer"].get(v.layer, 0) + 1
        if v.downgraded:
            out["downgraded"] += 1
    return out


def describe():
    return {"order": list(LAYERS), "stop_at_first_rejection": True}

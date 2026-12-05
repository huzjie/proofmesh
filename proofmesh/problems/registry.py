"""Bundle registry and a uniform loader.

``load(name)`` accepts a bundle name, ``"all"``, or a comma list.  Bundles
are imported lazily so adding one does not slow down the CLI's help output or
the doctor check.
"""
from ..core.errors import ConfigError

BUNDLES = ("core", "math", "abstain")


def _module(name):
    if name == "core":
        from . import bundle_core as m
    elif name == "math":
        from . import bundle_math as m
    elif name == "abstain":
        from . import bundle_abstain as m
    else:
        raise ConfigError("unknown bundle %r (have: %s, all)"
                          % (name, ", ".join(BUNDLES)))
    return m


def load(name="all"):
    if not name or name == "all":
        out = []
        for b in BUNDLES:
            out.extend(_module(b).problems())
        return out
    if "," in name:
        out = []
        for part in name.split(","):
            out.extend(load(part.strip()))
        return out
    return list(_module(name).problems())


def problem(pid, bundle="all"):
    for p in load(bundle):
        if p.pid == pid:
            return p
    raise ConfigError("no problem %r in bundle %r" % (pid, bundle))


def describe():
    rows = []
    for b in BUNDLES:
        ps = _module(b).problems()
        rows.append({"bundle": b, "problems": len(ps),
                     "mean_difficulty": round(
                         sum(p.difficulty for p in ps) / float(len(ps)), 3)})
    return rows

"""Ablations: change exactly one knob, hold everything else fixed.

The value of an ablation is entirely in what it *does not* change.  So each
entry below is a named, single-axis perturbation of the baseline configuration,
plus a sentence explaining what the result would falsify.  If a run shows no
difference, that is a finding too - it means the axis is not load-bearing, and
a reviewer should be told that plainly instead of being handed a chart with a
flat line and no caption.

The axes are the ones this architecture actually claims to care about:

``no_verify_global``    drop the O(V+E) closure walk.  Claim: cheap layered
                        verification is sufficient most of the time.
``no_refute``           never try to refute.  Claim: refutation catches misread
                        assumptions early and pays for itself.
``frontier_dfs``        replace gap weighted with depth first.  Claim: the
                        scoring function matters, not just the search.
``weak_prover``         prover skill 0.62 -> 0.35.  Claim: the pipeline degrades
                        gracefully rather than collapsing.
``weak_verifier``       verifier skill 0.80 -> 0.45.  Claim: hallucination rate
                        rises, honest abstain barely moves.
``no_repair``           disable repair.  Claim: repair converts near-misses
                        into steps, so removing it costs solve rate.
"""
from ..core.config import Config
from ..loop.runner import Runner


ABLATIONS = (
    {"name": "baseline", "desc": "the reference configuration",
     "patch": {}},
    {"name": "no_verify_global", "desc": "skip the global closure layer",
     "patch": {"verify.layers": "local,numeric"}},
    {"name": "no_refute", "desc": "never attempt a refutation",
     "patch": {"policy.refute_rate": 0.0}},
    {"name": "frontier_dfs", "desc": "depth-first instead of gap-weighted",
     "patch": {"policy.frontier": "dfs"}},
    {"name": "weak_prover", "desc": "prover skill 0.35",
     "patch": {"agents.prover.skill": 0.35}},
    {"name": "weak_verifier", "desc": "verifier skill 0.45",
     "patch": {"agents.verifier.skill": 0.45}},
    {"name": "no_repair", "desc": "disable the repair loop",
     "patch": {"policy.repair_depth": 0}},
)


def _patched(base_data, patch):
    """Apply a dotted-path patch to a copy of the raw config dict."""
    import copy
    data = copy.deepcopy(base_data)
    for path, value in patch.items():
        node = data
        parts = path.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return data


def run_ablation(problems, base_cfg, backend_factory, names=None):
    """Run the baseline and each selected ablation over the same problem list.

    The *same* problems and the *same* seeds, so any difference is attributable
    to the knob.  A backend factory is taken rather than a backend instance
    because some backends keep state between problems.
    """
    from .metrics import aggregate
    wanted = set(names) if names else None
    rows = []
    for spec in ABLATIONS:
        if wanted is not None and spec["name"] not in wanted:
            continue
        cfg = Config(_patched(base_cfg.data, spec["patch"]))
        backend = backend_factory(cfg)
        runner = Runner(cfg, backend)
        results = [runner.run(p) for p in problems]
        rows.append({"name": spec["name"], "desc": spec["desc"],
                     "patch": spec["patch"], "summary": aggregate(results)})
    return rows


def summarise_ablation(rows):
    """Baseline-relative deltas, in the units a reader thinks in.

    Solve rate is printed in percentage points, not as a ratio: "down 11.3 pp"
    is legible at a glance, "-12%" is not, because the reader has to remember
    what it was a percentage *of*.
    """
    if not rows:
        return []
    base = next((r for r in rows if r["name"] == "baseline"), rows[0])["summary"]
    out = []
    for row in rows:
        s = row["summary"]
        out.append({
            "name": row["name"],
            "desc": row["desc"],
            "pass_at_1": s["pass_at_1"],
            "delta_pp": round(100.0 * (s["pass_at_1"] - base["pass_at_1"]), 2),
            "delta_hallucination": round(s["hallucination"] - base["hallucination"], 4),
            "delta_honest": round(s["honest_abstain"] - base["honest_abstain"], 4),
            "cost_per_solved": s["cost_per_solved"],
        })
    return out

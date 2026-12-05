"""Prompt templates, rendered for any backend (including LLM ones).

These are the actual strings the project would send to a real model.  They are
kept in code, not in a prompt file, because the *structure* is the reusable
asset: every one of them follows the same four-part shape, and that shape is
what stops a model from hallucinating a conclusion it was never asked for.

1. ROLE      - one sentence, no adjectives
2. STATE     - the open subgoal, its premises, and what is already proved
3. CONTRACT  - the exact output schema, with a worked example
4. REFUSAL   - the explicit sentence to emit when the step is not available

The refusal clause is the one people forget.  Without a sanctioned way to say
"I cannot", a model will invent a step to fill the slot - which is precisely
the failure mode the honesty ledger measures.
"""
from ..proof import infer

HEADER = "You are one specialised agent inside a proof-search collective."

CONTRACT_PROVER = """Reply with exactly one JSON object:
{"claim": {"pred": "<predicate>", "args": ["<arg>", ...]},
 "rule": "<rule name from the list>",
 "premises": ["<existing node id>", ...],
 "confidence": <0.0-1.0>}
If no justified step is available, reply instead with:
{"abstain": true, "reason": "<one sentence>"}"""

CONTRACT_VERIFIER = """Reply with exactly one JSON object:
{"verdict": "valid" | "invalid",
 "nid": "<node being judged>",
 "gap_code": "<one of: shape, mismatch, arity, premise_missing, numeric_false, none>",
 "detail": "<one sentence naming the premise or rule that fails>"}"""

CONTRACT_REFUTER = """Reply with exactly one JSON object:
{"claim": {"pred": "<negation of the target>", "args": [...]},
 "rule": "<rule name>", "premises": ["<node id>", ...],
 "confidence": <0.0-1.0>}
If you cannot build a counterexample, reply {"refuted": false, "reason": "..."}"""

CONTRACT_REPAIRER = """Reply with exactly one JSON object:
{"nid": "<step to fix>",
 "claim": {...}, "rule": "<rule name>", "premises": ["<node id>", ...],
 "confidence": <0.0-1.0>}
If the gap cannot be closed with the current graph, reply
{"open_subgoal": {"pred": "...", "args": [...]}, "why": "<one sentence>"}"""

CONTRACT_SCALER = """Reply with exactly one JSON object:
{"claim": {"pred": "forall", "args": ["<predicate>"]},
 "premises": ["<node id of the solved special case>"],
 "confidence": <0.0-1.0>}"""


def _rule_list(limit=6):
    rows = infer.describe()[:limit]
    return "\n".join("  %-16s %d premises  %s" % (r["name"], r["arity"], r["doc"])
                     for r in rows)


def prover(problem, target, available, layer=0, attempt=1):
    return "\n".join([
        HEADER,
        "",
        "ROLE: prove one subgoal, one step at a time. Never restate the goal",
        "      as its own justification.",
        "",
        "STATE",
        "  problem: %s" % problem.pid,
        "  subgoal: %s" % target,
        "  assumptions: %s" % ", ".join(problem.assumption_labels()) or "-",
        "  available nodes: %s" % (", ".join(available) or "-"),
        "  depth: %d   attempt: %d" % (layer, attempt),
        "",
        "CONTRACT",
        CONTRACT_PROVER.replace("\n", "\n  "),
        "",
        "RULES (subset; full set via `proofmesh rules`)",
        _rule_list(),
        "",
        "REFUSAL: if no rule in the list applies to an available node,",
        "emit the abstain object. A refused step costs nothing; an invented",
        "step costs a full verification round and is recorded against you.",
    ])


def verifier(problem, node_id, claim, rule, premises):
    return "\n".join([
        HEADER,
        "",
        "ROLE: judge exactly one step. You do not re-derive the proof.",
        "",
        "STATE",
        "  step: %s" % node_id,
        "  conclusion: %s" % claim,
        "  rule claimed: %s" % rule,
        "  premises: %s" % (", ".join(premises) or "-"),
        "",
        "CONTRACT",
        CONTRACT_VERIFIER.replace("\n", "\n  "),
        "",
        "REFUSAL: if you cannot inspect the premises, verdict must be",
        "'invalid' with gap_code 'premise_missing'. Never pass a step you",
        "could not see.",
    ])


def refuter(problem, target, assumptions):
    return "\n".join([
        HEADER,
        "",
        "ROLE: try to break the claim. You are rewarded for a valid",
        "      counterexample and for correctly reporting none.",
        "",
        "STATE",
        "  target: %s" % target,
        "  assumptions: %s" % (", ".join(assumptions) or "-"),
        "",
        "CONTRACT",
        CONTRACT_REFUTER.replace("\n", "\n  "),
        "",
        "REFUSAL: 'I could not build one' is a useful answer. A fabricated",
        "counterexample is worse than none, because it wastes a repair",
        "round on a false gap.",
    ])


def repairer(problem, gap_code, detail, graph_summary):
    return "\n".join([
        HEADER,
        "",
        "ROLE: close one located gap. You are given the gap, not the whole",
        "      proof - repair locally.",
        "",
        "STATE",
        "  gap: %s -- %s" % (gap_code, detail),
        "  graph: %s" % graph_summary,
        "",
        "CONTRACT",
        CONTRACT_REPAIRER.replace("\n", "\n  "),
        "",
        "REFUSAL: if the gap needs a lemma that is not in the graph, emit",
        "open_subgoal instead of a fake step. The loop will try to prove the",
        "subgoal first.",
    ])


def scaler(problem, solved_part):
    return "\n".join([
        HEADER,
        "",
        "ROLE: generalise a solved case. Change as little as possible.",
        "",
        "STATE",
        "  solved: %s" % solved_part,
        "  original target: %s" % problem.target.label,
        "",
        "CONTRACT",
        CONTRACT_SCALER.replace("\n", "\n  "),
        "",
        "REFUSAL: if the special case used a property that does not survive",
        "generalisation, say so rather than emitting the forall.",
    ])


RENDERERS = {
    "prover": prover, "verifier": verifier, "refuter": refuter,
    "repairer": repairer, "scaler": scaler,
}


def render(role, **kwargs):
    fn = RENDERERS.get(role)
    if fn is None:
        raise KeyError("no prompt for role %r" % (role,))
    return fn(**kwargs)


def dump_all(out_dir):
    """Write every prompt with placeholder values - used by ``proofmesh prompts``."""
    import os
    from ..problems import registry
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    prob = registry.load("core")[0]
    files = {
        "prover.md": prover(prob, prob.target.label, ["n001", "n002"]),
        "verifier.md": verifier(prob, "n003", prob.target.label, "mp", ["n001", "n002"]),
        "refuter.md": refuter(prob, prob.target.label, prob.assumption_labels()),
        "repairer.md": repairer(prob, "mismatch", "premise 1 is not an implication",
                                "3 nodes / 1 open"),
        "scaler.md": scaler(prob, prob.target.label),
    }
    for name, text in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text + "\n")
    return sorted(files)


def preview_all():
    """The same five renderings ``dump_all`` writes, as ``{name: text}``.

    Shared with ``dump_all`` so the CLI and the example generator can never
    show different templates for the same role.
    """
    from ..problems import registry
    prob = registry.load("core")[0]
    return {
        "prover": prover(prob, prob.target.label, ["n001", "n002"]),
        "verifier": verifier(prob, "n003", prob.target.label, "mp",
                             ["n001", "n002"]),
        "refuter": refuter(prob, prob.target.label, prob.assumption_labels()),
        "repairer": repairer(prob, "mismatch",
                             "premise 1 is not an implication",
                             "3 nodes / 1 open"),
        "scaler": scaler(prob, prob.target.label),
    }

"""Adding a problem: build claims, declare assumptions, name the target.

A problem is data, not code.  That is what lets the same engine and the same
backend be benchmarked against a different rule set or a different domain
without touching either.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.loop.runner import Runner
from proofmesh.proof.claim import Claim
from proofmesh.problems.problem import Problem


def main():
    # "If it rains the ground is wet; if the ground is wet the path is muddy.
    #  It rains.  Therefore the path is muddy."
    problem = Problem(
        pid="example-weather",
        title="two-hop causal chain",
        field="logic",
        assumptions=[
            Claim("rain", (), "given", "rain"),
            Claim("implies", ("rain", "wet"), "lemma"),
            Claim("implies", ("wet", "muddy"), "lemma"),
        ],
        target=Claim("muddy", (), "target", "muddy"),
        difficulty=0.3,
        tags=("chain", "example"),
    )

    print("assumptions:")
    for claim in problem.assumptions:
        print("  %-10s %s" % (claim.kind, claim.label))
    print("target: %s" % problem.target.label)
    print()

    res = Runner(Config.default(), SkillBackend({"prover": 0.9})).run(problem)
    print("accepted  %s" % res.accepted)
    print("rounds    %d" % res.state.round)
    for node in sorted(res.state.graph, key=lambda n: n.nid):
        if not node.is_open:
            print("  proved %-8s via %s" % (node.claim.label, node.rule))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

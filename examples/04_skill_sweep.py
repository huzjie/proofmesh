"""What does the skill knob actually control?

Run the same problems at several skill levels and print solve rate alongside the
two honesty rates.  This is the measurement that tells you whether the backend's
knob is a real capability axis or a light switch - a switch produces a step, a
capability produces a curve.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.eval.metrics import aggregate
from proofmesh.loop.runner import Runner
from proofmesh.problems import registry


def main():
    problems = registry.load("core")
    print("%-6s %8s %8s %8s %8s" % ("skill", "solved", "pass@1", "halluc", "honest"))
    for skill in (0.25, 0.40, 0.55, 0.70, 0.85, 1.00):
        cfg = Config({"run": {"max_steps": 240},
                      "agents": {"prover": {"skill": skill}}})
        runner = Runner(cfg, SkillBackend({"prover": skill,
                                          "repairer": skill}))
        results = [runner.run(p) for p in problems]
        data = aggregate(results)
        print("%-6.2f %3d/%-4d %8.3f %8.3f %8.3f"
              % (skill, data["solved"], data["n"], data["pass_at_1"],
                 data["hallucination"], data["honest_abstain"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

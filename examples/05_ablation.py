"""Which component earns its keep?

Remove one thing at a time and see what breaks.  A flat row is a finding too:
it means the component is not load-bearing *on this problem set*, which is worth
writing down rather than hiding.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.eval.ablation import run_ablation, summarise_ablation
from proofmesh.problems import registry


def main():
    problems = registry.load("all")
    rows = run_ablation(problems, Config.default(), lambda cfg: SkillBackend())
    print("%-18s %8s %9s %9s" % ("ablation", "pass@1", "delta_pp", "d_halluc"))
    for row in summarise_ablation(rows):
        print("%-18s %8.3f %+9.2f %+9.3f"
              % (row["name"], row["pass_at_1"], row["delta_pp"],
                 row["delta_hallucination"]))
    print()
    print("what each one removed:")
    for row in rows:
        print("  %-18s %s" % (row["name"], row["desc"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

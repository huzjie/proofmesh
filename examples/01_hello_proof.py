"""The smallest complete run: one problem, one proof, one verdict.

Read this first.  It is the whole architecture in twenty lines: build a
configuration, build a backend, hand both to the runner, read the result.  Every
other example is a variation on these four steps.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.loop.runner import Runner
from proofmesh.problems.registry import problem


def main():
    cfg = Config.default()
    backend = SkillBackend({"prover": 0.9, "verifier": 0.9})
    res = Runner(cfg, backend).run(problem("imp-3"))

    print("problem     %s" % res.pid)
    print("accepted    %s" % res.accepted)
    print("stop reason %s" % res.state.stop_reason)
    print("rounds      %d" % res.state.round)
    print("cost        $%.4f" % res.budget.usd)
    print()
    print("the proof graph, in dependency order:")
    for node in sorted(res.state.graph, key=lambda n: n.nid):
        if node.is_open:
            continue
        print("  %-5s %-22s via %-10s from %s"
              % (node.nid, node.claim.label, node.rule,
                 ",".join(node.premises) or "-"))
    print()
    print("honesty: %s" % res.honesty.as_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

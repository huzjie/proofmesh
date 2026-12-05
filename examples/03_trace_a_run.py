"""Why did this run stop there?

The ledger is an append-only log of decisions.  When a run does something
surprising - gives up early, reopens a goal it already closed, spends twice the
budget you expected - this is the file you read.  Printing it is deliberately
easy so that it is the *first* thing you do, not the last.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.loop.runner import Runner
from proofmesh.problems.registry import problem


def main():
    pid = sys.argv[1] if len(sys.argv) > 1 else "imp-5"
    res = Runner(Config.default(), SkillBackend()).run(problem(pid))

    print("%s -> %s after %d rounds" % (pid, res.state.stop_reason, res.state.round))
    print()
    print("counts")
    for kind, count in sorted(res.state.ledger.counts().items()):
        print("  %-18s %d" % (kind, count))
    print()
    print("attempts per goal")
    for label, tries in sorted(res.state.attempts.items()):
        print("  %-24s %d" % (label, tries))
    print()
    print("last 15 events")
    events = list(res.state.ledger)
    for event in events[-15:]:
        print("  %s" % (event,))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

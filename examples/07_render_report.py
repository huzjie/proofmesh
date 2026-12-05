"""Getting the numbers into a document.

Four renderers, one data source.  They cannot disagree with each other, which is
the point: the table you paste into a README and the JSON a colleague pipes into
a spreadsheet come from the same ``aggregate()`` call.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.eval.metrics import aggregate
from proofmesh.loop.runner import Runner
from proofmesh.problems import registry
from proofmesh.report import render


def main():
    runner = Runner(Config.default(), SkillBackend())
    results = [runner.run(p) for p in registry.load("core")]
    data = aggregate(results)

    fmt = sys.argv[1] if len(sys.argv) > 1 else "text"
    out = sys.argv[2] if len(sys.argv) > 2 else None
    text = render(fmt, data)
    if out:
        with open(out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        print("wrote %s (%s, %d chars)" % (out, fmt, len(text)))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

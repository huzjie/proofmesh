"""Keeping runs around.

The filesystem store writes one JSON file per record, atomically.  Two runs of
this script produce two records, and a third script can read them back - which
is all "persistence" needs to mean for a tool this size.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from proofmesh.agents.mock import SkillBackend
from proofmesh.core.config import Config
from proofmesh.eval.metrics import aggregate
from proofmesh.loop.runner import Runner
from proofmesh.problems import registry
from proofmesh.store.filesystem import FileStore


def main():
    root = tempfile.mkdtemp(prefix="proofmesh-runs-")
    store = FileStore(root)
    runner = Runner(Config.default(), SkillBackend())

    for bundle in ("core", "abstain"):
        results = [runner.run(p) for p in registry.load(bundle)]
        store.put("bench", {"bundle": bundle, "summary": aggregate(results)})
        print("stored %s" % bundle)

    print()
    print("stored records: %d" % len(store.list()))
    for rec in store.list(kind="bench"):
        summary = rec.body["summary"]
        print("  %-8s %d/%d solved  pass@1=%.3f"
              % (rec.body["bundle"], summary["solved"], summary["n"],
                 summary["pass_at_1"]))

    # Reopening proves the data is on disk, not in the object we just used.
    reopened = FileStore(root)
    print()
    print("after reopen: %d records" % len(reopened.list()))
    print("stored under %s" % root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

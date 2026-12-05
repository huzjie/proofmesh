"""Replay a recorded trajectory, so real chains of thought drive the runtime.

Format expected (JSONL, one object per line)::

    {"pid": "imp-3", "role": "prover",
     "claim": {"pred": "q", "args": []}, "rule": "mp",
     "premises": ["n001", "n002"]}

Anything that does not parse is *recorded and skipped*, not raised: a
published trajectory is external data, and a runtime that dies on one bad
line is a runtime nobody will point at a real file.  The skip count is
reported so a silent truncation cannot masquerade as a short run.

Ordering is preserved per ``pid``; if the file interleaves problems, the
backend buffers and serves each problem's rows in file order.
"""
import json
import os

from ..core.errors import ConfigError
from .backend import Backend


class TraceBackend(Backend):
    name = "trace"

    def __init__(self, path, strict=False):
        if not os.path.exists(path):
            raise ConfigError("trace file not found: %s" % path)
        self.path = path
        self.strict = strict
        self.rows = {}
        self.skipped = 0
        self._cursor = {}
        self._load()

    def _load(self):
        with open(self.path, "r", encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    self.skipped += 1
                    if self.strict:
                        raise ConfigError("%s:%d not json" % (self.path, lineno))
                    continue
                pid = row.get("pid")
                if not pid:
                    self.skipped += 1
                    continue
                self.rows.setdefault(pid, []).append(row)

    def propose(self, role, problem, state, rng):
        pid = problem.pid
        rows = self.rows.get(pid) or []
        idx = self._cursor.get(pid, 0)
        if idx >= len(rows):
            return {"abstain": True, "reason": "trajectory exhausted for %s" % pid}
        self._cursor[pid] = idx + 1
        row = rows[idx]
        return {
            "claim": row.get("claim"),
            "rule": row.get("rule"),
            "premises": row.get("premises") or [],
            "confidence": row.get("confidence", 0.5),
            "note": row.get("note", "replayed"),
            "role": row.get("role", role),
        }

    def reset(self):
        self._cursor = {}

    def describe(self):
        return {"name": self.name, "path": self.path,
                "problems": len(self.rows), "skipped": self.skipped,
                "rows": sum(len(v) for v in self.rows.values())}

"""A trajectory: the ordered record of what the loop did.

This is the artefact the released work publishes - full chains of thought,
including the failed attempts.  Two design points:

* **failed attempts are kept.**  A trajectory that only contains the successful
  path is a marketing document, not a research record; you cannot audit it and
  you cannot learn from it.
* **each step carries its verdict.**  "What happened" and "was it right" are
  adjacent fields, so a reader never has to reconstruct the judgement.

Serialisation is plain JSON so a trajectory can be diffed, grepped, or fed to
any other tool without this package installed.
"""
from ..core import jsonio


class Step(object):
    __slots__ = ("i", "round", "role", "kind", "payload", "verdict", "cost")

    def __init__(self, i, round_, role, kind, payload, verdict=None, cost=0.0):
        self.i = i
        self.round = round_
        self.role = role
        self.kind = kind
        self.payload = payload
        self.verdict = verdict
        self.cost = float(cost)

    def to_dict(self):
        return {"i": self.i, "round": self.round, "role": self.role,
                "kind": self.kind, "payload": self.payload,
                "verdict": self.verdict, "cost": round(self.cost, 6)}

    def __repr__(self):
        return "<Step %d %s/%s %s>" % (self.i, self.role, self.kind, self.verdict)


class Trajectory(object):
    def __init__(self, pid):
        self.pid = pid
        self.steps = []
        self._i = 0

    def add(self, round_, role, kind, payload, verdict=None, cost=0.0):
        self._i += 1
        step = Step(self._i, round_, role, kind, payload, verdict, cost)
        self.steps.append(step)
        return step

    def __len__(self):
        return len(self.steps)

    def failures(self):
        return [s for s in self.steps if s.verdict and not s.verdict.get("valid", True)]

    def success_path(self):
        return [s for s in self.steps if s.verdict and s.verdict.get("valid")]

    def total_cost(self):
        return round(sum(s.cost for s in self.steps), 6)

    def roles(self):
        counts = {}
        for s in self.steps:
            counts[s.role] = counts.get(s.role, 0) + 1
        return counts

    def to_dict(self):
        return {"pid": self.pid, "steps": [s.to_dict() for s in self.steps],
                "total_cost": self.total_cost(), "roles": self.roles()}

    def dump(self, path):
        jsonio.write(path, self.to_dict())

    def to_jsonl(self):
        """Replay format understood by ``agents.traces.TraceBackend``."""
        rows = []
        for s in self.steps:
            if s.role not in ("prover", "refuter", "repairer"):
                continue
            payload = s.payload or {}
            claim = payload.get("claim")
            if not isinstance(claim, dict):
                continue
            rows.append({
                "pid": self.pid, "role": s.role, "claim": claim,
                "rule": payload.get("rule"),
                "premises": payload.get("premises") or [],
                "confidence": payload.get("confidence", 0.5),
                "note": payload.get("note", ""),
            })
        return "\n".join(jsonio.dump_compact(r) for r in rows)

    def __repr__(self):
        return "<Trajectory %s %d steps>" % (self.pid, len(self.steps))

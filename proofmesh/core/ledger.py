"""An append-only event ledger.

Every run writes one line per event: a prover attempt, a verifier verdict, a
refutation, a repair, an abstention.  The ledger is what makes the control
plane auditable after the fact - you can ask "why did it stop" and get an
answer that is a query over recorded events rather than a guess at what the
code intended.

Design choices worth stealing:

* **timestamp-free by default.**  Events carry a monotonic ``seq`` and an
  optional logical ``tick``, not wall clock.  Two runs with the same seed
  then produce byte-identical ledgers, which is a precondition for asserting
  behaviour in tests.
* **typed bodies.**  Each event has a ``kind`` and a small dict body; unknown
  kinds are allowed (forward compatible) but ``summary`` ignores them.
* **bounded.**  ``max_events`` drops the oldest once exceeded so a runaway
  loop cannot eat memory; the count of drops is itself recorded.
"""
from .errors import SchemaError

KINDS = (
    "run_start", "run_end",
    "frontier_select", "branch", "attempt", "proposal",
    "verify", "refute", "repair", "scale", "accept", "abstain",
    "budget", "note",
)


class Event(object):
    __slots__ = ("seq", "tick", "kind", "body")

    def __init__(self, seq, tick, kind, body):
        self.seq = seq
        self.tick = tick
        self.kind = kind
        self.body = body

    def to_dict(self):
        return {"seq": self.seq, "tick": self.tick,
                "kind": self.kind, "body": dict(self.body)}

    def __repr__(self):
        return "<Event %d %s %s>" % (self.seq, self.kind, self.body)


class Ledger(object):
    """Append-only, queryable, optionally bounded."""

    def __init__(self, max_events=200000):
        self._events = []
        self._by_kind = {}
        self._seq = 0
        self._tick = 0
        self.dropped = 0
        self.max_events = int(max_events)

    # -- writing --------------------------------------------------------
    def tick(self):
        self._tick += 1
        return self._tick

    def record(self, kind, **body):
        if kind not in KINDS:
            # Unknown kinds are permitted but flagged, so a typo shows up in
            # the summary instead of vanishing.
            body = dict(body)
            body.setdefault("_unregistered", True)
        self._seq += 1
        ev = Event(self._seq, self._tick, kind, body)
        self._events.append(ev)
        self._by_kind.setdefault(kind, []).append(ev)
        if self.max_events and len(self._events) > self.max_events:
            self._trim()
        return ev

    def _trim(self):
        keep = self.max_events
        drop = len(self._events) - keep
        if drop <= 0:
            return
        gone = self._events[:drop]
        self._events = self._events[drop:]
        for ev in gone:
            bucket = self._by_kind.get(ev.kind)
            if bucket:
                bucket.pop(0)
        self.dropped += drop

    # -- reading --------------------------------------------------------
    def __len__(self):
        return len(self._events)

    def __iter__(self):
        return iter(self._events)

    def of(self, kind):
        return list(self._by_kind.get(kind, ()))

    def last(self, kind):
        bucket = self._by_kind.get(kind)
        return bucket[-1] if bucket else None

    def slice_ticks(self, lo, hi):
        return [ev for ev in self._events if lo <= ev.tick <= hi]

    # -- analysis -------------------------------------------------------
    def count(self, kind):
        return len(self._by_kind.get(kind, ()))

    def counts(self):
        return dict((k, len(v)) for k, v in self._by_kind.items())

    def summarise(self):
        counts = self.counts()
        return {
            "events": len(self._events),
            "ticks": self._tick,
            "dropped": self.dropped,
            "counts": counts,
            "unregistered": [k for k in counts if k not in KINDS],
        }

    def cost_series(self):
        """Cumulative spend, one point per event that carries a cost."""
        total = 0.0
        series = []
        for ev in self._events:
            cost = ev.body.get("cost")
            if cost is None:
                continue
            total += float(cost)
            series.append((ev.tick, round(total, 6)))
        return series

    # -- persistence ----------------------------------------------------
    def to_list(self):
        return [ev.to_dict() for ev in self._events]

    def dump(self, path):
        from . import jsonio
        jsonio.write(path, {"events": self.to_list(),
                            "summary": self.summarise()})

    @classmethod
    def from_list(cls, rows):
        led = cls(max_events=0)
        for row in rows:
            if not isinstance(row, dict) or "kind" not in row:
                raise SchemaError("bad ledger row: %r" % (row,))
            led._seq = int(row.get("seq", led._seq + 1))
            led._tick = int(row.get("tick", led._tick))
            ev = Event(led._seq, led._tick, row["kind"], dict(row.get("body") or {}))
            led._events.append(ev)
            led._by_kind.setdefault(ev.kind, []).append(ev)
        return led

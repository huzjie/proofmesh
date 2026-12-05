"""In-memory store: for tests, and for the ``--no-store`` fast path.

Sequence numbers still increase so that behaviour matches the filesystem
implementation.  A test that passes against the dict and fails against the
directory is a test that was depending on an implementation detail, and having
both makes that obvious immediately rather than in production.
"""
from .base import Record, Store


class MemoryStore(Store):
    name = "memory"

    def __init__(self):
        self._rows = {}
        self._seq = 0

    def put(self, kind, body, rid=None):
        self._seq += 1
        rid = rid or ("%s-%05d" % (kind, self._seq))
        rec = Record(rid, kind, body, self._seq)
        self._rows[rid] = rec
        return rec

    def get(self, rid):
        return self._rows.get(rid)

    def list(self, kind=None, limit=None):
        rows = [r for r in self._rows.values()
                if kind is None or r.kind == kind]
        rows.sort(key=lambda r: r.seq)
        if limit is not None:
            rows = rows[-limit:]
        return rows

    def delete(self, rid):
        return self._rows.pop(rid, None) is not None

    def clear(self):
        self._rows.clear()
        self._seq = 0

"""What a store must be able to do, and nothing more.

``Record`` is a plain envelope: an id, a kind, a monotonically increasing
sequence number and a JSON-safe body.  The sequence number exists so a listing
can be ordered without trusting filenames or mtimes - both of which lie after a
``git clone`` or a ``docker cp``.
"""
import json


class Record(object):
    __slots__ = ("rid", "kind", "seq", "body")

    def __init__(self, rid, kind, body, seq=0):
        self.rid = rid
        self.kind = kind
        self.body = body
        self.seq = seq

    def to_dict(self):
        return {"rid": self.rid, "kind": self.kind,
                "seq": self.seq, "body": self.body}

    @classmethod
    def from_dict(cls, row):
        return cls(row["rid"], row["kind"], row.get("body") or {},
                   row.get("seq", 0))

    def dumps(self):
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def loads(cls, text):
        return cls.from_dict(json.loads(text))

    def __repr__(self):
        return "<Record %s %s seq=%d>" % (self.kind, self.rid, self.seq)


class Store(object):
    """Abstract base.  Subclasses implement the four verbs."""

    name = "base"

    def put(self, kind, body, rid=None):
        raise NotImplementedError

    def get(self, rid):
        raise NotImplementedError

    def list(self, kind=None, limit=None):
        raise NotImplementedError

    def delete(self, rid):
        raise NotImplementedError

    def count(self, kind=None):
        return len(self.list(kind=kind))

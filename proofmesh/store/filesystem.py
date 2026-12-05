"""Directory-of-JSON store: one file per record, atomic writes.

Two details matter more than they look:

* **Atomic replace.**  Writing to a temp file in the same directory and then
  ``os.replace`` means a killed process never leaves a half-written record that
  later fails to parse.  Writing in place does, and it always happens on the
  run you cared about.
* **Sequence from a counter file.**  Taking the next number from the highest
  existing filename is a read-modify-write race.  A small counter file, also
  replaced atomically, is not.
"""
import errno
import json
import os
import tempfile

from .base import Record, Store


class FileStore(Store):
    name = "filesystem"

    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self._counter_path = os.path.join(self.root, ".seq")

    # -- sequence -------------------------------------------------------
    def _next_seq(self):
        current = 0
        try:
            with open(self._counter_path, "r", encoding="utf-8") as fh:
                current = int(fh.read().strip() or "0")
        except (IOError, OSError, ValueError):
            current = len(os.listdir(self.root))
        self._write_atomic(self._counter_path, str(current + 1))
        return current + 1

    def _write_atomic(self, path, text):
        directory = os.path.dirname(path) or "."
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- verbs ----------------------------------------------------------
    def put(self, kind, body, rid=None):
        seq = self._next_seq()
        rid = rid or ("%s-%05d" % (kind, seq))
        rec = Record(rid, kind, body, seq)
        self._write_atomic(self._path(rid), rec.dumps())
        return rec

    def get(self, rid):
        path = self._path(rid)
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as fh:
            return Record.loads(fh.read())

    def list(self, kind=None, limit=None):
        rows = []
        for name in sorted(os.listdir(self.root)):
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(self.root, name), "r",
                          encoding="utf-8") as fh:
                    rec = Record.loads(fh.read())
            except (ValueError, IOError, OSError):
                # A corrupt record is skipped, not fatal: losing one run must
                # not make the whole store unreadable.
                continue
            if kind is None or rec.kind == kind:
                rows.append(rec)
        rows.sort(key=lambda r: r.seq)
        if limit is not None:
            rows = rows[-limit:]
        return rows

    def delete(self, rid):
        path = self._path(rid)
        try:
            os.unlink(path)
            return True
        except OSError as exc:
            if exc.errno == errno.ENOENT:
                return False
            raise

    def _path(self, rid):
        safe = "".join(ch for ch in rid if ch.isalnum() or ch in "-_.")
        if not safe:
            raise ValueError("unusable record id %r" % (rid,))
        return os.path.join(self.root, safe + ".json")

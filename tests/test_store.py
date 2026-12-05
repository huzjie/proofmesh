"""Both stores must behave identically.  That is the whole contract."""
import os
import shutil
import tempfile
import unittest

from tests.helpers import *                        # noqa: F401,F403
from proofmesh.store.factory import open_store
from proofmesh.store.filesystem import FileStore
from proofmesh.store.memory import MemoryStore


class StoreContract(object):
    """Mixin: run against either implementation."""

    def make(self):
        raise NotImplementedError

    def setUp(self):
        self.store = self.make()

    def test_put_and_get(self):
        rec = self.store.put("run", {"pid": "x"})
        self.assertEqual(self.store.get(rec.rid).body["pid"], "x")

    def test_get_missing_is_none(self):
        self.assertIsNone(self.store.get("nope"))

    def test_list_by_kind(self):
        self.store.put("run", {})
        self.store.put("bench", {})
        self.assertEqual(len(self.store.list(kind="run")), 1)

    def test_list_is_ordered_by_seq(self):
        ids = [self.store.put("run", {"i": i}).rid for i in range(4)]
        listed = [r.rid for r in self.store.list(kind="run")]
        self.assertEqual(listed, ids)

    def test_limit_takes_newest(self):
        for i in range(5):
            self.store.put("run", {"i": i})
        rows = self.store.list(kind="run", limit=2)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1].body["i"], 4)

    def test_delete(self):
        rec = self.store.put("run", {})
        self.assertTrue(self.store.delete(rec.rid))
        self.assertIsNone(self.store.get(rec.rid))

    def test_delete_missing_is_false(self):
        self.assertFalse(self.store.delete("nope"))

    def test_explicit_rid(self):
        self.store.put("run", {"a": 1}, rid="fixed")
        self.assertEqual(self.store.get("fixed").body["a"], 1)


class TestMemoryStore(StoreContract, unittest.TestCase):
    def make(self):
        return MemoryStore()


class TestFileStore(StoreContract, unittest.TestCase):
    def make(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        return FileStore(self.root)

    def test_survives_reopen(self):
        rec = self.store.put("run", {"pid": "keep"})
        reopened = FileStore(self.root)
        self.assertEqual(reopened.get(rec.rid).body["pid"], "keep")

    def test_corrupt_file_is_skipped(self):
        self.store.put("run", {"ok": True})
        with open(os.path.join(self.root, "broken.json"), "w",
                  encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertEqual(len(self.store.list(kind="run")), 1)


class TestFactory(unittest.TestCase):
    def test_memory(self):
        self.assertIsInstance(open_store("memory"), MemoryStore)

    def test_filesystem_requires_root(self):
        with self.assertRaises(Exception):
            open_store("filesystem")

    def test_unknown_kind_raises(self):
        with self.assertRaises(Exception):
            open_store("redis")


if __name__ == "__main__":
    unittest.main()

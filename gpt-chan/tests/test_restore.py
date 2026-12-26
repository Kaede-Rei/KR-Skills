"""First-run restore tests. All stores and remote responses are in memory."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "memory"))
import cloud
from store import migrate, validate


def empty():
    return dict(schema_version=2, revision=0, records=[], tombstones={})


def sample():
    record = dict(id="sample", title="Fixture", tags=[], text="example", source="test",
                  created_at="2025-01-01", updated_at="2025-01-02", version=1)
    data = dict(schema_version=1, revision=1, records=[record])
    migrate(data)
    data["tombstones"]["old"] = "a" * 32
    return cloud.snapshot(data)


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.backend = Mock(spec=["read", "write", "account"], account="example")
        self.backend.write.side_effect = AssertionError("restore must never upload")
        self.addCleanup(self.backend.write.assert_not_called)
        self.doc = sample()
        self.backend.read.return_value = (self.doc, "rev1")

    def test_restore_sets_merge_base_and_retains_deletions(self):
        data = empty()
        self.assertEqual(cloud.restore(data, self.backend),
                         dict(status="restored", remote_rev="rev1", count=1))
        self.backend.read.assert_called_once_with()
        validate(data)
        self.assertEqual(data["revision"], 0)
        self.assertEqual(cloud.snapshot(data), self.doc)
        self.assertEqual(data["_sync"], dict(account="example", rev="rev1", base={
            "sample": cloud.digest(self.doc["records"][0]), "old": cloud.digest("a" * 32)}))
        self.assertIsNot(data["records"][0], self.doc["records"][0])
        self.assertEqual(cloud.synchronize(data, self.backend)["status"], "synced")

    def test_local_history_rejected_before_read(self):
        for data in (dict(empty(), records=self.doc["records"]),
                     dict(empty(), tombstones=self.doc["tombstones"]),
                     dict(empty(), _sync=dict(account="example", rev="rev1", base={})),
                     dict(empty(), _sync={}), dict(schema_version=1, revision=0, records=[])):
            with self.subTest(data=data):
                self.assert_rejected(data)
        self.backend.read.assert_not_called()

    def test_missing_or_invalid_snapshot_never_creates_remote(self):
        for doc, rev in ((None, None), (self.doc, ""), (self.doc, None), ([], "r"),
                         (dict(self.doc, schema_version=1), "r"), (dict(self.doc, _sync={}), "r"),
                         (dict(self.doc, records=[{}]), "r"),
                         (dict(self.doc, tombstones={"sample": "b" * 32}), "r")):
            with self.subTest(doc=doc, rev=rev):
                self.backend.read.return_value = (doc, rev)
                self.assert_rejected(empty())

    def test_read_and_binding_failures_leave_data_unchanged(self):
        self.backend.account = ""
        self.assert_rejected(empty())
        self.backend.account = "example"
        self.backend.read.side_effect = OSError("offline")
        self.assert_rejected(empty())

    def assert_rejected(self, data):
        before = deepcopy(data)
        with self.assertRaises((cloud.SyncError, ValueError, OSError)):
            cloud.restore(data, self.backend)
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()

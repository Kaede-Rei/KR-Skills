"""Checks persistence, concurrent writers and safe failure using synthetic data."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[1] / "memory" / "memory.py"
sys.path.insert(0, str(TOOL.parent))
import cloud
import memory
from store import read_store, atomic_write


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="memory-check-")
        self.store = Path(self.temp.name) / "records.json"
        self.addCleanup(self.temp.cleanup)
        self.enterContext(patch.dict(os.environ, CODEX_HOME=self.temp.name))

    def run_cli(self, *args, success=True):
        result = subprocess.run([sys.executable, str(TOOL), "--store", str(self.store), *args],
                                capture_output=True, encoding="utf-8", timeout=25)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        return result

    def remember(self, record_id, text):
        return self.run_cli("remember", record_id, "--title", "中文记忆",
                            "--text", text, "--source", "隔离验证；非真实用户资料", "--tag", "英语")

    def test_persist_search_correct_and_forget(self):
        self.remember("preference", "旧内容：IELTS 6.5")
        hits = self.run_cli("search", "ielts")
        self.assertEqual(len(hits["matches"]), 1)
        self.assertEqual(self.run_cli("search", "没有这个关键词")["matches"], [])
        result = self.remember("preference", "新内容：IELTS 7.0")
        self.assertEqual(result["version"], 2)
        self.assertEqual(len(self.run_cli("list")["records"]), 1)
        self.assertEqual(self.run_cli("show", "preference")["text"], "新内容：IELTS 7.0")
        self.assertNotIn("旧内容", self.store.read_text(encoding="utf-8"))
        self.run_cli("forget", "preference")
        self.assertEqual(self.run_cli("list")["records"], [])
        self.assertNotIn("IELTS", self.store.read_text(encoding="utf-8"))
        self.assertEqual(list(self.store.parent.glob(".memory-*.tmp")), [])

    def test_simultaneous_chats_keep_all_records(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda n: self.remember(f"item-{n}", f"并发内容 {n}"), range(16)))
        records = self.run_cli("list")["records"]
        self.assertEqual({r["id"] for r in records}, {f"item-{n}" for n in range(16)})
        self.assertEqual(json.loads(self.store.read_text(encoding="utf-8"))["revision"], 16)

    def test_bad_input_never_replaces_existing_data(self):
        self.remember("preference", "有效内容")
        before = self.store.read_bytes()
        self.run_cli("remember", "invalid/id", "--title", "标题", "--text", "内容",
                     "--source", "来源", success=False)
        self.run_cli("remember", "preference", "--title", "标题", "--text", "内容",
                     success=False)
        self.run_cli("forget", "absent", success=False)
        self.assertEqual(self.store.read_bytes(), before)
        for corrupt in (b"{", b"[]", b'{"schema_version":1,"revision":0,"records":[{}]}'):
            self.store.write_bytes(corrupt)
            self.run_cli("remember", "test", "--title", "标题", "--text", "内容",
                         "--source", "来源", success=False)
            self.assertEqual(self.store.read_bytes(), corrupt)

    def test_migrate_and_no_reinforcement_on_read(self):
        old = dict(id="archive", title="公开样本", tags=["观测"], text="雨声",
                   source="synthetic", created_at="2019-01-01", updated_at="2020-01-01", version=4)
        atomic_write(self.store, {"schema_version": 1, "records": [old], "revision": 8})
        self.assertTrue(self.run_cli("migrate")["migrated"])
        before = self.store.read_bytes()
        self.assertFalse(self.run_cli("migrate")["migrated"])
        row = self.run_cli("show", "archive")
        self.assertEqual({k: row[k] for k in old}, old)
        self.assertFalse(self.run_cli("recall", "--at", "2030-01-01T00:00:00Z")["matches"])
        hit = self.run_cli("recall", "雨声", "--at", "2030-01-01T00:00:00Z")["matches"][0]
        self.assertEqual(hit["id"], "archive")
        self.assertNotIn("text", hit)
        self.assertEqual(self.store.read_bytes(), before)
        self.assertTrue(self.run_cli("reinforce", "archive")["reinforced"])
        self.assertFalse(self.run_cli("reinforce", "archive")["reinforced"])
        self.assertEqual(self.run_cli("show", "archive")["half_life_days"], 96)

    def test_curve_and_association(self):
        from recall import metrics, promote
        from observatory import timestamp
        r = dict(updated_at="2024-01-01")
        promote(r)
        m = metrics(r, timestamp("2024-03-01T00:00:00Z"))
        self.assertEqual(m["detail"], .5)
        self.assertAlmostEqual(m["gist_retention"], 2**(-1/3), places=5)
        self.remember("one", "练习笔记")
        self.run_cli("remember", "two", "--title", "海岛", "--text", "潮汐和月亮",
                     "--source", "虚构", "--link", "one", "--kind", "core")
        matches = self.run_cli("recall", "潮汐", "--at", "2080-01-01T00:00:00Z")["matches"]
        self.assertTrue(matches[0]["protected"])
        self.assertEqual(matches[0]["detail"], 1)
        self.assertEqual(matches[1]["via"], "two")

    def test_offline_write_is_recoverable(self):
        from unittest.mock import patch
        atomic_write(cloud.profile(self.store), {"auto": True})
        with patch.object(cloud, "Dropbox", side_effect=OSError("offline")):
            a = memory.parser().parse_args(["--store", str(self.store), "remember", "note",
                                            "--title", "a", "--text", "b", "--source", "c"])
            self.assertEqual(memory.run(a)["sync"]["status"], "pending")
        self.assertEqual(self.run_cli("--offline", "show", "note")["text"], "b")
        self.assertFalse(self.run_cli("pause")["auto"])

    def test_merge_two_devices(self):
        remote = FakeRemote()
        self.remember("one", "shared")
        a = read_store(self.store)
        b = empty()
        cloud.synchronize(a, remote)
        cloud.synchronize(b, remote)
        self.assertEqual(a["records"], b["records"])
        add(a, "two", "Windows")
        add(b, "three", "Linux")
        cloud.synchronize(b, remote)
        cloud.synchronize(a, remote)
        cloud.synchronize(b, remote)
        self.assertEqual(cloud.snapshot(a), cloud.snapshot(b))
        self.assertEqual(a['_sync'], b['_sync'])
        self.assertEqual(len(b["records"]), 3)
        add(a, "one", "local edit")
        add(b, "one", "remote edit")
        cloud.synchronize(b, remote)
        snapshot = json.dumps(a)
        result = cloud.synchronize(a, remote)
        self.assertEqual(result["ids"], ["one"])
        self.assertEqual(json.dumps(a), snapshot)
        self.assertNotIn("local edit", json.dumps(remote.doc))
        with self.assertRaises(cloud.SyncError):
            cloud.synchronize(a, remote, {"one": "remote"}, "stale")
        cloud.synchronize(a, remote, {"one": "remote"}, result["remote_rev"])
        self.assertEqual(cloud.snapshot(a), cloud.snapshot(b))
        self.assertEqual(a['_sync'], b['_sync'])
        self.assertNotIn("shared", json.dumps(a))

    def test_forget_survives_offline_and_race(self):
        remote = FakeRemote()
        a, b = empty(), empty()
        add(a, "example", "private old body")
        remote.race = True
        cloud.synchronize(a, remote)
        cloud.synchronize(b, remote)
        memory.modify(a, memory.parser().parse_args(["forget", "example"]))
        cloud.synchronize(a, remote)
        self.assertNotIn("private old body", json.dumps(remote.doc))
        cloud.synchronize(b, remote)
        self.assertNotIn("private old body", json.dumps(b))
        self.assertIn("example", b["tombstones"])
        remote.rev = None
        with self.assertRaises(cloud.SyncError):
            cloud.synchronize(b, remote)

    def test_invalid_remote_and_account(self):
        remote = FakeRemote()
        local = empty()
        cloud.synchronize(local, remote)
        remote.doc["records"] = [{}]
        with self.assertRaises(ValueError):
            cloud.synchronize(local, remote)
        remote.account = "other"
        with self.assertRaises(cloud.SyncError):
            cloud.synchronize(local, remote)

    def test_sync_via_cli_and_auto_refresh(self):
        from unittest.mock import patch
        client = FakeRemote()
        other = self.store.with_name("other.json")
        for path in (self.store, other):
            atomic_write(cloud.profile(path), {"auto": False})
        def cli(path, *args):
            return memory.run(memory.parser().parse_args(["--store", str(path), *args]))
        self.remember("entry", "hold")
        with patch.object(cloud, "Dropbox", return_value=client):
            for path in (self.store, other):
                self.assertTrue(cli(path, "sync", "--enable-auto")["auto"])
            self.assertEqual(cli(other, "show", "entry")["text"], "hold")
            cli(other, "--offline", "remember", "entry", "--text", "offline note",
                "--title", "updated", "--source", "demo")
            cli(self.store, "forget", "entry")
            report = cli(other, "sync")
            self.assertEqual(report["ids"], ["entry"])
            review = cli(other, "sync", "--inspect", "entry")
            self.assertEqual(review["local"]["text"], "offline note")
            self.assertIsInstance(review["remote"], str)
            cli(other, "sync", "--resolve", "entry=remote", "--rev", review["remote_rev"])
            self.assertNotIn("offline note", other.read_text("utf8"))
            self.assertEqual(cli(other, "list")["records"], [])

    def test_mock_authorization_never_writes_tokens(self):
        from unittest.mock import MagicMock, patch
        try:
            import dropbox
        except ImportError:
            self.skipTest("optional Dropbox SDK")
        fake = MagicMock()
        fake.finish.return_value = dropbox.oauth.OAuth2FlowNoRedirectResult(
            "mock_access", "dbid:demo", None, "mock_refresh", None, [])
        with patch.object(sys.stdin, "isatty", return_value=True), patch("cloud.vault") as keys, \
                patch("cloud.getpass.getpass", return_value="mock_code"), patch("builtins.print"), \
                patch("dropbox.DropboxOAuth2FlowNoRedirect", return_value=fake) as oauth:
            info = cloud.connect("demo", self.store, None)
            self.assertTrue(oauth.call_args.kwargs["use_pkce"])
            self.assertFalse(info["uploaded"])
            keys.return_value.set_password.assert_called_once()
            self.assertNotIn("mock_", cloud.profile(self.store).read_text("utf8"))

    def test_real_sdk_parameters_without_network(self):
        from unittest.mock import MagicMock
        try:
            import dropbox
        except ImportError:
            self.skipTest("optional Dropbox SDK")
        backend = cloud.Dropbox.__new__(cloud.Dropbox)
        backend.sdk, backend.client = dropbox, MagicMock()
        rev = "0123456789abc"
        backend.client.files_upload.return_value.rev = rev
        self.assertEqual(backend.write(empty(), None), rev)
        self.assertTrue(backend.client.files_upload.call_args.kwargs["mode"].is_add())
        backend.write(empty(), rev)
        opts = backend.client.files_upload.call_args.kwargs
        self.assertEqual(opts["mode"].get_update(), rev)
        self.assertTrue(opts["strict_conflict"])
        self.assertFalse(opts["autorename"])
        missing = dropbox.files.DownloadError.path(dropbox.files.LookupError.not_found)
        backend.client.files_download.side_effect = dropbox.exceptions.ApiError("mock", missing, None, None)
        self.assertEqual(backend.read(), (None, None))
        reason = dropbox.files.WriteError.conflict(dropbox.files.WriteConflictError.file)
        conflict = dropbox.files.UploadError.path(dropbox.files.UploadWriteFailed(reason, "test"))
        backend.client.files_upload.side_effect = dropbox.exceptions.ApiError("mock", conflict, None, None)
        with self.assertRaises(cloud.Changed):
            backend.write(empty(), rev)
        backend.client.files_download.side_effect = None
        meta, response = MagicMock(), MagicMock()
        response.content = json.dumps(empty()).encode()
        meta.rev, meta.size = rev, len(response.content)
        backend.client.files_download.return_value = (meta, response)
        self.assertEqual(backend.read(), (empty(), rev))


class FakeRemote:
    account = "synthetic"
    rev = None
    doc = None
    race = False

    def read(self):
        return json.loads(json.dumps(self.doc)), self.rev

    def write(self, doc, rev):
        if self.race:
            self.race = False
            raise cloud.Changed
        assert self.rev == rev
        self.doc = json.loads(json.dumps(doc))
        self.rev = str(int(rev or 0)+1)
        return self.rev


def empty():
    return {"schema_version": 2, "revision": 0, "tombstones": {}, "records": []}


def add(doc, key, text):
    memory.modify(doc, memory.parser().parse_args(["remember", key, "--text", text,
                                                  "--title", "fixture", "--source", "test"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)

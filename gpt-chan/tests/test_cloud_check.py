"""CLI checks with temporary stores, a fake keyring, SDK and browser."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "memory"))
import cloud
import memory
from formation import extract, observe
from store import atomic_write, migrate

CONFIG = dict(app_key="sample", account="sample/dbid:private", auto=True)
AUTH = SimpleNamespace(account_id="dbid:private", refresh_token="private-refresh")


def sample():
    item = dict(id="example", version=1, title="private title", text="private note", tags=[],
                created_at="2026-01-01", updated_at="2026-01-01", source="private source")
    data = dict(schema_version=1, revision=3, records=[item])
    migrate(data)
    observe(data, extract("我喜欢黑咖啡"), "example", datetime(2026, 1, 2, tzinfo=timezone.utc))
    data["tombstones"]["removed"] = "a" * 32
    return data


class CloudCheckTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(temp).resolve() / "fresh" / "memory.json"
        self.cfg = cloud.profile(self.path)
        self.keys = self.enterContext(patch.object(cloud, "vault")).return_value
        self.keys.get_password.return_value = AUTH.refresh_token
        self.client = Mock()
        self.sdk = SimpleNamespace(Dropbox=Mock(return_value=self.client),
                                   exceptions=SimpleNamespace(ApiError=LookupError))
        self.authorize = Mock(return_value=AUTH)
        browser = SimpleNamespace(authorize=self.authorize, BrowserAuthError=RuntimeError)
        self.enterContext(patch.dict(sys.modules, dropbox=self.sdk, browser_auth=browser))
        self.enterContext(patch.object(sys.stdin, "isatty", return_value=False))
        sync = self.enterContext(patch.object(cloud, "synchronize", side_effect=AssertionError))
        self.addCleanup(sync.assert_not_called)
        self.addCleanup(self.client.files_upload.assert_not_called)

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        argv = ["memory.py", "--store", str(self.path), *args]
        with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            if code:
                with self.assertRaises(SystemExit) as raised:
                    memory.main()
                self.assertEqual(raised.exception.code, code)
            else:
                memory.main()
        self.assertEqual(err.getvalue(), "")
        if "cloud-status" in args or "connect" in args:
            self.assertNotIn("private", out.getvalue())
        return json.loads(out.getvalue())

    def test_fresh_install_does_not_create_any_files_or_read_a_legacy_store(self):
        status = self.cli("status")
        self.assertFalse(status["store_exists"] or status["has_sync_state"] or status["connected"])
        self.assertEqual(status["tombstones"], 0)
        with patch.object(cloud, "read_store") as read:
            self.assertEqual(self.cli("cloud-status", code=1), {"status": "not_connected"})
            read.assert_not_called()
        self.assertFalse(self.path.parent.exists())
        self.keys.get_password.assert_not_called()
        self.sdk.Dropbox.assert_not_called()

    def test_status_is_local_and_check_reads_only_one_file_with_read_scope(self):
        data = sample()
        data["_sync"] = dict(account=CONFIG["account"], base={}, rev="before")
        atomic_write(self.path, data)
        atomic_write(self.cfg, CONFIG)
        before = {p: p.read_bytes() for p in self.path.parent.iterdir()}
        status = self.cli("status")
        for key in ("store_exists", "has_sync_state", "connected", "auto"):
            self.assertTrue(status[key])
        for key in ("count", "candidates", "tombstones"):
            self.assertEqual(status[key], 1)
        self.assertEqual(status["last_rev"], "before")
        self.assertEqual(self.cli("--offline", "cloud-status", code=1), {"status": "offline"})
        self.sdk.Dropbox.assert_not_called()
        self.keys.get_password.assert_not_called()
        response = MagicMock(content=json.dumps(cloud.snapshot(data)).encode())
        self.client.files_download.return_value = (SimpleNamespace(size=len(response.content), rev="r2"), response)
        self.assertEqual(self.cli("cloud-status"), dict(status="valid", schema=2, remote_rev="r2",
                                                       count=1, candidates=1, tombstones=1))
        self.assertEqual(self.sdk.Dropbox.call_args.kwargs["scope"], ["files.content.read"])
        self.assertEqual(self.client.method_calls, [call.files_download("/gpt-chan-v2.json")])
        self.keys.set_password.assert_not_called()
        self.assertEqual(before, {p: p.read_bytes() for p in self.path.parent.iterdir()})

    def test_missing_and_malformed_snapshots_are_distinct(self):
        atomic_write(self.cfg, CONFIG)
        with patch.object(cloud.Dropbox, "read") as read:
            read.return_value = (None, None)
            self.assertEqual(self.cli("cloud-status"), {"status": "missing"})
            doc = cloud.snapshot(sample())
            read.return_value = (doc, "r")
            self.assertEqual(self.cli("cloud-status")["status"], "valid")
            for payload in ((doc, None), (dict(doc, revision=2), "r"), (dict(doc, records=[{}]), "r"),
                            (dict(doc, schema_version=1), "r"), (dict(doc, tombstones=[]), "r")):
                read.return_value = payload
                self.assertEqual(self.cli("cloud-status", code=1), {"status": "invalid_snapshot"})
        self.client.files_download.return_value = (SimpleNamespace(size=8, rev="r"),
                                                   MagicMock(content=b"{private"))
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "invalid_snapshot"})
        self.assertEqual(list(self.path.parent.iterdir()), [self.cfg])

    def test_binding_and_local_format_checked_before_network(self):
        for cfg, reason in (({}, "invalid_config"), (dict(CONFIG, app_key="other"), "account_mismatch")):
            atomic_write(self.cfg, cfg)
            self.assertEqual(self.cli("cloud-status", code=1), {"status": reason})
        atomic_write(self.cfg, CONFIG)
        atomic_write(self.path, {})
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "invalid_store"})
        atomic_write(self.path, dict(sample(), _sync=dict(account="other", base={}, rev="r")))
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "account_mismatch"})
        self.keys.get_password.assert_not_called()
        self.sdk.Dropbox.assert_not_called()

    def test_errors_are_sanitized_and_never_reported_as_missing(self):
        atomic_write(self.cfg, CONFIG)
        self.keys.get_password.return_value = None
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "credential_error"})
        self.keys.get_password.return_value = AUTH.refresh_token
        self.keys.get_password.side_effect = OSError("private")
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "credential_error"})
        self.keys.get_password.side_effect = ImportError("private")
        self.assertEqual(self.cli("cloud-status", code=1), {"status": "dependency_error"})
        self.keys.get_password.side_effect = None
        unauthorized = RuntimeError("private")
        unauthorized.status_code = 401
        for exc, reason in ((unauthorized, "credential_error"), (OSError("private"), "network_error"),
                            (RuntimeError("private"), "check_failed")):
            self.client.files_download.side_effect = exc
            self.assertEqual(self.cli("cloud-status", code=1), {"status": reason})

    def test_browser_connect_non_tty_locks_only_after_approval(self):
        def approve(*args):
            self.assertFalse(self.path.parent.exists())
            return AUTH
        self.authorize.side_effect = approve
        self.assertEqual(self.cli("connect", "--browser", "--app-key", "sample"),
                         dict(status="connected", auto=False, uploaded=False))
        self.authorize.assert_called_once_with("sample", cloud.SCOPES)
        self.keys.set_password.assert_called_once_with(cloud.SERVICE, CONFIG["account"], AUTH.refresh_token)
        self.assertEqual(json.loads(self.cfg.read_text("utf8")), dict(CONFIG, auto=False))
        self.assertFalse(self.path.exists())

    def test_browser_connect_rechecks_profile_and_store_before_saving(self):
        for changed in ("profile", "store"):
            def race(*args):
                if changed == "profile":
                    atomic_write(self.cfg, dict(CONFIG, account="sample/other"))
                else:
                    atomic_write(self.path, dict(sample(), _sync=dict(account="other", base={}, rev="r")))
                return AUTH
            self.authorize.side_effect = race
            with self.assertRaises(cloud.SyncError):
                cloud.connect("sample", self.path, None, browser=True)
            self.keys.set_password.assert_not_called()
            if changed == "profile":
                self.assertEqual(json.loads(self.cfg.read_text("utf8"))["account"], "sample/other")
                self.cfg.unlink()
            else:
                self.assertFalse(self.cfg.exists())

    def test_browser_flag_does_not_bypass_input_checks(self):
        with self.assertRaises(cloud.SyncError):
            cloud.connect("bad/key", self.path, None, browser=True)
        with self.assertRaises(cloud.SyncError):
            cloud.connect("sample", self.path, None)
        self.authorize.assert_not_called()
        self.keys.set_password.assert_not_called()

    def test_rejected_or_wrong_account_never_replaces_credentials(self):
        self.authorize.side_effect = RuntimeError("cancelled")
        with self.assertRaisesRegex(cloud.SyncError, "cancelled"):
            cloud.connect("sample", self.path, None, browser=True)
        self.authorize.side_effect = None
        atomic_write(self.cfg, dict(CONFIG, account="sample/other"))
        with self.assertRaises(cloud.SyncError):
            cloud.connect("sample", self.path, None, browser=True)
        self.assertEqual(json.loads(self.cfg.read_text("utf8"))["account"], "sample/other")
        self.keys.set_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""Loopback-only OAuth checks. Browser, provider and user account are simulated."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "memory"))
import browser_auth as auth


class BrowserAuthTests(unittest.TestCase):
    def setUp(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.host = f"localhost:{self.port}"
        self.path = "/dropbox/complete"
        self.redirect = "http://" + self.host + self.path
        self.fake_flow = Mock()
        self.fake_flow.start.return_value = "https://www.dropbox.com/oauth2/authorize?state=only-test"
        self.result = SimpleNamespace(refresh_token="private-refresh", account_id="private-account")
        self.fake_flow.finish.return_value = self.result
        self.factory = Mock(return_value=self.fake_flow)
        self.enterContext(patch.dict(sys.modules, {"dropbox": SimpleNamespace(
            DropboxOAuth2Flow=self.factory)}))
        self.enterContext(patch.object(auth, "REDIRECT_URI", self.redirect))
        self.launch = self.enterContext(patch.object(auth.webbrowser, "open"))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.errors = self.enterContext(redirect_stderr(StringIO()))
        self.pool = self.enterContext(ThreadPoolExecutor(1))

    def request(self, path, host=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            conn.request("GET", path, headers={"Host": host or self.host})
            response = conn.getresponse()
            body = response.read().decode()
            self.assertNotIn("private-", body)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertEqual(response.getheader("Referrer-Policy"), "no-referrer")
            return response.status, response.getheader("Location"), body
        finally:
            conn.close()

    def exercise(self, callback):
        jobs = []
        self.launch.side_effect = lambda url: jobs.append(self.pool.submit(callback, url))
        try:
            return auth.authorize("test-key", ["files.content.read"], timeout=3)
        finally:
            for job in jobs:
                job.result(timeout=4)
            self.assertNotIn("private-", self.output.getvalue() + self.errors.getvalue())
            self.assertEqual(self.errors.getvalue(), "")

    def complete(self, query):
        status, location, _ = self.request(self.path + "?" + query)
        self.assertEqual(status, 303)
        self.assertEqual(location, "/dropbox/done")
        status, _, body = self.request(location)
        self.assertEqual(status, 200)
        return body

    def test_pkce_and_invalid_callbacks(self):
        def callback(url):
            self.assertEqual(url, self.fake_flow.start.return_value)
            path = self.path + "?code=private-code&state=only-test"
            self.assertEqual(self.request(path, "other.example")[0], 400)
            self.assertEqual(self.request("/other?code=private-code")[0], 404)
            for query in ("code=private-code", "state=only-test", "code=private-code&state=false",
                          "code=private-code&state=only-test%7Cother",
                          "state=only-test&code=private-code&code=private-code",
                          "state=only-test&code=private-code&error=private-error"):
                self.assertEqual(self.request(self.path + "?" + query)[0], 400)
            self.fake_flow.finish.assert_not_called()
            self.assertIn("返回终端", self.complete("code=private-code&state=only-test"))
        self.assertIs(self.exercise(callback), self.result)
        self.factory.assert_called_once_with("test-key", self.redirect, {}, "gpt-chan-dropbox",
                                             use_pkce=True, token_access_type="offline",
                                             scope=["files.content.read"], timeout=20)
        self.fake_flow.finish.assert_called_once_with({"code": "private-code", "state": "only-test"})
        with socket.socket() as probe:
            probe.settimeout(.1)
            self.assertNotEqual(probe.connect_ex(("127.0.0.1", self.port)), 0)

    def test_access_denied_and_provider_failure_redacted(self):
        self.fake_flow.finish.side_effect = ValueError("private-message")
        for field, expected in [("error=access_denied&error_description=private-message", "取消"),
                                ("code=private-code", "未完成")]:
            with self.assertRaisesRegex(auth.BrowserAuthError, expected) as caught:
                self.exercise(lambda _: self.complete("state=only-test&" + field))
            self.assertNotIn("private-", str(caught.exception))

    def test_missing_offline_token_never_succeeds(self):
        self.result.refresh_token = None
        with self.assertRaisesRegex(auth.BrowserAuthError, "未完成"):
            self.exercise(lambda _: self.complete("state=only-test&code=private-code"))

    def test_timeout_and_browser_fallback(self):
        self.launch.side_effect = OSError("private-browser-error")
        with self.assertRaisesRegex(auth.BrowserAuthError, "超时"):
            auth.authorize("demo", ["test"], timeout=.05)
        self.assertIn(self.fake_flow.start.return_value, self.output.getvalue())
        self.assertNotIn("private-", self.output.getvalue() + self.errors.getvalue())
        self.fake_flow.finish.assert_not_called()

    def test_busy_port_never_opens_browser(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", self.port))
            busy.listen()
            with self.assertRaisesRegex(auth.BrowserAuthError, "端口"):
                auth.authorize("demo", ["test"], timeout=.05)
        self.launch.assert_not_called()
        self.assertEqual(self.output.getvalue(), "")

    def test_bad_sdk_origin_never_opens_browser(self):
        self.fake_flow.start.return_value = "http://example.org/?state=private-state"
        with self.assertRaisesRegex(auth.BrowserAuthError, "链接"):
            auth.authorize("demo", ["test"], timeout=.05)
        self.launch.assert_not_called()
        self.assertEqual(self.output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()

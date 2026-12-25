"""Offline tests. No desktop app, real profile, shell, or network required."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sp
import sp_local


class DesktopTests(unittest.TestCase):
    def test_profiles(self):
        home = Path.cwd()
        profiles = sp_local.profile_dirs
        self.assertEqual(profiles("win32", {"APPDATA": str(home)}, home), [home / "superProductivity"])
        self.assertEqual(profiles("linux", {}, home), [
            home / ".config/superProductivity",
            home / ".var/app/com.super_productivity.SuperProductivity/config/superProductivity",
            home / "snap/superproductivity/common/.config/superProductivity",
        ])
        self.assertEqual(profiles("linux", {"XDG_CONFIG_HOME": str(home)}, home)[0], home / "superProductivity")
        self.assertEqual(profiles("linux", {"SP_DATA_DIR": str(home)}, home), [home])
        with self.assertRaises(sp.SPError):
            profiles("linux", {"SP_DATA_DIR": "relative"}, home)

    def test_linux_owner_requires_matching_uid_exe_and_socket(self):
        proc = Mock()
        listener = f"{int.from_bytes(bytes([127, 0, 0, 1]), sys.byteorder):08X}:0F24"
        tcp = Mock()
        tcp.read_text.return_value = f"header\n0: {listener} 0 0A 0 0 0 123 0 8899\n"
        proc.__truediv__ = Mock(return_value=tcp)
        pid = Mock()
        folder = Mock()
        folder.readlink.return_value = Path("/opt/superProductivity/superproductivity")
        folder.iterdir.return_value = ["fd"]
        pid.__truediv__ = Mock(return_value=folder)
        proc.glob.return_value = [pid]
        with patch.object(sp_local.os, "readlink", return_value="socket:[8899]") as link:
            self.assertTrue(sp_local.linux_owner(proc, 123))
            self.assertFalse(sp_local.linux_owner(proc, 456))
            link.return_value = "socket:[1]"
            self.assertFalse(sp_local.linux_owner(proc, 123))
            link.return_value = "socket:[8899]"
            folder.readlink.return_value = Path("/opt/other")
            self.assertFalse(sp_local.linux_owner(proc, 123))

    def test_unrecognized_listener_never_gets_credentials(self):
        client = sp_local.Client()
        client.conn = Mock(sock=None)
        with patch.object(sp_local, "check_owner", side_effect=sp.SPError("OWNER", "")), \
                patch.object(sp_local, "read_token") as secret:
            with self.assertRaises(sp.SPError):
                client.request("/status")
            secret.assert_not_called()
            client.conn.request.assert_not_called()

    def test_untrusted_api_errors_are_not_echoed(self):
        client = sp_local.Client()
        client.conn = Mock()
        r = client.conn.getresponse.return_value
        r.status = 401
        r.read.return_value = b'{"ok":false,"error":{"code":"UNAUTHORIZED","message":"private"}}'
        with patch.object(sp_local, "read_token", return_value="fixture"):
            with self.assertRaises(sp.SPError) as ctx:
                client.request("/status")
            self.assertEqual(ctx.exception.code, "UNAUTHORIZED")
            self.assertNotIn("private", str(ctx.exception))


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.cli = sp.parser()
        self.ready = {"server": "up", "rendererReady": True}
        self.task = {"id": "-t", "title": "测试 30m", "subTaskIds": []}
        self.client = Mock()

    def run_command(self, args, *responses):
        self.client.request.side_effect = [self.ready, *responses]
        return sp.execute(self.client, self.cli.parse_args(args))

    def test_capture_and_partial_patch(self):
        parts = lambda args: sp.fields(self.cli.parse_args(args))
        title = ["create", "--title", "测试 30m"]
        self.assertEqual(parts(title), {"title": "测试 30m", "projectId": "INBOX_PROJECT",
                                        "isIgnoreShortSyntax": True, "dueDay": None})
        child = parts(title + ["--parent-id=p"])
        self.assertNotIn("projectId", child)
        self.assertEqual(child["parentId"], "p")
        patch_args = ["update", "--id=-t"]
        self.assertEqual(parts(patch_args + ["--estimate-min", "15"]), {"timeEstimate": 900000})
        self.assertEqual(parts(patch_args + ["--reopen"]), {"isDone": False})
        with self.assertRaises(sp.SPError):
            parts(patch_args)

    def test_schedule(self):
        self.assertEqual(sp.schedule("due", "1970-01-01T08:01:00+08:00"), {"dueWithTime": 60000})
        self.assertEqual(sp.schedule("deadline", "none"), {"deadlineDay": None, "deadlineWithTime": None})
        for invalid in ("2026-02-30", "2026-12-01T11:00", "tomorrow"):
            with self.assertRaises(sp.SPError):
                sp.schedule("due", invalid)

    def test_query_encoding_and_paging(self):
        result = self.run_command(["list", "--query", "a&b", "--today", "--limit", "1"],
                                  [self.task, self.task])
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["tasks"]), 1)
        path = self.client.request.call_args.args[0]
        self.assertIn("query=a%26b", path)
        self.assertIn("tagId=TODAY", path)

    def test_title_guard_and_preview(self):
        base = ["delete", "--id=-t", "--expect-title"]
        for args in (base + ["别的", "--confirm"], base + ["测试 30m", "--confirm"]):
            with self.assertRaises(sp.SPError):
                self.run_command(args, dict(self.task, subTaskIds=["c"]))
        self.assertTrue(self.run_command(base + ["测试 30m"], self.task)["preview"])
        self.assertTrue(all(len(c.args) == 1 for c in self.client.request.call_args_list))

    def test_delete_needs_specific_not_found(self):
        args = ["delete", "--id=-t", "--expect-title", self.task["title"], "--confirm"]
        receipt = {"id": "-t", "deleted": True}
        with self.assertRaises(sp.SPError):
            self.run_command(args, self.task, receipt, sp.SPError("UNAUTHORIZED", "", 401))
        result = self.run_command(args, self.task, receipt, sp.SPError("TASK_NOT_FOUND", "", 404))
        self.assertEqual(result, {"verified": True, "deletedIds": ["-t"]})

    def test_wrong_id_and_missed_update(self):
        with self.assertRaises(sp.SPError):
            self.run_command(["get", "--id=../x"])
        with self.assertRaises(sp.SPError):
            self.run_command(["get", "--id=a"], self.task)
        result = self.run_command(["update", "--id=-t", "--done"], self.task, {}, self.task)
        self.assertFalse(result["verified"])
        self.assertEqual(result["mismatch"], ["isDone"])


if __name__ == "__main__":
    unittest.main()

"""Exercise the local CLI without a running desktop or a live SP profile."""

from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sp
import sp_agent as agent


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name) / "SP-Agent"
        env = patch.object(Path, "home", return_value=Path(self.tmp.name))
        env.start()
        self.addCleanup(env.stop)
        self.cli = sp.parser()

    def test_response_and_cleanup(self):
        folder = agent.directory(True)
        client = Mock(write_attempted=False)
        def consume():
            for _ in range(100):
                for path in folder.glob("req-*.json"):
                    obj = json.loads(path.read_bytes())
                    path.unlink()
                    res = folder / ("res-" + obj["nonce"] + ".json")
                    res.write_text(json.dumps(dict(ok=True, nonce=obj["nonce"],
                                                   data={"protocol": obj["protocol"]})))
                    return
                time.sleep(.01)
        worker = threading.Thread(target=consume)
        worker.start()
        result = agent.exchange({"action": "ping"}, client, timeout=2)
        worker.join()
        self.assertEqual(result, {"protocol": 1})
        self.assertEqual(list(folder.iterdir()), [folder / agent.MARKER])

    def test_closed_folder_and_timeout(self):
        self.directory.mkdir(mode=0o700)
        other = self.directory / "other.txt"
        other.write_text("example")
        with self.assertRaises(sp.SPError):
            agent.directory(True)
        self.assertEqual(other.read_text(), "example")
        other.unlink()
        folder = agent.directory(True)
        client = Mock(write_attempted=False)
        with self.assertRaisesRegex(sp.SPError, "未收到回执"):
            agent.exchange({"action": "history.create"}, client, timeout=.01)
        self.assertTrue(client.write_attempted)
        self.assertEqual(list(folder.iterdir()), [folder / agent.MARKER])

    def test_request_validation(self):
        def request(*args):
            return agent.build(self.cli.parse_args(args), sp.identifier)
        data = request("history", "create", "--title", "跨午夜", "--start",
                       "2026-08-24T23:30+08:00", "--end", "2026-08-25T00:30+08:00")
        self.assertEqual(data["end"] - data["start"], 3600000)
        with self.assertRaises(sp.SPError):
            agent.parse_time("2026-08-24T00:30")
        with self.assertRaises(sp.SPError):
            request("history", "delete", "--id=a", "--expect-title=历史", "--confirm")
        with self.assertRaises(sp.SPError):
            request("project", "get", "--id=../secret")

    def test_move_guard_and_readback(self):
        args = self.cli.parse_args("project move-task --id=t --expect-title=A "
                                   "--from-project-id=p --project-id=q".split())
        client = Mock()
        task = {"id": "t", "projectId": "p", "title": "A", "subTaskIds": ["c"]}
        for extra in ({"parentId": "z"}, {"projectId": "z"}, {"title": "B"}, {"repeatCfgId": "r"}):
            with self.assertRaises(sp.SPError):
                agent.move_task(client, args, sp.identifier, Mock(return_value=task | extra))
        client.request.assert_not_called()
        client.request.side_effect = [[{"id": "q"}], {}]
        load = Mock(side_effect=[task, {"projectId": "q"}, {"projectId": "q"}])
        result = agent.move_task(client, args, sp.identifier, load)
        self.assertTrue(result["verified"])
        self.assertEqual(result["taskIds"], ["t", "c"])
        client.request.assert_called_with("/tasks/t", "PATCH", {"projectId": "q"})

    @unittest.skipUnless(shutil.which("node"), "plugin tests require Node.js")
    def test_plugin(self):
        subprocess.run(["node", str(ROOT / "tests/agent.cjs")], check=True)


if __name__ == "__main__":
    unittest.main()

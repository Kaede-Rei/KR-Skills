"""Exercise the new-machine deployment without network, private files or real trust."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
DEPLOY = SKILL / "scripts/deploy.py"
sys.path.insert(0, str(SKILL / "memory"))
import store


class DeployTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory(prefix="profile rehearsal ")
        self.addCleanup(root.cleanup)
        self.home = Path(root.name).resolve() / "codex"
        self.skill = self.home / "skills/gpt-chan"
        self.config = self.home / "gpt-chan/hooks-config.json"
        self.rules = self.home / "AGENTS.md"
        self.addCleanup(self.unlink)

    def unlink(self):
        if self.skill.is_junction():
            self.skill.rmdir()
        elif self.skill.is_symlink():
            self.skill.unlink()

    def deploy(self, *args, ok=True):
        out = subprocess.run([sys.executable, "-B", str(DEPLOY), "--local-only", *args],
                             capture_output=True, encoding="utf8", timeout=30,
                             env=dict(os.environ, CODEX_HOME=str(self.home), PYTHONIOENCODING="utf-8",
                                      GPT_CHAN_STORE=str(self.home / 'private/records.json')))
        self.assertEqual(out.returncode == 0, ok, out.stdout+out.stderr)
        return out.stdout

    def test_new_machine_then_update_and_remove(self):
        self.deploy("--dry-run", "--local-chats")
        self.assertFalse(self.home.exists())
        self.deploy("--local-chats")
        self.assertTrue(self.skill.samefile(SKILL))
        self.assertTrue(json.loads(self.config.read_bytes())["local_chats"])
        self.assertIn("session off", self.rules.read_text("utf8"))
        files = [self.rules, self.config, self.home / "hooks.json"]
        before = [p.stat().st_mtime_ns for p in files]
        self.deploy()
        self.deploy("--check")
        self.assertEqual([p.stat().st_mtime_ns for p in files], before)
        self.deploy("--clear-private-roots")
        self.assertFalse(json.loads(self.config.read_bytes())["local_chats"])
        self.deploy("--uninstall")
        self.assertFalse(self.rules.exists())
        self.assertFalse(json.loads(files[-1].read_bytes())["hooks"])
        self.assertTrue(self.config.exists())
        self.assertTrue(self.skill.samefile(SKILL))

    def test_preflight_preserves_bad_settings(self):
        self.home.mkdir()
        (self.home / "hooks.json").write_bytes(b"[]")
        self.deploy("--local-chats", ok=False)
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.rules.exists())
        self.assertFalse(self.config.exists())

    def test_windows_sharing_violation(self):
        self.home.mkdir()
        error = PermissionError()
        error.winerror = 5
        replace = os.replace
        def retry_once(src, dst):
            if swap.call_count == 1:
                raise error
            return replace(src, dst)
        dest = self.home / "fake.json"
        with patch.object(store.os, "replace", side_effect=retry_once) as swap:
            store.atomic_write(dest, {"revision": 1})
        self.assertEqual(swap.call_count, 2)
        self.assertEqual(json.loads(dest.read_bytes()), {"revision": 1})


if __name__ == "__main__":
    unittest.main()

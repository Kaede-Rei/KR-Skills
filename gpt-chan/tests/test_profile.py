"""Exercise profile management entirely inside disposable Codex homes."""
import codecs
import os
from pathlib import Path
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import install_profile as profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='profile ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / '个人 home'
        self.file = self.home / 'AGENTS.md'
        self.skill = self.home / 'skills/gpt-chan'
        self.python = self.home / 'my venv/python'

    def configure(self, action='install', **options):
        return profile.configure(self.home, self.skill, self.python, action, **options)

    def backups(self):
        return list(self.home.glob('AGENTS.md.*.bak'))

    def test_clean_home_and_idempotence(self):
        self.assertTrue(self.configure(dry_run=True))
        self.assertFalse(self.configure('uninstall'))
        with self.assertRaises(ValueError):
            self.configure('check')
        self.assertFalse(self.home.exists())
        self.assertTrue(self.configure())
        data = self.file.read_text(encoding='utf8')
        for ref in ['references/identity/persona.md', 'references/interaction/conversation.md',
                    'references/interaction/dispatch.md', 'memory/README.md']:
            self.assertIn(str(self.skill / ref), data)
        for action in ['on', 'off', 'status']:
            line, = [s for s in data.splitlines() if s.endswith('session ' + action)]
            args = [str(self.python), str(self.skill / 'memory/memory.py')]
            if os.name == 'nt':
                self.assertEqual(line, f"& '{args[0]}' '{args[1]}' session {action}")
            else:
                self.assertEqual(shlex.split(line), [*args, 'session', action])
        before = self.file.stat().st_mtime_ns
        self.assertFalse(self.configure('check'))
        self.assertFalse(self.configure())
        self.assertEqual(before, self.file.stat().st_mtime_ns)
        self.assertEqual(self.backups(), [])
        self.assertTrue(self.configure('uninstall'))
        self.assertFalse(self.file.exists())
        self.assertEqual(len(self.backups()), 1)
        self.assertFalse(self.configure('uninstall'))
        self.assertEqual(len(self.backups()), 1)

    def test_update_preserves_surrounding_bytes_and_backup(self):
        self.home.mkdir()
        tail = '## 旧库\r\n按旧规则读取\r\n设备设置  '.encode()
        original = codecs.BOM_UTF8 + tail
        self.file.write_bytes(original)
        self.configure()
        self.assertEqual(self.backups()[0].read_bytes(), original)
        first = self.file.read_bytes()
        self.assertTrue(first.endswith(tail))
        self.assertTrue(first.startswith(codecs.BOM_UTF8))
        self.assertNotIn(b'\n', first.replace(b'\r\n', b''))
        prefix = codecs.BOM_UTF8 + b'# user header\r\n'
        before = prefix + first[len(codecs.BOM_UTF8):]
        self.file.write_bytes(before)
        self.python = self.home / "new 'venv'/python"
        with self.assertRaises(ValueError):
            self.configure('check')
        self.assertTrue(self.configure(dry_run=True))
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(len(self.backups()), 1)
        self.assertTrue(self.configure())
        after = self.file.read_bytes()
        self.assertNotIn(b'my venv', after)
        self.assertEqual(after.count(profile.BEGIN.encode()), 1)
        self.assertFalse(self.configure('check'))
        self.assertTrue(self.configure('uninstall', dry_run=True))
        self.assertEqual(after, self.file.read_bytes())
        self.configure('uninstall')
        self.assertEqual(self.file.read_bytes(), prefix + tail)
        self.assertCountEqual([p.read_bytes() for p in self.backups()], [original, before, after])

    def test_refuse_malformed_or_duplicate_markers(self):
        self.home.mkdir()
        start, stop = profile.BEGIN, profile.END
        for text in [start, stop, f'{stop}\n{start}', f'{start}\n{stop}\n{start}\n{stop}',
                     f'{start} extra\n{stop}', f'{start}\n{stop[:-1]}']:
            self.file.write_bytes(text.encode())
            for action in ['install', 'check', 'uninstall']:
                with self.subTest(text=text, action=action), self.assertRaises(ValueError):
                    self.configure(action)
            self.assertEqual(self.file.read_bytes(), text.encode())
        self.assertEqual(self.backups(), [])

    def test_override_and_invalid_text(self):
        self.home.mkdir()
        override = self.home / 'AGENTS.override.md'
        override.write_bytes(b'private override')
        with self.assertRaises(ValueError):
            self.configure()
        self.assertFalse(self.file.exists())
        override.write_bytes(b'')
        self.file.write_bytes(b'\xff')
        with self.assertRaises(ValueError):
            self.configure()
        self.assertEqual(self.file.read_bytes(), b'\xff')
        self.assertEqual(self.backups(), [])

    def test_symlink_refused(self):
        self.home.mkdir()
        other = self.home / 'other.md'
        other.write_bytes(b'private')
        try:
            self.file.symlink_to(other)
        except OSError as exc:
            if getattr(exc, 'winerror', None) != 1314:
                raise
            # Unelevated Windows without Developer Mode cannot create symlinks.
            is_link = Path.is_symlink
            with patch.object(Path, 'is_symlink', lambda p: p == self.file or is_link(p)):
                with self.assertRaises(ValueError):
                    self.configure()
            self.assertFalse(self.file.exists())
            self.assertEqual(self.backups(), [])
            return
        with self.assertRaises(ValueError):
            self.configure()
        self.assertTrue(self.file.is_symlink())
        self.assertEqual(other.read_bytes(), b'private')
        self.assertEqual(self.backups(), [])

    def test_atomic_failure_keeps_old_file(self):
        self.home.mkdir()
        self.file.write_bytes(b'keep this')
        with patch.object(profile.os, 'replace', side_effect=OSError('locked')), self.assertRaises(OSError):
            self.configure()
        self.assertEqual(self.file.read_bytes(), b'keep this')
        self.assertEqual(list(self.home.iterdir()), [self.file])

    def test_concurrent_edit_prevents_replace(self):
        self.home.mkdir()
        self.file.write_bytes(b'first')
        write = profile.write_local

        def concurrent(home, data, suffix):
            temp = write(home, data, suffix)
            if suffix == '.tmp':
                self.file.write_bytes(b'edited')
            return temp

        with patch.object(profile, 'write_local', concurrent), self.assertRaises(ValueError):
            self.configure()
        self.assertEqual(self.file.read_bytes(), b'edited')
        self.assertEqual(list(self.home.iterdir()), [self.file])


if __name__ == '__main__':
    unittest.main()

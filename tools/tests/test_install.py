"""Exercise the CLI in an isolated flat skill directory."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
from catalog import discover
from install import link


class InstallationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / 'skills'
        self.addCleanup(self.unlink_skills)

    def unlink_skills(self):
        if self.dest.exists():
            for child in self.dest.iterdir():
                if child.is_junction():
                    child.rmdir()
                elif child.is_symlink():
                    child.unlink()

    def cli(self, script, *options, ok=True):
        result = subprocess.run(
            [sys.executable, '-B', TOOLS / (script + '.py'), '--dest', self.dest, *options],
            capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_groups_dry_run_and_links(self):
        self.cli('install', '--all', '--dry-run')
        self.assertFalse(self.dest.exists())
        self.cli('install', '--group', 'engineering')
        self.assertEqual({f.name for f in self.dest.iterdir()}, {'mcu-c-architecture', 'robot-desktop-ui'})
        self.cli('doctor', '--require-all', ok=False)
        self.cli('install', '--all')
        self.cli('install', '--all')
        self.cli('doctor', '--require-all')
        for name, source in discover().items():
            self.assertTrue((source / 'SKILL.md').samefile(self.dest / name / 'SKILL.md'))

    def test_broken_link(self):
        original = self.dest.parent / 'original'
        original.mkdir()
        self.dest.mkdir()
        link(original, self.dest / 'gpt-chan')
        original.rmdir()
        self.assertIn('broken', self.cli('doctor', ok=False))
        self.cli('install', '--skill', 'gpt-chan', ok=False)

    def test_copy_drift_and_conflict_preflight(self):
        self.cli('install', '--copy', '--skill', 'mini-step-plan')
        self.cli('doctor')
        entry = self.dest / 'mini-step-plan/SKILL.md'
        self.assertFalse(entry.samefile(ROOT / 'workflow/mini-step-plan/SKILL.md'))
        entry.write_text('preserve this edit', encoding='utf-8')
        self.assertIn('drift', self.cli('doctor', ok=False))
        self.cli('install', '--all', ok=False)
        self.assertEqual(entry.read_text(encoding='utf-8'), 'preserve this edit')
        self.assertEqual(len(list(self.dest.iterdir())), 1)

    def test_duplicate_and_occupied_entries(self):
        self.cli('install', '--copy', '--skill', 'advisor-message')
        alias = self.dest / 'unexpected'
        alias.mkdir()
        entry = self.dest / 'advisor-message/SKILL.md'
        (alias / 'SKILL.md').write_bytes(entry.read_bytes())
        self.assertIn('additional entry', self.cli('doctor', ok=False))
        (self.dest / 'gpt-chan').write_text('occupied', encoding='utf-8')
        self.assertIn('occupied', self.cli('doctor', ok=False))


if __name__ == '__main__':
    unittest.main()

"""Exercise the production CLI against local Git history, without network access."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'apps/launcher/renderer/index.html'


def git(path, *args):
    return subprocess.check_output(
        ['git', '-C', str(path), '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
         '-c', 'commit.gpgsign=false', *args], text=True).strip()


def commit(path, content):
    page = path / ENTRY
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(content, encoding='utf-8')
    git(path, 'add', ENTRY)
    git(path, 'commit', '-qm', content)
    return git(path, 'rev-parse', 'HEAD')


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.repo = self.path / 'upstream'
        self.repo.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main')
        self.main = commit(self.repo, 'initial')
        self.scripts = self.path / 'skill/scripts'
        shutil.copytree(ROOT / 'scripts', self.scripts)

    def invoke(self, *args, success=True):
        result = subprocess.run([sys.executable, '-B', self.scripts / 'verify-reference.py', *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_export_ignores_head_and_missing_samples(self):
        git(self.repo, 'switch', '-qc', 'draft')
        commit(self.repo, 'unapproved')
        (self.repo / ENTRY).write_text('in progress', encoding='utf-8')
        target = self.path / 'launcher'
        args = [self.repo, '--local', '--export', target]
        self.assertIn(self.main, self.invoke(*args))
        self.invoke(*args, success=False)
        self.assertEqual((target / 'renderer/index.html').read_text(), 'initial')
        self.assertEqual((self.repo / ENTRY).read_text(), 'in progress')

    def test_corrupt_manifest_does_not_block_main(self):
        manifest = self.scripts.parent / 'assets/serialarm-studio/reference.json'
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{', encoding='utf-8')
        self.assertIn('Invalid Studio snapshot', self.invoke('--snapshot-only', success=False))
        self.assertIn(self.main, self.invoke(self.repo, '--local'))

    def test_missing_local_main_is_not_head(self):
        git(self.repo, 'branch', '-m', 'draft')
        self.assertIn('missing', self.invoke(self.repo, '--local', success=False))

    def test_compare_real_ancestry_and_reject_divergence(self):
        local = self.path / 'checkout'
        git(self.path, 'clone', '-q', str(self.repo), str(local))
        self.assertIn('local main = origin/main', self.invoke(local))
        self.assertIn(commit(self.repo, 'upstream change'), self.invoke(local))
        git(local, 'pull', '--ff-only', '-q')
        self.assertIn(commit(local, 'local change'), self.invoke(local))
        commit(self.repo, 'different change')
        self.assertIn('Cannot order', self.invoke(local, success=False))


if __name__ == '__main__':
    unittest.main()

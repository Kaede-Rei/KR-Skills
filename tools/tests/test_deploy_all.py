"""Offline full-deployment rehearsals in disposable Codex homes."""
import json
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import deploy


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='kr deploy ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / 'codex 测试'
        self.skills = self.home / 'skills'
        self.decoy = self.root / 'other'
        self.env = dict(os.environ, CODEX_HOME=str(self.decoy), HOME=str(self.root),
                        USERPROFILE=str(self.root), LOCALAPPDATA=str(self.root / 'appdata'),
                        XDG_DATA_HOME=str(self.root / 'xdg'), PYTHONIOENCODING='utf-8',
                        GPT_CHAN_STORE='')
        self.addCleanup(self.unlink)

    def unlink(self):
        for home in (self.home, self.decoy):
            dest = home / 'skills'
            if dest.is_dir():
                for entry in dest.iterdir():
                    if entry.is_junction():
                        entry.rmdir()
                    elif entry.is_symlink():
                        entry.unlink()

    def cli(self, *args, ok=True, local=True):
        mode = ['--local-only'] if local else []
        result = subprocess.run(
            [sys.executable, '-B', TOOLS / 'deploy.py', '--codex-home', self.home, *mode, *args],
            capture_output=True, env=self.env, timeout=40, encoding='utf-8')
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        self.assertFalse(self.decoy.exists())
        return result.stdout + result.stderr

    def test_full_deploy_check_and_remove_managed_rules(self):
        self.cli('--dry-run', '--local-chats')
        self.assertFalse(self.home.exists())
        self.cli('--check', ok=False)
        self.assertFalse(self.home.exists())
        db = self.root / 'new.json'
        output = self.cli('--local-chats', '--memory-store', db, '--memory-python', sys.executable)
        self.assertIn('9 known skills, 0 problems', output)
        review = "[AGENTS.md](" + quote((self.home / 'AGENTS.md').as_posix(), safe='/:') + ")"
        self.assertIn('已新建 · 请审核 ' + review, output)
        self.assertIn('检查通过，未改写 · ' + review, output)
        self.assertNotIn('变更前备份', output)
        self.assertIn('bridge status', output)
        self.assertFalse(db.exists())
        self.assertFalse((self.root / 'SP-Agent').exists())
        self.assertEqual(len(list(self.skills.iterdir())), 9)
        for path in deploy.SKILLS:
            self.assertTrue((self.skills / Path(path).name).samefile(deploy.ROOT / path))
        settings = self.home / 'gpt-chan/hooks-config.json'
        config = json.loads(settings.read_bytes())
        self.assertEqual(config['store'], str(db))
        self.assertTrue(config['local_chats'])
        files = [self.home / 'hooks.json', self.home / 'AGENTS.md', settings]
        times = [f.stat().st_mtime_ns for f in files]
        self.cli('--check')
        self.cli()
        self.assertEqual(times, [f.stat().st_mtime_ns for f in files])
        self.cli('--private-root', self.root)
        config = json.loads(settings.read_bytes())
        self.assertFalse(config['local_chats'])
        self.assertEqual(config['private_roots'], [str(self.root)])
        self.cli('--uninstall')
        self.assertFalse(files[1].exists())
        self.assertEqual(len(list(self.skills.iterdir())), 9)
        self.assertFalse(db.exists())

    def test_preflight_checks_both_installers_before_writes(self):
        self.skills.mkdir(parents=True)
        custom = self.skills / 'super-productivity'
        custom.write_bytes(b'preserve')
        self.cli(ok=False)
        self.assertEqual(custom.read_bytes(), b'preserve')
        self.assertEqual(list(self.skills.iterdir()), [custom])
        self.assertFalse((self.home / 'AGENTS.md').exists())
        custom.unlink()
        hooks = self.home / 'hooks.json'
        hooks.write_bytes(b'broken')
        self.cli(ok=False)
        self.assertFalse(list(self.skills.iterdir()))
        self.assertEqual(hooks.read_bytes(), b'broken')

    def test_duplicate_installed_name(self):
        alias = self.skills / 'nested' / 'name'
        alias.mkdir(parents=True)
        (alias / 'SKILL.md').write_text('---\nname: mini-step-plan\n---\n', encoding='utf8')
        self.assertIn('additional entry', self.cli(ok=False))
        self.assertFalse((self.home / 'AGENTS.md').exists())

    def test_sparse_and_unknown_skills_are_not_a_full_install(self):
        def stub(path):
            folder = self.root / path
            (folder / 'agents').mkdir(parents=True)
            (folder / 'SKILL.md').touch()
            (folder / 'agents/openai.yaml').touch()

        stub('gpt-chan')
        with self.assertRaisesRegex(ValueError, 'Incomplete KR-Skills'):
            deploy.inventory(self.root)
        for path in deploy.SKILLS:
            if path != 'gpt-chan':
                stub(path)
        (self.root / '.git').mkdir()
        with patch.object(deploy.shutil, 'which', return_value='git'), \
                patch.object(deploy.subprocess, 'check_output', return_value=b'S gpt-chan/memory/hook.py\0'):
            with self.assertRaisesRegex(ValueError, 'hook.py'):
                deploy.inventory(self.root)
        stub('unknown')
        with self.assertRaisesRegex(ValueError, 'unlisted'):
            deploy.inventory(self.root)

    def test_restore_forwarding_without_network_or_authorization(self):
        argv = ['deploy.py', '--codex-home', str(self.home), '--restore-first', '--local-chats',
                '--no-stop-retry', '--observe-quota', '--quota-cli', '/opt/bin/codex', '--check-cloud', '--connect', 'test_app']
        with patch.object(sys, 'argv', argv), patch.object(deploy, 'run') as call, \
                patch.object(deploy, 'optional_checks'), patch('builtins.print'):
            deploy.main()
        chan = [c.args for c in call.call_args_list if c.args[1] == 'gpt-chan/scripts/deploy.py']
        self.assertEqual(len(chan), 3)
        self.assertIn('--dry-run', chan[0])
        self.assertIn('--check', chan[-1])
        self.assertEqual(['--check-cloud' in args for args in chan], [False, False, True])
        self.assertEqual(['test_app' in c.args for c in call.call_args_list].count(True), 1)
        self.assertEqual(chan[1][-2:], ('--connect', 'test_app'))
        for args in chan:
            self.assertEqual(args[0], self.home)
            self.assertEqual(args[args.index('--codex-home') + 1], str(self.home))
            self.assertIn('--restore-first', args)
            self.assertIn('--local-chats', args)
            self.assertIn('--no-stop-retry', args)
            self.assertIn('--observe-quota', args)
            self.assertEqual(args[args.index('--quota-cli')+1], '/opt/bin/codex')
        self.assertFalse(self.home.exists())

    def test_preview_does_not_check_cloud(self):
        self.assertIn('--check-cloud requires', self.cli('--dry-run', '--check-cloud', ok=False))
        self.assertIn('--check-cloud cannot', self.cli('--check-cloud', ok=False))
        argv = ['deploy.py', '--codex-home', str(self.home), '--dry-run', '--connect', 'test_app']
        with patch.object(sys, 'argv', argv), patch.object(deploy, 'run') as call, \
                patch('builtins.print') as output:
            deploy.main()
            self.assertNotIn('test_app', str(output.call_args_list))
            self.assertNotIn('test_app', str(call.call_args_list))
            self.assertTrue(all('--dry-run' in c.args for c in call.call_args_list))
        self.assertFalse(self.home.exists())

    @unittest.skipUnless(importlib.util.find_spec('dropbox') and importlib.util.find_spec('keyring'),
                         'optional Dropbox SDK and keyring')
    def test_unconnected_machine_waits_until_start_empty(self):
        db = self.root / 'new.json'
        opts = ('--memory-store', db, '--memory-python', sys.executable)
        self.cli(*opts, '--restore-first', '--local-chats', local=False)
        settings = self.home / 'gpt-chan/hooks-config.json'
        self.assertTrue(json.loads(settings.read_bytes())['pending_restore'])
        self.assertTrue(json.loads(settings.read_bytes())['observe_quota'])
        self.assertFalse(settings.with_name('quota.sqlite3').exists())
        self.cli('--check', local=False)
        self.assertTrue(json.loads(settings.read_bytes())['pending_restore'])
        self.cli('--start-empty', local=False)
        self.assertFalse(json.loads(settings.read_bytes()).get('pending_restore'))
        self.assertFalse(db.exists())
        self.assertFalse(db.with_suffix('.json.dropbox.json').exists())


if __name__ == '__main__':
    unittest.main()

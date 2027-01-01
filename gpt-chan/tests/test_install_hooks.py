"""Isolated installation checks. Never edit the active Codex home."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
import install_hooks as hooks

INSTALL = SKILL.parent / 'tools' / 'install.py'
SCRIPT = SKILL / 'scripts' / 'install_hooks.py'
OTHER = {'type': 'command', 'command': 'echo example'}


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='gpt chan ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / 'home'
        self.dest = self.home / 'skills'
        self.hooks = self.home / 'hooks.json'
        self.config = self.home / 'gpt-chan/hooks-config.json'
        self.env = dict(os.environ, CODEX_HOME=str(self.home), PYTHONIOENCODING='utf-8')
        self.addCleanup(self.unlink)

    def unlink(self):
        entry = self.dest / 'gpt-chan'
        if entry.is_junction():
            entry.rmdir()
        elif entry.is_symlink():
            entry.unlink()

    def cli(self, *cmd, ok=True):
        r = subprocess.run([sys.executable, '-B', *cmd], env=self.env,
                           capture_output=True, encoding='utf-8', timeout=20)
        self.assertEqual(not r.returncode, ok, r.stderr + r.stdout)
        return r.stdout

    def install(self, *opts, ok=True):
        return self.cli(INSTALL, '--skill', 'gpt-chan', '--with-memory', *opts, ok=ok)

    def test_link_update_and_preserve_others(self):
        original = {'description': 'keep', 'hooks': {'Stop': [{'hooks': [OTHER]}],
                    'SessionStart': [{'matcher': 'resume', 'hooks': [OTHER]}]}}
        self.home.mkdir()
        self.hooks.write_text(json.dumps(original), encoding='utf-8-sig')
        trust = self.home / 'config.toml'
        trust.write_text('[hooks.state]\n', encoding='utf8')
        self.install()
        self.assertEqual(json.loads(self.config.read_bytes())['private_roots'], [])
        before = self.hooks.stat().st_mtime_ns
        self.install()
        self.cli(SCRIPT, 'check')
        self.assertEqual(before, self.hooks.stat().st_mtime_ns)
        private = self.root / 'private'
        private.mkdir()
        store = self.root / 'records.json'
        self.install('--private-root', private, '--memory-store', store)
        self.cli(SCRIPT, 'update')
        cfg = json.loads(self.config.read_bytes())
        self.assertEqual(cfg['store'], str(store.resolve()))
        self.assertEqual(cfg['private_roots'], [str(private.resolve())])
        self.assertFalse(store.exists())
        self.cli(SCRIPT, 'update', '--clear-private-roots')
        self.assertEqual(json.loads(self.config.read_bytes())['private_roots'], [])
        doc = json.loads(self.hooks.read_bytes())
        # Duplicate an old handler and place a foreign command in the same group.
        group = doc['hooks']['Stop'][1]
        group['hooks'][0]['timeout'] = 41
        group['hooks'].append(OTHER)
        doc['hooks']['Stop'].append({'hooks': [group['hooks'][0]]})
        self.hooks.write_text(json.dumps(doc), encoding='utf8')
        self.cli(SCRIPT, 'check', ok=False)
        self.cli(SCRIPT, 'update')
        self.cli(SCRIPT, 'check')
        self.cli(SCRIPT, 'uninstall')
        self.cli(SCRIPT, 'uninstall')
        original['hooks']['Stop'].append({'hooks': [OTHER]})
        self.assertEqual(json.loads(self.hooks.read_bytes()), original)
        self.assertEqual(trust.read_text(encoding='utf8'), '[hooks.state]\n')
        self.assertTrue(self.config.exists())

    def test_dry_run_preflight_and_custom_dest(self):
        self.install('--dry-run')
        self.assertFalse(self.home.exists())
        self.install('--private-root', self.root/'nonexistent', ok=False)
        self.assertFalse(self.home.exists())
        self.cli(INSTALL, '--skill', 'mini-step-plan', '--with-memory', ok=False)
        self.cli(INSTALL, '--skill', 'gpt-chan', '--private-root', self.root, ok=False)
        self.assertFalse(self.home.exists())
        self.home.mkdir()
        for malformed in ('not JSON', '{"hooks":{"Stop":"bad"}}'):
            self.hooks.write_text(malformed, encoding='utf8')
            self.install(ok=False)
            self.assertEqual(self.hooks.read_text(encoding='utf8'), malformed)
            self.assertFalse(self.dest.exists())
            self.assertFalse(self.config.exists())
        other = self.root / 'second'
        self.install('--dest', other/'skills', '--copy')
        self.assertTrue((other / 'hooks.json').is_file())
        self.assertFalse(self.config.exists())

    def test_native_meter_program_for_each_platform(self):
        from unittest.mock import patch
        folder = self.root/'程序 files'
        folder.mkdir()
        for name in ('codex', 'codex.exe'):
            p = folder/name
            p.touch(mode=0o755)
            with patch.object(os,'get_exec_path',return_value=['.', '', str(folder)]):
                self.assertEqual(hooks.codex_cli(windows=name.endswith('.exe')), str(p))
                self.assertEqual(hooks.codex_cli(given=p,windows=name.endswith('.exe')), str(p))
                with self.assertRaises(ValueError):
                    hooks.codex_cli(given=name,windows=name.endswith('.exe'))
        with patch.object(os,'get_exec_path',return_value=['.', '']):
            self.assertIsNone(hooks.codex_cli())

    def test_posix_private_decision_command(self):
        config = self.root / "fictional '设置'.json"
        db = self.root / 'sample.sqlite3'
        config.write_text(json.dumps(dict(store=str(db), deployment_mode='local',
                                          local_chats=True, stop_retry=True,observe_quota=True)),encoding='utf8')
        cmd = hooks.command(Path(sys.executable), SKILL/'memory/hook.py', config, windows=False)
        argv = ['/bin/sh','-c',cmd] if os.name!='nt' else shlex.split(cmd)
        def send(kind):
            payload = dict(hook_event_name=kind,session_id='fiction',turn_id='one',
                           cwd=str(self.root),prompt='看看今天的观星计划' if kind=='UserPromptSubmit' else None)
            r = subprocess.run(argv,input=json.dumps(payload),encoding='utf8',capture_output=True,
                               env=dict(self.env,GPT_CHAN_STORE=''),timeout=15,check=True)
            self.assertEqual(r.stderr,'')
            return json.loads(r.stdout)
        self.assertIn('episode --turn',str(send('UserPromptSubmit')))
        self.assertTrue((self.root/'quota.sqlite3').is_file())
        self.assertEqual(send('Stop'),{})
        self.assertEqual(send('Stop'),{})

    def test_shell_quoting_with_spaces_and_utf8(self):
        config = self.root / "echo '路径'.json"
        hook = self.root / 'hook.py'
        hook.write_text("import json,sys\nprint(json.dumps([sys.argv[1:],json.load(sys.stdin)]))", encoding='utf8')
        cmd = hooks.command(Path(sys.executable), hook, config, windows=False)
        self.assertEqual(shlex.split(cmd)[-3:], [str(hook), '--config', str(config)])
        python = sys.executable
        if os.name == 'nt':
            # Both cmd.exe /C and PowerShell -Command must receive the same stdin.
            import venv
            venv.create(self.root/'venv', with_pip=False)
            python = str(self.root/'venv/Scripts/python.exe')
            cmd = hooks.command(python, hook, config)
            commands = [[shutil.which('powershell.exe'), '-NoProfile', '-Command', cmd],
                        f'cmd.exe /D /C "{cmd}"']
        else:
            commands = [['/bin/sh', '-c', cmd]]
        for argv in commands:
            r = subprocess.run(argv, input='"你好"', encoding='utf8', capture_output=True, timeout=15)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout), [['--config', str(config)], '你好'])


if __name__ == '__main__':
    unittest.main()

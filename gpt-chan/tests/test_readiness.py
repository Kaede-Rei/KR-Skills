"""Rehearse first install, restore and offline guidance with no account or user profile."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / 'scripts'))
sys.path.insert(0, str(SKILL / 'memory'))
import hook
import readiness
import cloud
import memory
from test_memory import FakeRemote, add, empty


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='恢复测试 ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / 'profile'
        self.cfg = self.home / 'gpt-chan/hooks-config.json'
        self.db = self.home / 'private/records.json'
        self.target = self.home / 'skills/gpt-chan'
        self.cfg.parent.mkdir(parents=True)
        self.settings = dict(store=str(self.db), pending_restore=True, local_chats=True)
        self.cfg.write_text(json.dumps(self.settings), encoding='utf8')
        self.addCleanup(self.unlink)
        self.args = argparse.Namespace(local_only=False, restore_first=True, check_cloud=False,
                                       connect=None, check=False)
        self.backend = FakeRemote()
        self.calls = []

    def unlink(self):
        if self.target.is_junction():
            self.target.rmdir()
        elif self.target.is_symlink():
            self.target.unlink()

    def call(self, home, python, path, operation, *extra):
        self.assertEqual(str(self.db), path)
        self.assertNotEqual(operation, 'sync')
        self.calls.append(operation)
        args = memory.parser().parse_args(['--store', str(path), operation, *extra])
        if operation == 'connect':
            memory.atomic_write(cloud.profile(self.db), dict(app_key='demo', account='demo/test', auto=False))
            return {}
        return memory.run(args)

    def run_check(self):
        result = io.StringIO()
        self.backend.account = 'demo/test'
        with contextlib.redirect_stdout(result), patch.object(readiness, 'memory_command', self.call), \
                patch.object(cloud, 'Dropbox', return_value=self.backend):
            readiness.inspect_deployment(self.args, self.home, Path(sys.executable))
        return result.getvalue()

    def test_guard_before_restore_even_for_explicit_session(self):
        hook.session_access(self.cfg, 'on', 'demo')
        event = dict(hook_event_name='UserPromptSubmit', prompt='我喜欢黑咖啡',
                     session_id='demo', turn_id='a', cwd=str(self.home))
        self.assertEqual(hook.dispatch(event, self.cfg), {})
        self.assertFalse(self.db.exists())
        output = self.run_check()
        self.assertIn('已暂停', output)
        self.assertIn('--connect APP_KEY', output)
        self.assertIn('自动同步 · 未开启', output)
        self.assertIn('sync --enable-auto', output)
        self.assertEqual(self.calls, ['status'])
        self.assertFalse(self.db.exists())

    def test_read_only_restore_then_idempotent_update(self):
        snapshot = empty()
        add(snapshot, 'example', 'fictional item')
        self.backend.doc, self.backend.rev = cloud.snapshot(snapshot), 'rev-1'
        self.args.connect = 'demo'
        result = self.run_check()
        self.assertIn('已只下载', result)
        self.assertNotIn('fictional item', result)
        self.assertFalse(json.loads(self.cfg.read_bytes())['pending_restore'])
        self.assertEqual(self.backend.rev, 'rev-1')
        self.assertFalse(json.loads(cloud.profile(self.db).read_bytes())['auto'])
        before = self.db.read_bytes()
        self.args.connect = None
        self.run_check()
        self.assertEqual(self.calls.count('restore'), 1)
        self.assertEqual(self.db.read_bytes(), before)

    def test_restore_arm_and_recheck_sqlite(self):
        from test_incremental import Disk,Device
        self.backend=Device(Disk(),True)
        snapshot=empty()
        add(snapshot,'example','artificial')
        self.backend.account='demo/test'
        self.backend.client.files_upload(cloud.wire(cloud.snapshot(snapshot)),cloud.REMOTE)
        cloud.synchronize(snapshot,self.backend)
        before=self.backend.client.data.copy()
        self.args.connect='demo'
        self.args.enable_auto=True
        with patch.object(memory,'hook_config',return_value=self.cfg):
            output=self.run_check()
            self.assertIn('增量索引',output)
            self.assertEqual(1,self.calls.count('restore'))
            self.assertNotIn('cloud-status',self.calls)
            self.assertEqual(self.call(self.home,None,str(self.db),'status')['engine'],'sqlite')
            self.assertTrue(self.db.with_suffix('.sqlite3').exists())
            self.assertTrue(json.loads(cloud.profile(self.db).read_bytes())['auto'])
            self.run_check()
        self.assertEqual(self.backend.client.data,before)
        self.assertNotIn('sync',self.calls)

    def test_missing_cloud_does_not_create_empty_remote(self):
        self.args.connect = 'demo'
        self.assertIn('--start-empty', self.run_check())
        self.assertTrue(json.loads(self.cfg.read_bytes())['pending_restore'])
        self.assertIsNone(self.backend.rev)
        self.assertFalse(self.db.exists())

    def test_wrong_application_cannot_read_or_restore(self):
        self.call(self.home, None, str(self.db), 'connect', '--app-key', 'demo')
        self.calls.clear()
        self.args.connect = 'other'
        with self.assertRaisesRegex(ValueError, 'App key'):
            self.run_check()
        self.assertEqual(self.calls, ['status'])
        self.assertTrue(json.loads(self.cfg.read_bytes())['pending_restore'])
        self.assertFalse(self.db.exists())

    def test_synced_store_missing_remote_stays_paused(self):
        self.call(self.home, None, str(self.db), 'connect', '--app-key', 'demo')
        data = empty()
        data['_sync'] = {'account': 'demo/test', 'base': {}, 'rev': 'old'}
        memory.atomic_write(self.db, data)
        self.args.check_cloud = True
        with self.assertRaisesRegex(ValueError, '快照已不存在'):
            self.run_check()
        self.assertTrue(json.loads(self.cfg.read_bytes())['pending_restore'])
        self.assertEqual(data, json.loads(self.db.read_bytes()))

    def test_invalid_cloud_stays_paused(self):
        self.args.connect = 'demo'
        self.backend.doc, self.backend.rev = {'schema_version': 42}, 'rev-1'
        with self.assertRaises(cloud.SyncError):
            self.run_check()
        self.assertTrue(json.loads(self.cfg.read_bytes())['pending_restore'])
        self.assertEqual(self.calls.count('restore'),1)
        self.assertFalse(self.db.with_suffix('.sqlite3').exists())
        self.assertNotIn('arm-sync', self.calls)
        self.assertFalse(json.loads(cloud.profile(self.db).read_bytes())['auto'])
        self.assertFalse(self.db.exists())

    def test_check_only_cannot_enable_or_restore(self):
        self.call(self.home, None, str(self.db), 'connect', '--app-key', 'demo')
        self.calls.clear()
        self.backend.doc, self.backend.rev = cloud.snapshot(empty()), 'rev-1'
        self.args.check, self.args.check_cloud = True, True
        before = self.cfg.read_bytes()
        self.run_check()
        self.assertEqual(self.calls, ['status', 'cloud-status'])
        self.assertEqual(self.cfg.read_bytes(), before)
        self.assertFalse(self.db.exists())

    def test_any_local_history_blocks_restore(self):
        state = dict(schema=None, count=0, candidates=0, tombstones=0, has_sync_state=False)
        self.assertTrue(readiness.eligible(state))
        for field in state:
            self.assertFalse(readiness.eligible(dict(state, **{field: 1})))

    def test_fresh_install_then_start_empty(self):
        # Deploy in a completely different, disposable home and suppress any pip install.
        env = dict(os.environ, CODEX_HOME=str(self.home/'fresh'), GPT_CHAN_STORE=str(self.db),
                   PYTHONIOENCODING='utf-8')
        self.target = self.home / 'fresh/skills/gpt-chan'
        command = [sys.executable, '-B', SKILL/'scripts/deploy.py', '--memory-python', sys.executable]
        try:
            import dropbox, keyring
        except ImportError:
            self.skipTest('requires installed cloud dependencies')
        def run(*flags):
            proc = subprocess.run([*command, *flags], env=env, capture_output=True, encoding='utf8', timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout
        run('--dry-run', '--connect', 'demo', '--restore-first')
        self.assertFalse((self.home/'fresh').exists())
        self.assertIn('已暂停', run('--local-chats'))
        self.assertIn('已暂停', run('--check'))
        self.assertNotIn('已暂停', run('--start-empty'))
        self.assertNotIn('已暂停', run())
        self.assertFalse(self.db.exists())
        self.assertFalse(cloud.profile(self.db).exists())


if __name__ == '__main__':
    unittest.main()

"""Only temporary menus, profiles and stores, never a user's actual application menu."""
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import install_studio as menu


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='gpt chan 本地 ')
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.python = Path(sys.executable)
        self.script = ROOT / 'studio.py'

    def test_offline_probe_does_not_read_private_data_or_open_browser(self):
        cfg = self.d / 'gpt-chan/hooks-config.json'
        cfg.parent.mkdir()
        store = self.d / 'test.json'
        store.write_bytes(b'not a real store')
        settings = dict(memory_python=str(self.python), local_chats=True, store=str(store))
        env = {k:v for k,v in os.environ.items() if k not in ('CODEX_THREAD_ID','GPT_CHAN_STORE')}
        def check():
            cfg.write_text(json.dumps(settings),encoding='utf-8')
            return subprocess.run([str(self.python), '-I','-B','-X','utf8',str(self.script),
                                   '--codex-home',str(self.d),'--check'],env=env,capture_output=True,timeout=10)
        r=check()
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(store.read_bytes(),b'not a real store')
        settings['pending_restore']=True
        self.assertNotEqual(check().returncode,0)
        settings['pending_restore']=False
        store.unlink()
        self.assertNotEqual(check().returncode,0)
        self.assertFalse(store.exists())

    def test_linux_app_file(self):
        path = self.d / 'applications/app.desktop'
        target = PurePosixPath('/home/人/Code Workspace/gpt-chan/studio.py')
        exe = PurePosixPath('/home/人/venv/bin/python')
        home = PurePosixPath('/home/人/.codex')
        def run(action):
            menu.linux_link(path,exe,target,home,action)
        run('install')
        before = path.stat().st_mtime_ns
        content = path.read_text(encoding='utf8')
        exec_line = next(x[5:] for x in content.splitlines() if x.startswith('Exec='))
        self.assertEqual(shlex.split(exec_line),[str(exe),'-I','-B','-X','utf8',str(target),'--codex-home',str(home)])
        self.assertNotIn('127.0.0.1',content)
        self.assertIn('Icon=/home/人/Code Workspace/gpt-chan/memory/studio/dragon-girl.png',content)
        self.assertIn('%%',menu.desktop_arg('test%path'))
        run('check')
        run('install')
        self.assertEqual(before,path.stat().st_mtime_ns)
        run('uninstall')
        self.assertFalse(path.exists())
        path.write_text('not managed')
        for act in ('install','uninstall','check'):
            with self.assertRaises(ValueError):
                run(act)
        self.assertEqual(path.read_text(),'not managed')

    def test_desktop_location_and_permissions(self):
        config = self.d / 'user-dirs.dirs'
        self.assertEqual(menu.linux_desktop(self.d,self.d),self.d/'Desktop')
        config.write_text('XDG_DESKTOP_DIR="$HOME/我的 桌面"\n',encoding='utf8')
        desktop = menu.linux_desktop(self.d,self.d)
        self.assertEqual(desktop,self.d/'我的 桌面')
        path=desktop/'gpt-chan-studio.desktop'
        for act in ('install','check'):
            menu.linux_link(path,self.python,self.script,self.d,act,True)
        self.assertIn('dragon-girl.png',path.read_text('utf8'))
        if os.name=='posix':
            self.assertTrue(os.access(path,os.X_OK))
        menu.linux_link(path,self.python,self.script,self.d,'uninstall',True)
        self.assertFalse(path.exists())
        config.write_text('XDG_DESKTOP_DIR="$HOME/"',encoding='utf8')
        self.assertIsNone(menu.linux_desktop(self.d,self.d))

    @unittest.skipUnless(os.name=='nt','Windows shell')
    def test_windows_app_link(self):
        path = self.d / 'Apps' / 'gpt-chan Studio.lnk'
        def run(action):
            menu.windows_link(path,self.python,self.script,self.d,action)
        run('install')
        self.assertTrue(path.is_file())
        before=path.stat().st_mtime_ns
        run('check')
        run('install')
        self.assertEqual(before,path.stat().st_mtime_ns)
        run('uninstall')
        self.assertFalse(path.exists())

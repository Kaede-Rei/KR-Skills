"""Exercise the new-machine deployment without network, private files or real trust."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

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
        review = f"[AGENTS.md]({quote(self.rules.as_posix(), safe='/:')})"
        preview = self.deploy("--dry-run", "--local-chats")
        self.assertIn("拟新建 AGENTS.md，未写入", preview)
        self.assertNotIn(review, preview)
        self.assertFalse(self.home.exists())
        created = self.deploy("--local-chats")
        self.assertNotIn("晨间整理自检通过", preview)
        self.assertIn("晨间整理自检通过", created)
        self.assertIn("按需选记自检通过", created)
        self.assertIn("不自动续行", preview)
        self.assertNotIn("turn-skip", self.rules.read_text("utf8"))
        self.assertIn("preflight", self.rules.read_text("utf8"))
        self.assertNotIn("stop_retry",json.loads(self.config.read_bytes()))
        self.assertIn("已新建", created)
        self.assertIn(review, created)
        self.assertNotIn("变更前备份", created)
        self.assertTrue(self.skill.samefile(SKILL))
        self.assertTrue(json.loads(self.config.read_bytes())["local_chats"])
        self.assertIn("session off", self.rules.read_text("utf8"))
        files = [self.rules, self.config, self.home / "hooks.json"]
        before = [p.stat().st_mtime_ns for p in files]
        self.assertIn("未更改", self.deploy())
        checked = self.deploy("--check")
        self.assertIn("晨间整理自检通过", checked)
        self.assertIn("检查通过，未改写", checked)
        self.assertIn(review, checked)
        self.assertEqual([p.stat().st_mtime_ns for p in files], before)
        self.deploy("--clear-private-roots")
        self.assertFalse(json.loads(self.config.read_bytes())["local_chats"])
        removed = self.deploy("--uninstall")
        self.assertIn("空文件已移除", removed)
        self.assertNotIn(review, removed)
        self.assertIn("变更前备份", removed)
        self.assertFalse(self.rules.exists())
        self.assertFalse(json.loads(files[-1].read_bytes())["hooks"])
        self.assertTrue(self.config.exists())
        self.assertTrue(self.skill.samefile(SKILL))

    def test_profile_written_before_later_readiness_failure(self):
        self.home.mkdir()
        self.rules.write_bytes(b"keep existing settings")
        broken = self.home / "bad-store.json"
        broken.write_bytes(b"not json")
        result = self.deploy("--memory-store", str(broken), ok=False)
        self.assertIn("已更新", result)
        backup, = self.home.glob("AGENTS.md.*.bak")
        self.assertEqual(backup.read_bytes(), b"keep existing settings")
        self.assertIn(f"[{backup.name}]({quote(backup.as_posix(), safe='/:')})", result)
        self.assertIn(f"[AGENTS.md]({quote(self.rules.as_posix(), safe='/:')})", result)

    def test_preflight_preserves_bad_settings(self):
        self.home.mkdir()
        (self.home / "hooks.json").write_bytes(b"[]")
        self.deploy("--local-chats", ok=False)
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.rules.exists())
        self.assertFalse(self.config.exists())

    def test_legacy_retry_is_retired_without_rewriting_hook_commands(self):
        db=self.home/'private/new.sqlite3'
        created=self.deploy('--no-stop-retry','--memory-store',str(db),'--start-empty','--local-chats')
        self.assertIn('不自动续行',created)
        before=(self.home/'hooks.json').read_bytes()
        self.deploy('--check')
        current=json.loads(self.config.read_bytes())
        self.assertNotIn('stop_retry',current)
        self.config.write_text(json.dumps(dict(current,stop_retry=True)),encoding='utf8')
        self.deploy('--check',ok=False)
        self.deploy()
        self.deploy('--check','--stop-retry',ok=False)
        self.assertEqual(json.loads(self.config.read_bytes()),current)
        self.assertEqual(before,(self.home/'hooks.json').read_bytes())

    def test_staging_requires_opt_in_and_survives_update(self):
        db=self.home/'private/new.sqlite3'
        self.assertIn('已选择开启',self.deploy('--dry-run','--stage-dialogue'))
        self.assertFalse(self.config.exists())
        report=self.deploy('--memory-store',str(db),'--local-chats','--start-empty')
        self.assertFalse(json.loads(self.config.read_bytes()).get('stage_dialogue'))
        self.assertIn('对话暂存自检通过',report)
        original=(self.home/'hooks.json').read_bytes()
        self.assertIn('对话暂存 · 已开启',self.deploy('--stage-dialogue'))
        armed=json.loads(self.config.read_bytes())
        self.assertIs(armed['stage_dialogue'],True)
        self.deploy('--check','--stage-dialogue')
        self.deploy()
        self.assertEqual(json.loads(self.config.read_bytes()),armed)
        self.assertIn('对话暂存 · 未开启',self.deploy('--no-stage-dialogue'))
        off=json.loads(self.config.read_bytes())
        self.assertIs(off['stage_dialogue'],False)
        self.assertNotEqual(off['stage_generation'],armed['stage_generation'])
        self.assertEqual(original,(self.home/'hooks.json').read_bytes())

    def test_quota_opt_in_preserves_profile_hook_command_and_dialogue(self):
        preview = self.deploy('--dry-run','--observe-quota')
        self.assertFalse(self.home.exists())
        self.assertIn('仅本机计数',preview)
        self.deploy('--stage-dialogue','--local-chats')
        hooks=(self.home/'hooks.json').read_bytes()
        original=self.rules.read_bytes()
        epoch=json.loads(self.config.read_bytes())['stage_generation']
        self.assertIn('额度观测自检通过',self.deploy('--observe-quota'))
        self.assertTrue(json.loads(self.config.read_bytes())['observe_quota'])
        self.assertIn('本地模式不访问账户',self.deploy('--check'))
        self.deploy()
        updated=json.loads(self.config.read_bytes())
        self.assertTrue(updated['observe_quota'])
        self.assertEqual(updated['stage_generation'],epoch)
        self.assertFalse(self.config.with_name('quota.sqlite3').exists())
        self.assertEqual(original,self.rules.read_bytes())
        self.assertEqual(hooks,(self.home/'hooks.json').read_bytes())
        self.deploy('--no-observe-quota')
        self.deploy('--check','--observe-quota',ok=False)
        self.deploy('--quota-cli','codex',ok=False)
        self.assertFalse(json.loads(self.config.read_bytes())['observe_quota'])

    def test_fresh_sqlite_ready_for_studio(self):
        db=self.home/'private/new.sqlite3'
        self.deploy('--memory-store',str(db),'--start-empty','--local-chats')
        self.assertEqual(store.read_store(db)['records'],[])
        checked=self.deploy('--check')
        self.assertIn('SQLite',checked)
        self.assertIn('近期经历 · 0 条，分轮观察 0 条',checked)
        self.assertIn('06:00',checked)
        self.assertIn('由当前模型提交判断',checked)
        self.assertEqual(store.read_store(db)['records'],[])

    def test_deployed_command_resumes_review_across_windows(self):
        from datetime import datetime, timedelta
        import morning
        from test_episodic import add
        from test_cycle import note
        db = self.home/'private/cycle.sqlite3'
        self.deploy('--memory-store',str(db),'--start-empty','--local-chats')
        data=store.read_store(db)
        key=add(data,morning.period(datetime.now().astimezone())-timedelta(minutes=10))
        store.save_store(db,data)
        command=json.loads((self.home/'hooks.json').read_bytes())['hooks']['UserPromptSubmit'][0]['hooks'][0]['command']
        env=dict(os.environ,CODEX_HOME=str(self.home),GPT_CHAN_STORE='',PYTHONIOENCODING='utf-8')

        def send(sid,prompt,tid='sample-turn'):
            env['CODEX_THREAD_ID']=sid
            turn=dict(session_id=sid,turn_id=tid,cwd=str(self.home),prompt=prompt,
                      hook_event_name='UserPromptSubmit')
            out=subprocess.run(command,input=json.dumps(turn),shell=os.name!='nt',env=env,
                               capture_output=True,encoding='utf8',check=True,timeout=25)
            return json.loads(out.stdout)['hookSpecificOutput']['additionalContext']

        def cli(*args,payload=None,ok=True):
            out=subprocess.run([sys.executable,'-B',str(self.skill/'memory/memory.py'),'--offline',*args],
                               env=env,input=json.dumps(payload),capture_output=True,encoding='utf8',timeout=15)
            self.assertEqual(out.returncode==0,ok,out.stdout+out.stderr)
            return json.loads(out.stdout) if ok else None

        self.assertIn('早间整理已启动',send('window-a','请解释 std::vector<int>'))
        batch=cli('morning')['batch']
        self.assertEqual(cli('recent',key)['total'],1)
        cli('recent','观星计划',ok=False)
        self.assertIn('续办',send('window-b','我更喜欢暗色星图'))
        self.assertEqual(cli('morning')['batch'],batch)
        done=cli('distill',payload=dict(batch=batch,entries=[],decisions=[note([key])]))
        self.assertEqual(done['status'],'completed')
        self.assertEqual(cli('status')['consolidation']['observations'],1)
        # A review of yesterday's material never counts for today's user prompt.
        stop=json.loads((self.home/'hooks.json').read_bytes())['hooks']['Stop'][0]['hooks'][0]['command']
        def end(sid):
            req=dict(session_id=sid,turn_id='sample-turn',cwd=str(self.home),hook_event_name='Stop')
            out=subprocess.run(stop,input=json.dumps(req),shell=os.name!='nt',env=env,
                               capture_output=True,encoding='utf8',check=True,timeout=25)
            return json.loads(out.stdout)
        self.assertEqual(end('window-a'),{})
        self.assertEqual(end('window-b'),{})
        ref=cli('turns')['current']['ref']
        self.assertIn(ref,send('window-b','接着看星图吧','another-turn'))
        from test_episodic import sample
        self.assertEqual(cli('episode','--turn',ref,payload=sample(23))['status'],'saved')
        self.assertEqual(end('window-b'),{})
        self.assertEqual(cli('turns')['current']['status'],'quiet')
        self.assertFalse(cli('turns')['review'])
        checked=self.deploy('--check')
        self.assertIn('分轮观察 1 条',checked)
        self.assertNotIn('星图',checked)

    def test_optional_local_upgrade_is_repeatable(self):
        self.assertIn('SQLite',self.deploy('--upgrade-local'))
        db=self.home/'private/records.sqlite3'
        before=db.read_bytes()
        self.assertIn('SQLite',self.deploy('--upgrade-local'))
        self.assertIn('SQLite',self.deploy('--check'))
        self.assertEqual(before,db.read_bytes())
        self.deploy('--check','--upgrade-local',ok=False)
        self.deploy('--enable-auto',ok=False)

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

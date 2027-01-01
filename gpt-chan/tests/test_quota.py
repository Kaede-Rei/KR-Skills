"""Synthetic local receipts only. No Codex account, cloud or transcript access."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'memory'))
import hook
import quota
import studio_server as studio


class Meter(unittest.TestCase):
    now = 1800000000

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.cfg = self.home/'gpt-chan/hooks-config.json'
        self.cfg.parent.mkdir()
        self.store = self.home/'unused.sqlite3'
        self.opts = dict(observe_quota=True, local_chats=True, quota_cli=sys.executable)
        self.save()
        env = patch.dict(os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID='fiction')
        env.start()
        self.addCleanup(env.stop)

    def save(self, **overrides):
        self.cfg.write_text(json.dumps(dict(self.opts, **overrides)), encoding='utf-8')

    def window(self, **overrides):
        return dict(dict(usedPercent=31, windowDurationMins=10080, resetsAt=self.now+1000), **overrides)

    def test_stdio_handshake_and_timeout(self):
        import subprocess
        cli = self.home/'fake.py'
        cli.write_text("""
import time, json, sys
def reply(i,body):
    print(json.dumps(dict(id=i,result=body)),flush=True)
assert json.loads(input())['method']=='initialize'
reply(1,{'platformOs':'linux'})
assert json.loads(input())['method']=='initialized'
q=json.loads(input())
assert q['method']=='account/rateLimits/read'
print(json.dumps(dict(method="skills/changed")),flush=True)
reply(2,dict(rateLimits=dict(primary=dict(windowDurationMins=10080,
       usedPercent=18,resetsAt=int(time.time())+888))))
assert not sys.stdin.readline()
""",encoding='utf-8')
        popen = subprocess.Popen
        def launch(args,**kwargs):
            self.assertEqual(args[1:], ['app-server','--listen','stdio://'])
            self.assertEqual(kwargs['env']['CODEX_HOME'], str(self.home))
            return popen([sys.executable,'-B',str(cli)],**kwargs)
        with patch.object(subprocess,'Popen',side_effect=launch):
            status,value=quota.read_account('fiction',self.home)
            self.assertEqual((status,value[0]),('ok',18))
            cli.write_text('import time;time.sleep(10)',encoding='utf-8')
            self.assertEqual(quota.read_account('fiction',self.home,timeout=.35),('unavailable',None))

    def test_read_selects_weekly_codex_and_never_credits(self):
        other = dict(primary=self.window(usedPercent=90), credits=dict(balance='123'))
        chosen = dict(primary=self.window(windowDurationMins=300),
                      secondary=self.window(usedPercent=0), planType='prolite')
        self.assertEqual(quota.parse_limits(dict(rateLimits=other,
            rateLimitsByLimitId=dict(codex=chosen, other=other)), self.now), (0,self.now+1000,'Pro 100'))
        self.assertEqual(quota.parse_limits(dict(rateLimits=other), self.now), (90,self.now+1000,'Codex'))
        for window in (self.window(usedPercent=101), self.window(usedPercent=None),
                       self.window(usedPercent=True), self.window(usedPercent=-1),
                       self.window(windowDurationMins=300), self.window(resetsAt=None),
                       self.window(resetsAt=self.now)):
            result = dict(rateLimits=other,rateLimitsByLimitId=dict(codex=dict(primary=window)))
            self.assertIsNone(quota.parse_limits(result,self.now))

    def test_no_text_and_race(self):
        with patch.object(quota.subprocess, 'Popen') as popen:
            quota.note_context(self.cfg, 'clock\nSENSITIVE WORDS')
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(lambda _: quota.note_context(self.cfg, 'clock\nSENSITIVE WORDS'),range(6)))
            quota.note_cli(self.cfg,'morning','SENSITIVE WORDS',0)
            quota.note_cli(self.cfg,'distill','{}',37)
            quota.note_cli(self.cfg,'preflight','fictional text')
            popen.assert_called_once()
            self.assertNotIn('SENSITIVE', str(popen.call_args))
        local = quota.report(self.cfg)['local']
        self.assertEqual(local['turns'],7)
        self.assertEqual(local['pages'],1)
        self.assertEqual(local['submitted'],37)
        for k in ('clock','extra','morning','lookup'):
            self.assertGreater(local[k],0)
        with quota.ledger(self.cfg) as db:
            dump = '\n'.join(db.iterdump())
        for term in ('fiction','clock\n','SENSITIVE','WORDS',str(self.home)):
            self.assertNotIn(term,dump)
        self.assertFalse(self.store.exists())

    def test_reset_jitter_regression_and_expiry(self):
        ts = self.now
        rows=[(ts,20,ts+70,'Pro'), (ts+16,22,ts+71,'Pro'),
              (ts+33,2,ts+71,'Pro'),(ts+52,3,ts+70,'Other'), (ts+77,1,ts+quota.WEEK+70,'Pro')]
        groups=quota.sessions(rows)
        self.assertEqual([len(x['points']) for x in groups],[2,1,1,1])
        with quota.ledger(self.cfg, True) as db:
            db.executemany('INSERT INTO samples VALUES (?,?,?,?)', rows)
            db.executemany('INSERT INTO traffic (ts,turns) VALUES (?,?)', [(ts,5),(ts+2,3),(ts+72,1)])
            db.execute("INSERT INTO probe VALUES (1,?,'ok')",(ts+77,))
        report=quota.report(self.cfg,now=ts+100)
        self.assertEqual(report['local']['turns'],1)
        self.assertTrue(report['current'])
        self.assertEqual(report['history'][-1]['traffic']['turns'], 3)
        self.assertNotIn('traffic', report['history'][0])
        stale=quota.report(self.cfg,now=ts+quota.WEEK+70)
        self.assertEqual(stale['status'],'expired')
        self.assertFalse(stale['current'])
        self.assertEqual(stale['history'][0]['points'],[[ts+77,1]])
        with quota.ledger(self.cfg,True) as db:
            quota.prune(db,ts+quota.KEEP+101)
            self.assertEqual(db.execute('select count(*) from traffic').fetchone()[0],0)
            self.assertEqual(db.execute('select count(*) from samples').fetchone()[0],0)

    def test_account_unavailable_preserves_last_observation(self):
        now=self.now
        with patch.object(quota.time,'time',return_value=now), \
             patch.object(quota,'read_account',return_value=('ok',(26,now+2000,'Pro 100'))) as read:
            for _ in range(2):
                result=studio.api(self.store,dict(op='sampleQuota'),sid='fiction')
            self.assertEqual(result['history'][0]['points'],[[now,26]])
            read.assert_called_once()
        with patch.object(quota.time,'time',return_value=now+16), \
             patch.object(quota,'read_account',side_effect=ValueError('SENSITIVE')):
            report=studio.api(self.store,dict(op='sampleQuota'),sid='fiction')
            self.assertEqual(report['status'],'unavailable')
            self.assertNotIn('SENSITIVE',str(report))
            self.assertEqual(report['history'][0]['points'],[[now,26]])
        self.assertFalse(self.store.exists())

    def test_scope_off_local_offline_and_restore(self):
        with patch.object(quota,'read_account') as read, patch.object(quota.subprocess,'Popen') as popen:
            for opt in [dict(observe_quota=False),dict(pending_restore=True)]:
                self.save(**opt)
                quota.note_context(self.cfg,'clock')
                quota.sample(self.cfg)
                self.assertFalse(self.cfg.with_name(quota.DB).exists())
            self.save(deployment_mode='local')
            quota.note_context(self.cfg,'clock')
            self.assertEqual(quota.report(self.cfg)['status'],'offline')
            self.save()
            with self.assertRaises(PermissionError):
                studio.api(self.store,dict(op='sampleQuota'),sid='fiction',offline=True)
            hook.session_access(self.cfg,'off','fiction')
            with self.assertRaises(PermissionError):
                studio.api(self.store,dict(op='sampleQuota'),sid='fiction')
            read.assert_not_called()
            popen.assert_not_called()

    def test_lease_crash_recovery_and_old_reply(self):
        ts=self.now
        with quota.ledger(self.cfg,True) as db:
            self.assertTrue(quota.reserve(db,ts))
            self.assertFalse(quota.reserve(db,ts+5))
            self.assertTrue(quota.reserve(db,ts+20))
        quota.finish(self.cfg,ts,'ok',(10,ts+100,'Codex'))
        self.assertFalse(quota.report(self.cfg,now=ts+21)['history'])
        self.save(quota_cli='')
        quota.sample(self.cfg,ts+20)
        self.assertEqual(quota.report(self.cfg)['status'],'no_cli')

    def test_disabled_and_broken_meter_do_not_alter_hook_response(self):
        import io
        self.cfg.with_name(quota.DB).write_bytes(b'corrupt')
        response=dict(hookSpecificOutput=dict(additionalContext='time\ncontext'))
        with patch.object(sys,'argv',['hook.py','--config',str(self.cfg)]), \
             patch.object(sys,'stdin',io.TextIOWrapper(io.BytesIO(b'{}'))), \
             patch.object(sys,'stdout',new_callable=io.StringIO) as out, \
             patch.object(hook,'dispatch',return_value=response):
            hook.main()
            self.assertEqual(json.loads(out.getvalue()),response)
        self.assertEqual(quota.report(self.cfg)['status'],'error')

    def test_resident_only_measures_managed_block(self):
        file=self.home/'AGENTS.md'
        self.assertIsNone(quota.resident(self.cfg))
        block='<!-- BEGIN gpt-chan:profile -->persona### 私人记忆rules<!-- END gpt-chan:profile -->'
        file.write_text(block,encoding='utf-8')
        before=quota.resident(self.cfg)
        self.assertGreater(before['memory'],0)
        file.write_text('external'*400+block+'other'*300,encoding='utf-8')
        self.assertEqual(before,quota.resident(self.cfg))


if __name__ == '__main__':
    unittest.main()

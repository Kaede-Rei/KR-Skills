"""Local wall time simulation with fictional evidence only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import cloud
import hook
import chronicle
import memory
import journal
import morning
import signals
import store
from test_memory import empty, FakeRemote
from test_signals import P

T=datetime(2026,11,12,6,0).astimezone()
DAY=timedelta(days=1)


class Morning(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'db.json'
        self.config=self.root/'gpt-chan/hooks-config.json'
        store.atomic_write(self.config,dict(store=str(self.path),local_chats=True))
        self.d=empty()
        self.id=journal.write(self.d,dict(type='moment',title='忘带星图',topic='观星手册',
            text='我们到了山顶才发现星图在家里',why='准备行囊时忘了核对清单'),T-DAY)['id']
        self.note=dict(type='reflection',topic='观星手册',title='出发前核对星图',
            text='整理观星手册时我会把星图放在出发清单首行',why='上次在山顶没带星图',links=[self.id])
        store.save_store(self.path,self.d)

    def send(self,at,turn='a',sid='a',**kw):
        event=dict(hook_event_name='UserPromptSubmit',prompt='早上好',turn_id=turn,
                   session_id=sid,cwd=str(self.root))
        return hook.dispatch(dict(event,**kw),self.config,at)

    def test_cutoff_and_exactly_once(self):
        self.send(T-timedelta(seconds=1),'early')
        self.assertNotIn('morning',store.read_store(self.path))
        self.send(T,'quoted',prompt='转发群消息')
        self.send(T,'sub',is_subagent=True)
        self.send(T,'late',timestamp=(T-DAY).isoformat())
        self.assertNotIn('morning',store.read_store(self.path))
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda s:self.send(T,s,s),['a','b']))
        self.assertEqual(sum('早间整理' in str(x) for x in results),1)
        rec=store.read_store(self.path)['morning']
        self.assertEqual(len(rec['review']),1)
        self.assertIsNone(rec['finished'])
        self.assertNotIn('早间整理',str(self.send(T+timedelta(hours=10),'second')))
        self.assertIn('早间整理',str(self.send(T+3*DAY,'later')))
        self.assertEqual(len([e for e in chronicle.load(self.path) if e.get('daily')]),2)

    def test_overnight_promotion_and_cloud_compaction(self):
        a=signals.capture(self.d,P,'x','0'*32,T-3*DAY)
        signals.capture(self.d,dict(P,event='四月观测'),'y','1'*32,T-DAY)
        self.assertNotIn(P['summary'],str(cloud.snapshot(self.d)))
        result=morning.first_pass(self.d,T)
        self.assertEqual(result['promoted'],1)
        r=memory.lookup(self.d,a['id'])
        self.assertEqual(r['confirmed_by'],'unknown')
        self.assertEqual(r['kind'],'preference')
        self.assertFalse(self.d['_previews'])
        self.assertIsNone(morning.first_pass(self.d,T))
        before=morning.private_batch(self.d)
        req=dict(batch=before['batch'],entries=[self.note])
        morning.finish(self.d,req,T)
        with self.assertRaises(ValueError):
            morning.finish(self.d,req,T)
        self.assertEqual(self.d['morning']['written'],1)
        store.validate(self.d)
        remote=FakeRemote()
        cloud.synchronize(self.d,remote)
        linux=empty()
        cloud.restore(linux,remote)
        self.assertIsNone(morning.first_pass(linux,T))
        self.assertEqual(morning.first_pass(linux,T+DAY)['review'],{})
        self.assertEqual(len(linux['records']),3)
        self.assertNotIn('_previews',str(remote.doc))

    def test_device_switch_and_deleted_source(self):
        remote=FakeRemote()
        cloud.synchronize(self.d,remote)
        linux=empty()
        cloud.restore(linux,remote)
        morning.first_pass(self.d,T)
        cloud.synchronize(self.d,remote)
        cloud.synchronize(linux,remote)
        self.assertIsNone(morning.first_pass(linux,T))
        req=dict(batch=morning.private_batch(linux)['batch'],entries=[self.note])
        memory.modify(linux,memory.parser().parse_args(['forget',self.id]))
        morning.prune(linux)
        with self.assertRaises(ValueError):
            morning.finish(linux,req,T)
        cloud.synchronize(linux,remote)
        self.assertFalse(remote.doc['morning']['review'])

    def test_cutoff_excludes_same_day_and_assistant_hypothesis(self):
        signals.capture(self.d,P,'one','0'*32,T-DAY)
        signals.capture(self.d,dict(P,event='四月观测'),'two','1'*32,T+timedelta(minutes=3))
        result=morning.first_pass(self.d,T+timedelta(hours=1))
        self.assertEqual(result['promoted'],0)
        self.assertEqual(result['waiting'],1)
        with self.assertRaises(ValueError):
            morning.finish(self.d,dict(batch=morning.private_batch(self.d)['batch'],
                 entries=[dict(self.note,type='impression')]),T)
        self.assertEqual(morning.first_pass(self.d,T+DAY)['promoted'],1)

    def test_offline_edit_and_reconnection(self):
        remote=FakeRemote()
        store.atomic_write(cloud.profile(self.path),dict(auto=True))
        with patch.object(cloud,'Dropbox',return_value=remote):
            self.send(T-DAY,'seed')
            self.send(T-DAY,'seed',hook_event_name='Stop')
        with patch.object(cloud,'Dropbox',side_effect=OSError('offline')):
            self.send(T,'offline')
            self.send(T,'offline',hook_event_name='Stop')
        self.assertIn('morning',store.read_store(self.path))
        with patch.object(cloud,'Dropbox',return_value=remote):
            self.send(T+timedelta(minutes=1),'again')
        self.assertIn('morning',remote.doc)
        self.assertNotIn('offline',json.dumps(remote.doc))

    def test_agent_cli_replay(self):
        moment=datetime.now(timezone.utc)
        d=empty()
        a=journal.write(d,dict(type='moment',title='观察手册',topic='观星手册',
              text='新画册里留出两页插图',why='希望给星座留出位置'),moment-2*DAY)
        yesterday=(moment.astimezone()-DAY).replace(hour=7)
        morning.first_pass(d,yesterday)
        store.save_store(self.path,d)
        with patch.dict(os.environ,CODEX_HOME=str(self.root),CODEX_THREAD_ID='a',GPT_CHAN_STORE=''):
            self.send(moment,'live')
            def cli(op,request=None):
                raw=io.BytesIO(json.dumps(request).encode())
                with patch('sys.stdin',io.TextIOWrapper(raw)):
                    return memory.run(memory.parser().parse_args(['--offline',op]))
            batch=cli('morning')
            self.assertEqual(batch['status'],'pending')
            req=dict(batch=batch['batch'],entries=[dict(self.note,links=[a['id']])])
            self.assertEqual(cli('distill',req)['written'],1)
            self.assertEqual(cli('morning')['status'],'idle')
            reply=self.send(moment+timedelta(seconds=2),'recall',sid='different',prompt='观星手册星图')
            self.assertIn('experience',str(reply))
            with self.assertRaises(ValueError):
                cli('distill',req)

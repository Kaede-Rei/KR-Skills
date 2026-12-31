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
import studio_server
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

    def test_studio_budget_and_references(self):
        event=signals.capture(self.d,dict(P,basis='milestone',kind='episode',proposed_by='both'),
                              'a','6'*32,T-DAY)
        morning.first_pass(self.d,T)
        report=studio_server.state(self.path,self.d,None,True)
        row=next(r for r in report['rows'] if r['id']==event['id'])
        self.assertEqual(report['morning']['awaiting'],2)
        self.assertEqual(set(report['morning']['ids']),{self.id,event['id']})
        self.assertEqual(report['capacity']['bytes'],len(cloud.wire(cloud.snapshot(self.d))))
        self.assertEqual(len(row['evidence_dates']),1)
        self.assertNotIn('evidence',row)
        self.assertNotIn('6'*32,str(report))
        req=dict(batch=morning.private_batch(self.d)['batch'],
                 entries=[dict(self.note,links=[event['id']])])
        morning.finish(self.d,req,T)
        finished=studio_server.state(self.path,self.d,None,True)
        self.assertEqual(finished['morning']['last']['checked'],2)
        self.assertEqual(finished['morning']['last']['written'],1)
        new=next(r for r in finished['rows'] if r['id']==event['id'])
        self.assertEqual(new['dependent_count'],1)
        self.assertNotEqual(row['token'],new['token'])
        studio_server.mutate(self.d,'forget',new)
        self.assertEqual([x['id'] for x in self.d['records']],[self.id])

    def test_studio_no_inference_is_a_valid_completion(self):
        morning.first_pass(self.d,T)
        remote=FakeRemote()
        cloud.synchronize(self.d,remote)
        report=studio_server.state(self.path,self.d,None,True)
        self.assertFalse(report['dirty'])
        morning.finish(self.d,dict(batch=morning.private_batch(self.d)['batch'],entries=[]),T)
        report=studio_server.state(self.path,self.d,None,True)
        self.assertTrue(report['dirty'])
        self.assertEqual(report['morning']['last']['written'],0)
        self.assertEqual(report['morning']['last']['checked'],1)
        self.assertEqual(report['morning']['ids'],[])
        cloud.synchronize(self.d,remote)
        self.assertFalse(studio_server.state(self.path,self.d,None,True)['dirty'])

    def test_studio_idle_pass_stays_local(self):
        at=datetime.now(timezone.utc)
        day=morning.boundary(at)
        if day>at:
            day-=DAY
        store.save_store(self.path,empty())
        self.send(day)
        data=store.read_store(self.path)
        self.assertNotIn('morning',cloud.snapshot(data))
        report=studio_server.state(self.path,data,None,True)
        self.assertEqual(report['morning']['last']['day'],day.date().isoformat())
        self.assertEqual(report['morning']['awaiting'],0)

    def test_on_a_later_morning_reconsider_prior_evidence(self):
        def moment(day,text):
            return journal.write(self.d,dict(type='moment',topic='观星手册',title='画册',
                text=text,why='装订时核对清单'),day)['id']
        morning.first_pass(self.d,T)
        morning.finish(self.d,dict(batch=morning.private_batch(self.d)['batch'],entries=[]),T)
        other=moment(T+timedelta(hours=5),'带了星图，翻开后发现忘了写日期')
        morning.first_pass(self.d,T+DAY)
        current=moment(T+DAY+timedelta(minutes=10),'第三次带了彩色笔')
        task=morning.private_batch(self.d)
        self.assertEqual([r['id'] for r in task['related']],[self.id])
        self.assertEqual([r['id'] for r in task['moments']],[other])
        def submit(key):
            return morning.finish(self.d,dict(batch=task['batch'],entries=[
                 dict(self.note,type='impression',links=[other,key])]),T+DAY+timedelta(hours=1))
        with self.assertRaises(ValueError):
            submit(current)
        self.assertEqual(submit(self.id)['written'],1)
        self.assertNotIn('considered_on',memory.lookup(self.d,current))

    def test_local_idle_receipt_survives_heavy_traffic(self):
        idle=morning.first_pass(empty(),T)
        events=[dict(received=int(T.timestamp()),daily=idle)]
        noise=[dict(received=int(T.timestamp())+1) for _ in range(650)]
        recent=chronicle.compact(events+noise,T+timedelta(minutes=2))
        self.assertEqual(len(recent),512)
        self.assertIn('daily',recent[0])
        self.assertNotIn('daily',chronicle.compact(recent+noise,T+DAY)[0])

    def test_capture_cli_receipt_time_and_author(self):
        at=datetime.now(timezone.utc)-timedelta(minutes=25)
        with patch.dict(os.environ,CODEX_HOME=str(self.root),CODEX_THREAD_ID='a',GPT_CHAN_STORE=''):
            self.send(at,'now')
            def cli(op,req,*args):
                with patch('sys.stdin',io.TextIOWrapper(io.BytesIO(json.dumps(req).encode()))):
                    return memory.run(memory.parser().parse_args(['--offline',op,*args]))
            inp=dict(P,basis='explicit',proposed_by='assistant')
            saved=cli('capture',inp)
            self.assertEqual(saved['status'],'saved')
            r=memory.lookup(store.read_store(self.path),saved['id'])
            self.assertEqual(r['proposed_by'],'assistant')
            self.assertEqual(r['confirmed_by'],'user')
            self.assertEqual(int(datetime.fromisoformat(r['confirmed_on']).timestamp()),int(at.timestamp()))
            self.assertEqual(cli('capture',inp)['status'],'duplicate')
            self.send(at+timedelta(seconds=5),'more')
            cli('capture',dict(P,event='五月手册',summary='夜间观星要把地图背景调暗'))
            self.assertEqual(len(cli('cues',None,'观星')['unconfirmed']),1)
            self.send(at+timedelta(seconds=10),'skip',prompt='这是转发的群消息')
            with self.assertRaises(ValueError):
                cli('capture',P)

    def test_owner_endorsement_can_confirm_a_tentative_pattern(self):
        a=signals.capture(self.d,P,'a','0'*32,T-3*DAY)
        signals.capture(self.d,dict(P,event='四月观测'),'b','1'*32,T-DAY)
        morning.first_pass(self.d,T)
        r=memory.lookup(self.d,a['id'])
        ack=dict(P,basis='explicit',event='确认观察习惯',target=a['id'],expected_version=r['version'])
        self.assertEqual(signals.capture(self.d,ack,'c','2'*32,T)['status'],'saved')
        self.assertEqual(r['origin_kind'],'explicit')
        self.assertEqual(r['confirmed_by'],'user')
        store.validate(self.d)

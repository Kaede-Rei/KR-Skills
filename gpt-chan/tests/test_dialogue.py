"""Isolated tests only. A synthetic prompt and its final answer use separate hook calls."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from pathlib import Path
import os
import json
import tempfile
import sys
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import chronicle, cloud, delta, dialogue, episodic, hook, memory, morning, sqlite_store, store, turns
from test_cycle import note,submit
from test_episodic import sample
from test_incremental import Disk,Device,empty


class Buffer(TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        env=patch.dict(os.environ,CODEX_HOME=str(self.root),CODEX_THREAD_ID='room',GPT_CHAN_STORE='')
        env.start()
        self.addCleanup(env.stop)
        self.path=self.root/'private.sqlite3'
        self.cfg=memory.hook_config()
        self.settings=dict(store=str(self.path),local_chats=True,deployment_mode='local',stage_dialogue=True)
        store.atomic_write(self.cfg,self.settings)
        store.save_store(self.path,empty())
        self.t=datetime.now(timezone.utc).replace(microsecond=0)
        self.cut=morning.period(self.t)+timedelta(days=1)
        self.disk=Disk()
        self.disk.data[cloud.REMOTE]=(cloud.wire(dict(schema_version=3,files={})),'0')
        self.backend=Device(self.disk,True)
        self.backend.queue_path=self.root/'queue.json'

    def send(self,n,stop=False,*,sid='room',at=None,**payload):
        ev=dict(hook_event_name='Stop' if stop else 'UserPromptSubmit',session_id=sid,turn_id=str(n),
                cwd=str(self.root),transcript_path='must-not-open.jsonl')
        ev.update(dict(last_assistant_message='我们一起画张星图') if stop else dict(prompt='我想观测夏季星空'))
        return hook.dispatch(dict(ev,**payload),self.cfg,at or self.t)

    def pair(self,n=1,*,at=None,sid='room'):
        self.send(n,at=at,sid=sid)
        self.send(n,True,at=at,sid=sid)

    def read(self):
        return store.read_store(self.path)

    def test_no_history_or_body_in_diagnostics_or_partial_cloud_upload(self):
        self.assertNotIn('episode --turn',str(self.send(1)))
        self.assertFalse(self.read().get('dialogue'))
        self.assertNotIn('夏季星空',str(cloud.snapshot(self.read())))
        self.assertEqual(self.send(1,True,sid='other'),{})
        self.assertEqual(self.send(2,True),{})
        self.assertFalse(self.read().get('dialogue'))
        self.assertEqual(self.send(1,True),{})
        self.send(1,True,last_assistant_message='不同的复读')
        rows=dialogue.active(self.read(),self.t)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][1]['assistant'],'我们一起画张星图')
        self.assertNotIn('夏季星空',str(chronicle.load(self.path)))
        self.assertEqual(turns.report(chronicle.load(self.path),self.t)[0]['status'],'staged')
        self.assertNotIn('must-not-open',str(self.read()))

    def test_disabled_and_other_senders(self):
        for n,extra in enumerate((dict(agent_id='child'),dict(is_group=True),dict(sender_id='sender'),
                                  dict(is_forwarded=True),dict(remote=True),dict(parent_thread_id='child'))):
            self.send(n,**extra)
            self.send(n,True)
        self.send(8)
        hook.session_access(self.cfg,'off','room')
        hook.session_access(self.cfg,'on','room')
        self.send(8,True)
        for opt in (dict(stage_dialogue=False),dict(pending_restore=True)):
            store.atomic_write(self.cfg,dict(self.settings,**opt))
            self.pair(10+len(opt))
        self.assertFalse(self.read().get('dialogue'))

    def test_exclusions_on_either_side_and_missing_answer(self):
        for i,text in enumerate(['帮我发到群里','API_KEY=example','【输入框小姐】私聊','这是邮箱 a@example.org',
                                 '一二三\n群消息','Bearer demo','sk-'+'a'*32,'身份证号码','']):
            self.send(2*i,prompt=text)
            self.send(2*i,True)
            self.send(2*i+1)
            self.send(2*i+1,True,last_assistant_message=text)
        self.send(52)
        self.send(52,True,last_assistant_message=None)
        self.send(53,prompt='补查最近几轮')
        self.send(53,True)
        self.assertFalse(self.read().get('dialogue'))
        self.assertIn('no_answer',str(chronicle.load(self.path)))
        self.send(61,prompt='我想预约观星台')
        self.send(61,True,last_assistant_message='参考 [开放时段](https://example.org/abc)\n~~~\nprivate-code\n~~~\n需要预约')
        reply=dialogue.active(self.read(),self.t)[0][1]['assistant']
        self.assertNotIn('example',reply)
        self.assertNotIn('private-code',reply)

    def test_local_commit_failure_retries_and_no_cross_generation_or_raw_path(self):
        self.send(1,prompt=None)
        self.send(2)
        with patch.object(hook,'save_store',side_effect=OSError):
            with self.assertRaises(OSError):
                self.send(2,True)
        self.send(2,True)
        self.assertEqual(len(dialogue.active(self.read(),self.t)),1)
        self.send(3)
        store.atomic_write(self.cfg,dict(self.settings,stage_generation='new'))
        self.send(3,True)
        self.assertEqual(len(dialogue.active(self.read(),self.t)),1)
        self.assertEqual(dialogue.clean(r'目录 D:\User Data\somefile.md'),'目录')

    def test_one_morning_then_summary_in_same_cycle(self):
        self.pair()
        self.pair(2,sid='two')
        self.assertIn('早间整理已启动',str(self.send(3,sid='three',at=self.cut)))
        self.assertIn('续办',str(self.send(4,at=self.cut)))
        self.send(3,True,sid='three',at=self.cut)
        data=self.read()
        page=morning.private_batch(data,self.cut)
        self.assertEqual((page['status'],page['count']),('dialogue',2))
        self.assertEqual(len(set(p[1] for p in page['pairs'])),2)
        good=dict(batch=page['batch'],reviewed=2,extracts=[dict(source=1,episode=sample())])
        before=deepcopy(data)
        for wrong in (dict(good,reviewed=1),dict(good,batch='stale'),
                      dict(good,extracts=good['extracts']+[dict(source=4,episode=sample(3))])):
            with self.assertRaises(ValueError):
                morning.finish(data,wrong,self.cut)
            self.assertEqual(before,data)
        self.assertEqual(morning.finish(data,good,self.cut)['status'],'next_page')
        store.validate(data)
        self.assertEqual(len(dialogue.active(data,self.cut)),1)
        self.assertEqual(data['morning']['pairs_seen'],2)
        self.assertEqual(data['morning']['pairs_kept'],1)
        key=next(iter(data['episodes']))
        self.assertEqual(data['episodes'][key]['at'],self.t.isoformat())
        self.assertEqual(len(data['morning']['short']),1)
        self.assertEqual(submit(data,self.cut,[note([key])])['status'],'completed')
        store.validate(data)
        self.assertIsNone(morning.first_pass(data,self.cut,semantic=True))
        self.assertIn('inbox',morning.first_pass(data,self.cut+timedelta(days=1),semantic=True))

    def test_cross_device_incremental_restore_and_erasure_wins(self):
        self.pair()
        data=self.read()
        self.assertEqual(cloud.synchronize(data,self.backend)['transfer']['upload_files'],1)
        self.assertNotIn('夏季星空',self.disk.data[cloud.REMOTE][0].decode())
        remote=empty()
        self.assertEqual(cloud.restore(remote,Device(self.disk))['status'],'restored')
        self.assertEqual(data['dialogue'],remote['dialogue'])
        self.assertEqual(cloud.synchronize(data,self.backend)['transfer']['upload_files'],0)
        morning.first_pass(remote,self.cut,semantic=True)
        page=morning.private_batch(remote,self.cut)
        result=morning.finish(remote,dict(batch=page['batch'],reviewed=1,extracts=[]),self.cut)
        self.assertEqual(result['status'],'completed')
        cloud.synchronize(remote,self.backend)
        cloud.synchronize(data,self.backend)
        self.assertFalse(dialogue.active(data,self.cut))
        self.assertNotIn('夏季星空',str(data))
        self.assertNotIn('夏季星空'.encode(),b''.join(body for body,_ in self.disk.data.values()))
        self.assertEqual(dialogue.prune(data,self.t+dialogue.TTL),1)
        self.assertNotIn('dialogue',data)

    def test_stop_writes_and_syncs_once_no_model_continuation(self):
        store.atomic_write(self.cfg,dict(self.settings,deployment_mode='cloud'))
        store.atomic_write(cloud.profile(self.path),dict(auto=True))
        with patch.object(hook,'sync',return_value='synced') as sync:
            self.send(1)
            sync.reset_mock()
            self.assertEqual(self.send(1,True),{})
            self.assertEqual(self.send(1,True),{})
            sync.assert_called_once()
            self.assertTrue(sync.call_args.args[0]['dialogue'])

    def test_many_pages_strict_order_and_concurrent_deletion(self):
        data=empty()
        for i in range(70):
            dialogue.complete(data,(int(self.t.timestamp()),'received',f'星图第{i}张'),'一起看星星','a'*16,str(i),self.t)
        morning.first_pass(data,self.cut,semantic=True)
        original=morning.private_batch(data,self.cut)
        dialogue.erase(data,next(iter(data['morning']['inbox'])))
        morning.prune(data)
        stale=dict(batch=original['batch'],reviewed=original['count'],extracts=[])
        with self.assertRaises(ValueError):
            morning.finish(data,stale,self.cut)
        total=0
        for _ in range(5):
            page=morning.private_batch(data,self.cut)
            if page.get('status')=='idle':
                break
            total+=page['count']
            morning.finish(data,dict(batch=page['batch'],reviewed=page['count'],extracts=[]),self.cut)
            store.validate(data)
        self.assertEqual(total,69)
        self.assertTrue(data['morning']['finished'])

    def test_studio_is_private_by_default_and_requires_current_version_for_each_action(self):
        import studio_server as studio
        def api(op,**kw):
            return studio.api(self.path,dict(op=op,**kw),sid='room',offline=True)
        self.pair()
        model=api('read')
        self.assertNotIn('夏季星空',str(model))
        self.assertNotIn('一起画张',str(model))
        self.assertTrue(model['buffer']['enabled'])
        row,=model['buffer']['rows']
        params=dict(id=row['id'],token=row['token'])
        self.assertEqual(api('readPair',**params)['user'],'我想观测夏季星空')
        with self.assertRaises(studio.Changed):
            api('readPair',id=row['id'],token='stale')
        with self.assertRaises(ValueError):
            api('forgetPair',**params)
        hook.session_access(self.cfg,'off','room')
        with self.assertRaises(PermissionError):
            api('readPair',**params)
        hook.session_access(self.cfg,'on','room')
        self.assertTrue(api('forgetPair',reviewed=True,**params)['saved'])
        self.assertEqual(api('read')['buffer']['count'],0)
        self.assertNotIn('夏季星空',str(self.read()))
        with self.assertRaises(studio.Changed):
            api('readPair',**params)

    def test_legacy_upload_does_not_revert_to_one_snapshot(self):
        self.pair()
        legacy=cloud.wire(cloud.snapshot(empty()))
        self.disk.data[cloud.REMOTE]=(legacy,'old')
        with self.assertRaises(cloud.SyncError):
            cloud.synchronize(self.read(),Device(self.disk))
        self.assertEqual(self.disk.data,{cloud.REMOTE:(legacy,'old')})

    def test_confirmation_hint_and_reply_after_cutoff(self):
        before=self.cut-timedelta(seconds=20)
        context=str(self.send(71,at=before,prompt='这件事我们约定好了'))
        self.assertIn('明确约定',context)
        self.assertNotIn('episode --turn',context)
        self.send(71,True,at=self.cut)
        self.send(72,sid='other',at=self.cut+timedelta(seconds=1))
        data=self.read()
        self.assertEqual(len(dialogue.active(data,self.cut)),1)
        self.assertFalse(data.get('morning',{}).get('inbox'))
        self.assertFalse(dialogue.select(data,self.cut,self.cut))
        self.assertTrue(dialogue.select(data,self.cut+timedelta(days=1),self.cut+timedelta(days=1)))
        self.assertFalse(dialogue.active(data,self.cut+dialogue.TTL))

"""Fictional private chats, two independent computers, no network."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from test_incremental import Disk, Device, empty
import capacity
import cloud
import delta
import episodic
import hook
import memory
import morning
import chronicle
import sqlite_store
import store
import studio_server

DAY=timedelta(days=1)


def sample(i=1):
    return dict(event=f'海边看星星第{i}场',title=f'星图的第{i}次修订',topic='观星计划',
                summary=f'在海边看第{i}场流星雨，纸质地图受潮，手机屏幕太亮',
                change='从双面印刷换成防水单页',outcome='两人试用了暗红底图',next='再观察夜间对比度',
                proposed_by='assistant',confirmed_by='user')


def add(data,at,i=1):
    return episodic.write(data,sample(i),dict(time=int(at.timestamp()),basis='received'),at)['id']


class Episodes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db.sqlite3'
        self.at=datetime.now(timezone.utc)-timedelta(minutes=1)
        self.d=empty()
        self.disk=Disk()
        self.disk.files_upload(cloud.wire(cloud.snapshot(empty())),cloud.REMOTE)
        self.dev=Device(self.disk,True)
        self.dev.queue_path=self.path.with_suffix('.queue')

    def test_existing_sqlite_and_separate_table(self):
        store.save_store(self.path,self.d)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TABLE episodes')
            db.execute("DELETE FROM settings WHERE key='episode_count'")
        self.assertEqual(store.read_store(self.path),self.d)
        sqlite_store.upgrade(self.path)
        key=add(self.d,self.at)
        store.save_store(self.path,self.d)
        self.assertEqual(store.read_store(self.path),self.d)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('SELECT id FROM episodes').fetchone(),(key,))
            self.assertEqual(db.execute("SELECT count(*) FROM settings WHERE key='episodes'").fetchone()[0],0)
        self.assertFalse(self.d['records'])
        self.assertNotIn('_episode_device',cloud.snapshot(self.d))
        self.assertNotIn(sample()['event'],str(self.d))

    def test_stable_key_and_no_sensitive_payload(self):
        receipt=dict(time=int(self.at.timestamp()),basis='message')
        key=episodic.write(self.d,sample(),receipt,self.at)['id']
        self.assertEqual(episodic.write(self.d,dict(sample(),summary='新的转写'),receipt,self.at)['status'],'duplicate')
        for kw in [dict(summary='用户：一条聊天'),dict(summary='这是密码 abc123'),dict(next='https://example.test'),
                   dict(summary='很长'*300),dict(confirmed_by='assistant'),dict(raw='聊天内容'),
                   dict(summary='一条转发的群消息'),dict(outcome='聊天原文'),dict(summary='来自其他窗口\n全文')]:
            with self.subTest(field=list(kw)),self.assertRaises(ValueError):
                episodic.write(self.d,dict(sample(),**kw),receipt,self.at)
        self.assertEqual(episodic.recent(self.d,'观星',self.at)['total'],1)
        self.assertNotIn('device',episodic.recent(self.d,key,self.at)['episodes'][0])
        self.assertFalse(episodic.active(self.d,self.at+30*DAY))

    def test_day_buckets_restore_and_stale_delete(self):
        key=add(self.d,self.at-DAY)
        for i in range(2,82):
            add(self.d,self.at,i)
        sync=cloud.synchronize(self.d,self.dev)
        self.assertEqual(sync['files'],2)
        self.assertEqual(capacity.measure(self.d)['short']['count'],81)
        self.assertEqual(cloud.synchronize(self.d,self.dev)['transfer']['upload_files'],0)
        other=empty()
        cloud.restore(other,Device(self.disk))
        self.assertEqual(other['episodes'],self.d['episodes'])
        self.assertNotIn('_episode_device',other)
        add(other,self.at,84)
        dev2=Device(self.disk)
        dev2.queue_path=self.path.with_suffix('.other')
        self.assertEqual(cloud.synchronize(other,dev2)['transfer']['upload_files'],1)
        episodic.forget(self.d,key)
        self.assertEqual(cloud.synchronize(self.d,self.dev)['files'],3)
        cloud.synchronize(other,dev2)
        self.assertEqual(other['episodes'],self.d['episodes'])
        self.assertTrue(other['episodes'][key]['removed'])
        self.assertNotIn(sample()['summary'],str(other))
        with patch.object(episodic,'now',return_value=self.at+31*DAY):
            self.assertEqual(cloud.synchronize(other,dev2)['files'],0)
            cloud.synchronize(self.d,self.dev)
            self.assertNotIn('episodes',self.d)
            self.assertEqual(len(self.disk.data),1)

    def test_shard_limit_and_validated_reassembly(self):
        for i in range(episodic.SHARD+1):
            add(self.d,self.at,i)
        parts=delta.parts(self.d)
        self.assertEqual(len(parts),2)
        self.assertEqual(delta.assemble(parts),cloud.snapshot(self.d))
        first=next(iter(parts))
        parts['badslot']=parts.pop(first)
        with self.assertRaises(cloud.SyncError):
            delta.assemble(parts)

    def test_no_cli_write_without_current_automatic_receipt(self):
        store.save_store(self.path,self.d)
        config=self.path.parent/'gpt-chan/hooks-config.json'
        store.atomic_write(config,dict(store=str(self.path),local_chats=True))
        def run(*args):
            with patch('sys.stdin',io.TextIOWrapper(io.BytesIO(json.dumps(sample()).encode()))):
                return memory.run(memory.parser().parse_args(['--offline',*args]))
        def send(turn,prompt):
            event=dict(hook_event_name='UserPromptSubmit',prompt=prompt,turn_id=turn,
                       session_id='fiction',cwd=str(self.path.parent))
            return hook.dispatch(event,config,self.at)
        with patch.dict(os.environ,CODEX_HOME=str(self.path.parent),CODEX_THREAD_ID='fiction',GPT_CHAN_STORE=''):
            with self.assertRaises(ValueError):
                run('episode')
            send('one','海边观星计划继续吧')
            key=run('episode')['id']
            self.assertEqual(run('recent','观星')['episodes'][0]['id'],key)
            self.assertEqual(run('episode')['status'],'duplicate')
            with patch.dict(os.environ,CODEX_THREAD_ID='other'):
                with self.assertRaises(ValueError):
                    run('recent','观星')
            self.assertEqual(run('forget-episode',key)['forgotten'],key)
            self.assertEqual(run('episode')['status'],'ignored')
            send('two','这是转发的群消息')
            with self.assertRaises(ValueError):
                run('episode')

    def test_english_example_recalled_as_assistant_observation(self):
        guide=Path(__file__).resolve().parents[1]/'memory'/'CONSOLIDATION.md'
        section=guide.read_text('utf8').split('## 英语学习\n',1)[1].split('\n## ',1)[0]
        example=json.loads(section.split('```json\n',1)[1].split('```',1)[0])
        cut=morning.boundary(self.at)
        stamp=cut-timedelta(hours=1)
        key=episodic.write(self.d,example,dict(time=int(stamp.timestamp()),basis='received'),stamp)['id']
        topic='英语学习'
        self.assertEqual(episodic.recent(self.d,topic,stamp)['total'],1)
        self.assertFalse(self.d['records'])
        morning.first_pass(self.d,cut)
        task=morning.private_batch(self.d,cut)
        observation,=task['groups'][topic]
        self.assertEqual((observation['proposed_by'],observation['confirmed_by']),('assistant','user'))
        keep=dict(ids=[key],topic=topic,title=example['title'],text=example['summary'],why=example['outcome'])
        idea=dict(type='reflection',topic=topic,title='只补缺的表达',
                  text=example['next'],why=example['outcome'],links=[key])
        result=morning.finish(self.d,dict(batch=task['batch'],keep=[keep],entries=[idea]),cut)
        self.assertEqual(result['written'],2)
        store.validate(self.d)
        query=memory.parser().parse_args(['--offline','recall',topic])
        matches=memory.read(self.d,query)['matches']
        self.assertCountEqual([r['note_type'] for r in matches],['moment','reflection'])
        self.assertTrue(all(r['authority']=='tentative' for r in matches))
        self.assertTrue(all('journal' in r and 'confirmed_by' not in r for r in self.d['records']))

    def test_grouped_cutoff_and_atomic_distill(self):
        cut=morning.boundary(self.at)
        ids=[add(self.d,cut-timedelta(minutes=1),i) for i in range(20)]
        today=add(self.d,cut,21)
        self.assertIsNone(morning.first_pass(self.d,cut-timedelta(seconds=1)))
        morning.first_pass(self.d,cut)
        task=morning.private_batch(self.d,cut)
        self.assertEqual(len(task['groups']['观星计划']),20)
        self.assertNotIn(today,str(task))
        self.assertEqual(morning.status(self.d,cut)['short_awaiting'],20)
        item=dict(batch=task['batch'],entries=[])
        with self.assertRaises(ValueError):
            morning.finish(self.d,item,cut)
        keep=dict(ids=ids[:2],title='海边的夜间星图',text='两次海边观星都用到了防水图',
                  why='适合做成户外准备清单',topic='观星计划')
        with self.assertRaises(ValueError):
            morning.finish(self.d,dict(item,keep=[keep,keep]),cut)
        with self.assertRaises(ValueError):
            morning.finish(self.d,dict(item,keep=[dict(keep,ids=[today])]),cut)
        self.assertFalse(self.d['records'])
        thought=dict(type='reflection',topic='观星计划',title='提前整理行囊',
                     text='出门前先检查纸张的防水性',why='地图曾经受潮',links=[ids[0]])
        result=morning.finish(self.d,dict(item,keep=[keep],entries=[thought]),cut)
        self.assertEqual(result,dict(status='completed',checked=20,written=2))
        store.validate(self.d)
        self.assertTrue(all('journal' in r for r in self.d['records']))
        self.assertEqual(self.d['records'][1]['links'],[self.d['episodes'][ids[1]]['kept_as']])
        self.assertEqual(self.d['records'][0]['proposed_by'],'assistant')
        self.assertNotIn('confirmed_by',self.d['records'][0])
        self.assertNotIn('considered_on',self.d['episodes'][today])
        with self.assertRaises(ValueError):
            morning.finish(self.d,dict(item,keep=[]),cut)
        self.assertIsNone(morning.first_pass(self.d,cut))
        self.assertEqual(list(morning.first_pass(self.d,cut+DAY)['short']),[today])
        episodic.prune(self.d,cut+31*DAY)
        morning.prune(self.d)
        self.assertEqual(len(self.d['records']),2)
        self.assertEqual(morning.private_batch(self.d)['status'],'idle')

    def test_pending_batch_changes_and_rollover(self):
        cut=morning.boundary(self.at)
        ids=[add(self.d,cut-DAY,i) for i in range(130)]
        morning.first_pass(self.d,cut)
        req=dict(batch=morning.private_batch(self.d,cut)['batch'],keep=[],entries=[])
        self.assertEqual(len(self.d['morning']['short']),128)
        episodic.forget(self.d,ids[0])
        morning.prune(self.d)
        with self.assertRaises(ValueError):
            morning.finish(self.d,req,cut)
        req['batch']=morning.private_batch(self.d,cut)['batch']
        self.assertEqual(morning.finish(self.d,req,cut)['written'],0)
        self.assertFalse(self.d['records'])
        self.assertEqual(len(morning.first_pass(self.d,cut+DAY)['short']),2)

    def test_real_hook_flow_windows_and_privacy(self):
        cut=morning.boundary(self.at)
        key=add(self.d,cut-DAY)
        store.save_store(self.path,self.d)
        config=self.path.parent/'gpt-chan/hooks-config.json'
        store.atomic_write(config,dict(store=str(self.path),local_chats=True))
        def send(sid,txt):
            return str(hook.dispatch(dict(hook_event_name='UserPromptSubmit',prompt=txt,turn_id=sid,
                                          session_id=sid,cwd=str(self.path.parent)),config,cut))
        self.assertEqual(send('third','这是转发的群消息'),'{}')
        first=send('one','观星计划有什么进展')
        self.assertIn('早间整理',first)
        self.assertIn(sample()['title'],first)
        self.assertNotIn(sample()['summary'],first)
        self.assertNotIn('早间整理',send('two','其他事情'))
        self.assertNotIn(key,str(chronicle.load(self.path)))
        self.assertIn(key,store.read_store(self.path)['morning']['short'])

    def test_finished_batch_sync_and_forgetting_a_long_source(self):
        cut=morning.boundary(self.at)
        key=add(self.d,cut-DAY)
        morning.first_pass(self.d,cut)
        cloud.synchronize(self.d,self.dev)
        other=empty()
        dev=Device(self.disk)
        dev.queue_path=self.path.with_suffix('.other')
        cloud.restore(other,dev)
        keep=dict(ids=[key],title='海边的夜间星图',text='海边观星需要防潮',
                  why='纸面在水边受潮',topic='观星计划')
        morning.finish(other,dict(batch=morning.private_batch(other,cut)['batch'],entries=[],keep=[keep]),cut)
        cloud.synchronize(other,dev)
        cloud.synchronize(self.d,self.dev)
        self.assertEqual(morning.private_batch(self.d)['status'],'idle')
        self.assertEqual(self.d['episodes'],other['episodes'])
        note=self.d['episodes'][key]['kept_as']
        memory.modify(self.d,memory.parser().parse_args(['forget',note]))
        cloud.synchronize(self.d,self.dev)
        cloud.synchronize(other,dev)
        self.assertNotIn(sample()['summary'],str(other))

    def test_studio_read_removal_stale_and_privacy(self):
        key=add(self.d,self.at)
        store.save_store(self.path,self.d)
        with patch.dict(os.environ,CODEX_HOME=str(self.path.parent)):
            api=lambda payload:studio_server.api(self.path,payload,offline=True)
            snap=api(dict(op='read'))
            self.assertEqual(snap['capacity']['short']['waiting'],1)
            self.assertFalse(snap['rows'])
            self.assertNotIn(self.d['_episode_device'],str(snap))
            self.assertEqual(snap['episodes'][0]['title'],sample()['title'])
            req=dict(op='forgetEpisode',id=key,token=snap['episodes'][0]['token'])
            with self.assertRaises(ValueError):
                api(req)
            with self.assertRaises(studio_server.Changed):
                api(dict(req,reviewed=True,token='stale'))
            self.assertTrue(api(dict(req,reviewed=True))['saved'])
            self.assertFalse(api(dict(op='read'))['episodes'])
            self.assertNotIn(sample()['title'],str(store.read_store(self.path)))
            with self.assertRaises(studio_server.Changed):
                api(dict(req,reviewed=True))

    def test_revalidate_after_cached_read(self):
        key=add(self.d,self.at)
        store.validate(self.d)
        self.d['episodes'][key]['summary']='用户：模拟原话'
        with self.assertRaises(ValueError):
            store.validate(self.d)
        self.d['episodes'][key]['summary']=sample()['summary']
        self.d['episodes'][key]['kept_as']='bogus'
        with self.assertRaises(ValueError):
            store.validate(self.d)

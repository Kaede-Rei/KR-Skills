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
import sqlite_store
import store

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

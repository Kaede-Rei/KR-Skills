"""Two independent offline stores, one fictional App Folder. No real credentials."""
from contextlib import nullcontext
import json
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest

from test_memory import empty,add
import cloud
import delta
from store import save_store,read_store


class Reply(nullcontext):
    def __init__(self,raw):
        super().__init__()
        self.content=raw


class Disk:
    def __init__(self):
        self.data={}
        self.serial=0
        self.interrupt=False
        self.busy=False
        self.fail_delete=False

    def files_download(self,path):
        raw,rev=self.data[path]
        return NS(size=len(raw),rev=rev),Reply(raw)

    def files_upload(self,raw,path,mode=None,**kwargs):
        if path==cloud.REMOTE and self.interrupt:
            raise OSError('offline')
        if path==cloud.REMOTE and self.busy:
            self.busy=False
            raise cloud.Changed
        if self.data.get(path,(None,None))[1]!=mode:
            raise cloud.Changed
        self.serial+=1
        rev=str(self.serial)
        self.data[path]=raw,rev
        return NS(rev=rev)

    def files_delete_v2(self,path,parent_rev):
        if self.fail_delete:
            raise OSError('offline')
        if self.data[path][1]!=parent_rev:
            raise cloud.Changed
        del self.data[path]


class Device(cloud.Dropbox):
    def __init__(self,disk,upgrade=False):
        self.account='fake/device'
        self.sdk=NS(files=NS(WriteMode=NS(add=None,update=lambda rev:rev)),exceptions=NS(ApiError=LookupError))
        self.client=disk
        self.upgrade=upgrade


class Incremental(unittest.TestCase):
    def setUp(self):
        self.a=empty()
        add(self.a,'coral','sample one')
        add(self.a,'rain','sample two')
        self.a['_previews']={'draft':'local only'}
        self.disk=Disk()
        self.disk.files_upload(cloud.wire(cloud.snapshot(self.a)),cloud.REMOTE)
        self.dev=Device(self.disk,True)
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dev.queue_path=Path(self.temp.name)/'queue.json'

    def start(self):
        report=cloud.synchronize(self.a,self.dev)
        self.assertEqual((report['protocol'],report['files']),(3,2))
        self.assertEqual(len(self.disk.data),3)
        self.assertNotIn(b'local only',b''.join(v[0] for v in self.disk.data.values()))
        self.assertNotIn(b'coral',self.disk.data[cloud.REMOTE][0])
        self.assertFalse(self.dev.queue_path.exists())
        b=empty()
        cloud.restore(b,Device(self.disk))
        self.assertEqual(cloud.snapshot(b),cloud.snapshot(self.a))
        return b

    def test_upgrade_and_two_device_sync(self):
        b=self.start()
        base=self.disk.serial
        r=cloud.synchronize(self.a,Device(self.disk))
        self.assertEqual(self.disk.serial,base)
        self.assertEqual(r['transfer']['download_files'],0)
        self.assertEqual(r['transfer']['upload_bytes'],0)
        add(self.a,'rain','sample three')
        r=cloud.synchronize(self.a,Device(self.disk))
        self.assertEqual(r['transfer']['upload_files'],1)
        self.assertEqual(r['transfer']['download_files'],0)
        self.assertEqual(self.disk.serial,base+2)
        self.assertEqual(len(self.disk.data),3)
        pull=cloud.synchronize(b,Device(self.disk))
        self.assertEqual(pull['transfer']['download_files'],1)
        self.assertEqual(pull['transfer']['upload_bytes'],0)
        self.assertEqual(cloud.snapshot(self.a),cloud.snapshot(b))
        path=Path(self.temp.name)/'data.sqlite3'
        save_store(path,b)
        self.assertEqual(read_store(path),b)

    def test_legacy_waits_for_consent(self):
        add(self.a,'blue','example')
        cloud.synchronize(self.a,Device(self.disk))
        self.assertEqual(len(self.disk.data),1)
        self.assertEqual(json.loads(self.disk.data[cloud.REMOTE][0])['schema_version'],2)

    def test_resume_before_publish(self):
        prev=self.disk.data[cloud.REMOTE]
        self.disk.interrupt=True
        with self.assertRaises(OSError):
            cloud.synchronize(self.a,self.dev)
        self.assertEqual(self.disk.data[cloud.REMOTE],prev)
        self.assertNotIn('coral',self.dev.queue_path.read_text('utf8'))
        self.disk.interrupt=False
        next_run=Device(self.disk,True)
        next_run.queue_path=self.dev.queue_path
        r=cloud.synchronize(self.a,next_run)
        self.assertEqual(r['transfer']['upload_files'],0)
        self.assertFalse(next_run.queue_path.exists())

    def test_revision_conflict_and_rollback(self):
        b=self.start()
        add(self.a,'rain','north')
        add(b,'rain','south')
        self.disk.busy=True
        cloud.synchronize(self.a,self.dev)
        self.assertEqual(len(self.disk.data),3)
        remote=self.disk.data.copy()
        self.assertEqual(cloud.synchronize(b,Device(self.disk))['status'],'conflict')
        self.assertEqual(self.disk.data,remote)
        self.disk.data[cloud.REMOTE]=(cloud.wire(cloud.snapshot(self.a)),'legacy')
        with self.assertRaises(cloud.SyncError):
            cloud.synchronize(self.a,self.dev)

    def test_corrupt_remote_is_not_restored(self):
        self.start()
        path=next(p for p in self.disk.data if p!=cloud.REMOTE)
        self.disk.data[path]=(b'{}',self.disk.data[path][1])
        b=empty()
        with self.assertRaises(cloud.SyncError):
            cloud.restore(b,Device(self.disk))
        self.assertEqual(b,empty())

    def test_forget_and_retry_cleanup(self):
        b=self.start()
        self.a['records']=[r for r in self.a['records'] if r['id']!='rain']
        self.a['tombstones']['rain']='a'*32
        self.disk.fail_delete=True
        self.assertEqual(cloud.synchronize(self.a,self.dev)['transfer']['cleanup_pending'],1)
        self.disk.fail_delete=False
        self.assertEqual(cloud.synchronize(self.a,self.dev)['transfer']['cleanup_pending'],0)
        self.assertNotIn(b'sample two',b''.join(v[0] for v in self.disk.data.values()))
        cloud.synchronize(b,Device(self.disk))
        self.assertEqual(cloud.snapshot(self.a),cloud.snapshot(b))

    def test_reject_foreign_paths(self):
        self.start()
        head=json.loads(self.disk.data[cloud.REMOTE][0])
        next(iter(head['files'].values()))[0]='../foreign'
        self.disk.data[cloud.REMOTE]=(cloud.wire(head),'other')
        with self.assertRaises(cloud.SyncError):
            cloud.restore(empty(),Device(self.disk))

    def test_hook_to_second_sqlite_and_studio_back(self):
        import hook,memory,studio_server
        from store import atomic_write
        from unittest.mock import patch
        root=Path(self.temp.name)
        old=root/'first.json'
        other=root/'second.sqlite3'
        cfg=root/'hooks-config.json'
        self.a.pop('_previews')
        atomic_write(old,self.a)
        self.assertTrue(memory.db.upgrade(old)['verified'])
        for db in (old,other):
            atomic_write(cloud.profile(db),dict(account=self.dev.account,app_key='fake',auto=True))
        atomic_write(cfg,dict(store=str(old),local_chats=True))
        def call(db,*args):
            return memory.run(memory.parser().parse_args(['--store',str(db),*args]))
        event=dict(session_id='fixture',turn_id='test',cwd=str(root),
                   hook_event_name='UserPromptSubmit',prompt='我一直喜欢黑咖啡')
        with patch.object(memory,'hook_config',return_value=cfg),patch.object(
                cloud,'Dropbox',side_effect=lambda *a,**kw:Device(self.disk)):
            self.assertEqual(call(old,'sync','--upgrade-cloud')['files'],2)
            hook.dispatch(event,cfg)
            # In SQLite the active assistant, not a regex, has to propose the observation.
            import signals
            from datetime import datetime,timezone
            local=read_store(old)
            self.assertEqual(len(local['records']),2)
            now=datetime.now(timezone.utc)
            turn=signals.current_event(old,'fixture',now)
            signals.capture(local,dict(basis='pattern',kind='preference',topic='早餐饮品',title='饮品选择',
                            summary='日常早餐偏爱黑咖啡',event='周末早餐',proposed_by='user'),'fixture',turn,now)
            from store import save_store
            save_store(old,local)
            call(old,'sync')
            hook.dispatch(dict(event,hook_event_name='Stop',prompt=None),cfg)
            self.assertEqual(call(other,'restore')['count'],3)
            self.assertNotIn('咖啡',json.dumps(read_store(other),ensure_ascii=False))
            view=studio_server.api(other,{'op':'read'})
            r=next(item for item in view['rows'] if item['id']=='coral')
            report=studio_server.api(other,dict(op='pin',id=r['id'],token=r['token'],reviewed=True))
            self.assertEqual(report['sync'],'synced')
            self.assertEqual(call(old,'sync')['transfer']['download_files'],1)
            self.assertTrue(memory.lookup(read_store(old),'coral')['pinned'])
            self.assertTrue(read_store(old)['_previews'])

import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import capacity
import cloud
from store import validate


class Budget(unittest.TestCase):
    def test_wire_sizes_exclude_previews_and_private_fields(self):
        d=dict(schema_version=2,records=list(capacity.samples().values()),revision=0,tombstones={'gone':'a'*32})
        validate(d)
        first=capacity.measure(d)
        d['_previews']={'something':'本机预览'}
        measured=capacity.measure(d)
        self.assertEqual(measured['bytes'],len(cloud.wire(cloud.snapshot(d))))
        self.assertEqual(measured['bytes'],first['bytes'])
        self.assertGreater(measured['preview_local_bytes'],0)
        self.assertEqual(sum(g['bytes'] for g in measured['groups'].values())+measured['framework'],measured['bytes'])
        self.assertNotIn('观星',str(measured))
        self.assertEqual(measured['groups']['formal']['count'],2)

    def test_pre_review_is_a_subset_not_an_extra_copy(self):
        records=capacity.samples()
        d=dict(schema_version=2,records=list(records.values()),revision=0,tombstones={})
        pending=len(cloud.wire(records['pending']))
        before=capacity.measure(d)
        self.assertEqual(before['outstanding'],dict(candidates=1,moments=0,bytes=pending))
        records['note'].pop('considered_on')
        current=capacity.measure(d)
        self.assertEqual(current['outstanding']['bytes'],pending+len(cloud.wire(records['note'])))
        self.assertEqual(current['outstanding']['moments'],1)
        self.assertEqual(current['bytes'],len(cloud.wire(cloud.snapshot(d))))
        records['note']['journal']['shelved']=True
        self.assertEqual(capacity.measure(d)['outstanding']['moments'],0)

    def test_sqlite_and_last_sync_are_distinct(self):
        import tempfile
        from test_incremental import Device,Disk
        from store import save_store
        from test_memory import add,empty
        d=empty()
        add(d,'test','example')
        files=Disk()
        files.files_upload(cloud.wire(cloud.snapshot(d)),cloud.REMOTE)
        cloud.synchronize(d,Device(files,True))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'data.sqlite3'
            save_store(p,d)
            budget=capacity.measure(d,p)['disk']
            self.assertEqual(budget['engine'],'SQLite')
            self.assertEqual(budget['local_bytes'],p.stat().st_size)
            self.assertEqual(budget['synced_bytes'],sum(len(raw) for raw,_ in files.data.values()))
            self.assertEqual(budget['index_bytes'],len(files.data[cloud.REMOTE][0]))
            self.assertEqual(budget['dirty_count'],0)
            self.assertNotIn(str(p),str(budget))
            self.assertNotIn('fake/device',str(budget))
            add(d,'test','example plus one')
            dirty=capacity.measure(d,p)['disk']
            self.assertEqual(dirty['dirty_count'],1)
            self.assertEqual(dirty['synced_bytes'],budget['synced_bytes'])
            self.assertGreater(dirty['estimated'],budget['estimated'])

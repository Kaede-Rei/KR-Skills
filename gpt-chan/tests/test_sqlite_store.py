import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import sqlite_store as db
import memory,cloud,chronicle,store
from test_cloud_check import sample


class DeviceLibrary(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.old=self.root/'示例 文档.json'
        self.new=self.old.with_suffix('.sqlite3')
        self.data=sample()
        self.data['_previews']={self.data['records'][-1]['id']:dict(title='本地提示')}
        self.data['_sync']=cloud._sync_state(self.data,'demo/user','one')
        store.atomic_write(self.old,self.data)

    def run_cli(self,*args):
        return memory.run(memory.parser().parse_args(['--offline','--store',str(self.old),*args]))

    def test_roundtrip_offline_crud_and_stable_sidecars(self):
        self.assertTrue(self.run_cli('upgrade-local')['verified'])
        self.assertEqual(self.run_cli('status')['engine'],'sqlite')
        self.assertEqual(self.run_cli('upgrade-local')['status'],'current')
        self.assertEqual(self.data,store.read_store(self.new))
        self.assertEqual(self.data,store.read_store(self.old))
        self.assertEqual(self.new.read_bytes()[:15],b'SQLite format 3')
        self.assertEqual(json.loads(self.old.read_text('utf8')),db.MARKER)
        self.assertEqual(chronicle.file(self.old),chronicle.file(self.new))
        self.assertEqual(cloud.profile(self.old),cloud.profile(self.new))
        self.run_cli('forget','example')
        self.assertIn('example',store.read_store(self.new)['tombstones'])
        self.assertNotIn(b'private note',self.new.read_bytes())
        self.assertEqual(len(self.run_cli('candidates')['candidates']),1)

    def test_failed_import_never_replaces_original(self):
        before=self.old.read_bytes()
        with patch.object(db,'read',return_value=dict(self.data,revision=77)):
            with self.assertRaises(ValueError):
                self.run_cli('upgrade-local')
        self.assertEqual(before,self.old.read_bytes())
        self.assertFalse(self.new.exists())
        with patch.object(store,'atomic_write',side_effect=OSError('power loss')):
            with self.assertRaises(OSError):
                self.run_cli('upgrade-local')
        self.assertEqual(self.data,store.read_store(self.old))
        self.assertTrue(self.run_cli('upgrade-local')['verified'])

    def test_stale_tx_and_reject_bad_target(self):
        self.run_cli('upgrade-local')
        stale=store.read_store(self.old)
        self.run_cli('forget','example')
        with self.assertRaises(ValueError):
            store.save_store(self.old,stale)
        self.assertIn('example',store.read_store(self.old)['tombstones'])
        self.new.unlink()
        with self.assertRaises(ValueError):
            self.run_cli('status')

    def test_refuse_repository_and_symlink(self):
        (self.root/'.git').mkdir()
        with self.assertRaises(ValueError):
            self.run_cli('upgrade-local')
        self.assertFalse(self.new.exists())

    def test_reject_second_database_over_shared_sidecars(self):
        with self.assertRaises(ValueError):
            store.read_store(self.new)
        self.assertFalse(self.new.exists())
        self.assertEqual(store.read_store(self.old),self.data)

    def test_failed_initial_write_is_retryable(self):
        blank=self.root/'blank.sqlite3'
        with patch.object(db,'read',side_effect=ValueError('failed check')):
            with self.assertRaises(ValueError):
                db.write(blank,self.data)
        self.assertFalse(blank.exists())
        db.write(blank,self.data)
        self.assertEqual(db.read(blank),self.data)

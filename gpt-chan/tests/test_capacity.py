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

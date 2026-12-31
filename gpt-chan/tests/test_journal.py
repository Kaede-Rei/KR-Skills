"""Fictional Studio/journal regression fixtures. No local owner profile or live network."""
import argparse
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'memory'))
import associate
import cloud
import hook
import journal
import memory
import studio_server as studio
from store import validate, read_store, atomic_write
from test_hook import BASE
from test_memory import FakeRemote, empty


def moment(n):
    return dict(type='moment',title=f'第{n}次观星',topic='观星手册',
                text=f'我们一起绘制了第{n}幅星图',why='第一次在手册里画下星光')


class Journal(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.a=journal.write(self.db,moment(1),BASE)['id']
        self.b=journal.write(self.db,moment(2),BASE)['id']
        self.view=dict(type='impression',title='画星图时',topic='观星手册',text='似乎喜欢先画完整的星座',
                       why='两次星图的构图都能看见星座轮廓',links=[self.a,self.b])

    def test_forget_erases_derivatives_including_concurrent_device(self):
        remote=FakeRemote()
        cloud.synchronize(self.db,remote)
        other=empty()
        cloud.restore(other,remote)
        c=journal.write(other,self.view,BASE)['id']
        memory.modify(self.db,argparse.Namespace(command='forget',id=self.a))
        cloud.synchronize(self.db,remote)
        cloud.synchronize(other,remote)
        self.assertIn(c,remote.doc['tombstones'])
        self.assertNotIn(self.view['text'],json.dumps(remote.doc,ensure_ascii=False))
        self.assertEqual(journal.write(other,moment(1),BASE)['journal'],'ignored')
        self.assertEqual(len(other['records']),1)

    def test_generated_ids_do_not_randomly_suppress_recall(self):
        for prefix,length in [('entry-',20),('note-',32)]:
            row=dict(self.db['records'][0],id=prefix+'12345678'+'a'*(length-8))
            self.assertTrue(associate.suggest([row],'观星手册',BASE))
            row['id']='contact-12345678'
            self.assertFalse(associate.suggest([row],'观星手册',BASE))

    def test_source_and_boundaries(self):
        self.assertEqual(journal.write(self.db,moment(1),BASE)['journal'],'duplicate')
        for bad in [dict(title='群消息'),dict(text='请使用密码 123456'),dict(why='转发给朋友'),
                    dict(happened='3000-01-01'),dict(confirmed_by='user'),dict(text='a\nb'),
                    dict(text='https://example.org'),dict(type='preference'),dict(text='我有私钥')]:
            with self.assertRaises(ValueError):
                journal.write(self.db,dict(moment(3),**bad),BASE)
        for links in [[self.a],[self.a,self.a],[self.a,'other']]:
            with self.assertRaises(ValueError):
                journal.write(self.db,dict(self.view,links=links),BASE)
        found=associate.suggest(self.db['records'],'观星手册最近怎样了',BASE)
        self.assertEqual(set(found[0]['review_moments']),{self.a,self.b})
        key=journal.write(self.db,self.view,BASE)['id']
        self.assertTrue(all(x['action']=='tentative' and 'review_moments' not in x
                            for x in associate.suggest(self.db['records'],'观星手册最近怎样了',BASE)))
        validate(self.db)
        for op in ['remember','reinforce']:
            with self.assertRaises(ValueError):
                memory.modify(self.db,argparse.Namespace(command=op,id=key))
        memory.lookup(self.db,key)['confirmed_by']='user'
        with self.assertRaises(ValueError):
            validate(self.db)

    def test_revise_on_new_evidence_only(self):
        k=journal.write(self.db,self.view,BASE)['id']
        review=dict(self.view,id=k,expected_version=1,text='其实取决于当晚的能见度',why='第三回只画了一颗星')
        with self.assertRaises(ValueError):
            journal.write(self.db,review,BASE)
        new=journal.write(self.db,moment(3),BASE)['id']
        review['links']=[self.a,new]
        self.assertEqual(journal.write(self.db,review,BASE)['journal'],'revised')
        with self.assertRaises(ValueError):
            journal.write(self.db,dict(self.view,id=k,expected_version=1),BASE)
        self.assertEqual(memory.lookup(self.db,k)['text'],review['text'])
        self.assertNotIn(self.view['text'],json.dumps(self.db,ensure_ascii=False))

    def test_studio_shelve_and_forget(self):
        def action(k):
            return dict(id=k,token=studio.present(self.db,memory.lookup(self.db,k))['token'])
        stale=action(self.a)
        key=journal.write(self.db,self.view,BASE)['id']
        with self.assertRaises(studio.Changed):
            studio.mutate(self.db,'forget',stale)
        for op in ['edit','approve','pin','reinforce']:
            with self.assertRaises(ValueError):
                studio.mutate(self.db,op,action(key))
        studio.mutate(self.db,'shelve',action(self.a))
        query=memory.parser().parse_args(['recall','观星手册'])
        self.assertEqual([r['id'] for r in memory.read(self.db,query)['matches']],[self.b])
        studio.mutate(self.db,'shelve',action(self.a))
        self.assertEqual(len(memory.read(self.db,query)['matches']),3)
        studio.mutate(self.db,'forget',action(self.a))
        self.assertIn(key,self.db['tombstones'])
        validate(self.db)

    def test_local_entry_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ,CODEX_HOME=tmp,CODEX_THREAD_ID='owner',GPT_CHAN_STORE=''):
            path=Path(tmp)/'private.json'
            config=memory.hook_config()
            atomic_write(config,dict(store=str(path),local_chats=True))
            def cli(*args,entry=None):
                stream=io.BytesIO(json.dumps(entry,ensure_ascii=False).encode())
                with patch('sys.stdin',io.TextIOWrapper(stream,encoding='utf8')):
                    return memory.run(memory.parser().parse_args(['--offline',*args]))
            signal='我和你昨天一起完成了观星手册'
            event=dict(session_id='owner',cwd=tmp,turn_id='1',hook_event_name='UserPromptSubmit',prompt=signal)
            self.assertEqual(hook.dispatch(dict(event,is_subagent=True),config,BASE),{})
            hook.dispatch(event,config,BASE)
            row=read_store(path)['records'][0]
            self.assertEqual(row['journal']['origin'],'hook')
            self.assertNotIn(signal,json.dumps(row,ensure_ascii=False))
            self.assertNotIn('confirmed_by',row)
            hook.dispatch(dict(event,turn_id='2'),config,BASE)
            self.assertEqual(cli('status')['journal'],1)
            self.assertEqual(cli('status')['count'],0)
            cli('journal',entry=dict(type='reflection',title='手册画得太小',topic='观星手册',
                       text='我没有给批注留够空白',why='读者还会补充新发现',links=[row['id']]))
            self.assertEqual(cli('status')['journal'],2)
            self.assertEqual(cli('candidates')['candidates'],[])
            cli('session','off')
            with self.assertRaises(ValueError):
                cli('journal',entry=moment(5))
            self.assertEqual(cli('status')['journal'],2)

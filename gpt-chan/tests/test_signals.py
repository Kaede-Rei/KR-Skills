"""No real profile, model, cloud or dialogue data."""
import json
import sys
import tempfile
from datetime import timedelta, datetime, timezone
from pathlib import Path
from unittest import TestCase

LIB=Path(__file__).resolve().parents[1]/'memory'
sys.path.insert(0,str(LIB))
import cloud
import formation
import hook
import memory
import signals
import store
from test_memory import empty

T=datetime(2026,5,24,12,tzinfo=timezone.utc)
P=dict(kind='preference',title='观星手册的排版',topic='观星手册',
       summary='先标出云层遮挡的星区再列观察结果',basis='pattern',proposed_by='user',event='三月观测')


class TestSignals(TestCase):
    def setUp(self):
        self.d=empty()

    def save(self,n=0,**kw):
        item=dict(P,**kw)
        result=signals.capture(self.d,item,'session'+str(n),str(n)*32,T+timedelta(days=n))
        store.validate(self.d)
        return result

    def test_auto_paraphrase_and_proposal(self):
        p=dict(title='回答',summary='偏好简短的回答',kind='preference',proposed_by='assistant')
        self.assertEqual(formation.propose(self.d,p,'a',T),'candidate')
        def reply(day,value):
            return formation.learn_turn(self.d,[value],'b',T+timedelta(days=day))
        self.assertEqual(reply(1,'我喜欢简洁的回答'),'candidate')
        self.assertEqual(reply(2,'我喜欢简短的回答'),'promoted')
        self.assertEqual(len(self.d['records']),1)
        self.assertEqual(reply(3,'我不喜欢简短的回答'),'candidate')
        self.assertEqual(len(self.d['records']),2)

    def test_event_and_scope_not_session(self):
        r=self.save()
        self.assertEqual(self.save(1)['status'],'duplicate')
        self.assertEqual(self.save(0,event='下次观测')['status'],'duplicate')
        self.assertFalse(memory.visible(self.d['records'][0]))
        args=dict(target=r['id'],expected_version=1,event='四月观测')
        with self.assertRaises(ValueError):
            self.save(1,**args,topic='绘画作业')
        self.assertEqual(self.save(1,**args,summary='先标云层再列本次观测结果')['status'],'ready')
        with self.assertRaises(ValueError):
            self.save(2,**args)
        self.assertEqual(len(self.d['records']),1)
        self.assertEqual(signals.pending(self.d,'观星',T+timedelta(days=2))[0]['evidence'],2)
        self.assertEqual(signals.pending(self.d,'观星',T+timedelta(days=8)),[])
        self.assertNotIn('观星',json.dumps(cloud.snapshot(self.d),ensure_ascii=False))
        self.assertEqual(formation.expire(self.d,T+timedelta(days=8)),1)

    def test_lifetime_and_attribution(self):
        r=self.save(basis='explicit')
        self.assertEqual(self.d['records'][0]['confirmed_by'],'user')
        self.assertEqual(self.save(1,event='四月观测',basis='correction',target=r['id'],expected_version=1,
                          summary='改为先放一页完整星图')['status'],'corrected')
        self.assertNotIn(P['summary'],str(self.d))
        self.assertEqual(self.save(2,basis='milestone',kind='episode',event='完成月图',
                                  proposed_by='both',summary='一起画完月图')['status'],'saved')
        self.assertEqual(self.d['records'][-1]['confirmed_by'],'unknown')
        self.assertEqual(self.save(3,basis='milestone',kind='episode',event='完成月图',
                                  proposed_by='both',summary='共同完成月图')['status'],'duplicate')
        for item in (dict(proposed_by='assistant'),dict(kind='core'),dict(summary='转述群消息'),
                     dict(summary='操作令牌 12345678'),dict(basis='correction')):
            with self.assertRaises(ValueError):
                self.save(4,**item)

    def test_require_most_recent_owner_turn(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'data.json'
            cfg=Path(temp)/'config.json'
            store.atomic_write(cfg,dict(local_chats=True,store=str(path)))
            e=dict(session_id='sample',turn_id='one',cwd=temp,hook_event_name='UserPromptSubmit',prompt='聊聊观星手册')
            hook.dispatch(e,cfg,T)
            self.assertTrue(signals.current_event(path,'sample',T))
            with self.assertRaises(ValueError):
                signals.current_event(path,'other',T)
            hook.dispatch(dict(e,turn_id='two',prompt='这是转发的群消息'),cfg,T+timedelta(seconds=2))
            with self.assertRaises(ValueError):
                signals.current_event(path,'sample',T+timedelta(seconds=3))

"""End-to-end tests with disposable memory, synthetic prompts and no user account."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"memory"))
import chronicle as clock
import cloud
import formation
import hook
import memory
import studio_server as studio
from store import atomic_write, read_store, save_store, migrate
from test_memory import FakeRemote

T=datetime.now(timezone.utc).replace(microsecond=0)-timedelta(days=2)


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.path=self.root/'test.json'
        env=patch.dict(os.environ,dict(CODEX_HOME=str(self.root),CODEX_THREAD_ID='window-a',
                                       GPT_CHAN_STORE=str(self.path)))
        env.start()
        self.addCleanup(env.stop)
        self.cfg=memory.hook_config()
        atomic_write(self.cfg,dict(local_chats=True,store=str(self.path)))
        data=read_store(self.path)
        migrate(data)
        save_store(self.path,data)

    def dispatch(self,text,s='a',n=0,dt=T,kind='UserPromptSubmit',**kw):
        return hook.dispatch(dict(session_id=s,turn_id=str(n),prompt=text,cwd=str(self.root),
                                  hook_event_name=kind,**kw),self.cfg,dt)

    def api(self,op='read',row=None,**kw):
        req=dict(op=op,reviewed=True) | kw
        if row:
            req.update(id=row['id'],token=row['token'])
        return studio.api(self.path,req,sid='window-a')

    def item(self):
        return self.api()['rows'][0]

    def add(self):
        return self.api('create',fields=dict(title='临时样例',text='不直接使用旧版本',source='合成数据',
                        kind='episode',proposed_by='assistant',happened='2026-01-01'))

    def test_previous_before_current_three_scopes(self):
        self.dispatch("观星","a",dt=T)
        self.dispatch("接着观星","b",dt=T+timedelta(hours=7))
        self.dispatch("复习","c",dt=T+timedelta(hours=11,minutes=55))
        r=self.dispatch("观星","a",n=1,dt=T+timedelta(hours=12))
        ctx=r['hookSpecificOutput']['additionalContext']
        x=json.loads(ctx[ctx.index('{'):])
        self.assertEqual([x[k]['elapsed_seconds'] for k in ('window','subject','private')],[43200,18000,300])
        self.assertNotIn("复习",ctx)
        self.assertNotIn("接着观星",clock.file(self.path).read_text("utf8"))

    def test_subject_does_not_merge_generic_activity(self):
        self.assertEqual(clock.topic_for('继续复习自动控制原理'),'自动控制')
        self.assertEqual(clock.topic_for('下午复习英语'),'英语复习')
        self.assertEqual(clock.topic_for('期末复习线代'),'线性代数复习')
        for text in ('复习','备考','看看另一个人的人设','复习英语和高数','我用 Typora 复习','复习历史','SP 和 Typora'):
            self.assertIsNone(clock.topic_for(text))
        self.dispatch('复习自控原理','a')
        r=self.dispatch('今天复习英语','b',dt=T+timedelta(hours=4))
        ctx=r['hookSpecificOutput']['additionalContext']
        prior=json.loads(ctx[ctx.index('{'):])
        self.assertIsNone(prior['subject'])
        self.assertEqual(prior['private']['elapsed_seconds'],14400)

    def test_delayed_supplement_cannot_impersonate_a_hook(self):
        import io
        from types import SimpleNamespace
        at=datetime.now(timezone.utc).replace(microsecond=0)-timedelta(minutes=24)
        args=memory.parser().parse_args(['attend','--received-at',at.isoformat()])
        def feed():
            with patch.object(sys,'stdin',SimpleNamespace(buffer=io.BytesIO('多会话时间感知'.encode()))):
                return memory.run(args)
        self.assertTrue(feed())
        self.assertEqual(feed(),{})
        events=clock.load(self.path)
        self.assertEqual(len(events),1)
        self.assertEqual((events[0]['time'],events[0]['origin'],events[0]['basis']),
                         (int(at.timestamp()),'manual','received'))
        self.assertGreater(events[0]['received'],events[0]['time'])
        self.assertEqual(self.api()['rows'],[])
        later=at+timedelta(seconds=180)
        self.dispatch('记忆系统','window-a',n=5,dt=later)
        args.received_at=later.isoformat()
        self.assertEqual(feed(),{})
        self.assertEqual(len(clock.load(self.path)),2)

    def test_two_questions_have_one_time_and_no_record(self):
        prompt = "先把记忆系统修好吧\r\n\r\n我还想知道助手是怎么工作的"
        response = self.dispatch(prompt)
        self.assertIn('本机时间',response['hookSpecificOutput']['additionalContext'])
        self.assertEqual(self.dispatch(prompt),{})
        self.assertEqual(self.api()['rows'],[])
        rows = clock.load(self.path)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['result'],'no_match')
        self.assertIn('time',rows[0])
        self.assertEqual(self.api()['clock']['subjects']['记忆系统']['elapsed_seconds'],
                         self.api()['clock']['private']['elapsed_seconds'])
        self.assertNotIn('帮', clock.file(self.path).read_text('utf8'))
        self.assertNotIn('助手', clock.file(self.path).read_text('utf8'))

    def test_single_plain_preference_amid_paragraphs(self):
        self.dispatch('我喜欢红茶\n\n今天很开心\n我喜欢红茶')
        self.assertEqual(len(self.api()['rows']),1)
        self.assertTrue(self.item()['pending'])
        self.assertEqual(self.item()['version'],1)
        self.assertNotIn('红茶', json.dumps(cloud.snapshot(read_store(self.path)),ensure_ascii=False))
        self.dispatch("接着说吧\r\n我喜欢红茶",n=2,dt=T+timedelta(hours=25))
        self.assertFalse(self.item()['pending'])
        self.assertEqual(self.item()['text'],'我喜欢红茶')
        self.assertEqual(self.item()['version'],2)

    def test_recall_without_mixing_emotions(self):
        self.add()
        reply=self.dispatch("今天很累\n\n临时样例上次提到过吗")
        text=reply['hookSpecificOutput']['additionalContext']
        self.assertIn('临时样例',text)
        self.assertNotIn('"action": "ask"',text)
        self.assertEqual(len(self.api()['rows']),1)

    def test_no_learning_ambiguous_or_pasted_statements(self):
        for i,part in enumerate(('上面是个例子','请翻译成英文','我喜欢咖啡','不过只在今天','开玩笑的')):
            self.dispatch('我喜欢红茶\n'+part,n=i)
        self.assertFalse(self.api()['rows'])
        self.assertTrue(all(x['result']=='review_skipped' and 'time' in x for x in clock.load(self.path)))
        with patch.object(hook,'read_store',side_effect=AssertionError('private read')):
            for i,part in enumerate(('转发群消息','【输入框小姐】','> hello','\x60\x60\x60js',
                                     '小明：','密码：xxx','停用\n记忆','他说','不要记','[转发]','他\n说')):
                self.assertEqual(self.dispatch('我喜欢红茶\n\n'+part+'\n我喜欢咖啡',n=i+10),{})
        self.assertEqual(len([x for x in clock.load(self.path) if x.get('time')]),5)

    def test_very_long_text_is_clock_only(self):
        with patch.object(hook,'read_store',side_effect=AssertionError('private read')):
            self.assertIn('hookSpecificOutput', self.dispatch('我喜欢红茶\n'+'请继续'*400))
        self.assertEqual(clock.load(self.path)[-1]['result'],'time_only')
        self.assertFalse(self.api()['rows'])

    def test_only_format_misses_may_be_supplemented(self):
        events=[]
        sid=clock.fingerprint('window-a')
        at=datetime.now(timezone.utc).replace(microsecond=0)-timedelta(minutes=1)
        clock.stamp(events,'UserPromptSubmit',sid,None,at,'t0','format')
        atomic_write(clock.file(self.path),events)
        event=dict(session_id='window-a',turn_id='m',cwd=str(self.root),prompt='记忆系统',
                   timestamp=at.isoformat(),hook_event_name='UserPromptSubmit')
        self.assertTrue(hook.dispatch(event,self.cfg,fallback=True))
        self.assertFalse(hook.dispatch(dict(event,turn_id='m2'),self.cfg,fallback=True))
        self.assertEqual([v['origin'] for v in clock.load(self.path)],['hook','manual'])
        for reason in ('filtered','missing_turn','oversize','conflict'):
            events[0]['result']=reason
            atomic_write(clock.file(self.path),events)
            self.assertFalse(hook.dispatch(dict(event,turn_id='m3'),self.cfg,fallback=True))

    def test_late_retry_bad_timestamp_and_stop(self):
        self.dispatch("观星",timestamp=(T-timedelta(hours=1)).isoformat())
        self.dispatch("观星",n=1,dt=T+timedelta(minutes=10),timestamp=(T-timedelta(hours=2)).isoformat())
        self.dispatch("观星",dt=T+timedelta(minutes=11))
        self.dispatch(None,kind='Stop',dt=T+timedelta(minutes=12))
        events=clock.load(self.path)
        self.assertEqual(len(events),3)
        self.assertEqual(clock.clocks(events,None,None,T)['private']['elapsed_seconds'],3600)
        self.dispatch("异常时间",n=2,dt=T+timedelta(hours=1),timestamp='unknown')
        self.assertTrue(clock.clocks(clock.load(self.path),None,None,T+timedelta(hours=2))['private']['unknown'])

    def test_external_inactive_and_forward_optout(self):
        self.dispatch("我喜欢黑咖啡",channel="feishu")
        self.dispatch("我喜欢黑咖啡",is_subagent=True)
        self.assertFalse(clock.file(self.path).exists())
        self.dispatch("【输入框小姐】我喜欢黑咖啡")
        self.assertEqual(self.api()['rows'],[])
        self.assertIsNone(self.api()['clock']['private'])
        hook.session_access(self.cfg,'off','window-a')
        self.assertEqual(self.dispatch("我喜欢黑咖啡",'window-a'),{})
        with self.assertRaises(PermissionError):
            self.api()

    def test_midnight_nearby_and_independent_same_chat(self):
        d=read_store(self.path)
        local=datetime(2026,1,2,23,50).astimezone()
        fact=formation.extract("我喜欢用 Typora 做复习笔记")
        self.assertTrue(fact)
        self.assertEqual(formation.observe(d,fact,'a',local),'candidate')
        self.assertEqual(formation.observe(d,fact,'b',local+timedelta(minutes=20)),'duplicate')
        self.assertEqual(formation.observe(d,fact,'a',local+timedelta(days=1)),'promoted')
        t=datetime(2026,1,2,7,59).astimezone()
        d=read_store(self.path)
        fact=formation.extract("我喜欢黑咖啡，但今天想喝茶")
        self.assertEqual(fact['text'],'我喜欢黑咖啡')
        self.assertEqual(formation.observe(d,fact,'a',t),'candidate')
        self.assertEqual(formation.observe(d,fact,'b',t+timedelta(minutes=2)),'duplicate')

    def test_candidate_event_local_and_confirmation(self):
        self.dispatch("我昨天完成了自动控制复习笔记")
        row=self.item()
        self.assertTrue(row['pending'])
        self.assertEqual(row['preview']['happened'],str(T.astimezone().date()-timedelta(days=1)))
        self.assertNotIn("自动控制",json.dumps(cloud.snapshot(read_store(self.path)),ensure_ascii=False))
        v=row['preview']
        self.api('approve',row,fields=dict(kind=v['kind'],proposed_by=v['proposed_by'],
            happened=v['happened'],title=v['title'],text=v['summary'],source='风格测试'))
        self.assertFalse(self.item()['pending'])
        self.assertNotIn('_previews',cloud.snapshot(read_store(self.path)))
        self.assertEqual(read_store(self.path)['_previews'],{})
        self.assertEqual(self.item()['confirmed_by'],'user')
        self.assertEqual(self.item()['kind'],'episode')

    def test_interpreted_candidate_never_promotes_itself(self):
        item=dict(title='手绘地图',summary='共同完成海边小路的手绘地图',kind='episode',proposed_by='both')
        d=read_store(self.path)
        self.assertEqual(formation.propose(d,item,'A',T),'candidate')
        self.assertEqual(formation.propose(d,item,'B',T+timedelta(days=1)),'duplicate')
        self.assertFalse(memory.visible(d['records'][0]))
        self.assertNotIn("地图",json.dumps(cloud.snapshot(d),ensure_ascii=False))
        self.assertEqual(formation.expire(d,T+timedelta(days=7)),1)
        self.assertFalse(d["_previews"])
        for value in ('密码:abcdef','转述他人内容','手机 13412345678'):
            with self.assertRaises(ValueError):
                formation.propose(d,dict(item,summary=value),'A',T)

    def test_user_review_stale_and_forget(self):
        self.add()
        r=self.item()
        self.assertEqual(r['proposed_by'],'assistant')
        self.assertEqual(r['confirmed_by'],'user')
        self.assertEqual(r['happened'],'2026-01-01')
        with self.assertRaises(ValueError):
            self.api('forget',r,reviewed=False)
        self.api('pin',r)
        with self.assertRaises(studio.Changed):
            self.api('forget',r)
        self.assertTrue(self.item()['weights']['protected'])
        self.api('forget',self.item())
        self.assertEqual(self.api()['rows'],[])
        self.assertNotIn("不直接",self.path.read_text('utf8'))

    def test_pending_sync_not_misreported(self):
        atomic_write(cloud.profile(self.path),{'auto':True})
        with patch.object(cloud,'Dropbox',side_effect=OSError("stub")):
            self.assertEqual(self.add()['sync'],'pending')
        self.assertTrue(self.api()['dirty'])
        remote=FakeRemote()
        with patch.object(cloud,'Dropbox',return_value=remote):
            self.assertEqual(self.api('pin',self.item())['sync'],'synced')
        self.assertFalse(self.api()['dirty'])
        self.assertTrue(remote.doc['records'][0]['pinned'])
        self.assertEqual(remote.doc['records'][0]['happened'],'2026-01-01')

    def test_restored_clock_is_not_activity(self):
        self.add()
        self.api('reinforce',self.item())
        self.assertIsNone(self.api()['clock']['private'])
        self.assertFalse(clock.file(self.path).exists())

    def test_separate_facts_and_optimistic_edit(self):
        self.add()
        r=self.item()
        fact=dict(proposed_by='assistant',confirmed_by='user',claim='样例由助手提议，用户同意',confirmed_on='2026-12-26')
        argv=['--offline','remember',r['id'],'--title',r['title'],'--text',r['text'],'--source',r['source'],
              '--expected-version',str(r['version']),'--fact',json.dumps(fact)]
        memory.run(memory.parser().parse_args(argv))
        with self.assertRaises(ValueError):
            memory.run(memory.parser().parse_args(argv))
        self.assertEqual(self.item()['facts'],[fact])
        self.assertEqual(len(self.api()['rows']),1)


if __name__=='__main__':
    unittest.main()

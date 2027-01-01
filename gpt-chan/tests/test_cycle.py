"""Model decisions supplied by fixtures only. No history, network or real library."""
import os
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import cloud, cycle, episodic, journal, hook, morning, signals, store, studio_server
from test_episodic import sample, add
from test_incremental import Disk, Device, empty

D=timedelta(days=1)
T=datetime(2030,5,18,6).astimezone()


def note(ids, state='watch', target=None, typ='pattern', support=()):
    item=dict(ids=ids,support=list(support),state=state,title='观星前的准备',
              text='在野外观察前曾先核对路线图',why='来自不同场合的观测准备记录')
    if target:
        item.update(id=target['id'],version=target['version'])
    else:
        item.update(topic='观星计划',type=typ)
    return item


def submit(data,t,choices):
    page=morning.private_batch(data,t)
    return morning.finish(data,dict(batch=page['batch'],entries=[],decisions=choices),t)


def observe(data,t,i):
    return episodic.write(data,dict(sample(i),proposed_by='user'),
                          dict(time=int(t.timestamp()),basis='received'),t)['id']


class Cycle(TestCase):
    def setUp(self):
        self.d=empty()
        self.key=add(self.d,T-D)
        self.start(T)

    def start(self,t):
        return morning.first_pass(self.d,t,semantic=True)

    def create(self,typ='pattern'):
        return submit(self.d,T,[note([self.key],typ=typ)])

    def test_studio_displays_only_actual_reviews_and_counts(self):
        self.create()
        self.start(T+2*D)
        row=self.d['records'][0]
        with tempfile.TemporaryDirectory() as home:
            path=Path(home)/'studio.sqlite3'
            store.save_store(path,self.d)
            ui=studio_server.state(path,store.read_store(path),None,True)
        self.assertEqual(ui['morning']['steps'],[1,3,7,14,30])
        self.assertEqual(ui['morning']['cycle_ids'],[row['id']])
        self.assertTrue(ui['morning']['semantic'])
        c=ui['rows'][0]['journal']['cycle']
        self.assertEqual((len(c['history']),c['state'],c['next_stage']),(1,'watch',3))
        self.assertNotIn('support',c)
        self.assertNotIn(self.key,str(c))

    def test_model_owns_all_stages(self):
        self.create()
        row=self.d['records'][0]
        self.assertFalse(journal.active([row]))
        for n in (3,7,14,30):
            at=T+(n-1)*D
            ids=[observe(self.d,at-D,i=n)] if n in (3,7) else []
            self.start(at)
            opts=morning.private_batch(self.d,at)['candidates']
            self.assertEqual((opts[0]['stage'],opts[0]['required']),(n,True))
            submit(self.d,at,[note(ids,'long' if n==30 else 'watch',opts[0],support=ids)])
            store.validate(self.d)
        row=self.d['records'][0]
        self.assertEqual(journal.active([row]),[row])
        self.assertEqual(row['proposed_by'],'assistant')
        self.assertNotIn('confirmed_by',row)
        self.assertEqual(len(cycle.meta(row)['history']),5)
        self.assertEqual(cycle.public(cycle.meta(row))['support_count'],2)
        self.assertTrue(self.start(T+30*D)['finished'])

    def test_explicit_correction_suppresses_both_layers_now(self):
        self.create()
        target=self.d['records'][0]
        cue=cycle.matching(self.d,'观星计划')[0]
        payload=dict(sample(45),proposed_by='user',withdraw=dict(id=cue['id'],version=cue['version']))
        receipt=dict(time=int(T.timestamp()),basis='message')
        for bad in (dict(payload,proposed_by='assistant'),dict(payload,confirmed_by='none'),
                    dict(payload,topic='旅行安排'),dict(payload,withdraw=dict(id=cue['id'],version=9))):
            before=deepcopy(self.d)
            with self.assertRaises(ValueError):
                cycle.record_episode(self.d,bad,receipt,T)
            self.assertEqual(self.d,before)
        self.assertEqual(cycle.record_episode(self.d,payload,receipt,T)['withdrawn'],target['id'])
        self.assertFalse(cycle.matching(self.d,'观星计划'))
        self.assertFalse(journal.active([target],cue=True))
        self.assertEqual(episodic.recent(self.d,self.key,T)['total'],0)
        self.assertEqual(episodic.recent(self.d,'观星计划',T)['total'],1)
        self.assertFalse(cycle.due(self.d,(T+3*D).date().isoformat()))
        store.validate(self.d)

    def test_archive_is_cued_only_and_correction_stops_recall(self):
        self.create()
        self.start(T+6*D)
        submit(self.d,T+6*D,[note([],'fade',self.d['records'][0])])
        self.start(T+29*D)
        with self.assertRaises(ValueError):
            submit(self.d,T+29*D,[note([],'long',self.d['records'][0])])
        submit(self.d,T+29*D,[note([],'archive',self.d['records'][0])])
        self.assertFalse(journal.active(self.d['records']))
        self.assertTrue(journal.active(self.d['records'],cue=True))
        key=observe(self.d,T+30*D,6)
        self.start(T+31*D)
        submit(self.d,T+31*D,[note([key],'withdrawn',self.d['records'][0])])
        self.assertFalse(journal.active(self.d['records'],cue=True))

    def test_first_time_special_moment_after_gap(self):
        self.create('moment')
        self.assertTrue(self.start(T+D)['finished'])
        self.start(T+29*D)
        submit(self.d,T+29*D,[note([],'long',self.d['records'][0])])
        self.assertEqual(len(cycle.meta(self.d['records'][0])['history']),2)
        self.assertTrue(journal.active(self.d['records']))

    def test_long_practice_is_usable_but_never_a_user_rule(self):
        import associate
        self.create('practice')
        def ask(at):
            return associate.suggest(self.d['records'],'下次观星计划怎么准备',at)
        self.assertEqual(ask(T),[])
        at=T+29*D
        self.start(at)
        submit(self.d,at,[note([],'long',self.d['records'][0])])
        hit=ask(at)[0]
        self.assertEqual((hit['action'],hit['perspective']),('tentative','assistant'))
        self.assertEqual(hit['experience'],self.d['records'][0]['text'])
        self.d['records'][0]['journal']['shelved']=True
        self.assertEqual(ask(at),[])

    def test_review_may_not_restore_deleted_summary(self):
        self.create()
        text='这是先前已删除的星图记录'
        self.d['tombstones'][journal.note_key('moment',text)]={}
        self.start(T+2*D)
        before=deepcopy(self.d)
        with self.assertRaisesRegex(ValueError,'已删除'):
            submit(self.d,T+2*D,[dict(note([],target=self.d['records'][0]),text=text)])
        self.assertEqual(self.d,before)

    def test_review_only_detail_scoped_to_frozen_page(self):
        other=add(self.d,T,41)
        self.assertEqual(morning.detail(self.d,self.key,T)['episodes'][0]['id'],self.key)
        for q in ('观星计划',other):
            with self.assertRaises(ValueError):
                morning.detail(self.d,q,T)
        self.create()
        with self.assertRaises(ValueError):
            morning.detail(self.d,self.key,T)

    def test_no_automatic_promotion_or_replay(self):
        before=deepcopy(self.d)
        with self.assertRaises(ValueError):
            submit(self.d,T,[note([self.key],support=[self.key])])
        self.assertEqual(before,self.d)
        self.create()
        self.start(T+2*D)
        before=deepcopy(self.d)
        for choices in [[],[note([],'long',self.d['records'][0])],
                        [note([],'watch',dict(id=self.d['records'][0]['id'],version=9))]]:
            with self.assertRaises(ValueError):
                submit(self.d,T+2*D,choices)
            self.assertEqual(before,self.d)

    def test_backlog_resumes_and_survives_merge(self):
        d=empty()
        for i in range(260):
            add(d,T-D,i)
        morning.first_pass(d,T,semantic=True)
        before=deepcopy(d)
        first=morning.private_batch(d,T)
        self.assertEqual(submit(d,T,[])['status'],'next_page')
        newer,_=cloud.merge(d,before,{})
        self.assertEqual(newer['morning']['cycle']['page'],2)
        with self.assertRaises(ValueError):
            morning.finish(d,dict(batch=first['batch'],decisions=[],entries=[]),T)
        self.assertEqual(submit(d,T,[])['status'],'next_page')
        self.assertEqual(submit(d,T,[])['checked'],260)
        self.assertEqual(morning.private_batch(d,T)['status'],'idle')
        store.validate(d)

    def test_full_chinese_page_fits_real_cli_input(self):
        import io, json, memory
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,
                CODEX_HOME=folder,CODEX_THREAD_ID='fiction',GPT_CHAN_STORE=''):
            path=Path(folder)/'test.sqlite3'
            cfg=Path(folder)/'gpt-chan/hooks-config.json'
            store.atomic_write(cfg,dict(local_chats=True,store=str(path)))
            at=datetime.now(timezone.utc)
            before=morning.period(at)-timedelta(hours=1)
            d=empty()
            keys=[add(d,before,i) for i in range(128)]
            store.save_store(path,d)
            hook.dispatch(dict(session_id='fiction',turn_id='one',prompt='观星清单准备好了',
                hook_event_name='UserPromptSubmit',cwd=folder),cfg,at)
            opts=memory.parser()
            batch=memory.run(opts.parse_args(['--offline','morning']))
            choices=[dict(note([key],typ='moment'),text=f'第{i}号星图'+('南侧区域对比度较低，北侧已有清晰标记'*7))
                     for i,key in enumerate(keys)]
            raw=json.dumps(dict(batch=batch['batch'],decisions=choices,entries=[]),ensure_ascii=False).encode()
            self.assertGreater(len(raw),65536)
            with patch('sys.stdin',io.TextIOWrapper(io.BytesIO(raw))):
                result=memory.run(opts.parse_args(['--offline','distill']))
            self.assertEqual((result['status'],result['written']),('completed',128))
            self.assertEqual(len(store.read_store(path)['records']),128)

    def test_more_than_twelve_due_together(self):
        d=empty()
        choices=[dict(note([add(d,T-D,i)]),text=f'在山顶核对过第{i}条观星路线') for i in range(20)]
        morning.first_pass(d,T,semantic=True)
        submit(d,T,choices)
        morning.first_pass(d,T+2*D,semantic=True)
        for size in [12,8]:
            due=[r for r in morning.private_batch(d,T+2*D)['candidates'] if r['required']]
            self.assertEqual(len(due),size)
            submit(d,T+2*D,[dict(note([],'watch',r),text=r['text']) for r in due])
        self.assertTrue(d['morning']['finished'])

    def test_06_splits_evidence_but_not_independence(self):
        items=empty()
        times=[T-timedelta(minutes=1),T,T+timedelta(hours=12)]
        keys=[observe(items,when,i) for i,when in enumerate(times)]
        c={'support':{}}
        cycle.add_support(c,items['episodes'],keys[:2])
        self.assertEqual(len(c['support']),1)
        cycle.add_support(c,items['episodes'],keys[2:])
        self.assertEqual(len(c['support']),2)

    def test_real_sqlite_remote_roundtrip(self):
        now=datetime.now(timezone.utc)
        start=morning.period(now)
        d=empty()
        k=add(d,start-D)
        morning.first_pass(d,start,semantic=True)
        submit(d,start,[note([k])])
        disk=Disk()
        disk.files_upload(cloud.wire(cloud.snapshot(empty())),cloud.REMOTE)
        first=Device(disk,True)
        second=Device(disk)
        with tempfile.TemporaryDirectory() as folder:
            first.queue_path=Path(folder)/'one.queue'
            second.queue_path=Path(folder)/'two.queue'
            cloud.synchronize(d,first)
            other=empty()
            cloud.restore(other,second)
            path=Path(folder)/'private.sqlite3'
            store.save_store(path,other)
            self.assertEqual(cycle.meta(store.read_store(path)['records'][0]),cycle.meta(d['records'][0]))

    def test_simultaneous_first_lock_initializes_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'new.sqlite3'
            lock = store.db.sidecar(path)
            lock = lock.with_suffix(lock.suffix + '.lock')
            barrier = Barrier(4, timeout=10)
            def start(_):
                barrier.wait()
                with store.write_lock(path):
                    return lock.stat().st_size
            with ThreadPoolExecutor(4) as pool:
                self.assertEqual(list(pool.map(start,range(4))),[1]*4)
            self.assertEqual(lock.read_bytes(), b'0')

    def test_three_new_windows_and_trigger_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'private.sqlite3'
            cfg=Path(folder)/'config.json'
            store.atomic_write(cfg,dict(local_chats=True,store=str(path)))
            t=morning.period(datetime.now(timezone.utc))
            d=empty()
            add(d,t-D)
            store.save_store(path,d)
            def send(sid,turn='one',prompt='请解释 std::vector<int>'):
                return str(hook.dispatch(dict(session_id=sid,turn_id=turn,prompt=prompt,
                    hook_event_name='UserPromptSubmit',cwd=folder),cfg,t))
            with ThreadPoolExecutor(3) as ex:
                replies=list(ex.map(send,'abc'))
            self.assertEqual(sum('早间整理已启动' in r for r in replies),1)
            self.assertTrue(all('观星' not in r and 'vector' not in r for r in replies))
            self.assertTrue(signals.current_receipt(path,'a',t,review=True))
            with self.assertRaises(ValueError):
                signals.current_receipt(path,'a',t)
            self.assertIn('续办',send('a','two','我们继续吧'))
            self.assertNotIn('vector',str(store.read_store(path)))
            self.assertEqual(send('a','three','他说怎么解释 std::vector<int>'),'{}')

    def test_delayed_first_review_preserves_age_and_real_history(self):
        for stage,expected,action in [(7,14,'watch'),(14,30,'watch'),(30,None,'archive')]:
            with self.subTest(stage=stage):
                d=empty()
                key=add(d,T-timedelta(hours=1))
                at=T+(stage-1)*D
                morning.first_pass(d,at,semantic=True)
                group=morning.private_batch(d,at)['groups']['观星计划']
                self.assertEqual(group[0]['first_day'],T.date().isoformat())
                if stage==30:
                    for bad in ('watch','long'):
                        with self.assertRaises(ValueError):
                            submit(d,at,[note([key],bad)])
                submit(d,at,[note([key],action)])
                c=cycle.public(cycle.meta(d['records'][0]))
                self.assertEqual(c['born'],T.date().isoformat())
                self.assertEqual(c['next_stage'],expected)
                self.assertEqual(c['history'],[dict(day=at.date().isoformat(),state=action)])
                self.assertEqual(c['support_count'],0)
                store.validate(d)

    def test_no_calendar_votes_on_2am_return(self):
        self.create()
        return_at=T+3*D-timedelta(hours=4)
        self.assertTrue(morning.due(self.d,return_at,semantic=True))
        self.assertEqual(self.start(return_at)['day'],(T+2*D).date().isoformat())
        self.assertIsNone(self.start(return_at))
        self.assertEqual(len(cycle.meta(self.d['records'][0])['history']),1)

"""End-to-end exercises with two fictional windows and an isolated SQLite store."""
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'memory'))
import chronicle, hook, memory, store, turns
from test_episodic import sample
from test_incremental import empty


class Decisions(TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'private.sqlite3'
        env=patch.dict(os.environ,CODEX_HOME=folder.name,CODEX_THREAD_ID='fiction-a',GPT_CHAN_STORE='')
        env.start()
        self.addCleanup(env.stop)
        self.cfg=memory.hook_config()
        self.settings=dict(store=str(self.path),local_chats=True,deployment_mode='local',stop_retry=True)
        store.atomic_write(self.cfg,self.settings)
        store.save_store(self.path,empty())
        self.opts=memory.parser()
        self.now=datetime.now(timezone.utc).replace(microsecond=0)

    def send(self,i,stop=False,sid='fiction-a',at=None,manual=False,**extra):
        event=dict(hook_event_name='Stop' if stop else 'UserPromptSubmit',session_id=sid,
                   turn_id=str(i),cwd=str(self.path.parent),prompt=None if stop else '海边的观星计划要用暗红色的手电')
        return hook.dispatch(dict(event,**extra),self.cfg,at or self.now,fallback=manual)

    def cli(self,*params,item=None):
        raw=json.dumps(item,ensure_ascii=False).encode()
        with patch('sys.stdin',io.TextIOWrapper(io.BytesIO(raw))):
            return memory.run(self.opts.parse_args(['--offline',*params]))

    def ref(self):
        return self.cli('turns')['current']['ref']

    def test_never_blocks_or_needs_a_negative_write_even_with_legacy_config(self):
        before=store.read_store(self.path)
        first=self.send(1)
        ref=self.ref()
        self.assertIn('episode --turn '+ref,str(first))
        self.assertNotIn('turn-skip',str(first))
        self.assertEqual(self.send(1,True),{})
        self.assertEqual(self.send(1,True,stop_hook_active=True),{})
        self.assertNotIn(ref,str(self.send(2)))
        self.assertIn('episode --turn',str(self.send(1,sid='fiction-b')))
        self.assertEqual(self.cli('turns')['review'],[])
        self.assertEqual(before,store.read_store(self.path))

    def test_delayed_save_uses_original_time_never_settles_new_turn(self):
        t=self.now-timedelta(minutes=42)
        self.send(1,at=t,timestamp=t.timestamp(),prompt='我喜欢红色的星图')
        ref=self.ref()
        self.assertEqual(self.send(1,True,at=t),{})
        self.assertNotIn(ref,str(self.send(1,sid='fiction-b')))
        with patch.dict(os.environ,CODEX_THREAD_ID='fiction-b'):
            with self.assertRaises(ValueError):
                self.cli('episode','--turn',ref,item=sample())
            with self.assertRaises(ValueError):
                self.cli('turn-skip',ref,'none')
        self.assertIn(ref,str(self.send(2)))
        self.assertEqual(self.cli('turns')['previous']['ref'],ref)
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',ref,item=dict(sample(),withdraw={}))
        saved=self.cli('episode','--turn',ref,item=sample())
        row=store.read_store(self.path)['episodes'][saved['id']]
        self.assertEqual(row['at'],t.isoformat())
        self.assertEqual(row['basis'],'message')
        self.assertNotIn(ref,json.dumps(row))
        self.assertEqual(self.cli('turns')['current']['status'],'quiet')
        self.assertIsNone(self.cli('turns')['previous'])
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',ref,item=sample(2))
        self.assertEqual(turns.report(chronicle.load(self.path),self.now)[-1]['via'],'later')

    def test_none_duplicate_and_excluded_are_local_decisions(self):
        before=store.read_store(self.path)
        for i,reason in enumerate(('duplicate','excluded','none')):
            self.send(i)
            ref=self.ref()
            for _ in range(2):
                verdict=self.cli('turn-skip',ref,reason)
                self.assertEqual((verdict['status'],verdict['reason']),('quiet',reason))
            self.assertEqual(self.send(i,True),{})
        self.assertEqual(before,store.read_store(self.path))
        raw=chronicle.file(self.path).read_text('utf8')
        self.assertNotIn('暗红色',raw)
        self.assertNotIn('fiction-a',raw)
        self.assertNotIn('episode --turn',raw)

    def test_six_consecutive_quiet_turns_offer_one_batch_and_no_duplicates(self):
        refs=[]
        for i in range(1,14):
            result=self.send(i)
            if i in (7,13):
                self.assertIn('集中回看',str(result))
                review=self.cli('turns')['review']
                self.assertEqual([r['ref'] for r in review],refs[:-7:-1])
                self.assertEqual([r['offset'] for r in review],list(range(1,7)))
            else:
                self.assertNotIn('集中回看',str(result))
                self.assertEqual(self.cli('turns')['review'],[])
            refs.append(self.ref())
        self.assertEqual(len(turns.report(chronicle.load(self.path),self.now)),13)
        self.assertNotIn('海边',chronicle.file(self.path).read_text('utf8'))

    def test_offer_once_then_require_explicit_request_when_still_in_scope(self):
        self.send(1,prompt='下次请用星图')
        ref=self.ref()
        self.assertIn(ref,str(self.send(2)))
        self.assertNotIn(ref,str(self.send(3)))
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',ref,item=sample())
        self.assertNotIn(ref,str(self.send(4,prompt='补查上一轮')))
        self.assertIn(ref,str(self.send(5,prompt='补查最近几轮')))
        with self.assertRaises(ValueError):
            self.cli('episode',item=sample())
        self.assertEqual(self.cli('turns')['current']['status'],'control')
        self.assertEqual(self.cli('episode','--turn',ref,item=sample())['status'],'saved')
        self.assertEqual(len(turns.report(chronicle.load(self.path),self.now)),3)
        self.assertNotIn(ref,str(self.send(6,prompt='补查最近几轮')))

    def test_preflight_checks_writable_scope_and_returns_short_titles(self):
        with self.assertRaises(ValueError):
            self.cli('preflight','观星计划')
        self.send(1)
        self.cli('episode',item=sample())
        before=store.read_store(self.path)
        result=self.cli('preflight','观星计划')
        self.assertEqual(result['recent'][0]['title'],sample()['title'])
        self.assertNotIn(sample()['summary'],str(result))
        self.assertEqual(before,store.read_store(self.path))
        self.send(2,prompt='请解释 std::vector<int>')
        with self.assertRaises(ValueError):
            self.cli('preflight','观星计划')

    def test_preflight_marks_truncated_candidates_and_observations(self):
        self.send(1)
        self.assertFalse(self.cli('preflight','观星计划')['more'])
        items=[{'title':str(i)} for i in range(5)]
        for target,key in (('signals.pending','unconfirmed'),('cycle.matching','observations')):
            with patch(target,return_value=items):
                out=self.cli('preflight','观星计划')
                self.assertTrue(out['more'])
                self.assertEqual(out[key],items[:4])

    def test_request_is_bounded_and_does_not_reoffer_a_saved_turn(self):
        refs=[]
        for i in range(8):
            self.send(i)
            refs.append(self.ref())
            if i==5:
                self.cli('episode',item=sample(5))
        self.send(8,prompt='补查最近几轮')
        offers=self.cli('turns')['review']
        self.assertEqual([o['ref'] for o in offers],[refs[i] for i in (7,6,4,3,2)])
        self.assertEqual([o['offset'] for o in offers],[1,2,4,5,6])
        for index in (0,1,5):
            with self.assertRaises(ValueError):
                self.cli('episode','--turn',refs[index],item=sample(99))

    def test_batch_validates_before_save_and_syncs_once(self):
        self.send(1,prompt='我更喜欢红色的星图')
        a=dict(turn=self.ref(),episode=sample(7))
        self.send(2)
        b=dict(turn=self.ref(),episode=sample(8))
        before=store.read_store(self.path)
        for bad in ([a,dict(b,episode={})],[a,a],[a,dict(b,turn='0'*16)],
                    [a,dict(b,episode=dict(sample(),withdraw={}))],[],[a]*8):
            with self.assertRaises(ValueError):
                self.cli('episode','--batch',item=bad)
            self.assertEqual(before,store.read_store(self.path))
        import cloud
        store.atomic_write(self.cfg,dict(self.settings,deployment_mode='full'))
        store.atomic_write(cloud.profile(self.path),dict(auto=True))
        raw=json.dumps([a,b]).encode()
        with patch('sys.stdin',io.TextIOWrapper(io.BytesIO(raw))), patch.object(memory,'exchange',return_value={'status':'synced'}) as sync:
            result=memory.run(self.opts.parse_args(['episode','--batch']))
            sync.assert_called_once()
        self.assertEqual(result['written'],2)
        self.assertEqual(len(store.read_store(self.path)['episodes']),2)
        self.assertEqual([e['via'] for e in turns.report(chronicle.load(self.path),self.now)],['direct','later'])
        self.assertEqual(self.cli('episode','--batch',item=[b])['written'],0)

    def test_filtered_turn_breaks_explicit_lookback(self):
        self.send(1,prompt='我更喜欢红色的星图')
        ref=self.ref()
        self.send(2,prompt='帮我发到群里')
        self.assertNotIn(ref,str(self.send(3,prompt='补查最近几轮')))
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',ref,item=sample())

    def test_filtered_and_manual_never_request_retry(self):
        self.send(1)
        ref=self.ref()
        for i,extra in enumerate((dict(prompt='帮我发到群里'),dict(prompt='请解释 std::vector<int>'),
                                  dict(prompt='我有新的密码'),dict(manual=True),
                                  dict(agent_id='third'),dict(is_forwarded=True)),2):
            result=self.send(i,at=self.now+timedelta(minutes=i),**extra)
            self.assertNotIn('episode --turn',str(result))
            self.assertEqual(self.send(i,True,at=self.now+timedelta(minutes=i)),{})
        self.assertNotIn(ref,str(self.send(12,at=self.now+timedelta(minutes=15))))
        self.assertEqual(len(turns.report(chronicle.load(self.path),self.now)),2)

    def test_six_hour_expiry_and_pause_are_hard_boundaries(self):
        self.send(1,at=self.now-timedelta(hours=6,seconds=2))
        self.assertIsNone(self.cli('turns')['current'])
        self.assertEqual(self.send(1,True),{})
        self.assertNotIn('上轮可能有遗漏',str(self.send(2)))
        ref=self.ref()
        self.cli('session','off')
        self.assertEqual(self.send(2,True),{})
        with self.assertRaises(ValueError):
            self.cli('turns')
        self.cli('session','on')
        self.assertIsNone(self.cli('turns')['current'])
        with self.assertRaises(ValueError):
            self.cli('episode',item=sample())
        self.assertNotIn(ref,str(self.send(3)))

    def test_read_or_failed_save_is_not_a_decision_and_duplicate_is_not_a_save(self):
        self.send(1)
        self.cli('recent','观星计划')
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',self.ref(),item={})
        with patch.object(memory,'save_store',side_effect=OSError('fictional storage error')):
            with self.assertRaises(OSError):
                self.cli('episode',item=sample())
        self.assertEqual(self.cli('turns')['current']['status'],'quiet')
        self.cli('episode',item=sample())
        self.assertEqual(self.cli('turns')['current']['saved_by'],'episode')
        with self.assertRaises(ValueError):
            self.cli('turn-skip',self.ref(),'none')
        self.assertEqual(self.send(1,True),{})
        self.send(2)
        self.assertEqual(self.cli('episode',item=sample())['status'],'duplicate')
        self.assertEqual(self.cli('turns')['current']['reason'],'duplicate')
        self.assertEqual(self.send(2,True),{})

    def test_studio_sees_status_but_no_raw_ticket_or_content(self):
        import studio_server
        self.send(1)
        ref=self.ref()
        self.send(1,True)
        self.send(1,sid='fiction-b')
        def clock():
            return studio_server.state(self.path,store.read_store(self.path),'fiction-a',True)['clock']
        before=chronicle.file(self.path).read_bytes()
        receipt=clock()
        self.assertEqual((receipt['review_window'],receipt['review_hours']),(6,6))
        self.assertNotIn('retry_enabled',receipt)
        self.assertEqual([r['status'] for r in receipt['decisions']],['quiet','quiet'])
        self.assertEqual(chronicle.file(self.path).read_bytes(),before)
        self.assertEqual(receipt['decisions'][1]['window'],chronicle.fingerprint('fiction-a')[:6])
        for private in (ref,'fiction-b','手电','epoch','retry_at'):
            self.assertNotIn(private,json.dumps(receipt,ensure_ascii=False))
        self.send(2,prompt='补查上一轮')
        self.assertEqual(clock()['decisions'][-1]['status'],'offered')
        self.assertEqual(clock()['decisions'][-1]['trigger'],'request')
        self.cli('episode','--turn',ref,item=sample())
        self.assertEqual(clock()['decisions'][-1]['via'],'later')

    def test_old_receipts_are_not_retroactively_classified(self):
        self.send(1)
        events=chronicle.load(self.path)
        events[-1].pop('check')
        store.atomic_write(chronicle.file(self.path),events)
        self.assertFalse(turns.report(events,self.now))
        self.assertEqual(self.send(1,True),{})
        self.assertNotIn('上轮可能有遗漏',str(self.send(2)))

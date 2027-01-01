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

    def test_missing_requests_one_continuation_and_ignores_its_echo(self):
        result=self.send(1)
        ref=self.ref()
        self.assertIn('episode --turn '+ref,str(result))
        self.assertEqual(self.send(2,True),{})
        stop=self.send(1,True)
        self.assertEqual(stop['decision'],'block')
        self.assertIn(ref,stop['reason'])
        self.assertNotIn('暗红色',stop['reason'])
        for prompt in (stop['reason'],'wrapped\n'+stop['reason']):
            self.assertEqual(self.send(2,prompt=prompt),{})
        self.assertEqual(self.cli('turns')['current']['status'],'missing')
        self.assertEqual(self.send(1,True,stop_hook_active=True),{})
        self.assertEqual(self.send(1,True),{})
        self.assertEqual(self.cli('episode','--turn',ref,item=sample())['status'],'saved')
        check=self.cli('turns')['current']
        self.assertEqual((check['via'],check['status']),('retry','saved'))
        self.assertEqual(self.send(1,True),{})
        self.assertNotIn('仍无判断回执',str(self.send(3)))

    def test_delayed_save_uses_original_time_never_settles_new_turn(self):
        t=self.now-timedelta(minutes=42)
        self.send(1,at=t,timestamp=t.timestamp())
        ref=self.ref()
        self.assertEqual(self.send(1,True,at=t)['decision'],'block')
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
        self.assertEqual(self.cli('turns')['current']['status'],'pending')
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
                self.assertEqual((verdict['status'],verdict['reason']),('skipped',reason))
            self.assertEqual(self.send(i,True),{})
        self.assertEqual(before,store.read_store(self.path))
        raw=chronicle.file(self.path).read_text('utf8')
        self.assertNotIn('暗红色',raw)
        self.assertNotIn('fiction-a',raw)
        self.assertNotIn('episode --turn',raw)

    def test_lost_context_leaves_an_explicit_gap_no_third_prompt(self):
        self.send(1)
        ref=self.ref()
        self.send(2)
        result=self.cli('turn-skip',ref,'lost')
        self.assertEqual((result['status'],result['reason']),('missing','lost'))
        self.assertNotIn(ref,str(self.send(3)))
        with self.assertRaises(ValueError):
            self.cli('turn-skip',ref,'none')
        self.assertEqual(self.cli('turns')['current']['status'],'pending')

    def test_no_infinite_resubmission_even_if_previous_was_ignored(self):
        store.atomic_write(self.cfg,dict(self.settings,stop_retry=False))
        self.send(1)
        ref=self.ref()
        self.assertEqual(self.send(1,True),{})
        self.assertIn(ref,str(self.send(2)))
        self.assertNotIn(ref,str(self.send(3)))
        with self.assertRaises(ValueError):
            self.cli('episode','--turn',ref,item=sample())
        store.atomic_write(self.cfg,self.settings)
        self.assertEqual(self.send(3,True,stop_hook_active=True),{})
        self.assertEqual(self.send(3,True),{})

    def test_filtered_and_manual_never_request_retry(self):
        self.send(1)
        ref=self.ref()
        for i,extra in enumerate((dict(prompt='帮我发到群里'),dict(prompt='请解释 std::vector<int>'),
                                  dict(prompt='我有新的密码'),dict(manual=True),
                                  dict(agent_id='third'),dict(is_forwarded=True)),2):
            result=self.send(i,at=self.now+timedelta(minutes=i),**extra)
            self.assertNotIn('本轮选记编号',str(result))
            self.assertEqual(self.send(i,True,at=self.now+timedelta(minutes=i)),{})
        self.assertNotIn(ref,str(self.send(12,at=self.now+timedelta(minutes=15))))
        self.assertEqual(len(turns.report(chronicle.load(self.path),self.now)),2)

    def test_six_hour_expiry_and_pause_are_hard_boundaries(self):
        self.send(1,at=self.now-timedelta(hours=6,seconds=2))
        self.assertIsNone(self.cli('turns')['current'])
        self.assertEqual(self.send(1,True),{})
        self.assertNotIn('仍无判断回执',str(self.send(2)))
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
        self.assertEqual(self.cli('turns')['current']['status'],'pending')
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
        self.assertTrue(receipt['retry_enabled'])
        self.assertEqual([r['status'] for r in receipt['decisions']],['pending','missing'])
        self.assertTrue(receipt['decisions'][1]['may_prompt'])
        self.assertEqual(chronicle.file(self.path).read_bytes(),before)
        self.assertEqual(receipt['decisions'][1]['window'],chronicle.fingerprint('fiction-a')[:6])
        for private in (ref,'fiction-b','手电','epoch','retry_at'):
            self.assertNotIn(private,json.dumps(receipt,ensure_ascii=False))
        self.send(2)
        self.assertFalse(clock()['decisions'][-1]['may_prompt'])
        self.cli('turn-skip',ref,'none')
        self.assertEqual(clock()['decisions'][-1]['via'],'later')

    def test_old_receipts_are_not_retroactively_classified(self):
        self.send(1)
        events=chronicle.load(self.path)
        events[-1].pop('check')
        store.atomic_write(chronicle.file(self.path),events)
        self.assertFalse(turns.report(events,self.now))
        self.assertEqual(self.send(1,True),{})
        self.assertNotIn('仍无判断回执',str(self.send(2)))

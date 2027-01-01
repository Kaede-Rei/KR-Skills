"""Exercise the installed interpreter with fictional summaries only. No real session, live store or cloud."""
from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'memory'))
import cycle
import episodic
import journal
import morning
import sqlite_store
import store


def check(path):
    start = datetime(2024, 1, 2, 6)
    data = dict(schema_version=2, revision=0, tombstones={}, records=[])
    for day in (1, 3, 7, 14, 30):
        now = (start + timedelta(days=day - 1)).astimezone()
        ids, support = [], []
        if day <= 7:
            at = now - timedelta(hours=1)
            who = 'assistant' if day == 1 else 'user'
            item = dict(event=f'第{day}次观测', topic='观星计划', title='夜间使用星图',
                        summary=f'第{day}次观测时试用暗色星图', proposed_by=who, confirmed_by='none')
            ids.append(episodic.write(data, item, dict(time=int(at.timestamp()), basis='received'), at)['id'])
            if who == 'user':
                support.extend(ids)
        morning.first_pass(data, now, semantic=True)
        batch = morning.private_batch(data, now)
        if not batch.get('decisions_required') or morning.due(data, now, semantic=True):
            raise ValueError('缺少当日整理批次或同日重复启动')
        choice = dict(ids=ids, support=support, state='long' if day == 30 else 'watch',
                      title='夜间使用暗色星图', text='观星时多次使用暗色星图', why='两次独立观测可供复核')
        if day == 1:
            choice.update(type='pattern', topic='观星计划')
            try:
                cycle.add_support(dict(support={}), data['episodes'], ids)
            except ValueError:
                pass
            else:
                raise ValueError('助手示范被当成了本人依据')
        else:
            candidate, = batch['candidates']
            if not candidate['required'] or candidate['stage'] != day:
                raise ValueError('复查时间表异常')
            choice.update(id=candidate['id'],version=candidate['version'])
        result = morning.finish(data, dict(batch=batch['batch'], entries=[], decisions=[choice]), now)
        if result['status'] != 'completed' or bool(journal.active(data['records'])) != (day == 30):
            raise ValueError('整理回执或观察生效时间异常')
        data['revision'] += 1
        sqlite_store.write(path, store.validate(data))
        data = store.validate(sqlite_store.read(path, verify=True))
    observation = cycle.public(cycle.meta(data['records'][0]))
    if observation['support_count'] != 2 or len(observation['history']) != 5:
        raise ValueError('独立依据或复查轨迹回读失败')


def check_decisions(root):
    """No model invocation. Exercise both hook events against an isolated profile."""
    import os
    from unittest.mock import patch
    import hook, memory
    path = root / 'decision.sqlite3'
    with patch.dict(os.environ, CODEX_HOME=str(root), CODEX_THREAD_ID='fiction', GPT_CHAN_STORE=''):
        config = memory.hook_config()
        store.atomic_write(config, dict(store=str(path), deployment_mode='local', local_chats=True, stop_retry=True))
        store.save_store(path, dict(schema_version=2, revision=0, tombstones={}, records=[]))
        def send(n, stop=False, sid='fiction'):
            event = dict(hook_event_name='Stop' if stop else 'UserPromptSubmit', session_id=sid,
                         turn_id=str(n), cwd=str(root), prompt=None if stop else ('我喜欢暗红色星图' if n==1 else '准备看星图'))
            return hook.dispatch(event, config)
        parser = memory.parser()
        def run(*args):
            return memory.run(parser.parse_args(['--offline', *args]))
        send(1)
        ref = run('turns')['current']['ref']
        if send(1, True).get('decision') or send(1, True).get('decision'):
            raise ValueError('不应额外触发模型')
        if ref in str(send(1, sid='other')) or ref not in str(send(2)):
            raise ValueError('回看窗口错误')
        import io,json
        previous = dict(event='虚构星图', topic='观星计划', title='星图底色', summary='本次观星时偏好暗红底图',
                        proposed_by='user', confirmed_by='none')
        with patch('sys.stdin', io.TextIOWrapper(io.BytesIO(json.dumps(previous).encode()))):
            if run('episode','--turn',ref)['status']!='saved':
                raise ValueError('未能按原轮补记')
        check = run('turns')
        if check['review'] or check['current']['status']!='quiet' or not run('preflight','观星计划')['recent']:
            raise ValueError('回看与当前输入混淆')
        for i in range(3,8):
            send(i)
        if '集中回看' not in str(send(8)) or len(run('turns')['review'])!=6 or send(8,True).get('decision'):
            raise ValueError('连续无写入时的回看异常')



def check_dialogue(root):
    """Simulate both sides of a local 06:00 boundary without contacting Dropbox."""
    import os
    from unittest.mock import patch
    import hook, memory
    path=root/'buffer.sqlite3'
    with patch.dict(os.environ,CODEX_HOME=str(root),CODEX_THREAD_ID='fixture',GPT_CHAN_STORE=''):
        config=memory.hook_config()
        store.atomic_write(config,dict(store=str(path),deployment_mode='local',local_chats=True,stage_dialogue=True))
        store.save_store(path,dict(schema_version=2,revision=0,tombstones={},records=[]))
        cut=morning.period(datetime.now().astimezone())
        def send(sid,when,**body):
            name='Stop' if 'last_assistant_message' in body else 'UserPromptSubmit'
            return hook.dispatch(dict(hook_event_name=name,session_id=sid,turn_id='night',cwd=str(root),**body),config,when)
        before=cut-timedelta(minutes=1)
        send('west',before,prompt='一起看星星吧')
        if send('west',before+timedelta(seconds=10),last_assistant_message='先确认观测地点'):
            raise ValueError('对话暂存不应发起续行')
        send('east',cut+timedelta(seconds=1),prompt='早上好')
        # Read the first batch only. The new window's answer belongs to the next cycle.
        data=store.read_store(path)
        page=morning.private_batch(data,cut+timedelta(seconds=2))
        if page.get('status')!='dialogue' or page['count']!=1 or page['pairs'][0][-2:]!=['一起看星星吧','先确认观测地点']:
            raise ValueError('晨间暂存跨窗口自检失败')
        result=morning.finish(data,dict(batch=page['batch'],reviewed=1,extracts=[]),cut+timedelta(seconds=3))
        if result['status']!='completed' or '先确认观测地点' in str(data):
            raise ValueError('暂存处理后未移除正文')


def check_quota(root):
    """Offline only. Check the CLI schema and local counters, including 0%."""
    import quota
    config = root / 'probe/hooks-config.json'
    store.atomic_write(config,dict(observe_quota=True,deployment_mode='local'))
    for asset in ('quota.js','studio.js','index.html'):
        if not (Path(quota.__file__).parent / 'studio' / asset).is_file():
            raise ValueError('缺少 Studio 额度观测资源')
    at = 1800000000
    response = dict(rateLimitsByLimitId=dict(codex=dict(secondary=dict(
        usedPercent=0, windowDurationMins=10080, resetsAt=at+1800))))
    if quota.parse_limits(response,at) != (0,at+1800,'Codex'):
        raise ValueError('无法识别周额度')
    quota.note_context(config,'clock\nfixture')
    value = quota.report(config,offline=True)
    if value['local']['turns'] != 1 or value['can_sample'] or value['history']:
        raise ValueError('本机额度计数自检失败')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='gpt-chan-check-') as root:
        check(Path(root) / 'fictional.sqlite3')
        check_decisions(Path(root).resolve())
        check_dialogue(Path(root).resolve())
        check_quota(Path(root).resolve())
    print('额度观测自检通过 · 模拟周窗口与本机计数 · 未连接账户')
    print('对话暂存自检通过 · 05:59 双方配对 · 06:00 跨窗口回看 · 处理后移除 · 仅用虚构样例')
    print('按需选记自检通过 · 不自动续行 · 原窗口回看 · 窗口隔离 · 仅用虚构样例')
    print('晨间整理自检通过 · SQLite · 06:00 · 第 1/3/7/14/30 天 · 仅用虚构样例')

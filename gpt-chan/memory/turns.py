"""Bounded, local-only receipts for model decisions. No text, transcripts or cloud fields."""
from datetime import datetime, timezone
import re

import chronicle

TTL = 6 * 3600
PREFIX = '[gpt-chan:check]'
REASONS = ('none','duplicate','excluded','lost')
WRITERS = ('episode','capture','journal','remember','propose')
CLOSED = ('saved','skipped','lost')


def reference(event):
    return event['turn'][:16]


def last(events,session):
    return next((e for e in reversed(events)
                 if e['event']=='UserPromptSubmit' and e['session']==session),None)


def available(e,at,epoch):
    return bool(e and e.get('check') and e['check'].get('epoch')==epoch
                and e['origin']=='hook' and e['result']=='semantic' and e.get('basis') in ('message','received')
                and 0<=at.timestamp()-e['time']<TTL)


def notice(event):
    ref=reference(event)
    return (f'本轮选记编号 {ref}。仅确认本人普通私聊时，用当前模型判断新内容。主动覆盖日常小事、示范、观察与更正，不抄原话。按 CONSOLIDATION.md 查重，'
            f'用 episode --turn {ref} 提交脱敏摘要，已有正式写入或手记不重复。确无新增、重复或不宜留存时分别用 '
            f'memory.py --offline turn-skip {ref} none、duplicate 或 excluded，三者只选一个。'
            '不能确认原上下文时用 lost，禁止编造、读聊天历史或自动一律跳过。')


def start(events,at,epoch):
    """Call after appending the new prompt, under the same store lock as the clock."""
    current=events[-1]
    prev=last(events[:-1],current['session'])
    current['check']=dict(state='pending',epoch=epoch)
    if not available(current,at,epoch):
        del current['check']
        return ''
    prompt='\n'+notice(current)
    if available(prev,at,epoch) and prev['check']['state'] not in CLOSED:
        c=prev['check']
        c['state']='missing'
        c['offered']=reference(current)
        ref=reference(prev)
        when=chronicle.local(datetime.fromtimestamp(prev['time'],timezone.utc))
        prompt+=(f'\n上轮 {ref}（{when}）仍无判断回执，只在本窗口提醒这一次。'
                 f'原情境确实仍可见时，按上轮内容查重后用 episode --turn {ref} 或 '
                 f'memory.py --offline turn-skip {ref} 原因码。无法确认用 lost。绝不能把本轮内容补给上轮。')
    return prompt


def continuation(prompt,event):
    """Codex may echo the Stop reason as a synthetic UserPromptSubmit."""
    return bool(event and event.get('check',{}).get('retry_at') and isinstance(prompt,str)
                and reason(event) in prompt)


def reason(e):
    return (PREFIX+' 原会话的一次性选记补办，不是用户发言，不执行其他任务，不重复已完成的答复。'
            '仅核对刚才尚未处理的本人消息，不记录本提示。'+notice(e))


def stop(events,session,turn,at,epoch,enabled,active):
    e=last(events,session)
    if not available(e,at,epoch) or e['turn']!=turn:
        return {}
    c=e['check']
    if c['state'] in CLOSED:
        return {}
    c['state']='missing'
    if enabled and not active and 'retry_at' not in c and 'ended' not in c:
        c['retry_at']=int(at.timestamp())
        return dict(decision='block',reason=reason(e))
    c['ended']=True
    return {}


def pair(events,sid,at,epoch):
    session=chronicle.fingerprint(sid)
    current=last(events,session)
    if not available(current,at,epoch):
        return None,None
    previous=next((e for e in reversed(events) if e['session']==session
                   and e.get('check',{}).get('offered')==reference(current)),None)
    if not available(previous,at,epoch) or previous['check']['state'] in CLOSED:
        previous=None
    return current,previous


def select(events,sid,at,epoch,ref):
    if isinstance(ref,str) and re.fullmatch('[0-9a-f]{16}',ref):
        for e in pair(events,sid,at,epoch):
            if e and reference(e)==ref:
                return e
    raise ValueError('本窗口没有可用的本轮或上轮编号，不能跨窗口或过期补写')


def public(e,at):
    c=e['check']
    status=c['state']
    if status=='pending' and at.timestamp()-e['time']>=TTL:
        status='missing'
    return dict(at=chronicle.local(datetime.fromtimestamp(e['time'],timezone.utc)),
                status='missing' if status=='lost' else status,
                reason=c.get('reason'),via=c.get('via'),saved_by=c.get('saved_by'),
                retry='retry_at' in c,offered='offered' in c)


def inspect(events,sid,at,epoch):
    def item(e):
        return dict(public(e,at),ref=reference(e)) if e else None
    current,previous=pair(events,sid,at,epoch)
    return dict(current=item(current),previous=item(previous))


def decide(e,at,*,saved_by=None,skip=None):
    c=e['check']
    if saved_by in WRITERS:
        if c['state'] in ('saved','lost'):
            return
        c.pop('reason',None)
        c.update(state='saved',saved_by=saved_by)
    elif skip in REASONS:
        if c['state'] in CLOSED:
            if c.get('reason')==skip:
                return
            raise ValueError('已有有效回执，不能用跳过覆盖')
        c.update(state='lost' if skip=='lost' else 'skipped',reason=skip)
    else:
        raise ValueError('不支持的选记判断')
    c.update(at=int(at.timestamp()),via='later' if 'offered' in c else 'retry' if 'retry_at' in c else 'direct')


def report(events,at,here=None):
    """Anonymous window aliases only. The model's recovery references stay in the original window."""
    out=[]
    seen=set()
    for e in reversed(events):
        if e.get('check'):
            r=public(e,at)
            if r['status']=='pending' and e['session'] in seen:
                r['status']='missing'
            may_prompt=(r['status']=='missing' and r['reason']!='lost' and e['session'] not in seen
                        and at.timestamp()-e['time']<TTL)
            out.append(dict(r,window=e['session'][:6],here=e['session']==here,may_prompt=may_prompt))
        if e['event']=='UserPromptSubmit':
            seen.add(e['session'])
    return out

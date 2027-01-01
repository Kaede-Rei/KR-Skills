"""Local hints, not a second conversation store. Only a model can decide what matters."""
from datetime import datetime, timezone
import re

import chronicle

TTL = 6 * 3600
WINDOW = 6
REASONS = ('none','duplicate','excluded','lost')  # optional, for older clients
WRITERS = ('episode','capture','journal','remember','propose')
CLOSED = ('saved','skipped','lost','control')
# Only a priority signal for the next prompt. Never use these matches to create memories.
SIGNAL = re.compile(
    r'我(?:更?喜欢|不喜欢|希望|习惯|决定|改主意|学会|终于|第一次)|下次|从今以后|以后(?:都|别|不要|请|用|就)|'
    r'记住|帮我记|更正|纠正|说反了|你记错|约好|说定了|就这么定|定稿|我们(?:一起|决定)|'
    r"\b(?:i (?:prefer|usually|finally|learned|changed my mind)|remember this|from now on|we agreed|next time)\b",
    re.I)
REQUEST = re.compile(r'(?:请|麻烦)?(?:帮我)?补查(上一轮|最近几轮)[吧吗？?！!\s]*')


def reference(event):
    return event['turn'][:16]


def available(e,at,epoch):
    return bool(e and e.get('check') and e['check'].get('epoch')==epoch
                and e['origin']=='hook' and e['result']=='semantic' and e.get('basis') in ('message','received')
                and 'time' in e and 0<=at.timestamp()-e['time']<TTL)


def window(events,session,at,epoch):
    """Newest first. A filtered, manual, stale or legacy submission is a hard boundary."""
    result=[]
    for e in reversed(events):
        if e['event']!='UserPromptSubmit' or e['session']!=session:
            continue
        if not available(e,at,epoch):
            break
        result.append(e)
        if len(result)==WINDOW+1:
            break
    return result


def start(events,at,epoch,prompt,*,staged=False):
    current=events[-1]
    c=current['check']=dict(state='open',epoch=epoch)
    if not available(current,at,epoch):
        del current['check']
        return ''
    ref=reference(current)
    past=window(events,current['session'],at,epoch)[1:]
    request=REQUEST.fullmatch(prompt.strip())
    if request:
        c['state']='control'
        mode='request'
        if request[1]=='上一轮':
            past=past[:1]
        text='\n本人请求补查，只核对原窗口，别记录请求本身'
    else:
        if staged:
            c['pair']='pending'
            if re.search(r'更正|纠正|约定|说定|记住|以后都|你记错|我决定|改主意|agree|correct|remember this',prompt,re.I):
                return f'\n双方暂存中，明确约定或重要更正当场处理，原编号 {ref}'
            return '\n双方暂存，晨间提炼'
        if SIGNAL.search(prompt):
            c['signal']=True
        text=(f'\n本人私聊，主动判断新经历、偏好、更正及首次示范，值得留先离线 preflight 查重再用 episode --turn {ref}，无新增不回执')
        if (len(past)==WINDOW and all(e['check']['state'] not in CLOSED for e in past)
                and not any(e['check'].get('review')=='batch' for e in past[:WINDOW-1])):
            mode='batch'
        elif past and past[0]['check'].get('signal'):
            mode='signal'
            past=past[:1]
        else:
            return text
    offers=[]
    for offset,e in enumerate(past,1):
        old=e['check']
        if 'pair' in old or old['state'] in CLOSED or ('offered' in old and not request):
            continue
        old.update(offered=ref,offer_mode=mode)
        offers.append(f'前{offset}轮 {reference(e)}')
    if not offers:
        return text+('，没有可补查的未写入轮次' if request else '')
    c['review']=mode
    label={'batch':'集中回看','signal':'上轮可能有遗漏','request':'可补查'}[mode]
    return (text+f'\n{label}（仅本窗口最近合格输入）'+ '、'.join(offers)
            +'\n只在原情境仍清楚且有价值时查重，用 episode --turn 原编号补摘要，勿猜测或读旧聊天，无新增不回执')


def choices(events,sid,at,epoch):
    recent=window(events,chronicle.fingerprint(sid),at,epoch)
    if not recent:
        return None,[]
    current=recent[0]
    older=[(n,e) for n,e in enumerate(recent[1:],1)
           if e['check'].get('offered')==reference(current) and e['check']['state'] not in CLOSED]
    return current,older


def find(events,sid,at,epoch,ref=None):
    current,older=choices(events,sid,at,epoch)
    if current and current['check']['state']!='control' and (ref is None or ref==reference(current)):
        return current
    return next((e for _,e in older if reference(e)==ref),None)


def select(events,sid,at,epoch,ref):
    if isinstance(ref,str) and re.fullmatch('[0-9a-f]{16}',ref):
        item=find(events,sid,at,epoch,ref)
        if item:
            return item
    raise ValueError('请核对本轮提示中的选记编号，不可跨窗口、跨受限输入或过期补写')


def public(e,at):
    c=e['check']
    # An absent write is not evidence of a missed decision. Old retry flags are historical.
    state=c['state']
    status=('saved' if state=='saved' else 'control' if state=='control' else
            'quiet' if state in ('lost','skipped') else 'offered' if 'offered' in c else
            'signal' if c.get('signal') else 'quiet')
    if state=='open' and c.get('pair'):
        status='staged' if c['pair']=='paired' else 'pending_pair' if c['pair']=='pending' and at.timestamp()-e['time']<TTL else 'unpaired'
    return dict(pair=c.get('pair'),at=chronicle.local(datetime.fromtimestamp(e['time'],timezone.utc)),
                status=status,reason=c.get('reason'),via=c.get('via'),saved_by=c.get('saved_by'),
                trigger=c.get('offer_mode'),expired=at.timestamp()-e['time']>=TTL)


def inspect(events,sid,at,epoch):
    def item(e):
        return dict(public(e,at),ref=reference(e)) if e else None
    current,older=choices(events,sid,at,epoch)
    return dict(current=item(current),previous=item(older[0][1]) if older and older[0][0]==1 else None,
                review=[dict(item(e),offset=n) for n,e in older])


def decide(e,at,*,saved_by=None,skip=None):
    c=e['check']
    if saved_by in WRITERS:
        if c['state'] in ('saved','lost','control'):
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
    c.update(at=int(at.timestamp()),via='later' if 'offered' in c else 'direct')


def report(events,at,here=None):
    """Anonymous aliases only. Never send the recovery references to Studio."""
    return [dict(public(e,at),window=e['session'][:6],here=e['session']==here)
            for e in reversed(events) if e.get('check') and e['check']['state']!='control']

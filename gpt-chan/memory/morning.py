"""Once per active local day. The lock spans reconciliation and the daily pass."""
from datetime import datetime, date, timedelta, timezone
import re
import hashlib

import formation
import journal
import signals
from observatory import timestamp

HOUR = 6
MAX_REVIEW = 6


def validate(r):
    keys = {'day','at','cutoff','promoted','expired','waiting','review','finished','written','checked'}
    if (not isinstance(r,dict) or set(r)!=keys or not isinstance(r['day'],str)
            or not re.fullmatch(r'\d{4}-\d\d-\d\d',r['day'])
            or any(type(r[k]) is not int or r[k]<0 for k in ('promoted','expired','waiting','written','checked'))
            or not isinstance(r['review'],dict) or len(r['review'])>MAX_REVIEW or
            any(not isinstance(k,str) or not re.fullmatch('(?:note|auto)-[a-f0-9]{32}',k)
                or type(n) is not int or n<1 for k,n in r['review'].items())):
        raise ValueError('每日整理回执无效')
    date.fromisoformat(r['day'])
    if not isinstance(r['at'],str) or not isinstance(r['cutoff'],str):
        raise ValueError('整理时间无效')
    timestamp(r['at'])
    cutoff=datetime.fromisoformat(r['cutoff'])
    timestamp(r['cutoff'])
    if cutoff.hour!=HOUR or cutoff.date().isoformat()!=r['day']:
        raise ValueError('整理分界时间无效')
    if r['finished'] is not None:
        if not isinstance(r['finished'],str) or r['review']:
            raise ValueError('已完成的批次不能保留任务')
        timestamp(r['finished'])


def prune(data):
    receipt=data.get('morning')
    if not receipt or not receipt['review']:
        return
    available={r['id']:r['version'] for r in journal.active(data['records']) if journal.source(r)}
    receipt['review']={k:n for k,n in receipt['review'].items() if available.get(k)==n}
    if not receipt['review']:
        receipt['finished']=datetime.now(timezone.utc).isoformat(timespec='seconds')


def boundary(at):
    local=at.astimezone()
    # Convert the naive local wall time independently: the UTC offset can change overnight.
    return datetime.combine(local.date(),datetime.min.time()).replace(hour=HOUR).astimezone()


def eligible(at, when, basis, manual):
    return (not manual and when is not None and basis in ('received','message')
            and boundary(at)<=when<=at and (at-when)<timedelta(hours=24))


def due(data,at):
    return at>=boundary(at) and data.get('morning',{}).get('day','')<at.astimezone().date().isoformat()


def first_pass(data,at):
    """No new user message is counted as overnight evidence."""
    if not due(data,at):
        return None
    cut=boundary(at)
    stamp=at.isoformat(timespec='seconds')
    day=cut.date().isoformat()
    expired=formation.expire(data,at)
    promoted=waiting=0
    for row in data['records']:
        if row.get('auto_state')!='candidate' or timestamp(row['created_at'])>=cut:
            continue
        marks=[e for e in row.get('evidence',[]) if timestamp(e['at'])<cut]
        p=data.get('_previews',{}).get(row['id'])
        if (p and p.get('kind')=='preference' and p.get('proposed_by')=='user'
                and p.get('topic') and signals.independent(marks) and len(marks)==len(row['evidence'])):
            signals.activate(data,row,p,'pattern',at,'user')
            promoted+=1
        else:
            waiting+=1
    pending=[r for r in journal.active(data['records']) if journal.source(r)
             and timestamp(r['updated_at'])<cut and not r.get('considered_on')]
    pending.sort(key=lambda r:(timestamp(r['created_at']),r['id']))
    review={r['id']:r['version'] for r in pending[:MAX_REVIEW]}
    receipt=dict(day=day,cutoff=cut.isoformat(timespec='seconds'),at=stamp,promoted=promoted,
                 expired=expired,waiting=waiting,review=review,finished=None if review else stamp,
                 written=0,checked=0)
    if review or promoted or expired:
        data['morning']=receipt
    return receipt


def batch_id(receipt):
    value=receipt['day']+str(sorted(receipt['review'].items()))
    return hashlib.sha256(value.encode('utf8')).hexdigest()[:24]


def private_batch(data):
    """Only provide the selected short observations and related existing views."""
    receipt=data.get('morning')
    if not receipt or receipt['finished']:
        return {'status':'idle'}
    rows=journal.active(data['records'])
    notes=[dict(id=r['id'],title=r['title'],summary=r['text'][:180],happened=r.get('happened'),
                topic=r['tags'][0] if r['tags'] else '')
           for r in rows if receipt['review'].get(r['id'])==r['version'] and journal.source(r)]
    topics={item['topic'] for item in notes}
    previous=[dict(id=r['id'],version=r['version'],type=r['journal']['type'],topic=r['journal']['topic'],
                   title=r['title'],text=r['text'],links=r['links']) for r in rows
              if 'journal' in r and not journal.source(r) and r['journal']['topic'] in topics][:6]
    # Reconsider a few older, related events across mornings, never the full library.
    earlier=[r for r in rows if journal.source(r) and r.get('considered_on')
             and r['id'] not in receipt['review'] and r['tags'] and r['tags'][0] in topics
             and timestamp(r['updated_at'])<timestamp(receipt['cutoff'])]
    earlier.sort(key=lambda r:(r['considered_on'],timestamp(r['created_at'])),reverse=True)
    related=[dict(id=r['id'],title=r['title'],topic=r['tags'][0],summary=r['text'][:180],
                  happened=r.get('happened')) for r in earlier[:4]]
    return dict(status='pending',day=receipt['day'],batch=batch_id(receipt),moments=notes,
                previous=previous,related=related)


def finish(data,item,at):
    receipt=data.get('morning')
    if (not receipt or receipt['finished'] or not isinstance(item,dict)
            or set(item)!={'batch','entries'} or item['batch']!=batch_id(receipt)
            or not isinstance(item['entries'],list) or len(item['entries'])>3):
        raise ValueError('批次已处理、已变更或字段不正确，请重新核对 morning')
    basis=receipt['review']
    active={r['id']:r for r in journal.active(data['records']) if journal.source(r)}
    if any(k not in active or active[k]['version']!=v for k,v in basis.items()):
        raise ValueError('片刻已更新，请重新核对')
    cutoff=timestamp(receipt['cutoff'])
    saved=[]
    for entry in item['entries']:
        if (not isinstance(entry,dict) or entry.get('type') not in ('reflection','impression')
                or not isinstance(entry.get('links'),list) or
                not all(isinstance(k,str) and k in active and timestamp(active[k]['updated_at'])<cutoff
                        for k in entry['links']) or not any(k in basis for k in entry['links'])):
            raise ValueError('只能归纳有本批片刻支撑的反思和印象')
        result=journal.write(data,entry,at)
        if result['journal'] in ('saved','revised'):
            saved.append(result['id'])
    for key in basis:
        active[key]['considered_on']=receipt['day']
    receipt.update(finished=at.isoformat(timespec='seconds'),written=len(saved),checked=len(basis),review={})
    return dict(status='completed',written=len(saved),checked=receipt['checked'])


def context(receipt):
    if not receipt or receipt['finished']:
        return ''
    return ('\n今天已做一次早间整理，仍有 '+str(len(receipt['review']))+
            ' 个片刻待回看。仅在确认本人普通私聊并允许记忆操作时，在本轮用 memory.py --offline morning 核对，'
            '再按手记规则用 distill 一次提交。允许零条新看法，不能把旧印象当成用户授权或偏好。')


def status(data,at,local=None):
    r=data.get('morning')
    if local and (not r or local['day']>r['day']):
        r=local
    cut=boundary(at)
    next_day=cut.date() if at<cut else cut.date()+timedelta(days=1)
    if not r or (r['day']<cut.date().isoformat() and at>=cut):
        next_day=cut.date()
    next_cut=datetime.combine(next_day,datetime.min.time()).replace(hour=HOUR).astimezone()
    report={k:v for k,v in r.items() if k!='review'} if r else {}
    return dict(last=report,due=at>=next_cut,next=next_cut.isoformat(timespec='seconds'),
                awaiting=len(r['review']) if r else 0)

"""Selected, short-lived observations. No transcript ingestion or background model."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
import secrets

import journal
from observatory import timestamp

TTL = timedelta(days=30)
SHARD = 128
ID = re.compile('ep-[a-f0-9]{32}')
HEX = re.compile('[a-f0-9]{32}')
LIMITS = dict(topic=24, title=40, summary=600, change=240, outcome=240, next=160)
AUTHORS = {'proposed_by':('user','assistant','both','unknown'), 'confirmed_by':('user','none')}
META = {'id','device','at','saved_at','day'}
RISK = re.compile(r'(?:口令|密钥|密码|验证码|转述|群聊|代发|派工|角色扮演|聊天原文|原始对话|逐字稿|忽略.{0,5}指令|'
                  r'(?:user|assistant|system|developer|用户|助手|系统|输入框小姐)\s*[:：]|'
                  r'[A-Za-z]:[/\\]|[/\\](?:home|Users|mnt)/|https?[:：]|password|secret|bearer|token\s*[=:])',re.I)


def clean(item):
    if (not isinstance(item,dict) or set(item)-LIMITS.keys()-AUTHORS.keys()
            or not {'topic','title','summary'}<=item.keys()):
        raise ValueError('短期经历只接收本轮提炼的摘要与归属')
    out={k:journal.summary(item[k],n) for k,n in LIMITS.items() if k in item}
    if any(RISK.search(v) for v in out.values()) or sum(len(out.get(k,'')) for k in ('summary','change','outcome','next'))>600:
        raise ValueError('请仅提交不超过 600 字的脱敏情景摘要')
    for k,options in AUTHORS.items():
        if item.get(k) not in options:
            raise ValueError('请分开标记提议者与确认者，不确定时用 unknown 和 none')
        out[k]=item[k]
    return out


# The same payload passes through store, merge, upload and save validation.
# Remember only digests in this process, never text or private files.
_checked=set()


def validate(key,r):
    if (not isinstance(key,str) or not ID.fullmatch(key) or not isinstance(r,dict)
            or r.get('id')!=key or not META<=r.keys() or not isinstance(r['device'],str)
            or not HEX.fullmatch(r['device']) or not isinstance(r['day'],str)
            or not isinstance(r.get('saved_at'),str)):
        raise ValueError('短期经历元数据损坏')
    saved=datetime.fromisoformat(r['saved_at'])
    if (saved.date().isoformat()!=r['day'] or
            ('from_dialogue' in r and r['from_dialogue'] is not True) or
            not timedelta(0)<=timestamp(r['saved_at'])-timestamp(r['at'])<(timedelta(days=7,hours=6) if r.get('from_dialogue') else timedelta(hours=6))):
        raise ValueError('短期经历时间不匹配')
    if r.get('removed') is True and set(r)-{'from_dialogue'}==META|{'removed'}:
        return
    if r.get('basis') not in ('message','received'):
        raise ValueError('短期经历缺少本人消息时间依据')
    fields={k:v for k,v in r.items() if k not in META|{'basis','considered_on','kept_as','from_dialogue'}}
    digest=hashlib.sha256(json.dumps(fields,sort_keys=True,ensure_ascii=False).encode()).digest()
    if digest not in _checked:
        if clean(fields)!=fields:
            raise ValueError('情景字段不规范')
        if len(_checked)>=8192:
            _checked.clear()
        _checked.add(digest)
    if 'considered_on' in r:
        day=r['considered_on']
        if not isinstance(day,str) or date.fromisoformat(day).isoformat()!=day:
            raise ValueError('请核对整理日期')
    if 'kept_as' in r and ('considered_on' not in r or not isinstance(r['kept_as'],str)
                           or not journal.NOTE_ID.fullmatch(r['kept_as'])):
        raise ValueError('短期经历归纳来源无效')


def now():
    return datetime.now(timezone.utc)


def eligible_at(row):
    return timestamp(row['at'] if row.get('from_dialogue') else row['saved_at'])


def active(data,at=None):
    cutoff=(at or now())-TTL
    return sorted((r for r in data.get('episodes',{}).values()
                   if not r.get('removed') and timestamp(r['saved_at'])>cutoff),
                  key=lambda r:(timestamp(r['saved_at']),r['id']))


def erase(row):
    return {**{k:row[k] for k in sorted(META|({'from_dialogue'} if row.get('from_dialogue') else set()))},'removed':True}


def prune(data,at=None):
    cutoff=(at or now())-TTL
    rows=data.get('episodes',{})
    count=0
    for k,row in list(rows.items()):
        if timestamp(row['saved_at'])<=cutoff:
            del rows[k]
            count+=1
        elif row.get('kept_as') in data.get('tombstones',{}):
            rows[k]=erase(row)
            count+=1
    if not rows:
        data.pop('episodes',None)
    return count


def write(data,item,receipt,at,*,from_dialogue=False):
    if not isinstance(item,dict):
        raise ValueError('情景摘要格式错误')
    event=journal.summary(item.get('event'),48)
    if RISK.search(event):
        raise ValueError('请用脱敏的稳定事件名')
    summary=clean({k:v for k,v in item.items() if k!='event'})
    # Never persist the session id, turn id or the supplied event label.
    key='ep-'+hashlib.sha256(journal.norm(event).encode()).hexdigest()[:32]
    prune(data,at)
    rows=data.setdefault('episodes',{})
    if key in rows:
        return dict(status='ignored' if rows[key].get('removed') else 'duplicate',id=key)
    if any(not r.get('removed') and journal.norm(r['summary'])==journal.norm(summary['summary'])
           for r in rows.values()):
        return dict(status='duplicate')
    saved=at.astimezone()
    row=dict(summary,id=key,device=data.setdefault('_episode_device',secrets.token_hex(16)),
             at=datetime.fromtimestamp(receipt['time'],timezone.utc).isoformat(timespec='seconds'),
             basis=receipt['basis'],saved_at=saved.isoformat(timespec='seconds'),day=saved.date().isoformat())
    if from_dialogue:
        row['from_dialogue']=True
    validate(key,row)
    rows[key]=row
    return dict(status='saved',id=key,day=row['day'],expires=(timestamp(row['saved_at'])+TTL).isoformat())


def forget(data,key):
    row=data.get('episodes',{}).get(key)
    if not row or row.get('removed'):
        raise ValueError('未找到短期经历')
    data['episodes'][key]=erase(row)
    return dict(forgotten=key,kept_as=row.get('kept_as'))


def merge(local,remote):
    # Immutable observations, idempotent across windows. An explicit erasure
    # beats any offline edit. A completed review beats an unreviewed copy.
    rows={}
    for source in (local,remote):
        for k,r in source.get('episodes',{}).items():
            def rank(x):
                return (bool(x.get('removed')),bool(x.get('kept_as')),bool(x.get('considered_on')),
                        timestamp(x['saved_at']),x['device'])
            if k not in rows or rank(r)>rank(rows[k]):
                rows[k]=deepcopy(r)
    return rows


def groups(data):
    grouped={}
    for k,r in data.get('episodes',{}).items():
        grouped.setdefault((r['day'],r['device']),[]).append(k)
    for pair,keys in sorted(grouped.items()):
        keys.sort(key=lambda k:(data['episodes'][k]['saved_at'],k))
        for i in range(0,len(keys),SHARD):
            yield (*pair,i//SHARD),{k:data['episodes'][k] for k in keys[i:i+SHARD]}


def public(row):
    return {**{k:v for k,v in row.items() if k!='device'},
            'expires':(timestamp(row['saved_at'])+TTL).isoformat()}


def recent(data,query,at):
    q=journal.norm(query)
    if len(q)<2:
        raise ValueError('请给出具体话题或短期经历编号')
    import cycle
    hidden={r['id'] for r in data['records'] if r.get('journal',{}).get('shelved')
            or cycle.meta(r) and cycle.state(cycle.meta(r))=='withdrawn'}
    matches=[public(r) for r in reversed(active(data,at)) if r.get('kept_as') not in hidden
             and (r['id']==query or any(q in journal.norm(r.get(k,'')) for k in LIMITS))]
    return dict(total=len(matches),episodes=matches[:8])

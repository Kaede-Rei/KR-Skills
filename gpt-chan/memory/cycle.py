"""Model-reviewed observations. Only the current assistant supplies meaning and decisions."""
from datetime import date, datetime, timedelta
import re

import episodic
import journal
from observatory import timestamp

STEPS = (1, 3, 7, 14, 30)
LIMIT = 12
STATES = ('watch', 'fade', 'archive', 'long', 'withdrawn')
TYPES = ('pattern', 'moment', 'practice')


def meta(row):
    return row.get('journal', {}).get('cycle')


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('整理日期无效')
    return date.fromisoformat(value)


def review_day(stamp):
    t = timestamp(stamp).astimezone()
    return t.date() + timedelta(days=int(t.hour >= 6))


def first_day(row, receipt):
    """First eligible local cutoff, even if no conversation occurred on that date."""
    return min(review_day(row['at'] if row.get('from_dialogue') else row['saved_at']), day(receipt['day']))


def validate(c):
    if (not isinstance(c, dict) or set(c) != {'type','born','history','support'}
            or c['type'] not in TYPES or not isinstance(c['support'],dict) or len(c['support'])>8
            or not isinstance(c['history'],list) or not 1<=len(c['history'])<=32):
        raise ValueError('多轮整理格式错误')
    start = day(c['born'])
    previous = start - timedelta(days=1)
    for point in c['history']:
        if (not isinstance(point,dict) or set(point)!={'day','state'} or point['state'] not in STATES
                or not previous <= day(point['day']) or day(point['day'])<start):
            raise ValueError('整理轨迹无效')
        previous=day(point['day'])
    times=[]
    for key,stamp in c['support'].items():
        if not episodic.ID.fullmatch(key) or not isinstance(stamp,str):
            raise ValueError('独立依据格式错误')
        times.append(timestamp(stamp))
    times.sort()
    if any(b-a<timedelta(hours=12) for a,b in zip(times,times[1:])):
        raise ValueError('独立依据过近')
    if state(c)=='long' and ((previous-start).days<29 or (c['type']=='pattern' and len(times)<2)):
        raise ValueError('长期归纳缺少复查或独立依据')


def state(c):
    return c['history'][-1]['state']


def public(c):
    first = day(c['born'])
    latest = day(c['history'][-1]['day'])
    pending = next((n for n in STEPS if first+timedelta(days=n-1)>latest),None)
    if state(c) not in ('watch','fade'):
        pending = None
    return dict(type=c['type'], state=state(c), born=c['born'], history=c['history'],
                support_count=len(c['support']), next_stage=pending,
                next_day=(first+timedelta(days=pending-1)).isoformat() if pending else None)


def ready(row):
    return meta(row) and not row['journal']['shelved'] and state(meta(row))!='withdrawn'


def due(data, date_key):
    items=[]
    for row in data['records']:
        if ready(row):
            planned=public(meta(row))['next_day']
            if planned and planned<=date_key:
                items.append((planned,row['id'],row['version']))
    return {k:v for _,k,v in sorted(items)[:LIMIT]}


def options(data, receipt):
    """Due items must be addressed. Related topics are hints, never automatic merges."""
    pending=receipt['cycle']['due']
    topics={data['episodes'][k]['topic'] for k in receipt.get('short',{})}
    required,related=[],[]
    for row in data['records']:
        if not ready(row):
            continue
        must=pending.get(row['id'])==row['version']
        c=meta(row)
        if not must and (row['journal']['topic'] not in topics or c['born']>receipt['day']):
            continue
        entry=public(c)
        age=(day(receipt['day'])-day(c['born'])).days+1
        entry.update(id=row['id'],version=row['version'],required=must,age=age,
                     stage=max(n for n in STEPS if n<=age),title=row['title'],
                     topic=row['journal']['topic'],text=row['text'],why=row['journal']['why'])
        (required if must else related).append(entry)
    return required+sorted(related,key=lambda r:(r['born'],r['id']),reverse=True)[:LIMIT]


def check_page(p):
    if (not isinstance(p,dict) or set(p)!={'page','due','reviewed','created'}
            or any(type(p[k]) is not int or p[k]<int(k=='page') for k in ('page','reviewed','created'))
            or not isinstance(p['due'],dict) or len(p['due'])>LIMIT
            or any(not journal.NOTE_ID.fullmatch(k) or type(v) is not int or v<1 for k,v in p['due'].items())):
        raise ValueError('本轮复查清单无效')


def add_support(c, rows, selected):
    for k in sorted(selected, key=lambda key:rows[key]['at']):
        r=rows[k]
        # Authorship alone never qualifies. Only explicit model-selected supporting uses count.
        if r['proposed_by']!='user':
            raise ValueError('本人独立依据不能来自助手示范、共同提议或不明来源')
        stamp=r['at']
        if any(abs(timestamp(stamp)-timestamp(t))<timedelta(hours=12) or review_day(stamp)==review_day(t)
               for t in c['support'].values()):
            continue
        if len(c['support'])<8:
            c['support'][k]=stamp


def matching(data, topic):
    """Exact topic only, for deduplication and checking a correction, never for use as facts."""
    rows=[r for r in data['records'] if ready(r) and journal.norm(r['journal']['topic'])==journal.norm(topic)]
    return [dict(id=r['id'],version=r['version'],state=state(meta(r)),title=r['title'])
            for r in sorted(rows,key=lambda r:timestamp(r['updated_at']),reverse=True)[:8]]


def transition(row,day_key,action):
    c=meta(row)
    c['history'].append(dict(day=day_key,state=action))
    if len(c['history'])>32:
        del c['history'][1]
    validate(c)
    row['considered_on']=day_key
    row['importance']={'watch':.34,'fade':.12,'archive':.05,'withdrawn':0,'long':.6}[action]
    row['half_life_days']=min(360,60+30*len(c['support'])) if action=='long' else 8


def record_episode(data, item, receipt, at):
    """A confirmed counterexample can retire an inference immediately, in the same write."""
    if not isinstance(item,dict) or 'withdraw' not in item:
        return episodic.write(data,item,receipt,at)
    target=item['withdraw']
    if (not isinstance(target,dict) or set(target)!={'id','version'} or type(target['version']) is not int
            or item.get('proposed_by')!='user' or item.get('confirmed_by')!='user'):
        raise ValueError('立即撤回只适用于本人明确更正，请核对编号和版本')
    row=next((r for r in data['records'] if r['id']==target['id']),None)
    if (not row or not ready(row) or row['version']!=target['version']
            or row['journal']['topic']!=item.get('topic')):
        raise ValueError('请重新核对同主题的有效观察及版本')
    day_key=at.astimezone().date().isoformat()
    if day_key<meta(row)['history'][-1]['day']:
        raise ValueError('本机日期早于上次复查，请核对时区')
    result=episodic.write(data,{k:v for k,v in item.items() if k!='withdraw'},receipt,at)
    if result['status']=='saved':
        transition(row,day_key,'withdrawn')
        row.update(version=row['version']+1,updated_at=at.isoformat(timespec='seconds'))
        result['withdrawn']=row['id']
    return result


def decide(data, receipt, decisions, at):
    """Validate and apply a complete page inside morning.finish's isolated working copy."""
    page=receipt['cycle']
    pending=receipt.get('short',{})
    rows={r['id']:r for r in episodic.active(data,at) if r['id'] in pending and not r.get('considered_on')}
    import cloud
    if any(k not in rows or cloud.digest(rows[k])!=v or episodic.eligible_at(rows[k])>=timestamp(receipt['cutoff'])
           for k,v in pending.items()):
        raise ValueError('短期经历已变化，请重新读取 morning')
    available={item['id']:item for item in options(data,receipt)}
    targets={r['id']:r for r in data['records'] if r['id'] in available}
    if not isinstance(decisions,list) or len(decisions)>len(pending)+len(page['due']):
        raise ValueError('请按页提交模型的复查决定')
    used=set()
    addressed=set()
    for item in decisions:
        if not isinstance(item,dict):
            raise ValueError('每个决定必须为对象')
        new='id' not in item
        keys={'ids','support','state','title','text','why'} | ({'topic','type'} if new else {'id','version'})
        if set(item)!=keys or item['state'] not in STATES:
            raise ValueError('复查决定字段或状态无效')
        ids,support=item['ids'],item['support']
        if (not isinstance(ids,list) or not isinstance(support,list)
                or any(not isinstance(k,str) or k not in pending or k in used for k in ids)
                or any(not isinstance(k,str) or k not in ids for k in support)
                or len(set(ids))!=len(ids) or len(set(support))!=len(support)):
            raise ValueError('需使用本页未重复的短期编号和有效的本人依据子集')
        used.update(ids)
        title,text,why=[journal.summary(item[k],limit) for k,limit in [('title',40),('text',180),('why',120)]]
        if any(episodic.RISK.search(t) for t in (title,text,why)):
            raise ValueError('请仅归纳无敏感信息的观察')
        action=item['state']
        if new:
            if not ids or item['type'] not in TYPES:
                raise ValueError('新观察需有来源及有效类型')
            birth=min(first_day(rows[k],receipt) for k in ids)
            age=(day(receipt['day'])-birth).days+1
            if ((age<30 and action!='watch') or
                    (age>=30 and action not in ('long','archive'))):
                raise ValueError('新观察先进入观察，初次回看就已满第 30 天的需有依据地保留或归档')
            ans=journal.write(data,dict(type='moment',topic=item['topic'],title=title,text=text,why=why),at)
            if ans['journal']!='saved':
                raise ValueError('该归纳已存在或被删除，请重新核对')
            row=data['records'][-1]
            c=dict(type=item['type'],born=birth.isoformat(),history=[],support={})
            row['journal']['cycle']=c
            row['source']='本人私聊 · 助手分轮归纳'
            page['created']+=1
        else:
            key=item['id']
            if (not isinstance(key,str) or key not in targets or key in addressed
                    or type(item['version']) is not int or item['version']!=targets[key]['version']
                    or (key not in page['due'] and not ids)):
                raise ValueError('复查对象已变化、重复或缺少新依据')
            row=targets[key]
            addressed.add(key)
            c=meta(row)
            age=available[key]['age']
            if (age>=30 and action in ('watch','fade')) or (age<30 and action=='long'):
                raise ValueError('长期保留需满第 30 天，到期请明确保留、归档或撤回')
            if state(c)=='archive' and action=='long' and not ids:
                raise ValueError('重新启用归档需要新依据')
            if journal.note_key('moment',text) in data['tombstones']:
                raise ValueError('不能通过复查恢复已删除的手记')
            if any(r is not row and journal.norm(r['text'])==journal.norm(text) for r in data['records']):
                raise ValueError('已存在相同摘要')
            row.update(title=title,text=text,updated_at=at.isoformat(timespec='seconds'),version=row['version']+1)
            row['journal']['why']=why
        add_support(c, rows, support)
        transition(row,receipt['day'],action)
        for k in ids:
            rows[k]['kept_as']=row['id']
    if not set(page['due'])<=addressed:
        raise ValueError('请逐条复查到期观察，不能把未处理的条目标成已完成')
    for r in rows.values():
        r['considered_on']=receipt['day']
    page['reviewed']+=len(addressed)
    page['due']={}
    return len(decisions)

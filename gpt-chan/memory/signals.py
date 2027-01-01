"""Evidence from the current private conversation. No transcript or second model."""
from datetime import date, timedelta
import re

import chronicle
import formation as learn
import journal
from observatory import timestamp
from recall import promote, reinforce

LIMIT = 8
KINDS = ('preference','episode','project')


def current_receipt(path, sid, now, *, review=False):
    # Same window only. Do not borrow evidence from an older allowed turn.
    last = next((r for r in reversed(chronicle.load(path))
                 if r['session']==chronicle.fingerprint(sid) and r['event']=='UserPromptSubmit'), None)
    if (not last or last.get('origin')!='hook' or last.get('basis') not in ('message','received')
            or last['result'] in ('stale','conflict','time_only') or (last['result']=='review_only' and not review)
            or not 0<=now.timestamp()-last['time']<21600):
        raise ValueError('缺少本窗口可用的本人消息回执')
    return last


def current_event(path, sid, now):
    return current_receipt(path,sid,now)['turn'][:32]


def validate_marks(marks):
    if not isinstance(marks,list) or not 1<=len(marks)<=LIMIT:
        raise ValueError('依据数量错误')
    for m in marks:
        if (not isinstance(m,dict) or set(m)!={'at','event','turn'}
                or not all(isinstance(m[k],str) and re.fullmatch('[0-9a-f]{32}',m[k]) for k in ('event','turn'))):
            raise ValueError('依据格式错误')
        timestamp(m['at'])


def independent(marks):
    for a in marks:
        for b in marks:
            first,second = timestamp(a['at']),timestamp(b['at'])
            if (second-first>=timedelta(hours=12) and first.astimezone().date()!=second.astimezone().date()
                    and a['event']!=b['event'] and a['turn']!=b['turn']):
                return True
    return False


def pending(data, query, now):
    """Local proposals are for evidence matching only. Never include them in normal recall."""
    if not isinstance(query,str) or not query.strip():
        raise ValueError('请给出当前相关主题')
    tokens = set(re.findall(r'(?=([\u4e00-\u9fff]{2}))',query.casefold()))
    tokens.update(re.findall('[a-z0-9]+',query.casefold()))
    results=[]
    for r in data['records']:
        if r.get('auto_state')!='candidate' or now-timestamp(r['created_at'])>=learn.WINDOW:
            continue
        p=data.get('_previews',{}).get(r['id'])
        if not p:
            continue
        label=' '.join(str(p.get(k,'')) for k in ('title','topic','summary')).casefold()
        score=sum(t in label for t in tokens)+int(query.casefold() in label)
        if score:
            item={k:p[k] for k in ('title','topic','summary','kind','proposed_by') if k in p}
            results.append((score,dict(item,id=r['id'],version=r['version'],evidence=len(r.get('evidence',[])))))
    return [v for _,v in sorted(results,key=lambda pair:-pair[0])[:5]]


def activate(data,row,preview,mode,at,author):
    stamp=at.isoformat(timespec='seconds')
    why={'pattern':'不同日期的独立本人陈述 · 整理归纳，未逐字确认',
         'explicit':'本人明确的长期约定','correction':'本人明确更正',
         'milestone':'共同经历 · 已核实完成，助手提炼'}[mode]
    created=row['created_at']
    fresh='auto_state' in row or not row.get('version')
    if fresh:
        promote(row,preview['kind'])
    row.update(title=preview['title'],text=preview['summary'],source=why,tags=[preview['topic']],
               proposed_by=author,confirmed_by='user' if mode in ('explicit','correction') else 'unknown',
               updated_at=stamp,version=row['version']+1,last_recalled_at=stamp,
               origin_kind=mode,first_seen=row.get('first_seen',created))
    for k in ('auto_session','auto_state','proposal_only','confirmed_on','facts','happened','last_reinforced'):
        row.pop(k,None)
    row['reinforcements']=0
    if row['confirmed_by']=='user':
        row['confirmed_on']=row['evidence'][-1]['at']
    if preview.get('happened'):
        row['happened']=preview['happened']
    data.get('_previews',{}).pop(row['id'],None)


def capture(data, input_, session, turn, at, *, observed=None):
    """Interpretation is supplied by the main assistant, evidence limits are local."""
    allowed={'title','summary','topic','kind','event','basis','proposed_by','target','expected_version','happened'}
    if not isinstance(input_,dict) or set(input_)-allowed:
        raise ValueError('只接收本轮脱敏摘要与依据')
    p={k:journal.summary(input_.get(k),n) for k,n in (('title',40),('topic',24),('summary',120))}
    event=journal.summary(input_.get('event'),48)
    kind,mode,author=(input_.get(k) for k in ('kind','basis','proposed_by'))
    if (kind not in KINDS or mode not in ('pattern','explicit','correction','milestone') or
            (mode=='milestone' and (kind!='episode' or author not in ('both','user'))) or
            (mode!='milestone' and (author not in ('user','assistant','both') or kind=='episode')) or
            (mode in ('pattern','correction') and author!='user') or
            (mode=='pattern' and kind!='preference')):
        raise ValueError('不能用助手猜测代替用户陈述，片刻与印象请写入手记')
    p.update(kind=kind,proposed_by=author)
    if 'happened' in input_:
        when=input_['happened']
        if (kind!='episode' or not isinstance(when,str) or not re.fullmatch(r'\d{4}-\d\d-\d\d',when)
                or date.fromisoformat(when)>at.astimezone().date()):
            raise ValueError('请核对事件日期')
        p['happened']=when
    stamp=at.isoformat(timespec='seconds')
    mark=dict(event=learn._digest(journal.norm(event)),turn=turn,
              at=observed.isoformat(timespec='seconds') if observed else stamp)
    validate_marks([mark])
    target=input_.get('target')
    if mode=='correction' and not target:
        raise ValueError('更正须指明旧编号和版本')
    # Event identity is independent of the conversation ID and precise wording.
    identity=mark['event'] if kind=='episode' else journal.norm(p['summary'])
    key='auto-'+learn._digest('signal:'+kind+'|'+journal.norm(p['topic'])+'|'+identity)
    old='auto-'+learn._digest('review:'+kind+'|'+learn._normalize(p['summary']))
    if not target and any(r['id']==old for r in data['records']):
        key=old
    if any(k in data['tombstones'] and data['tombstones'][k]!=learn._expiry(k) for k in (key,old)):
        return {'status':'ignored'}
    key=target or key
    r=next((v for v in data['records'] if v['id']==key),None)
    if target and (not r or type(input_.get('expected_version')) is not int or r['version']!=input_['expected_version']):
        raise ValueError('目标已变化，请重新核对')
    if not target and any(v['id']!=key and journal.norm(v['text'])==journal.norm(p['summary'])
                          for v in data['records']):
        return {'status':'duplicate'}
    existing = r is not None
    if r is None:
        data['tombstones'].pop(key,None)
        r=dict(id=key,created_at=stamp,updated_at=stamp,title='待确认',text='未保存原文',
               source='自动候选',tags=[],version=int(mode=='pattern'),auto_state='candidate',
               auto_session=learn._digest('session:'+session))
        promote(r,'temporary',0)
        data['records'].append(r)
    is_pending=r.get('auto_state')=='candidate'
    before=data.get('_previews',{}).get(key,{}) if is_pending else r
    if ('journal' in r or r.get('pinned') or before.get('kind',kind)!=kind
            or (target and is_pending and (not before or before.get('topic',p['topic'])!=p['topic']))
            or (not is_pending and p['topic'] not in r.get('tags',[])) or (mode=='correction' and is_pending)):
        raise ValueError('请核对目标类型、范围和原有资料')
    marks=r.get('evidence',[])
    if any(m['turn']==turn or m['event']==mark['event'] for m in marks):
        return {'status':'duplicate','id':key}
    endorsement=(target and not is_pending and mode=='explicit' and r.get('origin_kind')=='pattern'
                 and r.get('confirmed_by')!='user' and not r.get('facts'))
    if not is_pending and mode!='correction' and not endorsement:
        if (not target or mode!='pattern' or r.get('origin_kind') not in ('pattern','explicit','correction')
                or not independent(marks[-1:]+[mark]) or not reinforce(r,stamp)):
            return {'status':'duplicate','id':key}
        r.update(evidence=(marks+[mark])[-LIMIT:],version=r['version']+1,updated_at=stamp)
        return {'status':'reinforced','id':key}
    if mode=='correction' and (not r.get('origin_kind') or r.get('facts')):
        raise ValueError('请用 remember 按版本修正含历史来源的记录，保留原有归属')
    r['evidence']=([mark] if mode=='correction' else (marks+[mark])[-LIMIT:])
    if mode=='pattern':
        if r.pop('proposal_only',False):
            r['created_at']=stamp
        if existing:
            r.update(version=r['version']+1,updated_at=stamp)
        data.setdefault('_previews',{})[key]=p
        status='ready' if independent(r['evidence']) else 'candidate'
    else:
        activate(data,r,p,mode,at,author)
        status='corrected' if mode=='correction' else 'saved'
    return dict(id=key,status=status,version=r['version'],evidence=len(r['evidence']))

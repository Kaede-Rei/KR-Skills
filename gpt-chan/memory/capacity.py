"""Aggregate sizes only. Never export the text, titles or private file names."""
import cloud
import delta
import sqlite_store as db
import journal
from recall import promote


def samples():
    # Representative v2 shapes, not samples from an owner's conversations.
    t = '2026-01-01T00:00:00+00:00'
    sample = dict(id='note-'+'0'*32, title='观星手册里留白的一页', tags=['观星手册'],
                  text='我们一起画完第一张星图，云挡住的星星留给下一次观测再补上',
                  created_at=t, updated_at=t, source='本人私聊 · ChatGPT 选记',
                  proposed_by='assistant', version=1)
    promote(sample, 'episode', .56)
    note = dict(sample, journal=dict(type='moment',why='留出空白，下一回就知道该从哪里继续',
                                    topic='观星手册',shelved=False,origin='assistant'))
    fact = dict(sample, id='memo-'+'1'*32, proposed_by='user',confirmed_by='user',
                confirmed_on=t,source='本人私聊 · 已核实的共同经历')
    brief = dict(fact, id='memo-'+'2'*32, text='观星手册摘要与后续发现'*12)
    pending = dict(sample, id='auto-'+'a'*32,title='待确认',text='未保存原文',tags=[],source='自动候选',
                   auto_state='candidate',auto_session='f'*32)
    pending.pop('proposed_by')
    promote(pending,'temporary',0)
    mark=dict(event='0'*32,turn='1'*32,at=t)
    fact.update(id='auto-'+'1'*32,origin_kind='explicit',first_seen=t,evidence=[mark])
    pending['evidence']=[mark]
    note['considered_on']=t[:10]
    return dict(note=note, fact=fact, digest=brief, pending=pending)


def layout(data,path):
    """Expose aggregate counts only. Reading Studio never makes a network request."""
    local=db.active(path) if path else None
    state=data.get('_sync',{})
    protocol=state.get('protocol',2 if state else None)
    split=protocol!=2
    current=delta.parts(data)
    # Length-only approximation until the server assigns real per-file revision IDs.
    specs={k:[family,'0'*64,len(cloud.wire(value)),'0'*32,'0'*16]
           for k,(family,value) in current.items()}
    index_size=len(cloud.wire(dict(schema_version=3,files=specs)))
    payload=sum(s[2] for s in specs.values())
    largest=max([index_size]+[s[2] for s in specs.values()])
    changed=sum(state.get('base',{}).get(k)!=cloud.digest(v) for k,v in cloud.entries(data).items())
    changed+=int(state.get('morning')!=cloud.digest(data.get('morning')))
    changed+=int(state.get('episodes')!=cloud.digest(data.get('episodes')))
    changed+=int(state.get('dialogue')!=cloud.digest(data.get('dialogue')))
    if not changed and protocol==3 and state.get('bytes') and state.get('files')==len(current):
        index_size=max(0,state['bytes']-payload)
        largest=max([index_size]+[s[2] for s in specs.values()])
    estimate=payload+index_size if split else len(cloud.wire(cloud.snapshot(data)))
    return dict(engine='SQLite' if local and db.sql(local) else 'JSON',protocol=protocol,
                local_bytes=local.stat().st_size if local and local.is_file() else 0,
                dirty_count=changed,cleanup_pending=bool(local and cloud.profile(local).with_suffix('.cleanup.json').exists()),
                synced_bytes=state.get('bytes'),synced_files=state.get('files'),
                estimated=estimate,index_bytes=index_size if split else 0,
                per_index_entry=round((index_size-len(cloud.wire(dict(schema_version=3,files={}))))/len(specs)) if specs and split else 194 if split else 0,
                largest=largest if split else estimate,limit=delta.LIMIT if split else cloud.MAX_BYTES)


def measure(data,path=None):
    if data.get('schema_version')!=2:
        raise ValueError('请先核对记忆库版本')
    doc = cloud.snapshot(data)
    groups = {k: {'count':0, 'bytes':0} for k in ('formal','journal','candidate','markers')}
    # A subset of the file, not additional storage or raw conversation history.
    outstanding = dict(moments=0, candidates=0, bytes=0)
    for r in doc['records']:
        name = 'journal' if 'journal' in r else 'candidate' if r.get('auto_state')=='candidate' else 'formal'
        groups[name]['count'] += 1
        length = len(cloud.wire(r))
        groups[name]['bytes'] += length
        if name=='candidate':
            outstanding['candidates']+=1
            outstanding['bytes']+=length
        elif journal.source(r) and not r.get('considered_on') and not r.get('journal',{}).get('shelved'):
            outstanding['moments']+=1
            outstanding['bytes']+=length
    groups['markers'] = dict(count=len(doc['tombstones']),bytes=len(cloud.wire(doc['tombstones']))-2)
    import episodic
    rows=episodic.active(data)
    short=dict(count=len(rows),waiting=sum('considered_on' not in r for r in rows),
               bytes=sum(len(cloud.wire(batch)) for _,batch in episodic.groups(data)),
               files=sum(1 for _ in episodic.groups(data)),days=episodic.TTL.days)
    size = len(cloud.wire(doc))
    for group in groups.values():
        group['average'] = round(group['bytes']/max(group['count'],1))
    unit = {k:len(cloud.wire(v))+2 for k,v in samples().items()}
    # New record cost includes JSON comma and space. The planning slider uses a fixed fictional size.
    unit['raw']=2048
    disk=layout(data,path)
    return dict(bytes=size, disk=disk,short=short,limit=disk['limit'], groups=groups, per_entry=unit, outstanding=outstanding,
                framework=size-sum(g['bytes'] for g in groups.values())-max(0,len(cloud.wire(data.get('episodes',{})))-2),
                preview_local_bytes=len(cloud.wire(data.get('_previews',{})))-2,
                marker_per_expiry=len(cloud.wire({'auto-'+'0'*32:'1'*32})),
                warning=disk["largest"]>=disk["limit"]*.75)

"""Aggregate sizes only. Never export the text, titles or private file names."""
import cloud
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


def measure(data):
    if data.get('schema_version')!=2:
        raise ValueError('请先核对记忆库版本')
    doc = cloud.snapshot(data)
    groups = {k: {'count':0, 'bytes':0} for k in ('formal','journal','candidate','markers')}
    for r in doc['records']:
        name = 'journal' if 'journal' in r else 'candidate' if r.get('auto_state')=='candidate' else 'formal'
        groups[name]['count'] += 1
        groups[name]['bytes'] += len(cloud.wire(r))
    groups['markers'] = dict(count=len(doc['tombstones']),bytes=len(cloud.wire(doc['tombstones']))-2)
    size = len(cloud.wire(doc))
    for group in groups.values():
        group['average'] = round(group['bytes']/max(group['count'],1))
    unit = {k:len(cloud.wire(v))+2 for k,v in samples().items()}
    # New record cost includes JSON comma and space. No dialogues are collected.
    unit['raw']=2048
    return dict(bytes=size, limit=cloud.MAX_BYTES, groups=groups, per_entry=unit,
                framework=size-sum(g['bytes'] for g in groups.values()),
                preview_local_bytes=len(cloud.wire(data.get('_previews',{})))-2,
                marker_per_expiry=len(cloud.wire({'auto-'+'0'*32:'1'*32})),
                warning=size>=cloud.MAX_BYTES*.75)

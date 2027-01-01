"""Short assistant observations, never user policy or raw conversation logs."""
from datetime import date
import hashlib
import re
import unicodedata

from recall import promote

TYPES = {'moment': '片刻', 'reflection': '反思', 'impression': '印象'}
NOTE_ID = re.compile('note-[a-f0-9]{32}')


def norm(value):
    return re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', value).casefold())


def summary(value, limit):
    from hook import EXTERNAL, _UNSAFE_BLOCK
    from associate import _RISK
    if (not isinstance(value, str) or not 2 <= len(value.strip()) <= limit or not value.isprintable()
            or EXTERNAL.search(value) or _UNSAFE_BLOCK.search(value) or _RISK.search(value)
            or re.search(r'@|://|[<>\\\x60]|\d{6,}|[a-zA-Z0-9_-]{24,}|电话|邮箱|以后必须|必须遵守', value)
            or not norm(value)):
        raise ValueError('手记只接收简短、无敏感内容的观察摘要')
    return value.strip()


def check_links(kind, links):
    minimum = {'moment': 0, 'reflection': 1, 'impression': 2}[kind]
    if (not isinstance(links, list) or not minimum <= len(links) <= (6 if minimum else 0)
            or any(not isinstance(x, str) or not re.fullmatch(r'(?:note|auto)-[a-f0-9]{32}',x) for x in links)
            or len(set(links)) != len(links)):
        raise ValueError('片刻不引用其他手记，反思至少需要一个片刻，印象至少需要两个独立片刻')


def validate(row):
    j = row.get('journal')
    if (not isinstance(j, dict) or set(j)-{'cycle'} != {'type','why','topic','shelved','origin'}
            or not isinstance(j.get('type'), str) or j.get('type') not in TYPES or j.get('origin') not in ('assistant','hook')
            or type(j.get('shelved')) is not bool or not NOTE_ID.fullmatch(row['id'])
            or row.get('proposed_by') != 'assistant' or row.get('kind') != 'episode'
            or any(k in row for k in ('confirmed_by','confirmed_on','auto_state','pinned','facts'))
            or row['tags'] != [j['topic']]):
        raise ValueError('手记归属或分类无效')
    if 'cycle' in j:
        import cycle
        if j['type']!='moment' or j['origin']!='assistant':
            raise ValueError('多轮整理仅适用于助手观察')
        cycle.validate(j['cycle'])
    check_links(j['type'], row['links'])
    for value, limit in ((j['why'],120),(j['topic'],24),(row['title'],40),(row['text'],180)):
        if not isinstance(value, str) or not 2 <= len(value) <= limit or not value.isprintable():
            raise ValueError('无效的手记字段')


def source(r):
    return (r.get('journal',{}).get('type')=='moment' or
            (r.get('origin_kind')=='milestone' and r.get('kind')=='episode'
             and re.fullmatch('auto-[a-f0-9]{32}',r['id'])))


def active(records, *, cue=False):
    """Non-final observations cannot drive a response or support an impression."""
    import cycle
    allowed = ('long','archive') if cue else ('long',)
    records=[r for r in records if not cycle.meta(r) or cycle.state(cycle.meta(r)) in allowed]
    moments = {r['id'] for r in records if source(r) and not r.get('journal',{}).get('shelved')
               and (not cycle.meta(r) or cycle.state(cycle.meta(r))=='long')}
    return [r for r in records if 'journal' not in r or
            (not r['journal']['shelved'] and moments.issuperset(r['links']))]


def related(records, row):
    """Suggest a review only for a repeated topic not already covered by an interpretation."""
    if row.get('journal',{}).get('type') != 'moment':
        return []
    topic = row['journal']['topic']
    candidates = [r for r in records if r.get('journal',{}).get('type')=='moment'
                  and r['journal']['topic']==topic]
    covered = {k for r in records if r.get('journal',{}).get('type')=='impression' for k in r['links']}
    if len(candidates) < 2 or all(r['id'] in covered for r in candidates):
        return []
    return [r['id'] for r in sorted(candidates, key=lambda x:x['created_at'], reverse=True)[:4]]


def note_key(kind,text):
    return 'note-'+hashlib.sha256((kind+'|'+norm(text)).encode()).hexdigest()[:32]


def write(data, item, at, *, automatic=False):
    if not isinstance(item, dict) or set(item)-{'type','topic','title','text','why','links','happened',
                                                'id','expected_version'}:
        raise ValueError('手记字段不正确')
    kind = item.get('type')
    if not isinstance(kind,str) or kind not in TYPES or (automatic and kind!='moment'):
        raise ValueError('手记类型不正确')
    topic, title, text, why = [summary(item.get(k),n) for k,n in
                               [('topic',24),('title',40),('text',180),('why',120)]]
    links = item.get('links', [])
    check_links(kind, links)
    rows = data['records']
    moments = {r['id']: r for r in active(rows) if source(r)}
    if any(key not in moments for key in links) or len({norm(moments[k]['text']) for k in links}) != len(links):
        raise ValueError('请核对引用的片刻，依据缺失或重复')
    happened = item.get('happened')
    if happened is not None and (kind!='moment' or not isinstance(happened,str)
            or not re.fullmatch(r'\d{4}-\d\d-\d\d',happened)
            or date.fromisoformat(happened)>at.astimezone().date()):
        raise ValueError('只在日期明确的片刻填写实际发生日期')
    stamp = at.isoformat(timespec="seconds")
    old = None
    if 'id' in item or 'expected_version' in item:
        old = next((r for r in rows if r['id']==item.get('id')), None)
        if (not old or old.get('journal',{}).get('type')!=kind or kind=='moment'
                or old['journal']['shelved'] or type(item.get('expected_version')) is not int
                or old['version']!=item['expected_version'] or old['journal']['topic']!=topic
                or not set(links).difference(old['links'])):
            raise ValueError('改观需要最新版本和新的片刻，已收起的手记不能自动改写')
    derived = note_key(kind,text)
    key = old['id'] if old else derived
    if key in data['tombstones'] or derived in data['tombstones']:
        return {'journal':'ignored'}
    if any(r is not old and (r['id']==key or norm(r['text'])==norm(text)) for r in rows):
        return {'journal':'duplicate'}
    if not old and kind!='moment' and any(
            r.get('journal',{}).get('type')==kind and r['journal']['topic']==topic
            and (kind=='impression' or set(r['links'])==set(links)) for r in rows):
        raise ValueError('已有相关看法，请核对旧手记再决定是否改观')
    row = old or dict(id=key,created_at=stamp,updated_at=stamp,version=0)
    if not old:
        promote(row,'episode',.46 if kind=='impression' else .56)
        rows.append(row)
    if happened:
        row['happened'] = happened
    row.update(title=title,text=text,tags=[topic],links=list(links),updated_at=stamp,last_recalled_at=stamp,
               proposed_by='assistant',version=row['version']+1,
               source='本人私聊 · 共同完成的明确陈述' if automatic else '本人私聊 · ChatGPT 选记',
               journal=dict(type=kind,why=why,topic=topic,shelved=False,
                            origin='hook' if automatic else 'assistant'))
    validate(row)
    return {'journal':'revised' if old else 'saved','id':key,'version':row['version']}


def milestone(data, obj, happened, at):
    """Only used for an unambiguous, single-line 'you and I finished X' statement."""
    item = dict(type='moment',topic=obj,title='一起完成了'+obj,text='我们共同做完了'+obj,
                why='一起把这件事做到了收尾，值得留个纪念')
    if happened:
        item['happened'] = happened
    try:
        status = write(data, item, at, automatic=True)['journal']
    except ValueError:
        return 'review_skipped'
    return 'journal' if status=='saved' else status

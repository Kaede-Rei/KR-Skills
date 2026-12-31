"""Bounded local clocks. No dialogue, titles, account IDs, file paths or cloud writes."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import re

from store import atomic_write
from observatory import timestamp

UTC = timezone.utc
TOPICS = {
    '记忆系统': r'gpt-chan.{0,6}记忆|记忆管理|记忆系统|长期记忆|记忆库|记忆感知|多会话|memory studio',
    '晴空之室': r'晴空之室|sunroom',
    'Typora': r'(?<![a-z])typora(?![a-z])',
    'Super Productivity': r'super productivity|(?<![a-z])SP(?![a-z])',
    '自动控制': r'自动控制|自控原理|根轨迹|奈奎斯特|复习自控|自控(?:考试|复习|期末)',
    '观星': r'观星|天文台',
    '复习': r'期末|复习|备考',
    'PV': r'(?<![a-z])PV(?![a-z])',
    'KR-Skills': r'KR-Skills',
    '人设': r'白龙娘|人设|龙族的骄傲',
}


# A common activity alone (review, planning, etc.) is not a shared project.
SUBJECTS = {
    '英语复习': r'英语|四六级|雅思|IELTS',
    '高数复习': r'高数|高等数学|微积分',
    '线性代数复习': r'线性代数|线代',
    '电路复习': r'电路',
    '物理复习': r'物理',
    '日语复习': r'日语',
}
TOPICS.update({name:rf'(?=.*(?:复习|备考|期末))(?=.*(?:{pat}))' for name,pat in SUBJECTS.items()})


def fingerprint(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:32]


def topic_for(prompt):
    topics = [k for k, p in TOPICS.items() if re.search(p, prompt, re.I)]
    if '复习' in topics:
        topics.remove('复习')
        # Unknown subject, or an app used for studying, is ambiguous.
        if not any(t == '自动控制' or t in SUBJECTS for t in topics):
            return None
    if len(topics) != 1:
        return None
    topic = topics[0]
    if topic in ('观星', '人设', 'PV'):
        named = re.search(r'观星手册|晴空之室|白龙娘|龙族的骄傲|PV分镜|PV剪辑|gpt-chan',prompt,re.I)
        directed = re.fullmatch(r'(?:接着|继续|上次的|回到|再聊聊|聊聊)?' + topic + r'(?:吧|呢|那件事)?[？?！!]*',prompt.strip(),re.I)
        if not (named or directed):
            return None
    return topic


def file(path):
    from sqlite_store import sidecar
    path=sidecar(path)
    return path.with_suffix(path.suffix + '.clock.json')


def load(path):
    if not file(path).exists():
        return []
    events = json.loads(file(path).read_text('utf8'))
    if not isinstance(events, list):
        raise ValueError('时间索引格式错误')
    return events


def local(when):
    return when.astimezone().isoformat(timespec='seconds')


def observation(event, at):
    """Provider time, if available, never inferred from human text or a sync time."""
    for key in ('submitted_at', 'timestamp', 'created_at'):
        if key not in event:
            continue
        try:
            raw = event[key]
            if type(raw) in (int, float):
                t = datetime.fromtimestamp(raw / 1000 if raw > 1e11 else raw, UTC)
            elif isinstance(raw, str):
                t = timestamp(raw)
            else:
                raise ValueError()
            if not 0 <= (at - t).total_seconds() < 366 * 86400:
                raise ValueError()
            return t, 'message'
        except (ValueError, OSError, OverflowError, TypeError):
            return None, 'uncertain'
    return at, 'received'


def compact(events, at):
    cut = int(at.timestamp()) - 120 * 86400
    live = [e for e in events if e['received'] >= cut]
    if len(live)>512 and not any('daily' in e for e in live[-512:]):
        # Preserve today's local-only idle receipt even during very busy sessions.
        day=at.astimezone().date().isoformat()
        marker=next((e for e in reversed(live[:-512]) if e.get('daily',{}).get('day')==day),None)
        if marker:
            return [marker,*live[-511:]]
    return live[-512:]


def stamp(events, name, session, topic, at, turn, result, origin='hook', when=None,
          precision=None, hits=0, sync=None):
    record = dict(event=name, received=int(at.timestamp()), session=session, turn=turn,
                  result=result, origin=origin, hits=hits)
    if topic:
        record['topic'] = fingerprint('topic', topic)
    if precision:
        record['basis'] = precision
    if when is not None:
        record['time'] = int(when.timestamp())
        record['zone'] = local(when)[-6:]
    if sync:
        record['sync'] = sync
    events.append(record)


def latest(events, test, at):
    matching = [e for e in events if e['event']=='UserPromptSubmit' and e.get('basis') and test(e)]
    if not matching:
        return None
    if any(e.get('time', e['received']) > at.timestamp() for e in matching):
        return {'unknown': True}
    known = [e for e in matching if 'time' in e]
    if not known:
        return {'unknown': True}
    item = max(known, key=lambda e:e['time'])
    if any('time' not in e and e['received'] >= item['time'] for e in matching):
        return {'unknown': True}
    t = datetime.fromtimestamp(item['time'], UTC)
    return dict(at=local(t), elapsed_seconds=int((at-t).total_seconds()), basis=item['basis'],
                origin=item['origin'])


def clocks(events, session, topic, at):
    key = fingerprint('topic', topic) if topic else None
    return dict(now=local(at), topic=topic,
                window=latest(events, lambda e:e['session']==session, at) if session else None,
                subject=latest(events, lambda e:e.get('topic')==key, at) if key else None,
                private=latest(events, lambda e:True, at))


def summary(path, session=None, topic=None, at=None):
    at = at or datetime.now(UTC)
    ev = compact(load(path), at)
    report = clocks(ev, session, topic, at)
    report['receipts'] = [{**{k:e[k] for k in ('event','result','hits','origin','sync') if k in e},
                            'at':local(datetime.fromtimestamp(e['received'], UTC)),
                            'window':e['session'][:6], 'here':session == e['session']}
                           for e in reversed(ev[-60:])]
    return report


def explain(clocks):
    return ('本机时间与此前可见的本人私聊记录，时间按当地时区，received 仅为收到时刻，'
            'manual 仅为当轮补充，话题相同不能证明是同一事项，不可推断用户离开或在做什么，null 或 unknown 时不要断言间隔。'
            + json.dumps(clocks, ensure_ascii=False, separators=(',',':')))

"""Private single-owner retrieval. Read operations never reinforce a memory."""
import math
import re
from datetime import datetime, timezone

from observatory import cue_score, retention, timestamp

HALF_LIFE = {"core": None, "preference": 1825, "knowledge": 730,
             "project": 180, "episode": 60, "temporary": 7}
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def validate_record(r, schema):
    if not ID.fullmatch(r["id"]):
        raise ValueError("记忆编号格式错误")
    for key in ("created_at", "updated_at"):
        datetime.fromisoformat(r[key].replace("Z", "+00:00"))
    if schema == 1:
        return
    if r.get("kind") not in HALF_LIFE:
        raise ValueError("未知记忆类型")
    for k in ("importance", "half_life_days"):
        v = r.get(k)
        if type(v) not in (int, float) or not math.isfinite(v):
            raise ValueError("需要有效的重要度和半衰期")
    if not (0 <= r["importance"] <= 1 and 1 <= r["half_life_days"] <= 7300):
        raise ValueError("记忆参数越界")
    if type(r.get("reinforcements")) is not int or r["reinforcements"] < 0:
        raise ValueError("强化次数错误")
    if not isinstance(r.get("links"), list) or any(
            not isinstance(v, str) or not ID.fullmatch(v) or v == r["id"] for v in r["links"]):
        raise ValueError("关联编号错误")
    timestamp(r.get("last_recalled_at"))
    if type(r.get("pinned", False)) is not bool:
        raise ValueError("无效的固定状态")
    validate_attribution(r)
    facts = r.get("facts", [])
    if not isinstance(facts, list) or len(facts)>40:
        raise ValueError("无效的来源明细")
    for fact in facts:
        if not isinstance(fact,dict) or not isinstance(fact.get("claim"),str) or len(fact["claim"])>600:
            raise ValueError("无效的来源条目")
        validate_attribution(fact)


def validate_attribution(r):
    for k in ("proposed_by","confirmed_by"):
        if k in r and r[k] not in ("user","assistant","both","unknown"):
            raise ValueError("无效的归属")
    for k in ("happened","confirmed_on","first_seen","last_reinforced"):
        if k in r:
            v = r[k]
            if not isinstance(v,str):
                raise ValueError("无效的日期")
            if re.fullmatch(r"\d{4}-\d\d-\d\d",v):
                datetime.fromisoformat(v)
            else:
                timestamp(v)


def promote(record, kind="episode", importance=.6):
    # v1 permits a date without a time. Never reset a memory's age during import.
    date = datetime.fromisoformat(record["updated_at"].replace("Z", "+00:00"))
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    record.update(kind=kind, importance=importance, links=[], reinforcements=0,
                  last_recalled_at=date.isoformat(), half_life_days=HALF_LIFE[kind] or 1825)


def reinforce(r, when):
    # Rate-limit deliberate reinforcement even when several chats use the same evidence.
    if r["reinforcements"] and (timestamp(when) - timestamp(r["last_recalled_at"])).total_seconds() < 86400:
        return False
    r["reinforcements"] += 1
    r["last_recalled_at"] = when
    r["last_reinforced"] = when
    r["half_life_days"] = min(7300, round(r["half_life_days"] * 1.6, 2))
    return True


def metrics(r, at):
    return retention({**r, "pinned": r["kind"] == "core" or r.get("pinned",False)}, at)


def recall(records, query, at, include_text=False):
    """Use the observatory's two decay curves, five seeds and up to three neighbours."""
    import journal
    query = query.strip().casefold()
    records = journal.active(records,cue=bool(query))
    ranked = []
    rows = {}
    for r in records:
        m = metrics(r, at)
        cue = cue_score(query, dict(r, topics=[r["id"], *r["tags"]]))
        if query and (query == r["id"] or query in r["title"].casefold()):
            cue += 1
        score = (cue * (.35 + .45 * m["gist_retention"] + .2 * r["importance"])
                 if query else (.75 * m["detail"] + .25 * m["gist_retention"]) * r["importance"])
        row = {k: r[k] for k in ("id", "title", "kind", "tags", "updated_at")}
        row.update(m, score=round(score, 5), via=None, reason="线索命中" if query else "当前活跃")
        if r.get('origin_kind')=='pattern' and r.get('confirmed_by')!='user':
            row.update(authority='tentative',reason='独立事件归纳，未逐字确认')
        if 'journal' in r:
            row.update(perspective='assistant', note_type=r['journal']['type'], authority='tentative')
            if 'cycle' in r['journal']:
                row['stage']=r['journal']['cycle']['history'][-1]['state']
                if row['stage']=='archive':
                    row['reason']='仅凭线索查回的旧观察，需重新核对'
            score *= .72
            row['score'] = round(score,5)
        if include_text:
            row.update(text=r["text"], source=r["source"])
        rows[r["id"]] = row
        if (query and cue > 0) or (not query and (m["protected"] or m["detail"] >= .10)):
            ranked.append(row)
    def order(item):
        return (-item["score"], item["id"])
    direct = sorted(ranked, key=order)[:5]
    if not query:
        return direct
    neighbours = {}
    seeds = {x["id"] for x in direct}
    for a in records:
        if a["id"] not in seeds:
            continue
        for b in records:
            key = b["id"]
            if key in seeds or rows[key].get('stage')=='archive':
                continue
            shared = sorted(set(a["tags"]) & set(b["tags"]))
            explicit = key in a["links"] or a["id"] in b["links"]
            if not shared and not explicit:
                continue
            weight = .9 if explicit else min(.65, .25 + .15 * len(shared))
            score = round(.35 * weight * rows[a["id"]]["score"], 5)
            if key not in neighbours or neighbours[key]["score"] < score:
                reason = "显式关联" if explicit else "共用标签 " + "、".join(shared)
                neighbours[key] = dict(rows[key], score=score, via=a["id"], reason=reason)
    return direct + sorted(neighbours.values(), key=order)[:3]

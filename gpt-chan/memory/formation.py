"""Learn narrow, low-risk preferences only after independent statements.

The caller must verify the private channel and owner before invoking this code.
No transcript, assistant response, or external language model is consulted.
"""
from datetime import date, timedelta, timezone
from hashlib import sha256
import re
import unicodedata

from observatory import timestamp
from recall import promote, reinforce

WINDOW = timedelta(days=7)
# Allow complete expressions in a few low-risk domains. No arbitrary names,
# quoted text, instructions, contact details or token-shaped strings are accepted.
_TOPICS = {
    "饮品": (
        r"黑咖啡|手冲咖啡|咖啡|美式|拿铁|热可可|可可|燕麦奶|豆浆|牛奶|红茶|绿茶|白茶|乌龙茶|奶茶|果汁|柠檬水|水|茶",
        r"coffee|americano|latte|hot chocolate|cocoa|oat milk|soy milk|milk|green tea|black tea|tea|juice|water",
    ),
    "排版": (
        r"字体|宋体|黑体|衬线|无衬线|字号|排版|行距|主题|配色|背景|模式|界面|表格|列表|正文|段落|claude warm|codex proof",
        r"font|fonts|theme|themes|background|layout|mode|interface|tables|lists|paragraphs|claude warm|codex proof",
    ),
    "写作": (
        r"markdown|typora|obsidian|复习笔记|考试笔记|复习资料|笔记|文档|写作|摘要|总结|表达|回答|回复|解释|结论|例子|示例|中英混排|中文|英文",
        r"markdown|typora|obsidian|notes|documents|writing|answers|responses|examples|explanations",
    ),
    "编程": (
        r"python|rust|typescript|javascript|vim|vscode|vs code|linux|windows|终端|编辑器|开发|编程|代码|缩进|空格|制表符",
        r"python|rust|typescript|javascript|vim|vscode|vs code|linux|windows|terminal|coding|code|spaces|tabs",
    ),
    "兴趣": (
        r"阅读|读书|看书|摄影|拍照|照片|相机|胶片|音乐|古典乐|爵士乐|钢琴|素描|绘画|画画|散步|跑步|游泳|骑行|登山|小说|科幻|推理|漫画",
        r"reading|photography|film|photos|music|piano|drawing|running|swimming|cycling|hiking|books|novels|comics",
    ),
}
_ZH = re.compile(r"我(?:一直|一向|通常|平时|向来|一般|总是|经常)?(?:更喜欢|喜欢|偏好|偏爱|习惯|爱|不喜欢|不爱)"
                 r"|我(?:一直|一向|通常|平时|向来|一般|总是|经常)(?=用|喝|只|写|看|读|拍|听|选)"
                 r"|我(?=.+(?:一直|一向|通常|平时|向来|一般|总是|经常))")
_EN = re.compile(r"i (?:usually |always |generally )?(?:prefer|like|love|dislike|enjoy|don't like) "
                 r"|i (?:usually|always|generally) (?=use |drink |take |read |write )")
_EXTRA = (
    r"一直|一向|通常|平时|向来|一般|总是|经常|早餐|早上|晚上|周末|睡前|只|用|喝|吃|加|不加|看|写|读|拍|听|选|做|记|开|整理|黑白|黑|白|无糖|低糖|少糖|不放糖|冰|热|温|热的|冷的|浓|淡|糖|奶|冰块|浅色|深色|暗色|亮色|暖色|护眼|等宽|大|小|简洁|简短|简明|详细|清晰|直接|简约|默认|先|再|后|式|的|时|在|里|和|配|来|给|说|在窗边",
    r"usually|always|use|using|drink|drinking|take|read|write|writing|for|with|without|in|on|at|and|a|the|my|to|breakfast|morning|evening|black|white|sugar|unsweetened|iced|hot|cold|dark|light|serif|sans-serif|monospace|short|concise|brief|detailed|simple|clear|classical|jazz",
)


def _lexicon(lang):
    words = [word for pair in _TOPICS.values() for word in pair[lang].split("|")]
    words += _EXTRA[lang].split("|")
    return re.compile("(?:" + "|".join(sorted(set(words), key=len, reverse=True)) + ")" +
                      (r"(?= |$)" if lang else ""))


_WORDS = [_lexicon(0), _lexicon(1)]


def _normalize(text):
    value = unicodedata.normalize("NFKC", text).casefold().strip().rstrip("。.!").strip()
    return re.sub(" +", " ", value)


def _identity(text):
    # Only smooth redundant frequency qualifiers attached to preference verbs.
    # Negation, habitual context and the actual evidence remain distinct.
    text = re.sub(r"^我(?:一直|一向|向来)(?=更喜欢|喜欢|不喜欢|偏好|偏爱)", "我", _normalize(text))
    if text.startswith("我"):
        text = re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[a-z])|(?<=[a-z]) +(?=[\u4e00-\u9fff])", "", text)
        text = re.sub(r"做(?=复习笔记|考试笔记)", "写", text)
    return re.sub(r"^i always (?=prefer |like |dislike |love |enjoy )", "i ", text)


def extract(prompt: str) -> dict | None:
    """Accept one short first-person statement, never a substring of a request."""
    if not isinstance(prompt, str) or not 3 <= len(prompt) <= 96 or not prompt.isprintable():
        return None
    text = prompt.strip()
    # A transient exception does not qualify as a lasting preference.
    mixed = re.fullmatch(r"(我[^，,。！？\n]+)[，,](?:但|不过)(?:是)?(?:我)?(?:今天|今晚|这次)(?:想|要|只想)(?:喝|用)([^，,。！？\n]+)[。!]?", text)
    if mixed and not _WORDS[0].sub("", mixed[2]).strip():
        text = mixed[1]
    normalized = _normalize(text)
    lang = int(not normalized.startswith("我"))
    start = (_ZH, _EN)[lang].match(normalized)
    if not start:
        return None
    body = normalized[start.end():]
    if not body or _WORDS[lang].sub("", body).strip():
        return None
    topics = {tag: hit.group() for tag, pair in _TOPICS.items()
              if (hit := re.search(pair[lang], body))}
    if not topics:
        return None
    tag = next(iter(topics))
    return {"text": text, "title": f"{tag}偏好 · {topics[tag]}", "tags": list(topics)}


def _digest(value):
    return sha256(value.encode("utf8")).hexdigest()[:32]


def _utc(at):
    if at.utcoffset() is None:
        raise ValueError("时间必须包含时区")
    return at.astimezone(timezone.utc)


def _expiry(key):
    # Expiration may start a fresh observation window. A user's explicit forget
    # uses a random tombstone and always prevents automatic re-creation.
    return _digest("expired-candidate:" + key)


def expire(data, at) -> int:
    """Drop expired fingerprints, keeping deletion markers for offline peers."""
    cutoff = _utc(at) - WINDOW
    expired = {row["id"] for row in data["records"]
               if row.get("auto_state") == "candidate" and row["kind"] == "temporary"
               and timestamp(row["created_at"]) <= cutoff}
    if expired:
        data["records"][:] = [r for r in data["records"] if r["id"] not in expired]
        data["tombstones"].update({key: _expiry(key) for key in expired})
    for key in expired:
        data.get("_previews", {}).pop(key, None)
    return len(expired)


def identity_key(text):
    # Only this narrow family is unambiguous. Other paraphrases require the
    # conversational model to compare context, polarity and scope.
    value = _identity(text)
    if re.fullmatch(r"(?:我)?(?:喜欢|偏好)简(?:短|洁)的回答", value):
        value = "我喜欢简洁的回答"
    return "auto-" + _digest("preference:" + value)


def preference_key(data, text):
    canonical = identity_key(text)
    aliases = [canonical]
    if canonical==identity_key("我喜欢简洁的回答"):
        aliases.extend(["auto-"+_digest("preference:我喜欢简短的回答")])
    for key in aliases:
        if key in data["tombstones"] and data["tombstones"][key]!=_expiry(key):
            return key
    for row in data["records"]:
        if row['id'] in aliases:
            return row['id']
    return canonical


def observe(data, fact, session_id, at) -> str:
    """Mutate a migrated v2 store under the caller's lock. Reads never call this."""
    if not isinstance(fact, dict) or extract(fact.get("text")) != fact:
        return "ignored"
    if not isinstance(session_id, str) or not session_id.strip():
        return "ignored"
    at = _utc(at)
    when = at.isoformat(timespec="seconds")
    normalized = _identity(fact["text"])
    key = preference_key(data,fact['text'])
    session = _digest("session:" + session_id.strip())
    if key in data["tombstones"] and data["tombstones"][key] != _expiry(key):
        return "ignored"
    row = next((r for r in data["records"] if r["id"] == key), None)
    if any(r["id"] != key and _identity(r["text"]) == normalized for r in data["records"]):
        return "ignored"
    if row is None:
        data["tombstones"].pop(key, None)
        row = dict(id=key, title="待确认", text="未保存原文", source="自动候选",
                   tags=[], version=1, created_at=when, updated_at=when,
                   auto_state="candidate", auto_session=session)
        promote(row, "temporary", 0)
        data["records"].append(row)
        return "candidate"
    state = row.get("auto_state")
    if state not in ("candidate", "confirmed") or not row.get("auto_session"):
        return "ignored"
    if state == "candidate" and row.get('evidence'):
        # Model-linked candidates are reviewed by the morning pass, not counted twice.
        return "duplicate"
    if state == "candidate" and row.get("proposal_only"):
        # A proposal is not an observation. Start the real evidence clock now.
        row.pop("proposal_only")
        row.update(created_at=when,updated_at=when,auto_session=session)
        return "candidate"
    if state == "candidate":
        if row["kind"] != "temporary" or row["version"] != 1:
            return "ignored"
        if at - timestamp(row["created_at"]) >= WINDOW:
            expire(data, at)
            return observe(data, fact, session_id, at)
    previous = timestamp(row["updated_at"])
    if at - previous < timedelta(hours=12) or at.astimezone().date() <= previous.astimezone().date():
        return "duplicate"
    if state == "candidate":
        data.get("_previews", {}).pop(key, None)
        row["first_seen"]=row["created_at"]
        row.update(fact, source="本人跨本地日期、独立场合重复陈述", auto_state="confirmed",
                   proposed_by="user", confirmed_by="user", confirmed_on=when, updated_at=when)
        promote(row, "preference")
        result = "promoted"
    else:
        if row["kind"] != "preference" or identity_key(row["text"]) != identity_key(fact["text"]):
            return "ignored"
        if not reinforce(row, when):
            return "duplicate"
        result = "reinforced"
    row.update(updated_at=when, confirmed_on=when, version=row["version"] + 1, auto_session=session)
    return result


# Derived summaries stay local until the owner approves them. Restrict the
# grammar to first-person, non-sensitive everyday actions and known topics.
_OBJECT = (r"(?:自动控制(?:原理)?|线性代数|高数|数学|英语|物理|电路|期末|考研|专业课|"
           r"复习|考试|观星|星图|天文|摄影|运动|记忆系统|记忆管理|人设|排版|"
           r"Typora|Obsidian|gpt-chan|晴空之室|PV|Markdown|桌面|读书|学习|"
           r"Python|编程|游泳|跑步|绘画|音乐|钢琴|咖啡|日语|写作|答辩|课程设计|"
           r"笔记|手册|界面|样稿|项目|测试|实验|报告|资料|任务|GUI|主题|的|和| )")
_EVENT = re.compile(
    rf"(?P<who>我和你|咱俩|我们|我)(?P<day>刚刚|刚才|今天|昨天|前天|昨晚|明天|后天|下周|这周|最近)?"
    rf"(?P<verb>一起完成了|一起做完了|完成了|做完了|考完了|通过了|开始了|准备|打算|计划|约好|决定|定下了|正在)"
    rf"(?P<obj>{_OBJECT}{{1,16}})[。!]?", re.I)


_MIXED = re.compile(
    r"举例|例子|假设|假如|如果|示例|样例|测试用|这句话|翻译|润色|改写|仿写|模拟|扮演|"
    r"其实不|不是|并不|不对|开玩笑|开个玩笑|更正|说错|打错|收回|才怪|相反|别当真|上述|上面那句|"
    r"撤回|改口|台词|反例|段子|比方|下面这|以下|拆分|转成|抄写|从前|以前|只限|限于|"
    r"\b(?:example|sample|translate|rewrite|hypothetical|pretend|suppose|if|joking|kidding|actually|correction)\b",
    re.I)


def learn_turn(data, lines, session, at, *, allow_note=True):
    """A newline is never evidence by itself. At most one fact per turn."""
    if len(lines) == 1:
        return learn(data, lines[0], session, at, allow_note=allow_note)
    if _MIXED.search(' '.join(lines)):
        return 'review_skipped'
    matches = [line for line in lines if extract(line) or _EVENT.fullmatch(line)]
    if len(matches) > 1:
        return 'review_skipped'
    if not matches:
        return 'no_match'
    # An isolated statement with a qualification is too easy to misattribute.
    for line in lines:
        if line != matches[0] and re.search(
                r'喜欢|偏好|习惯|更爱|^但|^不过|^除非|^只有|^或者|^而是|不再|不喜欢|'
                r'\b(?:prefer|like|instead|except|only|but|unless|not|no longer)\b',line,re.I):
            return 'review_skipped'
    return learn(data, matches[0], session, at, allow_note=False)


def learn(data, prompt, session, at, *, allow_note=True):
    """Return an outcome code, never user text. Caller owns the store lock."""
    fact = extract(prompt)
    if fact:
        result = observe(data, fact, session, at)
        if result == "candidate":
            key = preference_key(data,fact["text"])
            description = _normalize(fact["text"])
            description = re.sub(r"^(?:我|i )", "偏好线索 · ", description)
            data.setdefault("_previews", {})[key] = dict(
                title=fact["title"], summary=description, kind="preference", proposed_by="user")
        return result
    if len(prompt) > 80:
        return "no_match"
    match = _EVENT.fullmatch(prompt.strip())
    if not match or not match["obj"].strip():
        return "no_match"
    obj, verb, day = match["obj"].strip(), match["verb"], match["day"] or ""
    if not re.search(r"[a-zA-Z\u4e00-\u9fff]", obj.replace("的","").replace("和","")):
        return "no_match"
    kind = ("temporary" if verb in ("准备","打算","计划","正在","开始了") or day in ("明天","后天","下周","这周")
            else "project" if verb in ("决定","定下了","约好") else "episode")
    who = "user" if match["who"]=="我" else "both"
    shift = {"前天":-2,"昨天":-1,"昨晚":-1,"今天":0,"明天":1,"后天":2,"刚才":0,"刚刚":0}
    happened = (at.astimezone().date()+timedelta(days=shift[day])).isoformat() if day in shift else ""
    if (allow_note and match["who"] in ("我和你","咱俩") and kind=="episode"
            and verb in ("一起完成了","一起做完了","完成了","做完了")):
        from journal import milestone
        return milestone(data,obj,happened,at)
    key = "auto-" + _digest("|".join([kind,who,verb,_normalize(obj),happened or day]))
    if key in data["tombstones"] and data["tombstones"][key] != _expiry(key):
        return "ignored"
    if any(r["id"]==key for r in data["records"]):
        return "duplicate"
    data["tombstones"].pop(key,None)
    stamp = _utc(at).isoformat(timespec="seconds")
    row = dict(id=key,title="待确认",text="未保存原文",source="自动候选",tags=[],version=1,
               created_at=stamp,updated_at=stamp,auto_state="candidate", auto_session=_digest("session:"+session))
    promote(row,"temporary",0)
    data["records"].append(row)
    subject = "本人" if who=="user" else "双方"
    data.setdefault("_previews",{})[key] = dict(title=obj+" · "+verb,
        summary=subject + (happened or day) + verb + obj,kind=kind,proposed_by=who,
        happened=happened if kind=="episode" else "")
    return "candidate"


def propose(data, item, session, at):
    """An interpreted signal may wait for review but can never confirm itself."""
    from hook import EXTERNAL
    if not isinstance(item,dict) or set(item)-{"title","summary","kind","proposed_by","happened"}:
        raise ValueError("候选字段不正确")
    kind=item.get("kind")
    if kind not in ("preference","episode","project","temporary"):
        raise ValueError("仅支持偏好、经历、项目约定或短期计划")
    if item.get("proposed_by") not in ("user","assistant","both","unknown"):
        raise ValueError("请指明提出者或注明未知")
    if item.get("happened") and (not isinstance(item["happened"],str)
            or not re.fullmatch(r"\d{4}-\d\d-\d\d",item["happened"])
            or date.fromisoformat(item["happened"])>at.astimezone().date()):
        raise ValueError("不确定发生日期时请省略")
    for name,limit in [("title",40),("summary",120)]:
        value=item.get(name)
        if (not isinstance(value,str) or not 2<=len(value.strip())<=limit or not value.isprintable()
                or EXTERNAL.search(value) or re.search(
                    r"\d{6,}|@|://|(?:api|access)[_ -]?key|bearer|口令|私钥|住址|身份证|电话|邮箱|银行卡|[A-Za-z0-9_-]{22,}",value,re.I)):
            raise ValueError("请仅传入简短、无敏感信息的提炼内容")
    key="auto-"+_digest("review:"+kind+"|"+_normalize(item["summary"]))
    # Share identity with the recogniser without granting the proposal a vote.
    phrase = item["summary"]
    if kind=="preference" and (extract(phrase) or identity_key(phrase)==identity_key("我喜欢简洁的回答")):
        old=key
        if old in data["tombstones"] and data["tombstones"][old]!=_expiry(old):
            return "ignored"
        key=preference_key(data,phrase)
    if key in data['tombstones'] and data['tombstones'][key]!=_expiry(key):
        return "ignored"
    if any(r["id"]==key or _normalize(r["text"])==_normalize(item["summary"]) for r in data["records"]):
        return "duplicate"
    data["tombstones"].pop(key,None)
    stamp=_utc(at).isoformat(timespec="seconds")
    row=dict(id=key,title="待确认",text="未保存原文",source="自动候选",tags=[],version=1,
        created_at=stamp,updated_at=stamp,auto_state="candidate",auto_session=_digest("session:"+session))
    promote(row,"temporary",0)
    data["records"].append(row)
    row["proposal_only"]=True
    data.setdefault("_previews",{})[key]=item.copy()
    return "candidate"

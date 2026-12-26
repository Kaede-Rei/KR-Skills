"""Learn narrow, low-risk preferences only after independent statements.

The caller must verify the private channel and owner before invoking this code.
No transcript, assistant response, or external language model is consulted.
"""
from datetime import timedelta, timezone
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
        r"markdown|typora|obsidian|笔记|文档|写作|摘要|总结|表达|回答|回复|解释|结论|例子|示例|中英混排|中文|英文",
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
    r"一直|一向|通常|平时|向来|一般|总是|经常|早餐|早上|晚上|周末|睡前|只|用|喝|吃|加|不加|看|写|读|拍|听|选|做|记|开|黑白|黑|白|无糖|低糖|少糖|不放糖|冰|热|温|热的|冷的|浓|淡|糖|奶|冰块|浅色|深色|暗色|亮色|暖色|护眼|等宽|大|小|简洁|简短|简明|详细|清晰|直接|简约|默认|先|再|后|式|的|时|在|里|和|配|来|给|说|在窗边",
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
    return re.sub(r"^i always (?=prefer |like |dislike |love |enjoy )", "i ", text)


def extract(prompt: str) -> dict | None:
    """Accept one short first-person statement, never a substring of a request."""
    if not isinstance(prompt, str) or not 3 <= len(prompt) <= 96 or not prompt.isprintable():
        return None
    text = prompt.strip()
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
               and row["version"] == 1 and timestamp(row["created_at"]) <= cutoff}
    if expired:
        data["records"][:] = [r for r in data["records"] if r["id"] not in expired]
        data["tombstones"].update({key: _expiry(key) for key in expired})
    return len(expired)


def observe(data, fact, session_id, at) -> str:
    """Mutate a migrated v2 store under the caller's lock. Reads never call this."""
    if not isinstance(fact, dict) or extract(fact.get("text")) != fact:
        return "ignored"
    if not isinstance(session_id, str) or not session_id.strip():
        return "ignored"
    at = _utc(at)
    when = at.isoformat(timespec="seconds")
    normalized = _identity(fact["text"])
    key = "auto-" + _digest("preference:" + normalized)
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
    if state == "candidate":
        if row["kind"] != "temporary" or row["version"] != 1:
            return "ignored"
        if at - timestamp(row["created_at"]) >= WINDOW:
            expire(data, at)
            return observe(data, fact, session_id, at)
    if row["auto_session"] == session or at.date() <= timestamp(row["updated_at"]).date():
        return "duplicate"
    if state == "candidate":
        row.update(fact, source="本人跨日、跨会话重复陈述", auto_state="confirmed", updated_at=when)
        promote(row, "preference")
        result = "promoted"
    else:
        if row["kind"] != "preference" or _identity(row["text"]) != normalized:
            return "ignored"
        if not reinforce(row, when):
            return "duplicate"
        result = "reinforced"
    row.update(updated_at=when, version=row["version"] + 1, auto_session=session)
    return result

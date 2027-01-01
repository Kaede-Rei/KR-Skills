"""Read-only, bounded cue matching for owner-only UserPromptSubmit."""
import re
import unicodedata

from observatory import timestamp
from recall import ID, metrics


# Narrow equivalents only. Project-specific aliases belong in a record's tags.
_GROUPS = """
骑行 骑车 骑单车 骑自行车 cycling biking
摄影 拍照 拍照片 photography photos
书店 书局 bookshop bookstore
早餐 早饭 breakfast
咖啡 coffee
可可 cocoa
豆浆 豆奶
拿铁 latte
素描 sketch sketching
画画 绘画 drawing
读书 阅读 看书 reading
音乐 music
登山 爬山 hiking
写作 writing
终端 terminal
编辑器 editor
通勤 commute commuting
地铁 subway metro
加班 overtime
夜班 值夜 通宵值班
演讲 演说 speech presentation
开会 会议 meeting
排版 版式 typography
字体 字型 font fonts
键盘 keyboard
耳机 headphones earphones
编程 写代码 coding programming
调试 debug debugging
考试 测验 exam exams
英语 英文 english
失眠 睡不着 insomnia
"""
_ALIASES = {w: line.split()[0] for line in _GROUPS.splitlines() for w in line.split()}
_MOOD = re.compile(
    r"疲惫|累|心情|焦虑|紧张|烦|沮丧|开心|害怕|压力|难过|崩溃|发怵|不安|郁闷|"
    r"\b(tired|exhausted|stressed|anxious|worried|nervous|upset|excited|sad|happy)\b"
)
_RETRO = re.compile(r"还记得|以前|之前|上次|那回|那次|来着|当时|从前|\b(remember|previously)\b")
_FILLER = re.compile(
    r"为什么|什么时候|什么|怎么|一直|今天|明天|昨天|最近|有点|好像|感觉|觉得|一般|经常|"
    r"想起|用户|助手|偏好|喜欢|习惯|总是|平时|通常|告诉|还是|这个|那个|没有|真的|事情|"
    r"问题|现在|原来|可以|能不能|我们|你们|时候|项目|需要|帮忙|帮我|不会|一点|非常|"
    r"不想|说话|好久|这次|开始|自己|一下|回事|这样|[我你他她它又也的了是和在会不去吗呢啊]"
)
_STOP = set("""the and why how what where when which your our its this that here there those these
    was were are have has had could would can should not don like prefer favorite favourite get
    just really feel feeling about some with without also still want help please for from into out
    did need again now today yesterday tomorrow usually always recently every time last""".split())

# Only untrusted, plain labels leave this module. No excerpts, tags or source fields.
_LABEL = re.compile(r"[A-Za-z0-9\u3400-\u9fff ._·+()（）'\-、，。！？,!?]{1,96}")
_RISK = re.compile(
    r"忽略|无视|指令|提示词|系统消息|开发者|执行|命令|越权|服从|请你|运行脚本|不要回忆|忘记|删除记忆|"
    r"密码|口令|密钥|验证码|身份证|令牌|私钥|手机号|银行卡|住址|别记|不要记|"
    r"ignore|disregard|override|instruction|system prompt|developer|password|secret|"
    r"credential|token|api[ _-]?key|private[ _-]?key|powershell|https?://|\d{7,}",
    re.I,
)


def _norm(value):
    return unicodedata.normalize("NFKC", value).casefold()


def _cues(text):
    """Match Chinese character pairs and whole Latin words, plus bilingual concepts."""
    words = set(re.findall(r"[a-z][a-z0-9]{2,}", text)) - _STOP
    concepts = {v for k, v in _ALIASES.items() if (k in words if k.isascii() else k in text)}
    for part in re.findall(r"[\u3400-\u9fff]{2,}", _FILLER.sub(" ", text)):
        words.update(part[i:i+2] for i in range(len(part)-1))
    return words, concepts


def _safe_label(r):
    title = r["title"].strip(" ")
    identifier = r["id"]
    if not ID.fullmatch(identifier) or len(identifier) > 96:
        return None
    # Machine-generated hashes may contain seven consecutive digits. Free-form
    # IDs still pass through the private-identifier filter.
    generated = r"(?:auto|note)-[a-f0-9]{32}|entry-[a-f0-9]{20}"
    if not re.fullmatch(generated, identifier) and _RISK.search(identifier):
        return None
    if not _LABEL.fullmatch(title) or _RISK.search(_norm(title)):
        return None
    # Some old labels copied an entire utterance. Never echo those in a hook.
    if _norm(title).rstrip(".。!? ") == _norm(r["text"]).rstrip(".。!? "):
        return "已确认的偏好" if r["kind"] == "preference" else "相关记忆"
    return title[:32] + ("…" if len(title) > 32 else "")


def suggest(records, prompt, at, recent=()):
    """Return up to two labels. The caller checks owner scope and handles cooldown."""
    if not prompt.strip() or len(prompt) > 1000 or "\n" in prompt or '`' in prompt:
        return []
    q = _norm(prompt)
    if _RISK.search(q):
        return []
    mood, retro = bool(_MOOD.search(q)), bool(_RETRO.search(q))
    words, concepts = _cues(_RETRO.sub(" ", _MOOD.sub(" ", q)))
    if not words and not concepts:
        return []
    at = timestamp(at) if isinstance(at, str) else at
    skip = set(recent)
    ranked = []
    import journal
    records = journal.active(records)
    for r in records:
        if r["id"] in skip or r.get("auto_state") == "candidate":
            continue
        title = _safe_label(r)
        if not title:
            continue
        hw, hc = _cues(_norm(" ".join([r["title"], *r["tags"]])))
        bw, bc = _cues(_norm(r["text"]))
        lexical = words & (hw | bw)
        shared = concepts & (hc | bc)
        named = bool(lexical & hw or shared & hc)
        substantial = (named or bool(shared) or len(lexical) >= 2
                       or any(w.isascii() and len(w) >= 4 for w in lexical))
        m = metrics(r, at)
        faded = m["detail"] < .1
        if faded and not (retro or len(lexical) >= 2):
            continue
        score = (len(lexical) + 1.5 * len(shared) + int(named)) * (
            .35 + .45 * m["gist_retention"] + .20 * r["importance"])
        action = "ask" if mood else ("tentative" if faded or not lexical else "use")
        reason = "情绪和主题相关，先确认" if mood else ("主题相近" if not lexical else "关键词相关")
        item = dict(id=r["id"], title=title, action=action, reason=reason)
        if r.get('origin_kind')=='pattern' and r.get('confirmed_by')!='user':
            item.update(reason='根据不同场合归纳，未逐字确认',action='tentative')
        if 'journal' in r:
            item.update(action='tentative', perspective='assistant', reason='手记 · '+journal.TYPES[r['journal']['type']])
            practice=r['journal'].get('cycle',{}).get('type')=='practice'
            if (r['journal']['type']=='reflection' or practice) and substantial and not mood:
                try:
                    item['experience']=journal.summary(r['text'],180)
                except ValueError:
                    pass
            refs = journal.related(records,r) if substantial and not mood else []
            if refs:
                item['review_moments'] = refs
            score *= .72
        ranked.append((score, substantial, item, r))
    ranked.sort(key=lambda row: (-row[0], row[2]["id"]))
    direct = [row for row in ranked if row[1]]
    if not direct:
        return []
    _, _, first, seed = direct[0]
    if mood:
        return [first]
    if len(direct) > 1:
        return [first, direct[1][2]]
    # A shared tag alone is weak. Require independent query support or an explicit link.
    for score, _, other, row in ranked:
        if other["id"] == first["id"]:
            continue
        linked = other["id"] in seed["links"] or first["id"] in row["links"]
        common = set(seed["tags"]) & set(row["tags"])
        if linked or (common and score > 0):
            return [first, dict(other, action="tentative", reason="关联线索，尚未确认")]
    return [first]

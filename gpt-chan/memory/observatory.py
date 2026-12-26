"""Adapted from whyever77/dafeiyu-astrbot, deploy/memory_observatory/model.py.
Pinned 64274354c4331591620a925b3df498725df4564f. See LICENSE-dafeiyu.txt.
Only the stateless time, decay and cue helpers are retained.
"""
import re
from datetime import datetime, timezone

UTC = timezone.utc


class InvalidSnapshot(ValueError):
    pass


def timestamp(value):
    if not isinstance(value, str):
        raise InvalidSnapshot("时间必须是带时区的 ISO 8601 字符串")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidSnapshot("时间格式无效") from exc
    if parsed.tzinfo is None:
        raise InvalidSnapshot("时间必须包含时区")
    return parsed.astimezone(UTC)


def retention(memory, at, rehearsed=False, pinned=False):
    age = max(0, (at - timestamp(memory["last_recalled_at"])).total_seconds() / 86400)
    # A stability sensitivity experiment, not a fabricated real recall event.
    stability = memory["half_life_days"] * (1.6 if rehearsed else 1)
    permanent = memory["pinned"] or pinned
    detail = 1.0 if permanent else 2 ** (-age / stability)
    gist = 1.0 if permanent else 2 ** (-age / (stability * 3))
    return {"detail": round(detail, 6), "gist_retention": round(gist, 6), "age_days": round(age, 1),
            "stability_days": round(stability, 1), "protected": permanent}


def cue_score(query, memory):
    text = (memory["title"] + " " + memory["text"] + " " + " ".join(memory["topics"])).casefold()
    words = re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", query.casefold())
    tokens = set()
    for word in words:
        if re.fullmatch(r"[\u3400-\u9fff]+", word) and len(word) > 2:
            tokens.update(word[i:i + 2] for i in range(len(word) - 1))
        else:
            tokens.add(word)
    return sum(t in text for t in tokens) / max(1, len(tokens))

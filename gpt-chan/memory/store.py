from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
import time

from recall import ID, validate_record
import sqlite_store as db


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_store(path):
    path=db.active(path)
    if path.is_file() and db.sql(path):
        return validate(db.read(path))
    if not path.exists():
        return {"schema_version": 1, "revision": 0, "records": []}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    validate(data)
    return data


def validate(data):
    if (not isinstance(data, dict) or data.get("schema_version") not in (1, 2)
            or not isinstance(data.get("records"), list)
            or type(data.get("revision")) is not int or data["revision"] < 0):
        raise ValueError("不支持的记忆文件格式；原文件未修改")
    if "dialogue" in data:
        import dialogue
        dialogue.valid(data)
    if "morning" in data:
        import morning
        morning.validate(data['morning'])
    if 'episodes' in data or '_episode_device' in data:
        import episodic
        if (data['schema_version']!=2 or not isinstance(data.get('episodes',{}),dict)
                or ('_episode_device' in data and (not isinstance(data['_episode_device'],str)
                    or not episodic.HEX.fullmatch(data['_episode_device'])))):
            raise ValueError('短期经历格式无效')
        for key,row in data.get('episodes',{}).items():
            episodic.validate(key,row)
    ids = []
    for record in data["records"]:
        if not isinstance(record, dict) or not all(
                isinstance(record.get(k), str) and record[k].strip()
                for k in ("id", "title", "text", "source", "created_at", "updated_at")):
            raise ValueError("记忆条目缺少必要字段；原文件未修改")
        if not isinstance(record.get("tags"), list) or not all(
                isinstance(tag, str) for tag in record["tags"]):
            raise ValueError("记忆标签格式错误；原文件未修改")
        if type(record.get("version")) is not int or record["version"] < 1:
            raise ValueError("记忆版本格式错误；原文件未修改")
        validate_record(record, data["schema_version"])
        if "evidence" in record:
            from signals import validate_marks
            validate_marks(record["evidence"])
        if "journal" in record:
            import journal
            journal.validate(record)
        if "auto_state" in record or "auto_session" in record:
            state = record.get("auto_state")
            if (data["schema_version"] != 2 or state not in ("candidate", "confirmed")
                    or not re.fullmatch(r"auto-[a-f0-9]{32}", record["id"])
                    or not isinstance(record.get("auto_session"), str)
                    or not re.fullmatch(r"[a-f0-9]{32}", record["auto_session"])):
                raise ValueError("自动记忆标记无效")
            if state == "candidate" and (record["kind"] != "temporary" or (record["version"] != 1 and not record.get("evidence"))
                    or record["title"] != "待确认" or record["text"] != "未保存原文"
                    or record["source"] != "自动候选" or record["links"] or record["tags"]):
                raise ValueError("候选记忆格式错误")
        ids.append(record["id"])
    if len(set(ids)) != len(ids):
        raise ValueError("存在重复记忆编号；原文件未修改")
    if data["schema_version"] == 1 and ("tombstones" in data or "_sync" in data):
        raise ValueError("旧版记忆格式存在不兼容字段")
    if data["schema_version"] == 2:
        gone = data.get("tombstones")
        if (not isinstance(gone, dict) or set(gone).intersection(ids)
                or any(not ID.fullmatch(k) or not isinstance(v, str)
                       or not re.fullmatch("[0-9a-f]{32}", v) for k, v in gone.items())):
            raise ValueError("删除标记损坏")
        if "_sync" in data:
            state = data["_sync"]
            if (not isinstance(state, dict) or not isinstance(state.get("base"), dict)
                    or not state.get("account") or not state.get("rev")):
                raise ValueError("本地同步状态损坏")
    return data


def migrate(data, kinds=None):
    from recall import promote
    if data["schema_version"] == 2:
        return False
    kinds = kinds or {}
    if set(kinds).difference(r["id"] for r in data["records"]):
        raise ValueError("分类表含未知编号")
    for r in data["records"]:
        kind = kinds.get(r["id"], "episode")
        promote(r, kind, 1 if kind == "core" else .6)
    data.update(schema_version=2, tombstones={})
    validate(data)
    return True


def save_store(path, data):
    if 'dialogue' in data:
        import dialogue
        dialogue.prune(data)
    if 'episodes' in data:
        import episodic
        episodic.prune(data)
    if "morning" in data:
        import morning
        morning.prune(data)
    if "_previews" in data:
        pending = {r["id"] for r in data["records"] if r.get("auto_state")=="candidate"}
        data["_previews"] = {k:v for k,v in data["_previews"].items() if k in pending}
    validate(data)
    data["revision"] += 1
    data["updated_at"] = now()
    path=db.active(path)
    db.private(path)
    if db.sql(path):
        db.write(path,data)
    else:
        atomic_write(path, data)


@contextmanager
def write_lock(path):
    db.private(path)
    path=db.sidecar(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.with_suffix(path.suffix + ".lock").open("a+b") as handle:
        # Lock byte zero even on first open. Initializing before locking lets
        # another Windows writer lock the byte between write() and flush().
        deadline = time.monotonic() + 10
        if os.name == "nt":
            import msvcrt
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("其他聊天正在更新记忆；请稍后重试")
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            if os.fstat(handle.fileno()).st_size == 0:
                handle.write(b"0")
                handle.flush()
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".memory-", suffix=".tmp", delete=False) as out:
            temporary = Path(out.name)
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        # Windows indexers may briefly hold the target without FILE_SHARE_DELETE.
        for delay in (.02, .04, .08, .16, .32, 0):
            try:
                os.replace(temporary, path)
                break
            except PermissionError as exc:
                if not delay or getattr(exc, "winerror", None) not in (5, 32, 33):
                    raise
                time.sleep(delay)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

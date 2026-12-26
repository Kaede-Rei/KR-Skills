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


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_store(path):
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
    validate(data)
    data["revision"] += 1
    data["updated_at"] = now()
    atomic_write(path, data)


@contextmanager
def write_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.with_suffix(path.suffix + ".lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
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
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

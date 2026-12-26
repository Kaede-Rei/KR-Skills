"""Desktop companion for the calendar plugin. Only local, short-lived request files."""

import json
import os
from pathlib import Path
import re
import time
from datetime import datetime
from uuid import uuid4

from sp_local import SPError


MARKER = "kr-sp-agent-v1.json"
PROTOCOL = "kr-sp-agent-v1"
ERRORS = {
    "INVALID_TITLE": "请使用 1 到 300 个字符的标题",
    "INVALID_RANGE": "使用已结束的有效时间段，最长 31 天",
    "TITLE_MISMATCH": "标题已变化，请重新核对",
    "STALE_ENTRY": "补记已变化，请重新查询后再改",
    "HAS_CONTENTS": "项目包含任务、笔记、归档记录或重复配置，请先预览删除范围",
    "STALE_PROJECT": "项目内容已变化，请重新预览",
    "INBOX": "收件箱受保护",
    "ARCHIVED": "请先核对已归档项目",
    "DUPLICATE": "已存在同名项目或相同时段的同名补记",
    "NOT_FOUND": "找不到目标。仅支持手动补记，不可直接改动自动计时",
    "VERIFY_FAILED": "写后回读不一致，请核对实际状态",
    "PLUGIN_ERROR": "插件未完成操作，请检查插件版本和 SP 状态",
}


def directory(initialize=False):
    folder = Path.home() / "SP-Agent"
    if not folder.is_absolute() or folder.is_symlink() or folder.is_junction():
        raise SPError("DIRECTORY", "必须使用本机专用的绝对目录，不使用链接或联接")
    marker = folder / MARKER
    if initialize:
        folder.mkdir(mode=0o700, exist_ok=True)
    if not folder.is_dir():
        raise SPError("SETUP", "先执行 bridge init 并在桌面插件中重新连接")
    if os.name == "posix" and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077):
        raise SPError("PERMISSIONS", "需要仅当前用户可访问的专用目录，权限 0700")
    if initialize and not any(folder.iterdir()):
        with marker.open("x", encoding="ascii") as out:
            json.dump({"protocol": PROTOCOL}, out)
    if not marker.is_file() or marker.is_symlink() or marker.stat().st_size > 256 or \
            json.loads(marker.read_bytes()) != {"protocol": PROTOCOL}:
        raise SPError("SETUP", "请用 bridge init 初始化一个空的本机目录，拒绝使用其他目录")
    return folder


def exchange(request, client, timeout=16):
    """An atomic publish, one consumer, no retries. Each caller owns only its nonce."""
    folder = directory()
    nonce = uuid4().hex
    req = folder / f"req-{nonce}.json"
    tmp = folder / f"tmp-{nonce}.json"
    res = folder / f"res-{nonce}.json"
    expires = int((time.time() + timeout) * 1000)
    data = json.dumps(dict(request, nonce=nonce, protocol=1, expires=expires),
                      ensure_ascii=False).encode("utf-8")
    if len(data) > 16384:
        raise SPError("SIZE", "参数过长")
    try:
        with tmp.open("xb") as out:
            out.write(data)
        tmp.rename(req)
        action = request["action"].split(".")[-1]
        if action in ("create", "update", "rename") or (action == "delete" and request.get("confirm")):
            client.write_attempted = True
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            if res.is_file() and not res.is_symlink() and res.stat().st_size:
                try:
                    obj = json.loads(res.read_bytes())
                except PermissionError:
                    time.sleep(.06)
                    continue
                if not isinstance(obj, dict) or obj.get("nonce") != nonce:
                    raise SPError("RESPONSE", "收到不匹配的本机回执")
                if obj.get("ok") is not True:
                    code = obj.get("error")
                    if not isinstance(code, str) or code not in ERRORS:
                        code = "PLUGIN_ERROR"
                    raise SPError(code, ERRORS[code])
                result = obj["data"]
                if not isinstance(result, dict) or (client.write_attempted and result.get("verified") is not True):
                    raise SPError("VERIFY_FAILED", ERRORS["VERIFY_FAILED"])
                return result
            time.sleep(.10)
        raise SPError("TIMEOUT", "未收到回执，请检查桌面版日历与回顾 1.4.1 的本机 Agent 连接")
    finally:
        for path in (req, tmp, res):
            path.unlink(missing_ok=True)


def parse_time(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is not None and dt.timestamp() > 0:
            return int(dt.timestamp() * 1000)
    except (ValueError, OSError, OverflowError):
        pass
    raise SPError("TIME", "起止时间须带 UTC 偏移，例如 2026-05-08T14:00+08:00")


def build(args, identifier):
    action = args.command + "." + args.operation
    req = {"action": action}
    for field, key in (("title", "title"), ("expect_title", "expectTitle"), ("query", "query"),
                       ("revision", "revision"), ("with_contents", "withContents"),
                       ("confirm", "confirm"), ("limit", "limit"), ("offset", "offset")):
        val = getattr(args, field, None)
        if val is not None:
            req[key] = val
    if hasattr(args, "id"):
        req["id"] = identifier(args.id)
    for field, key in (("start", "start"), ("end", "end"), ("after", "from"), ("before", "to")):
        if getattr(args, field, None):
            req[key] = parse_time(getattr(args, field))
    for key in ("revision", "withContents"):
        if key in req and not re.fullmatch("[a-f0-9]{24}", req[key]):
            raise SPError("VERSION", "请使用重新查询得到的 revision")
    if action == "history.delete" and req["confirm"] and not req.get("revision"):
        raise SPError("VERSION", "先预览补记，确认删除时传入 --revision")
    if action == "history.update" and not ({"title", "start", "end"} & req.keys()):
        raise SPError("EMPTY_PATCH", "请指定补记标题、开始时间或结束时间")
    if action == "history.list" and (req["offset"] < 0 or not 1 <= req["limit"] <= 200):
        raise SPError("PAGE", "offset 不能为负，limit 取 1 到 200")
    if req.get("from", 0) >= req.get("to", float("inf")):
        raise SPError("INVALID_RANGE", "查询结束时间应晚于开始时间")
    return req


def move_task(client, args, identifier, by_id):
    dest = identifier(args.project_id)
    source = identifier(args.from_project_id)
    task = by_id(client, args.id, active=True)
    if task.get("title") != args.expect_title or task.get("projectId") != source:
        raise SPError("STALE_TASK", "标题或原项目已改变，请重新核对")
    if task.get("parentId"):
        raise SPError("SUBTASK", "子任务继承父任务的项目，请移动顶层任务")
    if task.get("repeatCfgId") and not args.with_series:
        raise SPError("SERIES", "重复任务会连同整组实例迁移，需明确授权整组移动")
    if not any(p["id"] == dest and not p.get("isArchived") for p in client.request("/projects")):
        raise SPError("PROJECT", "目标项目不存在或已归档")
    if source != dest:
        client.request("/tasks/" + identifier(args.id), "PATCH", {"projectId": dest})
    ids = [args.id, *task.get("subTaskIds", [])]
    wrong = [i for i in ids if by_id(client, i).get("projectId") != dest]
    return {"verified": not wrong, "taskIds": ids, "projectId": dest, "mismatch": wrong}


def run(client, args, identifier, by_id):
    if args.command == "bridge":
        return exchange({"action": "ping"}, client, timeout=6)
    if args.operation == "move-task":
        return move_task(client, args, identifier, by_id)
    req = build(args, identifier)
    result = exchange(req, client)
    if args.command == "project" and result.get("verified"):
        # Independent check through SP's read-only REST projects endpoint.
        projects = {p["id"]: p["title"] for p in client.request("/projects")}
        if args.operation == "delete":
            verified = result.get("deletedId") == args.id and args.id not in projects
        else:
            p = result["project"]
            verified = (projects.get(p["id"]) == p["title"] == args.title.strip()
                        and (args.operation == "create" or p["id"] == args.id))
        if not verified:
            raise SPError("VERIFY_FAILED", ERRORS["VERIFY_FAILED"])
    return result


def register(sub):
    bridge = sub.add_parser("bridge", help="connect to the desktop calendar plugin")
    bridge.add_argument("operation", choices=("init", "status"))
    for name, operations in (
        ("history", ("list", "get", "create", "update", "delete")),
        ("project", ("get", "create", "rename", "delete", "move-task")),
    ):
        group = sub.add_parser(name).add_subparsers(dest="operation", required=True)
        for op in operations:
            p = group.add_parser(op, allow_abbrev=False)
            if op not in ("list", "create"):
                p.add_argument("--id", required=True)
            if op in ("create", "update", "rename"):
                p.add_argument("--title", required=op != "update")
            if op in ("update", "rename", "delete", "move-task"):
                p.add_argument("--expect-title", required=True)
            if op == "delete":
                p.add_argument("--confirm", action="store_true", help="default preview only")
                if name == "project":
                    p.add_argument("--with-contents", metavar="REVISION")
            if op == "move-task":
                p.add_argument("--from-project-id", required=True)
                p.add_argument("--project-id", required=True)
                p.add_argument("--with-series", action="store_true")
            if name == "history" and op in ("update", "delete"):
                p.add_argument("--revision", required=op == "update")
            if name == "history" and op in ("create", "update"):
                for option in ("--start", "--end"):
                    p.add_argument(option, required=op == "create", help="ISO 8601 with UTC offset")
            if op == "list":
                p.add_argument("--query")
                p.add_argument("--after")
                p.add_argument("--before")
                p.add_argument("--limit", type=int, default=30)
                p.add_argument("--offset", type=int, default=0)

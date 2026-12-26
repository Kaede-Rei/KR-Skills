"""JSON CLI for the local Super Productivity desktop REST API."""

import argparse
from datetime import date, datetime
import http.client
import json
import re
import sys
from urllib.parse import urlencode

from sp_local import Client, SPError
import sp_agent


SUMMARY = ("id", "title", "projectId", "parentId", "isDone", "dueDay", "dueWithTime",
           "deadlineDay", "deadlineWithTime", "timeEstimate", "priority", "doneOn")
DETAIL = SUMMARY + ("notes", "subTaskIds", "tagIds", "repeatCfgId", "issueId", "timeSpent",
                    "timeSpentOnDay", "created", "modified", "remindAt", "deadlineRemindAt")


def select(obj, fields):
    return {key: obj[key] for key in fields if key in obj}


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[-_a-zA-Z0-9]{1,160}", value):
        raise SPError("INVALID_ID", "请从 SP 回读精确 ID")
    return value


def schedule(prefix, value):
    day, timed = prefix + "Day", prefix + "WithTime"
    if value == "none":
        return {day: None, timed: None}
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return {day: date.fromisoformat(value).isoformat()}
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is not None and dt.timestamp() > 0:
            return {timed: int(dt.timestamp() * 1000)}
    except (ValueError, OverflowError, OSError):
        pass
    raise SPError("INVALID_DATE", "使用 YYYY-MM-DD、带时区的 ISO 8601 时间或 none")


def fields(args):
    data = {}
    if args.title is not None:
        title = args.title.strip()
        if not title:
            raise SPError("TITLE", "任务标题不能为空")
        data.update(title=title, isIgnoreShortSyntax=True)
    if args.notes is not None:
        data["notes"] = args.notes
    if args.estimate_min is not None:
        if not 0 <= args.estimate_min <= (2**53 - 1) // 60000:
            raise SPError("ESTIMATE", "预计分钟数超出范围")
        data["timeEstimate"] = args.estimate_min * 60000
    for key in ("due", "deadline"):
        value = getattr(args, key)
        if value is not None:
            data.update(schedule(key, value))
    if args.command == "create":
        if args.parent_id is not None:
            data["parentId"] = identifier(args.parent_id)
        else:
            data["projectId"] = identifier(args.project_id if args.project_id is not None else "INBOX_PROJECT")
        if args.due is None:
            data["dueDay"] = None  # Avoid inheriting Today from the active view.
    elif args.done is not None:
        data["isDone"] = args.done
    if not data:
        raise SPError("EMPTY_PATCH", "请至少指定一个要修改的字段")
    return data


def by_id(client, task_id, active=False):
    path = "/tasks/" + identifier(task_id)
    task = client.request(path + ("?source=active" if active else ""))
    if not isinstance(task, dict) or task.get("id") != task_id:
        raise SPError("ID_MISMATCH", "回读 ID 不符，请核查")
    return task


def verify_write(client, task_id, requested):
    task = by_id(client, task_id)
    diff = []
    for key, value in requested.items():
        if key == "isIgnoreShortSyntax":
            continue
        actual = task.get(key)
        if key == "notes" and value == "" and actual is None:
            continue
        if actual != value:
            diff.append(key)
    result = {"id": task_id, "task": select(task, DETAIL), "verified": not diff}
    if diff:
        result["mismatch"] = diff
    return result


def list_tasks(client, args):
    params = {"source": args.source, "includeDone": str(args.include_done).lower()}
    if args.query:
        params["query"] = args.query
    if args.project_id:
        params["projectId"] = identifier(args.project_id)
    if args.today or args.tag_id:
        params["tagId"] = "TODAY" if args.today else identifier(args.tag_id)
    if args.limit <= 0 or args.offset < 0:
        raise SPError("PAGE", "limit 必须大于 0，offset 不能为负")
    tasks = client.request("/tasks?" + urlencode(params))
    if not isinstance(tasks, list):
        raise SPError("RESPONSE", "未收到任务列表")
    page = tasks[args.offset:args.offset + args.limit]
    return {"total": len(tasks), "offset": args.offset,
            "tasks": [select(task, SUMMARY) for task in page]}


def delete_task(client, args, task):
    ids = [task["id"], *task.get("subTaskIds", [])]
    for item in ids:
        identifier(item)
    if not args.confirm:
        return {"preview": True, "task": select(task, DETAIL), "affectedIds": ids}
    if len(ids) > 1 and not args.with_subtasks:
        raise SPError("HAS_SUBTASKS", "包含子任务，须先核实整组删除范围")
    result = client.request("/tasks/" + task["id"], "DELETE")
    if not isinstance(result, dict) or result.get("deleted") is not True or result.get("id") != task["id"]:
        raise SPError("DELETE_RESPONSE", "删除回执异常，请按 ID 复核")
    for item in ids:
        try:
            by_id(client, item)
        except SPError as err:
            if (err.status, err.code) == (404, "TASK_NOT_FOUND"):
                continue
            raise
        raise SPError("STILL_PRESENT", "回读时仍有任务存在，请重新查询")
    return {"verified": True, "deletedIds": ids}


def execute(client, args):
    cmd = args.command
    if cmd == "bridge" and args.operation == "init":
        return {"folder": str(sp_agent.directory(initialize=True)), "protocol": 1}
    health = client.request("/health")
    if not isinstance(health, dict) or health.get("server") != "up" or health.get("rendererReady") is not True:
        raise SPError("NOT_READY", "请等待 SP 桌面端加载完成")
    if cmd == "status":
        return {"ready": True, **select(client.request("/status"), ("todayStr", "taskCount"))}
    if cmd in ("project", "history", "bridge"):
        client.request("/status")
        return sp_agent.run(client, args, identifier, by_id)
    if cmd in ("projects", "tags"):
        return [select(obj, ("id", "title", "isArchived", "isDone")) for obj in client.request("/" + cmd)]
    if cmd == "list":
        return list_tasks(client, args)
    if cmd == "create":
        data = fields(args)
        if "parentId" in data:
            parent = by_id(client, data["parentId"], active=True)
            if parent.get("parentId"):
                raise SPError("PARENT", "只能在顶层任务下创建子任务")
        else:
            if not any(p["id"] == data["projectId"] and not p.get("isArchived")
                       for p in client.request("/projects")):
                raise SPError("PROJECT", "目标项目不存在或已归档")
        created = client.request("/tasks", "POST", data)
        if not isinstance(created, dict) or not created.get("id"):
            raise SPError("CREATE_RESPONSE", "未收到创建 ID，请搜索原任务")
        return verify_write(client, created["id"], data)
    task = by_id(client, args.id, active=cmd != "get")
    if cmd == "get":
        return select(task, DETAIL)
    if args.expect_title is not None and args.expect_title != task.get("title"):
        raise SPError("TITLE_MISMATCH", "标题与预期不符，已停止写入")
    if cmd == "delete":
        return delete_task(client, args, task)
    data = fields(args)
    client.request("/tasks/" + args.id, "PATCH", data)
    return verify_write(client, args.id, data)


def parser():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = cli.add_subparsers(dest="command", required=True)
    sp_agent.register(sub)
    for name in ("status", "projects", "tags"):
        sub.add_parser(name)
    listing = sub.add_parser("list", allow_abbrev=False)
    listing.add_argument("--query")
    listing.add_argument("--project-id")
    tag = listing.add_mutually_exclusive_group()
    tag.add_argument("--today", action="store_true")
    tag.add_argument("--tag-id")
    listing.add_argument("--source", choices=("active", "archived", "all"), default="active")
    listing.add_argument("--include-done", action="store_true")
    listing.add_argument("--limit", default=30, type=int)
    listing.add_argument("--offset", default=0, type=int)
    for name in ("get", "create", "update", "delete"):
        p = sub.add_parser(name, allow_abbrev=False)
        if name != "create":
            p.add_argument("--id", required=True)
        if name in ("update", "delete"):
            p.add_argument("--expect-title", required=name == "delete")
        if name in ("create", "update"):
            p.add_argument("--title", required=name == "create")
            p.add_argument("--notes")
            p.add_argument("--estimate-min", type=int)
            for option in ("--due", "--deadline"):
                p.add_argument(option, help="YYYY-MM-DD, ISO 8601 with UTC offset, or none")
        if name == "create":
            dest = p.add_mutually_exclusive_group()
            dest.add_argument("--project-id")
            dest.add_argument("--parent-id")
        if name == "update":
            state = p.add_mutually_exclusive_group()
            state.add_argument("--done", dest="done", action="store_true", default=None)
            state.add_argument("--reopen", dest="done", action="store_false")
        if name == "delete":
            p.add_argument("--confirm", action="store_true", help="execute deletion, default preview only")
            p.add_argument("--with-subtasks", action="store_true")
    return cli


def main():
    args = parser().parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    client = Client()
    try:
        result = execute(client, args)
        ok = not isinstance(result, dict) or result.get("verified", True)
        output = {"ok": ok, "data": result}
        if not ok:
            output["hint"] = "回读字段与请求不一致，请检查实际结果，不要直接重试"
    except (SPError, OSError, http.client.HTTPException, ValueError, TypeError, KeyError) as exc:
        if isinstance(exc, SPError):
            output = {"ok": False, "error": exc.code, "hint": str(exc), "status": exc.status}
        else:
            output = {"ok": False, "error": "CONNECTION_OR_RESPONSE",
                      "hint": "检查 SP 桌面客户端、本地 REST API 及响应格式"}
        if client.write_attempted:
            output["writeAttempted"] = True
            output["next"] = "请先回读确认结果，勿直接重试写入"
    finally:
        client.close()
    print(json.dumps(output, ensure_ascii=False))
    return 0 if output["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

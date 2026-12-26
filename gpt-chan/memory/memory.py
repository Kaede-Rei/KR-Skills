"""Private companion memory CLI. Optional Codex hooks and Dropbox, no daemon."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import uuid

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import cloud
from observatory import timestamp
from recall import HALF_LIFE, ID, metrics, promote, recall, reinforce
from store import atomic_write, migrate, now, read_store, save_store, write_lock


def hook_config():
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    return home / "gpt-chan" / "hooks-config.json"


def allow_auto(settings=None):
    """A previous cloud preference cannot override local mode or a paused restore."""
    if settings is None:
        path = hook_config()
        settings = json.loads(path.read_text("utf-8-sig")) if path.is_file() else {}
    return settings.get("deployment_mode") != "local" and not settings.get("pending_restore")


def default_store():
    if os.environ.get("GPT_CHAN_STORE"):
        return Path(os.environ["GPT_CHAN_STORE"]).expanduser()
    config = hook_config()
    if config.is_file():
        custom = json.loads(config.read_text(encoding="utf-8-sig")).get("store")
        if custom:
            return Path(custom).expanduser()
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "gpt-chan/records.json"


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path)
    p.add_argument("--offline", action="store_true", help="本次不访问 Dropbox")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("list", "status", "pause", "candidates", "restore"):
        sub.add_parser(name)
    sub.add_parser("cloud-status", help="仅读取和校验 Dropbox 记忆快照，不同步")
    sub.add_parser("session").add_argument("action", choices=("on", "off", "status"))
    migration = sub.add_parser("migrate")
    migration.add_argument("--kinds", type=Path, help="本地 JSON 分类表（编号到类型）")
    sub.add_parser("search").add_argument("query")
    for name in ("show", "reinforce", "forget"):
        sub.add_parser(name).add_argument("id")
    query = sub.add_parser("recall")
    query.add_argument("query", nargs="?", default="")
    query.add_argument("--full", action="store_true")
    query.add_argument("--at", help="模拟时间，ISO 8601，须含时区")
    put = sub.add_parser("remember")
    put.add_argument("id")
    for name in ("title", "text", "source"):
        put.add_argument("--"+name, required=True)
    put.add_argument("--tag", action="append")
    put.add_argument("--link", action="append")
    put.add_argument("--kind", choices=HALF_LIFE)
    put.add_argument("--importance", type=float)
    connect = sub.add_parser("connect")
    connect.add_argument("--app-key", required=True)
    connect.add_argument("--browser", action="store_true", help="在本机浏览器授权")
    sync = sub.add_parser("sync")
    sync.add_argument("--enable-auto", action="store_true", help="成功后开启会话读取和写入同步")
    sync.add_argument("--inspect", metavar="ID", help="仅对照指定编号的两份记录，不上传")
    sync.add_argument("--resolve", action="append", default=[], metavar="ID=local|remote")
    sync.add_argument("--rev", help="解决冲突时提供上次报告中的 remote_rev")
    return p


def visible(record):
    return record.get("auto_state") != "candidate"


def lookup(data, key, pending=False):
    return next((r for r in data["records"] if r["id"] == key and (pending or visible(r))), None)


def modify(data, a):
    r = lookup(data, a.id, pending=a.command in ("remember", "forget"))
    if a.command != "remember" and not r:
        raise ValueError("未找到该记忆")
    if a.command == "forget":
        data["records"].remove(r)
        data["tombstones"][a.id] = uuid.uuid4().hex
        for row in data["records"]:
            if a.id in row["links"]:
                row["links"].remove(a.id)
        return {"forgotten": a.id}
    when = now()
    if a.command == "reinforce":
        if not reinforce(r, when):
            return {"reinforced": False}
        return {"reinforced": True, "id": a.id}
    if not ID.fullmatch(a.id):
        raise ValueError("编号只允许小写英文、数字与中划线")
    if a.link and any(not lookup(data, key) or key == a.id for key in a.link):
        raise ValueError("关联必须指向其他有效记忆")
    if r is None:
        r = dict(id=a.id, created_at=when, updated_at=when, version=0, tags=[])
        promote(r, a.kind or "episode")
        data["records"].append(r)
    elif not visible(r):
        promote(r, a.kind or "preference")
    r.pop("auto_state", None)
    r.pop("auto_session", None)
    if a.kind and a.kind != r["kind"]:
        r.update(kind=a.kind, half_life_days=HALF_LIFE[a.kind] or 1825, reinforcements=0)
    for name in ("title", "text", "source"):
        r[name] = getattr(a, name).strip()
    if a.tag is not None:
        r["tags"] = sorted(set(a.tag))
    if a.link is not None:
        r["links"] = sorted(set(a.link))
    if a.importance is not None:
        r["importance"] = a.importance
    r.update(updated_at=when, last_recalled_at=when, version=r["version"]+1)
    data["tombstones"].pop(a.id, None)
    return {"saved": a.id, "version": r["version"]}


def read(data, a):
    if a.command == "candidates":
        return {"candidates": [{"id": r["id"], "created_at": r["created_at"]}
                               for r in data["records"] if not visible(r)]}
    rows = [r for r in data["records"] if visible(r)]
    if a.command == "show":
        item = lookup(data, a.id)
        if not item:
            raise ValueError("未找到该记忆")
        return item
    if a.command == "recall":
        at = timestamp(a.at or now())
        return {"query": a.query, "matches": recall(rows, a.query, at, a.full)}
    if a.command == "list":
        at = timestamp(now())
        ordered = sorted(rows, key=lambda r: (-metrics(r, at)["detail"] * r["importance"], r["id"]))
        return {"revision": data["revision"], "records": [
            {k: r[k] for k in ("id", "title", "tags", "updated_at", "kind")} for r in ordered]}
    terms = a.query.casefold().split()
    if not terms:
        raise ValueError("请输入关键词")
    def score(r):
        body = " ".join([r["id"], r["title"], r["text"], r["source"], *r["tags"]]).casefold()
        return sum(t in body for t in terms)
    return {"query": a.query, "matches": sorted((r for r in rows if score(r)),
                                               key=lambda r: (-score(r), r["id"]))}


def exchange(data, path, config, a):
    if not config:
        raise cloud.SyncError("尚未授权 Dropbox")
    decisions = {}
    for item in getattr(a, "resolve", []):
        key, _, side = item.partition("=")
        if not ID.fullmatch(key) or side not in ("local", "remote"):
            raise ValueError("冲突决策格式为 ID=local 或 ID=remote")
        decisions[key] = side
    backend = cloud.Dropbox(config)
    if getattr(a, "inspect", None):
        if decisions or a.enable_auto:
            raise ValueError("只读对照不能同时修改数据")
        doc, rev = backend.read()
        if not rev:
            raise cloud.SyncError("云端尚无快照")
        return {"remote_rev": rev, "local": cloud.entries(data).get(a.inspect),
                "remote": cloud.entries(doc).get(a.inspect)}
    before = json.dumps(data, sort_keys=True)
    result = cloud.synchronize(data, backend, decisions, getattr(a, "rev", None))
    if result["status"] == "synced":
        if json.dumps(data, sort_keys=True) != before:
            save_store(path, data)
        if getattr(a, "enable_auto", False):
            atomic_write(cloud.profile(path), dict(config, auto=True))
            result["auto"] = True
    return result


def run(a):
    cmd = a.command
    if cmd == "session":
        from hook import session_access
        return session_access(hook_config(), a.action, os.getenv("CODEX_THREAD_ID"))
    if a.offline and cmd == "cloud-status":
        return {"status": "offline"}
    if a.offline and cmd in ("connect", "sync", "restore"):
        raise ValueError("离线模式不执行联网命令")
    path = (a.store or default_store()).expanduser().resolve()
    root = Path(__file__).resolve().parent
    if path.is_relative_to(root.parent if root.name == "memory" else root):
        raise ValueError("私人数据必须保存在技能目录外")
    # Atomic files can be inspected without creating a lock or a new store directory.
    if cmd == "cloud-status":
        return cloud.check(path)
    cfg = cloud.profile(path)
    if cmd == "status":
        data = read_store(path)
        config = json.loads(cfg.read_text("utf8")) if cfg.is_file() else {}
        if not isinstance(config, dict) or not isinstance(config.get("auto", False), bool):
            raise ValueError("本机 Dropbox 绑定格式错误")
        count = sum(visible(r) for r in data["records"])
        exists = path.exists()
        return {"store": str(path), "schema": data["schema_version"] if exists else None,
                "store_exists": exists, "has_sync_state": "_sync" in data,
                "tombstones": len(data.get("tombstones", {})),
                "count": count, "candidates": len(data["records"]) - count,
                "revision": data["revision"], "connected": bool(config),
                "auto": config.get("auto", False), "last_rev": data.get("_sync", {}).get("rev")}
    if cmd == "connect":
        return cloud.connect(a.app_key, path, read_store(path).get("_sync"), browser=a.browser)
    with write_lock(path):
        data = read_store(path)
        config = json.loads(cfg.read_text("utf8")) if cfg.is_file() else {}
        if cmd == "migrate":
            kinds = json.loads(a.kinds.read_text("utf-8-sig")) if a.kinds else {}
            if not isinstance(kinds, dict):
                raise ValueError("分类表必须是一个对象")
            changed = migrate(data, kinds)
            if changed:
                save_store(path, data)
            return {"migrated": changed, "count": len(data["records"]), "revision": data["revision"]}
        if cmd == "pause":
            if config:
                atomic_write(cfg, dict(config, auto=False))
            return {"auto": False}
        if data["schema_version"] == 1 and path.exists() and cmd not in ("list","search","show","recall","candidates"):
            raise ValueError("检测到历史库，请先使用 migrate")
        migrate(data)
        if cmd == "restore":
            if not config:
                raise cloud.SyncError("尚未授权 Dropbox")
            result = cloud.restore(data, cloud.Dropbox(config, read_only=True))
            save_store(path, data)
            return result
        if cmd == "sync":
            if a.enable_auto and not allow_auto():
                raise ValueError("请先切回完整部署并解除恢复等待，再开启自动同步")
            return exchange(data, path, config, a)
        writing = cmd in ("remember", "reinforce", "forget")
        if writing:
            result = modify(data, a)
            if result.get("reinforced") is not False:
                save_store(path, data)
            result["revision"] = data["revision"]
        if (not a.offline and config.get("auto") is True
                and (writing or cmd in ("list","recall","search","show")) and allow_auto()):
            try:
                info = exchange(data, path, config, a)
            except Exception as e:
                info = {"status": "pending", "error": type(e).__name__}
            if writing:
                result["sync"] = info
            if info["status"] != "synced":
                print("本地模式，云端未同步，请检查 sync。", file=sys.stderr)
        return result if writing else read(data, a)


def main():
    p = parser()
    a = p.parse_args()
    try:
        result = run(a)
    except Exception as e:
        if a.command == "cloud-status":
            print(json.dumps({"status": "check_failed"}))
            raise SystemExit(1) from None
        if isinstance(e, cloud.SyncError):
            p.exit(1, f"同步未完成，{e}\n")
        if a.command in ("connect", "sync", "restore"):
            p.exit(1, f"Dropbox 操作未完成（{type(e).__name__}），请检查网络、依赖、授权和库格式。\n")
        if isinstance(e, (OSError, ValueError, KeyError, TimeoutError)):
            p.exit(1, f"记忆操作失败，{e}\n")
        raise
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if a.command == "cloud-status" and result["status"] not in ("valid", "missing"):
        raise SystemExit(1)
    if result.get("status") == "conflict":
        raise SystemExit(2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()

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
import sqlite_store as db
import journal
import episodic
import turns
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
    legacy=root / "gpt-chan/records.json"
    return legacy if legacy.exists() else legacy.with_suffix('.sqlite3')


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path)
    p.add_argument("--offline", action="store_true", help="本次不访问 Dropbox")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("list", "status", "pause", "candidates"):
        sub.add_parser(name)
    sub.add_parser("restore").add_argument("--if-present",action="store_true",help="无远端时保持本机空白")
    sub.add_parser("arm-sync",help="仅对刚恢复并核验的版本开启本机自动同步").add_argument("--rev",required=True)
    sub.add_parser("upgrade-local",help="事务迁移本机记忆到 SQLite，校验回读，不访问云端")
    sub.add_parser("morning",help="只读本次晨间待回看的片刻与关联看法")
    sub.add_parser("distill",help="按批次核对并提炼晨间经验，可不新增任何看法")
    sub.add_parser("cues",help="只按当前话题找本机待核对线索").add_argument("topic")
    sub.add_parser("preflight",help="一次核对正式、候选、观察与近期经历的简要线索").add_argument("topic")
    episode=sub.add_parser("episode",help="仅从标准输入接收脱敏的短期经历").add_mutually_exclusive_group()
    episode.add_argument("--turn",help="本轮或原窗口提示可补查的编号")
    episode.add_argument("--batch",action="store_true",help="多轮补记按编号一次写入，统一同步")
    sub.add_parser("turns",help="本轮和可回看的本窗口编号，无正文")
    skip=sub.add_parser("turn-skip",help="兼容旧版自选回执，普通私聊无需调用")
    skip.add_argument("ref")
    skip.add_argument("reason",choices=turns.REASONS)
    sub.add_parser("recent",help="按话题或编号核对近期经历").add_argument("topic")
    sub.add_parser("forget-episode",help="删除一条短期经历，独立手记另行管理").add_argument("id")
    sub.add_parser("capture",help="从本轮私聊提炼一项观察，按独立事件去重")
    sub.add_parser("storage",help="只读测算本机快照与年度预算").add_argument("--remote", action="store_true",help="核验实际 Dropbox 快照字节数")
    sub.add_parser("cloud-status", help="仅读取和校验 Dropbox 记忆快照，不同步")
    sub.add_parser("session").add_argument("action", choices=("on", "off", "status"))
    sub.add_parser("time", help="只读本机范围时间及脱敏触发回执").add_argument("--topic")
    attend = sub.add_parser("attend", help="仅在本人私聊缺少自动回执时，通过标准输入补充当轮的一条无敏感内容线索")
    attend.add_argument("--received-at", help="仅填本轮已核实的本机收到时间，需含时区")
    sub.add_parser("propose", help="通过标准输入提交一项本机待审阅摘要，不直接转正")
    sub.add_parser("journal", help="从 UTF-8 标准输入写入或更新一则助手手记")
    sub.add_parser("studio", help="打开本机记忆管理界面")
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
    put.add_argument("--expected-version", type=int)
    put.add_argument("--proposed-by", choices=("user","assistant","both","unknown"))
    put.add_argument("--confirmed-by", choices=("user","assistant","both","unknown"))
    put.add_argument("--confirmed-on")
    put.add_argument("--happened")
    put.add_argument("--fact", action="append", type=json.loads, help="结构化来源明细 JSON")
    put.add_argument("--tag", action="append")
    put.add_argument("--link", action="append")
    put.add_argument("--kind", choices=HALF_LIFE)
    put.add_argument("--importance", type=float)
    connect = sub.add_parser("connect")
    connect.add_argument("--app-key", required=True)
    connect.add_argument("--browser", action="store_true", help="在本机浏览器授权")
    sync = sub.add_parser("sync")
    sync.add_argument("--upgrade-cloud",action="store_true",help="授权把旧版单文件迁移为多文件增量")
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
    expected = getattr(a,"expected_version",None)
    if expected is not None and (not r or expected!=r["version"]):
        raise ValueError("记录已改变，请重新检查")
    if a.command != "remember" and not r:
        raise ValueError("未找到该记忆")
    if a.command == "forget":
        gone = {a.id} | {v['id'] for v in data['records'] if 'journal' in v and a.id in v['links']}
        data["records"] = [v for v in data["records"] if v["id"] not in gone]
        for key in gone:
            data["tombstones"][key] = uuid.uuid4().hex
            data.get("_previews",{}).pop(key,None)
        for row in data["records"]:
            row["links"] = [k for k in row["links"] if k not in gone]
        return {"forgotten": a.id, **({"derived":len(gone)-1} if len(gone)>1 else {})}
    if (r and 'journal' in r) or journal.NOTE_ID.fullmatch(a.id):
        raise ValueError("手记不能作为用户记忆保存或强化")
    when = now()
    if a.command == "reinforce":
        if not reinforce(r, when):
            return {"reinforced": False}
        return {"reinforced": True, "id": a.id}
    if not ID.fullmatch(a.id):
        raise ValueError("编号只允许小写英文、数字与中划线")
    if a.link and any(not lookup(data, key) or "journal" in lookup(data,key) or key == a.id for key in a.link):
        raise ValueError("关联必须指向其他有效记忆")
    if r is None:
        r = dict(id=a.id, created_at=when, updated_at=when, version=0, tags=[])
        promote(r, a.kind or "episode")
        data["records"].append(r)
    elif not visible(r):
        promote(r, a.kind or "preference")
    for key in ("proposed_by","confirmed_by","confirmed_on","happened"):
        val=getattr(a,key,None)
        if val is not None:
            if val:
                r[key]=val
            else:
                r.pop(key,None)
    for fact in getattr(a,"fact",None) or []:
        if fact not in r.setdefault("facts",[]):
            r["facts"].append(fact)
    for k in ("proposal_only","origin_kind","evidence"):
        r.pop(k,None)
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
    rows = journal.active([r for r in data["records"] if visible(r)],
                          cue=a.command in ('recall','search') and bool(a.query.strip()))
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
            dict({k: r[k] for k in ("id", "title", "tags", "updated_at", "kind")},
                 **({"perspective":"assistant"} if "journal" in r else {})) for r in ordered]}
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
    if getattr(backend,'segmented',False) is True:
        backend.queue_path=cloud.profile(path).with_suffix('.cleanup.json')
        backend.upgrade=bool(getattr(a,'upgrade_cloud',False))
        if backend.upgrade and not db.sql(db.active(path)):
            raise ValueError('请先迁移本机 SQLite')
    if getattr(a, "inspect", None):
        if decisions or a.enable_auto or getattr(a,'upgrade_cloud',False):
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


def preflight(data,topic,at):
    """One small read for the model, not three separate prompts with full bodies."""
    import signals,cycle
    if not 2<=len(topic.strip())<=48:
        raise ValueError('请提供简短具体的主题')
    active=[r for r in data['records'] if visible(r)]
    hits=recall(active,topic,at)
    past=episodic.recent(data,topic,at)
    pending=signals.pending(data,topic,at)
    observations=cycle.matching(data,topic)
    def brief(row,keys):
        return {key:row[key] for key in keys.split() if key in row}
    return dict(matches=[brief(row,'id title authority updated_at') for row in hits[:5]],
                recent=[brief(row,'id title at proposed_by confirmed_by') for row in past['episodes'][:5]],
                unconfirmed=pending[:4],observations=observations[:4],
                more=len(hits)>5 or past['total']>5 or len(pending)>4 or len(observations)>4)


def record_batch(data,path,entries,sid,at):
    """Each element needs its own visible evidence. The caller saves once if all validate."""
    import chronicle,hook,cycle
    if not isinstance(entries,list) or not 1<=len(entries)<=turns.WINDOW+1:
        raise ValueError('请只提交本轮和可补查的少量摘要')
    events=chronicle.load(path)
    epoch=hook.access_epoch(hook_config(),sid)
    results=[]
    seen=set()
    for item in entries:
        if not isinstance(item,dict) or set(item)!={'turn','episode'} or not isinstance(item['episode'],dict):
            raise ValueError('每项都需要对应的 turn 编号和 episode 摘要')
        receipt=turns.select(events,sid,at,epoch,item['turn'])
        if item['turn'] in seen:
            raise ValueError('一批内同一轮的内容请合并')
        seen.add(item['turn'])
        if 'withdraw' in item['episode'] or receipt['check']['state']=='lost':
            raise ValueError('批量选记只允许新增摘要，更正要单独核对')
        results.append(cycle.record_episode(data,item['episode'],receipt,at))
    count=sum(r['status']=='saved' for r in results)
    return dict(status='saved' if count else 'duplicate',written=count,items=results)


def mark_batch(events,sid,at,entries,results):
    for entry,item in zip(entries,results['items']):
        mark_decision(events,sid,at,'episode',entry['turn'],duplicate=item['status']!='saved')


def mark_decision(events,sid,at,cmd,ref=None,duplicate=False):
    """The caller holds the store lock. Link only successful model operations."""
    from hook import access_epoch
    epoch=access_epoch(hook_config(),sid)
    e=turns.find(events,sid,at,epoch,ref)
    if e:
        if duplicate:
            if e['check']['state'] not in turns.CLOSED:
                turns.decide(e,at,skip='duplicate')
        else:
            turns.decide(e,at,saved_by=cmd)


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
    db.private(path)
    if cmd=='upgrade-local':
        with write_lock(path):
            return db.upgrade(path)
    path=db.active(path)
    # Atomic files can be inspected without creating a lock or a new store directory.
    if cmd in ("time","attend","studio","propose","turns","turn-skip"):
        import chronicle
        import hook
        sid = os.getenv("CODEX_THREAD_ID")
        if sid and not hook.session_access(hook_config(), "status", sid)["scope_enabled"]:
            raise ValueError("本会话已关闭记忆或正在等待恢复")
        if cmd=="studio":
            from studio_server import serve
            return serve(path, a.offline, sid)
        if not sid:
            raise ValueError("只在本人私聊中可用")
        if cmd in ('turns','turn-skip'):
            from datetime import datetime, timezone
            if a.store or not db.sql(path):
                raise ValueError('需要本窗口的默认 SQLite 库')
            with write_lock(path):
                at=datetime.now(timezone.utc)
                events=chronicle.compact(chronicle.load(path),at)
                epoch=hook.access_epoch(hook_config(),sid)
                if cmd=='turns':
                    return turns.inspect(events,sid,at,epoch)
                e=turns.select(events,sid,at,epoch,a.ref)
                turns.decide(e,at,skip=a.reason)
                if not hook.session_access(hook_config(),"status",sid)["scope_enabled"]:
                    raise ValueError('本窗口已暂停')
                atomic_write(chronicle.file(path),events)
                return turns.public(e,at)
        if cmd=="time":
            return chronicle.summary(path,chronicle.fingerprint(sid),a.topic)
        if cmd=="propose":
            from formation import propose, expire
            from datetime import datetime, timezone
            item=json.loads(sys.stdin.buffer.read(4096).decode("utf8"))
            if a.store:
                raise ValueError("待审阅摘要只适用于当前私聊库")
            with write_lock(path):
                data=read_store(path)
                if data["schema_version"]!=2:
                    raise ValueError("请先检查记忆库")
                at=datetime.now(timezone.utc)
                removed=expire(data,at)
                status=propose(data,item,sid,at)
                if removed or status=="candidate":
                    save_store(path,data)
                events=chronicle.compact(chronicle.load(path),at)
                if status=='candidate':
                    mark_decision(events,sid,at,cmd)
                chronicle.stamp(events,"Propose",chronicle.fingerprint(sid),None,at,
                                chronicle.fingerprint("review",sid,now()),status,origin="manual")
                atomic_write(chronicle.file(path),chronicle.compact(events,at))
                return {"review":status,"revision":data["revision"]}
        if a.store or a.offline:
            raise ValueError("补充入口仅适用于当前配置的私聊库")
        text=sys.stdin.buffer.read(4096).decode("utf8").strip()
        if not text or len(text)>300:
            raise ValueError("请仅提供本人本轮简短线索")
        from datetime import datetime, timezone
        at = datetime.now(timezone.utc)
        receipt = timestamp(a.received_at) if a.received_at else at
        if not 0 <= (at - receipt).total_seconds() < 86400:
            raise ValueError("只接受可核实的本轮接收时间")
        turn = chronicle.fingerprint("manual",sid,text,int(receipt.timestamp()//120))
        return hook.dispatch(dict(hook_event_name="UserPromptSubmit",session_id=sid,turn_id=turn,
                                  cwd=os.getcwd(),prompt=text,timestamp=receipt.isoformat()),
                             hook_config(),at,fallback=True)
    if cmd in ("journal","capture","cues","preflight","morning","distill","episode","recent","forget-episode"):
        from hook import session_access
        from datetime import datetime, timezone
        sid = os.getenv("CODEX_THREAD_ID")
        if a.store or not sid or not session_access(hook_config(), "status", sid)["scope_enabled"]:
            raise ValueError("仅在启用的本人私聊中可用")
        if cmd=="preflight":
            import chronicle,hook
            at=datetime.now(timezone.utc)
            epoch=hook.access_epoch(hook_config(),sid)
            if not turns.choices(chronicle.load(path),sid,at,epoch)[0]:
                raise ValueError("缺少本窗口可用的本人消息回执")
            return preflight(read_store(path),a.topic,at)
        if cmd=="recent":
            import signals
            at=datetime.now(timezone.utc)
            receipt=signals.current_receipt(path,sid,at,review=True)
            data=read_store(path)
            if receipt['result']=='review_only':
                import morning
                return morning.detail(data,a.topic,at)
            return episodic.recent(data,a.topic,at)
        if cmd=="episode" and not db.sql(path):
            raise ValueError('请先升级本机 SQLite')
        if cmd=="morning":
            import morning,signals
            signals.current_receipt(path,sid,datetime.now(timezone.utc),review=True)
            return morning.private_batch(read_store(path))
        if cmd=="cues":
            import signals,cycle
            data=read_store(path)
            return {"unconfirmed":signals.pending(data,a.topic,datetime.now(timezone.utc)),
                    "observations":cycle.matching(data,a.topic)}
        # One model page can hold 128 independent summaries plus 12 revisions.
        # Allow JSON escaping of CJK text without increasing per-item limits.
        limit=1024*1024 if cmd=="distill" else 4096*(turns.WINDOW+1 if getattr(a,"batch",False) else 1)
        raw = sys.stdin.buffer.read(limit+1) if cmd!="forget-episode" else b"{}"
        if len(raw)>limit:
            raise ValueError("回看数据超出单页上限" if cmd=="distill" else "手记太长")
        entry = json.loads(raw.decode("utf-8-sig"))
        if cmd in ('distill', 'episode', 'journal', 'capture'):
            a.submission = raw
    if cmd == "storage":
        from capacity import measure
        if a.remote and a.offline:
            raise ValueError("离线模式无法核对云端文件")
        stats = measure(read_store(path),path)
        if a.remote:
            stats["cloud"] = cloud.check(path, measure=True)
        return stats
    if cmd == "cloud-status":
        return cloud.check(path)
    cfg = cloud.profile(path)
    if cmd == "status":
        data = read_store(path)
        config = json.loads(cfg.read_text("utf8")) if cfg.is_file() else {}
        if not isinstance(config, dict) or not isinstance(config.get("auto", False), bool):
            raise ValueError("本机 Dropbox 绑定格式错误")
        import cycle, dialogue
        from datetime import datetime, timezone
        observations = [r for r in data['records'] if cycle.meta(r)]
        review = data.get('morning',{})
        notes = sum('journal' in r for r in data['records'])
        count = sum(visible(r) for r in data["records"])
        exists = path.exists()
        return {"store": str(path), "engine":"sqlite" if db.sql(path) else "json", "schema": data["schema_version"] if exists else None,
                "sync_protocol":data.get('_sync',{}).get('protocol',2 if '_sync' in data else None),
                "remote_files":data.get('_sync',{}).get('files'),"remote_bytes":data.get('_sync',{}).get('bytes'),
                "store_exists": exists, "has_sync_state": "_sync" in data,
                "consolidation":dict(observations=len(observations),
                    long_term=sum(cycle.ready(r) and cycle.state(cycle.meta(r))=='long' for r in observations),
                    pending=bool(review and not review['finished']),steps=list(cycle.STEPS)),
                "tombstones": len(data.get("tombstones", {})),
                "staged":len(dialogue.active(data,datetime.now(timezone.utc))),
                "short_term":len(episodic.active(data)),"count": count-notes, "journal":notes, "candidates": len(data["records"]) - count,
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
        if cmd == "arm-sync":
            state=data.get('_sync',{})
            if (not config or config.get('account')!=state.get('account') or state.get('rev')!=a.rev
                    or state.get('base')!={k:cloud.digest(v) for k,v in cloud.entries(data).items()}
                    or state.get('morning')!=cloud.digest(data.get('morning'))
                    or state.get('episodes')!=cloud.digest(data.get('episodes'))
                    or state.get('dialogue')!=cloud.digest(data.get('dialogue'))
                    or not allow_auto()):
                raise ValueError('本机状态或版本发生变化，未启用自动同步')
            if not config.get('auto'):
                atomic_write(cfg,dict(config,auto=True))
            return {'auto':True,'uploaded':False}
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
            result = cloud.restore(data, cloud.Dropbox(config, read_only=True),if_present=a.if_present)
            if result['status']=='missing':
                return result
            if a.if_present and not path.exists() and path.suffix=='.json':
                db.upgrade(path)
            save_store(path, data)
            if read_store(path)!=data:
                raise cloud.SyncError('本机回读未通过，请暂停同步并核对')
            return result
        if cmd == "sync":
            if a.enable_auto and not allow_auto():
                raise ValueError("请先切回完整部署并解除恢复等待，再开启自动同步")
            return exchange(data, path, config, a)
        writing = cmd in ("remember", "reinforce", "forget", "journal","capture","distill","episode","forget-episode")
        if writing:
            if cmd == "distill":
                import signals,morning
                at=datetime.now(timezone.utc)
                signals.current_receipt(path,sid,at,review=True)
                if not session_access(hook_config(),"status",sid)["scope_enabled"]:
                    raise ValueError("会话记忆已暂停")
                result=morning.finish(data,entry,at)
            elif cmd in ("episode","forget-episode"):
                import signals
                at=datetime.now(timezone.utc)
                receipt=signals.current_receipt(path,sid,at)
                batch=cmd=='episode' and a.batch
                if cmd=='episode' and not batch and (a.turn is not None or receipt.get('check')):
                    import hook,chronicle
                    receipt=turns.select(chronicle.load(path),sid,at,hook.access_epoch(hook_config(),sid),
                                         a.turn if a.turn is not None else turns.reference(receipt))
                    if receipt['check']['state']=='lost':
                        raise ValueError('补办已结束')
                    if receipt['check'].get('offered') and isinstance(entry,dict) and 'withdraw' in entry:
                        raise ValueError('补查只允许添加对应原轮的脱敏摘要')
                if not session_access(hook_config(),"status",sid)["scope_enabled"]:
                    raise ValueError("会话记忆已暂停")
                import cycle
                if batch:
                    result=record_batch(data,path,entry,sid,at)
                    if not session_access(hook_config(),"status",sid)["scope_enabled"]:
                        raise ValueError("会话记忆已暂停")
                else:
                    result=cycle.record_episode(data,entry,receipt,at) if cmd=="episode" else episodic.forget(data,a.id)
                if result.get("status") in ("duplicate","ignored"):
                    import chronicle
                    events=chronicle.compact(chronicle.load(path),at)
                    if batch:
                        mark_batch(events,sid,at,entry,result)
                    else:
                        mark_decision(events,sid,at,cmd,a.turn,duplicate=True)
                    atomic_write(chronicle.file(path),events)
                    return result
            elif cmd == "capture":
                import signals,chronicle,formation
                at=datetime.now(timezone.utc)
                receipt=signals.current_receipt(path,sid,at)
                turn=receipt['turn'][:32]
                formation.expire(data,at)
                result=signals.capture(data,entry,sid,turn,at,
                                       observed=datetime.fromtimestamp(receipt['time'],timezone.utc))
                if result["status"] in ("duplicate","ignored"):
                    events=chronicle.compact(chronicle.load(path),at)
                    mark_decision(events,sid,at,cmd,duplicate=True)
                    atomic_write(chronicle.file(path),events)
                    return result
                if not session_access(hook_config(),"status",sid)["scope_enabled"]:
                    raise ValueError("会话记忆已暂停")
            elif cmd == "journal":
                if not session_access(hook_config(), "status", sid)["scope_enabled"]:
                    raise ValueError("会话记忆已暂停")
                result = journal.write(data, entry, datetime.now(timezone.utc))
            else:
                result = modify(data, a)
            if result.get("reinforced") is not False and result.get("journal") not in ("duplicate","ignored"):
                save_store(path, data)
            result["revision"] = data["revision"]
            if cmd in ('episode','capture','distill','journal','remember') and not a.store:
                import chronicle,hook
                from datetime import datetime,timezone
                sid = os.getenv('CODEX_THREAD_ID')
                if sid and hook_config().is_file() and hook.session_access(hook_config(),'status',sid)['scope_enabled']:
                    if cmd not in ('episode','capture','distill'):
                        at=datetime.now(timezone.utc)
                    events=chronicle.compact(chronicle.load(path),at)
                    if cmd=='episode' and a.batch:
                        mark_batch(events,sid,at,entry,result)
                    elif cmd!='distill':
                        mark_decision(events,sid,at,cmd,getattr(a,'turn',None),
                                      duplicate=result.get('journal') in ('duplicate','ignored'))
                    if cmd in ('episode','capture','distill'):
                        chronicle.stamp(events,cmd.title(),chronicle.fingerprint(sid),None,at,
                                        chronicle.fingerprint(cmd,at.isoformat()),result['status'],origin="manual")
                    if events:
                        atomic_write(chronicle.file(path),chronicle.compact(events,at))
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
    if a.command=='morning' and result.get('status')=='dialogue':
        output = json.dumps(result,ensure_ascii=False,separators=(',',':'))
    else:
        output = json.dumps(result, ensure_ascii=False, indent=2)
    print(output)
    if not a.store and a.command in ('distill','morning','episode','journal','capture',
                                     'preflight','recall','show','cues','recent','turns','time'):
        try:
            import hook, quota
            sid = os.getenv("CODEX_THREAD_ID")
            config = hook_config().absolute()
            if sid and quota.settings(config) and hook.session_access(config, 'status', sid)['scope_enabled']:
                size = quota.estimate(getattr(a, 'submission', b'').decode('utf-8-sig'))
                quota.note_cli(config, a.command, output, size)
        except Exception:
            pass  # Optional statistics cannot change the CLI result or exit code.
    if a.command == "cloud-status" and result["status"] not in ("valid", "missing"):
        raise SystemExit(1)
    if result.get("status") == "conflict":
        raise SystemExit(2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()

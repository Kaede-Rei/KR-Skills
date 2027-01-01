"""Single owner, private Dropbox App Folder. No credentials or old text in merge metadata."""
from copy import deepcopy
import hashlib
import json
import sys
import getpass
import re

from store import read_store, validate, db

REMOTE = "/gpt-chan-v2.json"
MAX_BYTES = 8 * 1024 * 1024


def wire(doc):
    """Use the same UTF-8 representation in measurements and real uploads."""
    return json.dumps(doc, ensure_ascii=False).encode("utf-8")
SERVICE = "KR-Skills.gpt-chan.Dropbox"
SCOPES = ["files.content.read", "files.content.write"]


class SyncError(Exception):
    """Safe to print: no raw SDK responses, credentials, or private bodies."""


class Changed(Exception):
    pass


def snapshot(data):
    return {k: data[k] for k in ("schema_version", "records", "tombstones","morning","episodes","dialogue") if k in data}


def entries(doc):
    return {**{r["id"]: r for r in doc["records"]}, **doc["tombstones"]}


def digest(value):
    if value is None:
        return None
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def merge(local, remote, resolutions):
    ours, theirs = entries(local), entries(remote)
    base = local.get("_sync", {}).get("base", {})
    if any(k not in theirs or k not in ours for k in base):
        raise SyncError("有一端缺少已同步编号或删除标记，暂停同步，请检查文件版本")
    merged, conflicts = {}, []
    for key in sorted(set(ours) | set(theirs)):
        a, b = ours.get(key), theirs.get(key)
        if a == b or digest(b) == base.get(key):
            value = a
        elif digest(a) == base.get(key):
            value = b
        elif key in resolutions:
            value = a if resolutions[key] == "local" else b
        else:
            conflicts.append(key)
            continue
        if value is None:
            raise SyncError("本地记录缺失，不能推断为删除")
        merged[key] = value
    result = {"schema_version": 2,
              "records": [r for r in merged.values() if isinstance(r, dict)],
              "tombstones": {k: v for k, v in merged.items() if isinstance(v, str)}}
    # Only the latest daily receipt is kept. The records themselves use normal conflict checks.
    receipts=[d['morning'] for d in (local,remote) if d.get('morning')]
    if receipts:
        result['morning']=deepcopy(max(receipts,key=lambda m:(m['day'],bool(m['finished']),
                                    m.get('cycle',{}).get('page',1),m['at'])))
    import episodic
    episodes=episodic.merge(local,remote)
    if episodes:
        result['episodes']=episodes
    import dialogue
    pairs=dialogue.merge(local,remote)
    if pairs:
        result['dialogue']=pairs
    return result, conflicts


def _validate_snapshot(doc):
    if (not isinstance(doc, dict) or set(doc)-{"morning","episodes","dialogue"} != {"schema_version", "records", "tombstones"}
            or doc.get("schema_version") != 2):
        raise SyncError("远端格式不匹配，未覆盖")
    validate(dict(doc, revision=0))


def _sync_state(doc, account, rev):
    return {"account": account, "rev": rev,
            **({"morning":digest(doc['morning'])} if doc.get('morning') else {}),
            **({"episodes":digest(doc['episodes'])} if doc.get('episodes') else {}),
            **({"dialogue":digest(doc['dialogue'])} if doc.get('dialogue') else {}),
            "base": {k: digest(v) for k, v in entries(doc).items()}}


def restore(data, backend, *, if_present=False):
    """Seed a fresh v2 store from an existing snapshot. Never create or write remotely."""
    validate(data)
    if data["schema_version"] != 2 or data["records"] or data["tombstones"] or data.get("episodes") or data.get("dialogue") or "_sync" in data:
        raise SyncError("仅可恢复到尚未同步过的空白 v2 记忆库")
    doc, rev = backend.read()
    if if_present and doc is None and rev is None:
        return {'status':'missing'}
    if not isinstance(rev, str) or not rev.strip():
        raise SyncError("未找到带版本号的远端快照，未创建新文件")
    _validate_snapshot(doc)
    restored = deepcopy(doc)
    import delta
    restored["_sync"] = delta.receipt(backend,restored,rev)
    import episodic,morning
    import dialogue
    dialogue.prune(restored)
    episodic.prune(restored)
    morning.prune(restored)
    validate({**data, **restored})
    data.update(restored)
    return {"status": "restored", "remote_rev": rev, "count": len(data["records"])}


def synchronize(data, backend, resolutions=None, expected=None):
    """Download before conditional upload. Keep the whole batch pending on conflict."""
    validate(data)
    state = data.get("_sync", {})
    if state and state["account"] != backend.account:
        raise SyncError("已绑定其他账户或应用，未上传")
    import delta
    segmented=getattr(backend,'segmented',False) is True
    if segmented:
        backend.local=data
    for _ in range(3):
        doc, rev = backend.read()
        if rev is None:
            if state.get("rev"):
                raise SyncError("远端文件消失，拒绝自动重建")
            doc = {"schema_version": 2, "records": [], "tombstones": {}}
        _validate_snapshot(doc)
        if resolutions and (not expected or expected != rev):
            raise SyncError("冲突版本已改变，请重新检查")
        combined, conflicts = merge(data, doc, resolutions or {})
        if conflicts:
            return {"status": "conflict", "ids": conflicts, "remote_rev": rev}
        # A deletion on one device also erases new interpretations on the other.
        for row in list(combined["records"]):
            if "journal" in row and any(k in combined["tombstones"] for k in row["links"]):
                combined["records"].remove(row)
                combined["tombstones"][row["id"]] = digest(row["id"])[:32]
        import episodic
        import dialogue
        dialogue.prune(combined)
        episodic.prune(combined)
        if "morning" in combined:
            import morning
            morning.prune(combined)
        _validate_snapshot(combined)
        if combined != doc or not rev or (segmented and backend.rewrite):
            try:
                rev = backend.write(combined, rev)
            except Changed:
                continue
        if not combined.get('dialogue'):
            data.pop('dialogue',None)
        if not combined.get('episodes'):
            data.pop('episodes',None)
        data.update(combined)
        data["_sync"] = delta.receipt(backend,combined,rev)
        result={"status": "synced", "remote_rev": rev, "count": len(data["records"])}
        if segmented and backend.index is not None:
            try:
                delta.collect(backend)
            except Exception:
                backend.stats['cleanup_pending']='unknown'
            result.update(protocol=3,files=data['_sync']['files'],transfer=backend.stats)
        return result
    raise SyncError("远端正在更新，本机修改保持待同步")


def profile(path):
    path=db.sidecar(path)
    return path.with_suffix(path.suffix + ".dropbox.json")


def _binding(path):
    try:
        config = json.loads(profile(path).read_text("utf8"))
    except FileNotFoundError:
        return {}
    if (not isinstance(config, dict) or not isinstance(config.get("app_key"), str)
            or not re.fullmatch("[A-Za-z0-9_-]+", config["app_key"])
            or not isinstance(config.get("account"), str)
            or not re.fullmatch(r"[^/\s]+/[^/\s]+", config["account"])
            or not isinstance(config.get("auto", False), bool)):
        raise ValueError("本机 Dropbox 绑定格式错误")
    if config["account"].partition("/")[0] != config["app_key"]:
        raise SyncError("应用与账号绑定不一致")
    return config


def check(path, *, measure=False):
    """Inspect the one App Folder snapshot. Never sync or include exception text."""
    try:
        config = _binding(path)
    except SyncError:
        return {"status": "account_mismatch"}
    except (OSError, ValueError, RecursionError):
        return {"status": "invalid_config"}
    if not config:
        return {"status": "not_connected"}
    account = config["account"]
    # Compare the local binding without requesting account_info.read or listing files.
    try:
        if path.exists():
            data = read_store(path)
            if data["schema_version"] != 2:
                return {"status": "invalid_store"}
            if "_sync" in data and data["_sync"]["account"] != account:
                return {"status": "account_mismatch"}
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        return {"status": "invalid_store"}
    try:
        backend = Dropbox(config, read_only=True)
    except ImportError:
        return {"status": "dependency_error"}
    except SyncError:
        return {"status": "credential_error"}
    except OSError:
        return {"status": "network_error"}
    if backend.account != account:
        return {"status": "account_mismatch"}
    try:
        doc, rev = backend.read()
        if doc is None and rev is None:
            return {"status": "missing"}
        if not isinstance(rev, str) or not rev.strip():
            return {"status": "invalid_snapshot"}
        _validate_snapshot(doc)
    except OSError:
        return {"status": "network_error"}
    except (SyncError, ValueError, TypeError, OverflowError, RecursionError):
        return {"status": "invalid_snapshot"}
    except Exception as exc:
        code = getattr(exc, "status_code", None)
        if code in (401, 403):
            return {"status": "credential_error"}
        if code in (408, 429) or isinstance(code, int) and code >= 500:
            return {"status": "network_error"}
        return {"status": "check_failed"}
    notes = sum("journal" in r for r in doc["records"])
    candidates = sum(r.get("auto_state") == "candidate" for r in doc["records"])
    layout={}
    if getattr(backend,'segmented',False) is True and backend.index is not None:
        layout=dict(protocol=3,files=len(backend.index['files']))
    if measure:
        return {"status": "valid", "remote_bytes": backend.downloaded_bytes, **layout,
                "matches_local": path.exists() and entries(data)==entries(doc) and data.get('morning')==doc.get('morning')
                                 and data.get('episodes')==doc.get('episodes') and data.get('dialogue')==doc.get('dialogue')}
    return {"status": "valid", "schema": 2, "remote_rev": rev, **layout,
            "count": len(doc["records"]) - candidates - notes, "candidates": candidates, **({"journal":notes} if notes else {}),
            "tombstones": len(doc["tombstones"])}


def vault():
    import keyring
    from keyring.backends.chainer import ChainerBackend
    backend = keyring.get_keyring()
    choices = backend.backends if isinstance(backend, ChainerBackend) else [backend]
    for item in choices:
        if type(item).__module__ in {"keyring.backends.Windows", "keyring.backends.SecretService",
                                     "keyring.backends.kwallet"}:
            return item
    raise SyncError("请先解锁 Windows 凭据管理器或 Linux Secret Service / KWallet")


def connect(app_key, path, state, browser=False):
    from store import atomic_write, write_lock
    if not re.fullmatch("[A-Za-z0-9_-]+", app_key) or (not browser and not sys.stdin.isatty()):
        raise SyncError("请在本人终端中输入 App key 并授权")
    previous = _binding(path)
    if (previous and previous["app_key"] != app_key) or (
            state and not state["account"].startswith(app_key + "/")):
        raise SyncError("应用不匹配，保留原绑定")
    store = vault()
    if browser:
        import browser_auth
        try:
            result = browser_auth.authorize(app_key, SCOPES)
        except browser_auth.BrowserAuthError as exc:
            raise SyncError(str(exc)) from None
    else:
        import dropbox
        flow = dropbox.DropboxOAuth2FlowNoRedirect(
            app_key, use_pkce=True, token_access_type="offline", scope=SCOPES, timeout=20)
        print("请在浏览器授权个人 App Folder 应用，授权码仅输入本机终端。")
        print(flow.start(), flush=True)
        result = flow.finish(getpass.getpass("Dropbox 授权码（隐藏） ").strip())
    if (not result.refresh_token or not isinstance(result.account_id, str)
            or not re.fullmatch(r"[^/\s]+", result.account_id)):
        raise SyncError("授权未返回离线访问权限")
    account = app_key + "/" + result.account_id
    if (state and state["account"] != account) or (previous and previous["account"] != account):
        raise SyncError("应用或账号不匹配，保留原绑定")
    # Browser/terminal approval can take minutes. Recheck both bindings inside the lock.
    with write_lock(path):
        current = read_store(path).get("_sync")
        if (_binding(path) != previous or (state and not current)
                or (current and current["account"] != account)):
            raise SyncError("授权期间本机绑定发生变化，保留原绑定")
        store.set_password(SERVICE, account, result.refresh_token)
        atomic_write(profile(path), {"app_key": app_key, "account": account, "auto": False})
    return {"status": "connected", "auto": False, "uploaded": False}


class Dropbox:
    segmented = True
    index = None
    rewrite = False
    def __init__(self, config, *, read_only=False):
        import dropbox
        self.sdk = dropbox
        self.account = config["account"]
        try:
            secret = vault().get_password(SERVICE, self.account)
        except ImportError:
            raise
        except Exception:
            # Credential managers can raise platform-specific exceptions with private details.
            raise SyncError("无法读取本机授权，请检查凭据管理器") from None
        if not secret:
            raise SyncError("本机没有相应授权，请重新 connect")
        self.client = dropbox.Dropbox(oauth2_refresh_token=secret, app_key=config["app_key"],
                                      scope=["files.content.read"] if read_only else None,
                                      timeout=8, max_retries_on_error=0, max_retries_on_rate_limit=0)

    def read(self):
        import delta
        return delta.read(self)

    def write(self, doc, rev):
        import delta
        return delta.write(self,doc,rev)

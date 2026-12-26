"""Single owner, single App Folder snapshot. No credentials or old text in merge metadata."""
from copy import deepcopy
import hashlib
import json
import sys
import getpass
import re

from store import validate

REMOTE = "/gpt-chan-v2.json"
SERVICE = "KR-Skills.gpt-chan.Dropbox"
SCOPES = ["files.content.read", "files.content.write"]


class SyncError(Exception):
    """Safe to print: no raw SDK responses, credentials, or private bodies."""


class Changed(Exception):
    pass


def snapshot(data):
    return {k: data[k] for k in ("schema_version", "records", "tombstones")}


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
    return result, conflicts


def _validate_snapshot(doc):
    if (not isinstance(doc, dict) or set(doc) != {"schema_version", "records", "tombstones"}
            or doc.get("schema_version") != 2):
        raise SyncError("远端格式不匹配，未覆盖")
    validate(dict(doc, revision=0))


def _sync_state(doc, account, rev):
    return {"account": account, "rev": rev,
            "base": {k: digest(v) for k, v in entries(doc).items()}}


def restore(data, backend):
    """Seed a fresh v2 store from an existing snapshot. Never create or write remotely."""
    validate(data)
    if data["schema_version"] != 2 or data["records"] or data["tombstones"] or "_sync" in data:
        raise SyncError("仅可恢复到尚未同步过的空白 v2 记忆库")
    doc, rev = backend.read()
    if not isinstance(rev, str) or not rev.strip():
        raise SyncError("未找到带版本号的远端快照，未创建新文件")
    _validate_snapshot(doc)
    restored = deepcopy(doc)
    restored["_sync"] = _sync_state(restored, backend.account, rev)
    validate({**data, **restored})
    data.update(restored)
    return {"status": "restored", "remote_rev": rev, "count": len(data["records"])}


def synchronize(data, backend, resolutions=None, expected=None):
    """Download before conditional upload. Keep the whole batch pending on conflict."""
    validate(data)
    state = data.get("_sync", {})
    if state and state["account"] != backend.account:
        raise SyncError("已绑定其他账户或应用，未上传")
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
        if combined != doc or not rev:
            try:
                rev = backend.write(combined, rev)
            except Changed:
                continue
        data.update(combined)
        data["_sync"] = _sync_state(combined, backend.account, rev)
        return {"status": "synced", "remote_rev": rev, "count": len(data["records"])}
    raise SyncError("远端正在更新，本机修改保持待同步")


def profile(path):
    return path.with_suffix(path.suffix + ".dropbox.json")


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


def connect(app_key, path, state):
    import dropbox
    from store import atomic_write
    if not sys.stdin.isatty() or not re.fullmatch("[A-Za-z0-9_-]+", app_key):
        raise SyncError("请在本人终端中输入 App key 并授权")
    store = vault()
    flow = dropbox.DropboxOAuth2FlowNoRedirect(
        app_key, use_pkce=True, token_access_type="offline", scope=SCOPES, timeout=20)
    print("请在浏览器授权个人 App Folder 应用，授权码仅输入本机终端。")
    print(flow.start(), flush=True)
    result = flow.finish(getpass.getpass("Dropbox 授权码（隐藏） ").strip())
    if not result.refresh_token or not result.account_id:
        raise SyncError("授权未返回离线访问权限")
    account = app_key + "/" + result.account_id
    if state and state["account"] != account:
        raise SyncError("应用或账号不匹配，保留原绑定")
    store.set_password(SERVICE, account, result.refresh_token)
    atomic_write(profile(path), {"app_key": app_key, "account": account, "auto": False})
    return {"status": "connected", "auto": False, "uploaded": False}


class Dropbox:
    def __init__(self, config):
        import dropbox
        self.sdk = dropbox
        self.account = config["account"]
        secret = vault().get_password(SERVICE, self.account)
        if not secret:
            raise SyncError("本机没有相应授权，请重新 connect")
        self.client = dropbox.Dropbox(oauth2_refresh_token=secret, app_key=config["app_key"],
                                      timeout=8, max_retries_on_error=0, max_retries_on_rate_limit=0)

    def read(self):
        try:
            meta, response = self.client.files_download(REMOTE)
        except self.sdk.exceptions.ApiError as e:
            if e.error.is_path() and e.error.get_path().is_not_found():
                return None, None
            raise
        with response:
            if meta.size > 8 * 1024 * 1024:
                raise SyncError("远端快照过大")
            return json.loads(response.content.decode("utf8")), meta.rev

    def write(self, doc, rev):
        mode = self.sdk.files.WriteMode
        payload = json.dumps(doc, ensure_ascii=False).encode()
        if len(payload) > 8 * 1024 * 1024:
            raise SyncError("本地快照过大")
        try:
            return self.client.files_upload(payload, REMOTE, mode=mode.update(rev) if rev else mode.add,
                                            strict_conflict=True, autorename=False, mute=True).rev
        except self.sdk.exceptions.ApiError as e:
            if e.error.is_path() and e.error.get_path().reason.is_conflict():
                raise Changed from None
            raise

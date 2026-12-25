"""Super Productivity desktop transport. Never forward the device token off loopback."""

import http.client
import json
import os
from pathlib import Path
import re
import socket
import sys

HOST = "127.0.0.1"
PORT = 3876
TOKEN_FILE = "local-rest-api-token"


class SPError(Exception):
    def __init__(self, code, hint, status=None):
        super().__init__(hint)
        self.code = code
        self.status = status


def profile_dirs(platform, env, home):
    if env.get("SP_DATA_DIR"):
        folder = Path(env["SP_DATA_DIR"]).expanduser()
        if not folder.is_absolute():
            raise SPError("CONFIG", "SP_DATA_DIR 必须是桌面客户端数据目录的绝对路径")
        return [folder]
    if platform == "win32":
        return [Path(env.get("APPDATA") or home / "AppData/Roaming") / "superProductivity"]
    if platform == "linux":
        roots = [
            Path(env.get("XDG_CONFIG_HOME") or home / ".config"),
            home / ".var/app/com.super_productivity.SuperProductivity/config",
            Path(env.get("SNAP_USER_COMMON") or home / "snap/superproductivity/common") / ".config",
        ]
        return [root / "superProductivity" for root in roots if root.is_absolute()]
    raise SPError("PLATFORM", "需要 Windows 或 Linux 桌面环境")


def read_token():
    try:
        files = {d / TOKEN_FILE for d in profile_dirs(sys.platform, os.environ, Path.home())
                 if (d / TOKEN_FILE).is_file()}
        if len(files) > 1:
            raise SPError("MULTIPLE_PROFILES", "请用 SP_DATA_DIR 指定正在运行的 SP 数据目录")
        if files:
            token = files.pop().read_text(encoding="ascii").strip()
            if token and token.isprintable() and " " not in token:
                return token
    except (OSError, UnicodeError):
        pass
    raise SPError("NO_TOKEN", "检查当前用户的 SP 数据目录与本地 REST API 设置")


def windows_owner():
    # IPv4 TCP_TABLE_OWNER_PID_LISTENER, followed by MIB_TCPROW_OWNER_PID rows.
    import ctypes as ct
    from ctypes import wintypes as wt

    get_table = ct.WinDLL("iphlpapi").GetExtendedTcpTable
    size = wt.DWORD()
    for _ in range(3):
        buf = ct.create_string_buffer(max(size.value, 4))
        size.value = len(buf)
        rc = get_table(buf, ct.byref(size), False, socket.AF_INET, 3, 0)
        if rc == 122:  # ERROR_INSUFFICIENT_BUFFER
            continue
        if rc:
            return False
        break
    else:
        return False
    kernel = ct.WinDLL("kernel32")
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD)]
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    count = wt.DWORD.from_buffer(buf).value
    rows = ((wt.DWORD * 6) * count).from_buffer(buf, 4)
    for _, addr, port, _, _, pid in rows:
        if addr != int.from_bytes(socket.inet_aton(HOST), "little") or socket.ntohs(port & 0xffff) != PORT:
            continue
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            name = ct.create_unicode_buffer(32768)
            length = wt.DWORD(len(name))
            if kernel.QueryFullProcessImageNameW(handle, 0, name, ct.byref(length)):
                return Path(name.value).name.lower() == "super productivity.exe"
        finally:
            kernel.CloseHandle(handle)
    return False


def linux_owner(proc, uid):
    # Match the current user's IPv4 listening socket to an SP executable.
    local = f"{int.from_bytes(socket.inet_aton(HOST), sys.byteorder):08X}:{PORT:04X}"
    sockets = set()
    for line in (proc / "net/tcp").read_text().splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 10 and fields[1] == local and fields[3] == "0A" and fields[7] == str(uid):
            sockets.add(f"socket:[{fields[9]}]")
    if not sockets:
        return False
    for pid in proc.glob("[0-9]*"):
        try:
            exe = (pid / "exe").readlink().name.lower()
            if exe not in {"superproductivity", "super-productivity", "super productivity"}:
                continue
            for fd in (pid / "fd").iterdir():
                try:
                    if os.readlink(fd) in sockets:
                        return True
                except OSError:
                    continue  # Short-lived descriptor
        except OSError:
            continue  # Other user or process already gone
    return False


def check_owner():
    try:
        if sys.platform == "win32" and windows_owner():
            return
        if sys.platform == "linux" and linux_owner(Path("/proc"), os.getuid()):
            return
    except OSError:
        pass
    raise SPError("OWNER", "无法确认 3876 端口由 Super Productivity 监听，未发送凭据")


class Client:
    def __init__(self):
        self.conn = http.client.HTTPConnection(HOST, PORT, timeout=10)
        self.write_attempted = False

    def close(self):
        self.conn.close()

    def request(self, path, method="GET", body=None):
        headers = {"Accept": "application/json"}
        raw = None
        if body is not None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        # http.client connects directly and never follows redirects.
        if self.conn.sock is None:
            self.conn.connect()
            check_owner()
        if path != "/health":
            headers["Authorization"] = "Bearer " + read_token()
        if method != "GET":
            self.write_attempted = True
        self.conn.request(method, path, raw, headers)
        response = self.conn.getresponse()
        data = json.loads(response.read())
        if not isinstance(data, dict):
            raise SPError("RESPONSE", "响应格式异常")
        if response.status not in (200, 201) or data.get("ok") is not True:
            error = data.get("error")
            code = error.get("code") if isinstance(error, dict) else None
            if not isinstance(code, str) or not re.fullmatch("[A-Z0-9_]{1,60}", code):
                code = "HTTP_ERROR"
            hint = {
                401: "核对当前用户和 SP_DATA_DIR，勿粘贴令牌",
                404: "未找到指定资源，请核对 ID、项目及归档状态",
                503: "等待桌面端就绪",
            }.get(response.status, "检查请求参数与客户端版本")
            raise SPError(code, hint, response.status)
        return data.get("data")

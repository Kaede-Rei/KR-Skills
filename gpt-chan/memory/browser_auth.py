"""One short-lived Dropbox PKCE authorization. No token persistence or access logs."""
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import socket
from socketserver import TCPServer
import time
from urllib.parse import parse_qsl, urlsplit
import webbrowser

REDIRECT_URI = "http://localhost:53682/dropbox/complete"
_DONE = "/dropbox/done"


class BrowserAuthError(RuntimeError):
    """Only static, safe messages may reach the terminal or the browser."""


class _Listener(HTTPServer):
    address_family = socket.AF_INET
    allow_reuse_address = os.name != "nt"
    allow_reuse_port = False

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # HTTPServer.server_bind also performs a reverse hostname lookup.
        TCPServer.server_bind(self)

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(min(1.0, self.timeout))
        return conn, addr

    def handle_error(self, request, client_address):
        # Never log a request target, even on a broken pipe.
        pass


class _Return(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.reply(code, "无效的本机请求。")

    def reply(self, code, message, redirect=False):
        body = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if redirect:
            self.send_header("Location", _DONE)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        server = self.server
        endpoint = urlsplit(REDIRECT_URI)
        if self.headers.get_all("Host") != [endpoint.netloc]:
            return self.reply(400, "请使用本机授权网址。")
        if self.path == _DONE and server.finished:
            message = server.failure or "已收到 Dropbox 的授权响应，请返回终端确认保存结果。可关闭本页。"
            self.reply(200, message)
            server.delivered = True
            return
        path, _, query = self.path.partition("?")
        if path != endpoint.path or server.finished:
            return self.reply(404, "本页不可用。")
        try:
            pairs = parse_qsl(query, keep_blank_values=True, strict_parsing=True,
                              max_num_fields=16, errors="strict")
            params = dict(pairs)
            state = params.get("state", "")
            if (len(params) != len(pairs) or not state.isascii()
                    or not compare_digest(state, server.state)
                    or ("code" in params) == ("error" in params)
                    or not (params.get("code") or params.get("error"))):
                raise ValueError
        except ValueError:
            return self.reply(400, "授权请求无效，请使用本次授权链接。")
        # The SDK validates its own session state again before token exchange.
        try:
            result = server.flow.finish(params)
            if "error" in params or not result.refresh_token or not result.account_id:
                raise ValueError
            server.result = result
        except Exception:
            server.failure = ("已取消 Dropbox 授权。" if params.get("error") == "access_denied"
                              else "Dropbox 授权未完成，请检查应用设置和网络后重试。")
        server.finished = True
        server.deadline = time.monotonic() + 2
        self.reply(303, "", redirect=True)


def authorize(app_key, scopes, timeout=240):
    """Return the SDK OAuth2FlowResult. The caller owns account checks and storage."""
    from dropbox import DropboxOAuth2Flow

    try:
        listener = _Listener(("127.0.0.1", urlsplit(REDIRECT_URI).port), _Return)
    except OSError:
        raise BrowserAuthError("本机 Dropbox 回调端口不可用，请检查占用后重试。") from None
    with listener:
        try:
            listener.flow = DropboxOAuth2Flow(
                app_key, REDIRECT_URI, {}, "gpt-chan-dropbox",
                use_pkce=True, token_access_type="offline", scope=list(scopes), timeout=20)
            url = listener.flow.start()
            target = urlsplit(url)
            if (target.scheme, target.netloc, target.path) != ("https", "www.dropbox.com", "/oauth2/authorize"):
                raise ValueError
            listener.state = dict(parse_qsl(target.query))["state"]
            if not listener.state:
                raise ValueError
        except Exception:
            raise BrowserAuthError("无法创建 Dropbox 授权链接。") from None
        listener.finished = listener.delivered = False
        listener.failure = None
        listener.deadline = time.monotonic() + timeout
        print("请在本机浏览器确认 Dropbox 授权。如果没有自动打开，请使用本次链接。", flush=True)
        print(url, flush=True)
        try:
            webbrowser.open(url)
        except Exception:
            pass  # The user can still open the printed URL.
        while not listener.delivered:
            listener.timeout = listener.deadline - time.monotonic()
            if listener.timeout <= 0:
                break
            listener.handle_request()
        if not listener.finished:
            raise BrowserAuthError("Dropbox 授权等待超时，请重新开始。")
        if listener.failure:
            raise BrowserAuthError(listener.failure)
        return listener.result

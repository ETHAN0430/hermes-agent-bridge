import sys, secrets, hashlib, base64, json, time, webbrowser, win32crypt, httpx
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlsplit, parse_qs
import os
from bridge import P

cid, secret = os.environ["FEISHU_APP_ID"], os.environ["FEISHU_APP_SECRET"]
state = secrets.token_urlsafe(32)
ver = secrets.token_urlsafe(48)
redirect = "http://127.0.0.1:18771/callback"
url = "https://accounts.feishu.cn/open-apis/authen/v1/authorize?" + urlencode(
    dict(
        client_id=cid,
        redirect_uri=redirect,
        response_type="code",
        state=state,
        scope="im:chat:read im:message im:message.send_as_user im:message.p2p_msg:get_as_user offline_access",
        code_challenge_method="S256",
        code_challenge=base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest())
        .decode()
        .rstrip("="),
    )
)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        u = urlsplit(self.path)
        q = parse_qs(u.query)
        if self.headers.get("Host") != "127.0.0.1:18771":
            return self.send_error(403)
        if u.path == "/health":
            self.send_response(204)
            self.end_headers()
            return
        if u.path == "/start":
            self.send_response(302)
            self.send_header("Location", url)
            self.end_headers()
            return
        if u.path != "/callback" or q.get("state") != [state]:
            return self.send_error(403)
        self.server.done = True
        msg = "授权未完成"
        if q.get("code"):
            try:
                d = httpx.post(
                    "https://open.feishu.cn/open-apis/authen/v2/oauth/token",
                    json=dict(
                        client_id=cid,
                        client_secret=secret,
                        grant_type="authorization_code",
                        code=q["code"][0],
                        redirect_uri=redirect,
                        code_verifier=ver,
                    ),
                    timeout=18,
                ).json()
                if d.get("access_token"):
                    d["issued_at"] = int(time.time())
                    p = P
                    p.parent.mkdir(exist_ok=True, parents=True)
                    tmp = p.with_suffix(".part")
                    tmp.write_bytes(
                        win32crypt.CryptProtectData(
                            json.dumps(d).encode(), "Hermes Feishu", None, None, None, 1
                        )
                    )
                    tmp.replace(p)
                    msg = "飞书授权成功，可以关闭本页。"
                    self.server.ok = True
                else:
                    print("provider error", d.get("code"), flush=True)
            except Exception as e:
                print(type(e).__name__, flush=True)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(msg.encode())


with HTTPServer(("127.0.0.1", 18771), Handler) as server:
    server.done = server.ok = False
    server.timeout = 2
    end = time.monotonic() + 600
    print("browser", webbrowser.open("http://127.0.0.1:18771/start"), flush=True)
    while not server.done and time.monotonic() < end:
        server.handle_request()
    print("authorized", server.ok)

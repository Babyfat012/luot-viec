"""python3 -m app    mở http://127.0.0.1:8000. Chỉ nghe trên máy này.

Thêm --tailscale để mở từ điện thoại qua `tailscale serve`: chỉ nhận đúng tài khoản Tailscale đang đăng nhập trên máy này."""
import argparse
import json
import sqlite3
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from etl.db import DATA

from .core import App
from .field import FIELDS

STATIC = Path(__file__).with_name("static")
FILES = {"/": ("index.html", "text/html"), "/manifest.json": ("manifest.json", "application/manifest+json"), "/icon-192.png": ("icon-192.png", "image/png"), "/icon-512.png": ("icon-512.png", "image/png")} | {f"/f/{k}.webp": (f"f/{k}.webp", "image/webp") for k in FIELDS}
LOCK = threading.Lock()


def tailscale_owner():
    """(tên máy, tài khoản) của Tailscale trên máy này."""
    d = json.loads(subprocess.run(["tailscale", "status", "--json"], capture_output=True, check=True, timeout=10).stdout)
    return d["Self"]["DNSName"].rstrip(".").lower(), d["User"][str(d["Self"]["UserID"])]["LoginName"]


def allowed(headers, owner):
    """Máy này thì luôn được. Từ xa thì phải qua `tailscale serve`, nó tự ghi tài khoản người gọi vào header và xóa header giả.
    Lỡ bật funnel (mở ra internet) thì header này không có nên vẫn bị chặn."""
    host = (headers.get("Host") or "").rsplit(":", 1)[0].lower()
    if host in ("127.0.0.1", "localhost"):
        return "Tailscale-User-Login" not in headers and "X-Forwarded-For" not in headers
    return bool(owner) and host == owner[0] and headers.get("Tailscale-User-Login") == owner[1]


def route(app, method, path, q, body):
    if method == "GET":
        if path == "/api/me":
            return app.me()
        if path == "/api/explore":
            return app.explore()
        if path == "/api/saved":
            return app.saved()
        if path == "/api/job":
            return app.view(q.get("id", ""))
        if path == "/api/search":
            return app.search(q.get("q", "")[:100], [x for x in q.get("levels", "").split(",") if x], [x for x in q.get("cities", "").split(",") if x], q.get("only", ""), "paid" in q, max(0, int(q.get("offset", 0))))
        return None
    done = {"/api/gu": lambda: app.set_gu(body), "/api/mute": lambda: app.mute(body["key"]), "/api/reset-taste": app.reset_taste, "/api/wipe": app.wipe,
            "/api/import": lambda: app.import_old(body.get("gu"), body.get("marks") or {}), "/api/feed": lambda: None,
            "/api/mark": lambda: app.mark(body["id"], body["state"], body.get("reason"), body.get("note"), body.get("meet"))}.get(path)
    if not done:
        return None
    done()
    return app.feed(body.get("later") or [], body.get("first")) if path == "/api/feed" or body.get("feed") else {"ok": True}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_api("GET")

    def do_POST(self):
        self.handle_api("POST")

    def handle_api(self, method):
        # Kiểm tra Host và buộc POST là JSON còn để trang web lạ không gọi vào được
        if not allowed(self.headers, self.server.owner):
            return self.reply(403, {"error": "không có quyền mở app này"})
        url, body = urlsplit(self.path), {}
        if method == "GET" and url.path in FILES:
            name, kind = FILES[url.path]
            return self.reply(200, (STATIC / name).read_bytes(), kind)
        try:
            if method == "POST":
                if self.headers.get_content_type() != "application/json":
                    return self.reply(415, {"error": "cần JSON"})
                size = int(self.headers.get("Content-Length") or 0)
                if size > 20_000_000:
                    return self.reply(413, {"error": "dữ liệu quá lớn"})
                body = json.loads(self.rfile.read(size) or b"{}")
            with LOCK:
                out = route(self.server.app, method, url.path, dict(parse_qsl(url.query)), body)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            return self.reply(400, {"error": f"yêu cầu không hợp lệ: {e}"})
        except sqlite3.Error as e:
            return self.reply(500, {"error": f"không đọc được dữ liệu: {e}"})
        self.reply(404, {"error": "không tìm thấy"}) if out is None else self.reply(200, out)

    def reply(self, code, data, kind="application/json"):
        data = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind if kind.startswith("image/") else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=86400" if kind.startswith("image/") else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--user-db", default=DATA / "user.db", help="nơi lưu gu và tin đã lưu")
    p.add_argument("--tailscale", action="store_true", help="cho điện thoại của mình mở qua Tailscale")
    a = p.parse_args()
    owner = tailscale_owner() if a.tailscale else None
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    server.owner = owner
    server.app = App(DATA / "jobs.db", a.user_db)
    server.app.refresh()
    print(f"http://127.0.0.1:{a.port}", f"và https://{owner[0]} (cần chạy: sudo tailscale serve --bg {a.port})" if owner else "", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

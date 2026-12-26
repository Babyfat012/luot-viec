"""python3 -m app    mở http://127.0.0.1:8000. Chỉ nghe trên máy này, chưa có đăng nhập nên đừng mở ra mạng."""
import argparse
import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from etl.db import DATA

from .core import App

PAGE = Path(__file__).with_name("index.html")
LOCK = threading.Lock()


def route(app, method, path, q, body):
    if method == "GET":
        if path == "/api/me":
            return app.me()
        if path == "/api/explore":
            return app.explore()
        if path == "/api/saved":
            return app.saved()
        if path == "/api/job":
            return app.full(q.get("id", ""))
        if path == "/api/search":
            return app.search(q.get("q", "")[:100], q.get("level", ""), q.get("city", ""), q.get("only", ""), max(0, int(q.get("offset", 0))))
        return None
    done = {"/api/gu": lambda: app.set_gu(body), "/api/mute": lambda: app.mute(body["key"]), "/api/reset-taste": app.reset_taste, "/api/wipe": app.wipe,
            "/api/import": lambda: app.import_old(body.get("gu"), body.get("marks") or {}), "/api/feed": lambda: None,
            "/api/mark": lambda: app.mark(body["id"], body["state"], body.get("reason"), body.get("note"))}.get(path)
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
        # Chặn trang web khác gọi vào: Host phải là máy này, POST phải là JSON (trình duyệt sẽ chặn JSON từ trang lạ)
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            return self.reply(403, {"error": "chỉ mở được từ máy này"})
        url, body = urlsplit(self.path), {}
        if method == "GET" and url.path == "/":
            return self.reply(200, PAGE.read_bytes(), "text/html")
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
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--user-db", default=DATA / "user.db", help="nơi lưu gu và tin đã lưu")
    a = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    server.app = App(DATA / "jobs.db", a.user_db)
    server.app.refresh()
    print(f"http://127.0.0.1:{a.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

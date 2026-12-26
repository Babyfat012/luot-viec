"""python -m app    mở http://127.0.0.1:8000. Chỉ chạy trên máy cá nhân, không mở ra mạng ngoài."""
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from etl.db import DATA

PAGE = Path(__file__).with_name("index.html")


def jobs(path=DATA / "jobs.db"):
    # Tin ITviec lên trước vì ra mắt với dân tech.
    # ponytail: gửi 1000 tin mới nhất một lần, chuyển sang phân trang khi xếp hạng trên toàn bộ tin
    c = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        rows = c.execute("""SELECT id,title,company,cities,salary_min,salary_max,months_exp,level,skills,posted,expires,text,url,
            sources LIKE '%"itviec"%' AS it FROM jobs
            WHERE expires IS NULL OR expires >= date('now','localtime') 
            ORDER BY it DESC, posted DESC, id LIMIT 1000""").fetchall()
    finally:
        c.close()
    return [{**dict(r), "cities": json.loads(r["cities"]), "skills": json.loads(r["skills"])} for r in rows]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            return self.reply(200, "text/html", PAGE.read_bytes())
        if self.path == "/api/jobs":
            try:
                return self.reply(200, "application/json", json.dumps(jobs(), ensure_ascii=False).encode())
            except sqlite3.Error as e:
                return self.reply(500, "text/plain", f"Không đọc được data/jobs.db: {e}".encode())
        self.reply(404, "text/plain", b"404")

    def reply(self, code, kind, body):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("http://127.0.0.1:8000", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
    except KeyboardInterrupt:
        pass

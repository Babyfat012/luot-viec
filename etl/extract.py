"""E: tải tin mới về tầng raw. Theo robots.txt, mỗi nguồn 1 request/2s, gặp 401/403/429/503 là dừng nguồn đó, không vượt chặn."""
import fcntl
import gzip
import html
import json
import re
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser

from .db import DATA, connect, log, now
from .sources import BOARDS, SITES, board, mask

UA = "Mozilla/5.0 (compatible; job-research/0.1)"
DELAY = 2.0


class Blocked(Exception):
    pass


def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(r, timeout=30) as f:
            d = f.read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429, 503):
            raise Blocked(f"bị chặn: HTTP {e.code}")
        raise
    s = (gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d).decode("utf-8", "replace")
    if "queue full" in s[:600] or "Just a moment" in s[:600]:
        raise Blocked("bị chặn: trang chờ")
    return s


def pack(x):
    return gzip.compress(json.dumps(mask(x), ensure_ascii=False).encode())


def sync(c, site, listed, refetch=False):
    """Đối chiếu danh sách tin đang có của nguồn: thêm tin mới, đánh dấu tin đã gỡ, tin sửa thì tải lại."""
    before = c.execute("SELECT count(*) FROM raw WHERE site=? AND closed_at IS NULL", (site,)).fetchone()[0]
    if not listed or len(listed) < before * 0.5:
        raise ValueError(f"nguồn chỉ còn {len(listed)}/{before} tin, nghi hỏng, không đụng tới DB")
    t = now()
    c.execute("CREATE TEMP TABLE IF NOT EXISTS seen(url TEXT PRIMARY KEY, lastmod TEXT)")
    c.execute("DELETE FROM seen")
    c.executemany("INSERT INTO seen VALUES(?,?)", listed.items())
    if refetch:
        c.execute("UPDATE raw SET status='new' WHERE status='ok' AND EXISTS(SELECT 1 FROM seen s WHERE s.url=raw.url AND s.lastmod>raw.lastmod)")
    c.execute("""INSERT INTO raw(url,site,lastmod,first_seen,last_seen) SELECT url,?,lastmod,?,? FROM seen WHERE true
        ON CONFLICT(url) DO UPDATE SET last_seen=excluded.last_seen, lastmod=excluded.lastmod, closed_at=NULL""", (site, t, t))
    c.execute("UPDATE raw SET closed_at=? WHERE site=? AND closed_at IS NULL AND url NOT IN (SELECT url FROM seen)", (t, site))
    c.commit()


def read_sitemap(xml, pat):
    out = {}
    for b in re.findall(r"<url>(.*?)</url>", xml, re.S):
        u = re.search(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", b)
        if u and pat in u[1]:
            m = re.search(r"<lastmod>\s*([^<\s]+)", b)
            out[html.unescape(u[1])] = m[1] if m else ""
    return out


def crawl(site, limit):
    s, c = SITES[site], connect()
    listed, good, bad, streak, note = {}, 0, 0, 0, "xong"
    try:
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(get(s["robots"]).splitlines())
        listed = read_sitemap(get(s["sitemap"]), s["pat"])
        sync(c, site, listed, s["refetch"])
        todo = [r[0] for r in c.execute("SELECT url FROM raw WHERE site=? AND status='new' AND closed_at IS NULL ORDER BY lastmod DESC, rowid DESC LIMIT ?", (site, limit))]
        print(f"[extract] {site}: {len(listed)} tin đang mở, cần tải {len(todo)}", flush=True)
        for n, u in enumerate(todo, 1):
            if not rp.can_fetch(UA, u):
                continue
            time.sleep(DELAY)
            d = None
            try:
                d = s["parse"](get(u))
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    c.execute("UPDATE raw SET status='gone', closed_at=? WHERE url=?", (now(), u))
                    c.commit()
                    continue
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                print(f"  {site} {type(e).__name__}: {str(e)[:80]} {u}", flush=True)
            if d:
                c.execute("UPDATE raw SET status='ok', fetched_at=?, payload=? WHERE url=?", (now(), pack(d), u))
                c.commit()
                good, streak = good + 1, 0
            else:  # vẫn là 'new', lần sau thử lại
                bad, streak = bad + 1, streak + 1
            if streak >= 20:
                raise ValueError("20 tin liền đọc hỏng, chắc trang đổi giao diện hoặc mất mạng")
            if n % 200 == 0:
                print(f"  {site} {n}/{len(todo)}", flush=True)
    except (Blocked, OSError, ValueError) as e:
        note = f"DỪNG: {type(e).__name__}: {str(e)[:150]}"
    log(c, "extract", site, len(listed), good, bad, note)


def crawl_boards():
    """Tin từ API công ty: mỗi lượt lấy lại hết vì ít. Công ty nào lỗi thì giữ nguyên tin cũ của công ty đó."""
    c = connect()
    for ats, co in BOARDS:
        site = f"ats:{co}"
        try:
            rows = dict(board(ats, co, lambda u: json.loads(get(u))))
            sync(c, site, {u: "" for u in rows})
            c.executemany("UPDATE raw SET status='ok', fetched_at=?, payload=? WHERE url=?", [(now(), pack(d), u) for u, d in rows.items()])
            log(c, "extract", site, len(rows), len(rows), 0, "xong")
        except (Blocked, OSError, ValueError, KeyError, TypeError) as e:
            log(c, "extract", site, 0, 0, 0, f"DỪNG: {type(e).__name__}: {str(e)[:120]}")


def run(sites=None, limit=10**9):
    connect().close()
    with open(DATA / "extract.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("đang có lượt extract khác chạy")
        sites = sites or [*SITES, "ats"]
        ts = [threading.Thread(target=crawl_boards) if s == "ats" else threading.Thread(target=crawl, args=(s, limit)) for s in sites]
        [t.start() for t in ts]
        [t.join() for t in ts]

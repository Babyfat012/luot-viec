"""Phần lõi: đọc bảng jobs, chấm điểm theo gu, tìm kiếm, lưu trạng thái người dùng. Không dính tới HTTP."""
import heapq
import json
import re
import sqlite3
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

from etl.db import text_hash
from etl.transform import fold

from .digest import nice_company, nice_title, sections
from .field import field

STATES = ("skip", "save", "applied", "interview", "offer", "rejected")
REASONS = {"salary": "Lương thấp", "far": "Xa quá", "exp": "Đòi kinh nghiệm cao", "field": "Không đúng ngành", "expired": "Tin hết hạn"}
LEVELS = ("intern", "fresher", "junior", "mid", "senior", "manager")
BIG, REMOTE_CITY, ELSEWHERE = {"Hồ Chí Minh", "Hà Nội", "Đà Nẵng"}, "Từ xa", "Nơi khác"  # hai lựa chọn sau không phải tên tỉnh
REMOTE = re.compile(r"(làm việc|làm) (từ xa|online tại nhà)|remote work|work(ing)? remotely|(fully|100%) remote|remote[- ]first|work from home", re.I)
# Từ quá chung trong tên việc, không nói lên gu
STOP = set("nhan vien chuyen ky su thuc tap sinh truong phong nhom pho giam doc quan ly tuyen gap luong thu nhap trieu upto up to va and or of the for tai ha noi ho chi minh hcm hn da nang "
           "senior junior middle mid fresher intern lead leader manager staff specialist executive engineer developer officer associate co khong kinh nghiem lam viec di ngay sau tet tu den cao cap m f".split())
CARD = "id title company cities salary_min salary_max months_exp level skills posted expires url remote field".split()

USER_SCHEMA = """
CREATE TABLE IF NOT EXISTS marks(id TEXT PRIMARY KEY, state TEXT NOT NULL, reason TEXT, note TEXT NOT NULL DEFAULT '', at REAL NOT NULL, url TEXT, job TEXT NOT NULL, meet TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS prefs(k TEXT PRIMARY KEY, v TEXT NOT NULL);
"""


def finder(skill):
    """Khớp nguyên từ: "Java" không dính "JavaScript". Từ 1-2 chữ (Go, R, AI) phải đúng hoa thường và chỉ dò trong tên việc."""
    return re.compile(rf"(?<![\w+#]){re.escape(skill)}(?![\w+#])", 0 if len(skill) <= 2 else re.I)


def features(j):
    """Đặc điểm của tin dùng để học gu: kỹ năng và các từ có nghĩa trong tên việc."""
    return {"s:" + s.lower() for s in j["skills"]} | {"t:" + w for w in fold(j["title"]).split() if len(w) > 1 and w not in STOP and not w.isdigit()}


def in_place(j, cities):
    here = set(j["cities"])
    return bool(here & cities) or (REMOTE_CITY in cities and j["remote"]) or (ELSEWHERE in cities and bool(here - BIG))


class App:
    # ponytail: giữ mọi tin (không kèm mô tả) trong RAM và chấm điểm lại từ đầu mỗi lần. Ổn với vài chục nghìn tin và một người dùng
    def __init__(self, jobs_db, user_db):
        self.jobs_db, self.version, self.rows, self.by_id, self.hits, self.read_to = Path(jobs_db), None, [], {}, {}, 0
        self.user = sqlite3.connect(user_db, check_same_thread=False)  # server khóa để mỗi lúc một request
        self.user.row_factory = sqlite3.Row
        self.user.executescript(USER_SCHEMA)
        if "meet" not in [r["name"] for r in self.user.execute("PRAGMA table_info(marks)")]:  # user.db tạo trước khi có lịch phỏng vấn
            self.user.execute("ALTER TABLE marks ADD COLUMN meet TEXT NOT NULL DEFAULT ''")

    # --- tin tuyển dụng

    def db(self):
        c = sqlite3.connect(f"{self.jobs_db.resolve().as_uri()}?mode=ro", uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def refresh(self):
        """Nạp lại khi ETL vừa thay bảng jobs."""
        c = self.db()
        try:
            version = c.execute("SELECT max(rowid) FROM runs WHERE stage='load'").fetchone()[0]
            if self.rows and version == self.version:
                return self.learn(c)
            rows = []
            for r in c.execute("SELECT * FROM jobs"):
                j = dict(r)
                body = j.pop("text") or ""
                low, j["hash"] = body.lower(), text_hash(body)
                j["cities"], j["skills"], sources = json.loads(j["cities"]), json.loads(j["skills"]), json.loads(j.pop("sources"))
                j["urls"], j["it"] = {s["url"] for s in sources}, any(s["site"] == "itviec" for s in sources)
                j["remote"] = "remote" in j["title"].lower() or (any(k in low for k in ("remote", "từ xa", "tại nhà", "from home")) and bool(REMOTE.search(low)))
                j["words"] = f"{j['title']} {j['company']}"
                j["find"], j["features"] = f" {fold(' '.join([j['words'], *j['skills']]))}", features(j)
                j["field"] = field(j["title"], j["it"])
                j["title"], j["company"] = nice_title(j["title"]), nice_company(j["company"])  # sau khi đã lập chỉ mục tìm kiếm bằng tên gốc
                rows.append(j)
            self.version, self.rows, self.by_id, self.hits, self.read_to = version, rows, {j["id"]: j for j in rows}, {}, 0
            self.learn(c)
        finally:
            c.close()

    def learn(self, c):
        """Lấy thêm những tin model vừa đọc xong: kỹ năng, cấp bậc, số năm của nó thay cho cái đoán bằng luật. Tin đã đổi nội dung thì bỏ qua."""
        for r in c.execute("SELECT rowid,job_id,text_hash,result FROM llm WHERE rowid>? ORDER BY rowid", (self.read_to,)):
            self.read_to, j, ai = r["rowid"], self.by_id.get(r["job_id"]), json.loads(r["result"])
            if not j or j["hash"] != r["text_hash"]:
                continue
            j["skills"] = ai["skills"] or j["skills"]
            j["level"] = ai["level"]["value"] if ai["level"] else j["level"]
            j["months_exp"] = round(ai["years_min"]["value"] * 12) if ai["years_min"] else j["months_exp"]
            j["find"], j["features"] = f" {fold(' '.join([j['words'], *j['skills']]))}", features(j)
            for s in j["skills"]:
                for k in self.hits:
                    if k.lower() == s.lower():
                        self.hits[k].add(j["id"])

    def open_rows(self):
        self.refresh()
        today = date.today().isoformat()
        return [j for j in self.rows if not j["expires"] or j["expires"] >= today]

    def matching(self, skill):
        """Tập id các tin có kỹ năng này, trong ô kỹ năng, tên việc hoặc mô tả."""
        if skill not in self.hits:
            rx, low = finder(skill), skill.lower()
            ids = {j["id"] for j in self.rows if rx.search(j["title"]) or any(s.lower() == low for s in j["skills"])}
            if len(skill) > 2:
                c = self.db()
                try:
                    ids |= {r[0] for r in c.execute("SELECT id,text FROM jobs") if r[0] not in ids and low in (r[1] or "").lower() and rx.search(r[1])}
                finally:
                    c.close()
            self.hits[skill] = ids
        return self.hits[skill]

    def card(self, j, gu=None):
        gu = gu or self.gu()
        return {k: j[k] for k in CARD} | {"hits": [s for s in gu["skills"] if j["id"] in self.matching(s)]}

    def full(self, id):
        """Một tin đầy đủ. Tin nguồn đã gỡ thì lấy bản đã lưu."""
        self.refresh()
        m = self.user.execute("SELECT * FROM marks WHERE id=?", (id,)).fetchone()
        if j := self.by_id.get(id):
            c = self.db()
            try:
                r = c.execute("SELECT text FROM jobs WHERE id=?", (id,)).fetchone()
            finally:
                c.close()
            out = self.card(j) | {"text": r[0] if r else ""}
        elif m:
            out = {"hits": [], "text": "", "remote": False, "field": "other", **json.loads(m["job"])}
        else:
            return None
        return out | {"state": m and m["state"], "note": m["note"] if m else "", "meet": m["meet"] if m else ""}

    def view(self, id):
        """Cho trang chi tiết: mô tả đã chia phần, kèm bản model đọc nếu có."""
        if j := self.full(id):
            c = self.db()
            try:
                r = c.execute("SELECT result FROM llm WHERE job_id=? AND text_hash=?", (id, text_hash(j["text"]))).fetchone()
            finally:
                c.close()
            return {k: v for k, v in j.items() if k != "text"} | {"sections": sections(j["text"]), "ai": json.loads(r[0]) if r else None}

    # --- gu và điểm

    def pref(self, k, default):
        r = self.user.execute("SELECT v FROM prefs WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def set_pref(self, k, v):
        with self.user:
            self.user.execute("INSERT OR REPLACE INTO prefs VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))

    def gu(self):
        return {"skills": [], "levels": [], "cities": []} | self.pref("gu", {})

    def set_gu(self, gu):
        clean = {k: list(dict.fromkeys(str(x).strip()[:40] for x in gu.get(k) or [] if str(x).strip()))[:40] for k in ("skills", "levels", "cities")}
        self.set_pref("gu", clean)

    def taste(self):
        """Những gì học được từ lưu/bỏ qua, bỏ các ý người dùng đã tắt."""
        muted, since = set(self.pref("muted", [])), self.pref("taste_since", 0)
        w, skipped = Counter(), {}
        for m in self.user.execute("SELECT state,reason,job FROM marks WHERE at>?", (since,)):
            j = json.loads(m["job"])
            if m["state"] != "skip":
                v = 1 if m["state"] == "save" else 1.5
            elif m["reason"] in (None, "field"):
                v = -1 if m["reason"] else -0.3
            else:  # bỏ vì lương, chỗ làm...: không phải vì nội dung công việc
                skipped.setdefault(m["reason"], []).append(j)
                continue
            for f in features(j):
                w[f] += v
        for f in [f for f in w if f in muted]:
            del w[f]
        rules = {}
        pays = [j.get("salary_max") or j.get("salary_min") for j in skipped.get("salary", [])]
        if pays := [p for p in pays if p]:
            rules["salary"] = median(pays)
        if months := [j["months_exp"] for j in skipped.get("exp", []) if j.get("months_exp")]:
            rules["exp"] = median(months)
        if far := {c for j in skipped.get("far", []) for c in j.get("cities") or []}:
            rules["far"] = far
        return w, {k: v for k, v in rules.items() if k not in muted}

    def score(self, j, gu, w, rules):
        hits = [s for s in gu["skills"] if j["id"] in self.matching(s)]
        s = 3 * len(hits) + 2 * sum(bool(finder(h).search(j["title"])) for h in hits)
        if not gu["skills"] and j["it"]:
            s += 2  # chưa khai gì thì cho tin tech lên trước
        s += max(-4, min(4, sum(w[f] for f in j["features"] if f in w) / max(3, len(j["features"])) * 2))
        pay = j["salary_max"] or j["salary_min"]
        s -= 3 * bool("salary" in rules and pay and pay <= rules["salary"])
        s -= 3 * bool("exp" in rules and (j["months_exp"] or 0) >= rules["exp"])
        s -= 3 * bool("far" in rules and j["cities"] and set(j["cities"]) <= rules["far"])
        age = (date.today() - date.fromisoformat(j["posted"])).days if j["posted"] else 15
        return s - min(30, max(0, age)) / 15

    def feed(self, later=(), first=None):
        """5 tin nên xem tiếp theo. later: id các tin đã bấm "Tin sau", xếp xuống cuối. first: tin đang hiện, giữ ở đầu."""
        gu, (w, rules) = self.gu(), self.taste()
        rows = self.open_rows()
        done = self.user.execute("SELECT id,url FROM marks").fetchall()
        ids, urls = {r["id"] for r in done}, {r["url"] for r in done if r["url"]}
        levels, cities, order = set(gu["levels"]), set(gu["cities"]), {x: i + 1 for i, x in enumerate(later)}
        fit = [j for j in rows if j["id"] not in ids and not (urls & j["urls"])
               and (not levels or j["level"] == "unknown" or j["level"] in levels) and (not cities or not j["cities"] or in_place(j, cities))]
        if not fit:
            return {"jobs": [], "total": 0, "open": len(rows)}
        best = heapq.nsmallest(5, fit, key=lambda j: (j["id"] != first, order.get(j["id"], 0), -self.score(j, gu, w, rules), j["id"]))
        return {"jobs": [self.card(j, gu) for j in best], "total": len(fit), "open": len(rows)}

    # --- đánh dấu

    def mark(self, id, state, reason=None, note=None, meet=None):
        """state=None là bỏ đánh dấu. note, meet (giờ phỏng vấn, YYYY-MM-DDTHH:MM) để None là giữ như cũ. Tin được chép lại để còn xem được khi nguồn gỡ."""
        if state is None:
            with self.user:
                self.user.execute("DELETE FROM marks WHERE id=?", (id,))
            return
        if state not in STATES or (reason is not None and reason not in REASONS):
            raise ValueError("trạng thái hoặc lý do không hợp lệ")
        if meet:
            datetime.fromisoformat(meet)
        j = self.full(id)
        if not j:
            raise ValueError("không tìm thấy tin")
        old_note, old_meet = j.pop("note"), j.pop("meet")
        for k in ("state", "hits", *(["text"] if state == "skip" else [])):
            j.pop(k, None)
        with self.user:
            self.user.execute("INSERT OR REPLACE INTO marks VALUES(?,?,?,?,?,?,?,?)",
                              (id, state, reason, str(old_note if note is None else note)[:5000], time.time(), j["url"], json.dumps(j, ensure_ascii=False), str(old_meet if meet is None else meet)))

    def saved(self):
        self.refresh()
        alive = {u for j in self.rows for u in j["urls"]}
        out = []
        for m in self.user.execute("SELECT * FROM marks WHERE state<>'skip'"):
            j = json.loads(m["job"])
            j.pop("text", None)
            out.append({"remote": False, "field": field(j["title"])} | j | {"id": m["id"], "state": m["state"], "note": m["note"], "meet": m["meet"], "gone": m["id"] not in self.by_id and m["url"] not in alive})
        return sorted(out, key=lambda j: (j["expires"] or "9999", j["title"]))

    # --- khám phá

    def search(self, q="", levels=(), cities=(), only="", paid=False, offset=0, limit=30):
        soon = (date.today() + timedelta(days=3)).isoformat()
        test = {"": lambda j: True, "student": lambda j: j["level"] in ("intern", "fresher"), "salary": lambda j: j["salary_min"] or j["salary_max"],
                "remote": lambda j: j["remote"], "soon": lambda j: j["expires"] and j["expires"] <= soon}[only]
        levels, cities = set(levels), set(cities)
        words = [f" {w}" for w in fold(q).split()]  # khớp đầu từ, không cần gõ dấu
        rows = [j for j in self.open_rows() if (not levels or j["level"] in levels) and (not cities or in_place(j, cities)) and (not paid or j["salary_min"] or j["salary_max"]) and test(j) and all(w in j["find"] for w in words)]
        rows.sort(key=lambda j: j["posted"] or "", reverse=True)
        if words:  # khớp ngay trong tên việc lên trước
            rows.sort(key=lambda j: not all(w in f" {fold(j['title'])}" for w in words))
        gu = self.gu()
        states = dict(self.user.execute("SELECT id,state FROM marks").fetchall())
        return {"total": len(rows), "jobs": [self.card(j, gu) | {"state": states.get(j["id"])} for j in rows[offset:offset + limit]]}

    def explore(self):
        return {"sets": {k: self.search(only=k, limit=0)["total"] for k in ("student", "salary", "remote", "soon")}}

    def me(self):
        rows = self.open_rows()
        w, rules = self.taste()
        names = {s.lower(): s for j in rows for s in j["skills"]}
        ideas = [{"key": f, "text": f"Hay lưu việc {names.get(f[2:], f[2:])}"} for f, v in w.most_common(5) if f.startswith("s:") and v >= 2]
        ideas += [{"key": f, "text": f"Ít thích việc {names.get(f[2:], f[2:])}"} for f, v in w.most_common()[:-6:-1] if f.startswith("s:") and v <= -2]
        if "salary" in rules:
            ideas.append({"key": "salary", "text": f"Hạ tin trả từ {rules['salary'] / 1e6:g} triệu trở xuống"})
        if "exp" in rules:
            ideas.append({"key": "exp", "text": f"Hạ tin đòi từ {rules['exp'] / 12:.3g} năm kinh nghiệm"})
        if "far" in rules:
            ideas.append({"key": "far", "text": f"Hạ tin ở {', '.join(sorted(rules['far']))}"})
        return {"new": self.pref("gu", None) is None, "gu": self.gu(), "ideas": ideas, "counts": dict(self.user.execute("SELECT state,count(*) FROM marks GROUP BY 1").fetchall()),
                "options": {"skills": [s for s, _ in Counter(s for j in rows if j["it"] for s in j["skills"]).most_common(16)],
                            "all": [s for s, _ in Counter(s for j in rows for s in j["skills"]).most_common(400)]}}

    def mute(self, key):
        self.set_pref("muted", sorted({*self.pref("muted", []), str(key)[:80]}))

    def reset_taste(self):
        self.set_pref("taste_since", time.time())
        self.set_pref("muted", [])

    def wipe(self):
        with self.user:
            self.user.execute("DELETE FROM marks")
            self.user.execute("DELETE FROM prefs")

    def import_old(self, gu, marks):
        """Chuyển dữ liệu bản đầu (nằm trong trình duyệt) sang đây. Không ghi đè cái đã có."""
        self.refresh()
        if gu and self.pref("gu", None) is None:
            self.set_gu(gu)
        n = 0
        with self.user:
            for id, m in marks.items():
                j = m.get("job") or {k: v for k, v in self.by_id.get(id, {"title": "", "skills": m.get("skills") or []}).items() if k in CARD}
                j = {k: v for k, v in j.items() if k in (*CARD, "text")}
                if m.get("v") in ("save", "skip") and isinstance(j.get("skills"), list):
                    n += self.user.execute("INSERT OR IGNORE INTO marks VALUES(?,?,NULL,'',?,?,?,'')", (id, m["v"], (m.get("at") or 0) / 1000, j.get("url"), json.dumps(j, ensure_ascii=False))).rowcount
        return n

"""T: raw -> stg. Đưa mọi nguồn về cùng một dạng. Dựng lại toàn bộ mỗi lần nên sửa luật là chạy lại được ngay.
ponytail: full rebuild, chuyển sang chỉ xử lý tin mới khi chạy quá vài phút."""
import gzip
import hashlib
import html
import json
import re
import unicodedata
from datetime import datetime, timezone

from .db import connect, log
from .sources import SITES

USD_VND = 26_000  # chỉnh tay khi tỉ giá đổi nhiều
COLS = "url site title company cities salary_min salary_max months_exp level skills industry posted expires text active dedupe_key".split()
CITY = {"ho chi minh": "Hồ Chí Minh", "hcm": "Hồ Chí Minh", "saigon": "Hồ Chí Minh", "sai gon": "Hồ Chí Minh", "ha noi": "Hà Nội", "hanoi": "Hà Nội", "da nang": "Đà Nẵng"}


def fold(s):
    """Bỏ dấu, chữ thường, chỉ giữ chữ và số."""
    s = unicodedata.normalize("NFD", (s or "").lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9+#]+", " ", "".join(ch for ch in s if not unicodedata.combining(ch))).strip()


def text(h):
    h = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html.unescape(h or ""))
    h = re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", lambda m: m[0] if m[0] == "<an>" else " ", h)))
    return re.sub(r"\s*\n\s*", "\n", h).strip()


def city(s):
    f = fold(s)
    return next((v for k, v in CITY.items() if k in f), (s or "").strip())


def salary(lo, hi, cur, unit):
    """Về VND/tháng. Vô lý hoặc không rõ đơn vị thì để trống, không đoán."""
    def one(v):
        try:
            v = float(v or 0)
        except (TypeError, ValueError):
            return None
        v = v * {"VND": 1, "USD": USD_VND}.get((cur or "").upper(), 0) / {"MONTH": 1, "YEAR": 12}.get((unit or "MONTH").upper(), float("inf"))
        return round(v) if 1e6 <= v <= 5e8 else None
    lo, hi = one(lo), one(hi)
    return (hi, lo) if lo and hi and lo > hi else (lo, hi)


def level(title, months, hint=""):
    t = fold(title)
    has = lambda p: re.search(rf"\b(?:{p})\b", t)
    if has("intern|internship|thuc tap|thuc tap sinh|tts"):
        return "intern"
    if has("fresher|trainee|moi tot nghiep"):
        return "fresher"
    t = re.sub(r"\b(product|project|account|community|content|campaign) manager\b", " ", t)  # tên nghề, không phải cấp quản lý
    if has("manager|head|director|giam doc|truong phong|truong nhom|truong bo phan|pho phong|quan ly|lead|leader|cto|ceo|cfo"):
        return "manager"
    if has("senior|sr|principal|cao cap|chuyen gia"):
        return "senior"
    if has("junior|jr"):
        return "junior"
    if has("middle|mid"):
        return "mid"
    if re.search("truong phong|giam doc", fold(hint)):
        return "manager"
    if months is None:
        return "unknown"
    return "junior" if months <= 12 else "mid" if months <= 36 else "senior"


def day(s):
    if isinstance(s, (int, float)):  # Lever trả mili giây
        return datetime.fromtimestamp(s / 1000, timezone.utc).date().isoformat()
    m = re.match(r"\d{4}-\d\d-\d\d", s or "")
    return m[0] if m else None


def first(x):
    return (x[0] if x else {}) if isinstance(x, list) else (x or {})


def from_ld(d):
    places = d.get("jobLocation") or []
    addr = [first(p.get("address")) for p in (places if isinstance(places, list) else [places]) if isinstance(p, dict)]
    sal = first(d.get("baseSalary"))
    v = sal.get("value")
    v = v if isinstance(v, dict) else {"value": v}
    exp, sk, ind = first(d.get("experienceRequirements")), d.get("skills") or [], d.get("industry") or []
    return dict(title=d["title"], company=first(d.get("hiringOrganization")).get("name"),
                cities=[a.get("addressRegion") or a.get("addressLocality") for a in addr if isinstance(a, dict)],
                sal=(v.get("minValue") or v.get("value"), v.get("maxValue") or v.get("value"), sal.get("currency"), v.get("unitText")),
                months=exp.get("monthsOfExperience") if isinstance(exp, dict) else None,
                skills=sk.split(",") if isinstance(sk, str) else sk, industry=ind if isinstance(ind, list) else [ind],
                posted=d.get("datePosted"), expires=d.get("validThrough"), html=d.get("description"))


def from_vnw(d):
    y = d.get("yearsOfExperience")
    return dict(title=d["jobTitle"], company=d.get("companyName"),
                cities=[w.get("cityNameVI") or w.get("cityName") or w.get("address") for w in d.get("workingLocations") or []],
                sal=(d.get("salaryMin"), d.get("salaryMax"), d.get("salaryCurrency"), "MONTH"), months=y * 12 if isinstance(y, (int, float)) and y >= 0 else None,
                skills=[k["skillName"] for k in d.get("skills") or []], industry=[], hint=d.get("jobLevelVI") or "",
                posted=d.get("approvedOn"), expires=d.get("expiredOn"), html=(d.get("jobDescription") or "") + "<p>Yêu cầu</p>" + (d.get("jobRequirement") or ""))


def from_ats(d):
    return dict(title=d["title"], company=d["company"], cities=[d.get("location")], sal=(None,) * 4, months=None, skills=[], industry=[],
                posted=d.get("posted"), expires=None, html=d["html"])


def normalize(url, site, closed, d, today):
    r = (from_ats if site.startswith("ats:") else from_vnw if site == "vietnamworks" else from_ld)(d)
    title, company, body = text(r["title"]), text(r["company"]), text(r["html"])
    if not title or not company or len(body) < 50:
        raise ValueError("thiếu tên, công ty hoặc mô tả")
    try:
        months = int(r["months"]) if r["months"] is not None else None
    except (TypeError, ValueError):
        months = None
    cities = list(dict.fromkeys(city(x) for x in r["cities"] if x))
    lo, hi = salary(*r["sal"])
    exp = day(r["expires"])
    co = re.sub(r"\b(cong ty|cp|co phan|tnhh|mtv|mot thanh vien|tap doan|chi nhanh|company|co ltd|ltd|jsc|corp|corporation|limited|joint stock|vietnam|viet nam|vn)\b", " ", fold(company))
    key = "|".join([" ".join(co.split()) or fold(company), fold(title), ",".join(sorted(fold(x) for x in cities))])
    if site.startswith("ats:"):  # cùng công ty đăng nhiều vị trí trùng tên cho các team khác nhau: chỉ gộp khi mô tả y hệt
        key += "|" + hashlib.sha1(body.encode()).hexdigest()[:8]
    js = lambda x: json.dumps(x, ensure_ascii=False)
    return dict(url=url, site=site, title=title, company=company, cities=js(cities), salary_min=lo, salary_max=hi, months_exp=months,
                level=level(title, months, r.get("hint", "")), skills=js([s.strip() for s in r["skills"] if isinstance(s, str) and s.strip()]),
                industry=js(r["industry"]), posted=day(r["posted"]), expires=exp, text=body, active=int(not closed and (not exp or exp >= today)), dedupe_key=key)


def run(c=None):
    c, today, rows, bad, why = c or connect(), datetime.now().date().isoformat(), [], 0, {}
    for r in c.execute("SELECT url,site,closed_at,payload FROM raw WHERE payload IS NOT NULL"):
        try:
            rows.append(normalize(r["url"], r["site"], r["closed_at"], json.loads(gzip.decompress(r["payload"])), today))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            bad += 1
            why.setdefault(f"{type(e).__name__}: {str(e)[:60]}", r["url"])
    if bad > 0.05 * (len(rows) + bad):
        log(c, "transform", "all", len(rows) + bad, len(rows), bad, f"DỪNG, hỏng quá 5%, giữ stg cũ: {why}"[:400])
        return False
    with c:
        c.execute("DELETE FROM stg")
        c.executemany(f"INSERT INTO stg VALUES({','.join(':' + k for k in COLS)})", rows)
    log(c, "transform", "all", len(rows) + bad, len(rows), bad, f"xong {why or ''}"[:400])
    return True

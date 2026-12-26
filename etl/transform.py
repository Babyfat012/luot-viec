"""T: raw -> stg. Đưa mọi nguồn về cùng một dạng. Dựng lại toàn bộ mỗi lần nên sửa luật là chạy lại được ngay.
ponytail: full rebuild, chuyển sang chỉ xử lý tin mới khi chạy quá vài phút."""
import gzip
import hashlib
import html
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone

from .db import connect, log
from .sources import SITES

USD_VND = 26_000  # chỉnh tay khi tỉ giá đổi nhiều
COLS = "url site title company cities salary_min salary_max months_exp level skills industry posted expires text active dedupe_key".split()
PROVINCES = """An Giang,Bà Rịa - Vũng Tàu,Bạc Liêu,Bắc Giang,Bắc Kạn,Bắc Ninh,Bến Tre,Bình Dương,Bình Định,Bình Phước,Bình Thuận,Cà Mau,Cao Bằng,Cần Thơ,Đà Nẵng,Đắk Lắk,Đắk Nông,
Điện Biên,Đồng Nai,Đồng Tháp,Gia Lai,Hà Giang,Hà Nam,Hà Nội,Hà Tĩnh,Hải Dương,Hải Phòng,Hậu Giang,Hòa Bình,Hồ Chí Minh,Hưng Yên,Khánh Hòa,Kiên Giang,Kon Tum,Lai Châu,Lạng Sơn,Lào Cai,
Lâm Đồng,Long An,Nam Định,Nghệ An,Ninh Bình,Ninh Thuận,Phú Thọ,Phú Yên,Quảng Bình,Quảng Nam,Quảng Ngãi,Quảng Ninh,Quảng Trị,Sóc Trăng,Sơn La,Tây Ninh,Thái Bình,Thái Nguyên,Thanh Hóa,
Thừa Thiên Huế,Tiền Giang,Trà Vinh,Tuyên Quang,Vĩnh Long,Vĩnh Phúc,Yên Bái""".replace("\n", "").split(",")


def fold(s):
    """Bỏ dấu, chữ thường, chỉ giữ chữ và số."""
    s = unicodedata.normalize("NFD", (s or "").lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9+#]+", " ", "".join(ch for ch in s if not unicodedata.combining(ch))).strip()


def text(h):
    h = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", html.unescape(h or ""))
    h = re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", lambda m: m[0] if m[0] == "<an>" else " ", h)))
    return re.sub(r"\s*\n\s*", "\n", h).strip()


CITY = {fold(p): p for p in PROVINCES} | {"hcm": "Hồ Chí Minh", "hcmc": "Hồ Chí Minh", "tphcm": "Hồ Chí Minh", "saigon": "Hồ Chí Minh", "sai gon": "Hồ Chí Minh", "hanoi": "Hà Nội", "danang": "Đà Nẵng",
                                          "hue": "Thừa Thiên Huế", "vung tau": "Bà Rịa - Vũng Tàu", "ba ria": "Bà Rịa - Vũng Tàu", "dak lak": "Đắk Lắk", "dac lac": "Đắk Lắk"}


def city(s):
    """Tên tỉnh theo danh sách 63 tỉnh thành (các nguồn vẫn dùng tên cũ). Không nhận ra ("Khác", "Vietnam") thì None."""
    f = f" {fold(s)} "
    return next((v for k, v in CITY.items() if f" {k} " in f), None) or ("Hồ Chí Minh" if re.search(r" quan \d", f) else None)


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


YEARS = re.compile(r"(?<![\d.,/])(\d{1,2})(?:[.,]\d)?\s*\+?\s*(?:(?:-|–|—|~|to|đến)\s*\d{1,2}\s*\+?\s*)?-?\s*(?:năm|years?|yrs)\b", re.I)
EXP = re.compile(r"kinh nghiệm|experience", re.I)
NOT_REQUIRED = re.compile(r"(?:công ty|đơn vị|company).{0,120}(?:đã có|với|hơn|with|over)\s+\d|ưu tiên|prefer|advantage|nice to have|a plus|lợi thế", re.I)


def months_in(body):
    """Số tháng kinh nghiệm đòi hỏi, đọc từ mô tả: dòng đầu tiên có số năm đứng gần chữ kinh nghiệm, lấy cận dưới."""
    for line in body.split("\n"):
        if NOT_REQUIRED.search(line):
            continue
        ys = [int(m[1]) for m in YEARS.finditer(line) if EXP.search(line[max(0, m.start() - 60):m.end() + 80])]
        ys = [y for y in ys if y <= 15]  # "hơn 20 năm kinh nghiệm" là công ty tự giới thiệu
        if ys:
            return max(ys) * 12
    return None


def level(title, months, hint=""):
    """Tin nhận nhiều cấp ("Middle/Senior") thì lấy cấp thấp nhất."""
    t = fold(title)
    has = lambda p: re.search(rf"\b(?:{p})\b", t)
    if has("intern|internship|thuc tap|thuc tap sinh|tts"):
        return "intern"
    if has("fresher|trainee|moi tot nghiep|moi ra truong"):
        return "fresher"
    # Tên nghề, không phải cấp quản lý
    t = re.sub(r"\b(product|project|program|account|community|content|campaign) manager\b|\bquan ly (du an|san pham)\b|\b(tro ly|thu ky|assistant to|secretary to)\b.*\b(giam doc|director|ceo)\b", " ", t)
    if has("nhan vien|chuyen vien|ky su|chuyen gia"):
        t = re.sub(r"\b(quan ly|giam sat)\b", " ", t)
    if has("manager|head|director|giam doc|truong phong|truong nhom|truong bo phan|truong trung tam|truong ca|to truong|ke toan truong|pho phong|quan ly|giam sat|supervisor|chief|cto|ceo|cfo"):
        return "manager"
    if has("junior|jr"):
        return "junior"
    if has("middle|mid"):
        return "mid"
    if has("senior|sr|principal|cao cap|chuyen gia|architect|staff (software|engineer|data|machine)"):
        return "senior"
    if has("lead|leader") or re.search("truong phong|giam doc", fold(hint)):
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


ITVIEC_MONTHS = {37: 36, 61: 60}  # ITviec chỉ ghi mức 10/37/61, tức dưới 3 năm, từ 3 năm, từ 5 năm. Mức 10 không nói lên số cụ thể


def itviec_order(body):
    """Đưa phần quảng cáo "Top 3 Reasons To Join Us" xuống cuối để mở tin ra là thấy công việc."""
    m = re.match(r"(Top 3 Reasons To Join Us\n?.*?)\nThe Job\n(.*)", body, re.S)
    return f"{m[2]}\n{m[1]}" if m and m[1].strip() != "Top 3 Reasons To Join Us" else m[2] if m else body


def normalize(url, site, closed, d, today):
    r = (from_ats if site.startswith("ats:") else from_vnw if site == "vietnamworks" else from_ld)(d)
    title, company, body = text(r["title"]), text(r["company"]), text(r["html"])
    if not title or not company or len(body) < 50:
        raise ValueError("thiếu tên, công ty hoặc mô tả")
    try:
        months = int(r["months"]) if r["months"] is not None else None
    except (TypeError, ValueError):
        months = None
    if site == "itviec":
        body = itviec_order(body)
        bucket = months
        months = months_in(body)
        months = ITVIEC_MONTHS.get(bucket) if months is None else months
    elif months is None:
        months = months_in(body)
    cities = list(dict.fromkeys(filter(None, map(city, r["cities"]))))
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


WORD = re.compile(r"[\w+#][\w+#.&/-]*")
VAGUE = {"giao tiếp", "communication", "kinh doanh", "giải quyết vấn đề", "nhân sự", "governance", "fresher accepted", "effective communication", "interpersonal skills", "it communication/translation"}


def words(s):
    return [w.rstrip("./-&") for w in WORD.findall(s.lower())]


def vocabulary(rows):
    """Kỹ năng mà ITviec, VietnamWorks đã gắn cho ít nhất 3 tin: {cụm từ: cách viết hay gặp nhất}."""
    seen = {}
    for r in rows:
        for s in json.loads(r["skills"]):
            seen.setdefault(tuple(words(s)), Counter())[s] += 1
    return {k: n.most_common(1)[0][0] for k, n in seen.items() if k and len(k) <= 4 and n.total() >= 3 and " ".join(k) not in VAGUE}


def find_skills(title, body, vocab, limit=12):
    """Dò cụm từ có trong vocab. Từ 1-2 chữ cái (Go, R, AI, QA) chỉ nhận trong tên việc và phải đúng hoa thường."""
    out = {}
    for part, is_title in ((title, True), (body, False)):
        ws, raw = words(part), set(WORD.findall(part))
        for i in range(len(ws)):
            for n in (4, 3, 2, 1):
                s = vocab.get(tuple(ws[i:i + n]))
                if s and (len(s) > 2 or (is_title and s in raw)):
                    out.setdefault(s)
    return list(out)[:limit]


def run(c=None):
    c, today, rows, bad, why = c or connect(), datetime.now().date().isoformat(), [], 0, {}
    for r in c.execute("SELECT url,site,closed_at,payload FROM raw WHERE payload IS NOT NULL"):
        try:
            rows.append(normalize(r["url"], r["site"], r["closed_at"], json.loads(gzip.decompress(r["payload"])), today))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            bad += 1
            why.setdefault(f"{type(e).__name__}: {str(e)[:60]}", r["url"])
    vocab = vocabulary(rows)
    for r in rows:
        if r["skills"] == "[]":
            r["skills"] = json.dumps(find_skills(r["title"], r["text"], vocab), ensure_ascii=False)
    if bad > 0.05 * (len(rows) + bad):
        log(c, "transform", "all", len(rows) + bad, len(rows), bad, f"DỪNG, hỏng quá 5%, giữ stg cũ: {why}"[:400])
        return False
    with c:
        c.execute("DELETE FROM stg")
        c.executemany(f"INSERT INTO stg VALUES({','.join(':' + k for k in COLS)})", rows)
    log(c, "transform", "all", len(rows) + bad, len(rows), bad, f"xong {why or ''}"[:400])
    return True

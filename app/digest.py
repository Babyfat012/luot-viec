"""Cắt mô tả công việc thành các phần (làm gì, cần gì, được gì) và rút 3 ý ngắn cho thẻ. Chỉ dùng luật, không bịa thêm chữ."""
import re

HEADS = [
    ("need", r"yêu cầu( công việc| ứng viên| khác| chung)?|your skills and experience|(job |key |minimum |basic )?(requirements?|qualifications?)|what (you'?ll|you will|we) need|what you bring|who you are|tiêu chuẩn.{0,20}|"
             r"what we'?re looking for|what essential skills.{0,20}|about you|(kỹ năng|trình độ).{0,25}|the must-haves?|must[- ]haves?"),
    ("perk", r"(các )?(quyền lợi|phúc lợi|chế độ).{0,30}|why you'?ll love working here|(our )?benefits.{0,20}|(what )?we offer|what you'?ll get|life at .{2,20}|perks.{0,20}|top 3 reasons to join us|lý do.{0,30}|thời gian làm việc.{0,20}"),
    ("job", r"mô tả( công việc)?|(the |about the )?(job|role)( description)?|(job |key |main |core |your )?(responsibilities|duties)( and duties)?|what you'?ll do|what you will do|(nhiệm vụ|trách nhiệm|công việc).{0,20}|"
            r"the critical tasks.{0,30}|the day-to-day.{0,20}|get to know the role"),
    ("firm", r"(about (us|the team|the company|grab.{0,20})|company description|giới thiệu.{0,20}|về chúng tôi|who we are|get to know (the|our) team)"),
]
HEADS = [(k, re.compile(rf"(?:{p})", re.I)) for k, p in HEADS]
MARK = re.compile(r"^[\u2460-\u2473\s\-–—•*+·●▪■◆✓✔➤►○o/\u200b\uf0b7]*(?:(?:\d{1,2}|[a-zA-Z]|[IVX]{1,4})[.)]\s+)?[\s\-–•*+]*(?=\S)")
FLUFF = re.compile(r"\b(là (một |đơn vị|công ty|tập đoàn|thương hiệu)|thành lập|founded|is a (global|leading)|we are (a|one|the)|we're (a|one|the)|our (mission|company)|leading|hàng đầu|equal opportunity|trao đổi (thêm|cụ thể)|"
                   r"<an>|địa (điểm|chỉ)|làm việc tại|báo cáo( trực tiếp)? cho|report(s|ing)? to|seeking|looking for|đang tìm|cần tuyển|join (us|our))\b|^(at \w+, we|today, we|join |life at |we['’]re |at the heart of)|forefront", re.I)


def clean(line):
    return MARK.sub("", line, count=1).strip() if re.search(r"\w", line) else ""


def sections(text):
    """[(loại, [dòng])] theo thứ tự làm gì, cần gì, được gì, công ty. Dòng trước mục đầu tiên tính là "làm gì"."""
    out, now = {"job": [], "need": [], "perk": [], "firm": []}, "job"
    for line in (text or "").split("\n"):
        line = clean(line)
        if not line:
            continue
        head = line.strip(" :.-–*[]()").strip()
        kind = next((k for k, rx in HEADS if len(head) <= 60 and rx.fullmatch(head)), None)
        if kind:
            now = kind
        else:
            out[now] += split_long(line)
    return [(k, v) for k, v in out.items() if v]


ACRONYMS = set("IT AI ML BA QA QC QS HR HSE EHS PR SEO SEM KPI ERP SAP CRM SQL PHP API AWS GCP CNC PLC BIM MEP MEPF CAD F&B R&D B2B B2C KCN HCM HN TPHCM TP VIP CSKH TMĐT XNK KCS VP USD VND TNHH TMCP MB UI UX UI/UX II III IV".split())
LEGAL = re.compile(r"^(?:(?:tổng )?công ty|cty)\s+(?:(?:tnhh|cổ phần|cp|trách nhiệm hữu hạn|một thành viên|mtv|1tv|hai thành viên|2tv)\s+)*+(?=\S)|[\s,]+(?:co\.?,?\s*ltd|company limited|corporation|joint stock company|jsc|ltd|inc)\.?$", re.I)


def calm(s):
    """CHỮ HOA TOÀN BỘ thành Chữ Hoa Đầu Từ, giữ nguyên từ viết tắt quen thuộc và từ có số."""
    letters = [ch for ch in s if ch.isalpha()]
    if len(letters) < 8 or sum(ch.isupper() for ch in letters) < 0.8 * len(letters):
        return s
    return re.sub(r"[^\s()\[\],–]+", lambda m: m[0] if m[0].strip(".:") in ACRONYMS or re.search(r"\d", m[0]) else m[0][:1] + m[0][1:].lower(), s)


def nice_title(s):
    """Bỏ mã tin và câu mời gọi ở hai đầu tên việc. Bỏ xong mà gần như không còn gì thì giữ nguyên."""
    t = re.sub(r"^\s*(?:\[[^\]]{1,25}\]\s*[-–:]?\s*)+|\s*\((?:id ?)?\w*\d{4,}\w*\)\s*$", "", s, flags=re.I).strip(" -–|")
    return calm(t if len(t) >= 5 else s)


def nice_company(s):
    t = LEGAL.sub("", LEGAL.sub("", s.strip())).strip(" -–,.")
    return calm(t if len(t) >= 2 and t.lower() not in ("tnhh", "cổ phần", "cp") else s)


def split_long(line, limit=200):
    """Đoạn văn dài thì tách theo câu cho dễ lướt mắt."""
    return [line] if len(line) <= limit else [x.strip() for x in re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-ỸĐ])", line) if x.strip()]


def shorten(s, n=120):
    """Rút về một ý trọn vẹn: cắt ở ranh giới câu hoặc vế, chỉ thêm "…" khi không còn chỗ cắt nào."""
    s = s.strip(" ;,.")
    if len(s) <= n:
        return s
    cut = s[:n]
    if (i := cut.rfind("(")) > n * 0.3 and ")" not in cut[i:]:  # đừng cắt giữa ngoặc
        return cut[:i].rstrip(" ,;")
    stop = max(cut.rfind(x) for x in (". ", "; ", ", ", " – ", " - ", ": "))
    return cut[:stop].rstrip(" ,;:") if stop > n * 0.35 else cut[:cut.rfind(" ")].rstrip(" ,;") + "…"


def gist(text, n=3):
    """Các việc chính, lấy nguyên văn từ mô tả. Bỏ tiêu đề con, lời giới thiệu công ty; không đủ thì lấy phần yêu cầu."""
    parts, whole, cut = dict(sections(text)), [], []
    for s in parts.get("job", []) + parts.get("need", []):
        if 25 <= len(s) <= 400 and not s.endswith(":") and not FLUFF.search(s) and not s.isupper():
            s = shorten(s)
            s = s[0].upper() + s[1:]
            if len(s) >= 20 and s not in whole:
                (cut if s.endswith("…") else whole).append(s)
    return (whole + cut)[:n]  # ý trọn vẹn trước, ý bị cắt chỉ dùng khi thiếu

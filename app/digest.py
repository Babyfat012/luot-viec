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
MARK = re.compile(r"^[\s\-–—•*+·●▪■◆✓✔➤►○o/\u200b\uf0b7]*(?:(?:\d{1,2}|[a-zA-Z]|[IVX]{1,4})[.)]\s+)?[\s\-–•*+]*(?=\S)")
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
            out[now].append(line)
    return [(k, v) for k, v in out.items() if v]


def shorten(s, n=105):
    s = s.strip(" ;,.")
    if len(s) <= n:
        return s
    if (i := s.rfind("(", 0, n)) > n * 0.4 and ")" not in s[i:n]:  # đừng cắt giữa ngoặc
        return s[:i].rstrip(" ,;")
    cut = s[:n]
    stop = max(cut.rfind(x) for x in (". ", "; ", ", ", " ("))
    return cut[:stop] if stop > n * 0.5 else cut[:cut.rfind(" ")].rstrip(" ,;") + "…"


def gist(text, n=3):
    """Các việc chính, lấy nguyên văn từ mô tả. Bỏ tiêu đề con, lời giới thiệu công ty; không đủ thì lấy phần yêu cầu."""
    parts, out = dict(sections(text)), []
    for lines in (parts.get("job", []), parts.get("need", [])):
        for s in lines:
            if 25 <= len(s) <= 400 and not s.endswith(":") and not FLUFF.search(s) and not s.isupper():
                s = shorten(s)
                if s not in out:
                    out.append(s[0].upper() + s[1:])
            if len(out) == n:
                return out
    return out

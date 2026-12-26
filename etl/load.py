"""L: stg -> jobs. Gộp tin trùng giữa các nguồn, kiểm tra chất lượng, rồi thay cả bảng trong một transaction."""
import hashlib
import json
from itertools import groupby

from .db import connect, log

KEEP = "title company cities salary_min salary_max months_exp level skills industry posted expires text url".split()


def merge(group):
    """Tin mới nhất làm gốc; chỗ nào nó trống thì lấy từ bản trùng."""
    group = sorted(group, key=lambda r: r["posted"] or "", reverse=True)
    out = {k: group[0][k] for k in KEEP}
    for r in group[1:]:
        if out["salary_min"] is None and out["salary_max"] is None:
            out["salary_min"], out["salary_max"] = r["salary_min"], r["salary_max"]
        if out["months_exp"] is None:
            out["months_exp"] = r["months_exp"]
        for k in ("skills", "industry"):
            if out[k] == "[]":
                out[k] = r[k]
        if out["level"] == "unknown":
            out["level"] = r["level"]
    out["id"] = hashlib.sha1(group[0]["dedupe_key"].encode()).hexdigest()[:16]
    out["sources"] = json.dumps([{"site": r["site"], "url": r["url"]} for r in group], ensure_ascii=False)
    return out


def problems(rows, before):
    n, out = len(rows), []
    if not n:
        return ["không có tin nào"]
    if n < before * 0.5:
        out.append(f"số tin tụt từ {before} xuống {n}")
    if any(r["salary_min"] and r["salary_max"] and r["salary_min"] > r["salary_max"] for r in rows):
        out.append("lương min lớn hơn max")
    if sum(not json.loads(r["cities"]) for r in rows) > 0.1 * n:
        out.append("hơn 10% tin không có nơi làm")
    return out


def run(c=None):
    c = c or connect()
    stg = [dict(r) for r in c.execute("SELECT * FROM stg WHERE active=1 ORDER BY dedupe_key")]
    rows = [merge(list(g)) for _, g in groupby(stg, key=lambda r: r["dedupe_key"])]
    bad = problems(rows, c.execute("SELECT count(*) FROM jobs").fetchone()[0])
    if bad:
        log(c, "load", "all", len(stg), 0, len(bad), "DỪNG, giữ bảng jobs cũ: " + "; ".join(bad))
        return False
    with c:
        c.execute("DELETE FROM jobs")
        cols = ["id", *KEEP, "sources"]
        c.executemany(f"INSERT INTO jobs({','.join(cols)}) VALUES({','.join(':' + k for k in cols)})", rows)
    log(c, "load", "all", len(stg), len(rows), 0, f"xong, gộp {len(stg) - len(rows)} tin trùng")
    return True

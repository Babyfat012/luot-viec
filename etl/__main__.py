"""python -m etl run | extract | transform | load | report    [--sites jobsgo,ats] [--limit N]"""
import argparse
import sys

from . import extract, load, transform
from .db import connect


def report():
    c = connect()
    print("raw :", [tuple(r) for r in c.execute("SELECT CASE WHEN site LIKE 'ats:%' THEN 'ats' ELSE site END s, count(*), sum(status='ok'), sum(closed_at IS NOT NULL) FROM raw GROUP BY s")], "(nguồn, tổng, đã tải, đã đóng)")
    n = c.execute("SELECT count(*) FROM jobs").fetchone()[0]
    print("jobs:", n)
    if n:
        r = c.execute("SELECT avg(salary_min IS NOT NULL OR salary_max IS NOT NULL), avg(months_exp IS NOT NULL), avg(skills<>'[]'), avg(industry<>'[]') FROM jobs").fetchone()
        print("  có dữ liệu: lương {:.0%}, kinh nghiệm {:.0%}, kỹ năng {:.0%}, ngành {:.0%}".format(*r))
        print("  cấp bậc:", dict(tuple(r) for r in c.execute("SELECT level,count(*) FROM jobs GROUP BY 1 ORDER BY 2 DESC")))
    for r in c.execute("SELECT * FROM runs ORDER BY rowid DESC LIMIT 8"):
        print("  ", *r)


p = argparse.ArgumentParser(description=__doc__)
p.add_argument("stage", choices=["run", "extract", "transform", "load", "report"])
p.add_argument("--sites", type=lambda s: s.split(","))
p.add_argument("--limit", type=int, default=10**9)
a = p.parse_args()
ok = True
if a.stage in ("run", "extract"):
    ok = extract.run(a.sites, a.limit)  # một nguồn lỗi vẫn xử lý tiếp phần đã tải, rồi thoát mã 1 ở cuối
if a.stage in ("run", "transform") and not transform.run():
    sys.exit(1)
if a.stage in ("run", "load") and not load.run():
    sys.exit(1)
if a.stage in ("run", "report"):
    report()
sys.exit(0 if ok else 1)

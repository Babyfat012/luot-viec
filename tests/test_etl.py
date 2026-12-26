import fcntl
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from etl import db, extract, load, transform
from etl.sources import json_ld, mask, vnw

LD = {"@type": "JobPosting", "title": "Kỹ sư AI (Python)", "hiringOrganization": {"name": "Công Ty TNHH ABC"},
      "jobLocation": [{"address": {"addressRegion": "TP Hồ Chí Minh"}}], "baseSalary": {"currency": "USD", "value": {"minValue": 1000, "maxValue": 2000, "unitText": "MONTH"}},
      "experienceRequirements": {"monthsOfExperience": 24}, "datePosted": "2026-12-01", "validThrough": "2099-01-01", "description": "<p>Làm model.</p>" * 10}


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.c = db.connect(self.d.name + "/t.db")

    def tearDown(self):
        self.c.close()
        self.d.cleanup()

    def put(self, site, urls, payload):
        extract.sync(self.c, site, {u: "" for u in urls})
        self.c.executemany("UPDATE raw SET status='ok', payload=? WHERE url=?", [(extract.pack(payload), u) for u in urls])

    def test_kinh_nghiem_va_cap_bac(self):
        for body, want in [("Có từ 1–2 năm kinh nghiệm kế toán", 12), ("At least 8 years of experience, including 3 years in IT", 96), ("3+ years’ experience", 36),
                           ("Hơn 20 năm kinh nghiệm trong ngành", None), ("12 ngày phép năm", None), ("Ưu tiên 2 năm kinh nghiệm", None),
                           ("Công ty XYZ đã có 9 năm kinh nghiệm\n- Từ 1 năm kinh nghiệm", 12)]:
            self.assertEqual(transform.months_in(body), want, body)
        for title, want in [("Trợ Lý Giám Đốc Marketing", "mid"), ("Kế Toán Trưởng", "manager"), ("Middle/Senior Java", "mid"), ("Senior/Lead Backend", "senior"),
                            ("Project Manager", "mid"), ("Sales Manager", "manager"), ("Nhân viên phòng quản lý sản xuất", "mid"), ("Staff Software Engineer", "senior")]:
            self.assertEqual(transform.level(title, 24), want, title)

    def test_noi_lam(self):
        got = [transform.city(x) for x in ("VN - Ho Chi Minh City", "HCMC", "Quận 10", "Tỉnh Bến Tre", "Khác", "Vietnam")]
        self.assertEqual(got, ["Hồ Chí Minh"] * 3 + ["Bến Tre", None, None])

    def test_do_ky_nang(self):
        vocab = transform.vocabulary([{"skills": json.dumps(["Go", "Machine Learning", "C++", "Giao tiếp"])}] * 3)
        self.assertEqual(transform.find_skills("Go Developer", "Làm machine learning với C++.", vocab), ["Go", "Machine Learning", "C++"])
        self.assertEqual(transform.find_skills("Thợ gỗ", "let's go, giao tiếp tốt", vocab), [])

    def test_nguon_loi_thi_bao_loi(self):
        with mock.patch.object(extract, "DATA", Path(self.d.name)), mock.patch.object(extract, "connect", lambda: db.connect(self.d.name + "/t.db")):
            with mock.patch.object(extract, "get", side_effect=extract.Blocked("HTTP 503")):
                self.assertFalse(extract.run(["itviec"]))
            with open(Path(self.d.name) / "extract-jobsgo.lock", "w") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                with self.assertRaises(SystemExit):
                    extract.run(["jobsgo"])

    def test_parse(self):
        self.assertEqual(json_ld(f'<script type="application/ld+json">{json.dumps(LD)}</script>')["title"], LD["title"])
        flight = 'a:x\n4b:T9,<p>Độ</p>5:{"jobTitle":"QA","isSalaryVisible":false,"salaryMin":900,"jobDescription":"$4b","contactEmail":"a@b.vn"}'
        got = vnw(f"self.__next_f.push([1,{json.dumps(flight)}])")
        self.assertEqual(got["jobTitle"], "QA")
        self.assertTrue(got["jobDescription"].startswith("<p>Đ"))
        self.assertNotIn("salaryMin", got)
        self.assertNotIn("contactEmail", got)
        self.assertEqual(mask({"a": ["gọi 0912 345 678, x@y.vn", 84000000000]}), {"a": ["gọi <an>, <an>", 84000000000]})

    def test_rules(self):
        self.assertEqual(transform.salary(1000, 2000, "USD", "MONTH"), (26_000_000, 52_000_000))
        self.assertEqual(transform.salary(20e6, 10e6, "VND", None), (10_000_000, 20_000_000))
        self.assertEqual(transform.salary(50_000, 0, "VND", "HOUR"), (None, None))
        self.assertEqual([transform.level(*x) for x in [("Thực tập sinh AI", None), ("Senior Dev", 0), ("Trưởng phòng", None), ("Dev", 24), ("Dev", None), ("Internal Auditor", 60), ("Senior Product Manager", None), ("Product Manager", None), ("Middle AI Engineer", None)]],
                         ["intern", "senior", "manager", "mid", "unknown", "senior", "senior", "unknown", "mid"])

    def test_end_to_end(self):
        self.put("jobsgo", ["u1", "u2"], LD)
        self.put("itviec", ["u3"], {**LD, "title": "KỸ SƯ AI - Python", "baseSalary": None, "datePosted": "2026-12-20"})
        self.assertTrue(transform.run(self.c) and load.run(self.c))
        r = self.c.execute("SELECT * FROM jobs").fetchall()
        self.assertEqual(len(r), 1)  # 3 tin trùng gộp thành 1
        self.assertEqual((r[0]["url"], r[0]["salary_max"], json.loads(r[0]["cities"]), len(json.loads(r[0]["sources"]))), ("u3", 52_000_000, ["Hồ Chí Minh"], 3))

    def test_guards(self):
        self.put("jobsgo", [f"u{i}" for i in range(10)], LD)
        with self.assertRaises(ValueError):  # sitemap hỏng không được đóng hàng loạt
            extract.sync(self.c, "jobsgo", {"u1": ""})
        extract.sync(self.c, "jobsgo", {f"u{i}": "" for i in range(9)})
        self.assertEqual(self.c.execute("SELECT count(*) FROM raw WHERE closed_at IS NOT NULL").fetchone()[0], 1)
        self.assertEqual(load.problems([{"salary_min": 1, "salary_max": 2, "cities": '["x"]'}], 10), ["số tin tụt từ 10 xuống 1"])


if __name__ == "__main__":
    unittest.main()

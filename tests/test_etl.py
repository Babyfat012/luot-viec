import json
import tempfile
import unittest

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

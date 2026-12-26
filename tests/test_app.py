import json
import tempfile
import unittest

from app.core import App, finder
from etl import db

BASE = dict(company="ABC", cities=["Hà Nội"], salary_min=None, salary_max=None, months_exp=12, level="junior", skills=[], industry="[]", posted="2026-12-20", expires="2099-01-01", text="Mô tả")


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.c = db.connect(self.d.name + "/jobs.db")
        self.a = App(self.d.name + "/jobs.db", self.d.name + "/user.db")

    def tearDown(self):
        self.a.user.close()
        self.c.close()
        self.d.cleanup()

    def put(self, **jobs):
        """Thay bảng jobs như bước load của ETL."""
        self.c.execute("DELETE FROM jobs")
        for id, over in jobs.items():
            j = BASE | {"title": id} | over | {"id": id, "url": f"https://x/{over.get('url', id)}"}
            j["sources"] = json.dumps([{"site": "vietnamworks", "url": j["url"]}])
            j["cities"], j["skills"] = json.dumps(j["cities"]), json.dumps(j["skills"])
            self.c.execute(f"INSERT INTO jobs({','.join(j)}) VALUES({','.join(':' + k for k in j)})", j)
        self.c.execute("INSERT INTO runs(stage) VALUES('load')")
        self.c.commit()

    def order(self):
        out, later = [], []
        while (j := self.a.feed(later)["job"]) and j["id"] not in later:
            later.append(j["id"])
            out.append(j["id"])
        return out

    def test_loc_va_xep_hang(self):
        self.put(cu={"expires": "2000-01-01"}, xa={"cities": ["Hà Nam"]}, sep={"level": "manager"}, khongro={"level": "unknown", "cities": []}, py={"text": "Cần Python."}, thuong={})
        self.a.set_gu({"skills": ["Python"], "levels": ["junior"], "cities": ["Hà Nội"]})
        self.assertEqual(self.order(), ["py", "khongro", "thuong"])
        self.assertEqual(self.a.feed()["job"]["hits"], ["Python"])

    def test_hoc_gu(self):
        self.put(a={"skills": ["Java"]}, b={"skills": ["Java"]}, c={"skills": ["Excel"]}, d={"skills": ["Excel"]})
        self.a.mark("c", "save")
        self.assertEqual(self.order()[0], "d")
        self.a.mark("c", None)
        self.a.mark("a", "save")
        self.assertEqual(self.order()[0], "b")
        self.a.reset_taste()
        self.assertFalse(self.a.taste()[0])

    def test_ly_do_bo_qua(self):
        self.put(a={"salary_max": 5_000_000}, b={"salary_max": 5_000_000}, c={"salary_max": 20_000_000}, d={})
        self.a.mark("a", "skip", "salary")
        self.assertEqual(self.order(), ["c", "d", "b"])
        self.a.mute("salary")
        self.assertEqual(self.order(), ["b", "c", "d"])
        with self.assertRaises(ValueError):
            self.a.mark("b", "skip", "bịa")

    def test_tin_bi_go_van_xem_duoc(self):
        self.put(a={"text": "Nội dung gốc"}, b={})
        self.a.mark("a", "applied", note="gọi thứ 2")
        self.put(b={})
        self.assertEqual([(j["id"], j["gone"], j["note"]) for j in self.a.saved()], [("a", True, "gọi thứ 2")])
        self.assertEqual(self.a.full("a")["text"], "Nội dung gốc")
        self.put(a2={"url": "a"}, b={})  # đổi id sau khi sửa luật gộp trùng: vẫn nhận ra nhờ url
        self.assertFalse(self.a.saved()[0]["gone"])
        self.assertEqual(self.order(), ["b"])

    def test_tim_khong_dau(self):
        self.put(a={"title": "Kế toán trưởng"}, b={"title": "Lập trình viên", "skills": ["Kế toán"]}, c={"title": "Go dev"})
        self.assertEqual([j["id"] for j in self.a.search("ke toan")["jobs"]], ["a", "b"])
        self.assertEqual(self.a.search("oan")["total"], 0)

    def test_chuyen_du_lieu_cu(self):
        self.put(a={}, b={})
        old = {"a": {"v": "save", "at": 1000, "job": {"title": "a", "skills": [], "url": "https://x/a", "expires": None}}, "b": {"v": "skip", "at": 1000, "skills": ["Java"]}, "z": {"v": "hack"}}
        self.assertEqual(self.a.import_old({"skills": ["SQL"]}, old), 2)
        self.assertEqual(self.a.import_old({"skills": ["Java"]}, old), 0)
        self.assertEqual(self.a.gu()["skills"], ["SQL"])
        self.assertIsNone(self.a.feed()["job"])

    def test_khop_ky_nang(self):
        for skill, s, want in [("Java", "JavaScript", 0), ("C", "C# dev", 0), ("Go", "go home", 0), ("Go", "Go dev", 1), ("C++", "C++ dev", 1), (".NET", ".NET dev", 1), ("python", "biết Python.", 1)]:
            self.assertEqual(bool(finder(skill).search(s)), bool(want), (skill, s))

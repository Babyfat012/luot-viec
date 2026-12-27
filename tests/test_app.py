import json
import tempfile
import unittest

from app.__main__ import STATIC, allowed
from app.core import App, finder
from app.digest import nice_company, nice_title, sections
from app.field import FIELDS, field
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
        while (js := self.a.feed(later)["jobs"]) and js[0]["id"] not in later:
            later.append(js[0]["id"])
            out.append(js[0]["id"])
        return out

    def test_loc_va_xep_hang(self):
        self.put(cu={"expires": "2000-01-01"}, xa={"cities": ["Hà Nam"]}, sep={"level": "manager"}, khongro={"level": "unknown", "cities": []}, py={"text": "Cần Python."}, thuong={})
        self.a.set_gu({"skills": ["Python"], "levels": ["junior"], "cities": ["Hà Nội"]})
        self.assertEqual(self.order(), ["py", "khongro", "thuong"])
        self.assertEqual(self.a.feed()["jobs"][0]["hits"], ["Python"])

    def test_hoc_gu(self):
        self.put(a={"skills": ["Java"]}, b={"skills": ["Java"]}, c={"skills": ["Excel"]}, d={"skills": ["Excel"]})
        self.a.mark("c", "save")
        self.assertEqual(self.order()[0], "d")
        self.a.mark("c", None)
        self.a.mark("a", "save")
        self.assertEqual(self.order()[0], "b")
        self.a.reset_taste()
        self.assertFalse(self.a.taste()[0])

    def test_ban_model_doc(self):
        self.put(a={"skills": ["engineer"], "level": "unknown", "text": "Cần dbt"}, b={"text": "Mới"})
        self.a.feed()
        ai = {"summary": "Làm dữ liệu.", "must": [], "nice": [], "skills": ["dbt"], "level": {"value": "senior", "quote": "x"}, "years_min": {"value": 1.5, "quote": "x"}, "watch_out": []}
        for id, text in (("a", "Cần dbt"), ("b", "Bản cũ")):  # b đã đổi nội dung sau khi model đọc
            self.c.execute("INSERT INTO llm VALUES(?,?,'m','',?)", (id, db.text_hash(text), json.dumps(ai)))
        self.c.commit()
        jobs = {j["id"]: j for j in self.a.feed()["jobs"]}
        self.assertEqual((jobs["a"]["skills"], jobs["a"]["level"], jobs["a"]["months_exp"]), (["dbt"], "senior", 18))
        self.assertEqual((jobs["b"]["skills"], jobs["b"]["level"]), ([], "junior"))
        self.assertEqual(self.a.search("dbt")["total"], 1)
        self.assertEqual(self.a.view("a")["ai"]["summary"], "Làm dữ liệu.")
        self.assertIsNone(self.a.view("b")["ai"])
        self.a.mark("a", "save")
        self.assertNotIn("ai", self.a.full("a"))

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
        self.assertEqual(self.a.feed()["jobs"], [])

    def test_ai_duoc_vao(self):
        me, host = ("may.ts.net", "toi@x.vn"), {"Host": "may.ts.net"}
        login = "Tailscale-User-Login"
        for headers, owner, want in [({"Host": "127.0.0.1:8000"}, None, 1), (host | {login: me[1]}, me, 1), (host | {login: "khac@x.vn"}, me, 0), (host, me, 0), (host | {login: me[1]}, None, 0),
                                     ({"Host": "evil.com", login: me[1]}, me, 0), ({"Host": "localhost", login: "khac@x.vn"}, me, 0), ({}, me, 0)]:
            self.assertEqual(allowed(headers, owner), bool(want), (headers, owner))

    def test_ten_de_doc(self):
        for s, want in [("NHÂN VIÊN KINH DOANH B2B", "Nhân Viên Kinh Doanh B2B"), ("[HCM936] Kế Toán Công Nợ", "Kế Toán Công Nợ"), ("Giám đốc Chi nhánh (2026TD457673)", "Giám đốc Chi nhánh"),
                        ("QA QC", "QA QC"), ("[Intern]", "[Intern]"), ("Senior .NET Developer", "Senior .NET Developer")]:
            self.assertEqual(nice_title(s), want)
        for s, want in [("Công ty Cổ phần Satori Holding", "Satori Holding"), ("CÔNG TY TNHH LE VICTOIRE", "Le Victoire"), ("Sunjin Vina Co., Ltd", "Sunjin Vina"), ("Grab", "Grab"), ("Công ty TNHH", "Công ty TNHH")]:
            self.assertEqual(nice_company(s), want)

    def test_nganh(self):
        for t, want in [("Senior Java Developer (AI)", "software"), ("Data Engineer SQL, Python", "data"), ("Nhân Viên Kinh Doanh Thiết Bị Công Nghiệp", "sales"), ("Kế Toán Xây Dựng", "finance"),
                        ("Tư Vấn Tài Chính", "finance"), ("Trợ Lý Kiểm Toán", "finance"), ("Trình Dược Viên", "health"), ("Kỹ Sư Xây Dựng", "building"), ("CEO", "other")]:
            self.assertEqual(field(t), want, t)
        self.assertEqual(field("QA Leader", it=True), "software")
        for k in FIELDS:
            self.assertTrue((STATIC / f"f/{k}.webp").is_file(), k)

    def test_noi_lam(self):
        self.put(hcm={"cities": ["Hồ Chí Minh"]}, xa={"title": "Remote dev"}, khac={"cities": ["Hà Nam"]}, hai={"cities": ["Hà Nội", "Hà Nam"]})
        ids = lambda *c: {j["id"] for j in self.a.search(cities=c)["jobs"]}
        self.assertEqual([ids("Hồ Chí Minh"), ids("Từ xa"), ids("Nơi khác")], [{"hcm"}, {"xa"}, {"khac", "hai"}])
        self.a.set_gu({"cities": ["Từ xa"]})
        self.assertEqual(self.order(), ["xa"])

    def test_lich_phong_van(self):
        self.put(a={})
        self.a.mark("a", "interview", meet="2026-12-31T14:00", note="mang CV")
        self.a.mark("a", "offer")
        self.assertEqual([(j["meet"], j["note"], j["field"]) for j in self.a.saved()], [("2026-12-31T14:00", "mang CV", "other")])
        with self.assertRaises(ValueError):
            self.a.mark("a", "interview", meet="mai")

    def test_nang_cap_user_db(self):
        import sqlite3
        p = self.d.name + "/old.db"
        c = sqlite3.connect(p)
        c.execute("CREATE TABLE marks(id TEXT PRIMARY KEY, state TEXT NOT NULL, reason TEXT, note TEXT NOT NULL DEFAULT '', at REAL NOT NULL, url TEXT, job TEXT NOT NULL)")
        c.execute("INSERT INTO marks VALUES('z','save',NULL,'nhớ gọi',1,'u',?)", (json.dumps({"title": "Kế toán", "company": "X", "cities": [], "skills": [], "expires": None, "url": "u"}),))
        c.commit()
        c.close()
        a = App(self.d.name + "/jobs.db", p)
        self.assertEqual([(j["note"], j["meet"], j["field"]) for j in a.saved()], [("nhớ gọi", "", "finance")])
        a.mark("z", "applied")
        self.assertEqual(a.saved()[0]["state"], "applied")
        a.user.close()

    def test_giu_tin_dang_hien(self):
        self.put(a={"skills": ["Java"]}, b={}, c={}, d={})
        self.a.set_gu({"skills": ["Java"]})
        self.assertEqual([j["id"] for j in self.a.feed(first="c")["jobs"]], ["c", "a", "b", "d"])

    def test_chia_phan(self):
        text = """Công ty ABC là đơn vị hàng đầu về phần mềm tại Việt Nam
Mô tả công việc:
- Xây dựng API cho hệ thống thanh toán
NHIỆM VỤ CHÍNH CỦA VỊ TRÍ NÀY LÀ:
• Viết test và tài liệu cho các dịch vụ (gồm cả dịch vụ cũ
Yêu cầu công việc
1. Có 2 năm kinh nghiệm Python trở lên
Quyền lợi được hưởng
Thưởng tháng 13"""
        parts = dict(sections(text))
        self.assertEqual(parts["need"], ["Có 2 năm kinh nghiệm Python trở lên"])
        self.assertEqual(parts["perk"], ["Thưởng tháng 13"])
        self.assertEqual(sections(""), [])

    def test_khop_ky_nang(self):
        for skill, s, want in [("Java", "JavaScript", 0), ("C", "C# dev", 0), ("Go", "go home", 0), ("Go", "Go dev", 1), ("C++", "C++ dev", 1), (".NET", ".NET dev", 1), ("python", "biết Python.", 1)]:
            self.assertEqual(bool(finder(skill).search(s)), bool(want), (skill, s))

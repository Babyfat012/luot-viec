import tempfile
import unittest

from app.__main__ import jobs
from etl import db


class T(unittest.TestCase):
    def test_an_tin_het_han(self):
        with tempfile.TemporaryDirectory() as d:
            c = db.connect(d + "/t.db")
            c.executemany("INSERT INTO jobs(id,cities,skills,expires,posted) VALUES(?,'[\"Hà Nội\"]','[]',?,?)",
                          [("cu", "2000-01-01", "2026-01-03"), ("con", "2099-01-01", "2026-01-01"), ("khong-ro", None, "2026-01-02")])
            c.commit()
            got = jobs(d + "/t.db")
            c.close()
        self.assertEqual([j["id"] for j in got], ["khong-ro", "con"])
        self.assertEqual(got[0]["cities"], ["Hà Nội"])

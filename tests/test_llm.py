import json
import unittest

from etl.llm import check, parse, pick_sample, years_ok

BODY = "Tối thiểu 3 năm\n kinh nghiệm ReactJS.\nLàm việc thứ 7 cách tuần. Ưu tiên biết Docker."


def answer(**kw):
    return {"summary": "Viết giao diện web.", "must": [], "nice": [], "skills": [], "level": None, "years_min": None, "watch_out": []} | kw


class LLM(unittest.TestCase):
    def test_quote_must_be_in_the_job(self):
        out, dropped = check(answer(
            must=[{"text": "3 năm ReactJS", "quote": "Tối thiểu 3 năm kinh nghiệm ReactJS."}, {"text": "Biết Go", "quote": "Thành thạo Go"}, {"text": "không trích"}, "hỏng"],
            watch_out=[{"kind": "lich", "text": "Làm thứ 7", "quote": "Làm việc thứ 7 cách tuần"}, {"kind": "khác", "text": "Áp lực", "quote": "Làm việc thứ 7"}, {"kind": "tien", "text": "Phải cọc", "quote": "đặt cọc 2 triệu"}]), "Frontend Dev", BODY)
        self.assertEqual([x["text"] for x in out["must"]], ["3 năm ReactJS"])  # khác xuống dòng vẫn khớp
        self.assertEqual([x["text"] for x in out["watch_out"]], ["Làm thứ 7"])
        self.assertEqual(len(dropped), 4)

    def test_years_level_skills(self):
        q = "Tối thiểu 3 năm"
        self.assertEqual(check(answer(years_min={"value": 3, "quote": q}), "x", BODY)[0]["years_min"]["value"], 3)
        self.assertIsNone(check(answer(years_min={"value": 5, "quote": q}), "x", BODY)[0]["years_min"])
        self.assertTrue(years_ok(0.5, "ít nhất 6 tháng") and years_ok(1.5, "1,5 năm") and years_ok(0, "không cần kinh nghiệm"))
        self.assertEqual(check(answer(level={"value": "junior", "quote": "Junior Dev"}), "Junior Dev", BODY)[0]["level"]["value"], "junior")
        self.assertIsNone(check(answer(level={"value": "boss", "quote": "Junior Dev"}), "Junior Dev", BODY)[0]["level"])
        self.assertEqual(check(answer(skills=["React JS", "Docker", "Kafka"]), "x", BODY)[0]["skills"], ["React JS", "Docker"])

    def test_bad_answers_are_asked_again(self):
        self.assertEqual(parse('<think>{"a"}</think>```json\n{"summary": "x"}\n```'), {"summary": "x"})
        for bad in ("", "写 giao diện", None):
            with self.assertRaises(ValueError):
                check(answer(summary=bad), "x", BODY)

    def test_sample_covers_sources(self):
        rows = [{"id": i, "level": lv, "sources": json.dumps([{"site": s}])} for i, (s, lv) in enumerate([("a", "mid")] * 50 + [("b", "mid"), ("b", "senior"), ("ats:grab", "mid")])]
        self.assertEqual(sorted(json.loads(r["sources"])[0]["site"] for r in pick_sample(rows, 5)), ["a", "a", "ats:grab", "b", "b"])


if __name__ == "__main__":
    unittest.main()

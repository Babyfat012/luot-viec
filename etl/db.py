"""Một file SQLite, 3 tầng: raw (nguyên bản) -> stg (đã chuẩn hóa) -> jobs (đã gộp trùng, app đọc bảng này)."""
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
SCHEMA = """
CREATE TABLE IF NOT EXISTS raw(
  url TEXT PRIMARY KEY, site TEXT NOT NULL, lastmod TEXT, first_seen TEXT, last_seen TEXT, closed_at TEXT,
  status TEXT NOT NULL DEFAULT 'new', fetched_at TEXT, payload BLOB);
CREATE INDEX IF NOT EXISTS raw_todo ON raw(site, status, closed_at);
CREATE TABLE IF NOT EXISTS stg(
  url TEXT PRIMARY KEY, site TEXT, title TEXT, company TEXT, cities TEXT, salary_min INT, salary_max INT, months_exp INT,
  level TEXT, skills TEXT, industry TEXT, posted TEXT, expires TEXT, text TEXT, active INT, dedupe_key TEXT);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, title TEXT, company TEXT, cities TEXT, salary_min INT, salary_max INT, months_exp INT, level TEXT,
  skills TEXT, industry TEXT, posted TEXT, expires TEXT, text TEXT, url TEXT, sources TEXT);
CREATE TABLE IF NOT EXISTS llm(job_id TEXT PRIMARY KEY, text_hash TEXT NOT NULL, model TEXT NOT NULL, at TEXT NOT NULL, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs(at TEXT, stage TEXT, site TEXT, listed INT, good INT, bad INT, note TEXT);
"""


def text_hash(text):
    """Để biết tin đã đổi nội dung từ lần model đọc."""
    return hashlib.sha1((text or "").encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None):
    DATA.mkdir(exist_ok=True)
    c = sqlite3.connect(path or DATA / "jobs.db", timeout=60)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    return c


def log(c, stage, site, listed, good, bad, note):
    c.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?)", (now(), stage, site, listed, good, bad, note))
    c.commit()
    print(f"[{stage}] {site}: {listed} vào, {good} được, {bad} hỏng, {note}", flush=True)

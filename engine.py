"""Local-first job ledger. No live submission transport."""
from profile import normalize_skill
import sqlite3
import json
from pathlib import Path
from contextlib import closing
from urllib.parse import urlsplit, urlunsplit

CONFIG = json.loads(Path(__file__).with_name("config.json").read_text())
def canonical(url):
    u = urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
        raise ValueError("Expected public job URL")
    return urlunsplit((u.scheme.lower(), u.netloc.lower(), u.path.rstrip("/") or "/", u.query, ""))

def match(skills, required):
    normalize = lambda xs: {normalize_skill(x) for x in xs if x.strip()}
    required = normalize(required)
    return len(normalize(skills) & required) / len(required) if required else None

class Ledger:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
              job_key TEXT PRIMARY KEY, url TEXT NOT NULL, company TEXT NOT NULL,
              title TEXT NOT NULL, required TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS claims (
              job_key TEXT PRIMARY KEY REFERENCES jobs(job_key),
              agent TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'reserved',
              created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS runs (
              id INTEGER PRIMARY KEY, agent TEXT NOT NULL, status TEXT NOT NULL,
              created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            """)
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def add_job(self, key, url, company, title, required):
        if not all(x.strip() for x in (key, company, title)):
            raise ValueError("Missing job identity")
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO jobs VALUES (?,?,?,?,?) ON CONFLICT(job_key) DO NOTHING",
                       (key, canonical(url), company, title, json.dumps(required)))
    def claim(self, key, agent, skills):
        if agent not in CONFIG["agents"]:
            raise ValueError("Unknown agent")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT required FROM jobs WHERE job_key=?", (key,)).fetchone()
            if not row:
                raise ValueError("Unknown job")
            score = match(skills, json.loads(row[0]))
            if score is None or score < CONFIG["minimum_skill_match"]:
                return False
            return db.execute("INSERT INTO claims(job_key,agent) VALUES (?,?) ON CONFLICT(job_key) DO NOTHING",
                              (key, agent)).rowcount == 1
    def record_run(self, agent, status):
        if agent not in CONFIG["agents"]:
            raise ValueError("Unknown agent")
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO runs(agent,status) VALUES (?,?)", (agent,status))

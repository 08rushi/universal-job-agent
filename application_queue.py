"""Persistent local queue; reservations are not submissions."""
import json
from contextlib import closing
from datetime import datetime, timezone, timedelta
from engine import Ledger, CONFIG, canonical
from screening import identity, screen
from discovery.identity import aliases

class ApplicationQueue:
    def __init__(self,path):
        self.ledger=Ledger(path)
        with closing(self.ledger.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS application_queue (
                job_key TEXT PRIMARY KEY, url TEXT UNIQUE NOT NULL,
                payload TEXT NOT NULL, priority INTEGER NOT NULL,
                score REAL NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
                agent TEXT, allocation_day TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS vacancy_aliases(
                alias TEXT PRIMARY KEY, job_key TEXT NOT NULL REFERENCES application_queue(job_key)
                ON DELETE CASCADE)""")
            db.execute("CREATE INDEX IF NOT EXISTS alias_owner ON vacancy_aliases(job_key)")
            for key, raw in db.execute("""SELECT job_key,payload FROM application_queue q
                    WHERE NOT EXISTS(SELECT 1 FROM vacancy_aliases a WHERE a.job_key=q.job_key)"""):
                db.executemany("INSERT OR IGNORE INTO vacancy_aliases VALUES(?,?)",
                               [(name, key) for name in aliases(json.loads(raw))])

    @staticmethod
    def current_review(db, job):
        if "snapshot" not in job:
            return True
        row = db.execute("SELECT payload FROM vacancy_snapshots WHERE id=? AND current=1",
                         (job["snapshot"],)).fetchone()
        if not row:
            return False
        from vacancy_review import Reviews, apply_review
        return job == apply_review(json.loads(row[0]), job["snapshot"], Reviews.latest(db, job["snapshot"]))

    def enqueue(self,job,profile,*,group_aliases=()):
        result=screen(profile,job)
        if not result["eligible"]:
            return False
        key=identity(job)
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            names = aliases(job).union(group_aliases)
            if not self.current_review(db, job):
                return False
            owners = set()
            for name in names:
                row = db.execute("SELECT job_key FROM vacancy_aliases WHERE alias=?", (name,)).fetchone()
                if row:
                    owners.add(row[0])
            if owners:
                # A new mirror may add previously unseen identifiers to a known job.
                # Prefer an existing reservation over any still-queued copies.
                fixed = {owner for owner in owners if db.execute(
                    "SELECT state FROM application_queue WHERE job_key=?", (owner,)
                ).fetchone()[0] != "queued"}
                owner = min(fixed) if fixed else (key if key in owners else min(owners))
                for duplicate in owners - fixed - {owner}:
                    db.execute("UPDATE vacancy_aliases SET job_key=? WHERE job_key=?", (owner, duplicate))
                    db.execute("DELETE FROM application_queue WHERE job_key=? AND state='queued'", (duplicate,))
                db.executemany("INSERT OR IGNORE INTO vacancy_aliases VALUES(?,?)", [(n, owner) for n in names])
                return False
            if db.execute("SELECT 1 FROM claims JOIN jobs USING(job_key) WHERE job_key=? OR url=?",(key,canonical(job["url"]))).fetchone():
                return False
            inserted = db.execute("INSERT OR IGNORE INTO application_queue(job_key,url,payload,priority,score) VALUES(?,?,?,?,?)",
                (key,canonical(job["url"]),json.dumps(job),result["priority"],result["skill_score"])).rowcount
            if inserted:
                db.executemany("INSERT INTO vacancy_aliases VALUES(?,?)", [(n, key) for n in names])
            return bool(inserted)

    def allocate(self,agent,profile,*,daily_capacity=None,current=None):
        if agent not in CONFIG["agents"]:
            raise ValueError("Unknown agent")
        capacity=CONFIG["daily_target_per_agent"] if daily_capacity is None else daily_capacity
        if type(capacity) is not int or capacity<0:
            raise ValueError("Invalid daily capacity")
        day=datetime.now(timezone(timedelta(hours=5,minutes=30))).date().isoformat()
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count=db.execute("SELECT count(*) FROM application_queue WHERE agent=? AND allocation_day=?",(agent,day)).fetchone()[0]
            if count>=capacity:
                return None
            rows=db.execute("SELECT job_key,payload FROM application_queue WHERE state='queued' ORDER BY priority,score DESC,job_key").fetchall()
            for key,payload in rows:
                if current is not None and key not in current:
                    continue
                job=json.loads(payload)
                if current is not None and current[key] != job.get("snapshot"):
                    continue
                if not self.current_review(db, job) or not screen(profile,job)["eligible"]:
                    continue
                if db.execute("SELECT 1 FROM claims JOIN jobs USING(job_key) WHERE job_key=? OR url=?",(key,canonical(job["url"]))).fetchone():
                    continue
                db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,?,?,?)",(key,canonical(job["url"]),job["company"],job["title"],json.dumps(job["required_skills"])))
                db.execute("INSERT INTO claims(job_key,agent) VALUES(?,?)",(key,agent))
                db.execute("UPDATE application_queue SET state='reserved',agent=?,allocation_day=? WHERE job_key=?",(agent,day,key))
                return {"job_key":key,"job":job,"agent":agent,"state":"reserved"}
            return None
    def summary(self):
        with closing(self.ledger.connect()) as db:
            return [{"state":s,"agent":a,"count":n} for s,a,n in db.execute("SELECT state,agent,count(*) FROM application_queue GROUP BY state,agent")]

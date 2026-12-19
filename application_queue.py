"""Persistent local queue; reservations are not submissions."""
import json
from contextlib import closing
from datetime import datetime, timezone, timedelta
from engine import Ledger, CONFIG, canonical
from screening import identity, screen

class ApplicationQueue:
    def __init__(self,path):
        self.ledger=Ledger(path)
        with closing(self.ledger.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS application_queue (
                job_key TEXT PRIMARY KEY, url TEXT UNIQUE NOT NULL,
                payload TEXT NOT NULL, priority INTEGER NOT NULL,
                score REAL NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
                agent TEXT, allocation_day TEXT)""")
    def enqueue(self,job,profile):
        result=screen(profile,job)
        if not result["eligible"]:
            return False
        key=identity(job)
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM claims JOIN jobs USING(job_key) WHERE job_key=? OR url=?",(key,canonical(job["url"]))).fetchone():
                return False
            return db.execute("INSERT OR IGNORE INTO application_queue(job_key,url,payload,priority,score) VALUES(?,?,?,?,?)",
                (key,canonical(job["url"]),json.dumps(job),result["priority"],result["skill_score"])).rowcount==1
    def allocate(self,agent,profile,*,daily_capacity=None):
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
                job=json.loads(payload)
                if not screen(profile,job)["eligible"]:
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

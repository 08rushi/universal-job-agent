"""Candidate-operated handoff, with durable ownership and explicit attestation."""
import json
from pathlib import Path
from hashlib import sha256
from contextlib import closing
from execution import Execution
from screening import screen
from portals.permissions import permission
from portals.form_plan import plan

class Assisted:
    def __init__(self,path):
        self.ledger=Execution(path).queue.ledger
        with closing(self.ledger.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS assisted_attempts(
                job_key TEXT PRIMARY KEY REFERENCES jobs(job_key),
                agent TEXT NOT NULL, state TEXT NOT NULL,
                evidence_hash TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    def prepare(self,key,agent,profile,answers,resume,fields):
        with closing(self.ledger.connect()) as db:
            row=db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
        if not row or row[2]!=agent or row[1] not in ("reserved","prepared"):
            raise ValueError("Owned reservation required")
        job=json.loads(row[0])
        if not screen(profile,job)["eligible"]:
            raise ValueError("Job not eligible")
        policy=permission(job["url"])
        if policy["mode"]!="assisted":
            raise ValueError("Manual-only portal")
        path=Path(resume)
        if not path.is_file() or path.suffix.lower() not in (".pdf",".docx") or not 0<path.stat().st_size<=20_000_000:
            raise ValueError("Invalid resume")
        with path.open("rb") as stream:
            header=stream.read(5)
        if (path.suffix.lower()==".pdf" and header!=b"%PDF-") or (path.suffix.lower()==".docx" and not header.startswith(b"PK")):
            raise ValueError("Resume format mismatch")
        result=plan(fields,policy["portal"],answers,path)
        return {"job_key":key,"agent":agent,"url":job["url"],"company":job["company"],
                "title":job["title"],"plan":result,"mode":"assisted","submitted":False}
    def begin(self,key,agent):
        """Reserve a candidate-operated handoff before opening the application."""
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if not row or row[2]!=agent or row[1] not in ("reserved","prepared"):
                raise ValueError("Owned reservation required")
            if permission(json.loads(row[0])["url"])["mode"]!="assisted":
                raise ValueError("Manual-only portal")
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='simulated_attempts' AND type='table'").fetchone() and db.execute("SELECT 1 FROM simulated_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Existing simulation requires review")
            if db.execute("INSERT OR IGNORE INTO assisted_attempts(job_key,agent,state) VALUES(?,?,'handed_off')",(key,agent)).rowcount!=1:
                raise ValueError("Existing handoff; do not reapply")
            db.execute("UPDATE application_queue SET state='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='assisted_handoff' WHERE job_key=?",(key,))
        return {"state":"handed_off","submitted":False}
    def attest(self,key,agent,evidence):
        """Candidate-reported receipt, not independently verified employer evidence."""
        if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>4096:
            raise ValueError("Receipt evidence required")
        digest=sha256(evidence.encode()).hexdigest()
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE assisted_attempts SET state='candidate_reported',evidence_hash=? WHERE job_key=? AND agent=? AND state='handed_off'",(digest,key,agent)).rowcount!=1:
                raise ValueError("No owned pending handoff")
            db.execute("UPDATE application_queue SET state='candidate_reported' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='candidate_reported' WHERE job_key=?",(key,))
        return {"state":"candidate_reported","employer_verified":False,"submitted":None}

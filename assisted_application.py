"""Candidate-operated handoff, with durable ownership and explicit attestation."""
import json
import secrets
import time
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
            db.execute("CREATE TABLE IF NOT EXISTS assisted_preparations(job_key TEXT PRIMARY KEY REFERENCES jobs(job_key), agent TEXT NOT NULL, token_hash TEXT NOT NULL, payload_hash TEXT NOT NULL, expires INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS assisted_review_bindings(job_key TEXT PRIMARY KEY REFERENCES jobs(job_key), digest TEXT NOT NULL)")
    @staticmethod
    def review_digest(fields,actions,resume):
        with Path(resume).open("rb") as stream:
            content=stream.read(20_000_001)
        if not content or len(content)>20_000_000:
            raise ValueError("Invalid resume size")
        return sha256(json.dumps({"fields":fields,"actions":actions,"resume":sha256(content).hexdigest()},sort_keys=True,separators=(",",":")).encode()).hexdigest()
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
        if not fields or not result["actions"]:
            raise ValueError("Nonempty inspected form and mapped answers required")
        digest=self.review_digest(fields,result["actions"],path)
        token=secrets.token_urlsafe(32)
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            current=db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if current!=row:
                raise ValueError("Reservation changed")
            db.execute("INSERT OR REPLACE INTO assisted_preparations VALUES(?,?,?,?,?)",(key,agent,sha256(token.encode()).hexdigest(),sha256(row[0].encode()).hexdigest(),int(time.time())+600))
            db.execute("INSERT OR REPLACE INTO assisted_review_bindings VALUES(?,?)",(key,digest))
        return {"review_digest":digest,"preparation_token":token,"job_key":key,"agent":agent,"url":job["url"],"company":job["company"],
                "title":job["title"],"plan":result,"mode":"assisted","submitted":False}
    def begin(self,key,agent,token=None,*,reviewed=False,review_digest=None):
        """Reserve a candidate-operated handoff before opening the application."""
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if not row or row[2]!=agent or row[1] not in ("reserved","prepared"):
                raise ValueError("Owned reservation required")
            if reviewed is not True or not isinstance(token,str):
                raise ValueError("Explicit review and preparation token required")
            prepared=db.execute("SELECT token_hash,payload_hash,expires FROM assisted_preparations WHERE job_key=? AND agent=?",(key,agent)).fetchone()
            if not prepared or prepared[2]<time.time() or prepared[:2]!=(sha256(token.encode()).hexdigest(),sha256(row[0].encode()).hexdigest()):
                raise ValueError("Preparation missing, changed or expired")
            binding=db.execute("SELECT digest FROM assisted_review_bindings WHERE job_key=?",(key,)).fetchone()
            if not binding or review_digest!=binding[0]:
                raise ValueError("Reviewed preparation digest required")
            if permission(json.loads(row[0])["url"])["mode"]!="assisted":
                raise ValueError("Manual-only portal")
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='simulated_attempts' AND type='table'").fetchone() and db.execute("SELECT 1 FROM simulated_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Existing simulation requires review")
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='live_attempts' AND type='table'").fetchone() and db.execute("SELECT 1 FROM live_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Existing live attempt requires reconciliation")
            if db.execute("INSERT OR IGNORE INTO assisted_attempts(job_key,agent,state) VALUES(?,?,'handed_off')",(key,agent)).rowcount!=1:
                raise ValueError("Existing handoff; do not reapply")
            db.execute("DELETE FROM assisted_preparations WHERE job_key=?",(key,))
            db.execute("DELETE FROM assisted_review_bindings WHERE job_key=?",(key,))
            db.execute("UPDATE application_queue SET state='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='assisted_handoff' WHERE job_key=?",(key,))
        return {"state":"handed_off","submitted":False}
    def begin_company(self,key,agent,*,career_url,reviewed_host,profile,reviewed=False):
        """Record a manual candidate handoff, never perform a remote write."""
        if reviewed is not True:
            raise ValueError("Explicit candidate review required")
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if not row or row[2]!=agent or row[1] not in ("reserved","prepared"):
                raise ValueError("Owned pending reservation required")
            job=json.loads(row[0])
            policy=permission(job["url"],career_url=career_url,reviewed_host=reviewed_host)
            if policy["portal"]!="company" or not policy.get("inspection_allowed") or not screen(profile,job)["eligible"]:
                raise ValueError("Reviewed eligible company application required")
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulated_attempts'").fetchone() and db.execute("SELECT 1 FROM simulated_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Existing simulation requires reconciliation")
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='live_attempts' AND type='table'").fetchone() and db.execute("SELECT 1 FROM live_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Existing live attempt requires reconciliation")
            if db.execute("INSERT OR IGNORE INTO assisted_attempts(job_key,agent,state) VALUES(?,?,'handed_off')",(key,agent)).rowcount!=1:
                raise ValueError("Existing handoff; do not reapply")
            db.execute("DELETE FROM assisted_preparations WHERE job_key=?",(key,))
            db.execute("DELETE FROM assisted_review_bindings WHERE job_key=?",(key,))
            db.execute("UPDATE application_queue SET state='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,row[1],"assisted_handoff","manual_company_handoff"))
        return {"state":"handed_off","mode":"manual_required","url":job["url"],"submitted":False}

    def mark_interrupted(self,key,agent,reason="interrupted"):
        if reason not in ("interrupted","network_error","unknown_outcome","browser_closed"):
            raise ValueError("Unsupported recovery reason")
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE assisted_attempts SET state='outcome_unknown' WHERE job_key=? AND agent=? AND state='handed_off'",(key,agent)).rowcount!=1:
                raise ValueError("No owned pending handoff")
            db.execute("UPDATE application_queue SET state='outcome_unknown' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='outcome_unknown' WHERE job_key=?",(key,))
            db.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,"assisted_handoff","outcome_unknown",reason))
        return {"state":"outcome_unknown","submitted":None,"retry_allowed":False}

    def pending(self,agent):
        with closing(self.ledger.connect()) as db:
            return [{"job_key":k,"state":s,"retry_allowed":False} for k,s in db.execute("SELECT job_key,state FROM assisted_attempts WHERE agent=? AND state IN ('handed_off','outcome_unknown') ORDER BY job_key",(agent,))]

    def attest(self,key,agent,evidence):
        """Candidate-reported receipt, not independently verified employer evidence."""
        if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>4096:
            raise ValueError("Receipt evidence required")
        digest=sha256(evidence.encode()).hexdigest()
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE assisted_attempts SET state='candidate_reported',evidence_hash=? WHERE job_key=? AND agent=? AND state IN ('handed_off','outcome_unknown')",(digest,key,agent)).rowcount!=1:
                raise ValueError("No owned pending handoff")
            db.execute("UPDATE application_queue SET state='candidate_reported' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='candidate_reported' WHERE job_key=?",(key,))
        return {"state":"candidate_reported","employer_verified":False,"submitted":None}

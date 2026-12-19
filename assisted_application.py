"""Candidate-operated handoff, with durable ownership and explicit attestation."""
import json
import secrets
import time
from pathlib import Path
from hashlib import sha256
from contextlib import closing
from execution import Execution
from attempt_guard import ensure_no_attempt
from screening import screen
from portals.permissions import permission
from portals.preparation import build_plan
from portals.browser_validation import fingerprint
from portals.permissions import application_url
from application_queue import ApplicationQueue
from resume_attachment import prepare_attachment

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
            db.execute("""CREATE TABLE IF NOT EXISTS assisted_resume_bindings(
                job_key TEXT PRIMARY KEY REFERENCES assisted_preparations(job_key) ON DELETE CASCADE,
                path TEXT NOT NULL, digest TEXT NOT NULL)""")

    @staticmethod
    def review_digest(fields,actions,resume,manual_steps=()):
        with Path(resume).open("rb") as stream:
            content=stream.read(20_000_001)
        if not content or len(content)>20_000_000:
            raise ValueError("Invalid resume size")
        return sha256(json.dumps({"fields":fields,"actions":actions,"manual_steps":manual_steps,"resume":sha256(content).hexdigest()},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    def prepare(self, key, agent, profile, answers, resume, fields, *, attachment_policy=None,
                reviewed_schema=None, selections=None, manual_indices=(), issue_token=True):
        with closing(self.ledger.connect()) as db:
            row = db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?", (key,)).fetchone()
        if not row or row[2] != agent or row[1] not in ("reserved","prepared"):
            raise ValueError("Owned reservation required")
        job = json.loads(row[0])
        if not screen(profile, job)["eligible"]:
            raise ValueError("Job not eligible")
        policy = permission(job["url"])
        if policy["mode"] != "assisted":
            raise ValueError("Manual-only portal")
        if (selections is not None or manual_indices) and not reviewed_schema:
            raise ValueError("Current schema digest required")
        path = Path(resume).resolve(strict=True)
        if attachment_policy is None or reviewed_schema is None:
            issue_token = False
        if attachment_policy is None:
            # Compatibility for an in-process, standard-only preview.
            if selections is not None or manual_indices or not path.is_file() or path.stat().st_size > 20_000_000:
                raise ValueError("Explicit attachment policy required")
            attachment_policy = dict(private_root=path.parent, allowed_formats=[".pdf",".docx"],
                                     expected_sha256=sha256(path.read_bytes()).hexdigest(), max_bytes=20_000_000)
        attachment = prepare_attachment(path, **attachment_policy)
        schema_digest = fingerprint(fields)
        result = build_plan(fields, policy["portal"], answers, path,
                            reviewed_schema=schema_digest if reviewed_schema is None else reviewed_schema,
                            selections={} if selections is None else selections, manual_indices=manual_indices)
        plan_digest = self.review_digest(fields, result["actions"], path, result["manual_steps"])
        # Bind the preview to the exact reservation, even if it changes before token issuance.
        digest = sha256(json.dumps([key, agent, row[0], plan_digest],
                                   separators=(",", ":")).encode()).hexdigest()
        preview = {"job_key":key, "agent":agent, "url":job["url"], "company":job["company"],
                   "title":job["title"], "application_url":application_url(job["url"]),
                   "plan":result, "mode":"assisted", "submitted":False, "remote_filled":False,
                   "schema_digest":schema_digest, "resume_digest":attachment["sha256"],
                   "missing_required":result["missing_required"], "review_digest":digest,
                   "manual_steps":result["manual_steps"],
                   "state":("manual_steps_required" if result["manual_steps"] else "ready_for_review")
                           if result["ready"] else "review_required"}
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?", (key,)).fetchone()
            if current != row or not ApplicationQueue.current_review(db, job):
                raise ValueError("Vacancy changed. Review the reservation again.")
            ensure_no_attempt(db, key)
            if not issue_token:
                return {**preview, "preview_only":True}
            db.execute("DELETE FROM assisted_preparations WHERE job_key=?", (key,))
            db.execute("DELETE FROM assisted_review_bindings WHERE job_key=?", (key,))
            if not result["ready"]:
                return preview
            token = secrets.token_urlsafe(32)
            db.execute("INSERT INTO assisted_preparations VALUES(?,?,?,?,?)",
                       (key,agent,sha256(token.encode()).hexdigest(),sha256(row[0].encode()).hexdigest(),int(time.time())+600))
            db.execute("INSERT INTO assisted_review_bindings VALUES(?,?)", (key,digest))
            db.execute("INSERT INTO assisted_resume_bindings VALUES(?,?,?)", (key,str(path),attachment["sha256"]))
            return {**preview, "preparation_token":token}

    def begin(self,key,agent,token=None,*,reviewed=False,review_digest=None,pilot_reviewer=None):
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
            resume = db.execute("SELECT path,digest FROM assisted_resume_bindings WHERE job_key=?", (key,)).fetchone()
            if not resume or not ApplicationQueue.current_review(db, json.loads(row[0])):
                raise ValueError("Preparation is outdated")
            path = Path(resume[0])
            if not path.is_file() or path.resolve() != path:
                raise ValueError("Resume unavailable")
            with path.open("rb") as stream:
                if sha256(stream.read(20_000_001)).hexdigest() != resume[1]:
                    raise ValueError("Resume changed after review")
            if permission(json.loads(row[0])["url"])["mode"]!="assisted":
                raise ValueError("Manual-only portal")
            ensure_no_attempt(db,key)
            if pilot_reviewer is not None:
                from pilot import bind
                bind(db, key, agent, row[0], review_digest, resume[1], pilot_reviewer)
            if db.execute("INSERT OR IGNORE INTO assisted_attempts(job_key,agent,state) VALUES(?,?,'handed_off')",(key,agent)).rowcount!=1:
                raise ValueError("Existing handoff; do not reapply")
            db.execute("DELETE FROM assisted_preparations WHERE job_key=?",(key,))
            db.execute("DELETE FROM assisted_review_bindings WHERE job_key=?",(key,))
            db.execute("UPDATE application_queue SET state='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("UPDATE claims SET status='assisted_handoff' WHERE job_key=?",(key,))
            db.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,row[1],"assisted_handoff","reviewed_candidate_handoff"))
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
            if not ApplicationQueue.current_review(db, job):
                raise ValueError("Vacancy changed")
            policy=permission(job["url"],career_url=career_url,reviewed_host=reviewed_host)
            if policy["portal"]!="company" or not policy.get("inspection_allowed") or not screen(profile,job)["eligible"]:
                raise ValueError("Reviewed eligible company application required")
            ensure_no_attempt(db,key)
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

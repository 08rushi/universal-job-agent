"""Explicitly authorized Greenhouse transport; uncertain outcomes never retry."""
import os
import json
from hashlib import sha256
from urllib.error import HTTPError
from contextlib import closing
from urllib.request import build_opener, HTTPRedirectHandler
from assisted_application import Assisted
from submission import Submission
from attempt_guard import ensure_no_attempt
from screening import screen
from portals.greenhouse_submission import build_request

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def execute_greenhouse(db,key,agent,profile,*,authorized_board,answers,resume,attachment_policy,reviewed_fields,approved=False):
    if approved is not True or os.environ.get("JOB_AGENT_ENABLE_EMPLOYER_API")!="1":
        raise ValueError("Explicit employer API authorization required")
    credential=os.environ.get("JOB_AGENT_GREENHOUSE_API_KEY")
    if os.environ.get("JOB_AGENT_GREENHOUSE_BOARD")!=authorized_board:
        raise ValueError("Credential board mismatch")
    ledger=Assisted(db).ledger
    Submission(db)
    with closing(ledger.connect()) as conn,conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS live_attempts(
            job_key TEXT PRIMARY KEY REFERENCES jobs(job_key), agent TEXT NOT NULL,
            state TEXT NOT NULL, http_status INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
        if not row or row[1:]!=("prepared",agent):
            raise ValueError("Owned prepared application required")
        job=json.loads(row[0])
        from application_queue import ApplicationQueue
        if not ApplicationQueue.current_review(conn, job) or not screen(profile,job)["eligible"]:
            raise ValueError("Job no longer eligible")
        ensure_no_attempt(conn,key)
        request=build_request(job["url"],authorized_board=authorized_board,api_key=credential,answers=answers,resume=resume,attachment_policy=attachment_policy,reviewed_fields=reviewed_fields)
        conn.execute("INSERT INTO live_attempts(job_key,agent,state) VALUES(?,?,'in_flight')",(key,agent))
        conn.execute("UPDATE application_queue SET state='live_in_flight' WHERE job_key=?",(key,))
        conn.execute("UPDATE claims SET status='live_in_flight' WHERE job_key=?",(key,))
        conn.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,"prepared","live_in_flight","authorized_api_attempt"))
    status=None
    response_digest=None
    response_kind='transport_error'
    try:
        with build_opener(NoRedirect()).open(request,timeout=30) as response:
            status=response.status
            body=response.read(65537)
            if len(body)<=65536:
                response_digest=sha256(body).hexdigest()
                response_kind='http_acknowledgement' if 200<=status<300 else 'http_error'
            else:
                response_kind='oversized_response'
    except HTTPError as exc:
        status=exc.code
        response_kind='http_error'
        exc.close()
    except Exception:
        pass
    with closing(ledger.connect()) as conn,conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("UPDATE live_attempts SET state='outcome_unknown',http_status=? WHERE job_key=? AND agent=? AND state='in_flight'",(status,key,agent)).rowcount!=1:
            raise ValueError("Attempt requires reconciliation")
        conn.execute("""CREATE TABLE IF NOT EXISTS live_response_evidence(
            job_key TEXT PRIMARY KEY REFERENCES live_attempts(job_key),
            response_kind TEXT NOT NULL, response_digest TEXT,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("INSERT INTO live_response_evidence(job_key,response_kind,response_digest) VALUES(?,?,?)",(key,response_kind,response_digest))
        conn.execute("UPDATE application_queue SET state='outcome_unknown' WHERE job_key=?",(key,))
        conn.execute("UPDATE claims SET status='outcome_unknown' WHERE job_key=?",(key,))
        conn.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,"live_in_flight","outcome_unknown",response_kind))
    return {"state":"outcome_unknown","http_status":status,"response_kind":response_kind,"employer_verified":False,"submitted":None,"retry_allowed":False}


def recover_interrupted(db,key,agent,*,worker_stopped=False):
    if worker_stopped is not True:
        raise ValueError("Confirm original worker has stopped")
    ledger=Assisted(db).ledger
    with closing(ledger.connect()) as conn,conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("UPDATE live_attempts SET state='outcome_unknown' WHERE job_key=? AND agent=? AND state='in_flight'",(key,agent)).rowcount!=1:
            raise ValueError("No owned interrupted live attempt")
        conn.execute("UPDATE application_queue SET state='outcome_unknown' WHERE job_key=?",(key,))
        conn.execute("UPDATE claims SET status='outcome_unknown' WHERE job_key=?",(key,))
        conn.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,"live_in_flight","outcome_unknown","interrupted_live_attempt"))
    return {"state":"outcome_unknown","submitted":None,"retry_allowed":False}

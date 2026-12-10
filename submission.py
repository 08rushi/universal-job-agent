"""Durable simulation lifecycle. No external submission transport is enabled."""
from contextlib import closing
from hashlib import sha256
from execution import Execution
from attempt_guard import ensure_no_attempt
from portals.outcomes import classify

class Submission:
    def __init__(self,path):
        self.execution=Execution(path)
        self.ledger=self.execution.queue.ledger
        with closing(self.ledger.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS simulated_attempts (
              job_key TEXT PRIMARY KEY REFERENCES jobs(job_key), agent TEXT NOT NULL,
              state TEXT NOT NULL, receipt_hash TEXT,
              created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE IF NOT EXISTS submission_events (
              id INTEGER PRIMARY KEY, job_key TEXT NOT NULL REFERENCES jobs(job_key),
              agent TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL,
              created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def _event(self,db,key,agent,state,reason):
        db.execute("INSERT INTO submission_events(job_key,agent,state,reason) VALUES(?,?,?,?)",
                   (key,agent,state,reason))

    def begin(self,key,agent):
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if row!=("prepared",agent):
                raise ValueError("Prepared job and matching owner required")
            ensure_no_attempt(db,key)
            if db.execute("INSERT OR IGNORE INTO simulated_attempts(job_key,agent,state) VALUES(?,?,'in_flight')",(key,agent)).rowcount!=1:
                raise ValueError("Attempt already exists; reconcile rather than retry")
            self._event(db,key,agent,"in_flight","simulation_started")

    def _finish(self,key,agent,expected,state,digest,reason):
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE simulated_attempts SET state=?,receipt_hash=? WHERE job_key=? AND agent=? AND state=?",
                          (state,digest,key,agent,expected)).rowcount!=1:
                raise ValueError("No matching owned attempt")
            self._event(db,key,agent,state,reason)
        return {"state":state,"submitted":False,"simulation":True}

    @staticmethod
    def _receipt(http_status,receipt,verified,challenge):
        if type(http_status) is not int or not 100<=http_status<=599:
            http_status=None
        if not isinstance(receipt,str) or len(receipt)>4096:
            receipt=None
        outcome=classify(http_status,challenge is not False,receipt,verified is True,attempted=True)
        return sha256(receipt.encode()).hexdigest() if outcome=="confirmed" else None

    def finish(self,key,agent,http_status=None,receipt=None,verified=False,challenge=False):
        digest=self._receipt(http_status,receipt,verified,challenge)
        state="simulated_confirmed" if digest else "simulated_unknown"
        return self._finish(key,agent,"in_flight",state,digest,"fixture_receipt" if digest else "uncertain_result")

    def reconcile(self,key,agent,*,expected,http_status=None,receipt=None,verified=False):
        """Resolve only with explicit fixture evidence; never resend an attempt."""
        if expected not in ("in_flight","simulated_unknown"):
            raise ValueError("Attempt is not reconcilable")
        digest=self._receipt(http_status,receipt,verified,False)
        if not digest:
            raise ValueError("Verified fixture receipt required")
        return self._finish(key,agent,expected,"simulated_confirmed",digest,"reconciled_fixture_receipt")

    def mark_interrupted(self,key,agent):
        return self._finish(key,agent,"in_flight","simulated_unknown",None,"interrupted")

    def status(self,key):
        with closing(self.ledger.connect()) as db:
            row=db.execute("SELECT state FROM simulated_attempts WHERE job_key=?",(key,)).fetchone()
        return row[0] if row else None

    def pending(self):
        with closing(self.ledger.connect()) as db:
            return [{"job_key":k,"agent":a,"state":s} for k,a,s in db.execute(
                "SELECT job_key,agent,state FROM simulated_attempts WHERE state IN ('in_flight','simulated_unknown') ORDER BY job_key")]

    def history(self,key):
        with closing(self.ledger.connect()) as db:
            return [{"agent":a,"state":s,"reason":r,"created_at":t} for a,s,r,t in db.execute(
                "SELECT agent,state,reason,created_at FROM submission_events WHERE job_key=? ORDER BY id",(key,))]

    def execute_fixture(self,key,agent,fixture):
        """Run a supplied synthetic response, not a callable or network adapter."""
        if not isinstance(fixture,dict) or set(fixture)-{"http_status","receipt","verified","challenge"}:
            raise ValueError("Invalid fixture")
        self.begin(key,agent)
        try:
            return self.finish(key,agent,**fixture)
        except Exception:
            self.mark_interrupted(key,agent)
            raise

    def execute_live(self,*args,**kwargs):
        raise RuntimeError("Live submission disabled: portal authorization and receipt verification pending")

"""Isolated simulation of durable submission attempts. No live transport."""
from contextlib import closing
from hashlib import sha256
from execution import Execution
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

    def begin(self,key,agent):
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if row!=("prepared",agent):
                raise ValueError("Prepared job and matching owner required")
            if db.execute("INSERT OR IGNORE INTO simulated_attempts(job_key,agent,state) VALUES(?,?,'in_flight')",(key,agent)).rowcount!=1:
                raise ValueError("Attempt already exists; reconcile rather than retry")

    def finish(self,key,agent,http_status=None,receipt=None,verified=False,challenge=False):
        outcome=classify(http_status,challenge,receipt,verified,attempted=True)
        state="simulated_confirmed" if outcome=="confirmed" else "simulated_unknown"
        digest=sha256(receipt.encode()).hexdigest() if state=="simulated_confirmed" else None
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE simulated_attempts SET state=?,receipt_hash=? WHERE job_key=? AND agent=? AND state='in_flight'",(state,digest,key,agent)).rowcount!=1:
                raise ValueError("No active owned attempt")
        return {"state":state,"submitted":False,"simulation":True}

    def status(self,key):
        with closing(self.ledger.connect()) as db:
            row=db.execute("SELECT state FROM simulated_attempts WHERE job_key=?",(key,)).fetchone()
        return row[0] if row else None

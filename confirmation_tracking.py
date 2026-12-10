"""Reconcile reviewed email hints with existing candidate handoffs."""
from contextlib import closing
from assisted_application import Assisted
from gmail_review import Review

class ConfirmationTracker:
    def __init__(self,path):
        self.ledger=Assisted(path).ledger
        Review(path)
        with closing(self.ledger.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS confirmation_hints(
                message_id TEXT PRIMARY KEY REFERENCES mail_events(message_id),
                job_key TEXT NOT NULL REFERENCES jobs(job_key),
                agent TEXT NOT NULL,
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def reconcile(self,key,agent,message_id):
        with closing(self.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            attempt=db.execute("SELECT state FROM assisted_attempts WHERE job_key=? AND agent=?",(key,agent)).fetchone()
            if not attempt or attempt[0] not in ("handed_off","outcome_unknown","candidate_reported"):
                raise ValueError("Owned candidate handoff required")
            reviewed=db.execute("""SELECT 1 FROM mail_reviews r JOIN mail_events m
                ON m.message_id=r.message_id WHERE r.message_id=? AND r.job_key=?
                AND r.decision='matched' AND m.category='confirmation'""",(message_id,key)).fetchone()
            if not reviewed:
                raise ValueError("Reviewed matching confirmation required")
            existing=db.execute("SELECT job_key,agent FROM confirmation_hints WHERE message_id=?",(message_id,)).fetchone()
            if existing and existing!=(key,agent):
                raise ValueError("Confirmation already linked")
            db.execute("INSERT OR IGNORE INTO confirmation_hints(message_id,job_key,agent) VALUES(?,?,?)",(message_id,key,agent))
        return {"job_key":key,"state":"confirmation_hint_reviewed",
                "employer_verified":False,"submitted":None,"retry_allowed":False}

    def history(self,key,agent):
        with closing(self.ledger.connect()) as db:
            return [{"message_id":m,"recorded_at":t,"employer_verified":False}
                    for m,t in db.execute("SELECT message_id,recorded_at FROM confirmation_hints WHERE job_key=? AND agent=? ORDER BY recorded_at,message_id",(key,agent))]

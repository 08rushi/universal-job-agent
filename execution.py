"""Local application preparation and audited lifecycle. No live transport."""
import json
from pathlib import Path
from contextlib import closing
from application_queue import ApplicationQueue
from engine import CONFIG

TRANSITIONS={"reserved":{"prepared","needs_review"},"prepared":{"needs_review","dry_run_complete"},"needs_review":{"reserved"},"dry_run_complete":set()}

def map_fields(fields,answers):
    mapped,missing={},[]
    for field in fields:
        key=field["key"]
        if field.get("manual") or key not in answers or answers[key] is None or answers[key]=="":
            if field.get("required",True) or field.get("manual"):
                missing.append(key)
        else:
            mapped[key]=answers[key]
    return mapped,missing

class Execution:
    def __init__(self,path):
        self.queue=ApplicationQueue(path)
        with closing(self.queue.ledger.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS application_events (
                id INTEGER PRIMARY KEY, job_key TEXT NOT NULL, agent TEXT NOT NULL,
                previous TEXT NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    def transition(self,key,agent,state,reason):
        if agent not in CONFIG["agents"]:
            raise ValueError("Unknown agent")
        with closing(self.queue.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
            if not row or row[1]!=agent or state not in TRANSITIONS.get(row[0],set()):
                raise ValueError("Invalid state transition or owner")
            attempt_table=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulated_attempts'").fetchone()
            if attempt_table and db.execute("SELECT 1 FROM simulated_attempts WHERE job_key=?",(key,)).fetchone():
                raise ValueError("Submission attempt exists; reconcile rather than change preparation")
            db.execute("UPDATE application_queue SET state=? WHERE job_key=?",(state,key))
            db.execute("UPDATE claims SET status=? WHERE job_key=?",(state,key))
            db.execute("INSERT INTO application_events(job_key,agent,previous,state,reason) VALUES(?,?,?,?,?)",(key,agent,row[0],state,reason))
    def prepare(self,key,agent,fields,answers,resume):
        mapped,missing=map_fields(fields,answers)
        path=Path(resume)
        if not path.is_file() or path.suffix.lower() not in (".pdf",".docx"):
            missing.append("resume")
        state="needs_review" if missing else "prepared"
        self.transition(key,agent,state,"missing_fields" if missing else "validated_fields")
        return {"state":state,"missing":missing,"fields":mapped,"resume":str(path)}
    def dry_run(self,key,agent):
        self.transition(key,agent,"dry_run_complete","simulation_only")
        return {"state":"dry_run_complete","submitted":False}
    def history(self,key):
        with closing(self.queue.ledger.connect()) as db:
            return [{"agent":a,"previous":p,"state":s,"reason":r,"created_at":t} for a,p,s,r,t in db.execute("SELECT agent,previous,state,reason,created_at FROM application_events WHERE job_key=? ORDER BY id",(key,))]

"""Read-only Gmail tracking. Email content is untrusted; hints are not confirmed statuses."""
import re
from contextlib import closing
from engine import Ledger

def classify(subject):
    s=subject.casefold()
    rules={"rejection":r"not moving forward|unsuccessful|not selected|other candidates",
           "interview":r"interview|schedule a call",
           "confirmation":r"application received|thank you for applying|application confirmation",
           "follow_up":r"follow.up|following up",
           "recruiter_contact":r"job opportunity|recruiter|recruiting"}
    matches=[k for k,v in rules.items() if re.search(v,s)]
    return matches[0] if len(matches)==1 else "review"

class MailTracker:
    def __init__(self,path):
        self.ledger=Ledger(path)
        with closing(self.ledger.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS mail_events (
              message_id TEXT PRIMARY KEY, thread_id TEXT, received_ms INTEGER,
              category TEXT NOT NULL, job_key TEXT REFERENCES jobs(job_key),
              review_required INTEGER NOT NULL DEFAULT 1)""")
            db.execute("""CREATE TABLE IF NOT EXISTS mail_imports(
                message_id TEXT PRIMARY KEY REFERENCES mail_events(message_id) ON DELETE CASCADE,
                day TEXT NOT NULL)""")
    def ingest(self,message):
        headers={h["name"].casefold():h["value"] for h in message.get("payload",{}).get("headers",[])}
        subject=headers.get("subject","")
        category=classify(subject)
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            candidates=[]
            for key,company,title in db.execute("SELECT job_key,company,title FROM jobs"):
                if all(re.search(r"(?<!\w)"+re.escape(v)+r"(?!\w)",subject,re.I) for v in (company,title)):
                    candidates.append(key)
            key=candidates[0] if len(candidates)==1 else None
            added = db.execute("INSERT OR IGNORE INTO mail_events(message_id,thread_id,received_ms,category,job_key) VALUES(?,?,?,?,?)",
                (message["id"],message.get("threadId"),int(message.get("internalDate",0)),category,key)).rowcount==1
            if added:
                db.execute("INSERT INTO mail_imports VALUES(?,date('now','+330 minutes'))", (message["id"],))
            return added
    def contains(self,message_id):
        with closing(self.ledger.connect()) as db:
            return db.execute("SELECT 1 FROM mail_events WHERE message_id=?",(message_id,)).fetchone() is not None
    def summary(self):
        with closing(self.ledger.connect()) as db:
            return [{"category":c,"matched":bool(m),"count":n} for c,m,n in db.execute("SELECT category,job_key IS NOT NULL,count(*) FROM mail_events GROUP BY category,job_key IS NOT NULL")]

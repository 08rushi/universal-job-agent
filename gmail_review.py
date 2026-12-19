"""Local review and draft-only workflow. Never sends mail or changes application state."""
from contextlib import closing
from gmail_tracking import MailTracker

class Review:
    def __init__(self,path):
        self.tracker=MailTracker(path)
        with closing(self.tracker.ledger.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS mail_reviews(
                message_id TEXT PRIMARY KEY REFERENCES mail_events(message_id),
                decision TEXT NOT NULL, job_key TEXT REFERENCES jobs(job_key),
                reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    def pending(self):
        with closing(self.tracker.ledger.connect()) as db:
            return [{"message_id":m,"category":c,"suggested_job_key":k} for m,c,k in db.execute(
                "SELECT m.message_id,m.category,m.job_key FROM mail_events m LEFT JOIN mail_reviews r ON m.message_id=r.message_id WHERE r.message_id IS NULL ORDER BY m.received_ms DESC LIMIT 200")]
    def decide(self,message_id,decision,job_key=None):
        if decision not in ("matched","dismissed") or (decision=="matched")!=(job_key is not None):
            raise ValueError("Explicit matching or dismissal required")
        with closing(self.tracker.ledger.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM mail_events WHERE message_id=?",(message_id,)).fetchone():
                raise ValueError("Unknown message")
            if job_key is not None and not db.execute("SELECT 1 FROM jobs WHERE job_key=?",(job_key,)).fetchone():
                raise ValueError("Unknown job")
            db.execute("INSERT INTO mail_reviews(message_id,decision,job_key) VALUES(?,?,?)",(message_id,decision,job_key))
    def prune_dismissed(self, days):
        if type(days) is not int or days < 31:
            raise ValueError("Keep more than the bootstrap window")
        with closing(self.tracker.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            ids = db.execute("""SELECT message_id FROM mail_reviews
                WHERE decision='dismissed' AND reviewed_at < datetime('now', ?)""",
                (f"-{days} days",)).fetchall()
            db.executemany("DELETE FROM mail_reviews WHERE message_id=?", ids)
            db.executemany("DELETE FROM mail_events WHERE message_id=?", ids)
            return len(ids)

    def draft(self,message_id):
        with closing(self.tracker.ledger.connect()) as db:
            row=db.execute("""SELECT j.company,j.title FROM mail_reviews r JOIN jobs j ON j.job_key=r.job_key
                WHERE r.message_id=? AND r.decision='matched'""",(message_id,)).fetchone()
        if not row:
            raise ValueError("Review and match message first")
        company,title=row
        return {"subject":"Follow-up on "+title.replace("\r"," ").replace("\n"," "),
                "body":f"Hello,\n\nI am writing to follow up regarding the {title} opportunity at {company}. Could you please share any updates or next steps?\n\nThank you for your time.\n",
                "recipient":None,"approval_required":True,"sent":False}


def main():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--pending", action="store_true")
    actions.add_argument("--match", nargs=2, metavar=("MESSAGE", "JOB"))
    actions.add_argument("--dismiss", metavar="MESSAGE")
    actions.add_argument("--draft", metavar="MESSAGE")
    actions.add_argument("--prune-dismissed", type=int, metavar="DAYS")
    args = parser.parse_args()
    review = Review(Path(__file__).resolve().parent / "private/jobs.sqlite")
    if args.pending:
        result = review.pending()
    elif args.match:
        review.decide(args.match[0], "matched", args.match[1])
        result = {"decision": "matched"}
    elif args.dismiss:
        review.decide(args.dismiss, "dismissed")
        result = {"decision": "dismissed"}
    elif args.draft:
        result = review.draft(args.draft)
    else:
        result = {"removed": review.prune_dismissed(args.prune_dismissed)}
    print(json.dumps(result))


if __name__ == "__main__":
    main()

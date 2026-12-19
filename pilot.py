"""One local candidate handoff and independent review of an employer portal receipt."""
import argparse
import json
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from reporting import IST, build_report, write_report


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def bind(db, key, agent, payload, review, resume, reviewer):
    """Called inside the original handoff transaction, before the attempt exists."""
    if not isinstance(reviewer, str) or not re.fullmatch("[0-9a-f]{64}", reviewer):
        raise ValueError("Expected a trusted reviewer public key")
    if db.execute("SELECT 1 FROM assisted_attempts").fetchone() or (
            db.execute("SELECT 1 FROM sqlite_master WHERE name='live_attempts'").fetchone()
            and db.execute("SELECT 1 FROM live_attempts").fetchone()):
        raise ValueError("Use the original ledger and reconcile earlier attempts before a pilot")
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_approval(
        id INTEGER PRIMARY KEY CHECK(id=1), job_key TEXT UNIQUE REFERENCES jobs(job_key),
        agent TEXT, payload_digest TEXT, review_digest TEXT, resume_digest TEXT,
        reviewer TEXT, nonce TEXT, approved_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("""INSERT INTO pilot_approval(id,job_key,agent,payload_digest,review_digest,
                  resume_digest,reviewer,nonce) VALUES(1,?,?,?,?,?,?,?)""",
               (key, agent, sha256(payload.encode()).hexdigest(), review, resume, reviewer, secrets.token_hex(24)))


def expected(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='pilot_approval'").fetchone():
        raise ValueError("No pilot approval")
    row = db.execute("""SELECT p.job_key,p.agent,p.payload_digest,p.review_digest,p.resume_digest,
        p.reviewer,p.nonce,p.approved_at,q.payload,a.evidence_hash FROM pilot_approval p
        JOIN assisted_attempts a ON a.job_key=p.job_key AND a.agent=p.agent
        JOIN application_queue q ON q.job_key=p.job_key AND q.agent=p.agent
        JOIN claims c ON c.job_key=p.job_key AND c.agent=p.agent
        WHERE a.state IN ('candidate_reported','receipt_verified') AND a.state=q.state
        AND c.status=q.state AND a.evidence_hash IS NOT NULL""").fetchone()
    if not row or sha256(row[8].encode()).hexdigest() != row[2]:
        raise ValueError("Expected unchanged approved application and candidate receipt")
    job = json.loads(row[8])
    return dict(version=1, job_key=row[0], agent=row[1], company=job["company"], title=job["title"],
                url=job["url"], review_digest=row[3], resume_digest=row[4], nonce=row[6],
                approved_at_utc=row[7], receipt_digest=row[9],
                source="independently_reviewed_employer_portal"), row[5]


def challenge(path):
    with closing(sqlite3.connect(path)) as db:
        return expected(db)[0]


def verify(db, document):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if not isinstance(document, dict):
        raise ValueError("Invalid proof")
    proof = document.copy()
    signature = proof.pop("signature", None)
    if not isinstance(signature, str) or not re.fullmatch("[0-9a-f]{128}", signature):
        raise ValueError("Invalid signature")
    fields, reviewer = expected(db)
    stamp = proof.get("submitted_at")
    if not isinstance(stamp, str) or canonical(proof) != canonical(dict(fields, submitted_at=stamp)):
        raise ValueError("Receipt does not match approved handoff")
    submitted = datetime.fromisoformat(stamp)
    start = datetime.fromisoformat(fields["approved_at_utc"]).replace(tzinfo=timezone.utc)
    if submitted.tzinfo is None or not start <= submitted <= datetime.now(timezone.utc):
        raise ValueError("Receipt time outside handoff window")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(reviewer)).verify(bytes.fromhex(signature), canonical(proof))
    except InvalidSignature:
        raise ValueError("Untrusted reviewer signature") from None
    return fields, submitted


def reconcile(path, document):
    with closing(sqlite3.connect(path, timeout=15)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        fields, submitted = verify(db, document)
        db.execute("""CREATE TABLE IF NOT EXISTS pilot_receipts(
            job_key TEXT PRIMARY KEY REFERENCES pilot_approval(job_key), agent TEXT NOT NULL,
            submitted_ist TEXT NOT NULL, proof_digest TEXT UNIQUE NOT NULL, proof TEXT NOT NULL,
            verified_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        key, agent = fields["job_key"], fields["agent"]
        digest = sha256(canonical(document)).hexdigest()
        previous = db.execute("SELECT proof_digest FROM pilot_receipts WHERE job_key=?", (key,)).fetchone()
        if previous and previous[0] != digest:
            raise ValueError("Conflicting receipt")
        if not previous:
            db.execute("INSERT INTO pilot_receipts(job_key,agent,submitted_ist,proof_digest,proof) VALUES(?,?,?,?,?)",
                       (key, agent, submitted.astimezone(IST).isoformat(), digest, canonical(document).decode()))
            db.execute("UPDATE assisted_attempts SET state='receipt_verified' WHERE job_key=?", (key,))
            db.execute("UPDATE application_queue SET state='receipt_verified' WHERE job_key=?", (key,))
            db.execute("UPDATE claims SET status='receipt_verified' WHERE job_key=?", (key,))
            db.execute("""INSERT INTO application_events(job_key,agent,previous,state,reason)
                VALUES(?,?,'candidate_reported','receipt_verified','independent_portal_review')""", (key, agent))
        return {"recorded": not previous, "state": "receipt_verified", "retry_allowed": False}


def publish(db, document):
    private = db.parent
    with closing(sqlite3.connect(private / "cycle.sqlite", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        result = reconcile(db, document)
        submitted = datetime.fromisoformat(document["submitted_at"]).astimezone(IST).date().isoformat()
        with closing(sqlite3.connect(db)) as connection:
            allocated = connection.execute("SELECT allocation_day FROM application_queue WHERE job_key=?",
                                           (document["job_key"],)).fetchone()[0]
        for day in sorted({allocated, submitted}):
            write_report(build_report(db, day), private.parent / "reports")
        result["reports_refreshed"] = True
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("challenge", "reconcile"))
    args = parser.parse_args()
    private = Path(__file__).resolve().parent / "private"
    db = private / "jobs.sqlite"
    if not db.is_file():
        parser.error("Missing private ledger")
    try:
        if args.action == "challenge":
            result = challenge(db)
        else:
            with (private / "receipt.json").open("rb") as stream:
                raw = stream.read(16385)
            if len(raw) > 16384:
                raise ValueError("Oversized receipt")
            document = json.loads(raw)
            result = publish(db, document)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, sqlite3.Error, OverflowError):
        parser.error("Check pilot approval, attestation, receipt, time and reviewer key. Do not retry submission.")


if __name__ == "__main__":
    main()

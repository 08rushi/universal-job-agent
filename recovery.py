"""Offline backup, isolated recovery drill and read-only operational checks."""
import argparse
from contextlib import closing, ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3

FILES = ("jobs.sqlite", "provider_runs.sqlite")


def readonly(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("Missing or linked ledger")
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)


def validate(db, name="jobs.sqlite"):
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if name == "provider_runs.sqlite":
        required = {"provider_runs": {"provider", "day", "state", "id", "usage"}}
    elif "jobs" in tables:
        required = {"jobs": {"job_key", "url", "company", "title"}, "claims": {"job_key", "agent", "status"}}
    else:
        required = {"scheduled_runs": {"day", "agent", "state", "started", "finished", "reserved"}}
    for table, fields in required.items():
        if not fields <= {r[1] for r in db.execute(f"PRAGMA table_info({table})")}:
            raise ValueError("Unrecognized ledger")
    if "pilot_approval" in tables:
        if not db.execute("""SELECT 1 FROM pilot_approval p JOIN assisted_attempts a USING(job_key,agent)
                JOIN application_queue q USING(job_key,agent) JOIN claims c USING(job_key,agent)
                WHERE c.status=q.state AND (a.state=q.state OR
                    (a.state='handed_off' AND q.state='assisted_handoff'))""").fetchone():
            raise ValueError("Missing pilot handoff")
    verified = "assisted_attempts" in tables and bool(db.execute(
        "SELECT 1 FROM assisted_attempts WHERE state='receipt_verified'").fetchone())
    if verified != ("pilot_receipts" in tables):
        raise ValueError("Inconsistent receipt state")
    if verified:
        from pilot import verify, canonical, IST
        rows = db.execute("SELECT job_key,agent,submitted_ist,proof_digest,proof FROM pilot_receipts").fetchall()
        if len(rows) != 1:
            raise ValueError("Expected one pilot receipt")
        key, agent, stamp, digest, raw = rows[0]
        document = json.loads(raw)
        fields, submitted = verify(db, document)
        if ((key, agent, stamp) != (fields["job_key"], fields["agent"], submitted.astimezone(IST).isoformat())
                or hashlib.sha256(canonical(document)).hexdigest() != digest):
            raise ValueError("Receipt binding mismatch")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Ledger integrity check failed")


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(private, destination, *, stopped=False):
    if stopped is not True or not (private / FILES[0]).is_file():
        raise ValueError("Stop cron and all writers before taking a snapshot")
    with ExitStack() as stack:
        names = [name for name in FILES if (private / name).exists()]
        for name in ["cycle.sqlite", *names]:
            path = private / name
            if path.is_symlink():
                raise ValueError("Unexpected linked database")
            lock = stack.enter_context(closing(sqlite3.connect(path, timeout=0)))
            lock.execute("BEGIN IMMEDIATE")
        destination.mkdir(mode=0o700)
        hashes = {}
        for name in names:
            target = destination / name
            with closing(readonly(private / name)) as src, closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                validate(dst, name)
            hashes[name] = checksum(target)
        manifest = {"version": 1, "created": datetime.now(timezone.utc).isoformat(), "files": hashes}
        with (destination / "manifest.json").open("x", encoding="utf8") as stream:
            json.dump(manifest, stream)
    return {"verified_databases": len(names)}


def restore(source, destination):
    """Validate a trusted local snapshot and stage only into an unused directory."""
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf8"))
    files = manifest["files"]
    if manifest["version"] != 1 or set(files) not in (set(FILES), {FILES[0]}):
        raise ValueError("Unexpected backup set")
    for name, digest in files.items():
        path = source / name
        if path.is_symlink() or checksum(path) != digest:
            raise ValueError("Damaged backup")
        with closing(readonly(path)) as db:
            validate(db, name)
    destination.mkdir(mode=0o700)
    for name in files:
        with closing(readonly(source / name)) as src, closing(sqlite3.connect(destination / name)) as dst:
            src.backup(dst)
            validate(dst, name)
    from reporting import build_report, write_report
    reports = destination / "reports"
    ledger = destination / FILES[0]
    with closing(readonly(ledger)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='pilot_receipts'").fetchone():
            allocated, stamp = db.execute("""SELECT allocation_day,submitted_ist FROM pilot_receipts
                JOIN application_queue USING(job_key,agent)""").fetchone()
            for day in {allocated, stamp[:10]}:
                write_report(build_report(ledger, day), reports)
    result = audit(destination, reports=reports)
    if result["pilot_receipt"] and not result["receipt_reports_consistent"]:
        raise ValueError("Restored reports do not agree with the receipt")
    return result


def reports_match(reports, db):
    from engine import CONFIG
    rows = db.execute("""SELECT r.job_key,r.agent,r.submitted_ist,q.allocation_day,q.url
        FROM pilot_receipts r JOIN application_queue q USING(job_key,agent)""").fetchall()
    if len(rows) != 1:
        return False
    key, owner, submitted, allocated, url = rows[0]
    try:
        for day in {allocated, submitted[:10]}:
            datetime.strptime(day, "%Y-%m-%d")
            folder = reports / day
            report = json.loads((folder/"consolidated.json").read_text(encoding="utf8"))
            n = int(day == submitted[:10])
            target = CONFIG["daily_target_per_agent"]
            if (report["date"] != day or report["totals"]["submitted"] != n
                    or report["totals"]["submission_shortfall"] != len(CONFIG["agents"])*target - n):
                return False
            for agent in CONFIG["agents"]:
                row = report["agents"][agent]
                copy = json.loads((folder/(agent+".json")).read_text(encoding="utf8"))
                if copy != dict(row, date=day, agent=agent):
                    return False
                expected = [{"job_key": key, "submitted_ist": submitted,
                             "source": "independent_portal_review"}] if agent == owner and n else []
                if (row["verified_submissions"] != expected or row["submitted"] != len(expected)
                        or row["submission_shortfall"] != target - len(expected)):
                    return False
            if day == allocated:
                matched = [j for j in report["agents"][owner]["jobs"] if j["job_url"] == url]
                if (len(matched) != 1 or matched[0]["current_state"] != "receipt_verified"
                        or matched[0]["verified_submission_ist"] != submitted):
                    return False
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        return False
    return True


def audit(private, *, reports=None):
    """Return counts only. Local data cannot establish device or cloud acceptance."""
    result = {"receipt_reports_consistent": False, "ready_to_expand": False, "pilot_receipt": False, "provider_in_flight": 0,
              "device_acceptance": "external_evidence_required", "secondary_host": "disabled"}
    with closing(readonly(private / FILES[0])) as db:
        db.execute("BEGIN")
        validate(db)
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for key, table, states in [
            ("running", "scheduled_runs", ("running",)),
            ("unresolved_live", "live_attempts", ("in_flight", "outcome_unknown")),
            ("unresolved_handoff", "assisted_attempts", ("handed_off", "outcome_unknown", "candidate_reported")),
        ]:
            placeholders = ",".join("?" for _ in states)
            result[key] = db.execute(
                f"SELECT count(*) FROM {table} WHERE state IN ({placeholders})", states
            ).fetchone()[0] if table in tables else 0
        if "pilot_receipts" in tables:
            result["pilot_receipt"] = bool(db.execute("""SELECT 1 FROM pilot_receipts r
                JOIN pilot_approval p USING(job_key,agent)
                JOIN assisted_attempts a USING(job_key,agent)
                JOIN application_queue q USING(job_key,agent)
                JOIN claims c USING(job_key,agent)
                WHERE a.state='receipt_verified' AND q.state=a.state AND c.status=a.state""").fetchone())
            if result["pilot_receipt"]:
                result["receipt_reports_consistent"] = reports_match(reports or private.parent / "reports", db)
    if (private / FILES[1]).exists():
        with closing(readonly(private / FILES[1])) as db:
            validate(db, FILES[1])
            result["provider_in_flight"] = db.execute(
                "SELECT count(*) FROM provider_runs WHERE state='in_flight'").fetchone()[0]
    result["needs_reconciliation"] = any(result[k] for k in (
        "running", "unresolved_live", "unresolved_handoff", "provider_in_flight"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "drill", "audit"))
    parser.add_argument("--writers-stopped", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    private = Path(__file__).resolve().parent / "private"
    backup = private / "recovery-backup"
    try:
        if args.action == "backup":
            result = snapshot(private, backup, stopped=args.writers_stopped)
        elif args.action == "drill":
            result = restore(backup, private / "recovery-drill")
        else:
            result = audit(private)
    except (OSError, ValueError, KeyError, sqlite3.Error, TypeError):
        parser.error("Check stopped writers, free space, ledger integrity and unused destination")
    print(json.dumps(result, indent=2))
    return int(result.get("needs_reconciliation", False) or
               (args.action == "audit" and not result["receipt_reports_consistent"]))


if __name__ == "__main__":
    raise SystemExit(main())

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


def validate(db):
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
                validate(dst)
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
            validate(db)
    destination.mkdir(mode=0o700)
    for name in files:
        with closing(readonly(source / name)) as src, closing(sqlite3.connect(destination / name)) as dst:
            src.backup(dst)
            validate(dst)
    return audit(destination)


def audit(private):
    """Return counts only. Local data cannot establish device or cloud acceptance."""
    result = {"ready_to_expand": False, "pilot_receipt": False, "provider_in_flight": 0,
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
    if (private / FILES[1]).exists():
        with closing(readonly(private / FILES[1])) as db:
            validate(db)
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
    return int(result.get("needs_reconciliation", False))


if __name__ == "__main__":
    raise SystemExit(main())

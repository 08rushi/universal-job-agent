"""Single-host cron entry point. Never sends mail or submits applications."""
import argparse
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, time
from importlib.util import find_spec
from pathlib import Path

from engine import CONFIG
from gmail_client import incremental, service
from gmail_tracking import MailTracker
from reporting import IST, build_report, write_report
from scheduler import ROOT, Scheduler, configuration


def cron_credentials(private, settings):
    mode = settings.get("gemini_credentials", "environment")
    if mode == "environment":
        return {}
    if mode != "private_file" or settings.get("ai_providers", {}).get("gemini") != "gemini":
        raise ValueError("Unexpected credential mode")
    path = private / "gemini.json"
    if (private.is_symlink() or path.is_symlink() or not path.is_file()
            or (os.name == "posix" and (private.stat().st_mode | path.stat().st_mode) & 0o077)):
        raise ValueError("Expected private local credentials")
    with path.open("rb") as stream:
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError("Oversized provider configuration")
    data = json.loads(raw)
    required = {"GEMINI_API_KEY", "JOB_AGENT_GEMINI_MODEL", "JOB_AGENT_GEMINI_FREE_TIER"}
    if (not isinstance(data, dict) or set(data) != required
            or not all(isinstance(v, str) for v in data.values())
            or not re.fullmatch(r"[!-~]+", data["GEMINI_API_KEY"])
            or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", data["JOB_AGENT_GEMINI_MODEL"])
            or data["JOB_AGENT_GEMINI_FREE_TIER"] != "confirmed"):
        raise ValueError("Invalid free-tier provider configuration")
    return data


def check(root):
    settings, _ = configuration(root)
    private = root / "private"
    checks = {"storage": os.access(private, os.W_OK) and
              (os.name != "posix" or not private.stat().st_mode & 0o077)}
    providers = settings.get("ai_providers", {})
    credentials = cron_credentials(private, settings) or os.environ
    if "gemini" in providers:
        checks["gemini"] = bool(credentials.get("GEMINI_API_KEY") and
                                re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", credentials.get("JOB_AGENT_GEMINI_MODEL", ""))
                                and credentials.get("JOB_AGENT_GEMINI_FREE_TIER") == "confirmed")
    if "antigravity" in providers:
        checks["antigravity"] = bool(os.getenv("LOCALAPPDATA") and
            (Path(os.environ["LOCALAPPDATA"]) / "agy/bin/agy.exe").is_file())
    if settings.get("gmail"):
        token = private / "gmail_token.json"
        checks["gmail"] = (token.is_file() and not token.is_symlink() and
                           (os.name != "posix" or not token.stat().st_mode & 0o077) and
                           all(find_spec(m) for m in ("googleapiclient", "google_auth_oauthlib")))
    return {"ready": all(checks.values()), "local_checks": checks, "providers": providers,
            "live_submission": False}


def sync_mail(private):
    return incremental(service(private), MailTracker(private / "jobs.sqlite"))


def cycle(root, now=None, *, resume_mail=False):
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    now = now.astimezone(IST)
    settings, worker = configuration(root)
    private = root / "private"
    if os.name == "posix" and private.stat().st_mode & 0o077:
        raise ValueError("Restrict private directory permissions")
    if now.time() < time.fromisoformat(CONFIG["schedule"]):
        return {"state": "early"}
    # Separate lock database so workers can commit their own ledger transactions.
    with closing(sqlite3.connect(private / "cycle.sqlite", timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                return {"state": "busy"}
            raise
        return daily(root, now, settings, worker, resume_mail)


def daily(root, now, settings, worker, resume_mail):
    day = now.date().isoformat()
    private = root / "private"
    scheduler = Scheduler(private / "jobs.sqlite")
    providers = json.dumps(settings.get("ai_providers", {}), sort_keys=True)
    with closing(scheduler.connect()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS daily_operations(
            day TEXT PRIMARY KEY, gmail TEXT, published TEXT, providers TEXT)""")
        db.execute("INSERT OR IGNORE INTO daily_operations(day,providers) VALUES(?,?)", (day, providers))
        mail, published, original = db.execute(
            "SELECT gmail,published,providers FROM daily_operations WHERE day=?", (day,)).fetchone()
    if resume_mail:
        if mail not in ("failed", "truncated") or not settings.get("gmail"):
            raise ValueError("No incomplete Gmail sync")
    else:
        from ai_gateway import scheduled_credentials
        def scheduled_worker(agent):
            if agent != "gemini":
                return worker(agent)
            token = scheduled_credentials.set(cron_credentials(private, settings) or None)
            try:
                return worker(agent)
            finally:
                scheduled_credentials.reset(token)
        scheduler.tick(scheduled_worker, now)
    with closing(scheduler.connect()) as db, db:
        runs = dict(db.execute("SELECT agent,state FROM scheduled_runs WHERE day=?", (day,)))
        states = {a: runs.get(a, "blocked") for a in CONFIG["agents"]}
        if mail is None or resume_mail:
            mail = "disabled"
            if settings.get("gmail"):
                try:
                    mail = "truncated" if sync_mail(private)["truncated"] else "complete"
                except Exception:
                    mail = "failed"
            db.execute("UPDATE daily_operations SET gmail=?,published=NULL WHERE day=?", (mail, day))
    status = {"gmail": mail, "runs": states, "initial_providers": json.loads(original)}
    signature = json.dumps(status, sort_keys=True)
    files = [root / "reports" / day / (a + ".json") for a in [*states, "consolidated"]]
    if not resume_mail and published == signature and all(f.is_file() for f in files):
        return {"state": "already_reported", **status}
    report = build_report(scheduler.path, day)
    report["operations"] = status
    write_report(report, root / "reports")
    with closing(scheduler.connect()) as db, db:
        db.execute("UPDATE daily_operations SET published=? WHERE day=?", (signature, day))
    ok = mail in ("complete", "disabled") and all(s == "complete" for s in states.values())
    return {"state": "complete" if ok else "partial", **status}


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--resume-mail", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = check(ROOT) if args.check else cycle(ROOT, resume_mail=args.resume_mail)
    except Exception as exc:
        result = {"state": "failed", "error": type(exc).__name__}
    if result.get("state") not in ("early", "busy", "already_reported"):
        print(json.dumps({"time": datetime.now(IST).isoformat(), **result}))
    return int(result.get("state") in ("failed", "partial") or result.get("ready") is False)


if __name__ == "__main__":
    raise SystemExit(main())

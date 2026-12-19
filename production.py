"""Read-only local evidence inventory. Never approves deployment or an application."""
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess

from deployment.install import ENTRY
from engine import CONFIG
from operations import check, TICK_STATES
from recovery import audit, readonly
from reporting import IST

INVALID = (OSError, ValueError, TypeError, AttributeError, KeyError, sqlite3.Error,
           ImportError, OverflowError, RecursionError)


def read_json(path, limit=1_000_000):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > limit:
        raise ValueError("Unexpected input")
    return json.loads(path.read_text(encoding="utf8"))


def cron_installed(root):
    if root != Path.home() / "universal-job-agent" or not os.environ.get("ANDROID_ROOT"):
        return False
    boot = Path.home() / ".termux/boot/universal-job-agent"
    if (not boot.is_file() or boot.is_symlink() or not os.access(boot, os.X_OK)
            or boot.read_bytes() != (root / "deployment/termux-boot.sh").read_bytes()):
        return False
    jobs = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True, timeout=5)
    daemon = subprocess.run(["pgrep", "-x", "crond"], capture_output=True, timeout=5)
    return jobs.stdout.splitlines().count(ENTRY) == 1 and daemon.returncode == 0


def daily_evidence(root, day):
    folder = root / "reports" / day
    report = read_json(folder / "consolidated.json", 25_000_000)
    with closing(readonly(root / "private/jobs.sqlite")) as db:
        db.execute("BEGIN")
        runs = dict(db.execute("SELECT agent,state FROM scheduled_runs WHERE day=?", (day,)))
        mail, published = db.execute(
            "SELECT gmail,published FROM daily_operations WHERE day=?", (day,)).fetchone()
        expected = {agent: "complete" for agent in CONFIG["agents"]}
        operations = report["operations"]
        if (runs != expected or report["date"] != day or operations["runs"] != runs
                or json.loads(published) != operations or mail != operations["gmail"]):
            return False, False
        for agent in expected:
            copy = read_json(folder / (agent + ".json"), 25_000_000)
            if copy != dict(report["agents"][agent], date=day, agent=agent):
                return False, False
        synced = mail == "complete" and bool(db.execute(
            "SELECT 1 FROM gmail_cursor WHERE page IS NULL AND until_ts IS NULL").fetchone())
        return mail == "disabled" or synced, synced


def tick_evidence(private, now):
    try:
        data = read_json(private/"last_tick.json", 512)
        if data["state"] not in TICK_STATES:
            return None
        stamp = datetime.fromisoformat(data["time"])
        age = (now - stamp).total_seconds()
        return {"state": data["state"], "time": stamp.astimezone(IST).isoformat(), "recent": 0 <= age <= 900}
    except INVALID:
        return None


def inspect_host(root, now=None):
    day = (now or datetime.now(IST)).astimezone(IST).date().isoformat()
    result = dict(last_tick=None, day_ist=day, scheduler_configured=False, termux_installed=False,
                  today_complete=False, gmail_synced=False, providers_verified=False,
                  reviewer_key_present=False, private_resume_present=False,
                  pilot_verified=False, reconciliation_pending=None, ledger_valid=False,
                  locked_screen_and_reboot="requires_witness", automatic_submission=False)
    private = root / "private"
    if not private.is_dir() or private.is_symlink():
        return result
    result["last_tick"] = tick_evidence(private, now or datetime.now(IST))
    try:
        result["scheduler_configured"] = check(root)["ready"]
    except INVALID:
        pass
    try:
        result["termux_installed"] = cron_installed(root)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        pass
    try:
        answers = read_json(private / "candidate_answers.json")
        resume = (root / answers["resume"]).resolve(strict=True)
        result["private_resume_present"] = (resume.is_relative_to(private.resolve()) and resume.is_file()
            and resume.suffix.lower() in (".pdf", ".docx") and 0 < resume.stat().st_size <= 20_000_000)
    except INVALID:
        pass
    try:
        key = private / "reviewer.pub"
        result["reviewer_key_present"] = (not key.is_symlink() and key.is_file() and key.stat().st_size <= 128
            and bool(re.fullmatch("[0-9a-f]{64}", key.read_text(encoding="ascii").strip())))
    except INVALID:
        pass
    try:
        state = audit(private)
        result.update(ledger_valid=True, reconciliation_pending=state["needs_reconciliation"],
                      pilot_verified=state["pilot_receipt"] and state["receipt_reports_consistent"])
    except INVALID:
        pass
    try:
        result["today_complete"], result["gmail_synced"] = daily_evidence(root, day)
    except INVALID:
        pass
    try:
        with closing(readonly(private / "provider_runs.sqlite")) as db:
            validated = {a for a, in db.execute(
                "SELECT provider FROM provider_runs WHERE day=? AND state='response_validated'", (day,))}
            result["providers_verified"] = set(CONFIG["agents"]) <= validated
            result["validated_today"] = sorted(validated.intersection(CONFIG["agents"]))
    except INVALID:
        pass
    return result


if __name__ == "__main__":
    result = inspect_host(Path(__file__).resolve().parent)
    print(json.dumps(result, indent=2))
    required = ("scheduler_configured", "termux_installed", "today_complete", "gmail_synced",
                "providers_verified", "pilot_verified", "ledger_valid")
    tick = result["last_tick"]
    active = tick and tick["recent"] and tick["state"] in ("complete", "already_reported")
    raise SystemExit(int(not active or not all(result[k] for k in required) or result["reconciliation_pending"]))

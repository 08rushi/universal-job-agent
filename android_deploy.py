"""Run a temporary rehearsal or activate an existing primary inside Termux."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from deployment.install import manage
from operations import check, cycle
from production import cron_installed, daily_evidence
from recovery import audit
from reporting import IST
from scheduler import Scheduler

ROOT = Path(__file__).resolve().parent


def trial(parent, *, public=False):
    """Exercise the installed code without touching the primary or invoking providers."""
    with TemporaryDirectory(dir=parent, prefix=".device-trial-") as tmp:
        root = Path(tmp)
        private = root / "private"
        private.mkdir(mode=0o700)
        (private/"profile.json").write_text('{"skills":["react","javascript"],"experience_years":3}')
        if public:
            sources = [dict(kind="greenhouse", board="gitlab", company="GitLab"),
                       dict(kind="lever", board="zoox", company="Zoox")]
        else:
            sources = [dict(kind="json", path="private/jobs.json")]
            job = dict(company="Fixture", title="Developer", url="https://example.invalid/role",
                       required_skills=["React"], employment_type="full-time", location="Pune",
                       annual_salary_min_inr=1200000, employer_id="fixture", requisition_id="1")
            (private/"jobs.json").write_text(json.dumps([job, job]))
        settings = dict(enabled=True, host_role="primary", gmail=False, ai_providers={}, sources=sources)
        (private/"scheduler.json").write_text(json.dumps(settings))
        due = datetime.now(IST).replace(hour=8, minute=0, second=0, microsecond=0)
        day = due.date().isoformat()
        if cycle(root, due-timedelta(seconds=1))["state"] != "early":
            raise ValueError("Early schedule")
        if cycle(root, due)["state"] != "complete":
            raise ValueError("Worker failure")
        scheduler = Scheduler(private/"jobs.sqlite")
        before = scheduler.history()
        replay = cycle(root, due+timedelta(hours=2))
        if (len(before) != 3 or replay["state"] != "already_reported" or scheduler.history() != before
                or daily_evidence(root, day) != (True, False)):
            raise ValueError("Rehearsal evidence mismatch")
        report = json.loads((root/"reports"/day/"consolidated.json").read_text(encoding="utf8"))
        totals = report["totals"]
        counts = [row["discovered_observations"] for row in report["agents"].values()]
        if (totals["submitted"] or (not public and totals["reserved"] != 1)
                or len(set(counts)) != 1 or not counts[0]):
            raise ValueError("Rehearsal counts mismatch")
        return dict(mode="isolated_public" if public else "isolated_fixture", simulated_clock=True,
                    observations_per_worker=counts[0], replay_blocked=True, **totals)


def validate_target(root):
    if (not os.environ.get("ANDROID_ROOT") or not Path("/system/bin/getprop").is_file()
            or root != Path.home() / "universal-job-agent" or root.is_symlink()
            or (root/"private").is_symlink() or (root/"reports").is_symlink()):
        raise ValueError("Expected private Termux checkout")
    for command in ("termux-wake-lock", "crontab", "crond", "pgrep", "python", "sh"):
        if not shutil.which(command):
            raise ValueError("Missing Termux command")


def ensure_ledger(root, first_install):
    private = root / "private"
    ledger = private / "jobs.sqlite"
    if any((private/name).is_symlink() for name in ("jobs.sqlite", "provider_runs.sqlite", "cycle.sqlite")):
        raise ValueError("Linked ledger")
    if ledger.is_file():
        if first_install:
            raise ValueError("Ledger already present")
        return
    if not first_install:
        raise ValueError("Missing primary ledger")
    if ((root/"reports").exists() or any(
            ".sqlite" in p.name or p.name.startswith(("recovery-", "scheduler.log"))
            or p.name in ("last_tick.json", "receipt.json", "challenge.json")
            for p in private.iterdir())):
        raise ValueError("Prior activity found. Recover the original ledger.")
    with ledger.open("xb"):
        pass
    Scheduler(ledger)


def activate(root, *, first_install=False):
    validate_target(root)
    private = root/"private"
    if not check(root)["ready"]:
        raise ValueError("Failed private configuration check")
    trial(root)
    ensure_ledger(root, first_install)
    with closing(sqlite3.connect(private/"cycle.sqlite", timeout=0)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        if audit(private)["needs_reconciliation"]:
            raise ValueError("Reconcile previous work")
        subprocess.run(["sh", "deployment/termux-boot.sh"], cwd=root, check=True,
                       timeout=20, capture_output=True)
        manage(root.parent, False, verify=lambda: cron_installed(root))
    return {"installed": True, "device_trial": "pending", "automatic_submission": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["trial", "public-trial", "activate"])
    parser.add_argument("--first-install", action="store_true", help="Initialize only a new primary")
    args = parser.parse_args()
    if args.first_install and args.action != "activate":
        parser.error("--first-install only applies to activate")
    os.umask(0o077)
    try:
        result = activate(ROOT, first_install=args.first_install) if args.action == "activate" else trial(ROOT, public=args.action == "public-trial")
    except (ValueError, RuntimeError, OSError, TypeError, KeyError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(json.dumps({"action": args.action, "error": type(exc).__name__,
                          "next": "Check configuration, ledger, cron and boot files before retrying."}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

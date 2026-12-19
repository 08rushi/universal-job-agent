import json
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from operations import cycle, check
from reporting import IST
from gmail_client import incremental
from gmail_tracking import MailTracker
from scheduler import Scheduler


class OperationsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.private = self.root / "private"
        self.private.mkdir(mode=0o700)
        self.db = self.private / "jobs.sqlite"
        self.now = datetime.now(IST).replace(hour=8, minute=0, second=0, microsecond=0)
        self.folder = self.root / "reports" / self.now.date().isoformat()
        self.settings = dict(enabled=True, host_role="primary",
                             sources=[dict(kind="json", path="private/jobs.json")])
        self.configure()
        (self.private / "profile.json").write_text('{"skills":["react"],"experience_years":3}')
        job = dict(company="Example", title="React Developer", url="https://example.com/a",
                   required_skills=["React"], employment_type="full-time", annual_salary_min_inr=1200000,
                   location="Pune", employer_id="example", requisition_id="1")
        (self.private / "jobs.json").write_text(json.dumps([job]))

    def configure(self, **updates):
        self.settings.update(updates)
        (self.private / "scheduler.json").write_text(json.dumps(self.settings))

    def report(self):
        return json.loads((self.folder / "consolidated.json").read_text(encoding="utf8"))

    def test_due_restart_and_delivery(self):
        self.assertTrue(check(self.root)["ready"])
        self.assertFalse(self.db.exists())
        self.assertEqual(cycle(self.root, self.now - timedelta(seconds=1))["state"], "early")
        self.assertEqual(cycle(self.root, self.now)["state"], "complete")
        self.assertEqual(len(list(self.folder.glob("*.json"))), 4)
        self.assertEqual(self.report()["totals"]["reserved"], 1)
        self.assertEqual(self.report()["totals"]["submitted"], 0)
        self.assertEqual(cycle(self.root, self.now)["state"], "already_reported")
        (self.folder / "gemini.json").unlink()
        cycle(self.root, self.now)
        self.assertTrue((self.folder / "gemini.json").is_file())
        self.assertEqual(len(Scheduler(self.db).history()), 3)

    def test_invalid_configuration(self):
        for opts in [dict(enabled=False), dict(host_role="standby"), dict(gmail="yes"),
                     dict(sources=[dict(kind="json", path="../other.json")])]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                original = self.settings.copy()
                self.configure(**opts)
                self.settings = original
                cycle(self.root, self.now)
        self.assertFalse(self.db.exists())

    def test_report_failure_replays_only_delivery(self):
        self.configure(gmail=True)
        with patch("operations.sync_mail", return_value={"truncated": False}) as mail:
            with patch("operations.write_report", side_effect=OSError), self.assertRaises(OSError):
                cycle(self.root, self.now)
            cycle(self.root, self.now + timedelta(hours=4))
            mail.assert_called_once()
        self.assertEqual(self.report()["operations"]["gmail"], "complete")
        self.assertEqual(sum(a["run_count"] for a in self.report()["agents"].values()), 3)

    def test_mail_failure_isolated_and_redacted(self):
        self.configure(gmail=True)
        with patch("operations.sync_mail", side_effect=RuntimeError("SECRET")):
            result = cycle(self.root, self.now)
        self.assertEqual(result["state"], "partial")
        self.assertEqual(self.report()["operations"]["gmail"], "failed")
        self.assertNotIn("SECRET", str(result) + str(self.report()))
        with patch("operations.sync_mail", return_value={"truncated": False}):
            cycle(self.root, self.now, resume_mail=True)
        self.assertEqual(self.report()["operations"]["gmail"], "complete")
        self.assertEqual(sum(a["run_count"] for a in self.report()["agents"].values()), 3)
        self.assertEqual(len(Scheduler(self.db).history()), 3)

    def test_local_retention_preserves_pending_and_matched(self):
        from gmail_review import Review
        review = Review(self.db)
        review.tracker.ledger.add_job("one", "https://example.invalid/job", "Example", "Developer", ["react"])
        for key in ("old", "pending", "matched", "today"):
            review.tracker.ingest({"id": key, "internalDate": "1"})
        review.decide("old", "dismissed")
        review.decide("today", "dismissed")
        review.decide("matched", "matched", "one")
        with closing(review.tracker.ledger.connect()) as db, db:
            db.execute("UPDATE mail_reviews SET reviewed_at='2020-01-01' WHERE message_id!='today'")
        self.assertEqual(review.prune_dismissed(90), 1)
        self.assertFalse(review.tracker.contains("old"))
        for key in ("pending", "matched", "today"):
            self.assertTrue(review.tracker.contains(key))

    def test_overnight_mail_and_repeated_truncation(self):
        self.configure(gmail=True)
        ids = iter(["one", "two"])
        def add_page(private):
            yesterday = self.now - timedelta(hours=16)
            MailTracker(self.db).ingest({"id": next(ids), "internalDate": int(yesterday.timestamp()*1000)})
            return {"truncated": True}
        with patch("operations.sync_mail", side_effect=add_page):
            cycle(self.root, self.now)
            result = cycle(self.root, self.now, resume_mail=True)
        self.assertEqual(result["state"], "partial")
        self.assertEqual(self.report()["email_hints"], [])
        self.assertEqual(self.report()["newly_imported_hints"], [{"category": "review", "count": 2}])

    def test_legacy_mailbox_requires_confirmation(self):
        tracker = MailTracker(self.db)
        tracker.ingest({"id": "legacy"})
        api = MagicMock()
        users = api.users.return_value
        users.getProfile.return_value.execute.return_value = {"emailAddress": "a@example.invalid"}
        users.messages.return_value.list.return_value.execute.return_value = {}
        with self.assertRaises(ValueError):
            incremental(api, tracker)
        users.messages.return_value.list.assert_not_called()
        incremental(api, tracker, confirm_existing=True)

    def test_overlap(self):
        with closing(sqlite3.connect(self.private / "cycle.sqlite")) as lock:
            lock.execute("BEGIN IMMEDIATE")
            self.assertEqual(cycle(self.root, self.now)["state"], "busy")
        self.assertFalse(self.db.exists())

    def test_mail_cursor_restart_and_account_boundary(self):
        api = MagicMock()
        users = api.users.return_value
        users.getProfile.return_value.execute.return_value = {"emailAddress": "a@example.invalid"}
        pages = users.messages.return_value.list
        pages.return_value.execute.side_effect = [{"nextPageToken": "two"}, OSError(), {}, {}]
        tracker = MailTracker(self.db)
        self.assertTrue(incremental(api, tracker, max_pages=1)["truncated"])
        with self.assertRaises(OSError):
            incremental(api, tracker)
        incremental(api, MailTracker(self.db))
        self.assertEqual(pages.call_args.kwargs["pageToken"], "two")
        self.assertEqual(pages.call_args.kwargs["q"], pages.call_args_list[0].kwargs["q"])
        incremental(api, tracker)
        self.assertIsNone(pages.call_args.kwargs["pageToken"])
        users.getProfile.return_value.execute.return_value = {"emailAddress": "b@example.invalid"}
        with self.assertRaises(ValueError):
            incremental(api, tracker)

    def test_termux_install_repeat_and_remove(self):
        from deployment.install import manage
        import subprocess
        home = self.root
        repo = home / "universal-job-agent"
        (repo / "deployment").mkdir(parents=True)
        (repo / "deployment/termux-boot.sh").write_text("# boot")
        cron = "0 0 * * * old-job\n"
        def run(args, **kwargs):
            nonlocal cron
            if args[-1] == "-":
                cron = kwargs["input"]
            return subprocess.CompletedProcess(args, 0, cron, "")
        manage(home, False, run)
        manage(home, False, run)
        self.assertEqual(cron.count("termux-tick.sh"), 1)
        boot = home / ".termux/boot/universal-job-agent"
        boot.write_text("changed")
        with self.assertRaises(ValueError):
            manage(home, True, run)
        boot.write_text("# boot")
        manage(home, True, run)
        self.assertEqual(cron, "0 0 * * * old-job\n")
        self.assertFalse(boot.exists())

    def test_failed_cron_install_removes_only_new_boot_file(self):
        import subprocess
        from deployment.install import manage
        source = self.root/"universal-job-agent/deployment/termux-boot.sh"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"# fixture")
        boot = self.root/".termux/boot/universal-job-agent"
        for existing in (False, True):
            if existing:
                boot.parent.mkdir(parents=True, exist_ok=True)
                boot.write_bytes(source.read_bytes())
            runner = MagicMock(side_effect=[subprocess.CompletedProcess([],0,"",""),
                                             subprocess.CalledProcessError(1, ["crontab"])])
            with self.assertRaises(subprocess.CalledProcessError):
                manage(self.root, False, runner)
            self.assertEqual(boot.exists(), existing)

    def test_unknown_crontab_error_preserves_jobs(self):
        from deployment.install import manage
        run = MagicMock()
        run.return_value.returncode = 1
        run.return_value.stderr = "Permission denied"
        with self.assertRaises(RuntimeError):
            manage(self.root, False, run)
        run.assert_called_once()

    def test_provider_failure_isolated(self):
        from scheduler import configuration
        settings, real = configuration(self.root)
        def worker(agent):
            result = real(agent)
            if agent == "gemini":
                result["review"] = [{"analysis_status": "failed"}]
            return result
        with patch("operations.configuration", return_value=(settings, worker)):
            self.assertEqual(cycle(self.root, self.now)["state"], "partial")
        states = self.report()["operations"]["runs"]
        self.assertEqual(states["gemini"], "partial")
        self.assertEqual(list(states.values()).count("complete"), 2)

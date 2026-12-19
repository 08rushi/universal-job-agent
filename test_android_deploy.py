import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from android_deploy import activate, trial


class AndroidDeploymentTests(unittest.TestCase):
    def test_isolated_rehearsal(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = trial(root)
            self.assertEqual(result["reserved"], 1)
            self.assertTrue(result["replay_blocked"])
            self.assertEqual(result["submitted"], 0)
            self.assertEqual(list(root.iterdir()), [])

    def test_tick_evidence_is_recent_and_redacted(self):
        from datetime import datetime, timedelta
        from reporting import IST
        from operations import record_tick
        from production import tick_evidence
        with TemporaryDirectory() as tmp:
            private = Path(tmp)
            now = datetime.now(IST)
            record_tick(private, {"state":"already_reported", "private":"secret"}, now)
            self.assertEqual(tick_evidence(private, now)["state"], "already_reported")
            self.assertFalse(tick_evidence(private, now+timedelta(minutes=16))["recent"])
            self.assertFalse(tick_evidence(private, now-timedelta(minutes=1))["recent"])
            self.assertNotIn("secret", (private/"last_tick.json").read_text())
            (private/"last_tick.json").write_text('{"state":"private"}')
            self.assertIsNone(tick_evidence(private, now))

    def test_failed_install_verification_restores_cron(self):
        from deployment.install import manage
        import subprocess
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            source = home / "universal-job-agent/deployment/termux-boot.sh"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"# boot")
            old = "0 0 * * * unrelated\n"
            cron = old
            def run(argv, **kwargs):
                nonlocal cron
                if argv[-1] == "-":
                    cron = kwargs["input"]
                return subprocess.CompletedProcess(argv, 0, cron, "")
            with self.assertRaises(RuntimeError):
                manage(home, False, run, verify=lambda: False)
            self.assertEqual(cron, old)
            self.assertFalse((home/".termux/boot/universal-job-agent").exists())

    def test_ambiguous_crontab_timeout(self):
        from deployment.install import manage
        import subprocess
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            source = home / "universal-job-agent/deployment/termux-boot.sh"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"# boot")
            original = "0 1 * * * existing\n"
            cron = original
            def run(argv, **kwargs):
                nonlocal cron
                if argv[-1] == "-":
                    cron = kwargs["input"]
                    if cron != original:
                        raise subprocess.TimeoutExpired(argv, 15)
                return subprocess.CompletedProcess(argv, 0, cron, "")
            with self.assertRaises(subprocess.TimeoutExpired):
                manage(home, False, run)
            self.assertEqual(cron, original)
            self.assertFalse((home/".termux/boot/universal-job-agent").exists())

    def test_ledger_loss_never_reinitializes(self):
        from android_deploy import ensure_ledger
        from scheduler import require_primary_ledger
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root/"private"
            private.mkdir(mode=0o700)
            with self.assertRaises(ValueError):
                ensure_ledger(root, False)
            for marker in ("provider_runs.sqlite", "last_tick.json", "recovery-backup", "cycle.sqlite"):
                path = private/marker
                path.touch()
                with self.assertRaises(ValueError):
                    ensure_ledger(root, True)
                path.unlink()
            self.assertFalse((private/"jobs.sqlite").exists())
            with self.assertRaises(ValueError):
                require_primary_ledger(private)
            ensure_ledger(root, True)
            require_primary_ledger(private)
            ensure_ledger(root, False)
            with self.assertRaises(ValueError):
                ensure_ledger(root, True)

    def test_history_and_manual_runs_cannot_recreate_missing_ledger(self):
        import scheduler
        import operations
        import io
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root/"private"
            private.mkdir(mode=0o700)
            (private/"profile.json").write_text('{"skills":["react"]}')
            (private/"jobs.json").write_text("[]")
            (private/"scheduler.json").write_text(json.dumps(dict(enabled=True, host_role="primary",
                sources=[dict(kind="json", path="private/jobs.json")])))
            with patch("operations.ROOT", root), patch("sys.argv", ["operations.py"]), patch("sys.stdout", io.StringIO()), patch("os.umask"):
                self.assertEqual(operations.main(), 1)
            with patch("scheduler.DB", private/"jobs.sqlite"), patch("scheduler.Scheduler") as constructor, patch("sys.argv", ["scheduler.py", "--history"]), patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit):
                    scheduler.main()
                constructor.assert_not_called()
            self.assertFalse((private/"jobs.sqlite").exists())

    def test_non_termux_never_activates(self):
        with patch.dict("os.environ", {}, clear=True), patch("android_deploy.manage") as manage:
            with self.assertRaises(ValueError):
                activate(Path.cwd())
            manage.assert_not_called()

    def test_incomplete_configuration_never_activates(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("android_deploy.validate_target"), patch("android_deploy.manage") as manage:
                with self.assertRaises((OSError, ValueError)):
                    activate(root)
                manage.assert_not_called()

    def test_credential_files_not_in_rehearsal(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"private").mkdir()
            token = root/"private/gmail_token.json"
            token.write_text("PRIVATE")
            with patch("operations.sync_mail") as sync:
                result = trial(root)
            sync.assert_not_called()
            self.assertNotIn("PRIVATE", json.dumps(result))
            self.assertEqual(token.read_text(), "PRIVATE")
            self.assertFalse((root/"private/jobs.sqlite").exists())

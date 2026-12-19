import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_discovery import Source
from public_feeds import probe
from production import inspect_host
from reporting import IST
from operations import cycle


class ProductionTests(unittest.TestCase):
    def test_public_probe_isolates_errors_and_redacts(self):
        valid = {"company":"Example","title":"PRIVATE","url":"https://example.org/job",
                 "employer_id":"example","requisition_id":"1","location":"Pune"}
        result = probe([Source("one", [valid, valid]), Source("two", None), Source("three", [])])
        self.assertFalse(result["healthy"])
        self.assertEqual(result["feeds"][0]["unique"], 1)
        self.assertEqual(result["feeds"][0]["duplicates"], 1)
        self.assertEqual([r["status"] for r in result["feeds"]], ["ok", "error", "empty"])
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertNotIn("example.org", json.dumps(result))
        self.assertFalse(probe([])["healthy"])

    def test_missing_host_is_read_only(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            status = inspect_host(root)
            self.assertFalse(status["scheduler_configured"])
            self.assertFalse(status["pilot_verified"])
            self.assertFalse(status["today_complete"])
            self.assertEqual(list(root.iterdir()), [])

    def test_daily_evidence_freshness_and_corruption(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir(mode=0o700)
            (private/"profile.json").write_text('{"skills":["react"],"experience_years":3}')
            (private/"jobs.json").write_text("[]")
            (private/"scheduler.json").write_text(json.dumps(dict(enabled=True, host_role="primary",
                sources=[dict(kind="json", path="private/jobs.json")])))
            now = datetime.now(IST).replace(hour=8, minute=0, second=0)
            cycle(root, now)
            status = inspect_host(root, now)
            self.assertTrue(status["today_complete"])
            self.assertFalse(status["gmail_synced"])
            self.assertFalse(status["pilot_verified"])
            self.assertFalse(status["providers_verified"])
            self.assertFalse(inspect_host(root, now + timedelta(days=1))["today_complete"])
            folder = root / "reports" / now.date().isoformat()
            (folder/"gemini.json").write_text("PRIVATE")
            status = inspect_host(root, now)
            self.assertFalse(status["today_complete"])
            self.assertNotIn("PRIVATE", json.dumps(status))

    def test_scheduled_workers_share_one_public_fetch_per_cycle(self):
        from scheduler import configuration
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir(mode=0o700)
            (private/"profile.json").write_text('{"skills":["react"]}')
            (private/"scheduler.json").write_text(json.dumps(dict(enabled=True, host_role="primary",
                sources=[dict(kind="greenhouse", board="example", company="Example")])))
            with patch("scheduler.GreenhouseSource.fetch", return_value=[]) as fetch:
                for _ in range(2):
                    _, worker = configuration(root)
                    for agent in ("chatgpt", "gemini", "antigravity"):
                        worker(agent)
                self.assertEqual(fetch.call_count, 2)
            with patch("scheduler.GreenhouseSource.fetch", side_effect=OSError("private")) as fetch:
                _, worker = configuration(root)
                for agent in ("chatgpt", "gemini", "antigravity"):
                    result = worker(agent)
                    self.assertTrue(result["errors"])
                    self.assertNotIn("private", str(result["errors"]))
                fetch.assert_called_once()

    def test_private_provider_config_does_not_leak_or_mix_credentials(self):
        from scheduler import cron_credentials
        with TemporaryDirectory() as tmp:
            private = Path(tmp)
            secrets = private / "gemini.json"
            settings = {"ai_providers": {"gemini": "gemini"}, "gemini_credentials": "private_file"}
            sample = {"GEMINI_API_KEY": "fixture-secret", "JOB_AGENT_GEMINI_MODEL": "gemini-fixture",
                      "JOB_AGENT_GEMINI_FREE_TIER": "confirmed"}
            secrets.write_text(json.dumps(sample))
            secrets.chmod(0o600)
            self.assertEqual(cron_credentials(private, settings), sample)
            self.assertEqual(cron_credentials(private, {}), {})
            for bad in ({**sample, "PATH":"unsafe"}, {**sample, "JOB_AGENT_GEMINI_FREE_TIER":"no"},
                        {"GEMINI_API_KEY":"fixture-secret"}):
                secrets.write_text(json.dumps(bad))
                with self.assertRaises(ValueError) as error:
                    cron_credentials(private, settings)
                self.assertNotIn("fixture-secret", str(error.exception))

    def test_cron_credentials_scoped_to_gemini_only(self):
        from ai_gateway import scheduled_credentials
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir(mode=0o700)
            settings = {"ai_providers": {"gemini": "gemini"}, "gemini_credentials": "private_file"}
            sample = {"GEMINI_API_KEY": "fixture-secret", "JOB_AGENT_GEMINI_MODEL": "gemini-fixture",
                      "JOB_AGENT_GEMINI_FREE_TIER": "confirmed"}
            path = private/"gemini.json"
            path.write_text(json.dumps(sample))
            path.chmod(0o600)
            observed = {}
            def worker(agent, *args, **kwargs):
                observed[agent] = scheduled_credentials.get()
                if agent == "gemini":
                    raise RuntimeError("fixture-secret")
                return {"mode": "dry-run", "submitted": 0, "reserved": []}
            settings.update(enabled=True, host_role="primary", sources=[dict(kind="json", path="private/jobs.json")])
            (private/"scheduler.json").write_text(json.dumps(settings))
            (private/"profile.json").write_text('{"skills":["react"]}')
            (private/"jobs.json").write_text("[]")
            with patch("scheduler.run", side_effect=worker), patch.dict("os.environ", GEMINI_API_KEY="ambient"):
                result = cycle(root, datetime.now(IST).replace(hour=9))
            self.assertEqual(observed, {"chatgpt": None, "antigravity": None, "gemini": sample})
            self.assertIsNone(scheduled_credentials.get())
            self.assertNotIn("fixture-secret", json.dumps(result))
            self.assertEqual(result["state"], "partial")

    def test_direct_scheduler_honors_selected_credentials(self):
        from scheduler import configuration
        from ai_gateway import scheduled_credentials
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir(mode=0o700)
            settings = dict(enabled=True, host_role="primary", gemini_credentials="private_file",
                            ai_providers={"gemini":"gemini"}, sources=[dict(kind="json", path="private/jobs.json")])
            (private/"scheduler.json").write_text(json.dumps(settings))
            (private/"profile.json").write_text('{"skills":["react"]}')
            (private/"jobs.json").write_text("[]")
            key = private/"gemini.json"
            key.write_text(json.dumps(dict(GEMINI_API_KEY="file", JOB_AGENT_GEMINI_MODEL="gemini-fixture",
                                           JOB_AGENT_GEMINI_FREE_TIER="confirmed")))
            key.chmod(0o600)
            with patch.dict("os.environ", GEMINI_API_KEY="ambient"), patch("scheduler.run",
                    side_effect=lambda *a, **kw: scheduled_credentials.get()):
                _, worker = configuration(root)
                self.assertEqual(worker("gemini")["GEMINI_API_KEY"], "file")
                self.assertIsNone(worker("chatgpt"))
                self.assertIsNone(scheduled_credentials.get())
                key.unlink()
                with self.assertRaises(ValueError):
                    worker("gemini")

    def test_bad_reviewer_and_resume(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir()
            (private/"reviewer.pub").write_text("not-a-key")
            (private/"candidate_answers.json").write_text('{"resume":"outside.pdf"}')
            (root/"outside.pdf").write_bytes(b"%PDF-outside")
            result = inspect_host(root)
            self.assertFalse(result["reviewer_key_present"])
            self.assertFalse(result["private_resume_present"])

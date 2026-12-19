import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from coordination import Coordinator
from scheduler import Scheduler
from operations import IST, datetime
from recovery import snapshot, restore, audit


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private = Path(tmp.name) / "private"
        self.private.mkdir(mode=0o700)
        self.db = self.private / "jobs.sqlite"
        self.out = self.private / "backup"
        self.restored = self.private / "drill"
        self.now = datetime.now(IST).replace(hour=9)
        self.worker = lambda a: dict(reserved=[], submitted=0, mode="dry-run")
        Scheduler(self.db).tick(self.worker, self.now)
        Coordinator(self.private / "provider_runs.sqlite").reserve_attempt("gemini")
        (self.private / "gmail_token.json").write_text("PRIVATE")

    def test_drill_preserves_claims_and_budgets(self):
        snapshot(self.private, self.out, stopped=True)
        self.assertEqual({p.name for p in self.out.iterdir()}, {"jobs.sqlite","provider_runs.sqlite","manifest.json"})
        restore(self.out, self.restored)
        self.assertEqual(Scheduler(self.restored/"jobs.sqlite").tick(self.worker, self.now), [])
        self.assertIsNone(Coordinator(self.restored/"provider_runs.sqlite").reserve_attempt("gemini"))
        with self.assertRaises(FileExistsError):
            restore(self.out, self.private)
        self.assertNotIn("PRIVATE", str(audit(self.restored)))

    def test_reject_empty_and_unrelated_database(self):
        self.db.write_bytes(b"")
        with self.assertRaises(ValueError):
            snapshot(self.private, self.out, stopped=True)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE unrelated(id INTEGER)")
        with self.assertRaises(ValueError):
            audit(self.private)

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            snapshot(self.private, self.out)
        with closing(sqlite3.connect(self.private/"cycle.sqlite")) as db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError):
                snapshot(self.private, self.out, stopped=True)
        snapshot(self.private, self.out, stopped=True)
        (self.out / "jobs.sqlite").write_bytes(b"broken")
        with self.assertRaises(ValueError):
            restore(self.out, self.restored)
        self.assertFalse(self.restored.exists())

    def test_readiness_fails_closed(self):
        self.assertFalse(audit(self.private)["ready_to_expand"])
        self.assertEqual(audit(self.private)["provider_in_flight"], 1)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE scheduled_runs SET state='running' WHERE agent='gemini'")
        result = audit(self.private)
        self.assertEqual(result["running"], 1)
        self.assertFalse(result["pilot_receipt"])
        self.assertFalse(result["ready_to_expand"])

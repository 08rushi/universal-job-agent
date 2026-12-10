import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from submission import Submission

class DurableSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"jobs.sqlite"
        self.s=Submission(self.path)
        profile={"skills":["react"],"experience_years":3}
        job={"company":"Fixture","title":"Developer","url":"https://example.invalid/job",
             "required_skills":["react"],"employment_type":"full-time",
             "annual_salary_min_inr":1200000,"location":"Pune"}
        self.s.execution.queue.enqueue(job,profile)
        self.key=self.s.execution.queue.allocate("gemini",profile)["job_key"]
        self.s.execution.transition(self.key,"gemini","prepared","fixture")

    def test_restart_reconcile(self):
        self.s.begin(self.key,"gemini")
        reopened=Submission(self.path)
        self.assertEqual(reopened.pending()[0]["state"],"in_flight")
        with self.assertRaises(ValueError):
            reopened.begin(self.key,"gemini")
        with self.assertRaises(ValueError):
            reopened.execution.dry_run(self.key,"gemini")
        reopened.mark_interrupted(self.key,"gemini")
        with self.assertRaises(ValueError):
            reopened.reconcile(self.key,"gemini",expected="simulated_unknown",http_status=200)
        with self.assertRaises(ValueError):
            reopened.reconcile(self.key,"chatgpt",expected="simulated_unknown",http_status=200,receipt="fixture",verified=True)
        result=reopened.reconcile(self.key,"gemini",expected="simulated_unknown",http_status=200,receipt="fixture",verified=True)
        self.assertFalse(result["submitted"])
        self.assertEqual(reopened.pending(),[])
        self.assertEqual([e["state"] for e in reopened.history(self.key)],["in_flight","simulated_unknown","simulated_confirmed"])
        with closing(reopened.ledger.connect()) as db:
            digest=db.execute("SELECT receipt_hash FROM simulated_attempts").fetchone()[0]
            self.assertEqual(len(digest),64)
            self.assertNotEqual(digest,"fixture")

    def test_concurrent_finish(self):
        self.s.begin(self.key,"gemini")
        def finish(_):
            try:
                self.s.finish(self.key,"gemini",200,"fixture",True)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(finish,range(6))),1)
        self.assertEqual(len(self.s.history(self.key)),2)

    def test_invalid_receipt_and_live_gate(self):
        with self.assertRaises(RuntimeError):
            self.s.execute_live(self.key,"gemini")
        self.assertIsNone(self.s.status(self.key))
        with self.assertRaises(ValueError):
            self.s.execute_fixture(self.key,"gemini",{"unexpected":True})
        self.assertIsNone(self.s.status(self.key))
        result=self.s.execute_fixture(self.key,"gemini",{"http_status":200,"receipt":"fixture","verified":"true"})
        self.assertEqual(result["state"],"simulated_unknown")
        self.assertFalse(result["submitted"])

    def test_challenge_and_stale_reconciliation(self):
        result=self.s.execute_fixture(self.key,"gemini",{"http_status":200,"receipt":"fixture","verified":True,"challenge":True})
        self.assertEqual(result["state"],"simulated_unknown")
        with self.assertRaises(ValueError):
            self.s.reconcile(self.key,"gemini",expected="in_flight",http_status=200,receipt="fixture",verified=True)
        self.assertEqual(self.s.status(self.key),"simulated_unknown")

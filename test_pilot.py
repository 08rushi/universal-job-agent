import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import test_assisted_application as fixtures
from portals.browser_validation import fingerprint
from reporting import build_report, IST
from pilot import challenge, reconcile, canonical
from live_submission import execute_greenhouse, recover_interrupted
from execution import Execution


class PilotTests(unittest.TestCase):
    setUp = fixtures.AssistedTests.setUp

    def begin(self):
        self.signer = Ed25519PrivateKey.generate()
        self.public = self.signer.public_key().public_bytes_raw().hex()
        prep = self.a.prepare(self.key, "gemini", self.profile, self.answers, self.resume,
                              self.fields, attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields))
        return self.a.begin(self.key, "gemini", prep["preparation_token"], reviewed=True,
                            review_digest=prep["review_digest"], pilot_reviewer=self.public)

    def document(self):
        self.begin()
        self.a.mark_interrupted(self.key, "gemini")
        with self.assertRaises(ValueError):
            challenge(self.db)
        self.a.attest(self.key, "gemini", "private-reference")
        proof = challenge(self.db)
        proof["submitted_at"] = datetime.now(IST).isoformat(timespec="seconds")
        return proof

    def sign(self, proof):
        return {**proof, "signature": self.signer.sign(canonical(proof)).hex()}

    def report(self):
        return build_report(self.db, datetime.now(IST).date().isoformat())

    def test_receipt_binding_and_privacy(self):
        proof = self.document()
        self.assertEqual(self.report()["totals"]["submitted"], 0)
        for field in ("job_key", "agent", "url", "resume_digest", "receipt_digest", "nonce", "company", "title"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                reconcile(self.db, self.sign({**proof, field: "other"}))
        for stamp in ("2020-01-01", "2020-01-01T00:00:00+00:00", "2099-01-01T00:00:00+00:00"):
            with self.assertRaises(ValueError):
                reconcile(self.db, self.sign({**proof, "submitted_at": stamp}))
        signed = self.sign(proof)
        with self.assertRaises(ValueError):
            reconcile(self.db, {**signed, "signature": "00"*64})
        self.assertTrue(reconcile(self.db, signed)["recorded"])
        self.assertFalse(reconcile(self.db, signed)["recorded"])
        report = self.report()
        self.assertEqual(report["totals"]["submitted"], 1)
        self.assertEqual(report["totals"]["submission_shortfall"], 44)
        from recovery import audit
        self.assertTrue(audit(self.db.parent)["pilot_receipt"])
        self.assertFalse(audit(self.db.parent)["needs_reconciliation"])
        self.assertFalse(report["agents"]["gemini"]["jobs"][0]["employer_verified"])
        self.assertEqual(report["agents"]["gemini"]["submitted"], 1)
        self.assertEqual(report["agents"]["gemini"]["jobs"][0]["current_state"], "receipt_verified")
        for value in ("private-reference", proof["receipt_digest"], self.public, signed["signature"]):
            self.assertNotIn(value, json.dumps(report))

    def test_receipt_race_and_submission_day(self):
        signed = self.sign(self.document())
        with closing(self.a.ledger.connect()) as db, db:
            db.execute("UPDATE application_queue SET allocation_day='2020-01-01'")
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: reconcile(self.db, signed), range(4)))
        self.assertEqual(sum(x["recorded"] for x in results), 1)
        self.assertEqual(self.report()["totals"]["submitted"], 1)
        self.assertEqual(build_report(self.db, "2020-01-01")["totals"]["submitted"], 0)
        self.assertEqual(len([e for e in Execution(self.db).history(self.key) if e["state"]=="receipt_verified"]), 1)

    def test_recovery_retains_proof_and_detects_damage(self):
        from recovery import snapshot, restore, audit
        signed = self.sign(self.document())
        reconcile(self.db, signed)
        root = self.db.parent
        snapshot(root, root/"backup", stopped=True)
        restored = restore(root/"backup", root/"drill")
        self.assertTrue(restored["pilot_receipt"])
        self.assertTrue(restored["receipt_reports_consistent"])
        with closing(self.a.ledger.connect()) as db, db:
            db.execute("UPDATE pilot_receipts SET proof='{}'")
        with self.assertRaises(ValueError):
            audit(root)

    def test_publication_lock_and_replay(self):
        from pilot import publish
        import sqlite3
        signed = self.sign(self.document())
        with closing(sqlite3.connect(self.db.parent/"cycle.sqlite")) as lock:
            lock.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError):
                publish(self.db, signed)
        self.assertEqual(self.report()["totals"]["submitted"], 0)
        with patch("pilot.write_report", side_effect=OSError), self.assertRaises(OSError):
            publish(self.db, signed)
        self.assertEqual(self.report()["totals"]["submitted"], 1)
        with patch("pilot.write_report") as write:
            self.assertFalse(publish(self.db, signed)["recorded"])
            write.assert_called_once()

    def test_pilot_blocks_second_job(self):
        self.begin()
        from application_queue import ApplicationQueue
        queue = ApplicationQueue(self.db)
        queue.enqueue({**self.job, "url": self.job["url"]+"4", "title":"Another developer"}, self.profile)
        key = queue.allocate("gemini", self.profile)["job_key"]
        with self.assertRaises(ValueError):
            self.a.prepare(key, "gemini", self.profile, self.answers, self.resume, self.fields)

    def transport(self):
        with patch.dict("os.environ", JOB_AGENT_ENABLE_EMPLOYER_API="1",
                        JOB_AGENT_GREENHOUSE_BOARD="fixture", JOB_AGENT_GREENHOUSE_API_KEY="dummy"):
            return execute_greenhouse(self.db, self.key, "gemini", self.profile,
                authorized_board="fixture", answers=dict(self.answers, first_name="A", last_name="B"),
                resume=self.resume, attachment_policy=self.policy, reviewed_fields=["email","first_name","last_name"],
                approved=True)

    @patch("live_submission.build_opener")
    def test_http_ack_never_counts(self, opener):
        Execution(self.db).transition(self.key, "gemini", "prepared", "fixture")
        response = opener.return_value.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'{"success":true}'
        self.assertEqual(self.transport()["state"], "outcome_unknown")
        with self.assertRaises(ValueError):
            self.transport()
        opener.return_value.open.assert_called_once()
        self.assertEqual(self.report()["totals"]["submitted"], 0)

    @patch("live_submission.build_opener")
    def test_crash_recovery_no_retry(self, opener):
        Execution(self.db).transition(self.key, "gemini", "prepared", "fixture")
        opener.return_value.open.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.transport()
        for owner, stopped in (("chatgpt", True), ("gemini", False)):
            with self.assertRaises(ValueError):
                recover_interrupted(self.db, self.key, owner, worker_stopped=stopped)
        self.assertFalse(recover_interrupted(self.db, self.key, "gemini", worker_stopped=True)["retry_allowed"])
        with self.assertRaises(ValueError):
            self.transport()
        opener.return_value.open.assert_called_once()

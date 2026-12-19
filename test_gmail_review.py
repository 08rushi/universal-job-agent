import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import MagicMock
from gmail_review import Review
from gmail_client import sync
from reporting import build_report,IST
from datetime import datetime

class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"jobs.sqlite"
        self.r=Review(self.db)
        self.r.tracker.ledger.add_job("one","https://example.invalid/job","Example","Developer",["react"])
        self.msg={"id":"m1","threadId":"t","internalDate":str(int(datetime.now(IST).timestamp()*1000)),
                  "payload":{"headers":[{"name":"Subject","value":"Example Developer interview"}]}}
    def test_review_and_draft(self):
        self.r.tracker.ingest(self.msg)
        self.assertEqual(len(self.r.pending()),1)
        with self.assertRaises(ValueError):
            self.r.draft("m1")
        with self.assertRaises(ValueError):
            self.r.decide("m1","matched","missing")
        self.r.decide("m1","matched","one")
        self.assertEqual(self.r.pending(),[])
        draft=self.r.draft("m1")
        self.assertFalse(draft["sent"])
        self.assertIsNone(draft["recipient"])
        self.assertTrue(draft["approval_required"])
        report=build_report(self.db,datetime.now(IST).date().isoformat())
        self.assertEqual(report["totals"]["submitted"],0)
        self.assertEqual(report["reviewed_email_hints"][0]["decision"],"matched")
    def test_incremental(self):
        api=MagicMock()
        messages=api.users.return_value.messages.return_value
        messages.list.return_value.execute.return_value={"messages":[{"id":"m1"}]}
        messages.get.return_value.execute.return_value=self.msg
        self.assertEqual(sync(api,self.r.tracker)["added"],1)
        self.assertEqual(sync(api,self.r.tracker)["skipped_existing"],1)
        self.assertEqual(messages.get.call_count,1)
    def test_repeated_page(self):
        api=MagicMock()
        api.users.return_value.messages.return_value.list.return_value.execute.return_value={"nextPageToken":"repeat"}
        with self.assertRaises(RuntimeError):
            sync(api,self.r.tracker)
    def test_dismissal(self):
        self.r.tracker.ingest(self.msg)
        self.r.decide("m1","dismissed")
        with self.assertRaises(ValueError):
            self.r.draft("m1")

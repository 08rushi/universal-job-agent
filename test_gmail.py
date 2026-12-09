import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from gmail_tracking import MailTracker,classify

class GmailTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(classify("Thank you for applying"),"confirmation")
        self.assertEqual(classify("Interview - not selected"),"review")
        self.assertEqual(classify("Hello"),"review")
    def test_dedup_and_match(self):
        with TemporaryDirectory() as tmp:
            tracker=MailTracker(Path(tmp)/"jobs.sqlite")
            tracker.ledger.add_job("one","https://example.com/job","Example","React Developer",["React"])
            msg={"id":"1","threadId":"t","internalDate":"123","payload":{"headers":[{"name":"Subject","value":"Example React Developer interview"}]}}
            self.assertTrue(tracker.ingest(msg))
            self.assertFalse(tracker.ingest(msg))
            self.assertEqual(tracker.summary(),[{"category":"interview","matched":True,"count":1}])

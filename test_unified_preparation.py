import unittest
from unittest.mock import patch
from types import SimpleNamespace
from portals.unified_preparation import prepare_local
from portals.browser_validation import fingerprint

class UnifiedTests(unittest.TestCase):
    def test_review_gate(self):
        fields=[]
        digest=fingerprint(fields)
        args=(SimpleNamespace(url="about:blank"),"lever",{},None)
        with patch("portals.unified_preparation.process_local",return_value={"schema_digest":digest}),patch("portals.unified_preparation.schema",return_value=fields),patch("portals.unified_preparation.prepare_complete_local",return_value={"valid":True,"submitted":False}) as complete:
            kw=dict(attachment_policy={},initial_schema=digest,steps=[])
            self.assertEqual(prepare_local(*args,**kw)["state"],"review_required")
            complete.assert_not_called()
            result=prepare_local(*args,**kw,final_schema=digest)
            self.assertEqual(result["state"],"local_validated")
            self.assertFalse(result["handoff_created"])
    def test_remote_rejected(self):
        with self.assertRaises(ValueError):
            prepare_local(SimpleNamespace(url="https://example.com"),"lever",{},None,attachment_policy={},initial_schema="",steps=[])

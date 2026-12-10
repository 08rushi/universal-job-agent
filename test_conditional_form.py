import unittest
from unittest.mock import patch
from types import SimpleNamespace
from portals.conditional_form import process_local
from portals.browser_validation import fingerprint

def field(i):
    return dict(index=i,name="unknown",id="",type="text",visible=True,disabled=False,required=True,label="Question",group="",options=[],choice=None)

class ConditionalTests(unittest.TestCase):
    def test_new_required_and_stale_schema(self):
        initial=[field(0)]
        changed=initial+[field(1)]
        step=dict(schema_digest=fingerprint(initial),control_id="country",option_label="India")
        args=(SimpleNamespace(url="about:blank"),"lever",{},None)
        with patch("portals.conditional_form.schema",side_effect=[initial,changed]),patch("portals.conditional_form.select_local_option"):
            result=process_local(*args,[step],reviewed_schema=fingerprint(initial))
            self.assertEqual(len(result["required_review"]),2)
        with patch("portals.conditional_form.schema",side_effect=[initial,changed]),patch("portals.conditional_form.select_local_option") as select:
            with self.assertRaises(ValueError):
                process_local(*args,[step,step],reviewed_schema=fingerprint(initial))
            self.assertEqual(select.call_count,1)
    def test_remote_and_limit(self):
        with self.assertRaises(ValueError):
            process_local(SimpleNamespace(url="https://example.com"),"lever",{},None,[],reviewed_schema="")
        with self.assertRaises(ValueError):
            process_local(SimpleNamespace(url="about:blank"),"lever",{},None,[{}]*11,reviewed_schema="")

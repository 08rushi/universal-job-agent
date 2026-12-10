import unittest
from unittest.mock import patch
from types import SimpleNamespace
from portals.complete_form import prepare_complete_local
from portals.browser_validation import fingerprint

class CompleteFormTests(unittest.TestCase):
    def test_combines_and_rejects_conflicts(self):
        fields=[dict(index=i,name=name,type="text",visible=True,disabled=False) for i,name in enumerate(["email","notice"])]
        page=SimpleNamespace(url="about:blank")
        preview={"plan":{"actions":[dict(index=0,name="email",type="text",value="fixture")]}}
        with patch("portals.complete_form.schema",return_value=fields),patch("portals.complete_form.validate_preview",return_value=preview),patch("portals.complete_form.apply_local",return_value=True) as fill:
            kwargs=dict(attachment_policy={},reviewed_schema=fingerprint(fields))
            result=prepare_complete_local(page,"lever",{},None,{1:"30"},**kwargs)
            self.assertTrue(result["valid"])
            self.assertEqual(result["mapped_controls"],2)
            self.assertFalse(result["submitted"])
            with self.assertRaises(ValueError):
                prepare_complete_local(page,"lever",{},None,{0:"other"},**kwargs)
            self.assertEqual(fill.call_count,1)
    def test_remote_rejected(self):
        with self.assertRaises(ValueError):
            prepare_complete_local(SimpleNamespace(url="https://example.com"),"lever",{},None,{},attachment_policy={},reviewed_schema="")

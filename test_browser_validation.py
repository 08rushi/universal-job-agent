import unittest
from unittest.mock import patch
from portals.browser_validation import fingerprint, validate_preview, validate_local_fill

class BrowserValidationTests(unittest.TestCase):
    def test_changed_schema_rejected(self):
        with patch("portals.browser_validation.schema",return_value=[{"name":"email"}]):
            with self.assertRaises(ValueError):
                validate_preview(None,"lever",{},None,attachment_policy={},reviewed_schema="wrong")
    def test_required_field_reported(self):
        fields=[{"index":0,"name":"email","type":"email","visible":True,"disabled":False,"required":True,"label":"Email","group":"","options":[],"choice":None}]
        with patch("portals.browser_validation.schema",return_value=fields), patch("portals.browser_validation.prepare_attachment",return_value={"path":"fixture.pdf","sha256":"fixture"}):
            result=validate_preview(None,"lever",{},None,attachment_policy={},reviewed_schema=fingerprint(fields))
            self.assertEqual(result["missing_required"],["email"])
            self.assertFalse(result["ready"])
            self.assertFalse(result["submitted"])
    def test_remote_fill_rejected(self):
        from types import SimpleNamespace
        with self.assertRaises(ValueError):
            validate_local_fill(SimpleNamespace(url="https://example.com"),"lever",{},None,attachment_policy={},reviewed_schema="")

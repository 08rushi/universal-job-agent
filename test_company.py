import unittest
from portals.company import validate_handoff

class CompanyTests(unittest.TestCase):
    def test_same_host(self):
        result=validate_handoff("https://example.com/careers","https://example.com/apply",reviewed_host="example.com")
        self.assertFalse(result["automatic"])
        self.assertFalse(result["ownership_verified"])
        self.assertEqual(result["mode"],"manual_required")
    def test_reject_unsafe_urls(self):
        for url in ("http://example.com/apply","https://example.com.evil.org/apply","https://example.com@evil.org/apply","https://example.com:8080/apply","https://127.0.0.1/apply"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                validate_handoff("https://example.com/careers",url,reviewed_host="example.com")
    def test_reject_unreviewed(self):
        with self.assertRaises(ValueError):
            validate_handoff("https://example.com/careers","https://example.com/apply",reviewed_host="")

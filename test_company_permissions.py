import unittest
from portals.permissions import permission

class CompanyPermissionTests(unittest.TestCase):
    def test_reviewed_company(self):
        p=permission("https://example.com/apply",career_url="https://example.com/careers",reviewed_host="example.com")
        self.assertTrue(p["inspection_allowed"])
        self.assertFalse(p["candidate_handoff_allowed"])
        self.assertFalse(p["automatic"])
        self.assertFalse(p["remote_write"])
    def test_unreviewed_company(self):
        self.assertEqual(permission("https://example.com/apply")["mode"],"manual_required")
    def test_cross_host(self):
        with self.assertRaises(ValueError):
            permission("https://other.com/apply",career_url="https://example.com/careers",reviewed_host="example.com")

import unittest
from portals.lever import lookup
from portal_check import inspect

class LeverTests(unittest.TestCase):
    def test_lookup(self):
        job="12345678-1234-1234-1234-123456789abc"
        url="https://jobs.lever.co/example/"+job
        data={"id":job,"text":"Developer","applyUrl":url+"/apply"}
        self.assertEqual(lookup(url,lambda _:data)["application_url"],url+"/apply")
        with self.assertRaises(ValueError):
            lookup(url,lambda _:{**data,"applyUrl":"https://example.com"})
    def test_manual(self):
        self.assertFalse(inspect("https://www.linkedin.com/jobs/view/1")["live_submission"])

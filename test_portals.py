import unittest
from portals.adapters import route,capabilities,discover_questions,greenhouse_endpoint
from portals.outcomes import classify

class PortalTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(route("https://www.linkedin.com/jobs/1"),"linkedin")
        self.assertEqual(route("https://linkedin.com.evil.example/jobs/1"),"company")
        self.assertFalse(capabilities("https://jobs.lever.co/example/1")["live_submission"])
        with self.assertRaises(ValueError):
            route("http://linkedin.com/jobs/1")
    def test_questions(self):
        url="https://job-boards.greenhouse.io/example/jobs/123"
        self.assertIn("/example/jobs/123?questions=true",greenhouse_endpoint(url))
        result=discover_questions(url,lambda _:{"questions":[{"label":"Name","required":True,"fields":[{"name":"first_name"}]}]})
        self.assertTrue(result["questions"][0]["manual"])
        self.assertFalse(result["live_submission"])
    def test_outcomes(self):
        self.assertEqual(classify(200,attempted=True),"submission_unknown")
        self.assertEqual(classify(503,attempted=True),"submission_unknown")
        self.assertEqual(classify(503),"retry_read")
        self.assertEqual(classify(challenge=True),"needs_review")
        self.assertEqual(classify(201,receipt="id",verified=True,attempted=True),"confirmed")

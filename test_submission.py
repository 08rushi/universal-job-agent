import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from submission import Submission

class SubmissionTests(unittest.TestCase):
    def test_attempt_lifecycle(self):
        with TemporaryDirectory() as tmp:
            s=Submission(Path(tmp)/"jobs.sqlite")
            job={"company":"Fixture","title":"Developer","url":"https://example.invalid/job","required_skills":["react"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune"}
            profile={"skills":["react"],"experience_years":3}
            q=s.execution.queue
            self.assertTrue(q.enqueue(job,profile))
            key=q.allocate("chatgpt",profile)["job_key"]
            s.execution.transition(key,"chatgpt","prepared","fixture")
            def attempt(_):
                try:
                    s.begin(key,"chatgpt")
                    return True
                except ValueError:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(attempt,range(4))),1)
            self.assertEqual(s.status(key),"in_flight")
            with self.assertRaises(ValueError):
                s.finish(key,"gemini",200,"fixture",True)
            result=s.finish(key,"chatgpt",200,"fixture",True)
            self.assertFalse(result["submitted"])
            self.assertEqual(result["state"],"simulated_confirmed")
            with self.assertRaises(ValueError):
                s.begin(key,"chatgpt")
    def test_uncertain(self):
        with TemporaryDirectory() as tmp:
            s=Submission(Path(tmp)/"jobs.sqlite")
            job={"company":"Fixture","title":"Developer","url":"https://example.invalid/other","required_skills":["react"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune"}
            profile={"skills":["react"],"experience_years":3}
            s.execution.queue.enqueue(job,profile)
            key=s.execution.queue.allocate("gemini",profile)["job_key"]
            s.execution.transition(key,"gemini","prepared","fixture")
            s.begin(key,"gemini")
            self.assertEqual(s.finish(key,"gemini",200)["state"],"simulated_unknown")
            with self.assertRaises(ValueError):
                s.begin(key,"gemini")

import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from application_queue import ApplicationQueue
from job_analysis import analyze

class QueueTests(unittest.TestCase):
    def test_analysis(self):
        result=analyze("<p>React.js, 3+ years experience, 12 LPA, full-time</p>")
        self.assertIn("react",result["suggested_skills"])
        self.assertEqual(result["experience_mentions"],[3])
        self.assertEqual(result["salary_mentions_inr"],[1200000])
        self.assertTrue(result["review_required"])
    def test_concurrent_allocation(self):
        profile={"skills":["react"],"experience_years":3}
        job={"company":"Example","title":"Developer","url":"https://example.com/job","required_skills":["React"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune","employer_id":"example","requisition_id":"1"}
        with TemporaryDirectory() as tmp:
            queue=ApplicationQueue(Path(tmp)/"jobs.sqlite")
            self.assertTrue(queue.enqueue(job,profile))
            self.assertFalse(queue.enqueue({**job,"url":"https://other.example/job"},profile))
            with ThreadPoolExecutor(max_workers=3) as pool:
                results=list(pool.map(lambda a:queue.allocate(a,profile),["chatgpt","gemini","antigravity"]))
            self.assertEqual(sum(r is not None for r in results),1)
            self.assertEqual(queue.summary()[0]["state"],"reserved")

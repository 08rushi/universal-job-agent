import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from execution import Execution,map_fields

class ExecutionTests(unittest.TestCase):
    def test_mapping(self):
        mapped,missing=map_fields([{"key":"name"},{"key":"captcha","manual":True},{"key":"optional","required":False}],{"name":"Example","captcha":"answer"})
        self.assertEqual(mapped,{"name":"Example"})
        self.assertEqual(missing,["captcha"])
    def test_lifecycle(self):
        with TemporaryDirectory() as tmp:
            e=Execution(Path(tmp)/"db.sqlite")
            profile={"skills":["react"],"experience_years":3}
            job={"company":"Example","title":"Developer","url":"https://example.com/job","required_skills":["React"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune"}
            e.queue.enqueue(job,profile)
            key=e.queue.allocate("chatgpt",profile)["job_key"]
            with self.assertRaises(ValueError):
                e.dry_run(key,"gemini")
            resume=Path(tmp)/"resume.pdf"
            result=e.prepare(key,"chatgpt",[{"key":"name"}],{},resume)
            self.assertEqual(result["state"],"needs_review")
            e.transition(key,"chatgpt","reserved","review_completed")
            resume.write_bytes(b"synthetic fixture")
            self.assertEqual(e.prepare(key,"chatgpt",[{"key":"name"}],{"name":"Example"},resume)["state"],"prepared")
            self.assertFalse(e.dry_run(key,"chatgpt")["submitted"])
            with self.assertRaises(ValueError):
                e.dry_run(key,"chatgpt")
            self.assertEqual(len(e.history(key)),4)

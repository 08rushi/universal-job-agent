import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from agent_cli import run
from test_discovery import Source

class AgentTests(unittest.TestCase):
    def test_shared_run(self):
        job={"company":"Example","title":"React Developer","url":"https://example.com/job","required_skills":["React"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune"}
        profile={"skills":["react"],"experience_years":3}
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"jobs.sqlite"
            a=run("chatgpt",profile,[Source("fixture",[job])],db,1)
            b=run("gemini",profile,[Source("fixture",[job])],db,1)
            self.assertEqual(len(a["reserved"]),1)
            self.assertEqual(b["reservation_shortfall"],1)
            self.assertEqual(a["submitted"],0)
            with self.assertRaises(ValueError):
                run("unknown",profile,[],db,1)

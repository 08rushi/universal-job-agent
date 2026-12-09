import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime
from reporting import build_report,record_summary,IST
from agent_cli import run
from test_discovery import Source

class ReportingTests(unittest.TestCase):
    def test_report(self):
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"jobs.sqlite"
            job={"company":"Example","title":"React Developer","url":"https://example.com/job","required_skills":["React"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune"}
            run("chatgpt",{"skills":["react"],"experience_years":3},[Source("fixture",[job,job])],db,1)
            r=build_report(db,datetime.now(IST).date().isoformat())
            self.assertEqual(r["totals"]["reserved"],1)
            self.assertEqual(r["totals"]["submitted"],0)
            self.assertEqual(r["agents"]["chatgpt"]["duplicates_within_runs"],1)
            self.assertIsNone(r["agents"]["gemini"]["discovered_observations"])
            self.assertIsNone(r["agents"]["chatgpt"]["jobs"][0]["recruiter_email"])

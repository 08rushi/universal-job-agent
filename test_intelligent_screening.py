import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from agent_cli import run
from application_queue import ApplicationQueue
from screening import screen
from test_discovery import Source
from coordination import BudgetExhausted
from ai_job_analysis import validate

PROFILE={"skills":["React.js","JS"],"experience_years":3}
JOB={"company":"Example","title":"Developer","url":"https://example.com/a",
     "required_skills":["react","javascript"],"minimum_experience":3,
     "employment_type":"full-time","annual_salary_min_inr":1000000,"location":"Pune"}

class IntelligentScreeningTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertTrue(screen(PROFILE,JOB)["eligible"])
        for changes in ({"annual_salary_min_inr":999999},{"minimum_experience":4},
                        {"employment_type":"part-time"},{"required_skills":["react","node","python","sql"]}):
            self.assertEqual(screen(PROFILE,{**JOB,**changes})["state"],"rejected")
        for changes in ({"annual_salary_min_inr":None},{"annual_salary_min_inr":float("inf")},
                        {"employment_type":None},{"minimum_experience":None},{"required_skills":[]},{"location":None}):
            self.assertEqual(screen(PROFILE,{**JOB,**changes})["state"],"review")
        self.assertFalse(screen({**PROFILE,"experience_years":2},JOB)["eligible"])
        self.assertFalse(screen({**PROFILE,"experience_years":None},JOB)["eligible"])

    def test_ai_advisory_only(self):
        description="Required: React.js. Salary INR 12 LPA."
        job={**JOB,"required_skills":[],"annual_salary_min_inr":None,"description":description}
        calls=[]
        def analyzer(text,provider):
            calls.append((text,provider))
            return validate(text,{"items":[{"kind":"required_skill","value":"React.js","quote":"Required: React.js."},
                {"kind":"salary","value":"INR 12 LPA","quote":"Salary INR 12 LPA."}]})
        with TemporaryDirectory() as tmp:
            result=run("gemini",PROFILE,[Source("fixture",[job])],Path(tmp)/"db.sqlite",ai_provider="gemini",analyzer=analyzer)
            self.assertEqual(calls,[(description,"gemini")])
            self.assertEqual(result["review"][0]["advisory_skill_score"],1)
            self.assertEqual(result["eligible"],0)
            self.assertEqual(result["reserved"],[])

    def test_budget_exhaustion(self):
        calls=[]
        def analyzer(*args):
            calls.append(args)
            raise BudgetExhausted()
        jobs=[{**JOB,"url":f"https://example.com/{i}","required_skills":[],"description":"React"} for i in range(3)]
        with TemporaryDirectory() as tmp:
            result=run("gemini",PROFILE,[Source("fixture",jobs)],Path(tmp)/"db.sqlite",ai_provider="gemini",analyzer=analyzer)
            self.assertEqual(len(calls),1)
            self.assertEqual(len(result["review"]),3)

    def test_capacity_and_ranking(self):
        jobs=[{**JOB,"url":f"https://example.com/{i:02}","location":"London" if i<5 else "Pune","location_eligible":True} for i in range(22)]
        with TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite"
            result=run("gemini",PROFILE,[Source("fixture",jobs)],db,18,daily_capacity=18)
            self.assertEqual(len(result["reserved"]),18)
            self.assertTrue(result["reserved"][0]["url"].endswith("/05"))
            queue=ApplicationQueue(db)
            self.assertIsNone(queue.allocate("gemini",PROFILE,daily_capacity=18))
            with ThreadPoolExecutor(max_workers=4) as pool:
                results=list(pool.map(lambda _:queue.allocate("gemini",PROFILE,daily_capacity=20),range(4)))
            self.assertEqual(sum(x is not None for x in results),2)
            with self.assertRaises(ValueError):
                run("gemini",PROFILE,[],db,16)

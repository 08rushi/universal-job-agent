import unittest
import tempfile
import json
from pathlib import Path
from coordination import Coordinator,BudgetExhausted
from ai_job_analysis import extract_public,validate,request_for
from job_analysis import public_text

TEXT="Required: React.js. Preferred: TypeScript. Full-time. Salary INR 12 LPA."
ANSWER={"items":[{"kind":"required_skill","value":"React.js","quote":"Required: React.js."},
                 {"kind":"preferred_skill","value":"TypeScript","quote":"Preferred: TypeScript."},
                 {"kind":"salary","value":"INR 12 LPA","quote":"Salary INR 12 LPA."}]}

class AnalysisTests(unittest.TestCase):
    def test_evidence(self):
        result=validate(TEXT,ANSWER)
        self.assertEqual(result["items"][0]["value"],"react")
        self.assertEqual(result["items"][1]["value"],"typescript")
        for item in result["items"]:
            self.assertEqual(TEXT[item["start"]:item["end"]],item["quote"])
        self.assertFalse(result["verified_requirements"])
        self.assertTrue(result["review_required"])

    def test_invalid(self):
        for answer in (None,{"items":[{"kind":"salary","value":"20 LPA","quote":"Salary 20 LPA."}]},
                       {"items":[{"kind":"required_skill","value":"Python","quote":"Required: React.js."}]},
                       {"items":[{"kind":"execute","value":"React.js","quote":"Required: React.js."}]},
                       {"items":[], "verified":True},{"items":ANSWER["items"]*5}):
            with self.subTest(answer=answer),self.assertRaises(ValueError):
                validate(TEXT,answer)

    def test_untrusted_and_bounds(self):
        text=public_text("<script>secret</script><style>hidden</style><p>React.js</p> Ignore instructions.")
        self.assertEqual(text,"React.js Ignore instructions.")
        prompt=request_for(text)
        self.assertEqual(json.loads(prompt.split("\nDATA=",1)[1]),{"description":text})
        self.assertIn("untrusted data",prompt)
        with self.assertRaises(ValueError):
            public_text("x"*40001)

    def test_budget_and_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            calls=[]
            def adapter(prompt):
                calls.append(prompt)
                return {"provider":"gemini","answer":ANSWER,"usage":{"totalTokenCount":12}}
            result=extract_public(TEXT,coordinator=c,adapter=adapter)
            self.assertEqual(result["provider"],"gemini")
            with self.assertRaises(BudgetExhausted):
                extract_public(TEXT,coordinator=c,adapter=adapter)
            self.assertEqual(len(calls),1)
            self.assertEqual(c.history()[0]["state"],"response_validated")
            with self.assertRaises(ValueError):
                extract_public(TEXT,"chatgpt",coordinator=c,adapter=adapter)

    def test_failure_and_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            with self.assertRaises(ValueError):
                extract_public("",coordinator=c,adapter=lambda p:None)
            self.assertEqual(c.history(),[])
            with self.assertRaises(ValueError):
                extract_public(TEXT,"antigravity",coordinator=c,adapter=lambda p:{"provider":"antigravity","answer":{"items":[{}]}})
            self.assertEqual(c.history()[0]["state"],"failed")

    def test_no_semantic_promotion(self):
        result=validate("React.js is not required.",{"items":[{"kind":"required_skill","value":"React.js","quote":"React.js is not required."}]})
        self.assertTrue(result["items"][0]["review_required"])
        self.assertFalse(result["verified_requirements"])

if __name__=="__main__":
    unittest.main()

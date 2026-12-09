import unittest
import tempfile
from pathlib import Path
from engine import Ledger
from screening import reserve, screen
from resume import suggest, extract

class ScreeningTests(unittest.TestCase):
    def test_screen_and_cross_portal(self):
        profile={"skills":["react","javascript"],"experience_years":3}
        job={"company":"Example","title":"Developer","url":"https://example.com/a","employer_id":"example","requisition_id":"123","required_skills":["React.js","JS"],"minimum_experience":3,"employment_type":"full-time","annual_salary_min_inr":1000000,"location":"Pune"}
        self.assertTrue(screen(profile,job)["eligible"])
        self.assertFalse(screen(profile,{**job,"annual_salary_min_inr":None})["eligible"])
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Ledger(Path(tmp)/"jobs.sqlite")
            self.assertTrue(reserve(ledger,profile,job,"chatgpt")["reserved"])
            self.assertFalse(reserve(ledger,profile,{**job,"url":"https://other.example/b"},"gemini")["reserved"])
    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"resume.txt"
            path.write_text("React.js and JavaScript")
            draft=suggest(extract(path))
            self.assertEqual(draft["skills"],["javascript","react"])
            self.assertIsNone(draft["experience_years"])
            self.assertTrue(draft["review_required"])

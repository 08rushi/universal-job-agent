import unittest
from candidate_intro import draft_intro

class IntroTests(unittest.TestCase):
    def test_only_matching_skills(self):
        result=draft_intro({"skills":["React","TypeScript"],"experience_years":3},{"required_skills":["react","node"]})
        self.assertEqual(result["matched_skills"],["react"])
        self.assertNotIn("node",result["draft"])
        self.assertTrue(result["review_required"])
        self.assertFalse(result["submitted"])
    def test_unknown_experience(self):
        with self.assertRaises(ValueError):
            draft_intro({"skills":["react"]},{"required_skills":["react"]})
    def test_no_match(self):
        with self.assertRaises(ValueError):
            draft_intro({"skills":["react"],"experience_years":3},{"required_skills":["python"]})

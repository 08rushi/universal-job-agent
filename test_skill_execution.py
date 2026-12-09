import unittest
from skill_execution import validate

class SkillExecutionTests(unittest.TestCase):
    def test_shared_contract(self):
        for provider in ("gemini","antigravity","chatgpt"):
            result=validate(provider,{"matched":["react","javascript"],"missing":["typescript","node"]})
            self.assertEqual(result["score"],0.5)
            self.assertFalse(result["eligible"])
    def test_invented_skill_rejected(self):
        with self.assertRaises(ValueError):
            validate("gemini",{"matched":["react","typescript"],"missing":["javascript","node"]})

    def test_dynamic(self):
        fixture={"candidate_skills":["react","node"],"required_skills":["react","node","sql"]}
        result=validate("gemini",{"matched":["react","node"],"missing":["sql"]},fixture)
        self.assertTrue(result["eligible"])
        with self.assertRaises(ValueError):
            validate("gemini",{}, {"candidate_skills":[],"required_skills":[]})

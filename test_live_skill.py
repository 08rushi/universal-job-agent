import unittest
from unittest.mock import Mock
from live_skill import gemini_skill

class LiveSkillTests(unittest.TestCase):
    def test_timeout_retry(self):
        call=Mock(side_effect=[TimeoutError(),{"answer":{"matched":["react","javascript"],"missing":["typescript","node"]}}])
        self.assertEqual(gemini_skill(call,lambda _:None)["score"],0.5)
        self.assertEqual(call.call_count,2)
    def test_bounded(self):
        call=Mock(side_effect=TimeoutError())
        with self.assertRaises(TimeoutError):
            gemini_skill(call,lambda _:None)
        self.assertEqual(call.call_count,2)

    def test_fenced_response(self):
        from live_skill import parse_response,safe_error
        self.assertEqual(parse_response('```json\n{"matched":[]}\n```'),{"matched":[]})
        self.assertEqual(safe_error(RuntimeError("Gemini HTTP 429")),"Gemini HTTP 429")
        self.assertEqual(safe_error(RuntimeError("secret")),"RuntimeError")

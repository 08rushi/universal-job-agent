import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from coordination import Coordinator

def response(p):
    return {"provider":p,"answer":{"connection":"ok"},"usage":{"total_tokens":10,"secret":"discard"}}

class CoordinationTests(unittest.TestCase):
    def test_isolation_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            rows=c.run_all({"gemini":lambda:response("gemini"),"antigravity":lambda:response("wrong")})
            self.assertEqual([r["state"] for r in rows],["response_validated","failed","unavailable"])
            self.assertEqual(c.run("gemini",lambda:response("gemini"))["state"],"budget_exhausted")
            self.assertEqual(c.history()[0]["usage"],{"total_tokens":10})
            self.assertEqual(c.run("chatgpt",lambda:response("chatgpt"))["state"],"bridge_only")
    def test_concurrent_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows=list(pool.map(lambda _:c.run("gemini",lambda:response("gemini")),range(4)))
            self.assertEqual(sum(r["state"]=="response_validated" for r in rows),1)

    def test_shared_attempt_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            self.assertIsNotNone(c.reserve_attempt("gemini"))
            self.assertIsNone(c.reserve_attempt("gemini"))
            self.assertEqual(c.run("gemini",lambda:response("gemini"))["state"],"budget_exhausted")
            with self.assertRaises(ValueError):
                c.reserve_attempt("unknown")

    def test_transport_requires_active_attempt(self):
        from coordination import require_attempt
        from ai_gateway import gemini
        from antigravity_gateway import generate
        with self.assertRaisesRegex(RuntimeError,"reserved provider attempt"):
            gemini("synthetic")
        with self.assertRaisesRegex(RuntimeError,"reserved provider attempt"):
            generate("synthetic")
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            def operation():
                require_attempt("gemini")
                with self.assertRaises(RuntimeError):
                    require_attempt("gemini")
                with self.assertRaises(RuntimeError):
                    require_attempt("antigravity")
                return response("gemini")
            self.assertEqual(c.execute_attempt("gemini",operation)["provider"],"gemini")
            with self.assertRaises(RuntimeError):
                require_attempt("gemini")

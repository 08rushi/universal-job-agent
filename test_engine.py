import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from engine import Ledger, match, canonical

class EngineTests(unittest.TestCase):
    def test_matching(self):
        self.assertEqual(match(["React","JS"],["react","Node"]), .5)
        self.assertIsNone(match(["React"],[]))
    def test_url(self):
        self.assertEqual(canonical("https://EXAMPLE.com/job/#x"),"https://example.com/job")
    def test_claims(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp)/"jobs.sqlite")
            ledger.add_job("company:123","https://example.com/123","Company","Developer",["React","JS"])
            self.assertFalse(ledger.claim("company:123","chatgpt",["React"]))
            with ThreadPoolExecutor(3) as pool:
                results = list(pool.map(lambda a: ledger.claim("company:123",a,["React","JS"]), ["chatgpt","gemini","antigravity"]))
            self.assertEqual(sum(results),1)
            ledger.record_run("chatgpt","dry-run")

if __name__ == "__main__":
    unittest.main()

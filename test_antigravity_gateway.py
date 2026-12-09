import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from antigravity_gateway import probe

class AntigravityTests(unittest.TestCase):
    def test_probe(self):
        def run(args,**kwargs):
            self.assertNotIn("GEMINI_API_KEY",kwargs["env"])
            self.assertNotIn("--dangerously-skip-permissions",args)
            return SimpleNamespace(returncode=0,stdout=json.dumps({"status":"SUCCESS","response":'{"connection":"ok"}',"usage":{"total_tokens":10}}))
        with patch.dict("os.environ",{"LOCALAPPDATA":"fixture","GEMINI_API_KEY":"secret"}):
            self.assertEqual(probe(run)["answer"],{"connection":"ok"})
    def test_failure(self):
        with patch.dict("os.environ",{"LOCALAPPDATA":"fixture"}):
            with self.assertRaises(RuntimeError):
                probe(lambda *a,**k: SimpleNamespace(returncode=1))

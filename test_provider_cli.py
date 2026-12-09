import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from coordination import Coordinator
from provider_cli import execute
from chatgpt_gateway import issue

class ProviderCLITests(unittest.TestCase):
    def test_opt_in_and_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Coordinator(Path(tmp)/"runs.sqlite")
            db=Path(tmp)/"cloud.sqlite"
            with patch("provider_cli.gemini_probe") as g, patch("provider_cli.antigravity_probe") as a:
                self.assertEqual([r["state"] for r in execute(c)],["unavailable"]*3)
                g.assert_not_called()
                a.assert_not_called()
                g.return_value={"provider":"gemini","answer":{"connection":"ok"}}
                a.return_value={"provider":"antigravity","answer":{"connection":"ok"}}
                nonce=issue(db)["nonce"]
                rows=execute(c,True,{"provider":"chatgpt","nonce":nonce,"connection":"ok"},db)
                self.assertEqual([r["state"] for r in rows],["response_validated","response_validated","bridge_only"])
                g.assert_called_once()
                a.assert_called_once()

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from chatgpt_gateway import issue,accept

class CloudGatewayTests(unittest.TestCase):
    def test_roundtrip_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"probe.sqlite"
            request=issue(db)
            response={"provider":"chatgpt","nonce":request["nonce"],"connection":"ok"}
            self.assertFalse(accept(db,response)["cloud_execution_verified"])
            with self.assertRaises(ValueError):
                accept(db,response)
    def test_expired_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"probe.sqlite"
            with patch("chatgpt_gateway.time.time",return_value=1000):
                request=issue(db)
            with patch("chatgpt_gateway.time.time",return_value=1601):
                with self.assertRaises(ValueError):
                    accept(db,{"provider":"chatgpt","nonce":request["nonce"],"connection":"ok"})
            with self.assertRaises(ValueError):
                accept(db,{"provider":"gemini"})

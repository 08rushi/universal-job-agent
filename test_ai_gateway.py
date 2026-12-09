import io
import json
import unittest
from unittest.mock import patch
from ai_gateway import gemini

class GatewayTests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict("os.environ",{},clear=True):
            with self.assertRaises(RuntimeError):
                gemini("synthetic")
    def test_transport(self):
        env={"JOB_AGENT_GEMINI_FREE_TIER":"confirmed","GEMINI_API_KEY":"fixture","JOB_AGENT_GEMINI_MODEL":"gemini-fixture"}
        def transport(req,timeout):
            self.assertEqual(req.get_method(),"POST")
            self.assertEqual(req.get_header("X-goog-api-key"),"fixture")
            return io.BytesIO(json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{\"connection\":\"ok\"}"}]}}],"usageMetadata":{"totalTokenCount":12}}).encode())
        with patch.dict("os.environ",env,clear=True):
            result=gemini("synthetic",transport)
            self.assertEqual(result["answer"],{"connection":"ok"})
            self.assertEqual(result["usage"]["totalTokenCount"],12)

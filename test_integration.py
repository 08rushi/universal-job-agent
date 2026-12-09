import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from memory_client import MemoryClient
from profile import load_profile, eligibility

class IntegrationTests(unittest.TestCase):
    def test_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"profile.json"
            p.write_text(json.dumps({"skills":["React.js","JS"],"experience_years":None}))
            profile=load_profile(p)
            self.assertTrue(eligibility(profile,["React","JavaScript"])["eligible"])
            self.assertFalse(eligibility(profile,["React"],3)["eligible"])
    def test_memory_contract(self):
        client=MemoryClient("http://127.0.0.1:8787","test-token")
        with patch.object(client,"request",return_value={"id":"example"}) as req:
            client.publish_run("chatgpt","dry-run")
            path,payload=req.call_args.args
            self.assertEqual(path,"/api/v1/memories")
            self.assertEqual(payload["project_slug"],"job-agent")
            self.assertNotIn("test-token",json.dumps(payload))
    def test_transport_security(self):
        with self.assertRaises(ValueError):
            MemoryClient("http://example.com","token")

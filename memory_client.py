"""Opt-in UAM REST adapter; never sends resume or credentials as memory."""
import json
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit, urlencode

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class MemoryClient:
    def __init__(self, base, token, project="job-agent"):
        u = urlsplit(base)
        if not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
            raise ValueError("Expected server origin")
        if u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("localhost","127.0.0.1","::1")):
            raise ValueError("HTTPS required outside loopback")
        if not token:
            raise ValueError("Missing UAM token")
        self.base, self.token, self.project = base.rstrip("/"), token, project
        self.opener = build_opener(NoRedirect())
    @classmethod
    def from_env(cls):
        return cls(os.environ["UAM_URL"], os.environ["UAM_TOKEN"], os.getenv("UAM_PROJECT","job-agent"))
    def request(self, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        req = Request(self.base + path, data=data, headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        with self.opener.open(req, timeout=10) as response:
            return json.load(response)
    def briefing(self):
        return self.request("/api/v1/briefing?" + urlencode({"project":self.project,"depth":"standard"}))
    def publish_run(self, agent, status):
        if agent not in ("chatgpt","gemini","antigravity") or status not in ("dry-run","completed","failed"):
            raise ValueError("Invalid run summary")
        return self.request("/api/v1/memories", {"project_slug":self.project,"kind":"note","title":"Job agent run","content":json.dumps({"agent":agent,"status":status}),"agent":agent,"tags":["job-agent","run"]})

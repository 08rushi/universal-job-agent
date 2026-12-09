"""Public Lever posting lookup and verified hosted application link."""
import json
import re
from urllib.parse import urlsplit
from urllib.request import urlopen,Request

def lookup(url,fetch=None):
    u=urlsplit(url)
    hosts={"jobs.lever.co":"api.lever.co","jobs.eu.lever.co":"api.eu.lever.co"}
    if u.scheme!="https" or u.netloc not in hosts:
        raise ValueError("Unsupported Lever host")
    m=re.fullmatch(r"/([A-Za-z0-9_-]+)/([0-9a-fA-F-]{36})(?:/apply)?/?",u.path)
    if not m:
        raise ValueError("Unsupported Lever posting path")
    site,job=m.groups()
    endpoint=f"https://{hosts[u.netloc]}/v0/postings/{site}/{job}?mode=json"
    if fetch is None:
        def fetch(endpoint):
            with urlopen(Request(endpoint,headers={"User-Agent":"UniversalJobAgent/0.1"}),timeout=20) as response:
                raw=response.read(2_000_001)
            if len(raw)>2_000_000:
                raise ValueError("Response too large")
            return json.loads(raw)
    data=fetch(endpoint)
    expected=f"https://{u.netloc}/{site}/{job}/apply"
    if data.get("id")!=job or data.get("applyUrl")!=expected:
        raise ValueError("Posting identity or application URL mismatch")
    return {"portal":"lever","title":data["text"],"application_url":expected,"live_submission":False,"status":"manual_application"}

"""Read-only portal routing and public Greenhouse question discovery."""
import json
import re
from urllib.parse import urlsplit
from urllib.request import urlopen, Request

HOSTS={"ashby":("ashbyhq.com",), "workday":("myworkdayjobs.com","myworkdaysite.com","workday.com"),
       "workable":("workable.com",), "linkedin":("linkedin.com",),"naukri":("naukri.com",),"indeed":("indeed.com","indeed.co.in"),"greenhouse":("boards.greenhouse.io","job-boards.greenhouse.io"),"lever":("jobs.lever.co","jobs.eu.lever.co")}

def route(url):
    if not isinstance(url,str) or "\\" in url or any(c.isspace() or ord(c)<32 for c in url):
        raise ValueError("Invalid application URL")
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None or u.port not in (None,443):
        raise ValueError("Expected HTTPS application URL")
    host=u.hostname.lower()
    for portal,domains in HOSTS.items():
        if any(host==d or host.endswith("."+d) for d in domains):
            return portal
    return "company"

def capabilities(url):
    portal=route(url)
    return {"portal":portal,"question_discovery":portal=="greenhouse","live_submission":False,"manual_application":True}

def greenhouse_endpoint(url):
    u=urlsplit(url)
    if route(url)!="greenhouse" or u.hostname not in HOSTS["greenhouse"]:
        raise ValueError("Unsupported Greenhouse URL")
    match=re.fullmatch(r"/([A-Za-z0-9_-]+)/jobs/(\d+)/?",u.path)
    if not match:
        raise ValueError("Unsupported job path")
    board,job=match.groups()
    return f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job}?questions=true"

def discover_questions(url,fetch=None):
    endpoint=greenhouse_endpoint(url)
    if fetch is None:
        def fetch(endpoint):
            with urlopen(Request(endpoint,headers={"User-Agent":"UniversalJobAgent/0.1"}),timeout=15) as response:
                data=response.read(2_000_001)
            if len(data)>2_000_000:
                raise ValueError("Response too large")
            return json.loads(data)
    data=fetch(endpoint)
    groups=[]
    for section in ("questions","location_questions","compliance","demographic_questions"):
        value=data.get(section) or []
        if not isinstance(value,list):
            groups.append({"key":section,"label":section,"manual":True,"required":True})
            continue
        for i,question in enumerate(value):
            groups.append({"key":f"{section}:{i}","label":question.get("label","Unknown question"),"required":bool(question.get("required",True)),"manual":True,"fields":question.get("fields",[])})
    return {"portal":"greenhouse","questions":groups,"review_required":True,"live_submission":False}

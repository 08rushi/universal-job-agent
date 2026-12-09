"""Adapters for authorized exports and public employer ATS feeds."""
import json
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
import re

class JsonSource:
    def __init__(self,path):
        self.path=Path(path)
        self.name=self.path.name
    def fetch(self):
        rows=json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(rows,list):
            raise ValueError("Expected a list of jobs")
        return rows

class GreenhouseSource:
    def __init__(self,board,company):
        if not re.fullmatch(r"[A-Za-z0-9_-]+",board):
            raise ValueError("Invalid board")
        self.board,self.company=board,company
        self.name="greenhouse:"+board
    def fetch(self):
        url="https://boards-api.greenhouse.io/v1/boards/"+quote(self.board)+"/jobs?content=true"
        with urlopen(Request(url,headers={"User-Agent":"UniversalJobAgent/0.1"}),timeout=20) as response:
            raw=response.read(25_000_001)
        if len(raw)>25_000_000:
            raise ValueError("Feed too large")
        return [{"company":self.company,"title":j["title"],"url":j["absolute_url"],
                 "location":j.get("location",{}).get("name"),"employer_id":self.name,
                 "requisition_id":str(j["id"]),"source":self.name,
                 "updated_at":j.get("updated_at"),"description":j.get("content","")}
                for j in json.loads(raw)["jobs"]]

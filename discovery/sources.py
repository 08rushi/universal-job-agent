"""Adapters for authorized exports and public employer ATS feeds."""
import json
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import quote
import re
from portals.lever import SITE_PATTERN, iter_postings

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


class LeverSource:
    """Public Lever board source for the shared discovery pipeline."""

    def __init__(self, board: str, company: str, *, region: str = "us"):
        if not isinstance(board, str) or not re.fullmatch(SITE_PATTERN, board):
            raise ValueError("Invalid Lever board")
        if not isinstance(company, str) or not company.strip():
            raise ValueError("Missing Lever company")
        if region not in ("us", "eu"):
            raise ValueError("Invalid Lever region")
        self.board = board
        self.company = company.strip()
        self.host = "jobs.lever.co" if region == "us" else "jobs.eu.lever.co"
        self.name = f"lever:{region}:{board}"

    def fetch(self) -> list[dict]:
        rows = []
        for posting in iter_postings(self.board, self.host):
            title = posting.get("text")
            categories = posting.get("categories", {})
            description = posting.get("descriptionPlain", "")
            if not isinstance(title, str) or not title.strip() or not isinstance(categories, dict):
                raise ValueError("Invalid Lever title or categories")
            if not isinstance(description, str):
                raise ValueError("Invalid Lever description")
            location = categories.get("location")
            commitment = categories.get("commitment")
            if any(value is not None and not isinstance(value, str)
                   for value in (location, commitment)):
                raise ValueError("Invalid Lever location or commitment")
            employment_type = (commitment or "").strip().casefold()
            if employment_type == "full time":
                employment_type = "full-time"
            rows.append({
                "company": self.company,
                "title": title,
                "url": posting["hostedUrl"],
                "application_url": posting["applyUrl"],
                "location": location,
                "employment_type": employment_type,
                "description": description,
                "annual_salary_min_inr": None,
                "minimum_experience": None,
                "employer_id": self.name,
                "requisition_id": posting["id"].lower(),
                "source": self.name,
            })
        return rows

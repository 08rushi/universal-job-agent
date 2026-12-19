"""Adapters for authorized exports and public employer ATS feeds."""
import json
from pathlib import Path
from html import unescape
from urllib.parse import quote
import re
from portals.lever import SITE_PATTERN, iter_postings, _read_json

class JsonSource:
    def __init__(self,path):
        self.path=Path(path)
        self.name=self.path.name
    def fetch(self):
        with self.path.open("rb") as stream:
            data = stream.read(25_000_001)
        if len(data) > 25_000_000:
            raise ValueError("Export too large")
        rows=json.loads(data)
        if not isinstance(rows,list):
            raise ValueError("Expected a list of jobs")
        return rows

class GreenhouseSource:
    def __init__(self,board,company):
        if not isinstance(board, str) or not re.fullmatch(r"[A-Za-z0-9_-]+",board):
            raise ValueError("Invalid board")
        if not isinstance(company, str) or not company.strip():
            raise ValueError("Missing Greenhouse company")
        self.board,self.company=board,company.strip()
        self.name="greenhouse:"+board
    def fetch(self):
        url="https://boards-api.greenhouse.io/v1/boards/"+quote(self.board)+"/jobs?content=true"
        data = _read_json(url, 25_000_000)
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise ValueError("Invalid Greenhouse response")
        return [{"company":self.company,"title":j["title"],"url":j["absolute_url"],
                 "location":(j.get("location") or {}).get("name"),"employer_id":self.name,
                 "requisition_id":str(j["id"]),"source":self.name,
                 "minimum_experience":None, "updated_at":j.get("updated_at"),
                 "employer_reference":str(j["requisition_id"]).strip() if j.get("requisition_id") else None,
                 "description":unescape(j.get("content") or "")}
                for j in data["jobs"]]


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
            sections = posting.get("lists") or []
            if not isinstance(sections, list) or any(not isinstance(s, dict) for s in sections):
                raise ValueError("Invalid Lever requirements")
            parts = [description]
            for section in sections:
                parts.extend([section.get("text", ""), section.get("content", "")])
            parts.extend([posting.get("additionalPlain") or "", posting.get("salaryDescriptionPlain") or ""])
            if any(not isinstance(part, str) for part in parts):
                raise ValueError("Invalid Lever section")
            description = "\n".join(part for part in parts if part)
            salary = posting.get("salaryRange") or {}
            annual = None
            if isinstance(salary, dict) and salary.get("currency") == "INR" and salary.get("interval") == "per-year":
                low, high = salary.get("min"), salary.get("max")
                if (type(low) in (int,float) and 0 < low <= 1e12 and
                        (high is None or (type(high) in (int,float) and low <= high <= 1e12))):
                    annual = low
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
                "annual_salary_min_inr": annual,
                "fully_remote": True if posting.get("workplaceType") == "remote" else None,
                "minimum_experience": None,
                "employer_id": self.name,
                "requisition_id": posting["id"].lower(),
                "source": self.name,
            })
        return rows

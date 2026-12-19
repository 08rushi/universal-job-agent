"""Extract review-only hints with offsets into the listing's extracted text."""
import re
from html.parser import HTMLParser

from profile import normalize_skill
from resume import SKILLS


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


SKILL_PATTERNS = tuple(re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.I) for skill in SKILLS)
EXPERIENCE_PATTERN = re.compile(r"\b(\d{1,2})\s*\+?\s*years?\s+(?:of\s+)?experience\b", re.I)
SALARY_PATTERN = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:LPA|lakhs? per annum)\b", re.I)
FULL_TIME_PATTERN = re.compile(r"\bfull[- ]time\b", re.I)


def evidence(pattern, text, get_value):
    return [
        {"value": get_value(match), "quote": match[0], "start": match.start(), "end": match.end()}
        for match in pattern.finditer(text)
    ]


def analyze(description):
    parser = TextParser()
    parser.feed(description or "")
    parser.close()
    text = " ".join(parser.parts)
    hints = {
        "skills": sorted(
            (item for pattern in SKILL_PATTERNS
             for item in evidence(pattern, text, lambda match: normalize_skill(match[0]))),
            key=lambda item: (item["start"], -item["end"]),
        ),
        "experience": evidence(EXPERIENCE_PATTERN, text, lambda match: int(match[1])),
        "salary_inr": evidence(SALARY_PATTERN, text, lambda match: float(match[1]) * 100000),
        "full_time": evidence(FULL_TIME_PATTERN, text, lambda match: True),
    }
    return {
        "suggested_skills": sorted({item["value"] for item in hints["skills"]}),
        "experience_mentions": [item["value"] for item in hints["experience"]],
        "salary_mentions_inr": [item["value"] for item in hints["salary_inr"]],
        "full_time_mentioned": bool(hints["full_time"]),
        "evidence": hints,
        "review_required": True,
    }

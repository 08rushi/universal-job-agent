"""Explicit candidate profile, not inferred from job requirements."""
import json
from pathlib import Path

ALIASES = {"react.js":"react","reactjs":"react","node.js":"node","nodejs":"node","next.js":"nextjs","js":"javascript","ts":"typescript"}
def normalize_skill(value):
    key = value.strip().casefold()
    return ALIASES.get(key,key)

def load_profile(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    skills = data.get("skills")
    if not isinstance(skills,list) or not skills or any(not isinstance(s,str) or not s.strip() for s in skills):
        raise ValueError("Provide verified skills")
    years = data.get("experience_years")
    if years is not None and (type(years) not in (int,float) or not 0 <= years <= 80):
        raise ValueError("Invalid experience")
    return {"skills":sorted({normalize_skill(s) for s in skills}),"experience_years":years}

def eligibility(profile, required_skills, minimum_experience=None):
    required = {normalize_skill(s) for s in required_skills if s.strip()}
    score = len(set(profile["skills"]) & required)/len(required) if required else None
    years = profile["experience_years"]
    experience_ok = True if minimum_experience is None else None if years is None else years >= minimum_experience
    return {"skill_score":score,"experience_ok":experience_ok,"eligible":score is not None and score >= .55 and experience_ok is True}

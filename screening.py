"""Conservative screening and employer requisition identity."""
import re
import math
from engine import CONFIG, canonical
from profile import eligibility

def identity(job):
    employer = job.get("employer_id")
    requisition = job.get("requisition_id")
    if employer and requisition:
        return "req:" + employer.strip().casefold() + ":" + requisition.strip()
    return "url:" + canonical(job["url"])

def screen(profile, job):
    result = eligibility(profile, job["required_skills"], job.get("minimum_experience"))
    rejected, review = [], []
    score = result["skill_score"]
    if score is None:
        review.append("required skills unknown")
    elif score < CONFIG["minimum_skill_match"]:
        rejected.append("skill match below threshold")
    years = profile.get("experience_years")
    if years is None:
        review.append("candidate experience unknown")
    elif years < CONFIG["experience_preference_years"] or result["experience_ok"] is False:
        rejected.append("experience requirement unmet")
    if "minimum_experience" in job and job["minimum_experience"] is None:
        review.append("job experience requirement unknown")
    employment = (job.get("employment_type") or "").strip().casefold()
    if not employment:
        review.append("employment type unknown")
    elif employment != "full-time":
        rejected.append("not full-time")
    salary = job.get("annual_salary_min_inr")
    if type(salary) not in (int,float) or not math.isfinite(salary) or salary < 0:
        review.append("salary unknown or invalid")
    elif salary < CONFIG["minimum_salary_inr"]:
        rejected.append("salary below threshold")
    location = job.get("location") or ""
    if not location.strip() and job.get("fully_remote") is not True:
        review.append("location unknown")
    priority = 0 if job.get("fully_remote") is True or re.search(r"\bpune\b",location,re.I) else 1
    state = "rejected" if rejected else "review" if review else "eligible"
    return {**result,"eligible":state=="eligible","state":state,"reasons":rejected+review,
            "review_required":bool(review),"priority":priority,
            "experience_requirement_known":job.get("minimum_experience") is not None}

def reserve(ledger, profile, job, agent):
    result = screen(profile,job)
    if not result["eligible"]:
        return {**result,"reserved":False}
    key = identity(job)
    ledger.add_job(key,job["url"],job["company"],job["title"],job["required_skills"])
    return {**result,"reserved":ledger.claim(key,agent,profile["skills"])}

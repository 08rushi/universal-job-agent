"""Conservative screening and employer requisition identity."""
import re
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
    reasons = []
    if not result["eligible"]:
        reasons.append("skill or experience requirement unmet or unknown")
    if job.get("employment_type","").casefold() != "full-time":
        reasons.append("full-time employment not confirmed")
    salary = job.get("annual_salary_min_inr")
    if type(salary) not in (int,float) or not salary >= CONFIG["minimum_salary_inr"]:
        reasons.append("salary below threshold or unverified")
    if not job.get("location") and job.get("fully_remote") is not True:
        reasons.append("location unknown")
    priority = 0 if job.get("fully_remote") is True or re.search(r"\bpune\b",job.get("location") or "",re.I) else 1
    return {**result,"eligible":not reasons,"reasons":reasons,"priority":priority}

def reserve(ledger, profile, job, agent):
    result = screen(profile,job)
    if not result["eligible"]:
        return {**result,"reserved":False}
    key = identity(job)
    ledger.add_job(key,job["url"],job["company"],job["title"],job["required_skills"])
    return {**result,"reserved":ledger.claim(key,agent,profile["skills"])}

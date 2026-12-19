"""Conservative screening and employer requisition identity."""
import re
import math
from engine import CONFIG, canonical
from profile import eligibility, normalize_skill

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
    required = {normalize_skill(skill) for skill in job["required_skills"] if skill.strip()}
    skills = {normalize_skill(skill) for skill in profile["skills"] if skill.strip()}
    result.update(matched_skills=sorted(required & skills), missing_skills=sorted(required - skills))
    if score is None:
        review.append("required skills unknown")
    elif score < CONFIG["minimum_skill_match"]:
        rejected.append("skill match below threshold")
    years = profile.get("experience_years")
    if years is None:
        review.append("candidate experience unknown")
    elif result["experience_ok"] is False:
        rejected.append("experience requirement unmet")
    if "minimum_experience" in job and job["minimum_experience"] is None:
        review.append("job experience requirement unknown")
    employment = (job.get("employment_type") or "").strip().casefold()
    if not employment:
        review.append("employment type unknown")
    elif employment != "full-time":
        rejected.append("not full-time")
    salary = job.get("annual_salary_min_inr")
    if type(salary) not in (int,float) or not 0 < salary <= 1e12 or not math.isfinite(salary):
        review.append("salary unknown or invalid")
    elif salary < CONFIG["minimum_salary_inr"]:
        rejected.append("salary below threshold")
    location = job.get("location") or ""
    remote = job.get("fully_remote") is True
    pune = bool(re.search(r"\bpune\b", location, re.I))
    remote_label = bool(re.search(r"\bremote\b", location, re.I))
    if job.get("location_eligible") is False:
        rejected.append("location ineligible")
    if remote or remote_label:
        excluded = re.search(
            r"\b(?:us|usa|uk|canada|eu|europe|emea|united states|united kingdom|australia)[ -]+only\b"
            r"|\b(?:excluding|except|outside|not in|not available in)\s+india\b"
            r"|\bmust (?:reside|live|be based) in (?:the )?(?:us|usa|uk|canada|eu|europe|united states)\b",
            location + "\n" + (job.get("description") or ""), re.I)
        if excluded or job.get("india_eligible") is False:
            rejected.append("remote work excludes India")
        elif job.get("india_eligible") is not True:
            review.append("India eligibility unverified")
        if not remote:
            review.append("fully remote status unverified")
    elif not location.strip():
        review.append("location unknown")
    elif not pune and job.get("location_eligible") is not True:
        review.append("worldwide location eligibility unverified")
    priority = 0 if remote or pune else 1
    state = "rejected" if rejected else "review" if review else "eligible"
    return {**result,"eligible":state=="eligible","state":state,"reasons":rejected+review,
            "review_required":state=="review","priority":priority,
            "experience_preferred":years is not None and years >= CONFIG["experience_preference_years"],
            "experience_requirement_known":job.get("minimum_experience") is not None}

def reserve(ledger, profile, job, agent):
    result = screen(profile,job)
    if not result["eligible"]:
        return {**result,"reserved":False}
    key = identity(job)
    ledger.add_job(key,job["url"],job["company"],job["title"],job["required_skills"])
    return {**result,"reserved":ledger.claim(key,agent,profile["skills"])}

from engine import canonical
from profile import normalize_skill

def normalize(row,source):
    if not isinstance(row,dict):
        raise ValueError("Job must be an object")
    job=dict(row)
    for key in ("company","title","url"):
        if not isinstance(job.get(key),str) or not job[key].strip():
            raise ValueError("Missing "+key)
        job[key]=job[key].strip()
    job["url"]=canonical(job["url"])
    skills=job.get("required_skills") or []
    if not isinstance(skills,list) or any(not isinstance(s,str) for s in skills):
        raise ValueError("Invalid skills")
    job["required_skills"]=sorted({normalize_skill(s) for s in skills if s.strip()})
    for key in ("location","employment_type","employer_id","requisition_id","employer_reference"):
        if job.get(key) is not None and not isinstance(job[key],str):
            raise ValueError("Invalid "+key)
    job["employment_type"]=(job.get("employment_type") or "").strip().casefold()
    years=job.get("minimum_experience")
    if years is not None and (type(years) not in (int,float) or not 0<=years<=80):
        raise ValueError("Invalid experience")
    for field in ("fully_remote", "india_eligible", "location_eligible"):
        if job.get(field) is not None and type(job[field]) is not bool:
            raise ValueError("Invalid location flag")
    if job.get("employer_reference") is not None and not job["employer_reference"].strip():
        raise ValueError("Empty employer reference")
    if job.get("application_url") is not None:
        if not isinstance(job["application_url"], str):
            raise ValueError("Invalid application URL")
        job["application_url"] = canonical(job["application_url"])
    if not isinstance(job.get("description", ""), str) or len(job.get("description", "")) > 40000:
        raise ValueError("Invalid or oversized description")
    for field in ("snapshot", "review_id", "verified_facts"):
        job.pop(field, None)
    if job.get("updated_at") is not None and not isinstance(job["updated_at"], str):
        raise ValueError("Invalid timestamp")
    job["source"]=source
    return job

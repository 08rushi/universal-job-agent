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
    for key in ("location","employment_type","employer_id","requisition_id"):
        if job.get(key) is not None and not isinstance(job[key],str):
            raise ValueError("Invalid "+key)
    job["employment_type"]=(job.get("employment_type") or "").strip().casefold()
    years=job.get("minimum_experience")
    if years is not None and (type(years) not in (int,float) or not 0<=years<=80):
        raise ValueError("Invalid experience")
    job["source"]=source
    return job

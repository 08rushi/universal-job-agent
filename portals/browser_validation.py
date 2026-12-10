"""Validate browser preparation locally before any candidate-operated handoff."""
from hashlib import sha256
import json
from portals.form_plan import schema,plan,apply_local
from resume_attachment import prepare_attachment

def fingerprint(fields):
    return sha256(json.dumps(fields,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def validate_preview(page,portal,answers,resume,*,attachment_policy,reviewed_schema,reviewed_aliases=None):
    fields=schema(page)
    if not fields or len(fields)>300 or fingerprint(fields)!=reviewed_schema:
        raise ValueError("Form changed or unavailable; review again")
    attachment=prepare_attachment(resume,**attachment_policy)
    result=plan(fields,portal,answers,attachment["path"],reviewed_aliases=reviewed_aliases)
    missing=[f["name"] for f in result["review"] if f["required"]]
    return {"schema_digest":reviewed_schema,"plan":result,"missing_required":missing,
            "ready":bool(result["actions"]) and not result["review"],
            "resume_digest":attachment["sha256"],"submitted":False}

def validate_local_fill(page,portal,answers,resume,*,attachment_policy,reviewed_schema,reviewed_aliases=None):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    preview=validate_preview(page,portal,answers,resume,attachment_policy=attachment_policy,
                             reviewed_schema=reviewed_schema,reviewed_aliases=reviewed_aliases)
    if not preview["ready"]:
        return {"valid":False,"review_required":True,"submitted":False}
    valid=apply_local(page,preview["plan"]["actions"])
    return {"valid":bool(valid),"review_required":not valid,"submitted":False}

"""Combine standard and explicitly reviewed actions in a local browser fixture."""
from portals.browser_validation import validate_preview, fingerprint
from portals.reviewed_answers import compile_reviewed
from portals.form_plan import schema, apply_local

def prepare_complete_local(page,portal,answers,resume,selections,*,attachment_policy,reviewed_schema):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    fields=schema(page)
    preview=validate_preview(page,portal,answers,resume,attachment_policy=attachment_policy,reviewed_schema=reviewed_schema)
    if fingerprint(schema(page))!=reviewed_schema:
        raise ValueError("Form changed")
    standard=preview["plan"]["actions"]
    custom=compile_reviewed(fields,selections,reviewed_schema=reviewed_schema)
    occupied={a["index"] for a in standard}
    if any(a["index"] in occupied for a in custom):
        raise ValueError("Conflicting field mappings")
    actions=standard+custom
    if not actions:
        raise ValueError("Empty application plan")
    valid=apply_local(page,actions)
    return {"valid":bool(valid),"mapped_controls":len(actions),"review_required":True,"submitted":False}

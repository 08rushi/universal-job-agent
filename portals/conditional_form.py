"""Bounded conditional form processing for local browser fixtures."""
from portals.form_plan import schema,plan
from portals.browser_validation import fingerprint
from portals.dynamic_dropdown import select_local_option

def process_local(page,portal,answers,resume,steps,*,reviewed_schema):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    if not isinstance(steps,list) or len(steps)>10:
        raise ValueError("Maximum ten reviewed selections")
    fields=schema(page)
    if not fields or len(fields)>300 or fingerprint(fields)!=reviewed_schema:
        raise ValueError("Initial schema requires review")
    seen=set()
    for step in steps:
        digest=fingerprint(fields)
        if step["schema_digest"]!=digest:
            raise ValueError("Conditional schema requires fresh review")
        control=step["control_id"]
        if control in seen:
            raise ValueError("Repeated control selection")
        seen.add(control)
        select_local_option(page,control,step["option_label"])
        fields=schema(page)
        if not fields or len(fields)>300:
            raise ValueError("Unsupported conditional form")
    result=plan(fields,portal,answers,resume)
    return {"schema_digest":fingerprint(fields),"required_review":[f for f in result["review"] if f["required"]],"mapped_controls":len(result["actions"]),"review_required":True,"submitted":False}

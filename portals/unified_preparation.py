"""Unified local preparation; never submits or reserves a real vacancy."""
from portals.conditional_form import process_local
from portals.complete_form import prepare_complete_local
from portals.custom_questions import review_questions
from portals.form_plan import schema
from portals.browser_validation import fingerprint

def prepare_local(page,portal,answers,resume,*,attachment_policy,initial_schema,steps,final_schema=None,selections=None):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    conditional=process_local(page,portal,answers,resume,steps,reviewed_schema=initial_schema)
    fields=schema(page)
    digest=fingerprint(fields)
    if digest!=conditional["schema_digest"]:
        raise ValueError("Form changed during preparation")
    if final_schema!=digest:
        return {"state":"review_required","schema_digest":digest,"questions":review_questions(fields,answers),"submitted":False}
    result=prepare_complete_local(page,portal,answers,resume,selections or {},attachment_policy=attachment_policy,reviewed_schema=digest,conditional_steps=steps)
    return {**result,"state":"local_validated" if result["valid"] else "review_required","schema_digest":digest,"handoff_created":False}

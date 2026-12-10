"""Candidate-facing hosted form preparation; no automatic remote writes."""
from urllib.parse import urlsplit
from portals.adapters import route
from portals.permissions import permission
from portals.form_plan import schema
from portals.browser_validation import fingerprint, validate_preview
from assisted_application import Assisted
from portals.custom_questions import review_questions

def prepare_hosted(browser,db,key,agent,profile,answers,resume,*,url,attachment_policy,reviewed_schema=None):
    import json
    from contextlib import closing
    assisted=Assisted(db)
    with closing(assisted.ledger.connect()) as conn:
        row=conn.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?",(key,)).fetchone()
    if not row or row[2]!=agent or row[1] not in ("reserved","prepared") or json.loads(row[0])["url"]!=url:
        raise ValueError("Owned reservation and exact URL required")
    policy=permission(url)
    if policy["mode"]!="assisted":
        raise ValueError("Unsupported hosted form")
    host=urlsplit(url).hostname
    target=url.rstrip("/")
    if policy["portal"]=="lever" and not urlsplit(target).path.endswith("/apply"):
        from urllib.parse import urlunsplit
        parts=urlsplit(target)
        target=urlunsplit((parts.scheme,parts.netloc,parts.path+"/apply","",""))
    context=browser.new_context(service_workers="block",accept_downloads=False)
    try:
        def guard(r):
            u=urlsplit(r.request.url)
            if r.request.method in ("GET","HEAD") and u.scheme=="https" and u.hostname==host and not u.username and not u.password and u.port in (None,443):
                r.continue_()
            else:
                r.abort()
        context.route("**/*",guard)
        page=context.new_page()
        response=page.goto(target,wait_until="domcontentloaded",timeout=30000)
        if response is None or response.status!=200 or page.url!=target:
            raise ValueError("Application page changed or unavailable")
        fields=schema(page)
        if not fields or len(fields)>300:
            raise ValueError("Form unavailable or unsupported")
        digest=fingerprint(fields)
        questions=review_questions(fields,answers)
        if reviewed_schema is None:
            return {'application_url':target,'schema_digest':digest,'fields':fields,'questions':questions,'review_required':True,'submitted':False}
        validation=validate_preview(page,policy['portal'],answers,resume,attachment_policy=attachment_policy,reviewed_schema=reviewed_schema)
        if not validation['ready']:
            return {'application_url':target,'schema_digest':digest,'questions':questions,'missing_required':validation['missing_required'],'review':validation['plan']['review'],'review_required':True,'submitted':False}
    finally:
        context.close()
    prepared=assisted.prepare(key,agent,profile,answers,resume,fields)
    return {**prepared,"application_url":target,"schema_digest":digest,"resume_digest":validation["resume_digest"],"review_required":True,"remote_filled":False,"submitted":False}

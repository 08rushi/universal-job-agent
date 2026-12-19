"""Read a hosted form without sending candidate data, then prepare locally."""
import json
from contextlib import closing

from application_queue import ApplicationQueue
from assisted_application import Assisted
from portals.browser import inspect_isolated
from portals.browser_validation import fingerprint
from portals.custom_questions import review_questions
from portals.permissions import permission, application_url
from screening import screen


def prepare_hosted(browser, db, key, agent, profile, answers, resume, *, url, attachment_policy,
                   reviewed_schema=None, selections=None, manual_indices=()):
    service = Assisted(db)
    with closing(service.ledger.connect()) as conn:
        row = conn.execute("SELECT payload,state,agent FROM application_queue WHERE job_key=?", (key,)).fetchone()
        if not row or row[2] != agent or row[1] not in ("reserved", "prepared"):
            raise ValueError("Owned pending reservation required")
        job = json.loads(row[0])
        if job["url"] != url or not ApplicationQueue.current_review(conn, job) or not screen(profile,job)["eligible"]:
            raise ValueError("Current eligible reservation and exact URL required")
    if permission(url)["mode"] != "assisted":
        raise ValueError("Unsupported hosted form")
    document = inspect_isolated(browser, url)
    target = application_url(url)
    fields = document["fields"]
    if document["challenge"] or not fields:
        return {"state":"manual_required", "application_url":target, "submitted":False,
                "remote_filled":False, "review_required":True}
    digest = fingerprint(fields)
    if document["url"] != target or document["schema_digest"] != digest:
        raise ValueError("Inspection changed")
    questions = review_questions(fields, answers)
    if reviewed_schema is None:
        return {**document, "application_url":target, "questions":questions, "review_required":True}
    result = service.prepare(key, agent, profile, answers, resume, fields, attachment_policy=attachment_policy,
                             reviewed_schema=reviewed_schema, selections=selections or {}, manual_indices=manual_indices)
    return {**result, "questions":questions, "review_required":True}

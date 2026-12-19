"""Fail-closed candidate-side capability registry."""
from portals.adapters import route, greenhouse_endpoint, HOSTS
from urllib.parse import urlsplit, urlunsplit
import re
from portals.company import validate_handoff

def permission(url, *, career_url=None, reviewed_host=None):
    portal=route(url)
    u=urlsplit(url)
    if portal=="company" and (career_url is not None or reviewed_host is not None):
        if not isinstance(career_url,str) or route(career_url)!="company":
            raise ValueError("Company career URL required")
        policy=validate_handoff(career_url,url,reviewed_host=reviewed_host)
        return {**policy,"portal":"company","inspection_allowed":True,
                "candidate_handoff_allowed":False,"review_required":True}
    assisted=False
    if portal=="greenhouse":
        try:
            greenhouse_endpoint(url)
            assisted=True
        except ValueError:
            pass
    elif portal=="lever":
        assisted=u.hostname in HOSTS["lever"] and bool(re.fullmatch(
            r"/[A-Za-z0-9_-]+/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}(?:/apply)?/?",u.path))
    return {"portal":portal,"mode":"assisted" if assisted else "manual_required",
            "automatic":False,"remote_write":False,
            "reason":"Candidate-operated form only; automated submission permission unverified"}


def application_url(url):
    """Use the reviewed posting URL, adding Lever's application path once."""
    policy = permission(url)
    if policy["portal"] != "lever" or policy["mode"] != "assisted":
        return url
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    if not path.endswith("/apply"):
        path += "/apply"
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, ""))

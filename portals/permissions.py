"""Fail-closed candidate-side capability registry."""
from portals.adapters import route, greenhouse_endpoint, HOSTS
from urllib.parse import urlsplit
import re

def permission(url):
    portal=route(url)
    u=urlsplit(url)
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

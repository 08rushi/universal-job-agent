"""Direct company candidate handoff validation; no remote writes."""
from urllib.parse import urlsplit
import re
import ipaddress

def _host(url):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None or u.port not in (None,443):
        raise ValueError("HTTPS employer URL required")
    host=u.hostname.lower()
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",host):
        raise ValueError("Invalid public hostname")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP addresses unsupported")
    if host.endswith((".local",".internal",".localhost",".test",".invalid")):
        raise ValueError("Nonpublic hostname")
    return host

def validate_handoff(career_url,application_url,*,reviewed_host):
    """Require exact, independently reviewed host; never infer employer ownership."""
    if not isinstance(reviewed_host,str) or not reviewed_host:
        raise ValueError("Reviewed employer host required")
    if _host(career_url)!=reviewed_host or _host(application_url)!=reviewed_host:
        raise ValueError("Employer host mismatch")
    return {"career_url":career_url,"application_url":application_url,
            "mode":"manual_required","automatic":False,"remote_write":False,
            "ownership_verified":False,"reason":"Human verification of employer and form required"}

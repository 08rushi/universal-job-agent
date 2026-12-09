"""Read-only access to public Lever postings."""
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HOSTS = {
    "jobs.lever.co": "api.lever.co",
    "jobs.eu.lever.co": "api.eu.lever.co",
}
SITE_PATTERN = r"[A-Za-z0-9_-]+"
POSTING_PATTERN = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
PAGE_SIZE = 100
MAX_PAGES = 20
TIMEOUT = 20


class LeverRateLimited(RuntimeError):
    """Lever returned HTTP 429. The caller can defer discovery to another run."""


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _read_json(endpoint, max_bytes):
    request = Request(endpoint, headers={"User-Agent": "UniversalJobAgent/0.1"})
    try:
        with build_opener(_NoRedirects()).open(request, timeout=TIMEOUT) as response:
            raw = response.read(max_bytes + 1)
    except HTTPError as exc:
        exc.close()
        if exc.code == 429:
            raise LeverRateLimited("Lever rate limit reached (HTTP 429)") from exc
        raise
    if len(raw) > max_bytes:
        raise ValueError("Lever response too large")
    return json.loads(raw)


def _posting_url(host, site, posting_id):
    return f"https://{host}/{site}/{posting_id}"


def iter_postings(site, host):
    """Read at most MAX_PAGES pages, failing explicitly if the limit is reached."""
    if host not in HOSTS or not re.fullmatch(SITE_PATTERN, site):
        raise ValueError("Invalid Lever board or host")

    endpoint = f"https://{HOSTS[host]}/v0/postings/{site}"
    for page in range(MAX_PAGES):
        query = urlencode({"mode": "json", "skip": page * PAGE_SIZE, "limit": PAGE_SIZE})
        postings = _read_json(f"{endpoint}?{query}", 10_000_000)
        if not isinstance(postings, list) or len(postings) > PAGE_SIZE:
            raise ValueError("Invalid Lever postings page")
        for posting in postings:
            if not isinstance(posting, dict):
                raise ValueError("Invalid Lever posting")
            posting_id = posting.get("id")
            if not isinstance(posting_id, str) or not re.fullmatch(POSTING_PATTERN, posting_id):
                raise ValueError("Invalid Lever posting ID")
            url = _posting_url(host, site, posting_id)
            if posting.get("hostedUrl") != url or posting.get("applyUrl") != url + "/apply":
                raise ValueError("Lever posting URLs do not match its identity")
            yield posting
        if len(postings) < PAGE_SIZE:
            return
    raise ValueError("Lever pagination limit reached")


def lookup(url, fetch=None):
    u = urlsplit(url)
    if u.scheme != "https" or u.netloc not in HOSTS:
        raise ValueError("Unsupported Lever host")
    match = re.fullmatch(rf"/({SITE_PATTERN})/({POSTING_PATTERN})(?:/apply)?/?", u.path)
    if not match:
        raise ValueError("Unsupported Lever posting path")
    site, job = match.groups()
    endpoint = f"https://{HOSTS[u.netloc]}/v0/postings/{site}/{job}?mode=json"
    data = fetch(endpoint) if fetch is not None else _read_json(endpoint, 2_000_000)
    expected = _posting_url(u.netloc, site, job) + "/apply"
    if not isinstance(data, dict) or data.get("id") != job or data.get("applyUrl") != expected:
        raise ValueError("Posting identity or application URL mismatch")
    return {"portal": "lever", "title": data["text"], "application_url": expected,
            "live_submission": False, "status": "manual_application"}

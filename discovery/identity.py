"""Strong job aliases. Keep original URLs intact for candidate handoff."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from engine import canonical
from screening import identity


def url_alias(url):
    u = urlsplit(canonical(url))
    params = [(k,v) for k,v in parse_qsl(u.query, keep_blank_values=True)
              if not k.lower().startswith("utm_") and k.lower() not in {"gh_src", "lever-source", "lever-origin"}]
    path = u.path
    host = u.netloc
    if host in {"jobs.lever.co", "jobs.eu.lever.co"}:
        path = path.removesuffix("/apply")
    if host == "boards.greenhouse.io":
        host = "job-boards.greenhouse.io"
    return "url:" + urlunsplit((u.scheme, host, path, urlencode(sorted(params)), ""))


def aliases(job):
    names = {identity(job), url_alias(job["url"])}
    if job.get("application_url"):
        names.add(url_alias(job["application_url"]))
    if job.get("employer_reference"):
        company = " ".join(job["company"].casefold().split())
        names.add("employer:" + company + ":" + job["employer_reference"].strip().casefold())
    return names

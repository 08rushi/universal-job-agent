from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from engine import canonical
from screening import screen, identity
from .normalizer import normalize

def freshness(job):
    try:
        value=datetime.fromisoformat(job.get("updated_at") or "")
        return value.timestamp() if value.tzinfo else 0
    except (ValueError,TypeError,OverflowError):
        return 0

def discover(sources,profile):
    errors=[]
    rows=[]
    def fetch(source):
        try:
            return source,source.fetch(),None
        except Exception as exc:
            return source,[],type(exc).__name__
    with ThreadPoolExecutor(max_workers=4) as pool:
        for source,items,error in pool.map(fetch,sources):
            if error:
                errors.append({"source":source.name,"error":error})
            for item in items:
                try:
                    job=normalize(item,source.name)
                    rows.append({"job":job,**screen(profile,job)})
                except (ValueError,TypeError,KeyError) as exc:
                    errors.append({"source":source.name,"error":str(exc)})
    rows.sort(key=lambda r:(not r["eligible"],r["priority"],-(r["skill_score"] or 0),-freshness(r["job"]),r["job"]["url"]))
    seen_keys,seen_urls=set(),set()
    unique=[]
    for row in rows:
        key=identity(row["job"])
        url=canonical(row["job"]["url"])
        if key in seen_keys or url in seen_urls:
            continue
        seen_keys.add(key)
        seen_urls.add(url)
        unique.append(row)
    return {"jobs":unique,"errors":errors,"duplicates":len(rows)-len(unique)}

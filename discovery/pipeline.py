from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.error import HTTPError
from discovery.identity import aliases
from screening import screen
from .normalizer import normalize

def freshness(job):
    try:
        value=datetime.fromisoformat(job.get("updated_at") or "")
        return value.timestamp() if value.tzinfo else 0
    except (ValueError,TypeError,OverflowError,OSError):
        return 0

def discover(sources,profile, *, reviews=None):
    errors=[]
    rows=[]
    def fetch(source):
        try:
            return source,source.fetch(),None
        except HTTPError as exc:
            exc.close()
            return source, [], "HTTP " + str(exc.code)
        except Exception as exc:
            return source,[],type(exc).__name__
    with ThreadPoolExecutor(max_workers=4) as pool:
        for source,items,error in pool.map(fetch,sources):
            if error:
                errors.append({"source":source.name,"error":error})
            for item in items:
                try:
                    job=normalize(item,source.name)
                    if reviews is not None:
                        job = reviews.observe(job)
                    rows.append({"job":job,**screen(profile,job)})
                except (ValueError,TypeError,KeyError) as exc:
                    errors.append({"source":source.name,"error":str(exc)})
    rows.sort(key=lambda r:(not r["eligible"],r["priority"],-(r["skill_score"] or 0),-freshness(r["job"]),r["job"]["url"]))
    unique = group_duplicates(rows)
    return {"jobs":unique,"errors":errors,"duplicates":len(rows)-len(unique)}


def group_duplicates(rows):
    """Connect every alias before choosing the highest ranked row per group."""
    parents = list(range(len(rows)))
    owners = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for index, row in enumerate(rows):
        for name in aliases(row["job"]):
            left, right = root(index), root(owners.setdefault(name, index))
            parents[max(left, right)] = min(left, right)

    groups = {}
    for name, index in owners.items():
        groups.setdefault(root(index), []).append(name)
    return [dict(rows[index], aliases=sorted(groups[index])) for index in sorted(groups)]

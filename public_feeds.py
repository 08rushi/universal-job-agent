"""Stateless public adapter monitor. No candidate inputs or queue access."""
import json
from datetime import datetime, timezone

from discovery.normalizer import normalize
from discovery.pipeline import group_duplicates
from discovery.sources import GreenhouseSource, LeverSource
from portals.lever import LeverRateLimited


def probe(sources):
    feeds = []
    for source in sources:
        result = {"feed": source.name, "status": "error", "unique": 0, "duplicates": 0}
        try:
            rows = [{"job": normalize(job, source.name)} for job in source.fetch()]
            count = len(group_duplicates(rows))
            result.update(status="ok" if count else "empty", unique=count, duplicates=len(rows)-count)
        except LeverRateLimited:
            result["status"] = "rate_limited"
        except Exception:
            # Response content and exception messages must not reach public logs.
            pass
        feeds.append(result)
    return {"checked_utc": datetime.now(timezone.utc).isoformat(), "feeds": feeds,
            "healthy": bool(feeds) and all(f["status"] == "ok" for f in feeds)}


if __name__ == "__main__":
    result = probe([GreenhouseSource("gitlab", "GitLab"), LeverSource("zoox", "Zoox")])
    print(json.dumps(result))
    raise SystemExit(int(not result["healthy"]))

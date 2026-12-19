"""Single-host daily dry-run scheduler. No automatic takeover or live submission."""
import argparse
import json
import sqlite3
import os
import re
from threading import Lock
from contextlib import closing
from datetime import datetime,time
from pathlib import Path
from engine import CONFIG
from reporting import IST
from agent_cli import run
from profile import load_profile
from discovery.sources import JsonSource,GreenhouseSource,LeverSource

ROOT=Path(__file__).resolve().parent
DB=ROOT/"private"/"jobs.sqlite"
SETTINGS=ROOT/"private"/"scheduler.json"

class Scheduler:
    def __init__(self,path=DB):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS scheduled_runs(
                day TEXT NOT NULL, agent TEXT NOT NULL, state TEXT NOT NULL,
                started TEXT NOT NULL, finished TEXT, reserved INTEGER,
                PRIMARY KEY(day,agent))""")
    def connect(self):
        return sqlite3.connect(self.path,timeout=15)
    def tick(self,worker,now=None):
        now=now or datetime.now(IST)
        if now.tzinfo is None:
            raise ValueError("Timezone required")
        now=now.astimezone(IST)
        if now.time()<time.fromisoformat(CONFIG["schedule"]):
            return []
        day=now.date().isoformat()
        results=[]
        for agent in CONFIG["agents"]:
            with closing(self.connect()) as db,db:
                db.execute("BEGIN IMMEDIATE")
                # Never start a new run while an unresolved prior run exists.
                if db.execute("SELECT 1 FROM scheduled_runs WHERE agent=? AND state='running'",(agent,)).fetchone():
                    continue
                if not db.execute("INSERT OR IGNORE INTO scheduled_runs(day,agent,state,started) VALUES(?,?,'running',?)",(day,agent,now.isoformat())).rowcount:
                    continue
            state="failed"
            reserved=None
            try:
                result=worker(agent)
                if not isinstance(result,dict) or result.get("submitted")!=0 or result.get("mode")!="dry-run":
                    raise ValueError("Expected dry-run result")
                reserved=len(result["reserved"])
                degraded = any(item.get("analysis_status") in ("failed", "budget_exhausted")
                               for item in result.get("review", []))
                state="partial" if result.get("errors") or degraded else "complete"
            except Exception:
                pass
            with closing(self.connect()) as db,db:
                db.execute("UPDATE scheduled_runs SET state=?,finished=?,reserved=? WHERE day=? AND agent=? AND state='running'",(state,datetime.now(IST).isoformat(),reserved,day,agent))
            results.append({"day":day,"agent":agent,"state":state,"reserved":reserved})
        return results
    def history(self):
        with closing(self.connect()) as db:
            db.row_factory=sqlite3.Row
            return [dict(row) for row in db.execute("SELECT * FROM scheduled_runs ORDER BY day DESC,agent LIMIT 90")]
    def acknowledge_interrupted(self,day,agent):
        # Operator must independently establish worker has stopped.
        with closing(self.connect()) as db,db:
            if db.execute("UPDATE scheduled_runs SET state='interrupted',finished=? WHERE day=? AND agent=? AND state='running'",(datetime.now(IST).isoformat(),day,agent)).rowcount!=1:
                raise ValueError("No running record")

def cron_credentials(private, settings):
    mode = settings.get("gemini_credentials", "environment")
    if mode == "environment":
        return {}
    if mode != "private_file" or settings.get("ai_providers", {}).get("gemini") != "gemini":
        raise ValueError("Unexpected credential mode")
    path = private / "gemini.json"
    if (private.is_symlink() or path.is_symlink() or not path.is_file()
            or (os.name == "posix" and (private.stat().st_mode | path.stat().st_mode) & 0o077)):
        raise ValueError("Expected private local credentials")
    with path.open("rb") as stream:
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError("Oversized provider configuration")
    data = json.loads(raw)
    required = {"GEMINI_API_KEY", "JOB_AGENT_GEMINI_MODEL", "JOB_AGENT_GEMINI_FREE_TIER"}
    if (not isinstance(data, dict) or set(data) != required
            or not all(isinstance(v, str) for v in data.values())
            or not re.fullmatch(r"[!-~]+", data["GEMINI_API_KEY"])
            or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", data["JOB_AGENT_GEMINI_MODEL"])
            or data["JOB_AGENT_GEMINI_FREE_TIER"] != "confirmed"):
        raise ValueError("Invalid free-tier provider configuration")
    return data


class DailyFeed:
    """Share one immutable public feed result across the scheduled worker pass."""
    def __init__(self, source):
        self.name = source.name
        self.source = source
        self.lock = Lock()
        self.day = None

    def fetch(self):
        with self.lock:
            day = datetime.now(IST).date()
            if day != self.day:
                try:
                    self.rows = self.source.fetch()
                except Exception:
                    self.rows = None
                    self.day = day
                    raise
                self.day = day
            if self.rows is None:
                raise RuntimeError("Public feed failed earlier in this cycle")
            # Normalization creates a new job dict for each worker.
            return self.rows


def configuration(root=ROOT):
    if CONFIG["live_submission"] is not False:
        raise ValueError("Live submission unsupported")
    with (root/"private"/"scheduler.json").open(encoding="utf-8") as stream:
        raw=stream.read(65537)
    if len(raw)>65536:
        raise ValueError("Scheduler configuration too large")
    settings=json.loads(raw)
    if settings.get("enabled") is not True or settings.get("host_role")!="primary":
        raise ValueError("Primary scheduler not enabled")
    sources=[]
    for item in settings.get("sources",[]):
        kind=item["kind"]
        if kind=="json":
            path = (root / item["path"]).resolve()
            if not path.is_relative_to((root / "private").resolve()) or not path.is_file():
                raise ValueError("Expected private export")
            sources.append(JsonSource(path))
        elif kind=="greenhouse":
            sources.append(DailyFeed(GreenhouseSource(item["board"],item["company"])))
        elif kind=="lever":
            sources.append(DailyFeed(LeverSource(item["board"],item["company"],region=item.get("region","us"))))
        else:
            raise ValueError("Unsupported source")
    if not sources:
        raise ValueError("No approved sources")
    profile=load_profile(root/"private"/"profile.json")
    providers=settings.get("ai_providers",{})
    if not isinstance(providers,dict) or any(a not in ("gemini","antigravity") or p!=a for a,p in providers.items()):
        raise ValueError("Unsupported provider mapping")
    if type(settings.get("gmail", False)) is not bool:
        raise ValueError("Expected boolean Gmail opt-in")
    db = root / "private" / "jobs.sqlite"
    def worker(agent):
        from ai_gateway import scheduled_credentials
        credentials = cron_credentials(root / "private", settings) if agent == "gemini" else None
        token = scheduled_credentials.set(credentials or None)
        try:
            return run(agent, profile, sources, db, ai_provider=providers.get(agent))
        finally:
            scheduled_credentials.reset(token)
    return settings, worker

def configured_worker():
    return configuration()[1]

def require_primary_ledger(private):
    from recovery import readonly
    if private.is_symlink():
        raise ValueError("Linked private directory")
    with closing(readonly(private/"jobs.sqlite")) as db:
        if not db.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                          AND name IN ('scheduled_runs','claims')""").fetchone():
            raise ValueError("Missing ledger schema")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--history",action="store_true")
    parser.add_argument("--acknowledge-stopped",nargs=2,metavar=("DAY","AGENT"))
    args=parser.parse_args()
    try:
        require_primary_ledger(DB.parent)
        if args.history:
            from recovery import readonly
            with closing(readonly(DB)) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute("SELECT * FROM scheduled_runs ORDER BY day DESC,agent LIMIT 90")
                print(json.dumps([dict(row) for row in rows]))
            return
    except (ValueError, OSError, sqlite3.Error):
        parser.error("Missing or invalid primary ledger. Recover it or explicitly initialize a new host.")
    scheduler=Scheduler(DB)
    if args.acknowledge_stopped:
        scheduler.acknowledge_interrupted(*args.acknowledge_stopped)
        result={"state":"interrupted"}
    else:
        result=scheduler.tick(configured_worker())
    print(json.dumps(result))

if __name__=="__main__":
    main()

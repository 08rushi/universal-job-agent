"""Persistent, quota-bounded coordination of synthetic provider probes."""
from contextlib import closing
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta
import sqlite3
import json
from pathlib import Path

PROVIDERS=("gemini","antigravity","chatgpt")
DEFAULT_DB=Path(__file__).resolve().parent / "private" / "provider_runs.sqlite"
IST=timezone(timedelta(hours=5,minutes=30))

_active_attempt=ContextVar("active_provider_attempt",default=None)

def require_attempt(provider):
    if _active_attempt.get()!=provider:
        raise RuntimeError("Live transport requires a reserved provider attempt")
    _active_attempt.set(None)

class BudgetExhausted(RuntimeError):
    pass

class Coordinator:
    def __init__(self,path=DEFAULT_DB,limits=None):
        self.path=path
        self.limits=dict(limits if limits is not None else {p:1 for p in PROVIDERS})
        if set(self.limits)!=set(PROVIDERS) or any(type(v)!=int or v<0 for v in self.limits.values()):
            raise ValueError("Invalid probe budgets")
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS provider_runs (id INTEGER PRIMARY KEY, provider TEXT NOT NULL, day TEXT NOT NULL, state TEXT NOT NULL, usage TEXT)")
            db.execute("CREATE INDEX IF NOT EXISTS provider_runs_day_idx ON provider_runs(provider,day)")
    def connect(self):
        return sqlite3.connect(self.path,timeout=15)
    def reserve_attempt(self,provider):
        """Atomically reserve one provider attempt, including failed attempts."""
        if provider not in PROVIDERS:
            raise ValueError("Unknown provider")
        day=datetime.now(IST).date().isoformat()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count=db.execute("SELECT COUNT(*) FROM provider_runs WHERE provider=? AND day=?",(provider,day)).fetchone()[0]
            if count>=self.limits[provider]:
                return None
            run_id=db.execute("INSERT INTO provider_runs(provider,day,state) VALUES (?,?,'in_flight')",(provider,day)).lastrowid
        return run_id
    def finish_attempt(self,run_id,state,usage=None):
        if state not in {"failed","response_validated","bridge_only"}:
            raise ValueError("Invalid attempt state")
        raw=usage if isinstance(usage,dict) else {}
        safe={k:v for k,v in raw.items() if k in ("input_tokens","output_tokens","total_tokens","promptTokenCount","candidatesTokenCount","totalTokenCount") and type(v)==int and v>=0}
        with closing(self.connect()) as db, db:
            changed=db.execute("UPDATE provider_runs SET state=?,usage=? WHERE id=? AND state='in_flight'",(state,json.dumps(safe),run_id)).rowcount
            if changed!=1:
                raise ValueError("Attempt already finalized or missing")
        return safe

    def execute_attempt(self,provider,operation):
        run_id=self.reserve_attempt(provider)
        if run_id is None:
            raise BudgetExhausted("Provider daily attempt budget exhausted")
        try:
            token=_active_attempt.set(provider)
            try:
                result=operation()
            finally:
                _active_attempt.reset(token)
            if not isinstance(result,dict) or result.get("provider")!=provider:
                raise ValueError("Invalid provider response")
        except Exception:
            self.finish_attempt(run_id,"failed")
            raise
        self.finish_attempt(run_id,"bridge_only" if provider=="chatgpt" else "response_validated",result.get("usage") if isinstance(result,dict) else None)
        return result

    def run(self,provider,adapter=None):
        if provider not in PROVIDERS:
            raise ValueError("Unknown provider")
        if adapter is None:
            return {"provider":provider,"state":"unavailable"}
        run_id=self.reserve_attempt(provider)
        if run_id is None:
            return {"provider":provider,"state":"budget_exhausted"}
        state="failed"
        usage={}
        try:
            token=_active_attempt.set(provider)
            try:
                result=adapter()
            finally:
                _active_attempt.reset(token)
            if result.get("provider")!=provider or result.get("answer")!={"connection":"ok"}:
                raise ValueError("Invalid provider response")
            state="response_validated"
            if provider=="chatgpt":
                state="bridge_only"
            raw=result.get("usage",{})
            usage=raw
        except Exception:
            state="failed"
        usage=self.finish_attempt(run_id,state,usage)
        return {"provider":provider,"state":state,"run_id":run_id,"usage":usage}
    def history(self):
        with closing(self.connect()) as db:
            return [{"id":r[0],"provider":r[1],"day":r[2],"state":r[3],"usage":json.loads(r[4] or "{}")} for r in db.execute("SELECT id,provider,day,state,usage FROM provider_runs ORDER BY id")]
    def run_all(self,adapters):
        return [self.run(p,adapters.get(p)) for p in PROVIDERS]

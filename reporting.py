"""Daily IST reports. No reservation or email hint counts as a submission."""
import argparse
import os
import tempfile
import json
from pathlib import Path
from datetime import datetime,date,time,timedelta,timezone
from contextlib import closing
from application_queue import ApplicationQueue
from gmail_review import Review
from engine import CONFIG

IST=timezone(timedelta(hours=5,minutes=30))
def record_summary(db,result):
    with closing(ApplicationQueue(db).ledger.connect()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS run_metrics (id INTEGER PRIMARY KEY, day TEXT, agent TEXT, payload TEXT)")
        metrics={k:result[k] for k in ("discovered","eligible","enqueued","errors","duplicates")}
        metrics.update(review_count=len(result.get("review", [])), reviewed=result.get("reviewed", 0),
                       rejected=result.get("rejected", 0))
        metrics["analysis"] = {
            "success": sum("analysis" in x for x in result.get("review", [])),
            **{k: sum(x.get("analysis_status") == k for x in result.get("review", []))
               for k in ("failed", "budget_exhausted")}
        }
        conn.execute("INSERT INTO run_metrics(day,agent,payload) VALUES(?,?,?)",(datetime.now(IST).date().isoformat(),result["agent"],json.dumps(metrics)))

def build_report(db,day):
    day=date.fromisoformat(day)
    start=datetime.combine(day,time.min,IST)
    end=start+timedelta(days=1)
    queue=ApplicationQueue(db)
    Review(db)
    with closing(queue.ledger.connect()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS run_metrics (id INTEGER PRIMARY KEY, day TEXT, agent TEXT, payload TEXT)")
        conn.execute("BEGIN")
        rows=conn.execute("SELECT agent,payload,state,job_key FROM application_queue WHERE allocation_day=? ORDER BY agent,job_key",(day.isoformat(),)).fetchall()
        metrics=conn.execute("SELECT agent,payload FROM run_metrics WHERE day=?",(day.isoformat(),)).fetchall()
        mail=conn.execute("SELECT category,job_key IS NOT NULL,count(*) FROM mail_events WHERE received_ms>=? AND received_ms<? GROUP BY category,job_key IS NOT NULL",(int(start.timestamp()*1000),int(end.timestamp()*1000))).fetchall()
        reviewed=conn.execute("SELECT r.decision,m.category,count(*) FROM mail_reviews r JOIN mail_events m ON m.message_id=r.message_id WHERE m.received_ms>=? AND m.received_ms<? GROUP BY r.decision,m.category",(int(start.timestamp()*1000),int(end.timestamp()*1000))).fetchall()
        imports = conn.execute("""SELECT m.category,count(*) FROM mail_imports i
            JOIN mail_events m ON i.message_id=m.message_id WHERE i.day=? GROUP BY m.category""",
            (day.isoformat(),)).fetchall()
        operations = {"newly_imported_hints": [{"category": c, "count": n} for c, n in imports]}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='daily_operations'").fetchone():
            row = conn.execute("SELECT gmail,providers FROM daily_operations WHERE day=?", (day.isoformat(),)).fetchone()
            if row:
                states = dict(conn.execute("SELECT agent,state FROM scheduled_runs WHERE day=?", (day.isoformat(),)))
                operations["operations"] = {"gmail": row[0], "initial_providers": json.loads(row[1]),
                                            "runs": {a: states.get(a, "blocked") for a in CONFIG["agents"]}}
        receipts = {}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pilot_receipts'").fetchone():
            receipts = {(k, a): stamp for k, a, stamp in conn.execute(
                "SELECT job_key,agent,submitted_ist FROM pilot_receipts")}
        handoffs={}
        confirmations={}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='assisted_attempts'").fetchone():
            handoffs={(k,a):s for k,a,s in conn.execute("SELECT job_key,agent,state FROM assisted_attempts")}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='confirmation_hints'").fetchone():
            confirmations={(k,a):n for k,a,n in conn.execute("SELECT job_key,agent,count(*) FROM confirmation_hints GROUP BY job_key,agent")}
        live={}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='live_attempts'").fetchone():
            live={(k,a):{'state':s,'http_status':h} for k,a,s,h in conn.execute('SELECT job_key,agent,state,http_status FROM live_attempts')}
        attempts={}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulated_attempts'").fetchone():
            attempts=dict(conn.execute("SELECT job_key,state FROM simulated_attempts"))
    agents={}
    for agent in CONFIG["agents"]:
        jobs=[]
        for owner,payload,state,key in rows:
            if owner!=agent:
                continue
            j=json.loads(payload)
            jobs.append({"company":j["company"],"title":j["title"],"location":j.get("location"),"fully_remote":j.get("fully_remote"),"annual_salary_min_inr":j.get("annual_salary_min_inr"),"discovery_source":j.get("source"),"job_url":j["url"],"application_url":j.get("application_url") or j["url"],"verified_facts":j.get("verified_facts",[]),"recruiter_email":None,"recruiter_phone":None,"current_state":state,"simulation_state":attempts.get(key),"handoff_state":handoffs.get((key,agent)),"reviewed_confirmation_hints":confirmations.get((key,agent),0),"live_attempt":live.get((key,agent)),"employer_verified":False,"independent_receipt_verified":(key,agent) in receipts,"verified_submission_ist":receipts.get((key,agent))})
        runs=[json.loads(p) for a,p in metrics if a==agent]
        agents[agent]={"reserved":len(jobs),"live_attempts":sum(j["live_attempt"] is not None for j in jobs),"live_unresolved":sum(j["live_attempt"] is not None and j["live_attempt"]["state"] in ("in_flight","outcome_unknown") for j in jobs),"candidate_reported":sum(j["handoff_state"]=="candidate_reported" for j in jobs),"reviewed_confirmation_jobs":sum(j["reviewed_confirmation_hints"]>0 for j in jobs),"submitted":0,"reservation_shortfall":max(0,CONFIG["daily_target_per_agent"]-len(jobs)),"submission_shortfall":CONFIG["daily_target_per_agent"],"run_count":len(runs),"discovered_observations":sum(r["discovered"] for r in runs) if runs else None,"eligible_observations":sum(r["eligible"] for r in runs) if runs else None,"duplicates_within_runs":sum(r["duplicates"] for r in runs) if runs else None,"errors":[e for r in runs for e in r["errors"]],"jobs":jobs}
        verified = [{"job_key": k, "submitted_ist": stamp, "source": "independent_portal_review"}
                    for (k, a), stamp in receipts.items() if a == agent and stamp[:10] == day.isoformat()]
        agents[agent].update(verified_submissions=verified, submitted=len(verified),
                             submission_shortfall=max(0, CONFIG["daily_target_per_agent"] - len(verified)))
        agents[agent]["analysis"] = {
            key: sum(r.get("analysis", {}).get(key, 0) for r in runs)
            for key in ("success", "failed", "budget_exhausted")
        }
        for metric in ("review_count", "reviewed", "rejected"):
            agents[agent][metric + "_observations"] = sum(r.get(metric, 0) for r in runs) if runs else None
    return {**operations,"date":day.isoformat(),"timezone":"Asia/Kolkata","mode":"dry-run-and-assisted-tracking","agents":agents,"totals":{"reserved":sum(a["reserved"] for a in agents.values()),"submitted":sum(a["submitted"] for a in agents.values()),"submission_shortfall":sum(a["submission_shortfall"] for a in agents.values())},"reviewed_email_hints":[{"decision":d,"category":c,"count":n} for d,c,n in reviewed],"email_hints":[{"category":c,"matched":bool(m),"count":n,"review_required":True} for c,m,n in mail],"notes":["Discovery counts are observations, not globally unique jobs.","Job states are current, not historical end-of-day snapshots.","Email hints are unverified; empty results do not prove no mail.","Verified counts use independently reviewed employer portal evidence by submission date in IST. Candidate reports and HTTP acknowledgements are not verified submissions."]}

def write_report(report, output):
    folder = Path(output) / report["date"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    files = [(k, {"date": report["date"], "agent": k, **v}) for k, v in report["agents"].items()]
    for name, data in [*files, ("consolidated", report)]:
        fd, tmp = tempfile.mkstemp(dir=folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, folder / (name + ".json"))
        finally:
            Path(tmp).unlink(missing_ok=True)
    return folder

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="private/jobs.sqlite")
    p.add_argument("--date",default=datetime.now(IST).date().isoformat())
    p.add_argument("--output",default="reports")
    a=p.parse_args()
    if not Path(a.db).is_file():
        p.error("Database does not exist")
    report=build_report(a.db,a.date)
    print(write_report(report, a.output))
if __name__=="__main__":
    main()

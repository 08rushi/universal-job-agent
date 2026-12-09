"""Provider-neutral local orchestration; no external AI invocation or submission."""
import argparse
import json
from pathlib import Path
from engine import CONFIG
from profile import load_profile
from discovery.sources import JsonSource, GreenhouseSource
from discovery.pipeline import discover
from application_queue import ApplicationQueue
from reporting import record_summary

def run(agent,profile,sources,db,limit=None):
    if agent not in CONFIG["agents"]:
        raise ValueError("Unknown agent")
    target=CONFIG["daily_target_per_agent"] if limit is None else limit
    if type(target) is not int or not 0<=target<=CONFIG["daily_target_per_agent"]:
        raise ValueError("Invalid reservation limit")
    result=discover(sources,profile)
    queue=ApplicationQueue(db)
    added=sum(queue.enqueue(row["job"],profile) for row in result["jobs"] if row["eligible"])
    reserved=[]
    for _ in range(target):
        item=queue.allocate(agent,profile)
        if item is None:
            break
        reserved.append({"job_key":item["job_key"],"company":item["job"]["company"],"title":item["job"]["title"],"url":item["job"]["url"]})
    queue.ledger.record_run(agent,"dry-run")
    summary={"duplicates":result["duplicates"],"agent":agent,"discovered":len(result["jobs"]),"eligible":sum(r["eligible"] for r in result["jobs"]),"enqueued":added,"reserved":reserved,"reservation_shortfall":target-len(reserved),"submitted":0,"errors":result["errors"],"mode":"dry-run"}
    record_summary(db,summary)
    return summary

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--agent",required=True,choices=CONFIG["agents"])
    p.add_argument("--profile",default="private/profile.json")
    p.add_argument("--db",default="private/jobs.sqlite")
    p.add_argument("--json",action="append",default=[])
    p.add_argument("--greenhouse",action="append",nargs=2,default=[])
    p.add_argument("--limit",type=int)
    a=p.parse_args()
    sources=[JsonSource(x) for x in a.json]+[GreenhouseSource(*x) for x in a.greenhouse]
    if not sources:
        p.error("Provide an authorized source")
    Path(a.db).parent.mkdir(parents=True,exist_ok=True)
    print(json.dumps(run(a.agent,load_profile(a.profile),sources,a.db,a.limit),indent=2))
if __name__=="__main__":
    main()

"""Local screening and optional bounded AI review; no live submission."""
import argparse
import json
from pathlib import Path
from engine import CONFIG, match
from profile import load_profile
from discovery.sources import JsonSource, GreenhouseSource, LeverSource
from discovery.pipeline import discover
from application_queue import ApplicationQueue
from reporting import record_summary
from coordination import BudgetExhausted
from ai_job_analysis import extract_public
from live_skill import safe_error
from vacancy_review import Reviews
from job_analysis import analyze
from screening import identity, screen

def run(agent,profile,sources,db,limit=None,*,daily_capacity=None,ai_provider=None,analyzer=extract_public):
    if agent not in CONFIG["agents"]:
        raise ValueError("Unknown agent")
    default=CONFIG["daily_target_per_agent"]
    capacity=default if daily_capacity is None else daily_capacity
    target=min(default,capacity) if limit is None and type(capacity) is int else limit
    if type(capacity) is not int or capacity<0 or type(target) is not int or not 0<=target<=capacity:
        raise ValueError("Invalid reservation capacity or limit")
    if ai_provider not in (None,"gemini","antigravity"):
        raise ValueError("Unsupported AI analysis provider")
    result=discover(sources,profile,reviews=Reviews(db))
    reviews=[]
    exhausted=False
    for row in result["jobs"]:
        if row["state"]!="review":
            continue
        job=row["job"]
        review={"snapshot":job["snapshot"],"company":job["company"],"title":job["title"],
                "matched_skills":row["matched_skills"], "missing_skills":row["missing_skills"],
                "application_url":job.get("application_url") or job["url"],
                "hints":analyze(job.get("description")), "url":job["url"],"reasons":row["reasons"],"skill_score":row["skill_score"]}
        if ai_provider and not exhausted and job.get("description"):
            try:
                analysis=analyzer(job["description"],ai_provider)
                review["analysis"]=analysis
                skills=[i["value"] for i in analysis["items"] if i["kind"]=="required_skill"]
                review["advisory_skill_score"]=match(profile["skills"],skills)
                review["advisory_only"]=True
            except BudgetExhausted:
                exhausted=True
                review["analysis_status"]="budget_exhausted"
            except Exception as exc:
                review["analysis_status"]="failed"
                review["diagnostic"]=safe_error(exc)
        reviews.append(review)
    queue=ApplicationQueue(db)
    eligible = [row for row in result["jobs"] if row["eligible"]]
    added = sum(queue.enqueue(row["job"], profile, group_aliases=row["aliases"]) for row in eligible)
    current = {identity(row["job"]): row["job"]["snapshot"] for row in eligible}
    reserved=[]
    for _ in range(min(target, len(current))):
        item=queue.allocate(agent,profile,daily_capacity=capacity,current=current)
        if item is None:
            break
        verdict = screen(profile, item["job"])
        reserved.append({"skill_score":verdict["skill_score"], "matched_skills":verdict["matched_skills"],
                         "missing_skills":verdict["missing_skills"], "priority":verdict["priority"],
                         "job_key":item["job_key"],"company":item["job"]["company"],"title":item["job"]["title"],"url":item["job"]["url"]})
    queue.ledger.record_run(agent,"dry-run")
    summary={"duplicates":result["duplicates"],"agent":agent,"discovered":len(result["jobs"]),
             "eligible":sum(r["eligible"] for r in result["jobs"]),"enqueued":added,
             "reserved":reserved,"reservation_shortfall":max(0,target-len(reserved)),
             "daily_capacity":capacity,"review":reviews,
             "reviewed":sum("verified_facts" in row["job"] for row in result["jobs"]),
             "rejections":[{"url":r["job"]["url"],"reasons":r["reasons"],"missing_skills":r["missing_skills"]} for r in result["jobs"] if r["state"]=="rejected"],"rejected":sum(r["state"]=="rejected" for r in result["jobs"]),
             "submitted":0,"errors":result["errors"],"mode":"dry-run"}
    record_summary(db,summary)
    return summary

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--agent",required=True,choices=CONFIG["agents"])
    p.add_argument("--profile",default="private/profile.json")
    p.add_argument("--db",default="private/jobs.sqlite")
    p.add_argument("--json",action="append",default=[])
    p.add_argument("--greenhouse",action="append",nargs=2,default=[])
    p.add_argument("--lever",action="append",nargs=3,metavar=("BOARD","COMPANY","REGION"),default=[])
    p.add_argument("--limit",type=int)
    p.add_argument("--daily-capacity",type=int,help="Explicit reservation capacity; not an AI quota increase")
    p.add_argument("--ai-provider",choices=("gemini","antigravity"),help="Opt in to analysis of public descriptions only")
    a=p.parse_args()
    sources=[JsonSource(x) for x in a.json]+[GreenhouseSource(*x) for x in a.greenhouse]+[LeverSource(board,company,region=region) for board,company,region in a.lever]
    if not sources:
        p.error("Provide an authorized source")
    Path(a.db).parent.mkdir(parents=True,exist_ok=True)
    print(json.dumps(run(a.agent,load_profile(a.profile),sources,a.db,a.limit,daily_capacity=a.daily_capacity,ai_provider=a.ai_provider),indent=2))
if __name__=="__main__":
    main()

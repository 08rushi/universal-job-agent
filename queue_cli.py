import argparse
import json
from pathlib import Path
from application_queue import ApplicationQueue
from profile import load_profile
from engine import CONFIG
from job_analysis import analyze

def main():
    parser=argparse.ArgumentParser(description="Local application preparation queue")
    parser.add_argument("--db",default="private/jobs.sqlite")
    parser.add_argument("--profile",required=True)
    parser.add_argument("--results")
    parser.add_argument("--allocate",choices=CONFIG["agents"])
    args=parser.parse_args()
    profile=load_profile(args.profile)
    Path(args.db).parent.mkdir(parents=True,exist_ok=True)
    queue=ApplicationQueue(args.db)
    if args.results:
        rows=json.loads(Path(args.results).read_text(encoding="utf-8"))["jobs"]
        count=0
        for row in rows:
            job=row["job"]
            job["analysis"]=analyze(job.get("description"))
            count+=queue.enqueue(job,profile)
        print(json.dumps({"enqueued":count}))
    if args.allocate:
        print(json.dumps(queue.allocate(args.allocate,profile)))
    print(json.dumps(queue.summary()))
if __name__=="__main__":
    main()

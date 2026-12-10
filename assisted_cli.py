"""Interactive local candidate handoff; never writes to a remote form."""
import argparse
import json
import getpass
from pathlib import Path
from assisted_application import Assisted
from profile import load_profile
from engine import CONFIG

ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["prepare","attest"])
    p.add_argument("key")
    p.add_argument("--agent",required=True,choices=CONFIG["agents"])
    p.add_argument("--fields",type=Path,help="Locally inspected form schema JSON")
    args=p.parse_args()
    private=ROOT/"private"
    a=Assisted(private/"jobs.sqlite")
    if args.action=="attest":
        if input("Have you personally submitted this application? Type YES: ")!="YES":
            return
        print(json.dumps(a.attest(args.key,args.agent,getpass.getpass("Receipt evidence (not independently verified): "))))
        return
    if not args.fields or args.fields.stat().st_size>1_000_000:
        p.error("Bounded local schema file required")
    fields=json.loads(args.fields.read_text(encoding="utf-8"))
    profile=load_profile(private/"profile.json")
    answers=json.loads((private/"candidate_answers.json").read_text(encoding="utf-8"))
    resume=(ROOT/answers["resume"]).resolve()
    if not resume.is_relative_to(private.resolve()):
        raise ValueError("Resume must remain in private directory")
    result=a.prepare(args.key,args.agent,profile,answers,resume,fields)
    print(json.dumps({k:result[k] for k in ("company","title","url","mode")},indent=2))
    print("Mapped field names:",[x["name"] for x in result["plan"]["actions"]])
    print("Fields requiring review:",[x["name"] for x in result["plan"]["review"]])
    if input("Review your answers and vacancy; type HANDOFF to reserve manual application: ")=="HANDOFF":
        print(json.dumps(a.begin(args.key,args.agent,result["preparation_token"],reviewed=True,review_digest=a.review_digest(fields,result["plan"]["actions"],resume))))
        print("Open the official URL above and complete the form yourself. Do not reapply if uncertain.")

if __name__=="__main__":
    main()

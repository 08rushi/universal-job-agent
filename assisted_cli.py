"""Interactive local candidate handoff; never writes to a remote form."""
import argparse
from contextlib import closing
import json
import getpass
from pathlib import Path
from assisted_application import Assisted
from profile import load_profile
from portals.permissions import permission
from engine import CONFIG

ROOT=Path(__file__).resolve().parent

def inspection_fields(document, job_url):
    """Accept the inspector envelope or a legacy list of full schema rows."""
    if isinstance(document, dict):
        urls = [job_url]
        if permission(job_url)["portal"] == "lever":
            urls.append(job_url.rstrip("/") + "/apply")
        if (document.get("url") not in urls or document.get("http_status") != 200
                or document.get("submitted") is not False):
            raise ValueError("Expected a successful read-only inspection of this vacancy")
        document = document.get("fields")
    required = {"index", "name", "type", "visible", "disabled", "required",
                "label", "group", "options", "choice"}
    if not isinstance(document, list) or not 1 <= len(document) <= 300:
        raise ValueError("Expected 1 to 300 inspected fields")
    for index, field in enumerate(document):
        if (not isinstance(field, dict) or not required.issubset(field)
                or type(field["index"]) is not int or field["index"] != index
                or not all(isinstance(field[k], str) for k in ("name", "type", "label", "group"))
                or not all(type(field[k]) is bool for k in ("visible", "disabled", "required"))
                or not isinstance(field.get("id", ""), str) or not isinstance(field["options"], list)):
            raise ValueError("Invalid field schema. Run the current inspector again.")
    return document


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
    with closing(a.ledger.connect()) as db:
        row = db.execute("SELECT url FROM application_queue WHERE job_key=? AND agent=?",
                         (args.key, args.agent)).fetchone()
    if not row:
        p.error("Owned reservation required")
    try:
        fields = inspection_fields(json.loads(args.fields.read_text(encoding="utf-8")), row[0])
    except ValueError as exc:
        p.error(str(exc))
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

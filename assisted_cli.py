"""Interactive local candidate handoff; never writes to a remote form."""
import argparse
from contextlib import closing
import json
import getpass
from pathlib import Path
from assisted_application import Assisted
from profile import load_profile
from portals.permissions import application_url, permission
from portals.browser_validation import fingerprint
from portals.custom_questions import grouped_questions
from engine import CONFIG

ROOT=Path(__file__).resolve().parent

def inspection_fields(document, job_url):
    """Accept the inspector envelope or a legacy list of full schema rows."""
    if isinstance(document, dict):
        urls = [job_url, application_url(job_url)]
        if (document.get("challenge", False) is not False or document.get("url") not in urls or document.get("http_status") != 200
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
                or not isinstance(field.get("id", ""), str) or not isinstance(field["options"], list)
                or any(type(field.get(k, False)) is not bool for k in ("readonly","ariaHidden","ariaRequired","nativeRequired"))
                or any(not isinstance(o, dict) or not isinstance(o.get("value"), str)
                       or type(o.get("disabled")) is not bool for o in field["options"])):
            raise ValueError("Invalid field schema. Run the current inspector again.")
    return document


def read_json(path):
    with path.open("rb") as stream:
        data = stream.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("Oversized input")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def load_inputs(args, private, url):
    doc = read_json(args.fields)
    fields = inspection_fields(doc, url)
    digest = fingerprint(fields)
    if (doc.get("challenge") is not False or doc.get("schema_digest") != digest
            or doc["url"] != application_url(url)):
        raise ValueError("Reinspect the exact application URL with the current inspector")
    review = read_json(args.review)
    if review.get("schema_digest") != digest:
        raise ValueError("Review the current schema before continuing")
    raw = review.get("selections", {})
    if not isinstance(raw, dict) or any(not k.isascii() or not k.isdigit() or len(k)>3
                                        or str(int(k)) != k for k in raw):
        raise ValueError("Selections require canonical control indices")
    policy = review.get("attachment")
    if not isinstance(policy, dict) or set(policy) != {"allowed_formats","expected_sha256","max_bytes"}:
        raise ValueError("Review employer attachment limits and resume digest")
    answers = read_json(private/"candidate_answers.json")
    if not isinstance(answers.get("resume"), str):
        raise ValueError("Missing resume")
    resume = (ROOT / answers["resume"]).resolve(strict=True)
    return dict(profile=load_profile(private/"profile.json"), answers=answers, resume=resume,
                fields=fields, selections={int(k):v for k,v in raw.items()}, reviewed_schema=digest,
                manual_indices=review.get("manual_indices", []),
                attachment_policy=dict(policy, private_root=private))


def refresh_fields(url):
    from playwright.sync_api import sync_playwright, Error
    from portals.browser import inspect_isolated
    import sys
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge" if sys.platform == "win32" else None, headless=True)
            try:
                return inspection_fields(inspect_isolated(browser, url), url)
            finally:
                browser.close()
    except Error as exc:
        raise ValueError("Browser refresh failed. Reinspect before handoff.") from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["preview","prepare","attest","interrupt","pending","company"])
    p.add_argument("key", nargs="?")
    p.add_argument("--agent", required=True, choices=CONFIG["agents"])
    p.add_argument("--pilot", action="store_true", help="One approved handoff with independent review")
    p.add_argument("--fields", type=Path)
    p.add_argument("--review", type=Path)
    p.add_argument("--career-url")
    p.add_argument("--reviewed-host")
    args = p.parse_args()
    if args.pilot and args.action != "prepare":
        p.error("--pilot requires prepare")
    private = ROOT/"private"
    if not (private/"jobs.sqlite").is_file():
        p.error("Run the reservation workflow first")
    service = Assisted(private/"jobs.sqlite")
    key, agent = args.key, args.agent
    if args.action != "pending" and not key:
        p.error("Reservation key required")
    try:
        if args.action == "pending":
            print(json.dumps(service.pending(agent), indent=2))
            return
        if args.action == "interrupt":
            print(json.dumps(service.mark_interrupted(key,agent)))
            return
        if args.action == "attest":
            if input("Have you personally submitted this application? Type YES: ") == "YES":
                print(json.dumps(service.attest(key,agent,getpass.getpass("Receipt evidence: "))))
            return
        with closing(service.ledger.connect()) as db:
            row = db.execute("SELECT url FROM application_queue WHERE job_key=? AND agent=?",
                             (key, agent)).fetchone()
        if not row:
            p.error("Owned reservation required")
        url = row[0]
        if args.action == "company":
            policy = permission(url, career_url=args.career_url, reviewed_host=args.reviewed_host)
            if policy["portal"] != "company" or not policy.get("inspection_allowed"):
                p.error("Reviewed employer URL and host required")
            print(json.dumps({"application_url":url,"mode":"manual_required","submitted":False}))
            if input("Type HANDOFF to record a manual company handoff: ") == "HANDOFF":
                print(json.dumps(service.begin_company(key, agent, career_url=args.career_url,
                      reviewed_host=args.reviewed_host, profile=load_profile(private/"profile.json"), reviewed=True)))
            return
        if not args.fields or not args.review:
            p.error("Provide --fields and --review. See docs/APPLICATIONS.md")
        inputs = load_inputs(args, private, url)
        result = service.prepare(key, agent, **inputs, issue_token=False)
        if result["url"] != url:
            raise ValueError("Vacancy URL changed. Inspect the current posting again.")
        summary = {k:result[k] for k in ("company","title","application_url","state","schema_digest",
                                          "missing_required","manual_steps","submitted","remote_filled")}
        summary["mapped_indices"] = [action["index"] for action in result["plan"]["actions"]]
        summary["questions"] = grouped_questions(inputs["fields"])
        print(json.dumps(summary, indent=2))
        if args.action == "prepare" and result["state"] in ("ready_for_review","manual_steps_required"):
            reviewer = None
            if args.pilot:
                reviewer = (private/"reviewer.pub").read_text(encoding="ascii").strip()
                print(json.dumps({"reviewer_key": reviewer, "resume_digest": result["resume_digest"],
                                  "review_digest": result["review_digest"], "job_key": key, "agent": agent}))
            phrase = "APPROVE ONE PILOT" if args.pilot else "HANDOFF"
            if input(f"Review permission, answers, consent and resume. Type {phrase} to continue: ") == phrase:
                if refresh_fields(url) != inputs["fields"]:
                    raise ValueError("Hosted form changed. Inspect and review again.")
                fresh = load_inputs(args, private, url)
                if fresh != inputs:
                    raise ValueError("Application inputs changed during review")
                checked = service.prepare(key, agent, **fresh, issue_token=True)
                print(json.dumps(service.begin(key, agent, checked["preparation_token"], reviewed=True,
                                               review_digest=result["review_digest"], pilot_reviewer=reviewer)))
                print("Complete the application yourself on the official site. Do not retry an uncertain attempt.")
    except (ValueError, OSError, TypeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()

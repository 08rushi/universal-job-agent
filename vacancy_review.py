"""Local evidence and human decisions. No provider, reservation or submission calls."""
import argparse
import json
import re
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from job_analysis import analyze, public_text
from profile import load_profile, normalize_skill
from screening import identity, screen


def evidence_text(job):
    return "\n".join([job["title"], job.get("location") or "", job.get("employment_type") or "",
                      public_text(job.get("description", ""))])


def normalized_dashes(text):
    return re.sub(r"[\u2010-\u2015\u2212]", "-", text)


def supported(field, value, quote):
    quote = normalized_dashes(quote)
    if field == "required_skills":
        return (isinstance(value, list) and 0 < len(value) <= 100
                and all(isinstance(skill, str) and skill.strip()
                        and re.search(r"(?<!\w)" + re.escape(skill.strip()) + r"(?!\w)", quote, re.I)
                        for skill in value))
    if field == "annual_salary_min_inr":
        if type(value) is not int or value <= 0 or re.search(r"\b(?:up to|upto|maximum|monthly|per month|USD|EUR)\b", quote, re.I):
            return False
        amounts = analyze(quote)["salary_mentions_inr"]
        if re.search(r"\b(?:annual|annually|yearly|per annum|per year)\b|/year", quote, re.I):
            amounts += [int(n.replace(",", "")) for n in
                        re.findall(r"(?:INR|₹)\s*([0-9][0-9,]*)(?![\d.])", quote, re.I)]
        salary_range = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:-|\u2013|to)\s*\d+(?:\.\d+)?\s*LPA\b", quote, re.I)
        if salary_range:
            amounts.append(float(salary_range[1]) * 100000)
        elif re.search(r"\d\s*(?:-|\u2013|to)\s*(?:INR|\u20b9)?\s*\d", quote, re.I):
            return False
        return bool(amounts) and min(amounts) == value
    if field == "minimum_experience":
        years = re.findall(r"\b(\d{1,2})\s*(?:\+|[-–]\s*\d+)?\s*years?\b", quote, re.I)
        return type(value) is int and 0 <= value <= 80 and bool(years) and min(map(int, years)) == value
    if field == "employment_type":
        return value in ("full-time", "part-time") and re.search(value.replace("-", "[- ]"), quote, re.I)
    if field == "employer_reference":
        return isinstance(value, str) and 2 <= len(value.strip()) <= 100 and value in quote
    if field == "location":
        return isinstance(value, str) and bool(value.strip()) and value in quote
    if field in {"fully_remote", "india_eligible", "location_eligible"}:
        if type(value) is not bool:
            return False
        if value and re.search(r"\b(?:no|not|excluding|except|outside|without|unavailable|cannot)\b", quote, re.I):
            return False
        if field == "fully_remote":
            return re.search(r"\bremote\b", quote, re.I)
        if field == "india_eligible" and value:
            return (re.search(r"\b(?:India|worldwide|anywhere in the world)\b", quote, re.I)
                    and not re.search(r"\b(?:excluding|except|outside|not in|not eligible|not available)\b", quote, re.I))
        if field == "location_eligible" and value:
            return re.search(r"\b(?:relocation|visa sponsorship|work authorization|worldwide|international applicants)\b", quote, re.I)
        return True
    return False


def validate(job, decision):
    if not isinstance(decision, dict) or set(decision) != {"snapshot","reviewer","approved","facts","evidence"}:
        raise ValueError("Unexpected review fields")
    reviewer = decision["reviewer"]
    if decision["approved"] is not True or not isinstance(reviewer, str) or not 1 <= len(reviewer.strip()) <= 80:
        raise ValueError("Explicit named review required")
    facts, evidence = decision["facts"], decision["evidence"]
    if not isinstance(facts, dict) or not facts or not isinstance(evidence, dict) or facts.keys() != evidence.keys():
        raise ValueError("One quote required for each fact")
    text = evidence_text(job)
    spans = {}
    for field, value in facts.items():
        quote = evidence[field]
        if (not isinstance(quote, str) or not quote.strip() or len(quote) > 2000
                or quote not in text or not supported(field, value, quote)):
            raise ValueError("Unsupported evidence for " + field)
        if job.get(field) not in (None, "", []) and job[field] != value:
            raise ValueError("Cannot overwrite a structured source fact")
        start = text.index(quote)
        end = start + len(quote)
        before = normalized_dashes(text[max(0, start-100):start])
        after = normalized_dashes(text[end:end+50])
        if (quote != quote.strip()
                or (quote[0].isalnum() and before[-1:].isalnum())
                or (quote[-1].isalnum() and after[:1].isalnum())
                or (quote[0].isdigit() and re.search(r"\d[.,]$", before))):
            raise ValueError("Quote cuts through a word or number")
        prefix = re.split(r"[.!?;\n]", text[:start])[-1]
        suffix = re.split(r"[.!?;\n]", text[end:])[0]
        clause = prefix + quote + suffix
        if value and re.search(
                r"\b(?:no|not|without|excluding|except|cannot|outside|unavailable|prohibited|"
                r"forbidden|ineligible|unsupported|disallowed|isn't|aren't|won't|can't)\b",
                clause, re.I):
            raise ValueError("Quote contains or omits a possible restriction")
        if field == "annual_salary_min_inr":
            if (re.search(r"(?:up\s*to|maximum|max\.?|cap(?:ped)? at|[\d,]\s*(?:[-\u2013]|to))\s*:?\s*(?:INR|\u20b9)?\s*$", before, re.I)
                    or re.match(r"\s*(?:per month|/month|monthly|maximum|or less)\b", after, re.I)):
                raise ValueError("Salary ceiling or period is not a verified annual minimum")
        spans[field] = {"start": start, "end": end}
    return {**decision, "spans": spans}


def apply_review(job, snapshot, decision):
    result = dict(job, snapshot=snapshot)
    if decision:
        result.update(decision["facts"])
        result["required_skills"] = sorted({normalize_skill(s) for s in result["required_skills"]})
        result["verified_facts"] = sorted(decision["facts"])
    return result


class Reviews:
    def __init__(self, path):
        from application_queue import ApplicationQueue
        self.ledger = ApplicationQueue(path).ledger
        with closing(self.ledger.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS vacancy_snapshots(
                    id TEXT PRIMARY KEY, source TEXT NOT NULL, job_key TEXT NOT NULL,
                    payload TEXT NOT NULL, current INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE UNIQUE INDEX IF NOT EXISTS current_vacancy
                    ON vacancy_snapshots(source,job_key) WHERE current=1;
                CREATE TABLE IF NOT EXISTS vacancy_decisions(
                    id INTEGER PRIMARY KEY, snapshot TEXT REFERENCES vacancy_snapshots(id),
                    decision TEXT NOT NULL, decided_at TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE INDEX IF NOT EXISTS decisions_by_snapshot ON vacancy_decisions(snapshot,id);
            """)

    @staticmethod
    def latest(db, snapshot):
        row = db.execute("SELECT decision FROM vacancy_decisions WHERE snapshot=? ORDER BY id DESC LIMIT 1",
                         (snapshot,)).fetchone()
        return json.loads(row[0]) if row else None

    def observe(self, job):
        key = identity(job)
        raw = json.dumps(job, sort_keys=True, allow_nan=False)
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id,payload FROM vacancy_snapshots WHERE source=? AND job_key=? AND current=1",
                             (job["source"], key)).fetchone()
            if row and row[1] == raw:
                return apply_review(job, row[0], self.latest(db, row[0]))
            if row:
                db.execute("UPDATE vacancy_snapshots SET current=0 WHERE id=?", (row[0],))
            db.execute("DELETE FROM application_queue WHERE state='queued' AND (job_key=? OR url=?)",
                       (key, job["url"]))
            snapshot = uuid4().hex
            db.execute("INSERT INTO vacancy_snapshots(id,source,job_key,payload,current) VALUES(?,?,?,?,1)",
                       (snapshot, job["source"], key, raw))
            return apply_review(job, snapshot, None)

    def show(self, snapshot):
        with closing(self.ledger.connect()) as db:
            row = db.execute("SELECT payload,current FROM vacancy_snapshots WHERE id=?", (snapshot,)).fetchone()
            if not row:
                raise ValueError("Unknown snapshot")
            job = json.loads(row[0])
            return {"snapshot": snapshot, "current": bool(row[1]), "job": job,
                    "text": evidence_text(job), "hints": analyze(job.get("description")),
                    "decision": self.latest(db, snapshot)}

    def approve(self, decision, profile):
        if not isinstance(decision, dict) or not isinstance(decision.get("snapshot"), str):
            raise ValueError("Snapshot required")
        snapshot = decision["snapshot"]
        with closing(self.ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT job_key,payload FROM vacancy_snapshots WHERE id=? AND current=1",
                             (snapshot,)).fetchone()
            if not row:
                raise ValueError("Unknown or outdated snapshot")
            job = json.loads(row[1])
            checked = validate(job, decision)
            if db.execute("SELECT 1 FROM application_queue WHERE job_key=? AND state!='queued'", (row[0],)).fetchone():
                raise ValueError("Reservation already exists")
            db.execute("DELETE FROM application_queue WHERE job_key=? AND state='queued'", (row[0],))
            db.execute("INSERT INTO vacancy_decisions(snapshot,decision) VALUES(?,?)",
                       (snapshot, json.dumps(checked)))
            return screen(profile, apply_review(job, snapshot, checked))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="private/jobs.sqlite")
    parser.add_argument("--profile", default="private/profile.json")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--show", metavar="SNAPSHOT")
    action.add_argument("--approve", type=Path, metavar="DECISION_JSON")
    args = parser.parse_args()
    if not Path(args.db).is_file():
        parser.error("Run agent_cli.py first")
    reviews = Reviews(args.db)
    try:
        if args.show:
            result = reviews.show(args.show)
        else:
            with args.approve.open(encoding="utf-8-sig") as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                raise ValueError("Oversized decision")
            result = reviews.approve(json.loads(raw), load_profile(args.profile))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

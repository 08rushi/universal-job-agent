import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_cli import run
from application_queue import ApplicationQueue
from discovery.pipeline import discover
from discovery.sources import LeverSource
from screening import screen
from test_discovery import Source
from test_intelligent_screening import JOB, PROFILE
from test_lever_discovery import posting


class PhaseTwoTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "jobs.sqlite"
        self.source = LeverSource("example", "Example")
        self.item = posting()
        self.item["descriptionPlain"] = "Required: React. Minimum 3 years experience. INR 12 LPA."
        transport = patch("discovery.sources.iter_postings", return_value=[self.item])
        transport.start()
        self.addCleanup(transport.stop)

    def test_location_gate_and_experience(self):
        for location, extra, state in [
            ("Remote - US only", {"fully_remote": True}, "rejected"),
            ("Remote - US only", {"india_eligible": True}, "rejected"),
            ("Remote", {"fully_remote": True}, "review"),
            ("Remote - India", {"fully_remote": True, "india_eligible": True}, "eligible"),
            ("London", {}, "review"),
            ("London", {"location_eligible": True}, "eligible"),
            ("London", {"location_eligible": False}, "rejected"),
        ]:
            with self.subTest(location=location):
                self.assertEqual(screen(PROFILE, dict(JOB, location=location, **extra))["state"], state)
        self.assertTrue(screen(dict(PROFILE, experience_years=2), dict(JOB, minimum_experience=1))["eligible"])
        self.assertFalse(screen(PROFILE, dict(JOB, minimum_experience=4))["eligible"])

    def test_priority_and_unknown_salary(self):
        jobs = [dict(JOB, url="https://example.com/1", location="London", location_eligible=True),
                dict(JOB, url="https://example.com/2", location="Remote", fully_remote=True, india_eligible=True),
                dict(JOB, url="https://example.com/3", annual_salary_min_inr=None)]
        result = run("gemini", PROFILE, [Source("fixture", jobs)], self.db)
        self.assertEqual([r["url"][-1] for r in result["reserved"]], ["2","1"])
        self.assertEqual(len(result["review"]), 1)

    def test_cross_source_identity(self):
        original = dict(JOB, url="https://example.com/jobs?id=1&utm_source=feed")
        mirror = dict(JOB, url="https://other.example/board", application_url="https://example.com/jobs?id=1")
        other = dict(JOB, url="https://example.com/jobs?id=2")
        self.assertEqual(discover([Source("abc",[original, mirror, other])], PROFILE)["duplicates"], 1)
        self.assertEqual(len(run("gemini", PROFILE, [Source("a",[original])], self.db)["reserved"]), 1)
        self.assertEqual(run("chatgpt", PROFILE, [Source("b",[mirror])], self.db)["reserved"], [])

    def decision(self):
        first = run("gemini", PROFILE, [self.source], self.db)
        self.assertEqual(first["reserved"], [])
        row, = first["review"]
        self.assertEqual(row["hints"]["suggested_skills"], ["react"])
        return {"snapshot": row["snapshot"], "reviewer": "fixture", "approved": True,
                "facts": {"required_skills": ["React"], "annual_salary_min_inr": 1200000,
                          "minimum_experience": 3},
                "evidence": {"required_skills": "Required: React", "annual_salary_min_inr": "INR 12 LPA",
                             "minimum_experience": "3 years experience"}}

    def test_review_to_reservation_after_restart(self):
        from vacancy_review import Reviews
        decision = self.decision()
        self.assertTrue(Reviews(self.db).approve(decision, PROFILE)["eligible"])
        with ThreadPoolExecutor(2) as pool:
            runs = list(pool.map(lambda a: run(a, PROFILE, [self.source], self.db), ["chatgpt","gemini"]))
        self.assertEqual(sum(len(r["reserved"]) for r in runs), 1)
        self.assertTrue(all(r["submitted"] == 0 for r in runs))
        self.assertEqual(Reviews(self.db).show(decision["snapshot"])["decision"]["reviewer"], "fixture")

    def test_invalid_evidence_fails_closed(self):
        from vacancy_review import Reviews
        d = self.decision()
        for update in ({"approved":False}, {"reviewer":""}, {"evidence":{}},
                       {"facts":dict(d["facts"], annual_salary_min_inr=9000000)},
                       {"facts":dict(d["facts"], required_skills=["SQL"])},
                       {"facts":dict(d["facts"], minimum_experience=1)},
                       {"facts":dict(d["facts"], url="https://other.invalid")},
                       {"evidence":dict(d["evidence"], required_skills="React expert")}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                Reviews(self.db).approve({**d, **update}, PROFILE)
        self.assertEqual(run("gemini", PROFILE, [self.source], self.db)["reserved"], [])

    def test_changed_listing_invalidates_pending_queue(self):
        from vacancy_review import Reviews
        d = self.decision()
        Reviews(self.db).approve(d, PROFILE)
        self.assertEqual(run("gemini", PROFILE, [self.source], self.db, 0)["enqueued"], 1)
        self.item["descriptionPlain"] = "React. Salary undisclosed."
        result = run("gemini", PROFILE, [self.source], self.db)
        self.assertEqual(result["reserved"], [])
        self.assertNotEqual(result["review"][0]["snapshot"], d["snapshot"])
        self.assertIsNone(ApplicationQueue(self.db).allocate("chatgpt", PROFILE))
        with self.assertRaises(ValueError):
            Reviews(self.db).approve(d, PROFILE)


    def test_lever_qualification_sections_and_salary(self):
        self.item.update(descriptionPlain="Introduction", workplaceType="remote",
                         lists=[{"text":"Required","content":"<li>SQL and React</li>"}],
                         additionalPlain="India", salaryRange={"currency":"INR","interval":"per-year","min":1150000})
        review, = run("gemini", PROFILE, [self.source], self.db)["review"]
        self.assertIn("sql", review["hints"]["suggested_skills"])
        self.assertIn("India eligibility unverified", review["reasons"])
        self.assertNotIn("salary unknown or invalid", review["reasons"])
        self.item["salaryRange"]["currency"] = "USD"
        review, = run("gemini", PROFILE, [self.source], self.db)["review"]
        self.assertIn("salary unknown or invalid", review["reasons"])

    def test_greenhouse_review_and_report(self):
        from vacancy_review import Reviews
        from discovery.sources import GreenhouseSource
        from reporting import build_report, IST
        from datetime import datetime
        source = GreenhouseSource("example", "Example")
        job = dict(id=99, absolute_url="https://boards.greenhouse.io/example/jobs/99", title="Engineer",
                   location={"name":"Remote - India"},
                   content="&lt;p&gt;Full-time. Fully remote India. React. 2 years experience. INR 15 LPA.&lt;/p&gt;")
        with patch("discovery.sources._read_json", return_value={"jobs":[job]}):
            pending, = run("chatgpt", PROFILE, [source], self.db)["review"]
            facts = {"required_skills":["React"], "annual_salary_min_inr":1500000, "minimum_experience":2,
                     "employment_type":"full-time", "fully_remote":True, "india_eligible":True}
            quotes = dict(zip(facts, ["React","INR 15 LPA","2 years experience","Full-time",
                                     "Fully remote India","Fully remote India"]))
            decision = dict(snapshot=pending["snapshot"], reviewer="fixture", approved=True,
                            facts=facts, evidence=quotes)
            self.assertTrue(Reviews(self.db).approve(decision, PROFILE)["eligible"])
            self.assertEqual(len(run("chatgpt", PROFILE, [source], self.db)["reserved"]), 1)
            report = build_report(self.db, datetime.now(IST).date().isoformat())
            self.assertEqual(report["agents"]["chatgpt"]["reviewed_observations"], 1)
            self.assertEqual(report["totals"], dict(reserved=1, submitted=0, submission_shortfall=45))

    def test_incomplete_approval_and_rejection(self):
        from vacancy_review import Reviews
        decision = self.decision()
        for key in ("facts", "evidence"):
            del decision[key]["annual_salary_min_inr"]
        self.assertEqual(Reviews(self.db).approve(decision, PROFILE)["state"], "review")
        self.assertEqual(run("gemini", PROFILE, [self.source], self.db)["reserved"], [])
        self.assertEqual(run("gemini", dict(PROFILE, experience_years=1), [self.source], self.db)["rejected"], 1)

    def test_feed_failure_does_not_allocate_old_queue(self):
        self.assertEqual(run("gemini", PROFILE, [Source("feed",[JOB])], self.db, 0)["enqueued"], 1)
        result = run("gemini", PROFILE, [Source("feed",None)], self.db)
        self.assertTrue(result["errors"])
        self.assertFalse(result["reserved"])

    def test_common_employer_reference(self):
        left = dict(JOB, employer_reference="AC-203", employer_id="greenhouse:a", requisition_id="123")
        right = dict(JOB, url="https://lever.example/b", employer_reference="ac-203",
                     employer_id="lever:a", requisition_id="456")
        self.assertEqual(discover([Source("a",[left,right])], PROFILE)["duplicates"], 1)
        run("gemini", PROFILE, [Source("a",[left])], self.db)
        self.assertFalse(run("chatgpt", PROFILE, [Source("b",[right])], self.db)["reserved"])

    def test_cli_review_roundtrip(self):
        import subprocess
        import sys
        folder = self.db.parent
        profile, jobs, decision = (folder / name for name in ("profile.json","jobs.json","review.json"))
        profile.write_text(json.dumps(PROFILE))
        jobs.write_text(json.dumps([dict(JOB, annual_salary_min_inr=None, description="INR 14 LPA")]))
        def command(script, *args):
            output = subprocess.check_output([sys.executable, script, "--db", str(self.db),
                                             "--profile", str(profile), *args], text=True)
            return json.loads(output)
        def scan(agent):
            return command("agent_cli.py", "--agent", agent, "--json", str(jobs))

        pending, = scan("chatgpt")["review"]
        snapshot = pending["snapshot"]
        inspected = command("vacancy_review.py", "--show", snapshot)
        self.assertIn("INR 14 LPA", inspected["text"])
        decision.write_text(json.dumps(dict(snapshot=snapshot, reviewer="test", approved=True,
                                            facts={"annual_salary_min_inr":1400000},
                                            evidence={"annual_salary_min_inr":"INR 14 LPA"})))
        self.assertTrue(command("vacancy_review.py", "--approve", str(decision))["eligible"])
        self.assertEqual(len(scan("gemini")["reserved"]), 1)
        self.assertEqual(scan("chatgpt")["reserved"], [])

    def test_salary_context(self):
        from vacancy_review import Reviews
        for text in ["Up to 14 LPA", "8-14 LPA", "Maximum 14 LPA", "14 LPA per month"]:
            with self.subTest(text=text):
                job = dict(JOB, annual_salary_min_inr=None, description=text)
                row, = run("gemini", PROFILE, [Source("fixture",[job])], self.db)["review"]
                with self.assertRaises(ValueError):
                    Reviews(self.db).approve(dict(snapshot=row["snapshot"], reviewer="fixture", approved=True,
                                                 facts={"annual_salary_min_inr":1400000},
                                                 evidence={"annual_salary_min_inr":"14 LPA"}), PROFILE)

    def test_stale_queued_approval_and_changed_facts(self):
        from vacancy_review import Reviews
        d = self.decision()
        store = Reviews(self.db)
        store.approve(d, PROFILE)
        queued = discover([self.source], PROFILE, reviews=store)["jobs"][0]["job"]
        del d["facts"]["annual_salary_min_inr"]
        del d["evidence"]["annual_salary_min_inr"]
        store.approve(d, PROFILE)
        self.assertFalse(ApplicationQueue(self.db).enqueue(queued, PROFILE))

    def test_malformed_flags_and_incompatible_locations(self):
        source = Source("input", [dict(JOB, india_eligible="true"), dict(JOB, fully_remote=1)])
        self.assertEqual(len(discover([source], PROFILE)["errors"]), 2)
        job = dict(JOB, fully_remote=True, india_eligible=True, location="Remote, India",
                   description="Remote - US only. Candidates must reside in the US.")
        self.assertFalse(screen(PROFILE, job)["eligible"])

    def test_explained_match_and_negative_location_evidence(self):
        from vacancy_review import Reviews
        result = screen(PROFILE, dict(JOB, required_skills=["JS","React.js","SQL"]))
        self.assertEqual(result["matched_skills"], ["javascript","react"])
        self.assertEqual(result["missing_skills"], ["sql"])
        for quote, key in [("No visa sponsorship", "location_eligible"),
                           ("Not remote", "fully_remote"),
                           ("Not open to India", "india_eligible")]:
            job = dict(JOB, location="London", description=quote)
            pending, = run("gemini", PROFILE, [Source("example",[job])], self.db)["review"]
            with self.assertRaises(ValueError):
                Reviews(self.db).approve(dict(snapshot=pending["snapshot"], reviewer="fixture", approved=True,
                                             facts={key:True}, evidence={key:quote}), PROFILE)

    def test_salary_range_floor(self):
        from vacancy_review import Reviews
        job = dict(JOB, annual_salary_min_inr=None, description="8-14 LPA")
        row, = run("gemini", PROFILE, [Source("feed",[job])], self.db)["review"]
        decision = dict(snapshot=row["snapshot"], reviewer="fixture", approved=True,
                        facts={"annual_salary_min_inr":800000}, evidence={"annual_salary_min_inr":"8-14 LPA"})
        self.assertEqual(Reviews(self.db).approve(decision, PROFILE)["state"], "rejected")

    def test_evidence_cannot_omit_digits_or_negation(self):
        from vacancy_review import Reviews
        cases = [
            ("Minimum 12 years experience","2 years experience","minimum_experience",2),
            ("9.14 LPA","14 LPA","annual_salary_min_inr",1400000),
            ("8 \u2014 14 LPA","8 \u2014 14 LPA","annual_salary_min_inr",1400000),
            ("8 \u2014 14 LPA","14 LPA","annual_salary_min_inr",1400000),
            ("No visa sponsorship","visa sponsorship","location_eligible",True),
            ("Not open to India","India","india_eligible",True),
            ("Visa sponsorship is not available","Visa sponsorship","location_eligible",True),
            ("Visa sponsorship unavailable","Visa sponsorship","location_eligible",True),
            ("Remote work is prohibited","Remote work","fully_remote",True),
        ]
        for text, quote, field, value in cases:
            with self.subTest(text=text, quote=quote):
                job = dict(JOB, description=text, location="London", minimum_experience=None,
                           annual_salary_min_inr=None)
                row, = run("gemini", PROFILE, [Source("fixture",[job])], self.db)["review"]
                with self.assertRaises(ValueError):
                    Reviews(self.db).approve(dict(snapshot=row["snapshot"], reviewer="fixture",
                        approved=True, facts={field:value}, evidence={field:quote}), PROFILE)

    def test_transitive_aliases_survive_restart(self):
        a = dict(JOB, url="https://example.com/a", employer_reference="XY-1")
        b = dict(JOB, url="https://example.com/b", application_url="https://apply.example/one")
        c = dict(a, url="https://example.com/c", application_url=b["application_url"])
        result = run("gemini", PROFILE, [Source("feed",[a,b,c])], self.db)
        self.assertEqual(result["duplicates"], 2)
        self.assertEqual(len(result["reserved"]), 1)
        self.assertFalse(run("chatgpt", PROFILE, [Source("other",[b])], self.db)["reserved"])
        self.assertFalse(run("chatgpt", PROFILE, [Source("other",[dict(JOB,url=c["url"])])], self.db)["reserved"])

import unittest
from hashlib import sha256
from portals.browser_validation import fingerprint
from tempfile import TemporaryDirectory
from pathlib import Path
from application_queue import ApplicationQueue
from assisted_application import Assisted
from portals.permissions import permission
from reporting import build_report,IST
from datetime import datetime

class AssistedTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"jobs.sqlite"
        self.profile={"skills":["react"],"experience_years":3}
        self.job={"company":"Fixture","title":"Developer","url":"https://job-boards.greenhouse.io/fixture/jobs/123","required_skills":["react"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune","minimum_experience":3}
        q=ApplicationQueue(self.db)
        self.assertTrue(q.enqueue(self.job,self.profile))
        self.key=q.allocate("gemini",self.profile)["job_key"]
        self.a=Assisted(self.db)
        self.fields=[dict(index=0,name="email",type="email",visible=True,disabled=False,required=True,label="Email",group="",options=[],choice=None)]
        self.answers={"email":"fixture@example.invalid"}
        self.resume=self.db.parent/"valid.pdf"
        self.resume.write_bytes(b"%PDF-fixture")
        self.policy = dict(private_root=self.db.parent, allowed_formats=[".pdf"], max_bytes=5000,
                           expected_sha256=sha256(self.resume.read_bytes()).hexdigest())
    def test_inspection_envelope_matches_reserved_job(self):
        from assisted_cli import inspection_fields
        url = self.job["url"]
        envelope = dict(url=url, http_status=200, fields=self.fields, submitted=False)
        self.assertEqual(inspection_fields(envelope, url), self.fields)
        self.assertEqual(inspection_fields(self.fields, url), self.fields)
        for change in (dict(url=url+"1"), dict(http_status=404), dict(submitted=True),
                       dict(fields=[{"name":"email"}]), dict(fields=[])):
            with self.assertRaises(ValueError):
                inspection_fields({**envelope, **change}, url)

    def test_permissions(self):
        self.assertEqual(permission(self.job["url"])["mode"],"assisted")
        self.assertFalse(permission(self.job["url"])["automatic"])
        self.assertEqual(permission("https://linkedin.com/jobs/view/123")["mode"],"manual_required")
        self.assertEqual(permission("https://fake.job-boards.greenhouse.io/fixture/jobs/123")["mode"],"manual_required")
    def test_handoff_and_attestation(self):
        with self.assertRaises(ValueError):
            self.a.begin(self.key,"chatgpt")
        prepared=self.a.prepare(self.key,"gemini",self.profile,self.answers,self.resume,self.fields,
                                attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields))
        token=prepared["preparation_token"]
        self.a.begin(self.key,"gemini",token,reviewed=True,review_digest=prepared["review_digest"])
        with self.assertRaises(ValueError):
            self.a.begin(self.key,"gemini")
        result=self.a.attest(self.key,"gemini","synthetic receipt")
        self.assertFalse(result["employer_verified"])
        self.assertIsNone(result["submitted"])
        report=build_report(self.db,datetime.now(IST).date().isoformat())
        self.assertEqual(report["totals"]["submitted"],0)
        self.assertEqual(report["agents"]["gemini"]["jobs"][0]["current_state"],"candidate_reported")
    def test_resume_validation(self):
        path=self.db.parent/"resume.pdf"
        path.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            self.a.prepare(self.key,"gemini",self.profile,self.answers,path,self.fields)
        path.write_bytes(b"%PDF-fixture")
        result=self.a.prepare(self.key,"gemini",self.profile,self.answers,path,self.fields)
        self.assertFalse(result["submitted"])

    def test_interrupted_recovery(self):
        prepared=self.a.prepare(self.key,"gemini",self.profile,self.answers,self.resume,self.fields,
                                attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields))
        token=prepared["preparation_token"]
        self.a.begin(self.key,"gemini",token,reviewed=True,review_digest=prepared["review_digest"])
        result=self.a.mark_interrupted(self.key,"gemini","network_error")
        self.assertIsNone(result["submitted"])
        self.assertFalse(result["retry_allowed"])
        self.assertEqual(self.a.pending("gemini")[0]["state"],"outcome_unknown")
        with self.assertRaises(ValueError):
            self.a.begin(self.key,"gemini",token,reviewed=True,review_digest=prepared["review_digest"])
        self.a.attest(self.key,"gemini","synthetic receipt")
        self.assertEqual(self.a.pending("gemini"),[])
        report=build_report(self.db,datetime.now(IST).date().isoformat())
        self.assertEqual(report["totals"]["submitted"],0)
        self.assertEqual(report["agents"]["gemini"]["candidate_reported"],1)

    def test_preview_bound_to_original_vacancy(self):
        import json
        from contextlib import closing
        args = (self.key, "gemini", self.profile, self.answers, self.resume, self.fields)
        options = dict(attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields))
        preview = self.a.prepare(*args, **options, issue_token=False)
        with closing(self.a.ledger.connect()) as db, db:
            db.execute("UPDATE application_queue SET payload=? WHERE job_key=?",
                       (json.dumps(dict(self.job, company="Changed")), self.key))
        fresh = self.a.prepare(*args, **options)
        with self.assertRaises(ValueError):
            self.a.begin(self.key, "gemini", fresh["preparation_token"], reviewed=True,
                         review_digest=preview["review_digest"])
        self.assertEqual(self.a.pending("gemini"), [])

    def test_changed_resume_and_answers(self):
        prepared=self.a.prepare(self.key,"gemini",self.profile,self.answers,self.resume,self.fields,
                                attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields))
        actions=prepared["plan"]["actions"]
        self.resume.write_bytes(b"%PDF-changed")
        changed=self.a.review_digest(self.fields,actions,self.resume)
        with self.assertRaises(ValueError):
            self.a.begin(self.key,"gemini",prepared["preparation_token"],reviewed=True,review_digest=changed)
        self.resume.write_bytes(b"%PDF-fixture")
        self.policy = dict(private_root=self.db.parent, allowed_formats=[".pdf"], max_bytes=5000,
                           expected_sha256=sha256(self.resume.read_bytes()).hexdigest())
        altered=[dict(actions[0],value="other@example.invalid")]
        with self.assertRaises(ValueError):
            self.a.begin(self.key,"gemini",prepared["preparation_token"],reviewed=True,review_digest=self.a.review_digest(self.fields,altered,self.resume))

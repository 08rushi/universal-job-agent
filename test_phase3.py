"""Synthetic application preparation through a single candidate-operated handoff."""
import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_cli import run
from assisted_application import Assisted
from assisted_cli import inspection_fields
from portals.adapters import route
from portals.browser_validation import fingerprint
from portals.permissions import permission
from test_discovery import Source
from test_intelligent_screening import JOB, PROFILE

URL = "https://job-boards.greenhouse.io/example/jobs/123"


def field(index, name, kind="text", **extra):
    return dict(dict(index=index, name=name, id=name, type=kind, label=name, group="",
                     visible=True, required=True, disabled=False, options=[], choice=None), **extra)


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"jobs.sqlite"
        self.job = dict(JOB, url=URL)
        result = run("gemini", PROFILE, [Source("example",[self.job])], self.path)
        self.key = result["reserved"][0]["job_key"]
        self.service = Assisted(self.path)
        self.resume = self.root/"cv.pdf"
        self.resume.write_bytes(b"%PDF-synthetic")
        self.policy = dict(private_root=self.root, expected_sha256=sha256(self.resume.read_bytes()).hexdigest(),
                           allowed_formats=[".pdf"], max_bytes=5000)
        self.fields = [field(0,"email","email"), field(1,"resume","file"),
                       field(2,"auth","radio",choice="yes"), field(3,"auth","radio",choice="no",required=False),
                       field(4,"consent","checkbox"), field(5,"note",required=False)]
        self.answers = {"email":"candidate@example.invalid"}

    def prepare(self, selections=None, **kwargs):
        return self.service.prepare(self.key, "gemini", PROFILE, self.answers, self.resume, self.fields,
            attachment_policy=self.policy, reviewed_schema=kwargs.get("digest",fingerprint(self.fields)),
            selections=selections or {})

    def begin(self, result):
        return self.service.begin(self.key,"gemini",result["preparation_token"],
                                  reviewed=True,review_digest=result["review_digest"])

    def test_no_inferred_policy_or_schema_can_authorize(self):
        args = (self.key, "gemini", PROFILE, self.answers, self.resume, self.fields[:2])
        preview = self.service.prepare(*args)
        self.assertNotIn("preparation_token", preview)
        self.assertNotIn("preparation_token", self.service.prepare(*args, attachment_policy=self.policy))
        self.assertNotIn("preparation_token", self.service.prepare(*args, reviewed_schema=fingerprint(self.fields[:2])))

    def test_accept_and_consent_scope(self):
        self.fields[1]["accept"] = ".docx"
        with self.assertRaises(ValueError):
            self.prepare({3:True,4:True})
        self.fields[1]["accept"] = "application/pdf, .docx"
        self.fields[4].update(ariaRequired=True, nativeRequired=False)
        self.fields.append(field(6,"consent","checkbox",label="marketing",required=False))
        result = self.prepare({3:True,4:False,6:True})
        self.assertNotIn("preparation_token", result)
        self.assertEqual(result["missing_required"][0]["index"], 4)

    def test_missing_required_no_token(self):
        for selections in ({}, {2:True}, {3:True,4:False}):
            r = self.prepare(selections)
            self.assertEqual(r["state"],"review_required")
            self.assertNotIn("preparation_token",r)
            self.assertTrue(r["missing_required"])
            self.assertFalse(r["submitted"])

    def test_group_and_consent(self):
        result = self.prepare({3:True,4:True})
        self.assertEqual(result["missing_required"],[])
        self.assertEqual(len(result["plan"]["actions"]),4)
        self.assertEqual(self.begin(result)["state"],"handed_off")
        with self.assertRaises(ValueError):
            self.begin(result)
        self.assertEqual(self.service.pending("gemini")[0]["state"],"handed_off")
        self.assertFalse(self.service.mark_interrupted(self.key,"gemini")["retry_allowed"])
        self.assertFalse(self.service.attest(self.key,"gemini","fixture receipt")["employer_verified"])

    def test_review_invalidates_previous_token(self):
        first = self.prepare({2:True,4:True})
        self.prepare()
        with self.assertRaises(ValueError):
            self.begin(first)

    def test_changed_file_rejects_original_digest(self):
        first = self.prepare({2:True,4:True})
        self.resume.write_bytes(b"%PDF-replaced")
        with self.assertRaises(ValueError):
            self.begin(first)
        with self.assertRaises(ValueError):
            self.prepare({2:True,4:True})

    def test_stale_source_blocks_prepared_handoff(self):
        result = self.prepare({2:True,4:True})
        run("gemini",PROFILE,[Source("example",[dict(self.job, annual_salary_min_inr=100)])],self.path)
        with self.assertRaises(ValueError):
            self.begin(result)

    def test_conflicting_or_stale_review(self):
        for choices in ({0:"other"}, {2:True,3:True}, {4:"yes"}, {1:"file"}, {15:True}):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                self.prepare(choices)
        with self.assertRaises(ValueError):
            self.prepare({3:True,4:True}, digest="old")

    def test_manual_groups_never_set_consent(self):
        self.fields += [field(6,"city",role="combobox"), field(7,"",ariaHidden=True),
                        field(8,"sources","checkbox",group="Choose all that apply"),
                        field(9,"sources","checkbox",group="Choose all that apply")]
        def prep(steps):
            return self.service.prepare(self.key, "gemini", PROFILE, self.answers, self.resume, self.fields,
                attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields),
                selections={3:True,4:True}, manual_indices=steps)
        self.assertNotIn("preparation_token",prep([6]))
        r = prep([6,8])
        self.assertEqual(r["state"],"manual_steps_required")
        self.assertEqual([g["indices"] for g in r["manual_steps"]], [[6,7],[8,9]])
        self.assertFalse(any(a["index"]>=6 for a in r["plan"]["actions"]))
        self.assertEqual(self.begin(r)["state"],"handed_off")

    def test_cannot_defer_required_standalone_consent(self):
        with self.assertRaises(ValueError):
            self.service.prepare(self.key,"gemini",PROFILE,self.answers,self.resume,self.fields,
                attachment_policy=self.policy, reviewed_schema=fingerprint(self.fields),
                selections={2:True}, manual_indices=[4])

    def test_manual_selector_and_empty_placeholder(self):
        self.fields += [field(6,"country",role="combobox"),field(7,"status","select-one",
                         options=[dict(value="",disabled=False),dict(value="yes",disabled=False)])]
        for choices in ({6:"India"}, {7:""}):
            with self.assertRaises(ValueError):
                self.prepare(choices)
        self.assertNotIn("preparation_token",self.prepare({2:True,4:True,7:"yes"}))

    def test_challenge_never_accepted(self):
        doc = dict(fields=self.fields, http_status=200, url=URL, submitted=False, challenge=True)
        with self.assertRaises(ValueError):
            inspection_fields(doc, URL)

    def test_invalid_hosted_paths_are_manual(self):
        from portal_check import inspect
        for url in ("https://jobs.lever.co/board", "https://job-boards.greenhouse.io/example",
                    "https://fake.jobs.lever.co/board/123"):
            self.assertEqual(inspect(url)["status"], "manual_application")
            self.assertFalse(inspect(url)["live_submission"])

    def test_manual_routes(self):
        from portal_check import inspect
        for host, name in [("jobs.ashbyhq.com","ashby"),("example.wd5.myworkdayjobs.com","workday"),
                           ("apply.workable.com","workable"),("www.naukri.com","naukri"),
                           ("in.indeed.com","indeed"),("www.linkedin.com","linkedin")]:
            url = "https://" + host + "/jobs/1"
            self.assertEqual(route(url),name)
            self.assertFalse(permission(url)["remote_write"])
            self.assertEqual(inspect(url)["application_url"],url)
            self.assertEqual(inspect(url)["status"],"manual_application")

    def test_live_preview_respects_challenges_and_review(self):
        from portals.browser_handoff import prepare_hosted
        args = (None,self.path,self.key,"gemini",PROFILE,self.answers,self.resume)
        kwargs = dict(url=URL,attachment_policy=self.policy)
        digest = fingerprint(self.fields)
        doc = dict(challenge=True, fields=self.fields, url=URL, schema_digest=digest)
        with patch("portals.browser_handoff.inspect_isolated", return_value=doc):
            self.assertEqual(prepare_hosted(*args, **kwargs)["state"],"manual_required")
            doc["challenge"] = False
            self.assertNotIn("preparation_token",prepare_hosted(*args, **kwargs))
            self.assertNotIn("preparation_token",prepare_hosted(*args, reviewed_schema=digest, **kwargs))
            ready = prepare_hosted(*args, reviewed_schema=digest, selections={3:True,4:True}, **kwargs)
            self.assertIn("preparation_token",ready)
            self.assertFalse(ready["remote_filled"])
            doc["fields"] = self.fields + [field(6,"new")]
            with self.assertRaises(ValueError):
                prepare_hosted(*args, reviewed_schema=digest, selections={3:True,4:True}, **kwargs)

    def test_company_manual_path_rechecks_vacancy(self):
        url = "https://example.com/jobs/7"
        job = dict(self.job,url=url)
        row, = run("chatgpt", PROFILE, [Source("company",[job])],self.path)["reserved"]
        kwargs = dict(career_url="https://example.com/careers", reviewed_host="example.com",profile=PROFILE)
        with self.assertRaises(ValueError):
            self.service.begin_company(row["job_key"],"chatgpt",**kwargs)
        result = self.service.begin_company(row["job_key"],"chatgpt",reviewed=True,**kwargs)
        self.assertEqual(result["mode"],"manual_required")
        self.assertFalse(result["submitted"])

    def test_cli_preview_handoff_and_recovery(self):
        self.cli_workflow(False)

    def test_end_to_end_pilot(self):
        self.cli_workflow(True)

    def cli_workflow(self, pilot):
        from assisted_cli import main
        import io
        private = self.root/"private"
        private.mkdir()
        (private/"profile.json").write_text(json.dumps(PROFILE))
        (private/"candidate_answers.json").write_text(json.dumps(dict(self.answers,resume="private/cv.pdf")))
        (private/"cv.pdf").write_bytes(self.resume.read_bytes())
        (private/"fields.json").write_text(json.dumps(dict(fields=self.fields, url=URL, http_status=200,
            submitted=False, challenge=False, schema_digest=fingerprint(self.fields))))
        review = dict(schema_digest=fingerprint(self.fields), selections={"2":True,"4":True},
                      attachment={k:v for k,v in self.policy.items() if k!="private_root"})
        (private/"review.json").write_text(json.dumps(review))
        row, = run("gemini", PROFILE, [Source("fixture",[self.job])],private/"jobs.sqlite")["reserved"]
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        signer = Ed25519PrivateKey.generate()
        (private/"reviewer.pub").write_text(signer.public_key().public_bytes_raw().hex())
        def invoke(action,*options):
            output = io.StringIO()
            with patch("assisted_cli.refresh_fields",return_value=self.fields),patch("assisted_cli.ROOT",self.root),patch("sys.stdout",output),patch("builtins.input",return_value="APPROVE ONE PILOT" if pilot else "HANDOFF"),patch("sys.argv",
                    ["assisted_cli.py",action,row["job_key"],"--agent","gemini",*options]):
                main()
            self.assertNotIn(self.answers["email"], output.getvalue())
            self.assertNotIn("preparation_token", output.getvalue())
            return output.getvalue()
        args = ["--fields",str(private/"fields.json"),"--review",str(private/"review.json")]
        self.assertIn("ready_for_review",invoke("preview",*args))
        if pilot:
            args.append("--pilot")
        self.assertIn("handed_off",invoke("prepare",*args))
        self.assertIn("outcome_unknown",invoke("interrupt"))
        self.assertIn("outcome_unknown",invoke("pending"))
        if pilot:
            from pilot import challenge, reconcile
            from receipt_review import sign
            from reporting import IST, build_report, write_report
            from datetime import datetime
            db = private/"jobs.sqlite"
            Assisted(db).attest(row["job_key"], "gemini", "fixture-ref")
            fields = challenge(db)
            now = datetime.now(IST)
            with self.assertRaises(ValueError):
                sign(fields, "different-ref", now.isoformat(), signer)
            receipt = sign(fields, "fixture-ref", now.isoformat(), signer)
            reconcile(db, receipt)
            folder = write_report(build_report(db, now.date().isoformat()), self.root/"reports")
            for name in ("gemini", "consolidated"):
                data = json.loads((folder/(name+".json")).read_text(encoding="utf8"))
                self.assertEqual(data.get("totals", data)["submitted"], 1)
                self.assertNotIn("fixture-ref", str(data))
            from recovery import audit
            self.assertTrue(audit(private)["receipt_reports_consistent"])
            (folder/"gemini.json").write_text("{}")
            self.assertFalse(audit(private)["receipt_reports_consistent"])

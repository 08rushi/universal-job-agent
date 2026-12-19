"""Exercise dynamic preparation using synthetic forms with network access blocked."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from browser_fixture import launch_browser
from portals.browser import challenge_visible
from portals.browser_validation import fingerprint
from portals.form_plan import schema
from portals.unified_preparation import prepare_local
from portals.complete_form import prepare_complete_local
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipIf(sync_playwright is None,"Playwright required")
class PhaseThreeBrowserTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.resume = Path(tmp.name)/"fixture.pdf"
        self.resume.write_bytes(b"%PDF-synthetic")
        self.policy = dict(private_root=tmp.name, expected_sha256=sha256(self.resume.read_bytes()).hexdigest(),
                           allowed_formats=[".pdf"],max_bytes=500)
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = launch_browser(pw)
        self.addCleanup(browser.close)
        self.page = browser.new_page()
        self.page.route("**/*",lambda route:route.abort())

    def test_conditional_selection_needs_new_review_then_validates(self):
        page = self.page
        html = """<form>
        <input required name="email" type="email"><input name="resume" type="file" required>
        <input required id="country" role="combobox" aria-controls="opts" onclick="opts.hidden=false">
        <div id="opts" role="listbox" hidden><div role="option"
        onclick="country.value='India';opts.hidden=true;extra.hidden=false">India</div></div>
        <div id="extra" hidden><input name="city" required></div>
        <label><input name="consent" type="checkbox" required>I agree</label>
        </form>"""
        page.set_content(html)
        initial = fingerprint(schema(page))
        steps = [dict(schema_digest=initial,control_id="country",option_label="India")]
        args = (page,"lever",{"email":"test@example.invalid"},self.resume)
        kwargs = dict(attachment_policy=self.policy,initial_schema=initial,steps=steps)
        preview = prepare_local(*args,**kwargs)
        self.assertEqual(preview["state"],"review_required")
        self.assertNotEqual(preview["schema_digest"],initial)
        page.set_content(html)
        result = prepare_local(*args,**kwargs,final_schema=preview["schema_digest"],selections={3:"Pune",4:True})
        self.assertEqual(result["state"],"local_validated")
        self.assertFalse(result["submitted"])
        self.assertEqual(page.locator("#country").input_value(),"India")
        self.assertEqual(page.locator("input[type=file]").evaluate("e=>e.files.length"),1)

    def test_challenge_and_late_conditional_change(self):
        self.page.set_content('<form><input autocomplete="one-time-code"></form>')
        self.assertTrue(challenge_visible(self.page))
        self.page.set_content("""<form><input name="email" oninput="extra.hidden=false">
            <div id="extra" hidden><input name="another"></div></form>""")
        with self.assertRaisesRegex(ValueError,"Conditional form changed"):
            prepare_complete_local(self.page,"lever",{"email":"fixture@example.invalid"},self.resume,{},
                attachment_policy=self.policy,reviewed_schema=fingerprint(schema(self.page)))

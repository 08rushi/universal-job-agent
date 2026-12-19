from browser_fixture import launch_browser
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from portals.complete_form import prepare_complete_local
from portals.browser_validation import fingerprint
from portals.form_plan import schema
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

@unittest.skipIf(sync_playwright is None,"Browser dependency absent")
class CompleteBrowserTests(unittest.TestCase):
    def test_complete_fixture(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            from docx import Document
            resume=Path(tmp)/"fixture.docx"
            doc=Document()
            doc.add_paragraph("Synthetic candidate")
            doc.save(resume)
            policy=dict(private_root=tmp,expected_sha256=sha256(resume.read_bytes()).hexdigest(),allowed_formats=[".docx"],max_bytes=2000000)
            browser=launch_browser(pw)
            try:
                page=browser.new_page()
                page.route("**/*",lambda route:route.abort())
                page.set_content('<form><input name="name" required><input name="email" type="email" required><input name="resume" type="file" required><select name="notice" required><option value="">Choose</option><option value="30">30 days</option></select><input name="auth" type="radio" value="yes" required><input name="auth" type="radio" value="no"></form>')
                digest=fingerprint(schema(page))
                args=(page,"lever",{"full_name":"Fixture","email":"test@example.invalid"},resume)
                kwargs=dict(attachment_policy=policy,reviewed_schema=digest)
                self.assertFalse(prepare_complete_local(*args,{3:"30"},**kwargs)["valid"])
                result=prepare_complete_local(*args,{3:"30",4:True},**kwargs)
                self.assertTrue(result["valid"])
                self.assertFalse(result["submitted"])
                self.assertEqual(page.locator('input[type=file]').evaluate("e=>e.files.length"),1)
            finally:
                browser.close()

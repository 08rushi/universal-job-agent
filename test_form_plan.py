from browser_fixture import launch_browser
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from portals.form_plan import schema,plan,apply_local
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

@unittest.skipIf(sync_playwright is None,"Optional browser dependency absent")
class FormPlanTests(unittest.TestCase):
    def test_dynamic_controls(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            browser=launch_browser(pw)
            try:
                page=browser.new_page()
                page.set_content('<form><input name="name" required><input name="email" type="email" required><input name="resume" type="file" required><fieldset><legend>Work authorization</legend><label><input name="auth" type="radio" value="yes" required>Yes</label><label><input name="auth" type="radio" value="no">No</label></fieldset><select name="level" required><option value="">Choose</option><option value="junior">Junior</option></select><input name="consent" type="checkbox" required></form>')
                from docx import Document
                resume=Path(tmp)/"fixture.docx"
                doc=Document()
                doc.add_paragraph("Synthetic fixture only")
                doc.save(resume)
                fields=schema(page)
                result=plan(fields,"lever",{"full_name":"Fixture","email":"test@example.invalid"},resume)
                self.assertEqual(len(result["actions"]),3)
                self.assertFalse(result["ready"])
                self.assertEqual(result["review"][0]["group"],"Work authorization")
                self.assertFalse(apply_local(page,result["actions"]))
                self.assertTrue(apply_local(page,[{"index":3,"name":"auth","type":"radio","value":True},{"index":5,"name":"level","type":"select-one","value":"junior"},{"index":6,"name":"consent","type":"checkbox","value":True}]))
                page.goto("data:text/html,fixture")
                with self.assertRaises(ValueError):
                    apply_local(page,[])
            finally:
                browser.close()

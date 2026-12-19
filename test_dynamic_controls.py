from browser_fixture import launch_browser
import unittest
from portals.form_plan import schema,plan
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

@unittest.skipIf(sync_playwright is None,"Browser dependency absent")
class DynamicControlsTests(unittest.TestCase):
    def test_accessible_custom_controls(self):
        with sync_playwright() as pw:
            browser=launch_browser(pw)
            try:
                page=browser.new_page()
                page.set_content('<form><span id="label">Country</span><input id="first_name" role="combobox" aria-labelledby="label" aria-required="true"><input id="email" aria-label="Email" readonly required></form>')
                fields=schema(page)
                self.assertEqual(fields[0]["label"],"Country")
                self.assertEqual(fields[0]["role"],"combobox")
                self.assertTrue(fields[0]["required"])
                self.assertEqual(fields[1]["label"],"Email")
                result=plan(fields,"greenhouse",{"first_name":"Fixture","email":"fixture@example.invalid"})
                self.assertEqual(result["actions"],[])
                self.assertEqual(len(result["review"]),2)
            finally:
                browser.close()

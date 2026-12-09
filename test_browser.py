import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from portals.browser import inspect_fields,prepare_fixture
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

@unittest.skipIf(sync_playwright is None,"Optional Playwright dependency absent")
class BrowserTests(unittest.TestCase):
    def test_fixture(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            try:
                page=browser.new_page()
                page.set_content('<form><label>First name<input name="first_name" required></label><input name="last_name" required><input type="email" name="email" required><input type="file" required></form>')
                resume=Path(tmp)/"synthetic.txt"
                resume.write_text("Synthetic test only")
                self.assertEqual(len(inspect_fields(page)),4)
                self.assertTrue(prepare_fixture(page,{"first_name":"Test","last_name":"Fixture","email":"test@example.invalid"},resume))
                self.assertEqual(page.locator("input[type=file]").evaluate("e=>e.files[0].name"),"synthetic.txt")
                page.goto("data:text/html,fixture")
                with self.assertRaises(ValueError):
                    prepare_fixture(page,{},resume)
            finally:
                browser.close()

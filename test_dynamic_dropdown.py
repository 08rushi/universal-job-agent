from browser_fixture import launch_browser
import unittest
from portals.dynamic_dropdown import select_local_option
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None

@unittest.skipIf(sync_playwright is None,"Browser dependency absent")
class DropdownTests(unittest.TestCase):
    def test_exact_selection_and_conditional_field(self):
        with sync_playwright() as pw:
            b=launch_browser(pw)
            try:
                p=b.new_page()
                p.route("**/*",lambda r:r.abort())
                p.set_content("""<form><input id="country" role="combobox" aria-controls="choices" onclick="choices.hidden=false"><div id="choices" role="listbox" hidden><div role="option" onclick="document.getElementById('country').value='India'; choices.hidden=true; extra.hidden=false">India</div><div role="option">Indonesia</div></div><div id="extra" hidden><input name="city" required></div></form>""")
                with self.assertRaises(ValueError):
                    select_local_option(p,"country","Ind")
                result=select_local_option(p,"country","India")
                self.assertTrue(result["schema_changed"])
                self.assertEqual(p.locator("#country").input_value(),"India")
                self.assertFalse(result["submitted"])
            finally:
                b.close()

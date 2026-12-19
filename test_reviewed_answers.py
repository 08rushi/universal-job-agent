import unittest
from portals.reviewed_answers import compile_reviewed
from portals.browser_validation import fingerprint
class ReviewedAnswersTests(unittest.TestCase):
    def test_options(self):
        fields=[dict(index=0,name="level",type="select-one",visible=True,disabled=False,options=[dict(value="yes",disabled=False),dict(value="no",disabled=True)])]
        digest=fingerprint(fields)
        self.assertEqual(compile_reviewed(fields,{0:"yes"},reviewed_schema=digest)[0]["value"],"yes")
        with self.assertRaises(ValueError):
            compile_reviewed(fields,{0:"no"},reviewed_schema=digest)
        with self.assertRaises(ValueError):
            compile_reviewed(fields,{0:"yes"},reviewed_schema="changed")
    def test_radio_conflict(self):
        fields=[dict(index=i,name="choice",type="radio",visible=True,disabled=False) for i in range(2)]
        with self.assertRaises(ValueError):
            compile_reviewed(fields,{0:True,1:True},reviewed_schema=fingerprint(fields))

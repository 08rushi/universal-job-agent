import unittest
from portals.custom_questions import suggest,grouped_questions

class CustomQuestionTests(unittest.TestCase):
    def test_exact_units(self):
        self.assertEqual(suggest("Notice period (days)*",{"notice_period_days":30})["answer"],30)
        self.assertIsNone(suggest("Expected salary",{"minimum_expected_ctc_inr":1000000}))
    def test_sponsorship_context(self):
        a={"overseas_sponsorship_required":True}
        self.assertIsNone(suggest("Do you require visa sponsorship?",a))
        self.assertTrue(suggest("Do you require visa sponsorship?",a,overseas=True)["answer"])
    def test_unknown_and_legal(self):
        self.assertIsNone(suggest("Agreement to Arbitrate",{}))
        self.assertIsNone(suggest("AI Policy for Application",{}))
    def test_radio_group(self):
        fields=[dict(index=i,name="choice",type="radio",visible=True,required=True,choice=v,label=v) for i,v in enumerate(["Yes","No"])]
        result=grouped_questions(fields)
        self.assertEqual(len(result),1)
        self.assertEqual(len(result[0]["options"]),2)

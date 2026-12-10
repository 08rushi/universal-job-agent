from portals.custom_questions import review_questions
import unittest
class ReviewIntegrationTests(unittest.TestCase):
    def test_suggestions_remain_review_only(self):
        fields=[dict(index=0,name="notice",type="text",visible=True,required=True,label="Notice period (days)"),dict(index=1,name="legal",type="text",visible=True,required=True,label="Agreement to Arbitrate")]
        result=review_questions(fields,{"notice_period_days":30})
        self.assertEqual(result[0]["suggestion"]["answer"],30)
        self.assertTrue(result[0]["review_required"])
        self.assertIsNone(result[1]["suggestion"])

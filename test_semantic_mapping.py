import unittest
from portals.form_plan import plan

def field(i,id):
    return dict(index=i,id=id,name="",type="text",visible=True,disabled=False,required=True,label=id,group="",options=[],choice=None)

class SemanticMappingTests(unittest.TestCase):
    def test_unnamed_greenhouse_fields(self):
        result=plan([field(0,"first_name"),field(1,"email"),field(2,"question_123")],"greenhouse",{"first_name":"Fixture","email":"test@example.invalid"})
        self.assertEqual(len(result["actions"]),2)
        self.assertEqual(result["actions"][0]["id"],"first_name")
        self.assertFalse(result["ready"])
    def test_duplicate_id_not_mapped(self):
        result=plan([field(0,"email"),field(1,"email")],"greenhouse",{"email":"test@example.invalid"})
        self.assertEqual(result["actions"],[])

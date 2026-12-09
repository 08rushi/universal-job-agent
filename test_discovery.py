import unittest
from discovery.pipeline import discover

class Source:
    def __init__(self,name,rows):
        self.name,self.rows=name,rows
    def fetch(self):
        if self.rows is None:
            raise RuntimeError("offline")
        return self.rows

class DiscoveryTests(unittest.TestCase):
    def test_ranking_and_failure(self):
        job={"company":"Example","title":"React Developer","url":"https://example.com/a","required_skills":["React.js"],"employment_type":"full-time","annual_salary_min_inr":1200000,"location":"Pune","employer_id":"example","requisition_id":"1"}
        other={**job,"url":"https://example.com/b","requisition_id":"2","location":"London"}
        duplicate={**job,"url":"https://portal.example/a"}
        unknown={**job,"url":"https://example.com/c","requisition_id":"3","annual_salary_min_inr":None}
        result=discover([Source("a",[other,job,unknown,{}]),Source("b",[duplicate]),Source("offline",None)],{"skills":["react"],"experience_years":3})
        self.assertEqual(result["duplicates"],1)
        self.assertEqual(len(result["errors"]),2)
        self.assertEqual(result["jobs"][0]["job"]["location"],"Pune")
        self.assertFalse(result["jobs"][-1]["eligible"])

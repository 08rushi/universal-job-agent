"""Extract review-only hints; never promote inferred requirements to verified facts."""
import re
from html.parser import HTMLParser
from resume import suggest

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
    def handle_data(self,data):
        self.parts.append(data)

def analyze(description):
    parser=TextParser()
    parser.feed(description or "")
    text=" ".join(parser.parts)
    years=re.findall(r"\b(\d{1,2})\s*\+?\s*years?\s+(?:of\s+)?experience\b",text,re.I)
    salaries=re.findall(r"\b(\d+(?:\.\d+)?)\s*(?:LPA|lakhs? per annum)\b",text,re.I)
    return {"suggested_skills":suggest(text)["skills"],
            "experience_mentions":[int(x) for x in years],
            "salary_mentions_inr":[float(x)*100000 for x in salaries],
            "full_time_mentioned":bool(re.search(r"\bfull[- ]time\b",text,re.I)),
            "review_required":True}

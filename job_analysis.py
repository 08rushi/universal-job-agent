"""Extract review-only hints; never promote inferred requirements to verified facts."""
import re
from html.parser import HTMLParser
from resume import suggest

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
        self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in {"script","style","template"}:
            self.hidden+=1
    def handle_endtag(self,tag):
        if tag in {"script","style","template"} and self.hidden:
            self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:
            self.parts.append(data)

def public_text(description):
    if not isinstance(description,str) or len(description)>40000:
        raise ValueError("Invalid or oversized description")
    parser=TextParser()
    parser.feed(description)
    parser.close()
    return " ".join(" ".join(parser.parts).split())

def analyze(description):
    text=public_text(description or "")
    years=re.findall(r"\b(\d{1,2})\s*\+?\s*years?\s+(?:of\s+)?experience\b",text,re.I)
    salaries=re.findall(r"\b(\d+(?:\.\d+)?)\s*(?:LPA|lakhs? per annum)\b",text,re.I)
    return {"suggested_skills":suggest(text)["skills"],
            "experience_mentions":[int(x) for x in years],
            "salary_mentions_inr":[float(x)*100000 for x in salaries],
            "full_time_mentioned":bool(re.search(r"\bfull[- ]time\b",text,re.I)),
            "review_required":True}

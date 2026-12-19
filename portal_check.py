"""Check real application entry points without submitting candidate data."""
import argparse
import json
from portals.adapters import route, discover_questions
from portals.permissions import permission
from portals.lever import lookup

def inspect(url):
    portal=route(url)
    if permission(url)["mode"] != "assisted":
        return {"portal":portal, "status":"manual_application", "application_url":url,
                "live_submission":False, "reason":"No verified candidate submission interface"}
    if portal=="lever":
        return lookup(url)
    if portal=="greenhouse":
        return {**discover_questions(url),"application_url":url,"status":"manual_application"}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("url")
    print(json.dumps(inspect(p.parse_args().url),indent=2))

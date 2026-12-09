"""Read-only hosted ATS inspection and local fixture form preparation."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from portals.adapters import route

def inspect_fields(page):
    return page.locator("input, textarea, select").evaluate_all("""els => els.filter(e => e.type !== 'hidden').map(e => ({
      name:e.name, id:e.id, type:e.type, required:e.required,
      label:Array.from(e.labels || []).map(l=>l.innerText).join(' '),
      disabled:e.disabled
    }))""")

def prepare_fixture(page,answers,resume):
    # This writer is deliberately limited to a synthetic local document.
    if page.url!="about:blank":
        raise ValueError("Fixture only; remote form writes disabled")
    for name,value in answers.items():
        if name not in ("first_name","last_name","email"):
            raise ValueError("Unknown fixture field")
        page.locator("input[name="+name+"]").fill(value)
    page.locator("input[type=file]").set_input_files(str(resume))
    return page.locator("form").evaluate("f => f.checkValidity()")

def inspect_hosted(page,url):
    u=urlsplit(url)
    allowed={"jobs.lever.co","jobs.eu.lever.co","boards.greenhouse.io","job-boards.greenhouse.io"}
    if route(url) not in ("lever","greenhouse") or u.hostname not in allowed:
        raise ValueError("Unsupported hosted ATS")
    # Prevent non-GET requests and off-host navigation during inspection.
    def guard(request_route):
        req=request_route.request
        dest=urlsplit(req.url)
        if req.method not in ("GET","HEAD") or (req.is_navigation_request() and (dest.scheme!="https" or dest.hostname not in allowed)):
            request_route.abort()
        else:
            request_route.continue_()
    page.route("**/*",guard)
    response=page.goto(url,wait_until="domcontentloaded",timeout=30000)
    page.wait_for_timeout(1500)
    return {"http_status":response.status if response else None,"url":page.url,"fields":inspect_fields(page),"submitted":False}

def main():
    from playwright.sync_api import sync_playwright
    p=argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--channel",default="msedge")
    a=p.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=a.channel,headless=True)
        try:
            print(json.dumps(inspect_hosted(browser.new_page(),a.url),indent=2))
        finally:
            browser.close()
if __name__=="__main__":
    main()

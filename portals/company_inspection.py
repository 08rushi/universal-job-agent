"""Inspect public company form metadata without candidate data or form writes."""
import argparse
import json
from portals.company import validate_handoff, _host
from portals.form_plan import schema

def inspect_company(browser,career_url,application_url,reviewed_host):
    validate_handoff(career_url,application_url,reviewed_host=reviewed_host)
    context=browser.new_context(service_workers="block",java_script_enabled=False,accept_downloads=False)
    try:
        def guard(route):
            request=route.request
            try:
                allowed=(request.method in ("GET","HEAD") and _host(request.url)==reviewed_host)
            except ValueError:
                allowed=False
            if allowed:
                route.continue_()
            else:
                route.abort()
        context.route("**/*",guard)
        page=context.new_page()
        response=page.goto(application_url,wait_until="domcontentloaded",timeout=30000)
        if response is None or response.status!=200 or page.url != application_url or _host(page.url)!=reviewed_host:
            raise ValueError("Application page unavailable or redirected")
        from portals.browser import challenge_visible
        if challenge_visible(page):
            raise ValueError("Manual challenge or sign-in required")
        fields=schema(page)
        if len(fields)>300:
            raise ValueError("Form exceeds inspection limit")
        return {"url":page.url,"http_status":response.status,"fields":fields,
                "review_required":True,"form_found":bool(fields),
                "mode":"manual_required","submitted":False}
    finally:
        context.close()

def main():
    from playwright.sync_api import sync_playwright
    p=argparse.ArgumentParser()
    p.add_argument("career_url")
    p.add_argument("application_url")
    p.add_argument("--reviewed-host",required=True)
    p.add_argument("--channel",default="msedge")
    a=p.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=a.channel,headless=True)
        try:
            print(json.dumps(inspect_company(browser,a.career_url,a.application_url,a.reviewed_host),indent=2))
        finally:
            browser.close()

if __name__=="__main__":
    main()

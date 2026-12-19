"""Read-only hosted ATS inspection and local fixture form preparation."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from portals.permissions import permission, application_url
from portals.browser_validation import fingerprint

from portals.form_plan import schema


def inspect_fields(page):
    return schema(page)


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

def challenge_visible(page):
    selectors = ('input[autocomplete="one-time-code"], input[type="password"], '
                 'iframe[src*="challenge"], iframe[src*="hcaptcha"], '
                 'iframe[title*="challenge" i], [data-sitekey]:not(.grecaptcha-badge)')
    return (page.locator(selectors).filter(visible=True).count() > 0 or
            page.get_by_text("Verify you are human", exact=True).filter(visible=True).count() > 0)


def inspect_hosted(page, url):
    policy = permission(url)
    if policy["mode"] != "assisted":
        raise ValueError("Unsupported hosted ATS")
    target = application_url(url)
    host = urlsplit(target).hostname
    static = {"job-boards.cdn.greenhouse.io", "boards.cdn.greenhouse.io", "jobs.lever.co"}
    def guard(route):
        req = route.request
        dest = urlsplit(req.url)
        same = dest.hostname == host
        resource = dest.hostname in static and req.resource_type in ("script", "stylesheet", "font")
        if (req.method in ("GET","HEAD") and dest.scheme == "https" and dest.port in (None,443)
                and dest.username is None and dest.password is None and (same or resource)
                and (not req.is_navigation_request() or req.url == target)):
            route.continue_()
        else:
            route.abort()
    page.context.route("**/*", guard)
    response = page.goto(target, wait_until="domcontentloaded", timeout=30000)
    if response is None or response.status != 200 or page.url != target:
        raise ValueError("Application unavailable or redirected")
    page.wait_for_timeout(1500)
    challenge = challenge_visible(page)
    fields = [] if challenge else inspect_fields(page)
    if len(fields) > 300 or page.url != target:
        raise ValueError("Unsupported form or URL changed")
    return {"http_status":200, "url":target, "fields":fields, "schema_digest":fingerprint(fields),
            "challenge":challenge, "submitted":False, "remote_filled":False,
            "state":"manual_required" if challenge or not fields else "inspection_only"}


def inspect_isolated(browser, url):
    context = browser.new_context(service_workers="block", accept_downloads=False)
    try:
        return inspect_hosted(context.new_page(), url)
    finally:
        context.close()


def main():
    from playwright.sync_api import sync_playwright
    p=argparse.ArgumentParser()
    p.add_argument("url")
    import sys
    p.add_argument("--channel",default="msedge" if sys.platform=="win32" else "chromium")
    a=p.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=None if a.channel=="chromium" else a.channel,headless=True)
        try:
            print(json.dumps(inspect_isolated(browser,a.url),indent=2))
        finally:
            browser.close()
if __name__=="__main__":
    main()

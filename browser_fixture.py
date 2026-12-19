"""Shared launch settings for local, synthetic browser tests."""
import os
import sys


def launch_browser(playwright):
    default = "msedge" if sys.platform == "win32" else "chromium"
    channel = os.environ.get("JOB_AGENT_TEST_BROWSER", default)
    if channel == "chromium":
        return playwright.chromium.launch(headless=True)
    if channel == "msedge":
        return playwright.chromium.launch(channel=channel, headless=True)
    raise ValueError("Expected chromium or msedge")

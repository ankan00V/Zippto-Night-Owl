# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Open the live dashboard in a real browser, wake it if it is asleep, and check that it draws.

Streamlit's free host puts an app to sleep after 12 hours without a visitor, and only a page
opened in a browser counts as a visit. The workflow in workflows/visit-dashboard.yml runs this.
"""
import sys
import time
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://zippto-nights.streamlit.app"
WAKE = "get this app back up"
READY = "Delivered orders"  # printed only after the page has queried the data


def seen(page, text):
    """The host puts the app in a frame, so look in every frame."""
    for frame in page.frames:
        found = frame.get_by_text(text).first
        try:
            if found.is_visible():
                return found
        except Exception:
            pass  # the frame was replaced while loading
    return None


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    start, woke = time.time(), False
    while time.time() - start < 300:
        if seen(page, READY):
            print(f"The dashboard is up after {time.time() - start:.0f} seconds." + (" It was asleep and has been woken." if woke else ""))
            page.wait_for_timeout(20_000)  # stay long enough to count as a visit
            browser.close()
            sys.exit(0)
        button = None if woke else seen(page, WAKE)
        if button:
            button.click()
            woke = True
        page.wait_for_timeout(2_000)
    browser.close()
    sys.exit("The dashboard did not draw within 5 minutes. Open it and check the logs under Manage app.")

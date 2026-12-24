import os
from playwright.sync_api import sync_playwright

REPORT = os.path.abspath(os.path.join("docs", "report.html"))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2)
        page.goto("file:///" + REPORT.replace("\\", "/"))

        # 1. Top of the page: cards and first chart
        page.screenshot(path=os.path.join("docs", "report-top.png"))

        # 2. Whole page, with every run and test collapsed
        page.screenshot(path=os.path.join("docs", "report-full.png"), full_page=True)

        # 3. Whole page with every test opened, so the full answers show
        page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
        page.screenshot(path=os.path.join("docs", "report-answers.png"), full_page=True)

        browser.close()
    print("Saved report-top.png, report-full.png, report-answers.png in docs")


if __name__ == "__main__":
    main()
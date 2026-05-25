"""
Debug: check actual href values on course number links after expanding ACCT.
Run: python3 debug_uc3.py
"""
import asyncio
import re
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL = (
    "https://classes.catalyst-services.uc.edu"
    "/psc/psclass/EMPLOYEE/SA/c/COMMUNITY_ACCESS.SSS_BROWSE_CATLG.GBL"
)

def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


async def run():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        await page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        # Click ACCT
        links = await page.query_selector_all("a")
        for link in links:
            if re.match(r"^ACCT\s+-", clean(await link.inner_text())):
                await link.click()
                break
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)

        # Print all <a> tags with their href
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")
        print("--- Course number links with hrefs ---")
        for a in soup.find_all("a"):
            text = clean(a.get_text())
            href = a.get("href", "")
            onclick = a.get("onclick", "")
            if re.match(r"^\(?(\d{3,4}[A-Z]?)\)?$", text):
                print(f"  text={repr(text):12s} href={repr(href)[:60]:60s} onclick={repr(onclick)[:40]}")

        # Also check Playwright element handles for the first few course links
        print("\n--- Playwright element hrefs for first 5 course numbers ---")
        all_links = await page.query_selector_all("a")
        count = 0
        for link in all_links:
            text = clean(await link.inner_text())
            if re.match(r"^\(?(\d{3,4}[A-Z]?)\)?$", text):
                href = await link.get_attribute("href")
                onclick = await link.get_attribute("onclick")
                print(f"  text={repr(text):12s} href={repr(href)[:60]:60s} onclick={repr(onclick)[:60] if onclick else 'None'}")
                count += 1
                if count >= 5:
                    break

        await browser.close()

asyncio.run(run())
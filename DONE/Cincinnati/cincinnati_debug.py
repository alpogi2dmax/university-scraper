import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page    = await browser.new_page()

        url = "https://classes.catalyst-services.uc.edu/psc/psclass/EMPLOYEE/SA/c/COMMUNITY_ACCESS.SSS_BROWSE_CATLG.GBL"
        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        # Click AADM to expand
        links = await page.query_selector_all("a")
        for link in links:
            text = await link.inner_text()
            if "AADM" in text:
                await link.click()
                break
        await asyncio.sleep(2)
        await page.wait_for_load_state("networkidle")

        # Now click the first course link
        print("Clicking first course...")
        links2 = await page.query_selector_all("a")
        for link in links2:
            text = await link.inner_text()
            if "5110" in text or "Managing" in text:
                print(f"  Clicking: {text[:50]}")
                await link.click()
                break

        await asyncio.sleep(3)
        await page.wait_for_load_state("networkidle")
        await page.screenshot(path="uc_course.png")

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")
        print(f"\n=== Body text after course click (first 3000) ===")
        print(soup.body.get_text("\n", strip=True)[:3000])

        await browser.close()

asyncio.run(debug())
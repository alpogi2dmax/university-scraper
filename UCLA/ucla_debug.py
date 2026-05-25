import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page    = await browser.new_page()

        print("Loading UCLA catalog...")
        await page.goto(
            "https://catalog.registrar.ucla.edu/browse/Subject%20Areas?siteYear=2024",
            wait_until="networkidle", timeout=30000
        )
        await asyncio.sleep(4)

        print(f"Title: {await page.title()}")
        print(f"URL: {page.url}")

        # Intercept API calls
        reqs = []
        def on_req(req):
            if req.resource_type in ("xhr", "fetch"):
                print(f"  API: {req.url[:100]}")
                reqs.append(req.url)
        page.on("request", on_req)

        # Reload with interception
        await page.goto(
            "https://catalog.registrar.ucla.edu/browse/Subject%20Areas?siteYear=2024",
            wait_until="networkidle", timeout=30000
        )
        await asyncio.sleep(4)

        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        print(f"\n=== Body text (first 2000) ===")
        print(soup.body.get_text("\n", strip=True)[:2000] if soup.body else "no body")

        print(f"\n=== Links containing 'Subject' (first 20) ===")
        for a in soup.find_all("a", href=True)[:40]:
            href = a["href"]
            text = a.get_text(strip=True)[:40]
            if text:
                print(f"  {text} -> {href[:80]}")

        await browser.close()

asyncio.run(debug())
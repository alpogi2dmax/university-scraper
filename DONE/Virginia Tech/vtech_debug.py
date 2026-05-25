import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg = await browser.new_page()
        await pg.goto(
            "https://catalog.vt.edu/undergraduate/course-descriptions/cs/",
            wait_until="networkidle", timeout=30000
        )
        await asyncio.sleep(2)
        html = await pg.content()
        soup = BeautifulSoup(html, "html.parser")

        # Find a course that should have prereqs — CS 3114
        for block in soup.select("div.courseblock"):
            code = block.select_one("span.detail-code")
            if not code or "3114" not in code.get_text():
                continue
            print("=== CS 3114 full HTML ===")
            print(block.prettify()[:3000])
            break

asyncio.run(debug())
"""
Debug: what does SmartCatalogIQ render after JS loads for a course page?
Run: python3 debug_aurora.py
"""
import asyncio
from playwright.async_api import async_playwright

URL = "https://ccaurora.smartcatalogiq.com/en/2024-2025/catalog/courses/acc-accounting-courses/1000/acc-1022"

async def run():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        print(f"Loading {URL}...")
        await page.goto(URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(3)

        # Print all headings
        print("\n--- H1/H2/H3 elements ---")
        for tag in ["h1", "h2", "h3"]:
            els = await page.query_selector_all(tag)
            for el in els:
                print(f"  <{tag}>: {repr(await el.inner_text())}")

        # Print #middle content
        print("\n--- #middle innerText (first 2000 chars) ---")
        mid = await page.query_selector("#middle")
        if mid:
            text = await mid.inner_text()
            print(text[:2000])
        else:
            print("  #middle not found")

        # Print all div IDs
        print("\n--- All div IDs ---")
        divs = await page.query_selector_all("div[id]")
        for d in divs:
            did = await d.get_attribute("id")
            print(f"  #{did}")

        # Print page title
        print(f"\n--- Page title: {await page.title()} ---")

        # Try to find any element with "Accounting" text
        print("\n--- Elements containing 'Accounting' ---")
        result = await page.evaluate("""() => {
            const all = document.querySelectorAll('*');
            const matches = [];
            for (const el of all) {
                if (el.children.length === 0 && el.innerText && el.innerText.includes('Accounting')) {
                    matches.push({tag: el.tagName, text: el.innerText.substring(0, 100), id: el.id, cls: el.className});
                }
            }
            return matches.slice(0, 10);
        }""")
        for r in result:
            print(f"  <{r['tag']} id='{r['id']}' class='{r['cls']}'> {repr(r['text'])}")

        await browser.close()

asyncio.run(run())
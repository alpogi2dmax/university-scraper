"""
Run on YOUR machine (not cloud server — site blocks cloud IPs).
Intercepts the exact POST payload when clicking a course result.

Usage:
    python3 probe_kctcs_detail.py
Output:
    Prints all POST calls including the detail call
    Saves kctcs_results.html and kctcs_detail_posts.json
"""
import asyncio, json, re
from playwright.async_api import async_playwright

CATALOG_URL = "https://catalog.kctcs.edu/course-search/"

def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        )

        posts = []
        async def on_response(resp):
            if "api" in resp.url and resp.request.method == "POST":
                try:
                    body = await resp.body()
                    posts.append({
                        "url":     resp.url,
                        "payload": resp.request.post_data,
                        "status":  resp.status,
                        "preview": body[:1200].decode("utf-8", "replace"),
                    })
                except: pass

        page.on("response", on_response)

        print(f"Loading {CATALOG_URL}...")
        await page.goto(CATALOG_URL, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

        # Select ACC via JS (avoids visibility issues)
        await page.evaluate("""() => {
            const sel = document.querySelector('select');
            if (sel) { sel.value = 'ACC'; sel.dispatchEvent(new Event('change', {bubbles:true})); }
        }""")
        await asyncio.sleep(1)

        # Click search button via JS
        await page.evaluate("() => document.querySelector('#search-button').click()")
        await asyncio.sleep(4)

        print(f"\n--- After search ({len(posts)} POST calls) ---")
        for p_ in posts:
            print(f"URL:     {p_['url']}")
            print(f"Payload: {p_['payload']}")
            print(f"Preview: {p_['preview'][:500]}\n")

        # Save results page
        html = await page.content()
        with open("kctcs_results.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("Saved: kctcs_results.html")

        # Find and click first result to trigger detail call
        print("\nLooking for result items to click...")
        # Courseleaf FOSE renders results as clickable rows
        result_els = await page.query_selector_all(
            ".result, li.result, .course-result, tr.result, "
            "[data-key], a[href*='key='], .result-title"
        )
        print(f"Found {len(result_els)} result elements")

        if not result_els:
            # Try finding by text
            result_els = await page.query_selector_all("a, li, div")
            result_els = [el for el in result_els
                         if "ACC" in (await el.inner_text())][:5]
            print(f"Fallback: {len(result_els)} ACC-text elements")

        if result_els:
            print(f"Clicking first result...")
            pre_count = len(posts)
            await result_els[0].click()
            await asyncio.sleep(3)

            new_posts = posts[pre_count:]
            print(f"\n--- After clicking result ({len(new_posts)} new POST calls) ---")
            for p_ in new_posts:
                print(f"URL:     {p_['url']}")
                print(f"Payload: {p_['payload']}")
                print(f"Preview: {p_['preview'][:800]}\n")

        # Save all posts
        with open("kctcs_detail_posts.json", "w") as f:
            json.dump(posts, f, indent=2)
        print("Saved: kctcs_detail_posts.json")

        await browser.close()

asyncio.run(main())
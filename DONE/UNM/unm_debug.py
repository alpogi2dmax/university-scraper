import asyncio
from playwright.async_api import async_playwright
import json

async def debug():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="Mozilla/5.0")
        page = await context.new_page()

        await page.goto("https://catalog.unm.edu/#/courses", wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        # Get summary list and find a CS course (likely to have prereqs)
        resp = await page.request.get(
            "https://unm.kuali.co/api/v1/catalog/courses/66ad134c9c7b3f001ce6499a?q=&limit=100&skip=0",
            headers={"Accept": "application/json", "Referer": "https://catalog.unm.edu/"}
        )
        summaries = await resp.json()

        # Find a CS course
        cs_courses = [s for s in summaries if s.get("subjectCode", {}).get("name") == "CS"]
        print(f"CS courses in summary: {len(cs_courses)}")

        # Fetch detail for first few CS courses
        for s in cs_courses[:5]:
            pid = s["pid"]
            cid = s["__catalogCourseId"]
            r = await page.request.get(
                f"https://unm.kuali.co/api/v1/catalog/course/66ad134c9c7b3f001ce6499a/{pid}",
                headers={"Accept": "application/json", "Referer": "https://catalog.unm.edu/"}
            )
            d = await r.json()
            print(f"\n{cid} — {d.get('title','')}")
            print(f"  Keys: {list(d.keys())}")
            # Print any key with 'prereq' or 'requisite'
            for k, v in d.items():
                if any(x in k.lower() for x in ["prereq", "requisite", "require"]):
                    print(f"  {k}: {str(v)[:100]}")
            print(f"  description: {str(d.get('description',''))[:150]}")

        await browser.close()

asyncio.run(debug())
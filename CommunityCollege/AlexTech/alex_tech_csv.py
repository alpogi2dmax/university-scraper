"""
Alexandria Technical & Community College (ATCC) — Course Scraper → CSV
Catalog: https://www.alextech.edu/academics/course-descriptions-outlines
System:  Sitefinity CMS, JS-rendered

Run:
    python3 scrape_alextech.py --discover   # find structure + API
    python3 scrape_alextech.py --test       # first 3 subjects
    python3 scrape_alextech.py              # full scrape
Output:
    alextech_courses.csv
"""

import asyncio, csv, json, re, sys, time
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "https://www.alextech.edu"
CATALOG_URL = "https://www.alextech.edu/academics/course-descriptions-outlines"
OUTPUT      = "alextech_courses.csv"
SCHOOL_NAME = "Alexandria Technical & Community College"
SCHOOL_TYPE = "Community College"

FIELDNAMES  = ["School Name","Type","Program Name","Credential",
               "Course Code","Course Name","Description","Prerequisites"]


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|Credit|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""


async def main():
    test_mode     = "--test"     in sys.argv
    discover_mode = "--discover" in sys.argv

    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    print("="*60+"\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx     = await browser.new_context(user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"))
        page = await ctx.new_page()

        api_calls = []
        async def on_response(resp):
            ct = resp.headers.get("content-type", "")
            if "json" in ct and not any(x in resp.url for x in [".js", "font", "image"]):
                try:
                    body = await resp.body()
                    api_calls.append({
                        "url":     resp.url,
                        "status":  resp.status,
                        "preview": body[:600].decode("utf-8", "replace"),
                    })
                except: pass

        page.on("response", on_response)

        print(f"Loading {CATALOG_URL}...")
        await page.goto(CATALOG_URL, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

        html = await page.content()
        with open("alextech_debug.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("Saved: alextech_debug.html")

        # Print all interactive elements
        print("\n=== INTERACTIVE ELEMENTS ===")
        els = await page.query_selector_all("select, input, a[href*='course'], button")
        for el in els[:20]:
            tag  = await el.evaluate("e => e.tagName")
            txt  = clean(await el.inner_text())[:50]
            href = await el.get_attribute("href") or ""
            id_  = await el.get_attribute("id") or ""
            cls  = (await el.get_attribute("class") or "")[:40]
            print(f"  <{tag.lower()}> id={id_!r} class={cls!r} href={href!r} → {txt!r}")

        # Print all links that might be subject/department pages
        print("\n=== COURSE-RELATED LINKS ===")
        links = await page.query_selector_all("a")
        for lnk in links:
            href = await lnk.get_attribute("href") or ""
            txt  = clean(await lnk.inner_text())[:60]
            if "course" in href.lower() or "course" in txt.lower():
                print(f"  {txt!r} → {href!r}")

        # Print captured JSON API calls
        print(f"\n=== JSON API CALLS ({len(api_calls)}) ===")
        for c in api_calls:
            print(f"  [{c['status']}] {c['url']}")
            print(f"    Preview: {c['preview'][:300]}\n")

        with open("alextech_api_calls.json", "w") as f:
            json.dump(api_calls, f, indent=2)
        print("Saved: alextech_api_calls.json")

        # Print visible page text to understand structure
        print("\n=== PAGE TEXT (first 2000 chars) ===")
        body_text = clean(await page.evaluate("() => document.body.innerText"))
        print(body_text[:2000])

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
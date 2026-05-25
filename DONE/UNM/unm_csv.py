"""
University of New Mexico — Course Catalog Scraper
Catalog: https://catalog.unm.edu/#/courses
System:  Kuali REST API via Playwright browser context

Confirmed API endpoints:
  Summary (all courses, one shot):
    GET /api/v1/catalog/courses/{catalogId}?q=&limit=100&skip=0
    Returns: all 5,918 courses regardless of limit/skip
    Fields: __catalogCourseId, pid, title, subjectCode

  Detail (singular /course/):
    GET /api/v1/catalog/course/{catalogId}/{pid}
    Returns: description, prerequisites (HTML), subjectCode, etc.

  Prerequisites are stored as HTML in the "prerequisites" field.
  Parse course codes from the HTML text.

Run:
    python3 scrape_unm.py test     # first 30 courses
    python3 scrape_unm.py          # full run (~5,918 courses)
Output:
    unm_courses.csv
"""

import asyncio
import csv
import re
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

CATALOG_URL = "https://catalog.unm.edu/#/courses"
API_BASE    = "https://unm.kuali.co/api/v1/catalog"
CATALOG_ID  = "66ad134c9c7b3f001ce6499a"
OUTPUT      = "unm_courses.csv"

SCHOOL_NAME = "University of New Mexico"
SCHOOL_TYPE = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

DETAIL_CONCURRENCY = 5   # parallel detail requests
DETAIL_DELAY       = 0.1 # seconds between batches


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def parse_prereqs_html(html):
    """Extract course codes from Kuali prerequisites HTML."""
    if not html or not isinstance(html, str):
        return ""
    text = BeautifulSoup(html, "html.parser").get_text(" ")
    # UNM format: "CS 151L", "ACCT 2110", "MATH 1430"
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def format_code(catalog_course_id):
    """'CS341L' → 'CS 341L', 'ACCT1125' → 'ACCT 1125'"""
    m = re.match(r"^([A-Z]+)(\d+[A-Z]?)$", catalog_course_id)
    if m:
        return f"{m.group(1)} {m.group(2)}"
    return catalog_course_id


async def api_get(page, url):
    try:
        resp = await page.request.get(
            url,
            headers={"Accept": "application/json", "Referer": "https://catalog.unm.edu/"},
            timeout=20000,
        )
        if resp.status == 200:
            return await resp.json()
        return None
    except Exception:
        return None


async def get_summaries(page):
    """Get all course summaries in one API call (API ignores pagination)."""
    url  = f"{API_BASE}/courses/{CATALOG_ID}?q=&limit=100&skip=0"
    data = await api_get(page, url)
    if isinstance(data, list):
        return data
    return []


async def get_detail(page, pid):
    """Fetch full course detail using singular /course/ endpoint."""
    url = f"{API_BASE}/course/{CATALOG_ID}/{pid}"
    return await api_get(page, url)


async def run(test_mode=False):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = await context.new_page()

        # Load catalog to establish session cookies
        print("Loading catalog to establish session...")
        await page.goto(CATALOG_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        # Step 1: Get all summaries (one shot)
        print("Fetching all course summaries...")
        summaries = await get_summaries(page)
        print(f"  {len(summaries)} courses found")

        if test_mode:
            summaries = summaries[:30]
            print(f"TEST MODE — first {len(summaries)} courses\n")

        # Step 2: Fetch details in small batches
        all_rows = []
        total = len(summaries)

        for i in range(0, total, DETAIL_CONCURRENCY):
            batch = summaries[i:i + DETAIL_CONCURRENCY]

            # Fetch batch concurrently
            tasks   = [get_detail(page, s["pid"]) for s in batch]
            details = await asyncio.gather(*tasks)

            for summary, detail in zip(batch, details):
                cid       = summary.get("__catalogCourseId", "")
                pid       = summary.get("pid", "")
                title     = summary.get("title", "")
                sc        = summary.get("subjectCode", {})
                subj_name = sc.get("description", sc.get("name", "")) if isinstance(sc, dict) else ""

                # Use detail if available, fall back to summary
                d = detail if detail else summary

                description = clean(d.get("description", ""))
                prereq_html = d.get("prerequisites", "")
                prereqs     = parse_prereqs_html(prereq_html)
                code        = format_code(cid)

                all_rows.append({
                    "School Name":   SCHOOL_NAME,
                    "Type":          SCHOOL_TYPE,
                    "Program Name":  subj_name,
                    "Credential":    "",
                    "Course Code":   code,
                    "Course Name":   title,
                    "Description":   description,
                    "Prerequisites": prereqs,
                })

            done = min(i + DETAIL_CONCURRENCY, total)
            print(f"  [{done:4d}/{total}] processed...", end="\r")
            await asyncio.sleep(DETAIL_DELAY)

        print(f"\n  Done fetching {len(all_rows)} course details")
        await browser.close()

        # Step 3: Save
        if not test_mode:
            with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                writer.writerows(all_rows)
            print(f"\nDone! Saved {len(all_rows):,} courses → {OUTPUT}")
        else:
            print("\nSample output:")
            for r in all_rows[:8]:
                print(
                    f"  {r['Course Code']:12s} | {r['Course Name'][:40]:40s} | "
                    f"prereqs: {r['Prerequisites'] or '—'}"
                )
                print(f"               desc: {r['Description'][:80]}")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    asyncio.run(run(test_mode))
"""
Virginia Tech — Course Scraper → CSV
Catalog: https://catalog.vt.edu/undergraduate/course-descriptions/
System:  Courseleaf (JS-rendered — requires Playwright)

Setup:
    pip install playwright beautifulsoup4
    playwright install chromium

Run:
    python3 scrape_vtech.py          # full scrape
    python3 scrape_vtech.py --test   # first 2 subjects only
Output:
    vtech_courses.csv
"""

import asyncio
import re
import csv
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE      = "https://catalog.vt.edu"
INDEX_URL = f"{BASE}/undergraduate/course-descriptions/acis/"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = (text.replace("\u00a0", " ").replace("\u200b", "")
                .replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-"))
    return re.sub(r"\s+", " ", text).strip()


# ── Page parser ───────────────────────────────────────────────────────────────

def parse_page(html, dept_name):
    soup    = BeautifulSoup(html, "html.parser")
    courses = []

    for block in soup.select("div.courseblock"):
        # Code
        code_el = block.select_one("span.detail-code")
        if not code_el:
            continue
        code = clean(code_el.get_text())

        # Name — strip leading "- "
        name_el = block.select_one("span.detail-title")
        name    = clean(name_el.get_text()).lstrip("- ").strip() if name_el else ""

        # Description — first courseblockextra div
        desc_el     = block.select_one("div.courseblockextra")
        description = clean(desc_el.get_text()) if desc_el else ""

        # Prerequisites — span.detail-prereq contains bubblelink anchors
        # Each <a class="bubblelink code"> has the course code in its title attr
        prerequisites = ""
        prereq_span = block.select_one("span.detail-prereq")
        if prereq_span:
            codes = []
            seen  = set()
            for a in prereq_span.select("a.bubblelink.code"):
                # title attr is the cleanest source: title="CS 2114"
                c = clean(a.get("title", "") or a.get_text())
                if c and c != code and c not in seen:
                    seen.add(c)
                    codes.append(c)
            prerequisites = ", ".join(codes)

        # Clean description noise
        for stop in ["Instructional Contact Hours", "Co-req", "Coreq",
                     "Pathway Concept", "Credit will not"]:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "School Name":   "Virginia Tech",
            "Type":          "Public University",
            "Program Name":  dept_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   description,
            "Prerequisites": prerequisites,
        })

    return courses


# ── Playwright ────────────────────────────────────────────────────────────────

async def load(page, url):
    await page.goto(url, wait_until="networkidle", timeout=30000)
    await asyncio.sleep(1.5)
    return await page.content()


async def get_subjects(page):
    html = await load(page, INDEX_URL)
    soup = BeautifulSoup(html, "html.parser")
    subjects = []
    seen = set()
    for a in soup.select("a[href*='/undergraduate/course-descriptions/']"):
        href = a.get("href", "")
        if not re.search(r"/undergraduate/course-descriptions/[a-z0-9]+/$", href):
            continue
        full_url  = BASE + href if href.startswith("/") else href
        name_text = clean(a.get_text())
        name      = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
        if name and full_url not in seen:
            seen.add(full_url)
            subjects.append((name, full_url))
    return subjects


# ── Test ──────────────────────────────────────────────────────────────────────

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg      = await browser.new_page()

        print("Fetching subject list...")
        subjects = await get_subjects(pg)
        print(f"Found {len(subjects)} subjects — testing CS\n")

        # Test CS specifically since it's prereq-heavy
        for dept_name, url in subjects:
            if "Computer Science" in dept_name or url.endswith("/cs/"):
                html    = await load(pg, url)
                courses = parse_page(html, dept_name)
                with_prereqs = [c for c in courses if c["Prerequisites"]]
                print(f"{dept_name}: {len(courses)} courses, {len(with_prereqs)} with prereqs")
                for c in with_prereqs[:5]:
                    print(f"  {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | {c['Prerequisites']}")
                print()
                break

        # Also test first 2 subjects
        for dept_name, url in subjects[:2]:
            print(f"Subject: {dept_name}")
            html    = await load(pg, url)
            courses = parse_page(html, dept_name)
            print(f"  {len(courses)} courses")
            for c in courses[:3]:
                print(f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s}")
                print(f"               desc:    {c['Description'][:80]}")
                print(f"               prereqs: {c['Prerequisites'] or '-'}")
            print()

        await browser.close()


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg      = await browser.new_page()

        print("Fetching subject list...")
        subjects = await get_subjects(pg)
        print(f"Found {len(subjects)} subjects\n")

        all_rows = []
        for i, (dept_name, url) in enumerate(subjects, 1):
            print(f"[{i:3d}/{len(subjects)}] {dept_name}...", end=" ", flush=True)
            try:
                html    = await load(pg, url)
                courses = parse_page(html, dept_name)
                all_rows.extend(courses)
                print(f"{len(courses)} courses")
            except Exception as e:
                print(f"ERROR — {e}")

        await browser.close()

        with open("vtech_courses.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_rows)

        print(f"\nDone! Saved {len(all_rows):,} courses to vtech_courses.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        asyncio.run(test())
    else:
        asyncio.run(main())
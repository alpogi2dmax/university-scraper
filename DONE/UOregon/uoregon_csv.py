"""
University of Oregon — Course Scraper to CSV
Catalog: https://catalog.uoregon.edu/courses/
System:  Courseleaf (JS-rendered — requires Playwright)

Setup (run once):
    pip install playwright beautifulsoup4
    playwright install chromium

Run:
    python3 scrape_uoregon.py          # full scrape
    python3 scrape_uoregon.py --test   # test CS only
Output:
    uoregon_courses.csv
"""

import asyncio
import re
import csv
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE      = "https://catalog.uoregon.edu"
INDEX_URL = f"{BASE}/courses/"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = (text.replace("\u00a0", " ").replace("\u200b", "")
                .replace("\u2019", "'").replace("\u2018", "'")
                .replace("\u201c", '"').replace("\u201d", '"')
                .replace("\u2013", "-").replace("\u2014", "-"))
    return re.sub(r"\s+", " ", text).strip()


def fix_case(name):
    name = name.title()
    name = re.sub(
        r'\b(I{1,3}|Iv|Vi{0,3}|Ix|Cs|It|Ai|Sql|Api|Html|Css|Ui|Ux|Us|Ii|Iii|Iv|Vi|Vii|Viii)\b',
        lambda m: m.group(0).upper(), name
    )
    return name


def extract_prereq_codes(text):
    # Match course codes like "CS 210", "ACTG 350", "BA 101Z", "MATH 251Z"
    codes = re.findall(r'\b([A-Z]{1,6}\s+\d+[A-Z0-9]*)\b', text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── Page parser ───────────────────────────────────────────────────────────────

TITLE_RE = re.compile(
    r'^([A-Z][A-Z0-9]+\s+\d+[A-Z0-9]*)[.\s]+(.+?)\.\s+[\d\-\.]+\+?\s*Credits?\.\s*$',
    re.IGNORECASE
)

# UO uses "Requisites:" as the label (not "Prerequisite:")
# Format: "Requisites: Prereq: ACTG 350." or "Requisites: Pre- or coreq: ..."
REQUISITE_RE = re.compile(r'Requisites?:\s*(?:Pre-?\s*or\s*coreq(?:uisites?)?:|Prereq(?:uisites?)?:)?\s*(.+)', re.IGNORECASE)

def parse_page(html, dept_name):
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    for block in soup.find_all("div", class_="courseblock"):
        title_tag = block.find("p", class_="courseblocktitle")
        if not title_tag:
            continue
        raw = clean(title_tag.get_text()).strip("*+^").strip()
        m = TITLE_RE.match(raw)
        if not m:
            continue

        course_code = clean(m.group(1))
        course_name = fix_case(clean(m.group(2)).strip("*+^").strip())

        # Full description text
        desc_tag  = block.find("p", class_="courseblockdesc")
        desc_text = clean(desc_tag.get_text()) if desc_tag else ""

        # Also grab courseblockextra paragraphs (sometimes prereqs live there)
        extra_texts = [clean(p.get_text()) for p in block.find_all("p", class_="courseblockextra")]

        # --- Extract prerequisites ---
        # UO format: "Requisites: Prereq: ACTG 350." at end of desc or in extra
        prerequisites = ""

        # Check extras first
        for extra in extra_texts:
            rm = REQUISITE_RE.search(extra)
            if rm:
                prereq_raw = rm.group(1).split(".")[0]
                prerequisites = extract_prereq_codes(prereq_raw)
                break

        # Then check description
        if not prerequisites:
            rm = REQUISITE_RE.search(desc_text)
            if rm:
                prereq_raw = rm.group(1).split(".")[0]
                prerequisites = extract_prereq_codes(prereq_raw)

        # --- Clean description ---
        # Remove "Requisites: ..." and everything after it
        description = re.split(r'Requisites?:', desc_text, flags=re.IGNORECASE)[0]
        # Remove "Additional Information: ..." noise
        description = re.split(r'Additional Information:', description, flags=re.IGNORECASE)[0]
        # Remove "Repeatable N times" trailing text
        description = re.sub(r'\.?\s*Repeatable\s+\d+\s+times.*$', '', description, flags=re.IGNORECASE)
        description = clean(description)

        courses.append({
            "School Name":   "University of Oregon",
            "Type":          "Public University",
            "Program Name":  dept_name,
            "Credential":    "",
            "Course Code":   course_code,
            "Course Name":   course_name,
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
    for a in soup.find_all("a", href=re.compile(r"/courses/crs-[^/]+/?$")):
        href = a["href"]
        txt  = clean(a.get_text())
        m = re.match(r'^(.+?)\s*\(([^)]+)\)\s*$', txt)
        dept_name = clean(m.group(1)) if m else txt
        url = (BASE + href if href.startswith("/") else href).rstrip("/") + "/"
        if url not in seen:
            seen.add(url)
            subjects.append((dept_name, url))
    return subjects


async def scrape():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg      = await browser.new_page()

        print("Fetching subject list...")
        subjects = await get_subjects(pg)
        print(f"Found {len(subjects)} subjects\n")

        all_rows = []
        for i, (dept_name, url) in enumerate(subjects):
            print(f"[{i+1}/{len(subjects)}] {dept_name}")
            try:
                html = await load(pg, url)
                rows = parse_page(html, dept_name)
                print(f"  → {len(rows)} courses")
                all_rows.extend(rows)
            except Exception as e:
                print(f"  ERROR: {e}")

        await browser.close()
        return all_rows


async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg      = await browser.new_page()

        print("Testing Accounting (prereq-heavy dept)...")
        html = await load(pg, f"{BASE}/courses/crs-actg/")
        rows = parse_page(html, "Accounting")
        print(f"  {len(rows)} courses parsed")
        print("\n  Sample with prereqs:")
        for r in [x for x in rows if x["Prerequisites"]][:5]:
            print(f"  {r['Course Code']:12s} | {r['Course Name'][:35]:35s}")
            print(f"               prereqs: {r['Prerequisites']}")
            print(f"               desc:    {r['Description'][:80]}")
        print("\n  Sample without prereqs:")
        for r in [x for x in rows if not x["Prerequisites"]][:3]:
            print(f"  {r['Course Code']:12s} | {r['Course Name'][:35]:35s}")
            print(f"               desc:    {r['Description'][:80]}")

        await browser.close()


if __name__ == "__main__":
    if "--test" in sys.argv:
        asyncio.run(test())
    else:
        all_rows = asyncio.run(scrape())
        with open("uoregon_courses.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"\nDone! Saved {len(all_rows)} courses to uoregon_courses.csv")
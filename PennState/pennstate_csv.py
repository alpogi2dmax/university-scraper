"""
Penn State University — Course Scraper to CSV
Catalog: https://bulletins.psu.edu/university-course-descriptions/undergraduate/
System:  Courseleaf CMS (JS-rendered via Playwright)

Setup (run once):
    pip install playwright beautifulsoup4
    playwright install chromium

Run:
    python3 pennstate_csv.py          # full scrape → pennstate_courses.csv
    python3 pennstate_csv.py --test   # test CMPSC only
"""

import asyncio
import re
import csv
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE      = "https://bulletins.psu.edu"
INDEX_URL = f"{BASE}/university-course-descriptions/undergraduate/"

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


def parse_title(raw):
    """'CMPSC 121: Introduction to Programming (3)' → ('CMPSC 121', 'Intro...')"""
    t = clean(raw)
    t = re.sub(r'\s*\(\w[\w\-\.]*\)\s*$', '', t).strip()
    m = re.match(r'^([A-Z][A-Z0-9\-_]+\s+\d+[A-Z0-9]*)\s*[:\u2013\-]\s*(.+)$', t, re.UNICODE)
    if m:
        return clean(m.group(1)), clean(m.group(2))
    return t, ""


def extract_prereqs(soup_block):
    """Extract prereq course codes from courseblockextra divs."""
    prereqs = []
    for extra in soup_block.find_all("div", class_="courseblockextra"):
        text = clean(extra.get_text())
        if re.search(r'(prerequisite|enforced prereq|concurrent)', text, re.I):
            codes = re.findall(r'\b([A-Z][A-Z0-9\-_]+\s+\d+[A-Z0-9]*)\b', text)
            prereqs.extend(codes)
    seen = set()
    result = []
    for c in prereqs:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_page(html, dept_name):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for block in soup.find_all("div", class_="courseblock"):
        # Title: use course_codetitle or courseblocktitle
        title_div = block.find("div", class_="course_codetitle")
        if title_div:
            code_div  = block.find("div", class_="course_code")
            name_div  = block.find("div", class_="course_title")
            course_code = clean(code_div.get_text()) if code_div else ""
            course_name = clean(name_div.get_text()) if name_div else ""
            # Strip "CMPSC 121: " prefix from name if present
            course_name = re.sub(r'^[A-Z][A-Z0-9\-_]+\s+\d+[A-Z0-9]*\s*[:\-]\s*', '', course_name)
        else:
            title_tag = block.find("p", class_="courseblocktitle") or block.find("div", class_="courseblocktitle")
            if not title_tag:
                continue
            course_code, course_name = parse_title(title_tag.get_text())

        if not course_code:
            continue

        # Description
        desc_div    = block.find("div", class_="courseblockdesc") or block.find("p", class_="courseblockdesc")
        description = clean(desc_div.get_text()) if desc_div else ""

        # Prerequisites from courseblockextra divs
        prerequisites = extract_prereqs(block)

        rows.append({
            "School Name":   "Pennsylvania State University",
            "Type":          "Public University",
            "Program Name":  dept_name,
            "Credential":    "",
            "Course Code":   course_code,
            "Course Name":   course_name,
            "Description":   description,
            "Prerequisites": prerequisites,
        })
    return rows


# ── Playwright scraper ────────────────────────────────────────────────────────

async def load_page(page, url):
    """Load URL and wait for courses to render."""
    await page.goto(url, wait_until="networkidle", timeout=30000)
    await asyncio.sleep(1.5)
    return await page.content()


async def get_subjects(page):
    html = await load_page(page, INDEX_URL)
    soup = BeautifulSoup(html, "html.parser")
    subjects = []
    for a in soup.find_all("a", href=re.compile(r"/undergraduate/[^/]+/?$")):
        href = a["href"]
        txt  = clean(a.get_text())
        m = re.match(r'^(.+?)\s*\(([^)]+)\)\s*$', txt)
        dept_name = clean(m.group(1)) if m else txt
        url = (BASE + href if href.startswith("/") else href).rstrip("/") + "/"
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
                html = await load_page(pg, url)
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
        print("Testing CMPSC...")
        html  = await load_page(pg, f"{BASE}/university-course-descriptions/undergraduate/cmpsc/")
        rows  = parse_page(html, "Computer Science")
        print(f"  {len(rows)} courses")
        for r in rows[:5]:
            print(f"  {r['Course Code']:15s} | {r['Course Name'][:40]:40s} | {r['Prerequisites'][:35]}")
        await browser.close()


if __name__ == "__main__":
    if "--test" in sys.argv:
        asyncio.run(test())
    else:
        all_rows = asyncio.run(scrape())
        with open("pennstate_courses.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"\nDone! Saved {len(all_rows)} courses to pennstate_courses.csv")
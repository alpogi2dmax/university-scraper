"""
University of Cincinnati — Course Scraper → CSV  (v6)
Catalog: https://classes.catalyst-services.uc.edu/browse/
System:  PeopleSoft accordion

Key insight from debug:
  - Course links use javascript:submitAction_win0(document.win0,'CRSE_NBR$N')
  - N is a sequential 0-based index across ALL expanded courses on page
  - Clicking navigates away (form POST) → go_back() → about:blank
  - Solution: for each subject, reload the catalog, navigate to tab,
    expand subject, then click CRSE_NBR$0, $1, $2... in sequence
  - After each detail page, reload + re-expand to get next index
  - Better: scrape ALL course indexes for a subject in one expansion,
    then reload+expand+click each one individually

Run:
    python3 scrape_uc_v6.py --test     # first 3 subjects
    python3 scrape_uc_v6.py            # full scrape
Output:
    uc_courses_v6.csv
"""

import asyncio
import csv
import re
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL = (
    "https://classes.catalyst-services.uc.edu"
    "/psc/psclass/EMPLOYEE/SA/c/COMMUNITY_ACCESS.SSS_BROWSE_CATLG.GBL"
)

OUTPUT      = "uc_courses_v6.csv"
SCHOOL_NAME = "University of Cincinnati"
SCHOOL_TYPE = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    text = re.sub(r"\b([A-Z]{2,6})(\d{3,4}[A-Z]?)\b", r"\1 \2", text)
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_course_detail(html, code):
    soup = BeautifulSoup(html, "html.parser")
    body = soup.body.get_text("\n", strip=True) if soup.body else ""

    description = ""
    prereqs     = ""

    desc_match = re.search(
        r"Description\s*\n(.+?)(?:\n(?:Return to|Help|Enrollment Requirement)|$)",
        body, re.DOTALL
    )
    if desc_match:
        raw_desc     = clean(desc_match.group(1))
        prereq_split = re.split(r"-\s*Prerequisite Definition:\s*", raw_desc, maxsplit=1)
        description  = clean(prereq_split[0])
        if len(prereq_split) > 1:
            prereqs = extract_prereq_codes(prereq_split[1], current_code=code)

    enroll_match = re.search(
        r"Enrollment Requirement\s*\n(.+?)\n(?:Description|Typically)",
        body, re.DOTALL
    )
    if enroll_match and not prereqs:
        prereqs = extract_prereq_codes(clean(enroll_match.group(1)))

    return description, prereqs


def parse_subjects_from_html(html):
    soup     = BeautifulSoup(html, "html.parser")
    subjects = []
    seen     = set()
    for a in soup.find_all("a"):
        text = clean(a.get_text())
        m    = re.match(r"^([A-Z]{2,8})\s+-\s+(?:[A-Z]{2,8}\s+)?(.+)$", text)
        if m:
            code = m.group(1)
            name = clean(m.group(2))
            if code not in seen:
                seen.add(code)
                subjects.append((code, name))
    return subjects


def get_course_indexes_from_html(html):
    """
    Extract (course_num, index) pairs from expanded subject HTML.
    Links look like: href="javascript:submitAction_win0(document.win0,'CRSE_NBR$5');"
    """
    soup    = BeautifulSoup(html, "html.parser")
    courses = []
    seen    = set()

    for a in soup.find_all("a", href=True):
        text = clean(a.get_text())
        href = a.get("href", "")
        # Match course number link text
        num_match = re.match(r"^\(?(\d{3,4}[A-Z]?)\)?$", text)
        # Match the index in href
        idx_match = re.search(r"CRSE_NBR\$(\d+)", href)

        if num_match and idx_match and text not in seen:
            seen.add(text)
            courses.append((num_match.group(1), int(idx_match.group(1))))

    return courses  # [(course_num, index), ...]


async def load_page(page, tab=None):
    """Load the catalog base URL and optionally navigate to a tab."""
    await page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
    await asyncio.sleep(1.5)
    if tab and tab != "A":
        links = await page.query_selector_all("a")
        for link in links:
            if clean(await link.inner_text()) == tab:
                await link.click()
                await page.wait_for_load_state("networkidle")
                await asyncio.sleep(1)
                break


async def expand_subject(page, subject_code):
    """Click subject link to expand its course list. Returns True if found."""
    links = await page.query_selector_all("a")
    for link in links:
        text = clean(await link.inner_text())
        if re.match(rf"^{re.escape(subject_code)}\s+-", text):
            await link.click()
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(1.5)
            return True
    return False


async def collect_all_subjects(page):
    """Walk A-Z and 0-9 tabs to collect all subjects."""
    all_subjects = []
    seen_codes   = set()

    html = await page.content()
    for code, name in parse_subjects_from_html(html):
        if code not in seen_codes:
            seen_codes.add(code)
            all_subjects.append((code, name))

    soup = BeautifulSoup(html, "html.parser")
    tabs = []
    for a in soup.find_all("a"):
        text = clean(a.get_text())
        if re.match(r"^[B-Z0-9]$", text):
            tabs.append(text)

    for tab in tabs:
        try:
            links = await page.query_selector_all("a")
            for link in links:
                if clean(await link.inner_text()) == tab:
                    await link.click()
                    await page.wait_for_load_state("networkidle")
                    await asyncio.sleep(0.8)
                    break
            html = await page.content()
            for code, name in parse_subjects_from_html(html):
                if code not in seen_codes:
                    seen_codes.add(code)
                    all_subjects.append((code, name))
        except Exception as e:
            print(f"  [tab {tab}] ERROR: {e}")

    return all_subjects


async def scrape_subject(page, subject_code, subject_name, tab):
    """
    For each course in the subject:
      1. Load page + navigate to tab
      2. Expand subject
      3. Get all (num, index) pairs
      4. For each index: reload + expand + click CRSE_NBR$N + scrape detail
    """
    courses = []

    # First pass: expand subject and get course index list
    await load_page(page, tab)
    expanded = await expand_subject(page, subject_code)
    if not expanded:
        return courses

    html          = await page.content()
    course_indexes = get_course_indexes_from_html(html)

    if not course_indexes:
        return courses

    # Second pass: for each course index, reload+expand+click+scrape
    for course_num, idx in course_indexes:
        try:
            await load_page(page, tab)
            await expand_subject(page, subject_code)

            # Click the course by its index using JavaScript
            await page.evaluate(f"submitAction_win0(document.win0, 'CRSE_NBR${idx}')")
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(1.2)

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            body = soup.body.get_text("\n", strip=True) if soup.body else ""

            if "Course Detail" not in body:
                continue

            # Parse title
            title_match = re.search(
                rf"{re.escape(subject_code)}\s+(\w+)\s+-\s+(.+)", body
            )
            if not title_match:
                continue

            actual_num  = title_match.group(1)
            course_name = clean(title_match.group(2).split("\n")[0])
            code        = f"{subject_code} {actual_num}"

            description, prereqs = parse_course_detail(html, code)

            courses.append({
                "School Name":   SCHOOL_NAME,
                "Type":          SCHOOL_TYPE,
                "Program Name":  subject_name,
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   course_name,
                "Description":   description,
                "Prerequisites": prereqs,
            })

        except Exception as e:
            print(f"    [CRSE_NBR${idx}] ERROR: {e}")

        await asyncio.sleep(0.3)

    return courses


async def run(test_mode=False):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        print("Loading UC PeopleSoft catalog...")
        await page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)
        print(f"Title: {await page.title()}")

        print("Collecting all subjects...")
        all_subjects = await collect_all_subjects(page)
        print(f"Found {len(all_subjects)} subjects total\n")

        if test_mode:
            all_subjects = all_subjects[:3]
            print(f"TEST MODE — scraping: {[s[0] for s in all_subjects]}\n")

        all_courses = []

        for i, (code, name) in enumerate(all_subjects, 1):
            tab = code[0] if re.match(r"[A-Z0-9]", code[0]) else "A"
            print(f"[{i:3d}/{len(all_subjects)}] {code} ({name})...", end=" ", flush=True)
            try:
                courses = await scrape_subject(page, code, name, tab)
                all_courses.extend(courses)
                print(f"{len(courses)} courses")

                if test_mode:
                    for c in courses[:3]:
                        print(f"    {c['Course Code']:14s} | {c['Course Name'][:50]}")
                        print(f"    desc:    {c['Description'][:80]}")
                        print(f"    prereqs: {c['Prerequisites'] or '-'}")

            except Exception as e:
                print(f"ERROR — {e}")
                await asyncio.sleep(2)

        await browser.close()

        if not test_mode:
            with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                writer.writerows(all_courses)
            print(f"\nDone! Saved {len(all_courses):,} courses → {OUTPUT}")
        else:
            print(f"\nTEST COMPLETE — {len(all_courses)} total courses")


if __name__ == "__main__":
    asyncio.run(run(test_mode="--test" in sys.argv))
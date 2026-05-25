"""
Lake Land College — Course Scraper → CSV
URL: https://www.lakelandcollege.edu/guided-pathways/find-course-descriptions/
System: WordPress + JS-rendered dropdown — requires Playwright

Strategy:
  1. Load the page
  2. For each subject in the dropdown, select it and wait for courses to render
  3. Parse course code, name, description, prerequisites from rendered HTML

Run:
    python3 scrape_lakeland.py --test    # first 3 subjects only
    python3 scrape_lakeland.py           # full scrape
Output:
    lakeland_courses.csv
"""

import asyncio
import csv
import re
import sys
import time
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

URL         = "https://www.lakelandcollege.edu/guided-pathways/find-course-descriptions/"
OUTPUT      = "lakeland_courses.csv"
SCHOOL_NAME = "Lake Land College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

# All subjects from the dropdown (hard-coded from the page source)
SUBJECTS = [
    "Adult Education", "Agriculture", "Allied Health", "Anthropology",
    "Applied Engineering Tech", "Applied Engineering Tech CBE",
    "Applied Technology", "Applied Technology CBE", "Art",
    "Associate Degree Nursing", "Automotive Technology", "Bio-Science",
    "Building Construction Tech", "Business", "Chemistry",
    "Civil Engineering Technology", "Commercial Drivers License",
    "Communication", "Computer Aided Drafting", "Computer Information Systems",
    "Computer Integrated Manuf", "Cosmetology", "Court Reporting",
    "Criminal Justice/Law Enforce", "Criminology Security Studies",
    "Dental Hygiene", "Early Childhood Education", "Earth Science",
    "Economics", "Education", "Electronic Engineering Tech",
    "Emergency Medical Services", "English", "Esthetics", "Foreign Language",
    "Geography", "Geospatial Information Systems", "Health Education",
    "Heat Vent Air Cond Refg", "History", "Horticulture", "Human Services",
    "Humanities", "Independent Study", "Industrial Maintenance",
    "Information Technology Train", "Intensive English Language",
    "John Deere Ag Tech", "Library", "Literature", "Machine Tool Technology",
    "Massage Therapy", "Mathematics", "Mechanical Electrical Tech",
    "Medical Assistant", "Medical Coding Specialist", "Music", "Philosophy",
    "Physical Education", "Physical Therapist Assistant", "Physics",
    "Political Science", "Practical Nursing", "Programmable Logic Contr CBE",
    "Programmable Logic Controllers", "Psychology", "Reading",
    "Short Term Study Abroad", "Social Science", "Sociology",
    "Strategies for Success", "Surgical Technology", "Technology",
    "Technology CBE", "Tutoring and Testing Center", "Welding",
]


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereq_codes(text):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,4}\s+\d{3,4}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_courses_html(html, subject_name):
    """Parse rendered course HTML for a subject."""
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    # Try common course block patterns
    # Lake Land likely uses divs or table rows per course
    # Look for elements containing course code patterns like "ACC 101" or "BUS 101"
    
    # Pattern 1: divs with course info
    blocks = soup.find_all(["div", "article", "section", "li"], class_=re.compile(r"course|desc", re.I))
    
    if not blocks:
        # Pattern 2: parse from plain text — find lines with course code pattern
        text = soup.get_text("\n")
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        
        code_pattern = re.compile(r"^([A-Z]{2,4}\s+\d{3,4}[A-Z]?)\s+(.+)$")
        i = 0
        while i < len(lines):
            m = code_pattern.match(lines[i])
            if m:
                code = m.group(1).strip()
                name = m.group(2).strip()
                # Collect description lines until next course code
                desc_lines = []
                prereq_text = ""
                i += 1
                while i < len(lines) and not code_pattern.match(lines[i]):
                    line = lines[i]
                    # Check for prereq label
                    pl = re.match(r"^(?:Prerequisite[s]?|Corequisite[s]?|Pre-?req[s]?):\s*(.+)", line, re.I)
                    if pl:
                        prereq_text = pl.group(1).strip()
                    else:
                        desc_lines.append(line)
                    i += 1
                
                description = clean(" ".join(desc_lines))
                prereqs = extract_prereq_codes(prereq_text)
                
                if code and name:
                    courses.append({
                        "School Name":   SCHOOL_NAME,
                        "Type":          SCHOOL_TYPE,
                        "Program Name":  subject_name,
                        "Credential":    "",
                        "Course Code":   code,
                        "Course Name":   name,
                        "Description":   description,
                        "Prerequisites": prereqs,
                    })
            else:
                i += 1
    
    return courses


def print_sample(rows, n=6):
    sample = [r for r in rows if r["Description"]][:n]
    if not sample:
        sample = rows[:n]
    print(f"\n{'─'*72}")
    print(f"  Sample ({len(sample)} courses):")
    print(f"{'─'*72}")
    for r in sample:
        print(f"  [{r['Course Code']}] {r['Course Name']}")
        print(f"    program:  {r['Program Name']}")
        print(f"    prereqs:  {r['Prerequisites'] or '—'}")
        print(f"    desc:     {r['Description'][:110] or '—'}")
        print()


async def scrape(test_mode=False, debug=False):
    subjects = SUBJECTS[:3] if test_mode else SUBJECTS
    label = "TEST MODE — first 3 subjects" if test_mode else f"{len(subjects)} subjects"
    print(f"Lake Land College Scraper — {label}\n")

    all_rows = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print("Loading page...")
        await page.goto(URL, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)

        # Find the subject dropdown
        select = await page.query_selector("select")
        if not select:
            print("ERROR: Could not find dropdown select element")
            await browser.close()
            return []

        total = len(subjects)
        for idx, subject in enumerate(subjects, 1):
            print(f"[{idx:3d}/{total}] {subject}", end=" ... ", flush=True)

            try:
                # Select the subject and trigger JS change event
                await page.select_option("select", label=subject)
                await page.evaluate("document.querySelector('select').dispatchEvent(new Event('change'))")
                await asyncio.sleep(3)

                # Also try clicking a submit button if present
                btn = await page.query_selector("button[type=submit], input[type=submit], button.search-btn, #search-btn")
                if btn:
                    await btn.click()
                    await asyncio.sleep(3)

                # Debug: always print a snippet after first subject to see structure
                if idx == 1:
                    full_text = await page.inner_text("body")
                    lines = [l.strip() for l in full_text.split("\n") if l.strip()]
                    # Find where course content starts (after the dropdown list)
                    start = 0
                    for i, line in enumerate(lines):
                        if "Welding" in line:  # last subject in dropdown
                            start = i + 1
                            break
                    print("\n  --- DEBUG: lines after dropdown ---")
                    for line in lines[start:start+50]:
                        print(f"  | {line[:120]}")
                    print("  ---\n")

                # Get the full page content after JS render
                html = await page.content()
                courses = parse_courses_html(html, subject)
                print(f"{len(courses)} courses")
                all_rows.extend(courses)

            except Exception as e:
                print(f"ERROR: {e}")

            await asyncio.sleep(0.8)

        await browser.close()

    return all_rows


async def main(test_mode=False, debug=False):
    rows = await scrape(test_mode, debug=debug)
    print(f"\nTotal: {len(rows)} courses")

    if test_mode:
        print_sample(rows)
        print("TEST COMPLETE — no CSV written.\nRun without --test to do the full scrape.")
    else:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
        print_sample(rows)


if __name__ == "__main__":
    asyncio.run(main(
        test_mode="--test" in sys.argv,
        debug="--debug" in sys.argv,
    ))
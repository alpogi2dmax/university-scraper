"""
Manhattan Area Technical College (MATC) — Course Scraper → CSV
Catalog: https://manhattantech.edu/course-search
System:  Drupal 10, plain paginated HTML table

NOTE: Detail pages have NO course descriptions — only scheduling metadata.
      All useful data is in the listing table. No detail fetching needed.

Table columns: Course Name | Section | Credit Hours | Start Date | End Date | Days | Time | Location | Division

Run:
    python3 scrape_manhattantech.py --test    # pages 0-1 only
    python3 scrape_manhattantech.py           # full scrape
Output:
    manhattantech_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://manhattantech.edu"
LIST_URL    = "https://manhattantech.edu/course-search"
OUTPUT      = "manhattantech_courses.csv"
SCHOOL_NAME = "Manhattan Area Technical College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})

# Subject prefix → program name (from dropdown on listing page)
PROGRAM_MAP = {
    "ACC": "Business",
    "AMT": "Automotive Technology",
    "BSC": "General Education",
    "BUS": "Business",
    "CHM": "General Education",
    "CIS": "Computer Support Specialist",
    "COM": "General Education",
    "CON": "Construction Technology",
    "CST": "Construction Technology",
    "DFT": "Drafting",
    "ECE": "Early Childhood Education",
    "ELE": "Electrical Technology",
    "ELP": "Electric Power and Distribution",
    "EMP": "Employability",
    "EMS": "General Education",
    "ENG": "General Education",
    "EPD": "Electric Power and Distribution",
    "HIS": "General Education",
    "HIT": "General Education",
    "HVA": "Heating, Ventilation, and Air Conditioning",
    "IMT": "Industrial Maintenance Technology",
    "MAT": "General Education",
    "MLT": "Medical Laboratory Technology",
    "NUR": "Associate Degree Nursing",
    "PHB": "Phlebotomy",
    "PLB": "Plumbing Technology",
    "PLN": "Practical Nursing",
    "PSY": "General Education",
    "SOC": "General Education",
    "WLD": "Welding Technology",
}


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def get_course_code(section_str):
    """'ACC 100 1B2T1' → 'ACC 100'"""
    m = re.match(r"([A-Z]{2,6}\s+\d{3,4}[A-Z]?)", section_str.strip())
    return clean(m.group(1)) if m else ""


def get_subject(section_str):
    """'ACC 100 1B2T1' → 'ACC'"""
    m = re.match(r"([A-Z]{2,6})", section_str.strip())
    return m.group(1) if m else ""


def get_last_page():
    r = SESSION.get(LIST_URL, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    last = soup.select_one("a[title='Go to last page'], li.pager__item--last a")
    if last:
        m = re.search(r"page=(\d+)", last.get("href", ""))
        if m:
            return int(m.group(1))
    pages = []
    for a in soup.select(".pager__item a"):
        m = re.search(r"page=(\d+)", a.get("href", ""))
        if m:
            pages.append(int(m.group(1)))
    return max(pages) if pages else 10


def scrape_all_pages(test_mode=False):
    last_page = get_last_page()
    if test_mode:
        last_page = min(last_page, 1)
        print(f"TEST MODE — pages 0-{last_page}")
    else:
        print(f"Total pages: 0-{last_page}")

    courses = {}  # code → row dict (dedupe by course code)

    for page_num in range(last_page + 1):
        print(f"  Page {page_num}/{last_page}...", end=" ", flush=True)
        r = SESSION.get(LIST_URL, params={"page": page_num}, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")

        rows = soup.select("table tbody tr")
        new  = 0
        for row in rows:
            cells = row.find_all("td")
            if len(cells) < 3:
                continue

            name    = clean(cells[0].get_text())
            section = clean(cells[1].get_text())   # e.g. "ACC 100 1B2T1"
            credits = clean(cells[2].get_text())   # e.g. "3"

            code = get_course_code(section)
            subj = get_subject(section)

            if not code:
                continue

            # Dedupe: skip if we already have this course code
            if code in courses:
                continue

            program = PROGRAM_MAP.get(subj, subj or "General Education")

            courses[code] = {
                "School Name":   SCHOOL_NAME,
                "Type":          SCHOOL_TYPE,
                "Program Name":  program,
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   name,
                "Description":   "",   # not available on this site
                "Prerequisites": "",   # not available on this site
            }
            new += 1

        print(f"{new} new (total {len(courses)})")
        time.sleep(0.4)

    return list(courses.values())


def main():
    test_mode = "--test" in sys.argv

    print(f"{'='*60}")
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {LIST_URL}")
    if test_mode:
        print("Mode:    TEST")
    print(f"{'='*60}\n")

    rows = scrape_all_pages(test_mode=test_mode)

    print(f"\n{'='*60}")
    print(f"Total: {len(rows)} unique courses")

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
    else:
        print("\nSample:")
        for r in rows[:10]:
            print(f"  {r['Course Code']:12s} | {r['Program Name'][:28]:28s} | {r['Course Name']}")


if __name__ == "__main__":
    main()
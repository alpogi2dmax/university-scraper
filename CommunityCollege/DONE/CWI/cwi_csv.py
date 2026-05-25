"""
College of Western Idaho — Course Scraper → CSV
Catalog: https://catalog.cwi.edu/course-descriptions/
System:  Acalog-style static HTML, one page per subject department

All courses for a subject are on a single page — no detail pages needed.
Each course block:
  **ACCT 201 Introduction to Financial Accounting**
  (3 Credits, Fall/Spring/Summer)
  Description text... PREREQ: ACCT 201. *(3 lecture hours, 0 lab hours, 3 credits)*

Run:
    python3 scrape_cwi.py --test    # first 5 subjects only
    python3 scrape_cwi.py           # full scrape
Output:
    cwi_courses.csv
"""

import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE        = "https://catalog.cwi.edu"
INDEX_URL   = f"{BASE}/course-descriptions/"
OUTPUT      = "cwi_courses.csv"
SCHOOL_NAME = "College of Western Idaho"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def get_soup(url, retries=3):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt + 1)
            else:
                raise


def extract_prereq_codes(text):
    """Extract course codes from prereq prose. e.g. 'PREREQ: ACCT 201 or BOOK 252' → 'ACCT 201, BOOK 252'"""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d+\w*)\b", text)
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    """Parse the index page and return list of (subject_name, url) tuples."""
    soup = get_soup(INDEX_URL)
    subjects = []
    seen = set()
    for a in soup.select("a[href*='/course-descriptions/']"):
        href = a.get("href", "")
        # Subject pages: /course-descriptions/acct/ — exactly 3 path segments
        if re.match(r"^/course-descriptions/[a-z0-9\-]+/$", href):
            full_url = BASE + href
            if full_url in seen:
                continue
            seen.add(full_url)
            text = clean(a.get_text())
            # "Accounting (ACCT)" → subject_name = "Accounting"
            name = re.sub(r"\s*\([^)]+\)\s*$", "", text).strip()
            if name:
                subjects.append((name, full_url))
    return subjects


def parse_subject_page(url, subject_name):
    """Parse all courses from a subject page using plain text extraction."""
    try:
        r = SESSION.get(url, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        print(f"\n  ERROR: {e}")
        return []

    courses = []

    # Remove nav, header, footer, sidebar noise
    for tag in soup.select("nav, header, footer, .nav, #sidebar, script, style"):
        tag.decompose()

    # Get plain text of the main content — preserve newlines
    # CWI uses <p> tags with <strong> for course headers
    # Extract text preserving paragraph breaks
    text = soup.get_text("\n")

    # Each course block looks like (in plain text):
    #   ACCT 201 Introduction to Financial Accounting
    #   (3 Credits, Fall/Spring/Summer)
    #   Description text... PREREQ: ACCT 201. (3 lecture hours, 0 lab hours, 3 credits)
    #
    # Split on lines that start with a course code pattern
    lines = text.split("\n")

    # Find lines that are course headers: "ACCT 201 Introduction to Financial Accounting"
    course_header_pattern = re.compile(r"^([A-Z]{2,6}\s+\d+\w*)\s+(.+)$")
    # Credits line pattern: "(3 Credits, Fall/Spring)"
    credits_pattern = re.compile(r"^\(\d+[\-\d]*\s+Credits?", re.IGNORECASE)
    # Footer pattern to strip: "(3 lecture hours, 0 lab hours, 3 credits)"
    footer_pattern = re.compile(r"\*?\s*\(\d+\s+lecture hours.*?credits?\s*\)\s*\*?", re.IGNORECASE)

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = course_header_pattern.match(line)
        if m:
            code = m.group(1).strip()
            name = m.group(2).strip()

            # Collect body lines until next course header or end
            body_lines = []
            i += 1
            while i < len(lines):
                next_line = lines[i].strip()
                # Stop at next course header
                if course_header_pattern.match(next_line):
                    break
                # Skip credits/semester line
                if credits_pattern.match(next_line):
                    i += 1
                    continue
                if next_line:
                    body_lines.append(next_line)
                i += 1

            full_text = " ".join(body_lines)
            # Strip lecture-hours footer
            full_text = footer_pattern.sub("", full_text).strip()

            # Extract prereqs
            prereq_text = ""
            prereq_match = re.search(
                r"(?:PREREQ|COREQ|PRE/COREQ|PRE-?/COREQ):\s*(.+?)(?:\.\s|$)",
                full_text, re.IGNORECASE
            )
            if prereq_match:
                prereq_text = prereq_match.group(1).strip()
                full_text = (full_text[:prereq_match.start()] + " " + full_text[prereq_match.end():]).strip()

            # Clean up PERM flags from description
            full_text = re.sub(r"\bor\s+PERM/\w+\.?", "", full_text)
            full_text = re.sub(r"\bPERM/\w+\.?", "", full_text)
            description = clean(full_text).strip(".")

            prereqs = extract_prereq_codes(prereq_text)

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


def print_sample(rows, n=8):
    sample = [r for r in rows if r["Description"]][:n]
    if not sample:
        sample = rows[:n]
    print(f"\n{'─'*72}")
    print(f"  Sample ({len(sample)} courses with descriptions):")
    print(f"{'─'*72}")
    for r in sample:
        print(f"  [{r['Course Code']}] {r['Course Name']}")
        print(f"    program:  {r['Program Name']}")
        print(f"    prereqs:  {r['Prerequisites'] or '—'}")
        print(f"    desc:     {r['Description'][:110]}")
        print()


def main(test_mode=False):
    print(f"College of Western Idaho Scraper — {'TEST MODE — first 5 subjects' if test_mode else 'full scrape'}\n")

    print("Fetching subject list...", end=" ", flush=True)
    subjects = get_subject_links()
    print(f"{len(subjects)} subjects found")

    if test_mode:
        subjects = subjects[:5]

    all_rows = []
    total = len(subjects)
    for idx, (name, url) in enumerate(subjects, 1):
        print(f"[{idx:3d}/{total}] {name}", end=" ... ", flush=True)
        courses = parse_subject_page(url, name)
        print(f"{len(courses)} courses")
        all_rows.extend(courses)
        time.sleep(0.6)

    print(f"\nTotal: {len(all_rows)} courses")

    if test_mode:
        print_sample(all_rows)
        print("TEST COMPLETE — no CSV written.\nRun without --test to do the full scrape.")
    else:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"Saved → {OUTPUT}")
        print_sample(all_rows)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)
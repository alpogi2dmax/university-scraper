"""
Oregon State University — Course Scraper to CSV
Catalog: https://catalog.oregonstate.edu/courses/
System:  Courseleaf (server-rendered HTML — no JS needed)

Course structure per subject page:
  h2 tags: "CS 161, INTRODUCTION TO COMPUTER SCIENCE I, 4 Credits"
  Followed by p tags for description, prerequisites, etc.

Run:
    pip install requests beautifulsoup4
    python3 scrape_oregonstate.py
Output:
    oregonstate_courses.csv
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE      = "https://catalog.oregonstate.edu"
INDEX_URL = f"{BASE}/courses/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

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


def extract_prereq_codes(text):
    """Extract course codes like 'CS 161', 'MTH 112Z' from prereq text."""
    codes = re.findall(r'\b([A-Z]{1,6}\s+\d+[A-Z0-9]*)\b', text)
    seen = set()
    result = []
    for c in [clean(x) for x in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── Subject index ─────────────────────────────────────────────────────────────

def get_subjects():
    resp = SESSION.get(INDEX_URL, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    subjects = []
    # All links matching /courses/SLUG/
    for a in soup.find_all("a", href=re.compile(r"/courses/[^/]+/?$")):
        href = a["href"]
        txt  = clean(a.get_text())
        # "Computer Science (CS)" → dept_name, code
        m = re.match(r'^(.+?)\s*\(([^)]+)\)\s*$', txt)
        if m:
            dept_name = clean(m.group(1))
        else:
            dept_name = txt
        url = (BASE + href if href.startswith("/") else href).rstrip("/") + "/"
        subjects.append((dept_name, url))
    return subjects


# ── Subject page parser ───────────────────────────────────────────────────────

# Title pattern: "CS 161, INTRODUCTION TO COMPUTER SCIENCE I, 4 Credits"
# Also handles: "CS LDEA, LOWER DIVISION ED ABROAD, 0-16 Credits" (skip)
TITLE_RE = re.compile(
    r'^([A-Z][A-Z0-9\s\-]+?)\s*,\s*([^,]+?)\s*,\s*[\d\-\.]+\+?\s*(?:to\s+[\d]+\s+)?Credits?\s*$',
    re.IGNORECASE
)

def scrape_subject(dept_name, url):
    try:
        resp = SESSION.get(url, timeout=20)
        if resp.status_code != 200:
            print(f"  HTTP {resp.status_code}")
            return []
    except Exception as e:
        print(f"  ERROR: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # Find the main content area
    content = soup.find("div", id="contentarea") or soup.find("div", id="content") or soup.find("main")
    if not content:
        content = soup

    courses = []
    # Walk h2 tags — each is a course title
    for h2 in content.find_all("h2"):
        raw = clean(h2.get_text())
        # Strip bold markers and asterisks/plus signs from title
        raw = raw.strip("*+^").strip()

        m = TITLE_RE.match(raw)
        if not m:
            continue

        course_code = clean(m.group(1))
        course_name = clean(m.group(2)).title()
        # Strip Bacc Core (*), Core Ed (+), WIC (^) markers from name
        course_name = re.sub(r'^[\*\+\^]+\s*', '', course_name).strip()
        # Fix Roman numerals and common acronyms mangled by title()
        course_name = re.sub(
            r'\b(I{1,3}|Iv|Vi{0,3}|Ix|Xi{0,3}|Xiv|Xv|Cs|It|Ai|Sql|Api|Html|Css|Ui|Ux|Us|Ii|Iii)\b',
            lambda m: m.group(0).upper(), course_name
        )

        # Skip Ed Abroad placeholders (LDEA, UDEA, etc.)
        if re.search(r'\b(LDEA|UDEA|ED ABROAD)\b', course_code + " " + course_name, re.I):
            continue

        # Collect following siblings until next h2
        description  = ""
        prerequisites = ""
        sibling = h2.find_next_sibling()
        while sibling and sibling.name != "h2":
            text = clean(sibling.get_text())
            if sibling.name in ("p", "div"):
                # Prerequisite line
                if re.match(r'^\*?Prerequisite', text, re.I):
                    prereq_text = re.sub(r'^\*?Prerequisite[s]?:\s*', '', text, flags=re.I)
                    prerequisites = extract_prereq_codes(prereq_text)
                # Description: skip attribute/equivalent/repeatability/available lines
                elif not re.match(
                    r'^\*?(Attributes?|Equivalent to|This course is repeatable|Available via|Corequisite|Recommended)',
                    text, re.I
                ) and text:
                    if not description:
                        description = text
            sibling = sibling.find_next_sibling()

        courses.append({
            "School Name":   "Oregon State University",
            "Type":          "Public University",
            "Program Name":  dept_name,
            "Credential":    "",
            "Course Code":   course_code,
            "Course Name":   course_name,
            "Description":   description,
            "Prerequisites": prerequisites,
        })

    return courses


# ── Test ──────────────────────────────────────────────────────────────────────

def test():
    print("Testing CS (Computer Science)...")
    courses = scrape_subject("Computer Science", f"{BASE}/courses/cs/")
    print(f"  {len(courses)} courses")
    for c in [x for x in courses if x["Prerequisites"]][:4]:
        print(f"  {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | {c['Prerequisites'][:40]}")
    for c in [x for x in courses if not x["Prerequisites"]][:2]:
        print(f"  {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | (none)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Fetching subject list...")
    subjects = get_subjects()
    print(f"Found {len(subjects)} subjects\n")

    all_rows = []
    for i, (dept_name, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] {dept_name}")
        courses = scrape_subject(dept_name, url)
        print(f"  → {len(courses)} courses")
        all_rows.extend(courses)
        time.sleep(0.4)

    with open("oregonstate_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nDone! Saved {len(all_rows)} courses to oregonstate_courses.csv")


if __name__ == "__main__":
    # test()
    main()
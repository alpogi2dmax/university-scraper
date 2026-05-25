"""
University of Alaska Anchorage — Course Scraper → CSV
Catalog: https://catalog.uaa.alaska.edu/coursedescriptions/
System:  Custom static HTML — one page per subject

Structure per subject page:
  - h1: "Subject Name (CODE)"
  - Each course: courseblock div or similar with code, title, credits, description, prereqs

Run:
    python3 scrape_uaa.py --test    # first 3 subjects only
    python3 scrape_uaa.py           # full scrape
Output:
    uaa_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.uaa.alaska.edu"
INDEX_URL   = "https://catalog.uaa.alaska.edu/coursedescriptions/"
OUTPUT      = "uaa_courses.csv"
SCHOOL_NAME = "University of Alaska Anchorage"
SCHOOL_TYPE = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def get_subjects():
    """Parse index page for all (subject_name, slug) pairs."""
    resp     = SESSION.get(INDEX_URL, timeout=30)
    soup     = BeautifulSoup(resp.text, "html.parser")
    subjects = []
    seen     = set()

    # Subject links are in the nav: /coursedescriptions/SLUG/
    for a in soup.find_all("a", href=True):
        href = a["href"]
        m    = re.match(r"^/coursedescriptions/([^/]+)/?$", href)
        if m:
            slug = m.group(1)
            name = clean(a.get_text())
            # Strip the "(CODE)" suffix to get clean program name
            name_clean = re.sub(r"\s*\([A-Z]{1,8}\)\s*$", "", name).strip()
            if slug and slug not in seen and name_clean:
                seen.add(slug)
                subjects.append((name_clean, slug))

    return subjects


def extract_prereqs(text):
    """Extract prerequisite course codes from text."""
    if not text:
        return ""
    # Look for "Prerequisite(s):" label
    m = re.split(r"\bPrerequisite[s]?\s*:", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_raw = m[1]
        # Stop at next label or sentence boundary
        prereq_raw = re.split(r"\.\s+[A-Z]|\bCorequisite|\bNote:|\bRegistration", prereq_raw)[0]
        # Extract course codes like "ACCT A201" or "MATH A272"
        codes = re.findall(r"\b([A-Z]{2,6}\s+[A-Z]?\d{3,4}[A-Z]?)\b", prereq_raw)
        if codes:
            return ", ".join([clean(c) for c in codes])
        return clean(prereq_raw[:200])
    return ""


def scrape_subject_page(subject_name, slug):
    """Fetch one subject page and return list of course dicts."""
    url  = f"{BASE_URL}/coursedescriptions/{slug}/"
    resp = SESSION.get(url, timeout=30)
    if resp.status_code != 200:
        return []

    soup    = BeautifulSoup(resp.text, "html.parser")
    courses = []

    # UAA uses courseblock divs similar to other Courseleaf catalogs
    # Find the main content area
    main = soup.select_one("#contentarea, .main-content, main, #content")
    if not main:
        main = soup.body

    # Try courseblock divs first
    blocks = main.select("div.courseblock") if main else []

    if blocks:
        for block in blocks:
            # Course title line: "ACCT A101 Introduction to Accounting I (3 Credits)"
            title_el = block.select_one("p.courseblocktitle, .courseblock-title, h2, h3")
            desc_el  = block.select_one("p.courseblockdesc, .courseblock-desc")

            if not title_el:
                continue

            title_text = clean(title_el.get_text())

            # Parse: "ACCT A201 Intermediate Accounting I 3 Credits"
            m = re.match(
                r"([A-Z]{2,8})\s+([A-Z]?\d{3,4}[A-Z]?)\s+(.+?)\s+\(?\d+(?:\.\d+)?\s+Credits?\)?",
                title_text, re.IGNORECASE
            )
            if not m:
                # Try without credits
                m = re.match(r"([A-Z]{2,8})\s+([A-Z]?\d{3,4}[A-Z]?)\s+(.+)", title_text)
            if not m:
                continue

            subj_code   = m.group(1)
            course_num  = m.group(2)
            course_name = clean(m.group(3).rstrip("."))
            # Remove trailing credit info from name
            course_name = re.sub(r"\s+\(?\d+(?:\.\d+)?\s+Credits?\)?$", "", course_name, flags=re.IGNORECASE).strip()
            code        = f"{subj_code} {course_num}"

            description = clean(desc_el.get_text()) if desc_el else ""
            prereqs     = extract_prereqs(description)
            if prereqs:
                description = re.split(r"\bPrerequisite[s]?\s*:", description, maxsplit=1, flags=re.IGNORECASE)[0]
                description = clean(description)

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

    else:
        # Fallback: parse from raw text structure
        # UAA catalog uses: courseblock p tags with specific classes or patterns
        # Try finding course entries by pattern in text blocks
        content_text = main.get_text("\n") if main else ""

        # Pattern: "SUBJ A###  Course Name  N Credits"
        pattern = re.compile(
            r"([A-Z]{2,8})\s+([A-Z]?\d{3,4}[A-Z]?)\s{2,}(.+?)\s+\d+(?:\.\d+)?\s+Credits?",
            re.MULTILINE
        )
        for m in pattern.finditer(content_text):
            subj_code   = m.group(1)
            course_num  = m.group(2)
            course_name = clean(m.group(3))
            code        = f"{subj_code} {course_num}"

            courses.append({
                "School Name":   SCHOOL_NAME,
                "Type":          SCHOOL_TYPE,
                "Program Name":  subject_name,
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   course_name,
                "Description":   "",
                "Prerequisites": "",
            })

    return courses


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Catalog: {INDEX_URL}\n")

    subjects = get_subjects()
    print(f"Found {len(subjects)} subjects\n")

    if test_mode:
        subjects = subjects[:3]
        print(f"TEST MODE — scraping: {[s[1] for s in subjects]}\n")

    all_courses = []

    for i, (name, slug) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {slug:20s} ({name})...", end=" ", flush=True)
        try:
            courses = scrape_subject_page(name, slug)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")

            if test_mode and courses:
                for c in courses[:3]:
                    print(f"    {c['Course Code']:14s} | {c['Course Name'][:50]}")
                    print(f"    desc:    {c['Description'][:80]}")
                    print(f"    prereqs: {c['Prerequisites'] or '-'}")

        except Exception as e:
            print(f"ERROR — {e}")

        time.sleep(0.4)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\nDone! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)
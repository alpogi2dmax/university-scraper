"""
University of North Dakota — Course Scraper → CSV
Catalog: https://und-public.courseleaf.com/undergraduateacademicinformation/departmentalcoursesprograms/
System:  Courseleaf static HTML (plain requests, no JS needed)

Run:
    python3 scrape_und.py --test    # first 3 subjects only
    python3 scrape_und.py           # full scrape
Output:
    und_courses.csv
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time
import sys

BASE      = "https://und-public.courseleaf.com"
INDEX_URL = f"{BASE}/undergraduateacademicinformation/departmentalcoursesprograms/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


def clean(text):
    if not text:
        return ""
    text = text.replace("\u200b", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    """Scrape department links from the index page."""
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen     = set()

    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        # Match dept pages: /undergraduateacademicinformation/departmentalcoursesprograms/<slug>/
        if not re.match(
            r"^/undergraduateacademicinformation/departmentalcoursesprograms/[a-z0-9_-]+/?$",
            href
        ):
            continue
        full_url  = BASE + href.rstrip("/") + "/"
        name_text = clean(a.get_text())

        # Strip subject code in parens: "Accountancy (ACCT)" → "Accountancy"
        name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
        if not name or full_url in seen:
            continue
        seen.add(full_url)
        subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    """Scrape all courses from a department page."""
    for attempt in range(3):
        try:
            resp = SESSION.get(url, timeout=30)
            break
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep((attempt + 1) * 2)

    soup    = BeautifulSoup(resp.text, "html.parser")
    courses = []
    seen    = set()

    for block in soup.find_all("div", class_="courseblock"):
        # Title: "ACCT 160. Intro to Accounting Careers.  1-3 Credits."
        title_el = block.find("p", class_="courseblocktitle")
        if not title_el:
            continue

        title_text = clean(title_el.get_text())
        m = re.match(
            r"^([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\.\s+(.+?)\.\s+[\d\-\.]+\+?\s*Credits?\.",
            title_text,
            re.IGNORECASE
        )
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2))

        if code in seen:
            continue
        seen.add(code)

        # Description + prereqs — UND puts prereqs inline in courseblockdesc
        desc_el   = block.find("p", class_="courseblockdesc")
        full_desc = clean(desc_el.get_text()) if desc_el else ""

        # Extract prereq codes from bubblelink anchors first (most reliable)
        prereqs = ""
        if desc_el:
            anchors = desc_el.find_all("a", class_="bubblelink")
            if anchors:
                codes = []
                seen_codes = set()
                for a in anchors:
                    c = clean(a.get("title", "") or a.get_text())
                    if c and c not in seen_codes:
                        seen_codes.add(c)
                        codes.append(c)
                prereqs = ", ".join(codes)

        # Fall back to regex if no bubblelinks
        if not prereqs:
            prereq_match = re.search(
                r"[Pp]re(?:requisite)?s?(?:\s+or\s+[Cc]orequisite)?s?\s*:?\s*(.+?)(?:\.\s+[A-Z]|$)",
                full_desc
            )
            if prereq_match:
                prereqs = extract_prereq_codes(prereq_match.group(1), current_code=code)

        # Clean description — remove prereq sentence and trailing offered terms
        description = full_desc
        for pattern in [
            r"\s*[Pp]re(?:requisite)?s?(?:\s+or\s+[Cc]orequisite)?s?\s*:?.+?(?=\.|$)",
            r"\s*[Cc]orequisite\s*:?.+?(?=\.|$)",
            r"\s+[FSU][,FSU]*\.?\s*$",   # "F,S." or "F." semester offered
        ]:
            description = re.sub(pattern, "", description).strip()
        description = clean(description)

        courses.append({
            "School Name":   "University of North Dakota",
            "Type":          "Public University",
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   description,
            "Prerequisites": prereqs,
        })

    return courses


def test():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects — testing first 3\n")

    for name, url in subjects[:3]:
        print(f"Subject: {name}  ({url})")
        courses = scrape_subject(name, url)
        print(f"  {len(courses)} courses")
        for c in courses[:4]:
            print(f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s}")
            print(f"               desc:    {c['Description'][:80]}")
            print(f"               prereqs: {c['Prerequisites'] or '-'}")
        print()
        time.sleep(0.5)


def main():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects\n")

    all_courses = []

    for i, (name, url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {name}...", end=" ", flush=True)
        try:
            courses = scrape_subject(name, url)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
            time.sleep(0.4)
        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(1)

    with open("und_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses):,} courses to und_courses.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()
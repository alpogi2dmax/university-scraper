"""
West Virginia University — Course Catalog Scraper
Catalog: http://catalog.wvu.edu/undergraduate/courses/
System:  Courseleaf single-page catalog (plain requests, no JS)
Output:  wvu_courses.csv

All courses are on ONE page in alphabetical order by subject.
Structure per course:
  <p><strong>A&VS 105. Professional Orientation. 2 Hours.</strong></p>
  <p>PR: Freshman standing or consent. Orientation to WVU and the academic programs...

  or inline:
  <strong>CS 101. Introduction to CS. 3 Hours.</strong>
  Description text. PR: MATH 155.

Format:
  - Title bold: "CODE NNN. Course Name. N Hours."
  - Description follows immediately in next paragraph(s)
  - Prerequisites labeled "PR:" inline in the description paragraph
    or at the end of the description

Note: "A&VS" and other codes with & or special chars are valid WVU subject codes.

Run:
    pip install requests beautifulsoup4
    python3 scrape_wvu.py test     # first 50 courses
    python3 scrape_wvu.py          # full run
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE      = "http://catalog.wvu.edu"
COURSE_URL = f"{BASE}/undergraduate/courses/"
OUTPUT    = "wvu_courses.csv"

SCHOOL_NAME = "West Virginia University"
SCHOOL_TYPE = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

# WVU course code: letters (may include &, /) + space + digits + optional letters
# Examples: "A&VS 105", "CS 101", "MATH 155", "A&VS 251L", "EE/CPDG 490"
CODE_RE = re.compile(
    r"^([A-Z][A-Z&/]{0,6}\s+\d{3}[A-Z]?)\.\s+(.+?)\.\s+[\d,\-–\s]+Hours?\.$",
    re.IGNORECASE,
)

# Simpler fallback
CODE_RE2 = re.compile(
    r"^([A-Z][A-Z&/]{0,6}\s+\d{3}[A-Z]?)\.\s+(.+)",
    re.IGNORECASE,
)


def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def get_subject(code: str) -> str:
    """Extract subject from code: 'A&VS 105' → 'A&VS', 'CS 101' → 'CS'"""
    parts = code.split()
    return parts[0] if parts else ""


def extract_prereqs(text: str) -> str:
    """
    WVU prereq codes: "A&VS 251", "MATH 155", "CS 101L"
    The PR: label appears inline in descriptions.
    """
    if not text:
        return ""
    # Stop at non-code content
    for stop in ["or consent", "or permission", "Corequisite", "Note:", "Note "]:
        lower = text.lower()
        if stop.lower() in lower:
            idx = lower.index(stop.lower())
            text = text[:idx]
    codes = re.findall(r"\b([A-Z][A-Z&/]{0,5}\s+\d{3}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def scrape_courses() -> list[dict]:
    """
    Fetch the single WVU undergraduate courses page and parse all courses.

    Each course is a bold heading followed by description paragraphs.
    The bold heading format: "CODE NNN. Course Name. N Hours."
    Prerequisites are embedded in the description: "PR: CODE NNN or consent."
    """
    resp = SESSION.get(COURSE_URL, timeout=60)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # Find the main content area
    content = (
        soup.select_one("div#textcontainer")
        or soup.select_one("div.page-content")
        or soup.find("main")
        or soup.body
    )

    courses: list[dict] = []
    seen_codes: set[str] = set()

    # Strategy: find all <strong> tags that look like course titles
    # Then collect following sibling text as description
    all_elements = content.find_all(["p", "h2", "h3", "h4", "strong", "a"]) if content else []

    # Better: iterate over all <p> elements; a course starts when its <strong>
    # child matches the course code pattern
    all_p = content.find_all("p") if content else []

    i = 0
    while i < len(all_p):
        p = all_p[i]
        strong = p.find("strong")
        if not strong:
            i += 1
            continue

        title_text = clean(strong.get_text())

        # Try to match: "CODE NNN. Title. N Hours."
        m = CODE_RE.match(title_text)
        if not m:
            # Try looser match: "CODE NNN. rest..."
            m2 = CODE_RE2.match(title_text)
            if not m2:
                i += 1
                continue
            code_raw = clean(m2.group(1))
            rest     = clean(m2.group(2))
            # Extract name: everything before the last period + hours
            name_m = re.match(r"^(.+?)\.\s+[\d,\-–\s]+Hours?\.$", rest, re.IGNORECASE)
            if name_m:
                name = clean(name_m.group(1))
            else:
                name = rest.split(".")[0].strip()
        else:
            code_raw = clean(m.group(1))
            name     = clean(m.group(2))

        # Validate: code must have letters + space + 3 digits
        if not re.match(r"^[A-Z][A-Z&/]{0,6}\s+\d{3}", code_raw):
            i += 1
            continue

        primary_code = code_raw
        if primary_code in seen_codes:
            i += 1
            continue
        seen_codes.add(primary_code)

        subject = get_subject(primary_code)

        # Collect description: text in THIS paragraph after the strong tag,
        # plus the next paragraph(s) until we hit another course title
        p_text = clean(p.get_text(" ").replace(strong.get_text(), "", 1))

        desc_parts = [p_text] if p_text and len(p_text) > 3 else []

        j = i + 1
        while j < len(all_p):
            nxt = all_p[j]
            nxt_strong = nxt.find("strong")
            if nxt_strong:
                nxt_title = clean(nxt_strong.get_text())
                if CODE_RE2.match(nxt_title) and re.match(
                    r"^[A-Z][A-Z&/]{0,6}\s+\d{3}", nxt_title
                ):
                    break  # next course starts
            nxt_text = clean(nxt.get_text(" "))
            if nxt_text:
                desc_parts.append(nxt_text)
            j += 1

        full_text = " ".join(desc_parts)
        full_text = clean(full_text)

        # Split off PR: prerequisite from description.
        # PR: can appear at START ("PR: prereq. Description...")
        # or at END ("Description text. PR: prereq.")
        description = full_text
        prereqs     = ""

        if "PR:" in full_text:
            before, _, after = full_text.partition("PR:")
            before = clean(before)
            # Find where PR clause ends: first ". " followed by uppercase+lowercase
            # (indicating a new description sentence, not a course code continuation)
            m = re.search(r"\. \s*([A-Z][a-z])", after)
            if m:
                prereq_raw  = after[:m.start() + 1]
                desc_after  = clean(after[m.start() + 2:])
                description = (before + " " + desc_after).strip() if before else desc_after
            else:
                prereq_raw  = after
                description = before
            prereqs = extract_prereqs(prereq_raw)
        elif "Prerequisite:" in full_text or "Prerequisites:" in full_text:
            for label in ["Prerequisites:", "Prerequisite:"]:
                if label in full_text:
                    before, _, after = full_text.partition(label)
                    description = clean(before)
                    prereqs = extract_prereqs(after.split(".")[0])
                    break

        description = clean(description)

        # Clean description
        description = clean(description)

        if primary_code and name:
            courses.append({
                "School Name":   SCHOOL_NAME,
                "Type":          SCHOOL_TYPE,
                "Program Name":  subject,
                "Credential":    "",
                "Course Code":   primary_code,
                "Course Name":   name,
                "Description":   description,
                "Prerequisites": prereqs,
            })

        i = j  # skip to after the description paragraphs we consumed

    return courses


def main(test_mode: bool = False) -> None:
    print(f"Fetching {COURSE_URL}...")
    courses = scrape_courses()
    print(f"Found {len(courses)} courses total")

    if test_mode:
        courses = courses[:50]
        print(f"TEST MODE — first {len(courses)} courses\n")
        for c in courses[:10]:
            print(
                f"  {c['Course Code']:15s} | {c['Course Name'][:40]:40s} | "
                f"prereqs: {c['Prerequisites'][:40] or '-'}"
            )
            print(f"  {'':15s}   desc: {c['Description'][:70] or '(empty)'}")
        print(f"\nTEST COMPLETE — {len(courses)} courses (not saved)")
        return

    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(courses)
    print(f"\n✅  Done! Saved {len(courses):,} courses → {OUTPUT}")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
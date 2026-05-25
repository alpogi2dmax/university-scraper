"""
University of Nevada, Reno — Course Catalog Scraper
Catalog: https://catalog.unr.edu/
System:  Acalog (Modern Campus Catalog) — plain requests, no JS
Output:  unr_courses.csv

UNR course pages do NOT use div.block_content.
Description is plain text in the page body after <hr> following h1.

Run:
    python3 scrape_unr.py test
    python3 scrape_unr.py
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE       = "https://catalog.unr.edu"
CATOID     = "58"
NAVOID     = "120326"
LIST_URL   = f"{BASE}/content.php"
COURSE_URL = f"{BASE}/preview_course_nopop.php"
OUTPUT     = "unr_courses.csv"

SCHOOL_NAME = "University of Nevada, Reno"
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


def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    # Stop before non-course conditions
    for stop in ["ACT ", "SAT ", "GPA ", "grade of", "permission",
                 "instructor", "advisor", "department"]:
        if stop.lower() in text.lower():
            idx = text.lower().index(stop.lower())
            text = text[:idx]
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3,4}[A-Z]{0,2})\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_all_course_ids() -> list[tuple[str, str]]:
    courses: list[tuple[str, str]] = []
    page = 1
    while True:
        params = {
            "catoid":              CATOID,
            "navoid":              NAVOID,
            "filter[item_type]":   "3",
            "filter[only_active]": "1",
            "filter[3]":           "1",
            "filter[cpage]":       str(page),
            "expand":              "1",
        }
        resp = SESSION.get(LIST_URL, params=params, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        found = 0
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            m = re.search(r"preview_course_nopop\.php\?catoid=\d+&coid=(\d+)", href)
            if m:
                coid  = m.group(1)
                title = clean(a.get_text())
                if title and coid:
                    courses.append((title, coid))
                    found += 1

        print(f"  Page {page}: {found} courses", flush=True)
        if found == 0:
            break
        page += 1
        time.sleep(0.4)

    return courses


def fetch_course(coid: str) -> dict | None:
    """
    UNR Acalog page structure:
      <h1 id="course_preview_title">ENG 102 - Composition II</h1>
      <hr>
      ENG 102 - Composition II(3 units) CO1, CO3
      ---
      Description paragraph text.
      Prerequisite(s): ENG 101 or ENG 113 ...
      Grading Basis: Graded
      ...

    No block_content div — must parse from raw page text.
    """
    params = {"catoid": CATOID, "coid": coid}
    for attempt in range(3):
        try:
            resp = SESSION.get(COURSE_URL, params=params, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                return None
            time.sleep((attempt + 1) * 3)

    soup = BeautifulSoup(resp.text, "html.parser")

    # Title
    title_el = soup.find("h1", {"id": "course_preview_title"}) or soup.find("h1")
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    m = re.match(r"^([A-Z]{2,5}\s+\d{3,4}[A-Z]{0,2})\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code    = clean(m.group(1))
    name    = clean(m.group(2))
    subject = code.split()[0] if code.split() else ""

    # Get full page text and extract content between title and footer
    full_text = soup.get_text(" ")

    # The page has boilerplate before the actual course content.
    # The real content starts after the last occurrence of the title text
    # (it appears in nav/breadcrumb AND in the content area).
    # More reliably: find the <hr> tag after the h1 — that marks the start of content.
    hr = title_el.find_next("hr") if title_el else None
    if hr:
        # Get text from after the <hr>
        content_text = clean(hr.get_text(" ").join(
            str(sib) for sib in hr.next_siblings
        ))
        # Use BeautifulSoup on siblings instead
        content_soup = BeautifulSoup("", "html.parser")
        for sib in hr.next_siblings:
            content_soup.append(BeautifulSoup(str(sib), "html.parser"))
        content_text = clean(content_soup.get_text(" "))
    elif title_text in full_text:
        # Fallback: find last occurrence of title (in content, not nav)
        idx = full_text.rfind(title_text)
        content_text = full_text[idx + len(title_text):]
    else:
        content_text = full_text

    # Stop at known footer markers
    for stop_marker in ["Back to Top", "Click here for course scheduling",
                        "Check course textbook", "Print-Friendly Page",
                        "Employment & Careers", "Non-Discrimination"]:
        if stop_marker in content_text:
            content_text = content_text[:content_text.index(stop_marker)]

    content_text = clean(content_text)

    # Split into paragraphs on double-newlines or long whitespace
    # BeautifulSoup get_text uses spaces, so split on 3+ spaces
    raw_parts = [clean(s) for s in re.split(r"\s{3,}", content_text) if len(clean(s)) > 5]

    description = ""
    prereqs     = ""

    # Metadata prefixes to skip
    SKIP_RE = re.compile(
        r"^(?:Grading Basis|Units of|Offered|Maximum units|Student Learning|"
        r"Upon completion|Click here|Check course|Lecture|Lab|Credits?:|"
        r"\d+\s+units?|Student Learning Outcomes|\d+\.|CO\d)",
        re.IGNORECASE,
    )

    for part in raw_parts:
        # Prereq label
        req_m = re.match(
            r"^(?:Prerequisite[s]?(?:/Corequisite[s]?)?|Corequisite[s]?)\s*[:(]\s*(.+)",
            part, re.IGNORECASE,
        )
        if req_m:
            prereqs = extract_prereqs(req_m.group(1))
            continue

        # Skip metadata
        if SKIP_RE.match(part):
            continue

        # Skip if it's the title line repeated: "ENG 102 - Composition II(3 units)..."
        if code in part and (name[:15] in part) and len(part) < 200:
            # Strip it and see if there's description after
            stripped = re.sub(
                rf"{re.escape(code)}[^-]*[-–]\s*{re.escape(name)}\s*\([^)]*\)[^.]*\.",
                "", part
            ).strip()
            if stripped and len(stripped) > 20 and not description:
                description = stripped
            continue

        # First substantive paragraph = description
        if not description and len(part) > 30:
            description = part

    # Inline prereq split from description
    if description and not prereqs:
        for label in ["Prerequisite(s):", "Prerequisites:", "Prerequisite:",
                      "Corequisite(s):", "Corequisites:"]:
            if label in description:
                parts = description.split(label, 1)
                description = clean(parts[0])
                prereqs = extract_prereqs(parts[1])
                break

    # Strip trailing metadata from description
    for pattern in [
        r"\s*Grading Basis:.*$",
        r"\s*Units of.*$",
        r"\s*Offered:.*$",
        r"\s*Maximum units.*$",
        r"\s*Per University policy.*$",
    ]:
        description = re.sub(pattern, "", description, flags=re.IGNORECASE).strip()

    # "Per University policy..." is a note, not description — keep only if no other desc
    if description and re.match(r"^Per University policy", description, re.IGNORECASE):
        description = ""

    return {
        "code":          code,
        "name":          name,
        "subject":       subject,
        "description":   description,
        "prerequisites": prereqs,
        "url":           f"{COURSE_URL}?catoid={CATOID}&coid={coid}",
    }


def main(test_mode: bool = False) -> None:
    print("Paginating course list...")
    all_ids = get_all_course_ids()

    seen_coids: set[str] = set()
    unique_ids = []
    for title, coid in all_ids:
        if coid not in seen_coids:
            seen_coids.add(coid)
            unique_ids.append((title, coid))

    print(f"Found {len(unique_ids)} unique courses")

    if test_mode:
        unique_ids = unique_ids[:30]
        print(f"TEST MODE — first {len(unique_ids)} courses\n")

    all_courses: list[dict] = []

    for i, (title, coid) in enumerate(unique_ids, 1):
        print(f"[{i:4d}/{len(unique_ids)}] {title[:50]}...", end=" ", flush=True)
        try:
            course = fetch_course(coid)
            if course:
                all_courses.append({
                    "School Name":   SCHOOL_NAME,
                    "Type":          SCHOOL_TYPE,
                    "Program Name":  course["subject"],
                    "Credential":    "",
                    "Course Code":   course["code"],
                    "Course Name":   course["name"],
                    "Description":   course["description"],
                    "Prerequisites": course["prerequisites"],
                })
                print(f"ok  prereqs: {course['prerequisites'][:40] or '-'}")
            else:
                print("skipped")
        except Exception as exc:
            print(f"ERROR - {exc}")
        time.sleep(0.4)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\nDone! Saved {len(all_courses):,} courses -> {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE - {len(all_courses)} courses (not saved)")
        for c in all_courses[:5]:
            print(f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s} | {c['Description'][:50] or '-'}")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
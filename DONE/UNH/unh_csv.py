"""
University of New Hampshire — Course Catalog Scraper
Catalog: https://catalog.unh.edu/undergraduate/course-descriptions/
System:  Courseleaf static HTML (plain requests, no JS)
Output:  unh_courses.csv

Confirmed structure (from debug):
  <div class="courseblock">
    <h2><strong>ACC 501 - Survey of Accounting </strong></h2>
    <p><strong>Credits:</strong> 4</p>
    <p>Description text...</p>
    <p><strong>Prerequisite(s):</strong> ACC 411...</p>
    <p><strong>Equivalent(s):</strong> ...</p>
    <p><strong>Grade Mode:</strong> ...</p>
  </div>

Note: uses \xa0 (non-breaking space) in course codes: "ACC\xa0501"
Title format: "CODE NUM - Title" (dash, not period like UNC)

Run:
    python3 scrape_unh.py test
    python3 scrape_unh.py
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE      = "https://catalog.unh.edu"
INDEX_URL = f"{BASE}/undergraduate/course-descriptions/"
OUTPUT    = "unh_courses.csv"

SCHOOL_NAME = "University of New Hampshire"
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

CODE_RE = re.compile(r"^[A-Z]{1,6}\s+\d{3,4}[A-Z]?$", re.ASCII)


def clean(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    for stop in ["Offered as", "Same as", "Also offered", "Note:",
                 "Equivalent(s):", "Mutual Exclusion:"]:
        if stop in text:
            text = text[:text.index(stop)]
    codes = re.findall(r"\b([A-Z]{1,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links() -> list[tuple[str, str, str]]:
    """Returns [(subject_name, subject_code, full_url), ...]"""
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if not re.search(r"^/undergraduate/course-descriptions/[a-z0-9_-]+/?$", href):
            continue
        if not href.endswith("/"):
            href += "/"
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)

        raw = clean(a.get_text())
        # "Accounting (ACC)" → name="Accounting", code="ACC"
        code_m = re.search(r"\(([A-Z]{1,6})\)", raw)
        if code_m:
            code = code_m.group(1)
            name = re.sub(r"\s*\([A-Z]{1,6}\).*$", "", raw).strip()
            name = clean(name)
        else:
            code = href.rstrip("/").split("/")[-1].upper()
            name = raw

        subjects.append((name, code, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_code: str,
                   subject_url: str) -> list[dict]:
    """
    UNH courseblock structure:
      <div class="courseblock">
        <h2><strong>ACC 501 - Survey of Accounting </strong></h2>
        <p><strong>Credits:</strong> 4</p>
        <p>Description text...</p>
        <p><strong>Prerequisite(s):</strong> ACC 411 or permission...</p>
        <p><strong>Equivalent(s):</strong> ...</p>
      </div>
    """
    for attempt in range(3):
        try:
            resp = SESSION.get(subject_url, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                raise
            time.sleep((attempt + 1) * 3)

    soup = BeautifulSoup(resp.text, "html.parser")
    content = soup.select_one("div.page_content") or soup.find("main") or soup.body
    course_blocks = content.select("div.courseblock") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for block in course_blocks:
        # Title in <h2><strong>CODE NUM - Title</strong></h2>
        h2 = block.find("h2")
        if not h2:
            continue

        title_text = clean(h2.get_text())
        # "ACC 501 - Survey of Accounting"
        m = re.match(r"^([A-Z]{1,6}\s+\d{3,4}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2)).rstrip()

        if not CODE_RE.match(code):
            continue
        if code in seen_codes:
            continue
        seen_codes.add(code)

        # UNH structure: description is raw text in the block between
        # the h2 title and the first labeled <p> (Credits line).
        # It does NOT appear in any <p> tag — confirmed from debug output.
        # Prereqs ARE in labeled <p> tags with <strong> labels.
        description = ""
        prereqs     = ""

        # Step 1: extract prereqs from labeled <p> tags
        for p in block.find_all("p"):
            strong = p.find("strong")
            if not strong:
                continue
            label = clean(strong.get_text()).rstrip(":")
            value = clean(p.get_text(" ").replace(strong.get_text(), "", 1))
            if re.match(r"Prerequisite[s]?", label, re.IGNORECASE):
                prereqs = extract_prereqs(value)
            elif re.match(r"Corequisite[s]?", label, re.IGNORECASE):
                if not prereqs:
                    prereqs = extract_prereqs(value)

        # Step 2: extract description from full block text
        # Pattern: "CODE NUM - Title Credits: N Description text. Prerequisite(s): ..."
        full = clean(block.get_text(" "))
        title_part = clean(h2.get_text())
        if title_part in full:
            full = full[full.index(title_part) + len(title_part):]
        full = clean(full)
        # Strip leading "Credits: N" including variable formats like "3 or 4", "1-4"
        full = re.sub(r"^Credits?:\s*[\d\s\-\u2013or]+\s*", "", full, flags=re.IGNORECASE).strip()
        # Stop at first metadata label
        for stop in [
            "Prerequisite(s):", "Prerequisite:", "Prerequisites:",
            "Corequisite(s):", "Corequisite:", "Equivalent(s):",
            "Grade Mode:", "Repeat Rule:", "Typically offered",
            "Mutual Exclusion:", "Same as:", "Note:", "Attribute:",
            "View Course Learning Outcomes",
        ]:
            if stop in full:
                full = full[:full.index(stop)]
        # Strip learning outcomes UI label if it slipped in
        full = re.sub(r"View Course Learning Outcomes\s*", "", full, flags=re.IGNORECASE)
        full = clean(full)
        if len(full) > 10:
            description = full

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

    return courses


def main(test_mode: bool = False) -> None:
    print("Fetching subject index...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    if test_mode:
        subjects = subjects[:3]
        print(f"TEST MODE — first {len(subjects)} subjects\n")

    all_courses: list[dict] = []

    for i, (name, code, url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {name} ({code})...", end=" ", flush=True)
        try:
            courses = scrape_subject(name, code, url)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
            if test_mode and courses:
                for c in courses[:3]:
                    print(
                        f"    {c['Course Code']:12s} | {c['Course Name'][:40]:40s} | "
                        f"prereqs: {c['Prerequisites'][:30] or '-'}"
                    )
                    print(f"    {'':12s}   desc: {c['Description'][:70] or '(empty)'}")
        except Exception as exc:
            print(f"ERROR — {exc}")
        time.sleep(0.5)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\n✅  Done! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses (not saved)")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
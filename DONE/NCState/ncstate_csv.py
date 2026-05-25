"""
North Carolina State University — Course Catalog Scraper
Catalog: https://catalog.ncsu.edu/course-descriptions/
Output:  ncstate_courses.csv

Confirmed structure:
  <div class="cols noindent">
    <span class="text detail-coursecode text--semibold"><strong>ACC 200</strong></span>
    <span class="text detail-title margin--tiny text--semibold"><strong>Title</strong></span>
  </div>
  <div class="...">   ← sibling: contains credit hours, description, prereqs
    (3 credit hours) Description text. Prerequisite: ACC 210.
    <em>Typically offered in Fall and Spring</em>
  </div>

Run:
    python3 scrape_ncstate.py test
    python3 scrape_ncstate.py
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE      = "https://catalog.ncsu.edu"
INDEX_URL = f"{BASE}/course-descriptions/"
OUTPUT    = "ncstate_courses.csv"

SCHOOL_NAME = "North Carolina State University"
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

CODE_RE = re.compile(r"^[A-Z]{1,6}(?:/[A-Z]{1,6})*\s+\d{3}", re.ASCII)


def clean(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{1,5}\s+\d{3,4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links() -> list[tuple[str, str]]:
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if not re.search(r"^/course-descriptions/[a-z0-9_-]+/$", href):
            continue
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)
        raw = clean(a.get_text())
        name = re.sub(r"\s*\([^)]+\)\s*$", "", raw).strip() or raw
        subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_url: str) -> list[dict]:
    """
    Each course = a header div (class contains 'cols') with code+title strongs,
    followed by a sibling div with the description/prereqs text.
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
    content = soup.select_one("div#textcontainer") or soup.find("main") or soup.body

    # Find all header divs: <div class="cols noindent">
    header_divs = content.select("div.cols.noindent") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for header in header_divs:
        strongs = header.find_all("strong")
        if len(strongs) < 2:
            continue

        code_text = clean(strongs[0].get_text())
        if not CODE_RE.match(code_text):
            continue

        primary_code = clean(code_text.split("/")[0])
        if primary_code in seen_codes:
            continue
        seen_codes.add(primary_code)

        name = clean(strongs[1].get_text())
        name = re.sub(r"\s*\([\d\s\-–]+credit hours?\)\s*$", "", name, flags=re.IGNORECASE).strip()

        # Collect ALL siblings until the next course header (div.cols.noindent)
        # Structure: header → [desc div] → [prereq div] → [next header]
        all_text_parts = []
        sib = header.find_next_sibling()
        while sib:
            # Stop when we hit the next course header
            if sib.name == "div" and "cols" in (sib.get("class") or []) and "noindent" in (sib.get("class") or []):
                break
            all_text_parts.append(clean(sib.get_text(" ")))
            sib = sib.find_next_sibling()

        full_text = " ".join(all_text_parts)

        # Strip leading credit hours: "(3 credit hours)"
        full_text = re.sub(r"^\s*\([\d\s\-–]+credit hours?\)\s*", "", full_text, flags=re.IGNORECASE)
        full_text = clean(full_text)


        # Split prereqs from description
        description = full_text
        prereqs = ""

        prereq_labels = [
            "Prerequisite:", "Prerequisites:",
            "Corequisite:", "Corequisites:",
            "Prerequisite/Corequisite:", "Prerequisites/Corequisites:",
            "Co-requisite:", "P:",
        ]

        earliest_pos = len(full_text)
        earliest_label = ""
        for label in prereq_labels:
            pos = full_text.find(label)
            if 0 <= pos < earliest_pos:
                earliest_pos = pos
                earliest_label = label

        if earliest_label:
            description = clean(full_text[:earliest_pos])
            req_raw = full_text[earliest_pos + len(earliest_label):]
            for stop in [
                r"Typically offered", r"This course is offered",
                r"GEP ", r"Credit (is )?not allowed",
                r"Students cannot", r"Restriction:", r"\*",
            ]:
                m = re.search(stop, req_raw, re.IGNORECASE)
                if m:
                    req_raw = req_raw[:m.start()]
            prereqs = extract_prereqs(req_raw)

        # Strip trailing metadata from description
        for pattern in [
            r"\s*Typically offered.*$",
            r"\s*This course is offered.*$",
            r"\s*GEP .*$",
            r"\s*Credit is not allowed.*$",
            r"\s*Restriction:.*$",
        ]:
            description = re.sub(pattern, "", description, flags=re.IGNORECASE).strip()

        description = clean(description)

        courses.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   primary_code,
            "Course Name":   name,
            "Description":   description,
            "Prerequisites": prereqs,
        })

    return courses


def main(test_mode: bool = False) -> None:
    print("Fetching subject index…")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    if test_mode:
        subjects = subjects[:3]
        print(f"TEST MODE — first {len(subjects)} subjects only\n")

    all_courses: list[dict] = []

    for i, (name, url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {name}…", end=" ", flush=True)
        try:
            courses = scrape_subject(name, url)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
            if test_mode and courses:
                for c in courses[:3]:
                    print(
                        f"    {c['Course Code']:15s} | {c['Course Name'][:45]:45s} | "
                        f"prereqs: {c['Prerequisites'][:50] or '—'}"
                    )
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
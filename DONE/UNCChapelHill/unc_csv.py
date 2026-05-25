"""
University of North Carolina at Chapel Hill — Course Catalog Scraper
Catalog: https://catalog.unc.edu/courses/
System:  Acalog static HTML (plain requests, no JS)
Output:  unc_courses.csv

Confirmed structure (same pattern as NC State):
  <div class="courseblock">
    <div class="cols noindent">          ← header: code + title + credits
      <span><strong>AERO 101</strong></span>
      <span><strong>Heritage and Values...</strong></span>
      (uses \xa0 as separator, not spaces)
    </div>
    <div class="noindent">              ← description
      <p class="courseblockextra">Description text...</p>
    </div>
    <div class="noindent">Rules & Requirements</div>
    <div class="noindent">Requisites: Prerequisite, COMP 110...</div>
    <div class="noindent">Grading Status: Letter grade.</div>
  </div>

Run:
    python3 scrape_unc.py test
    python3 scrape_unc.py
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE      = "https://catalog.unc.edu"
INDEX_URL = f"{BASE}/courses/"
OUTPUT    = "unc_courses.csv"

SCHOOL_NAME = "University of North Carolina at Chapel Hill"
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

CODE_RE = re.compile(r"^[A-Z]{2,5}(?:/[A-Z]{2,5})*\s+\d{3}[A-Z]?$", re.ASCII)


def clean(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}[A-Z]?)\b", text)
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
        if not re.search(r"^/courses/[a-z]+/$", href):
            continue
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)
        raw = clean(a.get_text())
        # "COMPUTER SCIENCE (COMP)" → "Computer Science"
        name = re.sub(r"\s*\([^)]+\)\s*$", "", raw).strip().title()
        subjects.append((name or raw, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_url: str) -> list[dict]:
    """
    Each course = div.courseblock containing:
      div.cols.noindent  → header (code + title)
      div.noindent       → description (p.courseblockextra inside)
      div.noindent       → "Rules & Requirements" (skip)
      div.noindent       → "Requisites: ..." (extract prereqs)
      div.noindent       → "Grading Status: ..." (skip)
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

    # Each course is a div.courseblock
    course_blocks = content.select("div.courseblock") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for block in course_blocks:
        # ── Header: div.cols.noindent ─────────────────────────────────────────
        header = block.select_one("div.cols.noindent")
        if not header:
            continue

        header_text = clean(header.get_text(" "))
        # Format after clean: "AERO 101. Heritage and Values... 1 Credits."
        # Parse with regex: CODE. Title. N Credits.
        m = re.match(
            r"^([A-Z]{2,5}(?:/[A-Z]{2,5})*\s+\d{3}[A-Z]?)\."
            r"\s+(.+?)\.\s+[\d\-–]+\s+Credits?\.?\s*$",
            header_text, re.IGNORECASE,
        )
        if not m:
            # Fallback: split on first period
            dot = header_text.find(". ")
            if dot == -1:
                continue
            code_raw = header_text[:dot].strip()
            rest = header_text[dot+2:]
            # name = everything before last ". N Credits."
            name_m = re.match(r"^(.+?)\s+[\d\-–]+\s+Credits?\.?\s*$", rest, re.IGNORECASE)
            name = name_m.group(1).rstrip(".").strip() if name_m else rest.split(".")[0].strip()
        else:
            code_raw = m.group(1)
            name = m.group(2)

        primary_code = clean(code_raw.split("/")[0])
        if not CODE_RE.match(primary_code):
            continue
        if primary_code in seen_codes:
            continue
        seen_codes.add(primary_code)

        # ── Body: all text from non-header divs ──────────────────────────────
        description = ""
        prereqs = ""

        # Collect all text from div.noindent siblings (skip header cols div)
        # Use the full block text approach: get everything after the header
        full_block_text = clean(block.get_text(" "))
        # Strip the header part (code + name + credits)
        header_text_stripped = clean(header.get_text(" "))
        if header_text_stripped in full_block_text:
            remainder = full_block_text[full_block_text.index(header_text_stripped) + len(header_text_stripped):]
        else:
            remainder = full_block_text
        remainder = clean(remainder)

        # Split on Requisites / Prerequisite label
        prereq_labels = ["Requisites:", "Prerequisite:", "Prerequisites:",
                         "Pre- or corequisite:", "Corequisite:"]
        earliest_pos = len(remainder)
        earliest_label = ""
        for label in prereq_labels:
            pos = remainder.find(label)
            if 0 <= pos < earliest_pos:
                earliest_pos = pos
                earliest_label = label

        if earliest_label:
            desc_part = remainder[:earliest_pos]
            req_part  = remainder[earliest_pos + len(earliest_label):]
            # Stop prereqs at next section label
            for stop in ["Grading Status:", "Repeat Rules:", "Make-up Work:",
                         "Special Instructions:", "Same as:", "Writing Intensive:"]:
                if stop in req_part:
                    req_part = req_part[:req_part.index(stop)]
            prereqs = extract_prereqs(req_part)
        else:
            desc_part = remainder

        # Strip meta labels from description
        for stop in ["Rules & Requirements", "Grading Status:", "Repeat Rules:",
                     "IDEAs in Action Gen Ed:", "Make-up Work:", "Same as:"]:
            if stop in desc_part:
                desc_part = desc_part[:desc_part.index(stop)]

        description = clean(desc_part)

        # Strip "Honors version available." from description
        description = re.sub(
            r"\s*Honors version available\.?\s*$", "", description,
            flags=re.IGNORECASE
        ).strip()

        if primary_code and name:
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
                        f"    {c['Course Code']:12s} | {c['Course Name'][:45]:45s} | "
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
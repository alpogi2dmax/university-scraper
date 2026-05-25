"""
University of South Dakota — Course Catalog Scraper
Catalog: https://catalog.usd.edu/content.php?catoid=39&navoid=2574
System:  Acalog (Modern Campus Catalog) — plain requests, no JS
Output:  usd_courses.csv

Confirmed course detail structure:
  <h1 id="course_preview_title">DCOM 435 - Language Disorders of Children</h1>
  <div class="block_content">
    <h2>DCOM 435 - Language Disorders of Children</h2>
    <h3>Description</h3>
    <p>Description text...</p>
    <h3>Prerequisites and Corequisites</h3>
    <p>Course prerequisites: DCOM 211 - Phonetics and DCOM 212 - Speech...</p>
    <h3>Notes</h3>
    <p>Notes text...</p>
  </div>

Run:
    pip install requests beautifulsoup4
    python3 scrape_usd.py test     # first 30 courses
    python3 scrape_usd.py          # full run
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE       = "https://catalog.usd.edu"
CATOID     = "39"
NAVOID     = "2574"
LIST_URL   = f"{BASE}/content.php"
COURSE_URL = f"{BASE}/preview_course_nopop.php"
OUTPUT     = "usd_courses.csv"

SCHOOL_NAME = "University of South Dakota"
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
    """
    USD prereq format: "Course prerequisites: DCOM 211 - Phonetics and DCOM 212..."
    Also: "ENGL 101" style inline codes.
    """
    if not text:
        return ""
    # Stop at non-course conditions
    for stop in ["Registration restriction", "Note:", "Notes:"]:
        if stop in text:
            text = text[:text.index(stop)]
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_all_course_ids() -> list[tuple[str, str]]:
    """Paginate Acalog course list, return [(title, coid), ...]."""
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
    Parse USD Acalog course detail page.

    Structure:
      <h1 id="course_preview_title">DCOM 435 - Language Disorders of Children</h1>
      <div class="block_content">
        [content organized under h2/h3 headings]
        <h3>Description</h3><p>...</p>
        <h3>Prerequisites and Corequisites</h3>
        <p>Course prerequisites: DCOM 211...</p>
        <h3>Notes</h3><p>...</p>
      </div>

    Also handles inline credit notation: "DCOM 435 - Language Disorders  3 cr"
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
    title_el = (
        soup.find("h1", {"id": "course_preview_title"})
        or soup.find("h1")
    )
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    # "DCOM 435 - Language Disorders of Children"
    m = re.match(r"^([A-Z]{2,5}\s+\d{3}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code    = clean(m.group(1))
    name    = clean(m.group(2))
    # Strip trailing credit notation from name: "Title  3 cr" or "(C)" tags
    name = re.sub(r"\s+\d[\d\.\s]*cr\.?\s*$", "", name, flags=re.IGNORECASE).strip()
    name = re.sub(r"\s*\([A-Z]\)\s*$", "", name).strip()  # strip "(C)" common course tag
    subject = code.split()[0] if code.split() else ""

    # Content block
    content = (
        soup.find("div", class_="block_content")
        or soup.find("td",  class_="block_content")
        or soup.find("div", id="course_preview_content")
    )

    description = ""
    prereqs     = ""

    if content:
        # USD puts all course content in a SINGLE <p> tag:
        # "CODE NNN - Title Description [desc]. Prerequisites and Corequisites
        #  Course prerequisites: CODE NNN - Name and CODE NNN..."
        # We extract from this combined text.
        raw = ""
        for p in content.find_all("p"):
            t = clean(p.get_text(" "))
            if t and len(t) > 30 and code in t:
                raw = t
                break

        if not raw:
            raw = clean(content.get_text(" "))

        # Strip title from front: "CODE NNN - Title Name"
        title_re = re.compile(
            rf"^{re.escape(code)}\s*[-\u2013]\s*{re.escape(name)}(?=Description|$)",
            re.IGNORECASE
        )
        raw = title_re.sub("", raw).strip()
        # Also try looser strip
        if raw.startswith(code):
            raw = re.sub(
                r"^[A-Z]{2,5}\s+\d{3}[A-Z]?\s*[-\u2013]\s*.+?(?=Description|$)",
                "", raw
            ).strip()

        # Strip leading "Description" label
        if raw.startswith("Description"):
            raw = raw[len("Description"):].strip()

        # Split on "Prerequisites and Corequisites" or "Prerequisites:"
        description = raw
        prereqs = ""
        for label in ["Prerequisites and Corequisites", "Prerequisites:",
                       "Prerequisite:", "Course prerequisites:"]:
            if label in raw:
                desc_part, _, req_part = raw.partition(label)
                # Strip sub-label "Course prerequisites:"
                req_part = re.sub(
                    r"^Course prerequisites?:\s*", "", req_part.strip(),
                    flags=re.IGNORECASE
                )
                # Remove corequisite part
                req_part = re.sub(
                    r"\s*Course corequisites?:.*$", "", req_part,
                    flags=re.IGNORECASE
                ).strip()
                description = clean(desc_part)
                prereqs = extract_prereqs(req_part)
                break

    # Fallback: scan raw content text
    if not description or not prereqs:
        raw = clean(content.get_text(" ") if content else soup.get_text(" "))
        if not description:
            # Try to find description after "Description" heading
            desc_m = re.search(
                r"Description\s+(.+?)(?=Prerequisites|Corequisites|Notes|$)",
                raw, re.IGNORECASE | re.DOTALL
            )
            if desc_m:
                description = clean(desc_m.group(1))

        if not prereqs:
            for label in ["Course prerequisites:", "Prerequisites:", "Prerequisite:"]:
                if label in raw:
                    req_part = raw.split(label, 1)[1]
                    for stop in ["Corequisites:", "Notes:", "Registration"]:
                        if stop in req_part:
                            req_part = req_part[:req_part.index(stop)]
                    prereqs = extract_prereqs(req_part)
                    break

    # Clean description
    description = re.sub(
        r"\s*\([A-Z]\)\s+denotes common course\.?\s*$", "",
        description, flags=re.IGNORECASE
    ).strip()
    description = clean(description)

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
        print(f"\n✅  Done! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses (not saved)")
        for c in all_courses[:5]:
            print(
                f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s} | "
                f"{c['Prerequisites'] or '-'}"
            )
            print(f"  {'':12s}   desc: {c['Description'][:70] or '(empty)'}")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
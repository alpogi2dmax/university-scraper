"""
Stony Brook University — Course Catalog Scraper
Catalog: https://catalog.stonybrook.edu/content.php?catoid=11&navoid=1135
System:  Acalog (Modern Campus Catalog) — plain requests, no JS
Output:  stonybrook_courses.csv

Strategy (same as UT Arlington, Texas Tech, UNT, etc.):
  1. Paginate through content.php?catoid=11&navoid=1135&filter[item_type]=3
     to collect all (course_name, coid) pairs
  2. Fetch preview_course_nopop.php?catoid=11&coid=XXXXX for each course
  3. Parse: title, description, prerequisites from the course detail page

Course detail structure:
  <h1 id="course_preview_title">CSE 373 - Analysis of Algorithms</h1>
  <div class="block_content">
    <p>Description text... 3 credits</p>
    <p>Prerequisite(s): C or higher: CSE 214 ; CSE major or ...</p>
  </div>

Run:
    pip install requests beautifulsoup4
    python3 scrape_stonybrook.py test     # first 30 courses
    python3 scrape_stonybrook.py          # full run
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE      = "https://catalog.stonybrook.edu"
CATOID    = "11"
NAVOID    = "1135"
LIST_URL  = f"{BASE}/content.php"
COURSE_URL = f"{BASE}/preview_course_nopop.php"
OUTPUT    = "stonybrook_courses.csv"

SCHOOL_NAME = "Stony Brook University"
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


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    """
    Extract course codes from a prerequisite string.
    SBU format: 'CSE 214', 'AMS 151', 'MAT 125'
    Stops at "Offered:", "SBC:", "DEC:", "Advisory" to avoid
    picking up cross-listing codes from "Offered as both X and Y".
    """
    if not text:
        return ""
    # Truncate at cross-listing / metadata markers
    for stop in ["Offered:", "Offered as", "SBC:", "DEC:", "Advisory Preq",
                 "Not for credit", "This course is offered"]:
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


def get_subject_from_code(code: str) -> str:
    """'CSE 373' → 'CSE'"""
    parts = code.split()
    return parts[0] if parts else ""


# ── step 1: paginate course list ──────────────────────────────────────────────

def get_all_course_ids() -> list[tuple[str, str]]:
    """
    Paginate through the Acalog course list.
    Returns [(course_title, coid), ...] e.g. ("CSE 373 - Analysis of Algorithms", "23740")

    URL pattern:
      content.php?catoid=11&navoid=1135
        &filter[item_type]=3
        &filter[only_active]=1
        &filter[3]=1
        &filter[cpage]=N   ← page number
        &expand=1          ← show all courses on page (no clicking needed)
    """
    courses: list[tuple[str, str]] = []
    page = 1

    while True:
        params = {
            "catoid": CATOID,
            "navoid": NAVOID,
            "filter[item_type]": "3",
            "filter[only_active]": "1",
            "filter[3]": "1",
            "filter[cpage]": str(page),
            "expand": "1",
        }
        resp = SESSION.get(LIST_URL, params=params, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # Course links: <a href="preview_course_nopop.php?catoid=11&coid=XXXXX">
        found_on_page = 0
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            m = re.search(r"preview_course_nopop\.php\?catoid=\d+&coid=(\d+)", href)
            if m:
                coid = m.group(1)
                title = clean(a.get_text())
                if title and coid:
                    courses.append((title, coid))
                    found_on_page += 1

        print(f"  Page {page}: {found_on_page} courses", flush=True)

        if found_on_page == 0:
            break

        # Keep paginating until empty page — Acalog pagination uses symbols not words
        page += 1
        time.sleep(0.4)

    return courses


# ── step 2: fetch course detail ───────────────────────────────────────────────

def fetch_course(coid: str) -> dict | None:
    """
    Fetch preview_course_nopop.php?catoid=11&coid=COID and parse:
      - Course code + name from <h1 id="course_preview_title">
      - Description from block_content paragraphs
      - Prerequisites from "Prerequisite(s):" labeled paragraph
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

    # Title: "CSE 373 - Analysis of Algorithms"
    title_el = (
        soup.find("h1", {"id": "course_preview_title"})
        or soup.find("h1")
        or soup.find("h2")
    )
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    # Parse "CODE NNN - Title" or "CODE NNNA - Title"
    m = re.match(r"^([A-Z]{2,5}\s+\d{3}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code = clean(m.group(1))
    name = clean(m.group(2))
    subject = get_subject_from_code(code)

    # Content block
    content = (
        soup.find("div", {"class": "block_content"})
        or soup.find("td", {"class": "block_content"})
        or soup.find("div", {"id": "course_preview_content"})
    )
    if not content:
        return {"code": code, "name": name, "subject": subject,
                "description": "", "prerequisites": ""}

    # Gather all paragraphs
    paragraphs = [clean(p.get_text(" ")) for p in content.find_all("p") if clean(p.get_text())]

    description = ""
    prereqs = ""

    for para in paragraphs:
        # Skip credit-only lines
        if re.match(r"^\d+\s+credits?\.?$", para, re.IGNORECASE):
            continue

        # Check for prerequisite label
        prereq_match = re.match(
            r"^(?:Prerequisite[s]?(?:/Corequisite[s]?)?|Corequisite[s]?)\s*[:(]\s*(.+)",
            para, re.IGNORECASE
        )
        if prereq_match:
            prereqs = extract_prereqs(prereq_match.group(1))
            continue

        # Advisory/recommended — skip
        if re.match(r"^(?:Advisory|Recommended|Note)[\s:]", para, re.IGNORECASE):
            continue

        # First substantive paragraph = description
        if not description and len(para) > 20:
            desc = para

            # Strip leading "CODE NNN - Course Name " using known code+name
            code_esc = re.escape(code)
            name_esc = re.escape(name)
            prefix_re = re.compile(
                rf"^{code_esc}[A-Za-z]?\s*[-–]\s*{name_esc}\s+",
                re.IGNORECASE
            )
            desc = prefix_re.sub("", desc).strip()

            # Split off inline prerequisite text
            # e.g. "...description. 3 credits Prerequisite(s): ACC 210 or..."
            for label in ["Prerequisite(s):", "Prerequisites:", "Prerequisite:",
                          "Corequisite(s):", "Corequisites:", "Corequisite:"]:
                if label in desc and not prereqs:
                    parts = desc.split(label, 1)
                    desc = parts[0]
                    req_raw = parts[1]
                    # Stop at "Offered:", "SBC:", "DEC:", "Advisory" etc.
                    for stop in ["Offered:", "SBC:", "DEC:", "Advisory", "Not for credit"]:
                        if stop in req_raw:
                            req_raw = req_raw[:req_raw.index(stop)]
                    prereqs = extract_prereqs(req_raw)
                    break

            # Strip trailing credit info and metadata
            desc = re.sub(r"\s*\(?\d+-?\d*\s+credits?\)?,?\s*$", "", desc, flags=re.IGNORECASE).strip()
            desc = re.sub(r"\s*(?:SBC|DEC):[\w,\s+]+$", "", desc).strip()
            # Strip "Offered: This course is offered as..." trailing cross-listing notes
            desc = re.sub(r"\s*(?:Offered|This course is offered as).*$", "", desc, flags=re.IGNORECASE).strip()
            description = desc

    return {
        "code":          code,
        "name":          name,
        "subject":       subject,
        "description":   description,
        "prerequisites": prereqs,
    }


# ── main pipeline ─────────────────────────────────────────────────────────────

def main(test_mode: bool = False) -> None:
    print("Paginating course list…")
    all_ids = get_all_course_ids()
    # Deduplicate by coid (same course may appear on multiple pages)
    seen_coids: set[str] = set()
    unique_ids = []
    for title, coid in all_ids:
        if coid not in seen_coids:
            seen_coids.add(coid)
            unique_ids.append((title, coid))

    print(f"Found {len(unique_ids)} unique courses total")

    if test_mode:
        unique_ids = unique_ids[:30]
        print(f"TEST MODE — first {len(unique_ids)} courses\n")

    all_courses: list[dict] = []

    for i, (title, coid) in enumerate(unique_ids, 1):
        print(f"[{i:4d}/{len(unique_ids)}] {title[:50]}…", end=" ", flush=True)
        try:
            course = fetch_course(coid)
            if course:
                row = {
                    "School Name":   SCHOOL_NAME,
                    "Type":          SCHOOL_TYPE,
                    "Program Name":  course["subject"],
                    "Credential":    "",
                    "Course Code":   course["code"],
                    "Course Name":   course["name"],
                    "Description":   course["description"],
                    "Prerequisites": course["prerequisites"],
                }
                all_courses.append(row)
                print(f"✓  prereqs: {course['prerequisites'][:40] or '—'}")
            else:
                print("skipped")
        except Exception as exc:
            print(f"ERROR — {exc}")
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
            print(f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s} | {c['Prerequisites'] or '—'}")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
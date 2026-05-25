"""
University at Buffalo — Course Catalog Scraper
Catalog: https://catalogs.buffalo.edu/content.php?catoid=21&navoid=1161
System:  Acalog (Modern Campus Catalog) — plain requests, no JS
Output:  buffalo_courses.csv

Course detail structure (confirmed from PHY 301LEC):
  <h1 id="course_preview_title">PHY 301LEC - Intermediate Mechanics I</h1>
  Description paragraph
  Credits: 3
  Typically Offered: Fall
  Requisites: Pre-Requisite: PHY 107 or PHY 117 and MTH 306

Note: UB course codes include section type suffix: LEC, LAB, TUT, SEM, REC, IND, etc.
We strip the suffix to get the clean code: "PHY 301LEC" → "PHY 301"

Run:
    pip install requests beautifulsoup4
    python3 scrape_buffalo.py test     # first 30 courses
    python3 scrape_buffalo.py          # full run
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import sys
import time

BASE       = "https://catalogs.buffalo.edu"
CATOID     = "21"
NAVOID     = "1161"
LIST_URL   = f"{BASE}/content.php"
COURSE_URL = f"{BASE}/preview_course_nopop.php"
OUTPUT     = "buffalo_courses.csv"

SCHOOL_NAME = "University at Buffalo"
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

# Section type suffixes to strip from course codes
# UB uses: LEC, LAB, LR, LLB, SEM, TUT, REC, IND, STU, CLN, DIS, etc.
SECTION_SUFFIX_RE = re.compile(
    r"[A-Z]{1,4}\d*$",   # any trailing letters+digits after the 3-digit course number
    re.IGNORECASE,
)

def _has_suffix(code: str) -> bool:
    """True if code like 'PHY 301LEC' or 'MTH 121LR' has a trailing suffix."""
    return bool(re.search(r"\d{3}[A-Z]", code))


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def strip_section_suffix(code: str) -> str:
    """'PHY 301LEC' → 'PHY 301', 'MTH 121LR' → 'MTH 121', 'CSE 116LLB' → 'CSE 116'"""
    # Match: LETTERS SPACE DIGITS then strip any trailing alpha chars
    m = re.match(r"^([A-Z]{2,5}\s+\d{3})[A-Z]*\d*$", code.strip(), re.IGNORECASE)
    return m.group(1) if m else code.strip()


def extract_prereqs(text: str) -> str:
    """
    Extract course codes from UB prereq text.
    UB format: 'PHY 107 or PHY 117 and MTH 306'
    Codes may still have section suffix in the text — strip them.
    """
    if not text:
        return ""
    # Match: LETTERS DIGITS optionally followed by section suffix
    raw_codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}(?:LEC|LAB|TUT|SEM|REC|IND|STU)?)\b", text)
    seen: set[str] = set()
    result = []
    for c in raw_codes:
        c = strip_section_suffix(clean(c))
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── step 1: paginate course list ──────────────────────────────────────────────

def get_all_course_ids() -> list[tuple[str, str]]:
    """
    Paginate through content.php?catoid=21&navoid=1161&filter[item_type]=3
    Returns [(course_title, coid), ...]
    """
    courses: list[tuple[str, str]] = []
    page = 1

    while True:
        params = {
            "catoid":               CATOID,
            "navoid":               NAVOID,
            "filter[item_type]":    "3",
            "filter[only_active]":  "1",
            "filter[3]":            "1",
            "filter[cpage]":        str(page),
            "expand":               "1",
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

        # Keep paginating until empty page — Acalog uses symbols not words for next
        page += 1
        time.sleep(0.4)

    return courses


# ── step 2: fetch + parse course detail ──────────────────────────────────────

def fetch_course(coid: str) -> dict | None:
    """
    Fetch preview_course_nopop.php?catoid=21&coid=COID and parse.

    Confirmed structure (PHY 301LEC example):
      <h1 id="course_preview_title">PHY 301LEC - Intermediate Mechanics I</h1>
      <hr>
      <p>Description text...</p>
      <p>Credits: 3</p>
      <p><strong>Typically Offered:</strong> Fall</p>
      <p><strong>Requisites:</strong>
        Pre-Requisite: (<a>PHY 107</a> or <a>PHY 117</a>) and <a>MTH 306</a>.
      </p>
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

    # Title: "PHY 301LEC - Intermediate Mechanics I"
    title_el = (
        soup.find("h1", {"id": "course_preview_title"})
        or soup.find("h1")
    )
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    # Strip section suffix from code: "PHY 301LEC - Title" → "PHY 301 - Title"
    m = re.match(r"^([A-Z]{2,5}\s+\d{3}[A-Z]{0,6})\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code_raw = clean(m.group(1))
    code     = strip_section_suffix(code_raw)
    name     = clean(m.group(2))
    subject  = code.split()[0] if code.split() else ""

    # Content: find everything after the h1
    # UB uses a table-based layout — content is in td.block_content or similar
    content = (
        soup.find("div", class_="block_content")
        or soup.find("td",  class_="block_content")
        or soup.find("div", id="course_preview_content")
    )
    if not content:
        # Fallback: grab everything after the h1 until hr at end
        body_text = soup.get_text(" ")
        # Find content between title and "Back to Top"
        start = body_text.find(title_text)
        end   = body_text.find("Back to Top")
        if start != -1 and end != -1:
            body_text = body_text[start + len(title_text):end]
        content_text = clean(body_text)
    else:
        content_text = clean(content.get_text(" "))

    description = ""
    prereqs     = ""

    if content:
        paras = [clean(p.get_text(" ")) for p in content.find_all("p") if clean(p.get_text())]
    else:
        # Split by newlines as fallback
        paras = [clean(l) for l in content_text.split("  ") if clean(l)]

    for para in paras:
        # Prerequisite / Requisites label
        req_m = re.match(
            r"^(?:Requisites?|Pre-?Requisites?|Corequisites?|Prerequisites?)\s*[:(]\s*(.+)",
            para, re.IGNORECASE,
        )
        if req_m:
            prereqs = extract_prereqs(req_m.group(1))
            continue

        # Credits line — skip
        if re.match(r"^Credits?:\s*\d", para, re.IGNORECASE):
            continue
        if re.match(r"^\d+\s+credits?\.?$", para, re.IGNORECASE):
            continue

        # Grading / Typically Offered / SBC — skip metadata
        if re.match(r"^(?:Grading|Typically Offered|SBC|Cross-?Listed|Also Offered)", para, re.IGNORECASE):
            continue

        # First substantive paragraph = description
        if not description and len(para) > 20:
            desc = para
            # Strip leading title using known code+name (most precise method)
            # "CSE 116LLB - Introduction to Computer Science II Students..."
            # → "Students will continue to develop..."
            code_esc = re.escape(code)
            name_esc = re.escape(name)
            prefix_re = re.compile(
                rf"^{code_esc}[A-Za-z]*\s*[-–]\s*{name_esc}\s+",
                re.IGNORECASE
            )
            desc = prefix_re.sub("", desc).strip()
            # Strip inline prereqs
            for label in ["Requisites:", "Pre-Requisite:", "Prerequisite(s):",
                          "Prerequisites:", "Corequisite(s):", "Corequisites:"]:
                if label in desc and not prereqs:
                    parts = desc.split(label, 1)
                    desc = parts[0]
                    prereqs = extract_prereqs(parts[1])
                    break
            # Strip trailing credits/metadata
            desc = re.sub(r"\s*Credits?:\s*\d.*$", "", desc, flags=re.IGNORECASE).strip()
            desc = re.sub(r"\s*\(?\d+\s+credits?\)?\.?\s*$", "", desc, flags=re.IGNORECASE).strip()
            desc = re.sub(r"\s*(?:Grading|Typically Offered|SBC).*$", "", desc, flags=re.IGNORECASE).strip()
            description = desc

    # If no paragraphs found try scanning raw content text
    if not prereqs and content:
        raw = clean(content.get_text(" "))
        for label in ["Requisites:", "Pre-Requisite:", "Prerequisite:", "Prerequisites:"]:
            if label in raw:
                req_part = raw.split(label, 1)[1]
                # Stop at next bold section
                req_part = re.split(r"\s+[A-Z][a-z]+ Offered|\s+Credits?:", req_part)[0]
                prereqs = extract_prereqs(req_part)
                break

    return {
        "code":          code,
        "name":          name,
        "subject":       subject,
        "description":   description,
        "prerequisites": prereqs,
    }


# ── main ──────────────────────────────────────────────────────────────────────

def main(test_mode: bool = False) -> None:
    print("Paginating course list…")
    all_ids = get_all_course_ids()

    # Deduplicate by coid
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
        print(f"[{i:4d}/{len(unique_ids)}] {title[:50]}…", end=" ", flush=True)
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
            print(
                f"  {c['Course Code']:12s} | {c['Course Name'][:40]:40s} | "
                f"{c['Prerequisites'] or '—'}"
            )


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    main(test_mode=test_mode)
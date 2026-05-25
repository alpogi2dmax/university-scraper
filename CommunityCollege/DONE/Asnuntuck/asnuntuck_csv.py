"""
Connecticut State Community College — Course Scraper → CSV
Catalog: https://catalog.ctstate.edu/content.php?catoid=2&navoid=379
System:  Acalog (catoid=2)

Strategy (standard Acalog):
  1. Paginate content.php?catoid=2&navoid=379&filter[item_type]=3&filter[cpage]=N
     to collect all (course_name, coid) pairs
  2. Fetch preview_course_nopop.php?catoid=2&coid=COID for each course
     (this endpoint has no nav wrapper — just course content)
  3. Parse code, name, description, prereqs from popup HTML

Run:
    python3 scrape_ctstate.py --test    # first 2 pages only
    python3 scrape_ctstate.py           # full scrape
Output:
    ctstate_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.ctstate.edu"
CATOID      = 2
# CT State organizes courses by subject area, each with its own navoid.
# navoid=35 = Arts/Dance/Music/Theatre (100 courses)
# We need to iterate through all subject navoids to get all courses.
# These were discovered by checking the catalog left-nav links.
NAVOIDS = [
    35,   # Arts (DANC, MUS, THR, ART, DAT, DGA, GAMD, GRA, ARTH)
    36,   # Business
    37,   # Computer Science / IT
    38,   # English / Humanities
    39,   # Health Sciences
    40,   # Liberal Arts / Social Sciences
    41,   # Math / Science
    42,   # Technical / Career
    43,   # Education
    44,   # Criminal Justice
    45,   # Early Childhood
    46,   # Engineering / Technology
]
NAVOID = NAVOIDS[0]  # default for single-navoid functions
OUTPUT      = "ctstate_courses.csv"
SCHOOL_NAME = "Connecticut State Community College"
SCHOOL_TYPE = "Community College"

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


def get_total_pages():
    url  = f"{BASE_URL}/content.php?catoid={CATOID}&navoid={NAVOID}&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]=1"
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    # Find last page link
    last = None
    for a in soup.find_all("a", href=True):
        m = re.search(r"filter\[cpage\]=(\d+)", a["href"])
        if m:
            last = max(last or 0, int(m.group(1)))
    return last or 1


def get_course_ids_from_page(page):
    """Return list of (display_name, coid) from one listing page."""
    url  = (
        f"{BASE_URL}/content.php?catoid={CATOID}&navoid={NAVOID}"
        f"&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]={page}"
    )
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    results = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        m = re.search(r"preview_course_nopop\.php\?catoid=(\d+)&coid=(\d+)", href)
        if m:
            coid = m.group(2)
            name = clean(a.get_text())
            results.append((name, coid))
    return results


def fetch_course_detail(coid):
    """Fetch the course detail page and parse fields."""
    url  = f"{BASE_URL}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
    resp = SESSION.get(url, timeout=20)
    if resp.status_code != 200:
        return None, None, None, None

    soup = BeautifulSoup(resp.text, "html.parser")

    # CT State Acalog structure:
    # <h1>DANC 1001 - History and Appreciation of World Dance</h1>
    # <p>Credits: 3</p>
    # <p>Description text...</p>
    # <strong>Prerequisite(s):</strong> BIO 1100

    h1 = soup.find("h1")
    if not h1:
        return None, None, None, None

    title_text = clean(h1.get_text())

    # Parse: "DANC 1001 - History and Appreciation of World Dance"
    m = re.match(r"^([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
    if m:
        code = clean(m.group(1))
        name = clean(m.group(2))
    else:
        m2 = re.match(r"^([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\s+(.+)$", title_text)
        if m2:
            code = clean(m2.group(1))
            name = clean(m2.group(2))
        else:
            return None, None, None, None

    description = ""
    prereqs     = ""

    content = soup.select_one("td.block_content") or soup.body

    if content:
        for p in content.find_all("p"):
            t = clean(p.get_text())
            if not t or len(t) < 20:
                continue
            # Skip nav junk
            if re.match(r"^(HELP|Print-Friendly|Add to|Return to|Send to)", t):
                continue
            # Skip credits line
            if re.match(r"^Credits?:\s*\d", t, re.IGNORECASE):
                continue
            # Skip title repeat
            if t == title_text:
                continue
            # Skip metadata lines
            if re.match(r"^(General Education|Elective Code|Previous |Corequisite:|Prerequisite/Corequisite)", t):
                continue
            # Prereq paragraph
            if re.match(r"^Prerequisite[s]?\s*(\(s\))?\s*:", t, re.IGNORECASE):
                prereq_raw = re.sub(r"^Prerequisite[s]?\s*(\(s\))?\s*:\s*", "", t, flags=re.IGNORECASE) or ""
                if prereq_raw and not re.match(r"^\s*None", prereq_raw, re.IGNORECASE):
                    codes = re.findall(r"\b([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\b", prereq_raw)
                    prereqs = ", ".join(codes) if codes else clean(prereq_raw[:200])
                continue
            if not description:
                # Strip leading "CODE - Name Credits: N" prefix
                t = re.sub(r"^[A-Z]{2,6}\s*\d{3,4}[A-Z]?\s*[-–]\s*.+?Credits?:\s*\d+", "", t, flags=re.IGNORECASE)
                t = clean(t)
                if t:
                    description = t

    # Split embedded prereqs from description as last resort
    if not prereqs and description:
        parts = re.split(r"\bPrerequisite[s]?\s*(\(s\))?\s*:", description, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) > 1:
            prereq_raw = parts[1] or ""
            if prereq_raw and not re.match(r"^\s*None", prereq_raw, re.IGNORECASE):
                codes = re.findall(r"\b([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\b", prereq_raw)
                prereqs = ", ".join(codes) if codes else clean(prereq_raw[:200])
            description = clean(parts[0])

    return code, name, description, prereqs


def get_program_from_code(code):
    """Derive program name from course code prefix."""
    prefix = re.match(r"^([A-Z]+)", code)
    return prefix.group(1) if prefix else "General"


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Catalog: catoid={CATOID}, navoids={NAVOIDS}\n")

    all_entries = []
    seen_coids  = set()

    navoids_to_try = NAVOIDS[:2] if test_mode else NAVOIDS

    for navoid in navoids_to_try:
        print(f"--- navoid={navoid} ---")
        # Try up to 20 pages per navoid
        for page in range(1, 21):
            url = (
                f"{BASE_URL}/content.php?catoid={CATOID}&navoid={navoid}"
                f"&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]={page}"
            )
            resp = SESSION.get(url, timeout=30)
            soup = BeautifulSoup(resp.text, "html.parser")
            entries = []
            for a in soup.find_all("a", href=True):
                href = a["href"]
                m = re.search(r"preview_course_nopop\.php\?catoid=(\d+)&coid=(\d+)", href)
                if m:
                    coid = m.group(2)
                    name = clean(a.get_text())
                    if coid not in seen_coids:
                        seen_coids.add(coid)
                        entries.append((name, coid))
            if not entries:
                print(f"  page {page}: 0 courses — stopping")
                break
            all_entries.extend(entries)
            print(f"  page {page}: {len(entries)} new courses ({len(all_entries)} total)")
            time.sleep(0.4)

    print(f"\nTotal: {len(all_entries)} courses\n")

    rows = []
    for i, (display_name, coid) in enumerate(all_entries, 1):
        print(f"[{i:4d}/{len(all_entries)}] coid={coid:6s} {display_name[:40]:40s}...", end=" ", flush=True)
        code, name, description, prereqs = fetch_course_detail(coid)

        if not code:
            m = re.match(r"^([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\s*[-–]\s*(.+)$", display_name)
            if m:
                code = clean(m.group(1))
                name = clean(m.group(2))
            else:
                print("SKIP")
                continue

        prog = get_program_from_code(code)
        print(f"ok [{code}]")

        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  prog,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name or display_name,
            "Description":   description or "",
            "Prerequisites": prereqs or "",
        })
        time.sleep(0.25)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nDone! Saved {len(rows):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(rows)} courses")
        for r in rows[:5]:
            print(f"  {r['Course Code']:15s} | {r['Program Name']:10s} | {r['Course Name'][:35]}")
            print(f"    desc:    {r['Description'][:90]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)
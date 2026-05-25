"""
Bunker Hill Community College — Course Scraper → CSV
Catalog: https://bhcc.catalog.acalog.com/
System:  Acalog, catoid=15, navoid=787

Detail page format: "HELP ... N credit hours DESCRIPTION Back to Top"
Course code format: "CIT-223" (hyphen-separated)

Run:
    python3 scrape_bhcc.py --test    # 2 pages only
    python3 scrape_bhcc.py           # full scrape
Output:
    bhcc_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://bhcc.catalog.acalog.com"
CATOID      = "15"
NAVOID      = "787"
LIST_URL    = f"{BASE_URL}/content.php"
DETAIL_URL  = f"{BASE_URL}/preview_course_nopop.php"
OUTPUT      = "bhcc_courses.csv"
SCHOOL_NAME = "Bunker Hill Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://bhcc.catalog.acalog.com/"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereqs(text):
    if not text:
        return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = re.split(
            r"\b(Corequisite|Note:|Credit hours|This course|Co-?req)",
            m[1], maxsplit=1, flags=re.IGNORECASE
        )[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", prereq_text)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""


def get_pages():
    params = {
        "catoid":              CATOID,
        "navoid":              NAVOID,
        "filter[item_type]":   "3",
        "filter[only_active]": "1",
        "filter[3][]":         "1",
        "filter[cpage]":       "1",
    }
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    links = soup.find_all("a", href=lambda h: h and "preview_course_nopop" in h)
    print(f"  Links on page 1: {len(links)}")
    if links:
        print(f"  Sample: {links[0].get_text()[:60]}")

    # Find last page from pagination links
    pages = []
    for a in soup.find_all("a", href=True):
        for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
            m = re.search(pat, a.get("href", ""))
            if m:
                pages.append(int(m.group(1)))

    last = max(pages) if pages else 1

    # If only 1 page found, probe further
    if last == 1:
        pg = 2
        while pg <= 50:
            r2 = SESSION.get(LIST_URL, params={**params, "filter[cpage]": str(pg)}, timeout=20)
            l2 = BeautifulSoup(r2.text, "html.parser").find_all(
                "a", href=lambda h: h and "preview_course_nopop" in h
            )
            if len(l2) < 5:
                break
            last = pg
            print(f"  Links on page {pg}: {len(l2)}")
            pg += 1
            time.sleep(0.3)

    return last


def get_course_links(page_num):
    params = {
        "catoid":              CATOID,
        "navoid":              NAVOID,
        "filter[item_type]":   "3",
        "filter[only_active]": "1",
        "filter[3][]":         "1",
        "filter[cpage]":       str(page_num),
    }
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    entries = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        if "preview_course_nopop.php" in href and f"catoid={CATOID}" in href:
            m = re.search(r"coid=(\d+)", href)
            if m:
                entries.append((clean(a.get_text()), m.group(1)))
    return entries


def fetch_detail(coid):
    try:
        r    = SESSION.get(DETAIL_URL, params={"catoid": CATOID, "coid": coid}, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")

        # Title in <h1 id="course_preview_title">
        title_el = soup.find("h1", id="course_preview_title")
        title    = clean(title_el.get_text()) if title_el else ""

        # BHCC format: "CIT-223 - Special Topics in Digital and Computer Forensics"
        # or "CIT-223  Special Topics..."
        m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
        if not m:
            m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s+(.+)", title)
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2).rstrip(". "))
        else:
            code = ""
            name = title

        # Normalize code: "CIT 223" → "CIT-223"
        code = re.sub(r"([A-Z]{2,6})\s+(\d{3,4})", r"\1-\2", code)

        # Program = subject prefix
        program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

        # Description from td.block_content
        desc    = ""
        prereqs = ""
        block   = soup.select_one("td.block_content")
        if block:
            full_text = clean(block.get_text(" "))
            # Try credit hours first (Delgado/KCC style)
            stripped = re.sub(
                r"^.*?\d+\s+credit\s+hours?\s*",
                "", full_text, flags=re.IGNORECASE
            ).strip()
            # If no credit hours found, strip "HELP...Print-Friendly...CODE Title" (BHCC style)
            if len(stripped) == len(full_text.strip()) and code and name:
                pattern = re.escape(code) + r"[^\w]*" + re.escape(name[:25])
                stripped = re.sub(
                    r"^.*?" + pattern,
                    "", full_text, flags=re.IGNORECASE
                ).strip()
            # Strip "Back to Top" footer
            stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
            prereqs = extract_prereqs(stripped)
            if prereqs:
                desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", stripped,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)
            else:
                desc = clean(stripped)

        return code, name, program, desc, prereqs

    except Exception:
        return "", "", "General", "", ""


def main():
    test_mode = "--test" in sys.argv

    print("=" * 60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}  navoid={NAVOID}")
    if test_mode:
        print("Mode:    TEST (2 pages)")
    print("=" * 60)
    print()

    print("Step 1: Finding total pages...")
    last_page = get_pages()
    print(f"  Total pages: {last_page}\n")

    if test_mode:
        last_page = min(last_page, 2)

    print(f"Step 2: Collecting course links ({last_page} pages)...")
    all_entries = []
    seen_coids  = set()
    for page in range(1, last_page + 1):
        print(f"  Page {page}/{last_page}...", end=" ", flush=True)
        entries = get_course_links(page)
        new = 0
        for name, coid in entries:
            if coid not in seen_coids:
                seen_coids.add(coid)
                all_entries.append((name, coid))
                new += 1
        print(f"{new} new (total {len(all_entries)})")
        time.sleep(0.4)

    if not all_entries:
        print("✗ No courses found.")
        return

    print(f"\nStep 3: Fetching {len(all_entries)} course details...")
    rows = []
    for i, (listing_name, coid) in enumerate(all_entries, 1):
        print(f"  [{i:4d}/{len(all_entries)}] coid={coid:6s}", end=" ", flush=True)
        code, name, program, desc, prereqs = fetch_detail(coid)

        if not code:
            # Parse from listing name e.g. "CIT-223 - Special Topics..."
            m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
            if m:
                code    = re.sub(r"([A-Z]{2,6})\s+(\d{3,4})", r"\1-\2", clean(m.group(1)))
                name    = clean(m.group(2))
                program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

        print(f"{code:12s} | {(desc[:30] + '...') if desc else 'no desc'}")
        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  program or "General",
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name or listing_name,
            "Description":   desc,
            "Prerequisites": prereqs,
        })
        time.sleep(0.3)

    print(f"\n{'='*60}")
    print(f"Total: {len(rows)} courses")

    if rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
    elif rows:
        print("\nSample:")
        for r in rows[:6]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:18]:18s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    main()
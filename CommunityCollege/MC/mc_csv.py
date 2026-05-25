"""
Montgomery College — Course Scraper → CSV
Catalog: https://catalog.montgomerycollege.edu/
System:  Acalog (same pattern as Delgado, UTK, UNC)

Discovered: catoid=22 (2026-2027 catalog)
Navoid auto-discovered from catalog nav.
Detail: preview_course_nopop.php?catoid=22&coid=COID
Description format: "HELP ... N credit hours DESCRIPTION Back to Top"

Run:
    python3 scrape_mc.py --test    # 2 pages only
    python3 scrape_mc.py           # full scrape
Output:
    mc_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.montgomerycollege.edu"
CATOID      = "22"
LIST_URL    = f"{BASE_URL}/content.php"
DETAIL_URL  = f"{BASE_URL}/preview_course_nopop.php"
OUTPUT      = "mc_courses.csv"
SCHOOL_NAME = "Montgomery College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.montgomerycollege.edu/"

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
    m = re.split(r"\bPrerequisite[s]?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = re.split(
            r"\b(Corequisite|Note:|Credit hours|This course|Co-?req)",
            m[1], maxsplit=1, flags=re.IGNORECASE
        )[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", prereq_text)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""


def find_courses_navoid():
    r    = SESSION.get(f"{BASE_URL}/index.php?catoid={CATOID}", timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        text = clean(a.get_text()).lower()
        if "navoid=" in href and "catoid=" in href:
            if any(kw in text for kw in ["course description", "courses", "course listing"]):
                m = re.search(r"navoid=(\d+)", href)
                if m:
                    print(f"  Found: '{clean(a.get_text())}' → navoid={m.group(1)}")
                    return m.group(1)

    # Print all nav links for manual inspection
    print("  Could not auto-detect. Nav links:")
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        text = clean(a.get_text())
        if "navoid=" in href and text and len(text) < 60:
            m = re.search(r"navoid=(\d+)", href)
            if m and m.group(1) not in seen:
                seen.add(m.group(1))
                print(f"    navoid={m.group(1):6s} → {text}")
    return None


def get_pages(navoid):
    params = {
        "catoid":              CATOID,
        "navoid":              navoid,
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

    # Find total pages
    pages = []
    for a in soup.find_all("a", href=True):
        for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
            m = re.search(pat, a.get("href", ""))
            if m:
                pages.append(int(m.group(1)))

    last = max(pages) if pages else 1

    # Verify by probing page 2
    if last == 1:
        p2 = SESSION.get(LIST_URL, params={**params, "filter[cpage]": "2"}, timeout=20)
        l2 = BeautifulSoup(p2.text, "html.parser").find_all(
            "a", href=lambda h: h and "preview_course_nopop" in h
        )
        print(f"  Links on page 2: {len(l2)}")
        if l2:
            last = 2
            pg = 3
            while True:
                px = SESSION.get(LIST_URL, params={**params, "filter[cpage]": str(pg)}, timeout=20)
                lx = BeautifulSoup(px.text, "html.parser").find_all(
                    "a", href=lambda h: h and "preview_course_nopop" in h
                )
                if not lx:
                    break
                last = pg
                print(f"  Links on page {pg}: {len(lx)}")
                pg += 1
                time.sleep(0.3)

    return last


def get_course_links(navoid, page_num):
    params = {
        "catoid":              CATOID,
        "navoid":              navoid,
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

        # Parse "ACCT 201 - Principles of Accounting I" or "ACCT\xa0201\xa0-\xa0..."
        m = re.match(r"([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2).rstrip(". "))
        else:
            code = ""
            name = title

        program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

        # Description in td.block_content
        # Format: "HELP ... N credit hours DESCRIPTION Back to Top"
        desc    = ""
        prereqs = ""
        block   = soup.select_one("td.block_content")
        if block:
            full_text = clean(block.get_text(" "))
            # Strip up to "N credit hours"
            stripped = re.sub(
                r"^.*?\d+\s+credit\s+hours?\s*",
                "", full_text, flags=re.IGNORECASE
            ).strip()
            # Strip footer
            stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
            prereqs  = extract_prereqs(stripped)
            if prereqs:
                desc = re.split(r"\bPrerequisite[s]?\s*[:\-]", stripped,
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
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}")
    if test_mode:
        print("Mode:    TEST (2 pages)")
    print("=" * 60)
    print()

    print("Step 1: Finding courses navoid...")
    navoid = find_courses_navoid()
    if not navoid:
        print("✗ Could not find navoid. Check nav links above.")
        return
    print(f"  navoid={navoid}\n")

    print("Step 2: Finding total pages...")
    last_page = get_pages(navoid)
    print(f"  Total pages: {last_page}\n")

    if test_mode:
        last_page = min(last_page, 2)

    print(f"Step 3: Collecting course links ({last_page} pages)...")
    all_entries = []
    seen_coids  = set()
    for page in range(1, last_page + 1):
        print(f"  Page {page}/{last_page}...", end=" ", flush=True)
        entries = get_course_links(navoid, page)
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

    print(f"\nStep 4: Fetching {len(all_entries)} course details...")
    rows = []
    for i, (listing_name, coid) in enumerate(all_entries, 1):
        print(f"  [{i:4d}/{len(all_entries)}] coid={coid:6s}", end=" ", flush=True)
        code, name, program, desc, prereqs = fetch_detail(coid)

        if not code:
            m = re.match(r"([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
            if m:
                code    = clean(m.group(1))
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
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:20]:20s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    main()
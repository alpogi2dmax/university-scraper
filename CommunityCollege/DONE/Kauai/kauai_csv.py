"""
Kauaʻi Community College — Course Scraper → CSV
Catalog: https://catalog.kauai.hawaii.edu/classes
System:  Drupal / Clean Catalog — paginated index + detail pages

Run:
    python3 scrape_kauai.py --test    # first 2 pages only, prints sample
    python3 scrape_kauai.py           # full scrape
Output:
    kauai_courses.csv
"""

import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.kauai.hawaii.edu"
LIST_URL    = f"{BASE_URL}/classes"
OUTPUT      = "kauai_courses.csv"
SCHOOL_NAME = "Kauai Community College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereq_codes(text):
    """Extract course codes from prereq prose. e.g. '"C" or higher in ACC 124 or ACC 201' → 'ACC 124, ACC 201'"""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d+\w*)\b", text)
    seen = set()
    result = []
    for c in codes:
        c = clean(c)
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_soup(url, retries=3):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt + 1
                time.sleep(wait)
            else:
                raise


def get_page_count():
    soup = get_soup(LIST_URL)
    last = soup.select_one("a[title='Go to last page']")
    if last:
        m = re.search(r"page=(\d+)", last.get("href", ""))
        if m:
            return int(m.group(1)) + 1
    return 5  # fallback


def scrape_index_pages(test_mode=False):
    """
    Paginate the index and collect (subject_name, course_code, detail_url) tuples.
    Each course card on the index has: subject link, course code link, title link.
    """
    total_pages = 2 if test_mode else get_page_count()
    print(f"{'TEST MODE — ' if test_mode else ''}Scraping {total_pages} index pages...")

    entries = []
    seen_urls = set()

    for page in range(total_pages):
        url = f"{LIST_URL}?page={page}"
        print(f"  Page {page + 1}/{total_pages}...", end=" ", flush=True)
        soup = get_soup(url)

        # Each course is a "views-row" or article block
        # Structure per course:
        #   Subject: link text like "Accounting (ACC)"
        #   Course:  link like ACC 124 → /accounting-acc/acc-124
        #   Title:   link with course name

        # Find all course code links — they match pattern like "ACC 124"
        count = 0
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            text = clean(a.get_text())
            # Course code links: text matches "ABC 123" pattern, href is a detail path
            if re.match(r"^[A-Z]{2,6}\s+\d+\w*$", text) and href.startswith("/") and href.count("/") == 2:
                full_url = BASE_URL + href
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                # Find subject name from nearby context
                # Walk up to find the parent block, then find subject link
                parent = a.find_parent(["article", "div"])
                subject = ""
                if parent:
                    subj_link = parent.find("a", href=lambda h: h and h.startswith("/") and h.count("/") == 1)
                    if subj_link:
                        subj_text = clean(subj_link.get_text())
                        # "Accounting (ACC)" → "Accounting"
                        subj_text = re.sub(r"\s*\([^)]+\)\s*$", "", subj_text).strip()
                        subject = subj_text

                entries.append((subject, text, full_url))
                count += 1

        print(f"{count} courses")
        time.sleep(0.8)

    return entries


def scrape_detail(url, course_code):
    """Fetch a detail page and return (course_name, subject, description, prerequisites)."""
    try:
        soup = get_soup(url)
    except Exception as e:
        print(f"\n  ERROR {course_code}: {e}")
        return "", "", "", ""

    # h1: "ACC 124: Principles of Accounting I"
    h1 = soup.find("h1")
    course_name = ""
    if h1:
        h1_text = clean(h1.get_text())
        # Strip "CODE: " prefix
        m = re.match(r"^[A-Z]{2,6}\s+\d+\w*:\s+(.+)$", h1_text)
        if m:
            course_name = m.group(1).strip()

    # Subject from breadcrumb: Home > Accounting (ACC) > ACC 124
    subject = ""
    breadcrumb = soup.select("nav.breadcrumb li, ol.breadcrumb li, .breadcrumb a")
    if not breadcrumb:
        breadcrumb = soup.select(".breadcrumb a")
    for crumb in breadcrumb:
        text = clean(crumb.get_text())
        # Second crumb is the subject "Accounting (ACC)"
        if re.search(r"\([A-Z]{2,6}\)$", text):
            subject = re.sub(r"\s*\([^)]+\)\s*$", "", text).strip()
            break

    # Description: labeled field
    description = ""
    prereqs = ""

    # Find labeled sections — Clean Catalog uses div with label text
    # Look for "Description" and "Prerequisites" labels
    full_text = soup.get_text("\n")

    # Extract Description
    desc_match = re.search(r"Description\s*\n+(.+?)(?:\n\s*(?:Prerequisites|Semester Offered|Course Student|Typically Offered|$))", full_text, re.DOTALL)
    if desc_match:
        description = clean(desc_match.group(1))

    # Extract Prerequisites
    prereq_match = re.search(r"Prerequisites?\s*\n+(.+?)(?:\n\s*(?:Semester Offered|Course Student|Typically Offered|$))", full_text, re.DOTALL)
    if prereq_match:
        prereqs = clean(prereq_match.group(1))

    # Fallback: use meta description
    if not description:
        meta = soup.find("meta", {"name": "description"})
        if meta:
            content = meta.get("content", "")
            # Strip "Description " prefix
            content = re.sub(r"^Description\s+", "", content).strip()
            description = clean(content)

    return course_name, subject, description, prereqs


def print_sample(rows, n=8):
    sample = [r for r in rows if r["Description"]][:n]
    if not sample:
        sample = rows[:n]
    print(f"\n{'─'*72}")
    print(f"  Sample ({len(sample)} courses with descriptions):")
    print(f"{'─'*72}")
    for r in sample:
        print(f"  [{r['Course Code']}] {r['Course Name']}")
        print(f"    program:  {r['Program Name']}")
        print(f"    prereqs:  {r['Prerequisites'] or '—'}")
        print(f"    desc:     {r['Description'][:110]}")
        print()


def main(test_mode=False):
    label = "TEST MODE — first 2 pages" if test_mode else "full scrape"
    print(f"Kauaʻi Community College Scraper — {label}\n")

    entries = scrape_index_pages(test_mode)
    print(f"\nTotal courses found: {len(entries)}")
    print("Fetching detail pages...\n")

    rows = []
    total = len(entries)
    for i, (subject, code, url) in enumerate(entries, 1):
        print(f"[{i:3d}/{total}] {code:15s}", end=" ... ", flush=True)
        name, subj_from_detail, desc, prereqs = scrape_detail(url, code)

        # Prefer subject from detail page breadcrumb (more reliable)
        program = subj_from_detail or subject

        print(f"{'ok' if desc else 'no desc'}")
        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  program,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   desc,
            "Prerequisites": extract_prereq_codes(prereqs),
        })
        time.sleep(0.5)

    print(f"\nTotal: {len(rows)} courses")

    if test_mode:
        print_sample(rows)
        print("TEST COMPLETE — no CSV written.\nRun without --test to do the full scrape.")
    else:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
        print_sample(rows)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)
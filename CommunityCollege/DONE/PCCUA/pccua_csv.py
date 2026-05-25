"""
Phillips Community College of the University of Arkansas — Course Scraper → CSV
Catalog: https://catalog.pccua.edu/courses
System:  Drupal / Clean Catalog — same as BSCC

Strategy:
  1. Paginate /courses?page=0..N to get all course listings
  2. For each course, fetch detail page for full description + prereqs

Run:
    python3 scrape_pccua.py --test    # first 2 pages only
    python3 scrape_pccua.py           # full scrape
Output:
    pccua_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.pccua.edu"
LIST_URL    = "https://catalog.pccua.edu/courses"
OUTPUT      = "pccua_courses.csv"
SCHOOL_NAME = "Phillips Community College of the University of Arkansas"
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


def extract_prereqs(description):
    if not description:
        return ""
    m = re.split(r"\bPrerequisite[s]?\s*:", description, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = m[1].split(".")[0]
        codes = re.findall(r"\b([A-Z]{2,6}\s*\d{3,5}[A-Z]?)\b", prereq_text)
        return ", ".join([clean(c) for c in codes]) if codes else clean(prereq_text[:200])
    return ""


def get_page_count():
    resp = SESSION.get(LIST_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    last = soup.select_one("a[title='Go to last page']")
    if last:
        m = re.search(r"page=(\d+)", last.get("href", ""))
        if m:
            return int(m.group(1)) + 1
    return 1  # all on one page


def scrape_listing_pages(test_mode=False):
    total_pages = get_page_count()
    if test_mode:
        total_pages = min(2, total_pages)
        print(f"TEST MODE — scraping pages 0-{total_pages-1}\n")
    else:
        print(f"Total pages: {total_pages}\n")

    all_entries = []
    seen_codes  = set()

    for page in range(total_pages):
        print(f"  Page {page+1}/{total_pages}...", end=" ", flush=True)
        resp = SESSION.get(f"{LIST_URL}?page={page}", timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        page_entries = []
        # Clean Catalog structure: each course is an article/div with code link, h2 title, program link
        blocks = soup.select("article, .views-row") or []

        for block in blocks:
            links = block.find_all("a", href=True)
            if not links:
                continue

            code       = ""
            name       = ""
            prog       = ""
            detail_url = ""

            for a in links:
                text = clean(a.get_text())
                href = a.get("href", "")
                if re.match(r"^[A-Z]{2,6}\s*\d{3,5}", text):
                    code       = text
                    detail_url = href if href.startswith("http") else BASE_URL + href
                    break

            h2 = block.find("h2")
            if h2:
                name = clean(h2.get_text())

            for a in links:
                href = a.get("href", "")
                text = clean(a.get_text())
                if (href.startswith("/") or href.startswith(BASE_URL)) and \
                   not re.search(r"\d{3}", href) and \
                   text and text != name and text != code and len(text) > 3:
                    prog = text
                    break

            if code and name and code not in seen_codes:
                seen_codes.add(code)
                page_entries.append((code, name, prog, detail_url))

        all_entries.extend(page_entries)
        print(f"{len(page_entries)} courses")
        time.sleep(0.5)

    return all_entries


def fetch_detail(url, code):
    if not url:
        return "", ""
    try:
        resp = SESSION.get(url, timeout=20)
        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup.select("nav, header, footer, .breadcrumb, .main-navigation"):
            tag.decompose()

        main = soup.select_one("main, #main-content, .layout-container") or soup.body

        description = ""

        # Try <p> tags first
        paragraphs = main.find_all("p") if main else []
        desc_parts = [clean(p.get_text()) for p in paragraphs if len(clean(p.get_text())) > 20]
        if desc_parts:
            description = " ".join(desc_parts)

        # Fallback: use meta-description (Clean Catalog always populates this)
        if not description:
            meta = soup.find("meta", {"name": "description"})
            if meta and meta.get("content"):
                description = clean(meta["content"])

        prereqs = extract_prereqs(description)
        if prereqs:
            description = re.split(r"\bPrerequisite[s]?\s*:", description,
                                   maxsplit=1, flags=re.IGNORECASE)[0]
            description = clean(description)

        return description, prereqs

    except Exception as e:
        print(f"    [detail ERROR {code}] {e}")
        return "", ""


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Catalog: {LIST_URL}\n")

    entries = scrape_listing_pages(test_mode)
    print(f"\nFound {len(entries)} courses total\n")

    rows = []
    for i, (code, name, prog, url) in enumerate(entries, 1):
        print(f"[{i:4d}/{len(entries)}] {code:15s} | {prog[:28]:28s}...", end=" ", flush=True)
        desc, prereqs = fetch_detail(url, code)
        print(f"{'ok' if desc else 'no desc'}")

        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  prog,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   desc,
            "Prerequisites": prereqs,
        })
        time.sleep(0.3)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nDone! Saved {len(rows):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(rows)} courses")
        for r in rows[:5]:
            print(f"  {r['Course Code']:15s} | {r['Program Name']:25s} | {r['Course Name'][:35]}")
            print(f"    desc:    {r['Description'][:90]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)
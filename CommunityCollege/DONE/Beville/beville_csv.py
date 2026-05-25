"""
Bevill State Community College — Course Scraper → CSV
Catalog: https://catalog.bscc.edu/classes
System:  Drupal / Clean Catalog — plain paginated HTML

Strategy:
  1. Paginate /classes?page=0..7 to get all course listings
  2. For each course, fetch detail page for full description
  3. Parse prereqs from description text if present

Run:
    python3 scrape_bscc.py --test    # first 2 pages only
    python3 scrape_bscc.py           # full scrape
Output:
    bscc_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.bscc.edu"
LIST_URL    = "https://catalog.bscc.edu/classes"
OUTPUT      = "bscc_courses.csv"
SCHOOL_NAME = "Bevill State Community College"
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
    """Pull prerequisite course codes from description text if present."""
    if not description:
        return ""
    m = re.split(r"\bPrerequisite[s]?\s*:", description, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = m[1].split(".")[0]
        codes = re.findall(r"\b([A-Z]{2,6}\s*\d{3,4}[A-Z]?)\b", prereq_text)
        return ", ".join([clean(c) for c in codes]) if codes else clean(prereq_text[:200])
    return ""


def get_course_links_from_page(page_num):
    """Fetch one listing page and return list of (code, name, program, url) tuples."""
    url  = f"{LIST_URL}?page={page_num}"
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []
    # Each course is an <article> or a div with course code link
    # Structure: course code link → h2 title → program link
    for article in soup.select("div.views-row, article"):
        # Course code
        code_el = article.select_one("h3 a, .field--name-field-course-id a")
        if not code_el:
            # Try finding by pattern in links
            for a in article.find_all("a"):
                text = clean(a.get_text())
                if re.match(r"^[A-Z]{2,8}[\s/][A-Z]*\s*\d{3,4}", text):
                    code_el = a
                    break

        # Course name (h2)
        name_el = article.select_one("h2 a, h2")

        # Program link
        prog_el = article.select_one("a[href*='/'][href$='-technology'], a[href*='/'][href$='-studies']")
        # More general: find the program link (not the course link)
        prog_links = [a for a in article.find_all("a") if a.get("href", "").startswith("/") and
                      a.get("href") not in ("", "/") and
                      not re.search(r"\d{3}", a.get("href", ""))]

        code = ""
        name = ""
        url  = ""
        prog = ""

        if code_el:
            code = clean(code_el.get_text())
            url  = code_el.get("href", "")
            if url and not url.startswith("http"):
                url = BASE_URL + url

        if name_el:
            name = clean(name_el.get_text())
            if not url:
                a = name_el.find("a") if name_el.name != "a" else name_el
                if a:
                    url = a.get("href", "")
                    if url and not url.startswith("http"):
                        url = BASE_URL + url

        if prog_links:
            prog = clean(prog_links[-1].get_text())

        if code and name:
            courses.append((code, name, prog, url))

    return courses


def get_page_count():
    resp = SESSION.get(LIST_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    last = soup.select_one("a[title='Go to last page']")
    if last:
        m = re.search(r"page=(\d+)", last.get("href", ""))
        if m:
            return int(m.group(1)) + 1
    return 8  # fallback


def scrape_listing_pages(test_mode=False):
    """
    Scrape all listing pages and return raw course entries.
    Parses the Clean Catalog HTML structure.
    """
    total_pages = get_page_count()
    if test_mode:
        total_pages = 2
        print(f"TEST MODE — scraping pages 0-1 only\n")
    else:
        print(f"Total pages: {total_pages}\n")

    all_entries = []  # (code, name, program, detail_url)
    seen_codes  = set()

    for page in range(total_pages):
        print(f"  Page {page+1}/{total_pages}...", end=" ", flush=True)
        resp = SESSION.get(f"{LIST_URL}?page={page}", timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        # Clean Catalog structure: each course is in an <article> or div.views-row
        # with: course-id link, h2 title link, program link
        page_entries = []

        # Try finding course blocks
        blocks = soup.select("article, .views-row")
        if not blocks:
            # Fallback: look for the pattern directly
            blocks = soup.select("div.node--type-course, div.course-listing")

        for block in blocks:
            links = block.find_all("a", href=True)
            if not links:
                continue

            code      = ""
            name      = ""
            prog      = ""
            detail_url = ""

            # First link with a course code pattern = course code + detail URL
            for a in links:
                text = clean(a.get_text())
                href = a.get("href", "")
                if re.match(r"^[A-Z]{2,8}[\s/][A-Z]*\s*\d{3}", text):
                    code       = text
                    detail_url = href if href.startswith("http") else BASE_URL + href
                    break

            # h2 = course name
            h2 = block.find("h2")
            if h2:
                name = clean(h2.get_text())

            # Program link: a link whose href doesn't contain digits (not a course detail)
            for a in links:
                href = a.get("href", "")
                text = clean(a.get_text())
                if (href.startswith("/") or href.startswith(BASE_URL)) and \
                   not re.search(r"\d{3}", href) and \
                   text and text != name and text != code and \
                   len(text) > 3:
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
    """Fetch a course detail page and return (description, prereqs)."""
    if not url:
        return "", ""
    try:
        resp = SESSION.get(url, timeout=20)
        soup = BeautifulSoup(resp.text, "html.parser")

        # Description is in the main content area, after the metadata
        # Remove nav, header, footer
        for tag in soup.select("nav, header, footer, .breadcrumb, .field--name-field-course-id"):
            tag.decompose()

        # Find the main content
        main = soup.select_one("main, #main-content, .layout-container")
        if not main:
            main = soup.body

        # Get all paragraphs
        paragraphs = main.find_all("p") if main else []
        desc_parts = [clean(p.get_text()) for p in paragraphs if clean(p.get_text())]
        description = " ".join(desc_parts)

        # Also try div with field--name-body
        if not description:
            body_field = soup.select_one(".field--name-body, .field--name-field-description")
            if body_field:
                description = clean(body_field.get_text())

        # If still nothing, grab text from main content block
        if not description and main:
            # Get text after the h1
            h1 = main.find("h1")
            if h1:
                text_after = ""
                for el in h1.next_siblings:
                    t = clean(el.get_text()) if hasattr(el, "get_text") else clean(str(el))
                    if t and len(t) > 20:
                        text_after += " " + t
                description = clean(text_after)

        prereqs = extract_prereqs(description)

        # Clean prereq text from description if found
        if prereqs:
            desc_clean = re.split(r"\bPrerequisite[s]?\s*:", description, maxsplit=1, flags=re.IGNORECASE)[0]
            description = clean(desc_clean)

        return description, prereqs

    except Exception as e:
        print(f"    [detail ERROR for {code}] {e}")
        return "", ""


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Catalog: {LIST_URL}\n")

    entries = scrape_listing_pages(test_mode)
    print(f"\nFound {len(entries)} courses total\n")

    rows = []
    for i, (code, name, prog, url) in enumerate(entries, 1):
        print(f"[{i:4d}/{len(entries)}] {code:20s} | {prog[:30]:30s}...", end=" ", flush=True)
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
            print(f"  {r['Course Code']:15s} | {r['Program Name']:30s} | {r['Course Name'][:40]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)